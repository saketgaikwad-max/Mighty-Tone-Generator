#!/usr/bin/env python3
"""Verify r11b against r11: CAB IR (node 9) bypassed in firmware, preset bank
unchanged.

Changes from r11 (= r10a, global-EQ call already removed):
- active_chain.hpp mpp::graph::compile() never plans node 9, exactly as if
  every preset had the CAB bypass bit p[9] |= 0x40. NAM, the other stock nodes,
  preset level, master/route and output protection are untouched.
- mpp_active_dispatch is 8 bytes shorter, so every later .banktext symbol moves
  by -8 (bank service jump 0x568a included). Nothing outside .banktext moves.
- The seeded bank region is byte-identical to r11/r10 (same cabs, levels,
  marker): p[9] still says "enabled", only the firmware ignores it.

The 98 per-slot checks are verify_r11.py's, against r11 instead of r10.

Usage: verify_r11b.py [slots=0,1]
"""
import hashlib, json, re, struct, subprocess, sys

import seed_v5_bank as S
from verify_r7_presets import LABELS, record
from verify_r10_presets import LEVELS, OUTS, CAB_HEAD, CAB_NAMES, MARKER_SITES_R9

OUT = S.HERE / 'out'
R11 = OUT / 'NGA30W_SPCNAM01_v5_seeded_r11.bin'
R11B = OUT / 'NGA30W_SPCNAM01_v5_seeded_r11b.bin'
R11P = OUT / 'spcnam01-v5-payload-seeded_r11.bin'
R11BP = OUT / 'spcnam01-v5-payload-seeded_r11b.bin'
R11U = OUT / 'r11-base/spcnam01-v5-payload.bin'      # unseeded r11
R11BU = OUT / 'r11b-base/spcnam01-v5-payload.bin'    # unseeded r11b
R11E = OUT / 'r11-base/nam-link-offline.elf'
R11BE = OUT / 'r11b-base/nam-link-offline.elf'
R11S = OUT / 'r11-base/spcnam01-v5-symbols.json'
R11BS = OUT / 'r11b-base/spcnam01-v5-symbols.json'
BUILD_LOG = OUT / 'build-r11b.log'
SIZE = 15009675
BANK_LO, BANK_HI = S.BANK_OFFSET, S.BANK_OFFSET + 0x1c000
CODE_LO, CODE_HI = 0x1f35c, 0x20730
BANKTEXT_ADDR, BANKTEXT_OFF, BANKTEXT_MAX = 0x2030f000, 0x366000, 0x5000
SHIFT = 8                                # mpp_active_dispatch shrank by 8 bytes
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


def dispatch_asm(elf):
    return subprocess.run(['xcrun', 'llvm-objdump', '-d', '--no-show-raw-insn',
                           '--triple=thumbv7em-none-eabihf', '--mcpu=cortex-m7',
                           '--disassemble-symbols=mpp_active_dispatch', str(elf)],
                          capture_output=True, text=True, check=True).stdout


