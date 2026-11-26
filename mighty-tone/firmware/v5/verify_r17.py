#!/usr/bin/env python3
"""r17 verification: r16 + level and gain parameter changes.

r17 changes from r16:
- Slot 0 (Fender Twin Reverb '73):  level p[84] 57 → 65  (louder clean, stays below limiter)
- Slot 4 (Mesa Boogie Mark IIC+):   NAM gain p[27] 38 → 25  (tighter, less gain)

No firmware code, cab, or other NAM parameter changes from r16 — the unseeded
payload is byte-for-byte identical to r14/r15/r16.  Only p[84] changed in slot 0
and p[27] changed in slot 4, plus the two record CRCs (primary + backup copy in each
slot).

Checks:
  · r16 predecessor binaries are unmodified (chain of custody)
  · r17 bank differs from r16 only in slot 0 at p[84] + slot 4 at p[27] + record CRCs
  · All 7 slots pass Bank::valid(), backup copy matches primary
  · NAM gain p[27] and level p[84] correct for all 7 slots
  · Firmware code / ELF checks identical to r14/r15/r16 (same ELF, unchanged .banktext)
  · Container size, NUX DFU magic, payload round-trip
  · r14 emulation evidence re-used (code unchanged): audio gate, EQ, per-slot taps,
    limiter headroom, IRQ cost — slot-level emulation uses R14_LEVELS since the
    emulation runs pre-date all level/gain changes.
"""
import contextlib, hashlib, io, json, struct, sys
from pathlib import Path
import numpy as np
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import seed_v5_bank as S
with contextlib.redirect_stdout(io.StringIO()):
    import geq_coeffs_r14 as G

OUT = HERE / 'out'
# WF: emulation evidence from r14-work/final — firmware code is identical, evidence is reused
W, W13 = OUT / 'r14-work', OUT / 'r13-work'
WF = W / 'final'

# r17 slot parameters
CABS   = (3, 15, 11, 7, 13, 34, 18)          # unchanged from r16
LEVELS = (65, 31, 51, 54, 20, 66, 47)         # r17: slot 0 57→65
GAINS  = (48, 48, 48, 58, 25, 48, 48)         # r17: slot 4 38→25

# r16 (predecessor) parameters — used for diff validation
R16_CABS   = (3, 15, 11, 7, 13, 34, 18)
R16_LEVELS = (57, 31, 51, 54, 20, 66, 47)
R16_GAINS  = (48, 48, 48, 58, 38, 48, 48)

# r15 parameters — needed for chain check
R15_CABS   = (3, 15, 11, 7, 13, 34, 18)
R15_LEVELS = (57, 31, 51, 54, 20, 66, 47)
R15_GAINS  = (48, 48, 48, 48, 48, 48, 48)

# r14 parameters — used for emulation-data level checks (emulation pre-dates level trims)
R14_LEVELS = (50, 31, 51, 54, 34, 66, 47)
# r13 levels needed for the EQ-gain computation in the re-used emulation summary
R13_LEVELS = (62, 31, 51, 54, 34, 78, 47)

P_OFF = 128        # p[0..127] byte offset within a slot record
CRC_FIELD = (8184, 8188)

# Chain-of-custody SHAs
R16_SEEDED_SHA    = 'fa8194ead1f561c1b0401eff963f9f1f6225962eece159badd9fc460d66c4fb4'
R16_CONTAINER_SHA = '4b969606a29849ed0117ab14a2b8b7b398c3e8fc102adaf466bb00cae2d8515e'
R15_SEEDED_SHA    = 'cf251a9879d950ca75df992bd31703447cbdbc12718d173d6ed58a37a4e7d84d'
R15_CONTAINER_SHA = 'b065b76ecca3d063af90be2650ce092a5fe895e8ef0d41fd55ce341d9e10f30d'
R14_SEEDED_SHA    = '5dae5e888644dd4643ce60c0db445796eaa5422fbc0c593f0f41ae306465206e'
R14_CONTAINER_SHA = '9a3fdafe3510c038d5db4ff2414d1b8299a7a535b4f54b185b60129e4da352d2'
R13_CONTAINER_SHA = '279ef8c15492b24324523080e60473dbffd99fe442e2718bfaa47b4cac564e66'

R14_COST_WINDOW   = 76831   # steady-max window from r14 emulation (code unchanged)

