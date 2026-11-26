#!/usr/bin/env python3
"""Verify the r10 seeded bank against r9: amp-appropriate cabinet IR per slot,
Fishman cab restored (bypass removed).

Changes from r9:
- p[9] (CAB node head) is now the amp-appropriate IR model for each slot.
- All slots have cab enabled (no 0x40 bypass bit). r9 had all slots 0x01 (JZ120)
  except slot 5 (Fishman) which was 0x41 (bypassed). r10 uses distinct models:
    slot 0 Twin Reverb  -> TR212   (3)   Fender Twin Reverb 2x12
    slot 1 Dumble SSS   -> DR112   (2)   Fender 1x12 open-back
    slot 2 Dumble ODS   -> DR112   (2)   same
    slot 3 JTM45        -> GB412   (7)   Marshall Greenback 4x12
    slot 4 Mesa IIC+    -> RECT412 (13)  Mesa Rectifier 4x12 V30
    slot 5 Fishman      -> JZ120   (1)   neutral, enabled (was 0x41 bypassed)
    slot 6 Vox AC30     -> A212    (18)  Vox AC30 2x12 Alnico
- Firmware payload (EQ code, SysEx hook, NAM marker sites) is unchanged from r9.
- Preset bytes other than p[9] and the record CRC are unchanged.
- Levels p[84] = 87/40/78/89/46/56/70 (unchanged from r8/r9).

The 93 preset checks mirror verify_r9_presets.py; there are no code-immediate
checks (no firmware change in r10).

Usage: verify_r10_presets.py [slots=0,5]
"""
import hashlib, sys

import seed_v5_bank as S
from verify_r7_presets import LABELS, record

OUT = S.HERE / 'out'
R9  = OUT / 'NGA30W_SPCNAM01_v5_seeded_r9.bin'
R10 = OUT / 'NGA30W_SPCNAM01_v5_seeded_r10.bin'
R9P  = OUT / 'spcnam01-v5-payload-seeded_r9.bin'
R10P = OUT / 'spcnam01-v5-payload-seeded_r10.bin'
R9U  = OUT / 'spcnam01-v5-payload.bin'    # unseeded r9 payload (also r10 base)
SIZE  = 15009675
LEVELS = (87, 40, 78, 89, 46, 56, 70)    # p[84] — unchanged from r8/r9
OUTS   = (48, 48, 48, 48, 48, 48, 48)    # p[32]

# r10 cab assignments (p[9] = model, no bypass bit 0x40).
# Source: SPACE-PLATFORM-REFERENCE.md §5 amp→cab table.
CAB_HEAD = (0x03, 0x02, 0x02, 0x07, 0x0d, 0x01, 0x12)
CAB_NAMES = ('TR212', 'DR112', 'DR112', 'GB412', 'RECT412', 'JZ120', 'A212')

CHANGED = {9}   # only p[9] changes from r9 to r10

# r9 code hook regions — must be byte-identical in r10 (no firmware change).
R9_HOOKS = {
    'global EQ call block 0x201dc..0x201fa': (0x201dc, 0x201fb - 0x201dc),
    'EQ fn-pointer literal 0x202ac':         (0x202ac, 4),
    'SysEx id 4 handler A word 0x24407':     (0x24407, 4),
}
# NAM marker BANKCODE sites from r9 — must also be unchanged (r10 uses same firmware).
MARKER_SITES_R9 = {
    0x366a44, 0x366a4c, 0x366a56,
    0x366a9a, 0x366aa2,
    0x36706e, 0x367076, 0x367088,
    0x36708e, 0x367094, 0x3670b6, 0x3670ba,
}

LABELS = dict(LABELS)
LABELS[9] = 'CAB head (model | bypass_bit)'