def main():
    kv = dict(a.split('=') for a in sys.argv[1:] if '=' in a)
    dump = [int(s) for s in kv.get('slots', '0,1').split(',')]

    c11, c11b, p11, p11b, u11, u11b = (f.read_bytes() for f in (R11, R11B, R11P, R11BP, R11U, R11BU))
    s11, s11b = (json.loads(f.read_text()) for f in (R11S, R11BS))
    ok = True
    n = 0

    def check(cond, text):
        nonlocal ok, n
        ok &= bool(cond); n += 1
        print(f"  [{'PASS' if cond else 'FAIL'}] {text}")

    print('== container')
    check(len(c11b) == SIZE, f'r11b size {len(c11b):,} == {SIZE:,}')
    print(f'  r11b sha256         {hashlib.sha256(c11b).hexdigest()}')
    print(f'  r11b payload sha256 {hashlib.sha256(p11b).hexdigest()}')
    print(f'  r11  sha256         {hashlib.sha256(c11).hexdigest()}')

    for s in dump:
        print(f'\n== slot {s} preset (record bytes 128..255)')
        p = record(p11b, s)[128:256]
        q = record(p11, s)[128:256]
        for i in range(128):
            ch = chr(p[i]) if 32 <= p[i] < 127 and 100 <= i <= 115 else ''
            diff = f'   (r11 0x{q[i]:02x}/{q[i]})' if p[i] != q[i] else ''
            print(f'  p[{i:3d}] 0x{i:02X} = {p[i]:3d} 0x{p[i]:02X} {ch:1s}  {LABELS.get(i, "")}{diff}')

    print('\n== per-slot checks (bank identical to r11; the cab bypass is firmware-only)')
    stray = []
    for s in range(7):
        rec = record(p11b, s)
        e = rec[128:256]
        old = record(p11, s)[128:256]

        check(S.validate_against_v5(bytes(rec), s) and rec == record(p11b, s, 1),
              f'slot {s}: V5 Bank::valid() replica, backup copy identical')
        check(e[125] == 78 and e[126] == 1 and e[127] == 7
              and e[33] == 50 and e[34] == 50 and e[35] == 7,
              f'slot {s}: marker p[0x7D]={e[125]} p[0x7E]={e[126]} (p[0x7F]={e[127]}); '
              f'p[33..35]={list(e[33:36])} (stock 50,50,7)')
        check(tuple(e[27:32]) == S.NAM_DEFAULTS[:5] and e[32] == OUTS[s] <= 96,
              f'slot {s}: NAM p[27..32]={list(e[27:33])}, out p[32]={e[32]} (expected {OUTS[s]}, <=96)')
        check(e[9] == CAB_HEAD[s],
              f'slot {s}: cab p[9]=0x{e[9]:02x} (expected 0x{CAB_HEAD[s]:02x} = {CAB_NAMES[s]}; ignored by r11b firmware)')
        check(e[9] & 0x40 == 0,
              f'slot {s}: cab p[9]=0x{e[9]:02x} bank bypass flag clear (r11b bypasses in code, not in data)')
        check(1 <= (e[9] & 0x3f) <= 34,
              f'slot {s}: cab model (p[9]&0x3f)={(e[9] & 0x3f)} in 1..34')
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
        check(rec == record(p11, s),
              f'slot {s}: whole 8 KB record (header, preset, model, FX13, CRC) identical to r11')
        stray += [(s, i) for i in range(128) if e[i] != old[i]]

    check(not stray, f'no r11->r11b preset byte changes (stray: {stray})')

    print('\n== r11 -> r11b code diff')
    pd = [i for i in range(len(p11)) if p11[i] != p11b[i]]
    check(len(p11) == len(p11b), 'payload sizes equal')
    check(pd and p11[BANK_LO:BANK_HI] == p11b[BANK_LO:BANK_HI]
          and not any(BANK_LO <= i < BANK_HI for i in pd),
          f'payload: {len(pd)} bytes differ ({hex(pd[0])}..{hex(pd[-1])}), none in the '
          f'preset bank {hex(BANK_LO)}..{hex(BANK_HI)} (bank byte-identical to r11)')
    a11, b11 = banktext(R11E)
    a11b, b11b = banktext(R11BE)
    check(a11 == a11b == BANKTEXT_ADDR and len(b11b) == len(b11) - SHIFT and len(b11b) <= BANKTEXT_MAX,
          f'.banktext at {hex(a11b)}: {len(b11b)} B (r11 {len(b11)} B, -{SHIFT}), within 0x{BANKTEXT_MAX:x}')
    check(u11b[BANKTEXT_OFF:BANKTEXT_OFF + len(b11b)] == b11b,
          f'unseeded r11b payload carries the ELF .banktext at {hex(BANKTEXT_OFF)}')
    moved = {k for k in s11 if k in s11b and s11[k] != s11b[k]}
    disp = int(s11['mpp_active_dispatch'], 16)
    check(s11.keys() == s11b.keys() and moved and all(
              int(s11[k], 16) - int(s11b[k], 16) == SHIFT and int(s11[k], 16) > disp for k in moved),
          f'symbols: {len(moved)} moved, every one by -{SHIFT} and located after mpp_active_dispatch '
          f'{hex(disp)}; earlier symbols unchanged')
    # Outside .banktext only references to moved symbols may change: literal
    # words (-8) or movw imm8 fields (-8 at bit 16 of the little-endian word).
    words = sorted({i & ~3 for i in pd if not BANKTEXT_OFF <= i < BANKTEXT_OFF + len(b11)})
    bad = [hex(w) for w in words
           if struct.unpack_from('<I', p11, w)[0] - struct.unpack_from('<I', p11b, w)[0] not in (SHIFT, SHIFT << 16)]
    check(words and words[0] == 0x5690 and not bad,
          f'outside .banktext: {len(words)} words differ (0x568a jump literal + .text/.retired_audio '
          f'references), each a -{SHIFT} relocation (stray: {bad})')
    check(all(p11[m] == p11b[m - SHIFT] for m in MARKER_SITES_R9),
          f'12 r9 NAM-marker BANKCODE bytes intact, each moved by -{SHIFT}')
    log = json.loads(BUILD_LOG.read_text())
    jumps = {j['site']: j['pc_loaded'] for j in log['jumps']}
    check(log['audit'] == 'BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS'
          and log['candidate_audit'] == 'CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS'
          and log['crt_identical'] is True and len(jumps) == 6
          and int(jumps['0x568a'], 16) == int(s11b['mpp_bank_service'], 16)
          and log['payload_sha256'] == hashlib.sha256(u11b).hexdigest(),
          f'builder: both audits PASS, CRT identical, 6 jumps, 0x568a -> mpp_bank_service {jumps["0x568a"]}')
    asm11, asm11b = dispatch_asm(R11E), dispatch_asm(R11BE)
    pat = r'cmp(?:\.w)?\s+\w+, #0x9\n[^\n]*\tbeq\t'
    k11, k11b = len(re.findall(pat, asm11)), len(re.findall(pat, asm11b))
    check(k11b == k11 + 1 and re.search(r'cmp\.w\tr12, #0x9\n[^\n]*\tbeq\t[^\n]*\n[^\n]*ldrb\.w', asm11b),
          f'mpp_active_dispatch: one extra "cmp #9; beq" before the p[id] bypass-bit load '
          f'(r11 {k11}, r11b {k11b}): node 9 never enters the plan')

    sys.path.insert(0, str(S.RF))
    from space_patcher import NuxContainer
    check(NuxContainer(R11).extract_payload() == p11
          and NuxContainer(R11B).extract_payload() == p11b,
          'containers extract to the r11 / r11b seeded payloads')
    cd = [i for i in range(len(c11)) if c11[i] != c11b[i]]
    check(cd == sorted(NuxContainer.payload_offset_to_file(i) for i in pd),
          f'container: {len(cd)} bytes differ, exactly the payload diff mapped through page layout')
    lit = [hex(m.start()) for m in re.finditer(re.escape(EQ_LITERAL), p11b[CODE_LO:CODE_HI])]
    check(not lit, f'global-EQ fn pointer 0x1692f still absent from r11b .text (found {lit})')
    check(p11b[0x24407:0x2440b] == SYSEX_ID4 and s11b['mpp_probe_query'] == s11['mpp_probe_query'] == '0x2030f105',
          f'SysEx id 4 handler A word 0x24407 = {p11b[0x24407:0x2440b].hex()} (mpp_probe_query unmoved)')

    print(f'\n{n} checks: ' + ('ALL CHECKS PASS' if ok else 'CHECKS FAILED'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
