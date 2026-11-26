#!/usr/bin/env python3
"""r14 verification: r13 + fixed factory software global EQ (mpp_global_eq), BANKCODE 0x5400,
cab corrections (slots 1/2/5) and limiter level trims (slots 0/5).

Checks the r13 inputs are untouched, confines the bank diff to p[9]/p[84] and record CRCs
of the changed slots, audits the new code's placement (BANKCODE/.bss bounds, coefficient
bytes, call order before mpp_output_volume, no stock 0x1692f), re-runs the EQ response
check, and reads the r14 emulation evidence in out/r14-work/final/ against r13's.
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
W, W13 = OUT / 'r14-work', OUT / 'r13-work'
WF = W / 'final'
CABS = (3, 15, 11, 7, 13, 34, 18)
LEVELS = (50, 31, 51, 54, 34, 66, 47)
R13_CABS = (3, 2, 2, 7, 13, 1, 18)
R13_LEVELS = (62, 31, 51, 54, 34, 78, 47)
P_OFF = 128  # preset bytes p[0..127] within a slot record
CRC_FIELD = (8184, 8188)

R13_UNSEEDED_SHA = '8a16ed603c69b099525286e884dc15fd9cb97338ab41267e2dbdef0782f5df92'
R13_SEEDED_SHA = '61c15a7d77158b3917a73b0a9966fc4dd98650e4fa736104829b24d468f8192b'
R13_CONTAINER_SHA = '279ef8c15492b24324523080e60473dbffd99fe442e2718bfaa47b4cac564e66'
R14_UNSEEDED_SHA = 'bf72f737a3d954f9e172caa3c3bcbc632639ccb660cd563021c3f33b1861bf4e'
R13_COST_WINDOW = 74164
BANKCODE = (0x2030f000, 0x20314400); LOAD = 0x303a6000; OWNED_END = 0x303ac000; ARENA_END = 0x2031b000
STATE = (0x202e4020, 0x2030f000); STOCK_GEQ_STATE = (0x200052d4, 0x20005adc)

results = []


def check(name, ok):
    results.append((name, bool(ok)))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    unseeded = (OUT / 'spcnam01-v5-payload.bin').read_bytes()
    r13 = (OUT / 'spcnam01-v5-payload-seeded_r13.bin').read_bytes()
    r14 = (OUT / 'spcnam01-v5-payload-seeded_r14.bin').read_bytes()
    r13_unseeded = (W / 'r13-prebuild/spcnam01-v5-payload.bin').read_bytes()
    container = OUT / 'NGA30W_SPCNAM01_v5_seeded_r14.bin'
    bank_lo, bank_hi = S.BANK_OFFSET, S.BANK_OFFSET + (S.BANK_END - S.BANK)

    print('Inputs')
    check('r13 unseeded payload archived (8a16ed60)', sha(r13_unseeded) == R13_UNSEEDED_SHA)
    check('r13 seeded payload unchanged (61c15a7d)', sha(r13) == R13_SEEDED_SHA)
    check('r13 container unchanged (279ef8c1)', sha((OUT / 'NGA30W_SPCNAM01_v5_seeded_r13.bin').read_bytes()) == R13_CONTAINER_SHA)
    check('unseeded payload is r14 (bf72f737) = seeder pin', sha(unseeded) == R14_UNSEEDED_SHA == S.V5_PAYLOAD_SHA)
    check('payload sizes equal', len(unseeded) == len(r13) == len(r14))

    print('\nPayload diff')
    check('r14 outside bank == r14 unseeded firmware', r14[:bank_lo] == unseeded[:bank_lo] and r14[bank_hi:] == unseeded[bank_hi:])
    for s in range(7):
        off = bank_lo + s * S.SLOT_PAIR
        rec, backup = r14[off:off + S.SLOT_RECORD], r14[off + S.SLOT_RECORD:off + S.SLOT_PAIR]
        p = rec[P_OFF:P_OFF + 128]
        allowed = set()
        if CABS[s] != R13_CABS[s]:
            allowed.add(P_OFF + 9)
        if LEVELS[s] != R13_LEVELS[s]:
            allowed.add(P_OFF + 84)
        if allowed:
            allowed.update(range(*CRC_FIELD))
        d = {i for i in range(S.SLOT_RECORD) if rec[i] != r13[off + i]}
        check(f's{s} p[9]={CABS[s]} (no bypass) p[84]={LEVELS[s]}, Bank::valid(), backup identical, '
              f'diff vs r13 only {sorted(d - set(range(*CRC_FIELD)))} + CRC',
              p[9] == CABS[s] and p[84] == LEVELS[s] and S.validate_against_v5(rec, s) and rec == backup and d <= allowed
              and (d == allowed if allowed else not d))
    diff = [i for i in range(len(r14)) if r14[i] != r13[i]]
    lo_d, hi_d = min(diff), max(diff)
    code_diff = [i for i in diff if not bank_lo <= i < bank_hi]
    check(f'r13->r14 diff: {len(code_diff)} B firmware outside the bank + {len(diff) - len(code_diff)} B in slot records 0/1/2/5',
          all(not bank_lo <= i < bank_hi or (i - bank_lo) // S.SLOT_PAIR in (0, 1, 2, 5) for i in diff))

    print('\nCode')
    elf = ELFFile(open(OUT / 'build-v5/nam-link-offline.elf', 'rb'))
    sec = {s.name: s for s in elf.iter_sections()}
    syms = {s.name: (s['st_value'], s['st_size']) for s in sec['.symtab'].iter_symbols() if s.name}
    bt = sec['.banktext']; bt0, btn = bt['sh_addr'], bt['sh_size']
    check(f'.banktext {btn} B <= 0x5400, run {bt0:#x}..{bt0 + btn:#x} within BANKCODE and amp arena',
          bt0 == BANKCODE[0] and bt0 + btn <= BANKCODE[1] <= ARENA_END and btn <= 0x5400)
    check(f'.banktext load {LOAD:#x}..{LOAD + btn:#x} below retired-storage end {OWNED_END:#x}',
          syms['__bank_load'][0] == LOAD and LOAD + btn <= OWNED_END)
    check('payload copy source == ELF .banktext', r14[LOAD - 0x30040000:LOAD - 0x30040000 + btn] == bt.data())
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
          plan['c_runtime']['identical'] is True and plan['candidate_sha256'] == R14_UNSEEDED_SHA)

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
    check('container extracts to r14 seeded payload', NuxContainer(container).extract_payload() == r14)

    print('\nEmulation evidence (out/r14-work/final, final seed)')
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
            d14 = json.loads((WF / f'r14-p{pk}-s{s}.json').read_text())['slots'][str(s)]
            d13 = json.loads((W13 / f'r13-p{pk}-s{s}.json').read_text())['slots'][str(s)]
            off = bank_lo + s * S.SLOT_PAIR
            ok = (d14['link']['faults'] == 0 and d14['link']['running'] == 1 and d14['route_byte_6'] == 0 and
                  d14['link']['model_crc'] == struct.unpack_from('<I', r14, off + 16)[0] and
                  d14['preset_level_0x54'] == LEVELS[s] and
                  d14['chain_in'] == d13['chain_in'] and d14['nam_out'] == d13['nam_out'])
            check(f'levels peak={pk} s{s}: running, 0 faults, model_crc == record, p[84] live, pre-cab taps == r13', ok)
            f32 = lambda b: struct.unpack('<f', struct.pack('<I', b))[0]
            summary.append(dict(peak=pk, slot=s, pre13=d13['pre_vol']['rms_dbfs'], pre14=d14['pre_vol']['rms_dbfs'],
                                pk13=d13['pre_vol']['peak_dbfs'], pk14=d14['pre_vol']['peak_dbfs'],
                                tx13=d13['tx_main']['rms_dbfs'], tx14=d14['tx_main']['rms_dbfs'],
                                txpk14=d14['tx_main']['peak_dbfs'],
                                lvl=0.24 * (LEVELS[s] - R13_LEVELS[s]),
                                last13=f32(d13['link']['last_output_bits']), last14=f32(d14['link']['last_output_bits'])))
    # EQ gain alone: remove the p[84] trim; slot 5's cab change (JZ120 -> M-D45) is modelled
    # by the emulator, so it is excluded. Slots 1/2 cab changes are not modelled (pre_vol
    # bit-identical to the pre-change seed in out/r14-work/cab), so they stay comparable.
    eqg = [r['pre14'] - r['pre13'] - r['lvl'] for r in summary if r['slot'] != 5]
    check(f'EQ gain alone (level trim removed, slot 5 excluded): +{min(eqg):.2f}..+{max(eqg):.2f} dB (factory curve +1.1..+7.1)',
          all(1.0 <= g <= 7.2 for g in eqg))
    ref = [r for r in summary if r['peak'] == '0.3']
    mean_ref = sum(r['pre14'] - r['pre13'] for r in ref) / 7
    check(f'reference (peak 0.3) mean level vs r13 {mean_ref:+.2f} dB = x{10 ** (mean_ref / 20):.2f} amplitude', 1.0 <= mean_ref <= 6.0)
    soft = [r for r in summary if r['peak'] != '1.0']
    check(f"no limiter at peak 0.1/0.3, master 50: max main TX peak {max(r['txpk14'] for r in soft):.2f} dBFS < -1.16",
          all(r['txpk14'] < -1.5 for r in soft))
    hard = [f"s{r['slot']}" for r in summary if r['peak'] == '1.0' and r['txpk14'] >= -1.17]
    print(f"        INFO  peak 1.0 (hard playing) at the -1.16 dBFS ceiling: {', '.join(hard) or 'none'}")
    cost = (WF / 'cost-r14.log').read_text().strip().splitlines()[-1]
    window = json.loads(cost.split('STEADY MAX', 1)[1])['window']
    check(f'IRQ cost steady max window {window} = r13 {R13_COST_WINDOW} + {window - R13_COST_WINDOW} (< 5,700 stock EQ)',
          0 < window - R13_COST_WINDOW < 5700)
    lines = ['peak slot  pre13  pre14  dPre  dLvl | pk13  pk14 | tx13   tx14  txpk14 | last13       last14']
    for r in summary:
        lines.append(f"{r['peak']:>4} {r['slot']:>4} {r['pre13']:6.2f} {r['pre14']:6.2f} {r['pre14'] - r['pre13']:+5.2f} {r['lvl']:+5.2f} | "
                     f"{r['pk13']:5.2f} {r['pk14']:5.2f} | {r['tx13']:6.2f} {r['tx14']:6.2f} {r['txpk14']:6.2f} | {r['last13']:+.4e} {r['last14']:+.4e}")
    (WF / 'r14-levels-summary.txt').write_text('\n'.join(lines) + '\n')
    print('\n'.join('        ' + l for l in lines))

    passed = sum(ok for _, ok in results)
    print(f'\n{passed}/{len(results)} PASS')
    print(f'container sha256 {sha(data)}')
    return 0 if passed == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
