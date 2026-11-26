#!/usr/bin/env python3
"""r13 verification: seed-only change on the r12 payload (slot 2 capture -> Dumble ODS OD SMOOTH).

Checks every slot's weights against sub-model 0 of its source .nam (strict A2 Lite
topology via src/tools/a2_model.py), confines the r12 -> r13 diff to the slot-2
record pair and its model/CRC/SHA fields, replays Bank::valid(), round-trips the
container, and reads the r13 emulation evidence in out/r13-work/.
"""
import hashlib, json, struct, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'src/tools'))
sys.path.insert(0, str(HERE))
from a2_model import extract
import seed_v5_bank as S

ZIPS = Path.home() / 'Guitar/mighty-tone/research/nam-captures'
EXTRACTED = ZIPS / 'extracted'
OUT = HERE / 'out'
W = OUT / 'r13-work'

UNSEEDED_SHA = '8a16ed603c69b099525286e884dc15fd9cb97338ab41267e2dbdef0782f5df92'
R12_SEEDED_SHA = '17325502bbfa547352a34b65c4e5646d867be7f0c1e5426aa8b11c6c93bfdfce'
R12_CONTAINER_SHA = 'c5ffe9b332f9a45d4fc91ccb3694a93103c4ae15d7b0c5a52029a3c75374171c'
R12_COST_WINDOW = 74164

SOURCES = [
    ('1973 Fender Twin Reverb.zip', '73 Twin Reverb V 555 DI.nam'),
    ('Dumble Steel String Singer.zip', 'Dumble Steel SS Clean.nam'),
    ('Dumble ODS #102 Ford Hyper Accuracy+.zip', 'SLAMMIN_DUMBLE_FORD_OD_SMOOTH_S.nam'),
    ('Marshall JTM 45 [Hyper Accuracy+].zip', 'SLAMMIN_MARSHALL_J45_V5_BALANCED_P5_S.nam'),
    ('Mesa Boogie Mark IIC+.zip', 'Mesa Boogie Mark IIC+ Solo.nam'),
    ('Fishman Loudbox Mini Charge.zip', 'Fishman LB Mini G5 L5 M5 H5.nam'),
    ('VOX AC30 CH [Hyper Accuracy+].zip', 'SLAMMIN_VOX_AC30_TB_V5_TC7_B5_T5_NOON_S.nam'),
]
P84 = (62, 31, 51, 54, 34, 78, 47)
CABS = (3, 2, 2, 7, 13, 1, 18)
CHANGED_SLOT = 2
# Record bytes that legitimately change when only the model changes.
MODEL_FIELDS = [(16, 20), (32, 64), (256, 256 + 7516), (8184, 8188)]

results = []


