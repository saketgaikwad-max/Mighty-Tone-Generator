#!/usr/bin/env python3
"""Verify r12 against r11 (= r10a, the image on the amp): NAM makeup, preset
level recalibration, narrowed listen-settle scan; cab IR enabled.

Changes from r11:
- stock_chain_firmware.cpp mpp_stock_amp_process: the raw capture output is
  multiplied by kNamMakeupGain = 2.5 (+7.96 dB) before mpp_nam_output (wet only).
- listening.cpp mpp_listen_prepare: only p[1..10] (node heads) and p[88..98]
  (route, chain order) arm the 200 ms settle; parameter bytes 11..87 no longer mute.
- active_chain.hpp: the r11b CAB-bypass diagnostic is not present (node 9 planned
  whenever p[9] has no bypass bit), i.e. identical to r11.
- seed_v5_bank.py: p[84] = 62/31/51/54/34/78/47 (r11: 87/40/78/89/46/56/70).
  Every other preset/record byte except the record CRC is identical to r11.

Emulation evidence (out/r12-work/) is checked too: level JSONs, audio gate,
settle probe for r12 and r10a.

Usage: verify_r12.py [slots=0,5]
"""
import hashlib, json, re, struct, subprocess, sys

import seed_v5_bank as S
from verify_r7_presets import LABELS, record
from verify_r10_presets import LEVELS as LEVELS_R11, OUTS, CAB_HEAD, CAB_NAMES, MARKER_SITES_R9

OUT = S.HERE / 'out'
W = OUT / 'r12-work'
R11 = OUT / 'NGA30W_SPCNAM01_v5_seeded_r11.bin'
R12 = OUT / 'NGA30W_SPCNAM01_v5_seeded_r12.bin'
R11P = OUT / 'spcnam01-v5-payload-seeded_r11.bin'
R12P = OUT / 'spcnam01-v5-payload-seeded_r12.bin'
R11U = OUT / 'r11-base/spcnam01-v5-payload.bin'
R12U = OUT / 'r12-base/spcnam01-v5-payload.bin'
R11E = OUT / 'r11-base/nam-link-offline.elf'
R12E = OUT / 'r12-base/nam-link-offline.elf'
R11S = OUT / 'r11-base/spcnam01-v5-symbols.json'
R12S = OUT / 'r12-base/spcnam01-v5-symbols.json'
BUILD_LOG = OUT / 'build-r12.log'
SIZE = 15009675
LEVELS = (62, 31, 51, 54, 34, 78, 47)
TARGET = -12.4
SHIFT = 0x1c
BANK_LO, BANK_HI = S.BANK_OFFSET, S.BANK_OFFSET + 0x1c000
CODE_LO, CODE_HI = 0x1f35c, 0x20730
BANKTEXT_ADDR, BANKTEXT_OFF, BANKTEXT_MAX = 0x2030f000, 0x366000, 0x5000
EQ_LITERAL = bytes.fromhex('2f690100')   # Thumb 0x1692f
SYSEX_ID4 = bytes.fromhex('05f13020')    # mpp_probe_query 0x2030f105

LABELS = dict(LABELS)
LABELS[9] = 'CAB head (model | bypass_bit)'


def banktext(elf):
    b = elf.read_bytes()
    shoff, = struct.unpack_from('<I', b, 0x20)
    size, num, strndx = struct.unpack_from('<HHH', b, 0x2e)
    sh = [struct.unpack_from('<10I', b, shoff + i * size) for i in range(num)]
    names = sh[strndx][4]
    for s in sh:
        if b[names + s[0]:b.index(b'\0', names + s[0])] == b'.banktext':
            return s[3], b[s[4]:s[4] + s[5]]


def asm(elf, sym):
    return subprocess.run(['xcrun', 'llvm-objdump', '-d', '--no-show-raw-insn',
                           '--triple=thumbv7em-none-eabihf', '--mcpu=cortex-m7',
                           f'--disassemble-symbols={sym}', str(elf)],
                          capture_output=True, text=True, check=True).stdout