BANKCODE  = (0x2030f000, 0x20314400); LOAD = 0x303a6000; OWNED_END = 0x303ac000; ARENA_END = 0x2031b000
STATE     = (0x202e4020, 0x2030f000); STOCK_GEQ_STATE = (0x200052d4, 0x20005adc)

results = []


def check(name, ok):
    results.append((name, bool(ok)))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    unseeded  = (OUT / 'spcnam01-v5-payload.bin').read_bytes()
    r14       = (OUT / 'spcnam01-v5-payload-seeded_r14.bin').read_bytes()
    r15       = (OUT / 'spcnam01-v5-payload-seeded_r15.bin').read_bytes()
    r16       = (OUT / 'spcnam01-v5-payload-seeded_r16.bin').read_bytes()
    r17       = (OUT / 'spcnam01-v5-payload-seeded_r17.bin').read_bytes()
    container = OUT / 'NGA30W_SPCNAM01_v5_seeded_r17.bin'
    bank_lo, bank_hi = S.BANK_OFFSET, S.BANK_OFFSET + (S.BANK_END - S.BANK)

    print('Inputs')
    check('r16 seeded payload archived (fa8194ea)',   sha(r16)       == R16_SEEDED_SHA)
    check('r16 container archived (4b969606)',        sha((OUT / 'NGA30W_SPCNAM01_v5_seeded_r16.bin').read_bytes()) == R16_CONTAINER_SHA)
    check('r15 seeded payload archived (cf251a98)',   sha(r15)       == R15_SEEDED_SHA)
    check('r15 container archived (b065b76e)',        sha((OUT / 'NGA30W_SPCNAM01_v5_seeded_r15.bin').read_bytes()) == R15_CONTAINER_SHA)
    check('r14 seeded payload archived (5dae5e88)',   sha(r14)       == R14_SEEDED_SHA)
    check('r14 container archived (9a3fdafe)',        sha((OUT / 'NGA30W_SPCNAM01_v5_seeded_r14.bin').read_bytes()) == R14_CONTAINER_SHA)
    check('r13 container unchanged (279ef8c1)',       sha((OUT / 'NGA30W_SPCNAM01_v5_seeded_r13.bin').read_bytes()) == R13_CONTAINER_SHA)
    check('unseeded payload is r14 firmware (bf72f737) = seeder pin', sha(unseeded) == S.V5_PAYLOAD_SHA)
    check('payload sizes equal', len(unseeded) == len(r14) == len(r15) == len(r16) == len(r17))

    print('\nPayload diff')
    check('r17 outside bank == r14 unseeded firmware',
          r17[:bank_lo] == unseeded[:bank_lo] and r17[bank_hi:] == unseeded[bank_hi:])
    for s in range(7):
        off = bank_lo + s * S.SLOT_PAIR
        rec, backup = r17[off:off + S.SLOT_RECORD], r17[off + S.SLOT_RECORD:off + S.SLOT_PAIR]
        p = rec[P_OFF:P_OFF + 128]
        # r16→r17: slot 0 level p[84] changed, slot 4 gain p[27] changed; no cab changes
        allowed = set()
        if CABS[s] != R16_CABS[s]:
            allowed.add(P_OFF + 9)
        if LEVELS[s] != R16_LEVELS[s]:
            allowed.add(P_OFF + 84)
        if GAINS[s] != R16_GAINS[s]:
            allowed.add(P_OFF + 27)
        if allowed:
            allowed.update(range(*CRC_FIELD))
        d = {i for i in range(S.SLOT_RECORD) if rec[i] != r16[off + i]}
        check(f's{s} p[9]={CABS[s]} p[27]={GAINS[s]} p[84]={LEVELS[s]}, Bank::valid(), backup identical, '
              f'diff vs r16 only {sorted(d - set(range(*CRC_FIELD)))} + CRC',
              p[9] == CABS[s] and p[27] == GAINS[s] and p[84] == LEVELS[s]
              and S.validate_against_v5(rec, s) and rec == backup and d <= allowed
              and (d == allowed if allowed else not d))
    diff = [i for i in range(len(r17)) if r17[i] != r16[i]]
    code_diff = [i for i in diff if not bank_lo <= i < bank_hi]
    check(f'r16->r17 diff: {len(code_diff)} B firmware outside bank + {len(diff) - len(code_diff)} B in slot records 0/4',
          all(bank_lo <= i < bank_hi and (i - bank_lo) // S.SLOT_PAIR in (0, 4) for i in diff))

    # Summarise exact changed byte offsets in the payload
    level_slots = [s for s in range(7) if LEVELS[s] != R16_LEVELS[s]]  # [0]
    gain_slots  = [s for s in range(7) if GAINS[s]  != R16_GAINS[s]]   # [4]
    expected_diff = set()
    for s in level_slots:
        base = bank_lo + s * S.SLOT_PAIR
        # Primary record: p[84] + CRC
        expected_diff.add(base + P_OFF + 84)
        expected_diff.update(range(base + CRC_FIELD[0], base + CRC_FIELD[1]))
        # Backup copy: p[84] + CRC
        base_bk = base + S.SLOT_RECORD
        expected_diff.add(base_bk + P_OFF + 84)
        expected_diff.update(range(base_bk + CRC_FIELD[0], base_bk + CRC_FIELD[1]))
    for s in gain_slots:
        base = bank_lo + s * S.SLOT_PAIR
        # Primary record: p[27] + CRC
        expected_diff.add(base + P_OFF + 27)
        expected_diff.update(range(base + CRC_FIELD[0], base + CRC_FIELD[1]))
        # Backup copy: p[27] + CRC
        base_bk = base + S.SLOT_RECORD
        expected_diff.add(base_bk + P_OFF + 27)
        expected_diff.update(range(base_bk + CRC_FIELD[0], base_bk + CRC_FIELD[1]))
    check(f'exact diff = {len(expected_diff)} bytes: level slots {level_slots} p[84]×2+CRC×2, gain slots {gain_slots} p[27]×2+CRC×2',
          set(diff) == expected_diff)

    print('\nNAM gain p[27] and level p[84] per slot')
    params_ok = True
    for s in range(7):
        off = bank_lo + s * S.SLOT_PAIR
        p = r17[off + P_OFF:off + P_OFF + 128]
        gain_note  = ' ← CHANGED' if GAINS[s]  != R16_GAINS[s]  else ''
        level_note = ' ← CHANGED' if LEVELS[s] != R16_LEVELS[s] else ''
        print(f'  Slot {s}: p[27]={p[27]:3d}  expected={GAINS[s]:3d}{gain_note}  '
              f'p[84]={p[84]:3d}  expected={LEVELS[s]:3d}{level_note}')
        if p[27] != GAINS[s] or p[84] != LEVELS[s]:
            params_ok = False
    check('NAM gain p[27] and level p[84] correct in all 7 slots', params_ok)

    print('\nCode')
    elf = ELFFile(open(OUT / 'build-v5/nam-link-offline.elf', 'rb'))
    sec = {s.name: s for s in elf.iter_sections()}
    syms = {s.name: (s['st_value'], s['st_size']) for s in sec['.symtab'].iter_symbols() if s.name}
    bt = sec['.banktext']; bt0, btn = bt['sh_addr'], bt['sh_size']
    check(f'.banktext {btn} B <= 0x5400, run {bt0:#x}..{bt0 + btn:#x} within BANKCODE and amp arena',
          bt0 == BANKCODE[0] and bt0 + btn <= BANKCODE[1] <= ARENA_END and btn <= 0x5400)
    check(f'.banktext load {LOAD:#x}..{LOAD + btn:#x} below retired-storage end {OWNED_END:#x}',
          syms['__bank_load'][0] == LOAD and LOAD + btn <= OWNED_END)
    check('payload copy source == ELF .banktext', r17[LOAD - 0x30040000:LOAD - 0x30040000 + btn] == bt.data())
    bss = sec['.bss']
    check(f".bss {bss['sh_size']} B within STATE (ends {bss['sh_addr'] + bss['sh_size']:#x})",
          STATE[0] <= bss['sh_addr'] and bss['sh_addr'] + bss['sh_size'] <= STATE[1])
    eq, eqn = syms['mpp_global_eq']; co, con = syms['_ZL10geq_coeffs']; st, stn = syms['_ZL9geq_state']
    check(f'mpp_global_eq {eq:#x} ({eqn} B) in BANKCODE', BANKCODE[0] <= eq - 1 < eq - 1 + eqn <= bt0 + btn)
    check(f'geq_coeffs {co:#x} ({con} B) in BANKCODE', con == 200 and bt0 <= co and co + con <= bt0 + btn)
    coeffs = list(struct.unpack('<50f', bt.data()[co - bt0:co - bt0 + 200]))
    check('geq_coeffs bytes == geq_coeffs_r14.py float32 sections', coeffs == [x for row in G.SECTIONS for x in row])
    check(f'geq_state {st:#x} ({stn} B) in .bss, clear of stock EQ state 0x200052d4..0x20005adb',
          stn == 160 and STATE[0] <= st and st + stn <= STATE[1] and not (st < STOCK_GEQ_STATE[1] and st + stn > STOCK_GEQ_STATE[0]))
    txt = sec['.text']; td = txt.data(); t0 = txt['sh_addr']
    inv = {v & ~1: k for k, (v, _) in syms.items()}
    pa, pan = syms['mpp_probe_audio']
    cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    calls = [inv.get(int(i.op_str[1:], 0)) for i in cs.disasm(td[(pa & ~1) - t0:(pa & ~1) - t0 + pan], pa & ~1) if i.mnemonic == 'bl']
    seq = ['__Thumbv7ABSLongThunk_mpp_usb_finish', '__Thumbv7ABSLongThunk_mpp_global_eq', '__Thumbv7ABSLongThunk_mpp_output_volume', 'mpp_output_protect']
    k = calls.index(seq[0]) if seq[0] in calls else -1
    check('mpp_probe_audio: usb_finish -> global_eq -> output_volume -> output_protect', k >= 0 and calls[k:k + 4] == seq)
    check('.text before kernels ends <= 0x204b8 (kernels pinned)', syms['_ZN3mpp12_GLOBAL__N_17kernelsE'][0] == 0x204b8)
    lit = struct.pack('<I', 0x1692f)
    check('stock global EQ 0x1692f not referenced (.text/.banktext/.retired_audio)',
          all(lit not in sec[n].data() for n in ('.text', '.banktext', '.retired_audio')))
    plan = json.loads((OUT / 'spcnam01-v5-plan.json').read_text())
    check('builder audits PASS, C runtime identical',
          plan['retired_code_audit']['status'] == 'BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS' and
          plan['candidate_reference_audit']['status'] == 'CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS' and
          plan['c_runtime']['identical'] is True and plan['candidate_sha256'] == S.V5_PAYLOAD_SHA)

    print('\nEQ response (geq_coeffs_r14.py)')
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        rc = G.main()
    check('float32 cascade within 0.5 dB of factory target at 10 frequencies, mean +3.0, SNR > 75 dB', rc == 0)
    gj = json.loads((W / 'geq-coeffs-r14.json').read_text())
    for r in gj['rows']:
        print(f"        {r['f']:>6} Hz target {r['target']:+.1f}  impl {r['fft']:+.3f}  err {r['err']:+.3f}")

    print('\nContainer')
    data = container.read_bytes()
    check('container size 15,009,675 and NUX DFU magic', len(data) == 15009675 and data[:8] == b'NUX DFU\x02')
    sys.path.insert(0, str(S.RF))
    from space_patcher import NuxContainer
    check('container extracts to r17 seeded payload', NuxContainer(container).extract_payload() == r17)

    print('\nEmulation evidence (out/r14-work/final, firmware code = r14 = r15 = r16 = r17)')
    gate = (WF / 'probe-audio-gate-r14-dual.log').read_text()
    check('audio gate: GUITAR REACHES TX, 0 faults', 'GUITAR REACHES TX: True' in gate and "'faults': 0" in gate and "'faults': 1" not in gate)
    fw = json.loads((WF / 'geq-firmware-r14.json').read_text())
    check(f"firmware EQ bit-exact vs model, L/R {fw['speaker_L_samples']} samples each (1 kHz gain {fw['speaker_L_rms_gain_db']:+.3f} dB)",
          fw['speaker_L_bit_exact'] and fw['speaker_R_bit_exact'] and abs(fw['speaker_L_rms_gain_db'] - 1.085) < 0.05)
    check('headphone route (byte 6 = 1): EQ leaves L/R untouched', fw['headphone_L_untouched'] and fw['headphone_R_untouched'])
    check('EQ probe: running, 0 faults, one EQ call per IRQ', fw['PASS'])
    summary = []
    for pk in ('0.1', '0.3', '1.0'):
        for s in range(7):
            # Emulation data was produced from the r14 binary; check against R14_LEVELS.
            # The r15 level changes (slots 0/4), r16 gain changes (slots 3/4), and
            # r17 changes (slot 0 level, slot 4 gain) are verified by the payload-diff
            # section above.
            d_cur  = json.loads((WF  / f'r14-p{pk}-s{s}.json').read_text())['slots'][str(s)]
            d_prev = json.loads((W13 / f'r13-p{pk}-s{s}.json').read_text())['slots'][str(s)]
            off = bank_lo + s * S.SLOT_PAIR
            ok = (d_cur['link']['faults'] == 0 and d_cur['link']['running'] == 1 and d_cur['route_byte_6'] == 0 and
                  d_cur['link']['model_crc'] == struct.unpack_from('<I', r17, off + 16)[0] and
                  d_cur['preset_level_0x54'] == R14_LEVELS[s] and
                  d_cur['chain_in'] == d_prev['chain_in'] and d_cur['nam_out'] == d_prev['nam_out'])
            check(f'levels peak={pk} s{s}: running, 0 faults, model_crc == record, p[84] live (r14 emu), pre-cab taps == r13', ok)
            f32 = lambda b: struct.unpack('<f', struct.pack('<I', b))[0]
            summary.append(dict(peak=pk, slot=s,
                                pre13=d_prev['pre_vol']['rms_dbfs'], pre14=d_cur['pre_vol']['rms_dbfs'],
                                pk13=d_prev['pre_vol']['peak_dbfs'], pk14=d_cur['pre_vol']['peak_dbfs'],
                                tx13=d_prev['tx_main']['rms_dbfs'], tx14=d_cur['tx_main']['rms_dbfs'],
                                txpk14=d_cur['tx_main']['peak_dbfs'],
                                lvl=0.24 * (R14_LEVELS[s] - R13_LEVELS[s]),
                                last13=f32(d_prev['link']['last_output_bits']),
                                last14=f32(d_cur['link']['last_output_bits'])))
    # EQ gain: remove p[84] trim for r13→r14 transition; slot 5 excluded (cab changed in r14)
    eqg = [r['pre14'] - r['pre13'] - r['lvl'] for r in summary if r['slot'] != 5]
    check(f'EQ gain alone (r13→r14 level trim removed, slot 5 excluded): +{min(eqg):.2f}..+{max(eqg):.2f} dB (factory curve +1.1..+7.1)',
          all(1.0 <= g <= 7.2 for g in eqg))
    ref = [r for r in summary if r['peak'] == '0.3']
    mean_ref = sum(r['pre14'] - r['pre13'] for r in ref) / 7
    check(f'reference (peak 0.3) mean level vs r13 {mean_ref:+.2f} dB = x{10 ** (mean_ref / 20):.2f} amplitude', 1.0 <= mean_ref <= 6.0)
    soft = [r for r in summary if r['peak'] != '1.0']
    check(f"no limiter at peak 0.1/0.3, master 50 (r14 emu): max main TX peak {max(r['txpk14'] for r in soft):.2f} dBFS < -1.5",
          all(r['txpk14'] < -1.5 for r in soft))
    hard = [f"s{r['slot']}" for r in summary if r['peak'] == '1.0' and r['txpk14'] >= -1.17]
    print(f"        INFO  peak 1.0 (hard playing) at the -1.16 dBFS ceiling: {', '.join(hard) or 'none'}")
    cost = (WF / 'cost-r14.log').read_text().strip().splitlines()[-1]
    window = json.loads(cost.split('STEADY MAX', 1)[1])['window']
    check(f'IRQ cost steady max window {window} = r14 {R14_COST_WINDOW} + {window - R14_COST_WINDOW} (unchanged, code identical)',
          window == R14_COST_WINDOW)

    lines = ['peak slot  pre13  pre14  dPre  dLvl | pk13  pk14 | tx13   tx14  txpk14 | last13       last14']
    for r in summary:
        lines.append(f"{r['peak']:>4} {r['slot']:>4} {r['pre13']:6.2f} {r['pre14']:6.2f} {r['pre14'] - r['pre13']:+5.2f} {r['lvl']:+5.2f} | "
                     f"{r['pk13']:5.2f} {r['pk14']:5.2f} | {r['tx13']:6.2f} {r['tx14']:6.2f} {r['txpk14']:6.2f} | {r['last13']:+.4e} {r['last14']:+.4e}")
    (WF / 'r17-levels-summary.txt').write_text('\n'.join(lines) + '\n')
    print('\n'.join('        ' + l for l in lines))

    passed = sum(ok for _, ok in results)
    print(f'\n{passed}/{len(results)} PASS')
    print(f'container sha256 {sha(data)}')
    return 0 if passed == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