def check(name, ok):
    results.append((name, bool(ok)))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    unseeded = (OUT / 'spcnam01-v5-payload.bin').read_bytes()
    r12 = (OUT / 'spcnam01-v5-payload-seeded_r12.bin').read_bytes()
    r13 = (OUT / 'spcnam01-v5-payload-seeded_r13.bin').read_bytes()
    container = OUT / 'NGA30W_SPCNAM01_v5_seeded_r13.bin'

    print('Inputs')
    check('unseeded payload is r12 (8a16ed60)', sha(unseeded) == UNSEEDED_SHA)
    check('r12 seeded payload unchanged (17325502)', sha(r12) == R12_SEEDED_SHA)
    check('r12 container unchanged (c5ffe9b3)',
          sha((OUT / 'NGA30W_SPCNAM01_v5_seeded_r12.bin').read_bytes()) == R12_CONTAINER_SHA)
    check('payload sizes equal', len(unseeded) == len(r12) == len(r13))

    print('\nPayload diff')
    bank_lo, bank_hi = S.BANK_OFFSET, S.BANK_OFFSET + (S.BANK_END - S.BANK)
    check('r13 outside bank == unseeded firmware', r13[:bank_lo] == unseeded[:bank_lo] and r13[bank_hi:] == unseeded[bank_hi:])
    pair_lo = bank_lo + CHANGED_SLOT * S.SLOT_PAIR
    pair_hi = pair_lo + S.SLOT_PAIR
    diff = [i for i in range(len(r13)) if r13[i] != r12[i]]
    check(f'r12->r13 diff confined to slot {CHANGED_SLOT} pair ({len(diff)} bytes)',
          diff and all(pair_lo <= i < pair_hi for i in diff))
    allowed = set()
    for half in (0, S.SLOT_RECORD):
        for a, b in MODEL_FIELDS:
            allowed.update(range(pair_lo + half + a, pair_lo + half + b))
    check('diff only in model CRC / SHA / model slot / record CRC', all(i in allowed for i in diff))

    print('\nPer slot')
    for s, (z, n) in enumerate(SOURCES):
        off = bank_lo + s * S.SLOT_PAIR
        rec = r13[off:off + S.SLOT_RECORD]
        backup = r13[off + S.SLOT_RECORD:off + S.SLOT_PAIR]
        lite = extract(json.load(zipfile.ZipFile(ZIPS / z).open(n)))
        w = struct.pack('<1871f', *lite['weights'])
        cap = S.CAPTURES[s]
        p = rec[128:256]
        check(f's{s} Bank::valid() replica', S.validate_against_v5(rec, s))
        check(f's{s} backup copy identical', rec == backup)
        check(f's{s} weights == sub0 of {n} (strict A2 Lite)', rec[288:288 + 7484] == w)
        check(f's{s} extracted .bin == record weights', (EXTRACTED / cap['file']).read_bytes() == w)
        check(f's{s} model header MAP2/1/48000/1871/7484 + CRC',
              struct.unpack_from('<5I', rec, 256) == (S.NAM_MAGIC, 1, 48000, 1871, 7484)
              and struct.unpack_from('<I', rec, 276)[0] == S.crc32(w))
        check(f's{s} p[84]={P84[s]} p[9]={CABS[s]} p[32]=48 NAM on', p[84] == P84[s] and p[9] == CABS[s] and p[32] == 48 and p[3] == 1)
        r12rec = r12[off:off + S.SLOT_RECORD]
        if s == CHANGED_SLOT:
            check(f's{s} effects/name/FX block identical to r12', rec[64:256] == r12rec[64:256] and rec[7772:8184] == r12rec[7772:8184])
            check(f's{s} model differs from r12', rec[256:7772] != r12rec[256:7772])
        else:
            check(f's{s} record byte-identical to r12', rec == r12rec)

    print('\nContainer')
    data = container.read_bytes()
    check('container size 15,009,675 and NUX DFU magic', len(data) == 15009675 and data[:8] == b'NUX DFU\x02')
    sys.path.insert(0, str(S.RF))
    from space_patcher import NuxContainer
    check('container extracts to r13 seeded payload', NuxContainer(container).extract_payload() == r13)

    print('\nEmulation evidence (out/r13-work)')
    gate = (W / 'probe-audio-gate-r13-dual.log').read_text()
    check('audio gate: GUITAR REACHES TX, 0 faults', 'GUITAR REACHES TX: True' in gate and "'faults': 0" in gate and "'faults': 1" not in gate)
    for pk in ('0.1', '0.3', '1.0'):
        levels = []
        for s in range(7):
            d = json.loads((W / f'r13-p{pk}-s{s}.json').read_text())['slots'][str(s)]
            off = bank_lo + s * S.SLOT_PAIR
            ok = (d['link']['faults'] == 0 and d['link']['running'] == 1
                  and d['link']['model_crc'] == struct.unpack_from('<I', r13, off + 16)[0])
            check(f'levels peak={pk} s{s}: running, 0 faults, runtime model_crc == record', ok)
            levels.append(d['pre_vol']['rms_dbfs'])
        if pk == '0.3':
            check('reference (peak 0.3) all slots within 0.2 dB of -12.4', all(abs(x + 12.4) <= 0.2 for x in levels))
    cost = (W / 'cost-r13.log').read_text().strip().splitlines()[-1]
    window = json.loads(cost.split('STEADY MAX', 1)[1])['window']
    check(f'IRQ cost steady max window {window} == r12 {R12_COST_WINDOW}', window == R12_COST_WINDOW)

    passed = sum(ok for _, ok in results)
    print(f'\n{passed}/{len(results)} PASS')
    print(f'container sha256 {sha(data)}')
    return 0 if passed == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