def main():
    kv = dict(a.split('=') for a in sys.argv[1:] if '=' in a)
    dump = [int(s) for s in kv.get('slots', '0,5').split(',')]
    c11, c12, p11, p12, u11, u12 = (f.read_bytes() for f in (R11, R12, R11P, R12P, R11U, R12U))
    s11, s12 = (json.loads(f.read_text()) for f in (R11S, R12S))
    ok = True
    n = 0

    def check(cond, text):
        nonlocal ok, n
        ok &= bool(cond); n += 1
        print(f"  [{'PASS' if cond else 'FAIL'}] {text}")

    print('== container')
    check(len(c12) == SIZE, f'r12 size {len(c12):,} == {SIZE:,}')
    print(f'  r12 sha256         {hashlib.sha256(c12).hexdigest()}')
    print(f'  r12 payload sha256 {hashlib.sha256(p12).hexdigest()}')
    print(f'  r11 sha256         {hashlib.sha256(c11).hexdigest()}')

    for s in dump:
        print(f'\n== slot {s} preset (record bytes 128..255)')
        p = record(p12, s)[128:256]
        q = record(p11, s)[128:256]
        for i in range(128):
            ch = chr(p[i]) if 32 <= p[i] < 127 and 100 <= i <= 115 else ''
            diff = f'   (r11 0x{q[i]:02x}/{q[i]})' if p[i] != q[i] else ''
            print(f'  p[{i:3d}] 0x{i:02X} = {p[i]:3d} 0x{p[i]:02X} {ch:1s}  {LABELS.get(i, "")}{diff}')

    print('\n== per-slot checks')
    stray = []
    for s in range(7):
        rec = record(p12, s)
        old = record(p11, s)
        e, f = rec[128:256], old[128:256]
        check(S.validate_against_v5(bytes(rec), s) and rec == record(p12, s, 1),
              f'slot {s}: V5 Bank::valid() replica, backup copy identical')
        check(e[125] == 78 and e[126] == 1 and e[127] == 7 and tuple(e[33:36]) == (50, 50, 7),
              f'slot {s}: marker p[0x7D..0x7F]={list(e[125:128])}, p[33..35]={list(e[33:36])}')
        check(tuple(e[27:32]) == S.NAM_DEFAULTS[:5] and e[32] == OUTS[s] == 48,
              f'slot {s}: NAM p[27..32]={list(e[27:33])} (defaults, out 0 dB)')
        check(e[9] == CAB_HEAD[s] and e[9] & 0x40 == 0 and tuple(e[75:81]) == S.CAB_PARAMS,
              f'slot {s}: cab p[9]=0x{e[9]:02x} {CAB_NAMES[s]} enabled, params {list(e[75:81])}')
        check(e[84] == LEVELS[s] and f[84] == LEVELS_R11[s],
              f'slot {s}: preset level p[84]={e[84]} (r11 {f[84]}, {(e[84] - f[84]) * 0.24:+.2f} dB)')
        check(e[3] == 0x01 and e[4] == 0x41 and e[8] == 0x41 and e[89] == 0
              and list(e[90:99]) == list(range(1, 10)) and e[99] == 10,
              f'slot {s}: NAM on, EQ/RVB bypassed, chain {list(e[89:100])}')
        same = all(rec[i] == old[i] for i in range(8192) if i != 128 + 84 and not 8184 <= i < 8188)
        check(same, f'slot {s}: 8 KB record identical to r11 except p[84] and the record CRC')
        stray += [(s, i) for i in range(128) if e[i] != f[i] and i != 84]
    check(not stray, f'no r11->r12 preset byte change outside p[84] (stray: {stray})')

    print('\n== r11 -> r12 code diff')
    pd = [i for i in range(len(p11)) if p11[i] != p12[i]]
    bank = [i for i in pd if BANK_LO <= i < BANK_HI]
    check(len(p11) == len(p12), 'payload sizes equal')
    check(len(bank) <= 7 * 2 * 5,
          f'bank: {len(bank)} bytes differ (<= 7 slots x 2 copies x (p[84] + 4 CRC bytes))')
    a11, b11 = banktext(R11E)
    a12, b12 = banktext(R12E)
    check(a11 == a12 == BANKTEXT_ADDR and len(b12) == len(b11) <= BANKTEXT_MAX,
          f'.banktext at {hex(a12)}: {len(b12)} B, same size as r11, within 0x{BANKTEXT_MAX:x}')
    check(u12[BANKTEXT_OFF:BANKTEXT_OFF + len(b12)] == b12,
          f'unseeded r12 payload carries the ELF .banktext at {hex(BANKTEXT_OFF)}')
    moved = {k for k in s11 if s11[k] != s12.get(k)}
    check(s11.keys() == s12.keys() and moved == {'mpp_probe_audio', 'mpp_stock_preset_select',
                                                  'mpp_link_irq', 'mpp_irq_page'}
          and all(int(s12[k], 16) - int(s11[k], 16) == SHIFT for k in moved),
          f'symbols: exactly {sorted(moved)} moved, each by +0x{SHIFT:x} (mpp_stock_amp_process grew)')
    bwords = sorted({i & ~3 for i in pd if BANKTEXT_OFF <= i < BANKTEXT_OFF + len(b11)})
    # Literal words (+0x1c) or thunk movw imm8 fields (+0x1c at bit 16 of the LE word).
    bad = [hex(w) for w in bwords
           if struct.unpack_from('<I', p12, w)[0] - struct.unpack_from('<I', p11, w)[0] not in (SHIFT, SHIFT << 16)]
    check(not bad, f'.banktext: {len(bwords)} words differ, each a +0x{SHIFT:x} relocation (stray: {bad})')
    check(all(p11[m] == p12[m] for m in MARKER_SITES_R9), '12 r9 NAM-marker BANKCODE bytes unchanged')
    log = json.loads(BUILD_LOG.read_text())
    jumps = {j['site']: j['pc_loaded'] for j in log['jumps']}
    check(log['audit'] == 'BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS'
          and log['candidate_audit'] == 'CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS'
          and log['crt_identical'] is True and len(jumps) == 6
          and int(jumps['0x73d0'], 16) == int(s12['mpp_stock_preset_select'], 16)
          and int(jumps['0x568a'], 16) == int(s12['mpp_bank_service'], 16)
          and log['payload_sha256'] == hashlib.sha256(u12).hexdigest(),
          f'builder: both audits PASS, CRT identical, 6 jumps (0x73d0 -> {jumps["0x73d0"]}, '
          f'0x568a -> {jumps["0x568a"]})')
    amp = asm(R12E, 'mpp_stock_amp_process')
    check(re.search(r'A2Lite7process[^\n]*\n[^\n]*vmov\.f32\ts0, #2\.5', amp)
          and re.search(r'vmul\.f32\ts2, s2, s0', amp) and 'mpp_nam_output' in amp,
          'mpp_stock_amp_process: A2Lite::process -> vmul x2.5 on the 8 output samples -> mpp_nam_output')
    check('#2.5' not in asm(R11E, 'mpp_stock_amp_process'), 'r11 mpp_stock_amp_process had no makeup')
    lp = asm(R12E, 'mpp_listen_prepare')
    check(re.search(r'sub\.w\tr\d, r\d, #0xb\n[^\n]*cmp\tr\d, #0x4d\n[^\n]*\tblo\t', lp)
          and '#0x54' not in lp,
          'mpp_listen_prepare: bytes 11..87 skipped (i-11 < 77), old 27..35/84 mask gone')
    da11, da12 = asm(R11E, 'mpp_active_dispatch'), asm(R12E, 'mpp_active_dispatch')
    pat = r'cmp(?:\.w)?\s+\w+, #0x9\n[^\n]*\tbeq\t'
    check(len(re.findall(pat, da12)) == len(re.findall(pat, da11)),
          'mpp_active_dispatch: no r11b "cmp #9; beq" (CAB node planned normally, as r11)')

    sys.path.insert(0, str(S.RF))
    from space_patcher import NuxContainer
    check(NuxContainer(R12).extract_payload() == p12, 'r12 container extracts to the r12 seeded payload')
    cd = [i for i in range(len(c11)) if c11[i] != c12[i]]
    check(cd == sorted(NuxContainer.payload_offset_to_file(i) for i in pd),
          f'container: {len(cd)} bytes differ, exactly the payload diff mapped through page layout')
    lit = [hex(m.start()) for m in re.finditer(re.escape(EQ_LITERAL), p12[CODE_LO:CODE_HI])]
    check(not lit, f'global-EQ fn pointer 0x1692f absent from r12 .text (found {lit})')
    check(p12[0x24407:0x2440b] == SYSEX_ID4 and s12['mpp_probe_query'] == '0x2030f105',
          f'SysEx id 4 handler word 0x24407 = {p12[0x24407:0x2440b].hex()}')

    print('\n== emulation evidence (out/r12-work)')
    for peak in ('0.1', '0.3', '1.0'):
        rows = [json.loads((W / f'r12-p{peak}-s{s}.json').read_text())['slots'][str(s)] for s in range(7)]
        pv = [r['pre_vol']['rms_dbfs'] for r in rows]
        faults = [r['link']['faults'] for r in rows]
        lv = [r['preset_level_0x54'] for r in rows]
        if peak == '0.3':
            check(max(abs(v - TARGET) for v in pv) <= 0.25 and not any(faults) and tuple(lv) == LEVELS,
                  f'peak 0.3: pre-volume {pv}, all within 0.25 dB of {TARGET}, spread '
                  f'{max(pv) - min(pv):.2f} dB, 0 faults')
        else:
            check(not any(faults) and all(r['link']['running'] == 1 for r in rows),
                  f'peak {peak}: 0 faults, running; spread {max(pv) - min(pv):.2f} dB (capture character)')
    gate = json.loads((W / 'probe-audio-gate-r12-dual.json').read_text())
    check(gate['guitar_reaches_tx'] and not any(b['faults'] for b in gate['irq_blocks']),
          f'probe_audio_gate input=dual: guitar reaches TX, 0 faults in {len(gate["irq_blocks"])} blocks')
    for img in ('r12', 'r10a'):
        for ed in ('param_reverb', 'param_cab', 'param_delay', 'head_reverb', 'chain_swap'):
            r = json.loads((W / f'settle-{img}-{ed}.json').read_text())['results'][0]
            muted = r['listen_warm_max_after'] > 0
            expect = img == 'r10a' or not ed.startswith('param')
            check(muted == expect and r['faults'] == 0 and r['silent_blocks_before'] == 0,
                  f'settle {img} {ed}: {"mutes" if muted else "no mute"} '
                  f'(silent {r["silent_blocks_after"]} of 400 watched blocks), expected '
                  f'{"mute" if expect else "no mute"}, 0 faults')

    print(f'\n{n} checks: ' + ('ALL CHECKS PASS' if ok else 'CHECKS FAILED'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