def main():
    kv  = dict(a.split('=') for a in sys.argv[1:] if '=' in a)
    dump = [int(s) for s in kv.get('slots', '0,5').split(',')]

    c9, c10, p9, p10, u9 = (f.read_bytes() for f in (R9, R10, R9P, R10P, R9U))
    ok = True
    n  = 0

    def check(cond, text):
        nonlocal ok, n
        ok &= bool(cond); n += 1
        print(f"  [{'PASS' if cond else 'FAIL'}] {text}")

    print('== container')
    check(len(c10) == SIZE, f'r10 size {len(c10):,} == {SIZE:,}')
    print(f'  r10 sha256       {hashlib.sha256(c10).hexdigest()}')
    print(f'  r10 payload sha256 {hashlib.sha256(p10).hexdigest()}')
    print(f'  r9  sha256       {hashlib.sha256(c9).hexdigest()}')

    for s in dump:
        print(f'\n== slot {s} preset (record bytes 128..255)')
        p  = record(p10, s)[128:256]
        q  = record(p9,  s)[128:256]
        for i in range(128):
            ch   = chr(p[i]) if 32 <= p[i] < 127 and 100 <= i <= 115 else ''
            diff = f'   (r9 0x{q[i]:02x}/{q[i]})' if p[i] != q[i] else ''
            print(f'  p[{i:3d}] 0x{i:02X} = {p[i]:3d} 0x{p[i]:02X} {ch:1s}  {LABELS.get(i, "")}{diff}')

    print('\n== per-slot checks')
    stray = []
    for s in range(7):
        rec = record(p10, s)
        e   = rec[128:256]
        old = record(p9,  s)[128:256]

        check(S.validate_against_v5(bytes(rec), s) and rec == record(p10, s, 1),
              f'slot {s}: V5 Bank::valid() replica, backup copy identical')

        # Marker at p[0x7D..0x7F], p[33..35] stock values (unchanged from r9).
        check(e[125] == 78 and e[126] == 1 and e[127] == 7
              and e[33] == 50 and e[34] == 50 and e[35] == 7,
              f'slot {s}: marker p[0x7D]={e[125]} p[0x7E]={e[126]} (p[0x7F]={e[127]}); '
              f'p[33..35]={list(e[33:36])} (stock 50,50,7)')

        check(tuple(e[27:32]) == S.NAM_DEFAULTS[:5] and e[32] == OUTS[s] <= 96,
              f'slot {s}: NAM p[27..32]={list(e[27:33])}, out p[32]={e[32]} (expected {OUTS[s]}, <=96)')

        # Cab head: correct model, no bypass bit.
        exp_cab = CAB_HEAD[s]
        check(e[9] == exp_cab,
              f'slot {s}: cab p[9]=0x{e[9]:02x} (expected 0x{exp_cab:02x} = {CAB_NAMES[s]}, enabled)')
        check(e[9] & 0x40 == 0,
              f'slot {s}: cab p[9]=0x{e[9]:02x} has no bypass flag (0x40 must be clear)')
        check(1 <= (e[9] & 0x3f) <= 34,
              f'slot {s}: cab model (p[9]&0x3f)={(e[9]&0x3f)} in 1..34')

        check(tuple(e[75:81]) == S.CAB_PARAMS,
              f'slot {s}: cab params p[75..80]={list(e[75:81])}')
        check(e[84] == LEVELS[s],
              f'slot {s}: preset level p[84]={e[84]} (expected {LEVELS[s]})')

        name = S.CAPTURES[s]['label'].encode()
        check(bytes(e[100:116]) == name.ljust(16, b'\0'),
              f'slot {s}: name p[100..115]={name.decode()!r}')
        check(e[89] == 0 and list(e[90:99]) == list(range(1, 10)) and e[99] == 10,
              f'slot {s}: chain p[89..99]={list(e[89:100])}')
        check(e[3] == 0x01,
              f'slot {s}: NAM block p[3]=0x{e[3]:02X} (enabled)')
        check(e[4] == 0x41 and tuple(e[36:48]) == S.EQ_FLAT,
              f'slot {s}: EQ p[4]=0x{e[4]:02X} (bypassed), p[36..47] all 50 (flat)')
        check(e[8] == 0x41 and tuple(e[70:74]) == S.RVB_PARAMS,
              f'slot {s}: RVB p[8]=0x{e[8]:02X} (bypassed), p[70..73]={list(e[70:74])}')
        check(rec[256:256 + 7516] == record(p9, s)[256:256 + 7516]
              and rec[:128] == record(p9, s)[:128]
              and rec[7808:7844] == record(p9, s)[7808:7844],
              f'slot {s}: header, name, model and FX13 identical to r9')

        stray += [(s, i) for i in range(128) if e[i] != old[i] and i not in CHANGED]

    # Global: no bypass on any slot's cab.
    no_bypass = all(record(p10, s)[128 + 9] & 0x40 == 0 for s in range(7))
    check(no_bypass, 'no slot has bypass flag (0x40) on p[9]')

    check(not stray,
          f'all r9->r10 preset changes are in bytes {{9}} (stray: {stray})')

    print('\n== r9 -> r10 diff')
    pd = [i for i in range(len(p9)) if p9[i] != p10[i]]
    allowed = set()
    for s in range(7):
        for copy in (0, 1):
            base = S.BANK_OFFSET + s * S.SLOT_PAIR + copy * S.SLOT_RECORD
            allowed |= {base + 128 + i for i in CHANGED}
            allowed |= set(range(base + 8184, base + 8188))
    check(len(p9) == len(p10), 'payload sizes equal')
    check(pd and set(pd) <= allowed,
          f'payload: {len(pd)} bytes differ, all in preset p[9] and record CRC 8184..8187')

    # Firmware bytes unchanged (no code change in r10).
    check(all(p9[i] == p10[i] for i in MARKER_SITES_R9),
          'r9 NAM marker BANKCODE bytes unchanged in r10')

    sys.path.insert(0, str(S.RF))
    from space_patcher import NuxContainer
    check(NuxContainer(R9).extract_payload()  == p9
          and NuxContainer(R10).extract_payload() == p10,
          'containers extract to the r9 / r10 seeded payloads')
    cd = [i for i in range(len(c9)) if c9[i] != c10[i]]
    check(cd == sorted(NuxContainer.payload_offset_to_file(i) for i in pd),
          f'container: {len(cd)} bytes differ, exactly the payload diff mapped through page layout')
    for name, (at, k) in R9_HOOKS.items():
        check(p9[at:at + k] == p10[at:at + k],
              f'{name} unchanged ({p10[at:at + k].hex()})')

    # Unseeded r9/r10 payloads must be identical (no firmware change).
    check(u9 == R9U.read_bytes(),
          f'unseeded r9 payload unchanged ({hashlib.sha256(u9).hexdigest()[:16]}...)')

    print(f'\n{n} checks: ' + ('ALL CHECKS PASS' if ok else 'CHECKS FAILED'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
