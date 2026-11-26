#!/usr/bin/env python3
"""Verify the r9 seeded bank against r8: NAM marker moved to p[0x7D..0x7E], p[33..34]
restored to the stock AMP P7-P8 values, levels and code otherwise identical.

The 93 checks mirror verify_r8_presets.py; the r9 code checks follow them.

Usage: verify_r9_presets.py [slots=0,5]
"""
import hashlib, sys

import seed_v5_bank as S
from verify_r7_presets import LABELS, record

OUT = S.HERE / 'out'
R8 = OUT / 'NGA30W_SPCNAM01_v5_seeded_r8.bin'
R9 = OUT / 'NGA30W_SPCNAM01_v5_seeded_r9.bin'
R8P = OUT / 'spcnam01-v5-payload-seeded_r8.bin'
R9P = OUT / 'spcnam01-v5-payload-seeded_r9.bin'
R6U = OUT / 'r8-base/spcnam01-v5-payload.bin'   # unseeded r6 payload used by r7/r8
R9U = OUT / 'spcnam01-v5-payload.bin'           # unseeded r9 payload
SIZE = 15009675
LEVELS = (87, 40, 78, 89, 46, 56, 70)   # p[84]
OUTS = (48, 48, 48, 48, 48, 48, 48)     # p[32]
CAB_HEAD = (0x01, 0x01, 0x01, 0x01, 0x01, 0x41, 0x01)
CHANGED = {33, 34, 125, 126}
R6_HOOKS = {
    'global EQ call block 0x201dc..0x201fa': (0x201dc, 0x201fb - 0x201dc),
    'EQ fn-pointer literal 0x202ac': (0x202ac, 4),
    'SysEx id 4 handler A word 0x24407': (0x24407, 4),
}
# BANKCODE immediates of ldrb/strb [rN, #imm]: record() 3, decode() 2, mpp_nam_query 7.
MARKER_SITES = {
    0x366a44: (0x21, 0x7d), 0x366a4c: (0x22, 0x7e), 0x366a56: (0x23, 0x7f),
    0x366a9a: (0x21, 0x7d), 0x366aa2: (0x22, 0x7e),
    0x36706e: (0x21, 0x7d), 0x367076: (0x22, 0x7e), 0x367088: (0x23, 0x7f),
    0x36708e: (0x21, 0x7d), 0x367094: (0x22, 0x7e), 0x3670b6: (0x21, 0x7d), 0x3670ba: (0x22, 0x7e),
}
LABELS = dict(LABELS)
LABELS[33], LABELS[34], LABELS[35] = 'AMP P7 (CC 29)', 'AMP P8 (CC 30)', 'EQ count'
LABELS[125], LABELS[126], LABELS[127] = "V5 NAM marker 'N'", 'V5 NAM mode (1 controls, 2 +rec)', 'V5 record level if mode 2'


def main():
    kv = dict(a.split('=') for a in sys.argv[1:] if '=' in a)
    dump = [int(s) for s in kv.get('slots', '0,5').split(',')]
    c8, c9, p8, p9, u6, u9 = (f.read_bytes() for f in (R8, R9, R8P, R9P, R6U, R9U))
    ok = True
    n = 0
    def check(cond, text):
        nonlocal ok, n
        ok &= bool(cond); n += 1
        print(f"  [{'PASS' if cond else 'FAIL'}] {text}")

    print('== container')
    check(len(c9) == SIZE, f'r9 size {len(c9):,} == {SIZE:,}')
    print(f'  r9 sha256 {hashlib.sha256(c9).hexdigest()}')
    print(f'  r9 payload sha256 {hashlib.sha256(p9).hexdigest()}')
    print(f'  r8 sha256 {hashlib.sha256(c8).hexdigest()}')

    for s in dump:
        print(f'\n== slot {s} preset (record bytes 128..255)')
        p = record(p9, s)[128:256]
        q = record(p8, s)[128:256]
        for i in range(128):
            ch = chr(p[i]) if 32 <= p[i] < 127 and 100 <= i <= 115 else ''
            diff = f'   (r8 {q[i]})' if p[i] != q[i] else ''
            print(f'  p[{i:3d}] 0x{i:02X} = {p[i]:3d} 0x{p[i]:02X} {ch:1s}  {LABELS[i]}{diff}')

    print('\n== per-slot checks')
    stray = []
    for s in range(7):
        rec = record(p9, s)
        e = rec[128:256]
        old = record(p8, s)[128:256]
        check(S.validate_against_v5(bytes(rec), s) and rec == record(p9, s, 1),
              f'slot {s}: V5 Bank::valid() replica, backup copy identical')
        check(e[125] == 78 and e[126] == 1 and e[127] == 7 and e[33] == 50 and e[34] == 50 and e[35] == 7,
              f'slot {s}: marker p[0x7D]={e[125]} p[0x7E]={e[126]} (p[0x7F]={e[127]}); '
              f'p[33..35]={list(e[33:36])} (stock 50,50,7)')
        check(tuple(e[27:32]) == S.NAM_DEFAULTS[:5] and e[32] == OUTS[s] <= 96,
              f'slot {s}: NAM p[27..32]={list(e[27:33])}, out p[32]={e[32]} (expected {OUTS[s]}, <= 96)')
        check(e[9] == CAB_HEAD[s], f'slot {s}: cab p[9]=0x{e[9]:02X} (expected 0x{CAB_HEAD[s]:02X})')
        check(tuple(e[75:81]) == S.CAB_PARAMS, f'slot {s}: cab params p[75..80]={list(e[75:81])}')
        check(e[84] == LEVELS[s], f'slot {s}: preset level p[84]={e[84]} (expected {LEVELS[s]})')
        name = S.CAPTURES[s]['label'].encode()
        check(bytes(e[100:116]) == name.ljust(16, b'\0'), f'slot {s}: name p[100..115]={name.decode()!r}')
        check(e[89] == 0 and list(e[90:99]) == list(range(1, 10)) and e[99] == 10,
              f'slot {s}: chain p[89..99]={list(e[89:100])}, NAM node 3 at position 3')
        check(e[3] == 0x01, f'slot {s}: NAM block p[3]=0x{e[3]:02X} (enabled)')
        check(e[4] == 0x41 and tuple(e[36:48]) == S.EQ_FLAT,
              f'slot {s}: EQ p[4]=0x{e[4]:02X} (bypassed), p[36..47] all 50 (template)')
        check(e[8] == 0x41 and tuple(e[70:74]) == S.RVB_PARAMS,
              f'slot {s}: RVB p[8]=0x{e[8]:02X} (bypassed), p[70..73]={list(e[70:74])} (template)')
        check(rec[256:256 + 7516] == record(p8, s)[256:256 + 7516]
              and rec[:128] == record(p8, s)[:128] and rec[7808:7844] == record(p8, s)[7808:7844],
              f'slot {s}: header, name, model and FX13 identical to r8')
        stray += [(s, i) for i in range(128) if e[i] != old[i] and i not in CHANGED]
    check(not stray, f'all r8 -> r9 preset changes are in bytes {{33, 34, 125, 126}} (stray: {stray})')

    print('\n== r8 -> r9 diff')
    pd = [i for i in range(len(p8)) if p8[i] != p9[i]]
    allowed = set(MARKER_SITES)
    for s in range(7):
        for copy in (0, 1):
            base = S.BANK_OFFSET + s * S.SLOT_PAIR + copy * S.SLOT_RECORD
            allowed |= {base + 128 + i for i in CHANGED} | set(range(base + 8184, base + 8188))
    check(len(p8) == len(p9), 'payload sizes equal')
    check(pd and set(pd) <= allowed,
          f'payload: {len(pd)} bytes differ, all in preset bytes {{33,34,125,126}}, record CRC 8184..8187 '
          f'or the 12 marker immediates')
    sys.path.insert(0, str(S.RF))
    from space_patcher import NuxContainer
    check(NuxContainer(R8).extract_payload() == p8 and NuxContainer(R9).extract_payload() == p9,
          'containers extract to the r8 / r9 seeded payloads')
    cd = [i for i in range(len(c8)) if c8[i] != c9[i]]
    check(cd == sorted(NuxContainer.payload_offset_to_file(i) for i in pd),
          f'container: {len(cd)} bytes differ, exactly the payload diff mapped through the page layout')
    for name, (at, k) in R6_HOOKS.items():
        check(p8[at:at + k] == p9[at:at + k], f'{name} unchanged ({p9[at:at + k].hex()})')
    print(f'\n{n} checks: ' + ('ALL CHECKS PASS' if ok else 'CHECKS FAILED'))
    base_ok, base_n = ok, n

    print('\n== r9 code checks (unseeded r6 -> r9 payload)')
    ud = [i for i in range(len(u6)) if u6[i] != u9[i]]
    check(len(u6) == len(u9) and ud == sorted(MARKER_SITES),
          f'unseeded payload: {len(ud)} bytes differ, exactly the 12 marker immediates')
    check(all((u6[a], u9[a]) == v for a, v in MARKER_SITES.items()),
          'every site: #0x21/#0x22/#0x23 -> #0x7d/#0x7e/#0x7f')
    code = [i for i in pd if i in MARKER_SITES]
    check(code == sorted(MARKER_SITES), f'seeded r8 -> r9: {len(code)} code bytes differ, the same 12 sites')
    data = [i for i in pd if i not in MARKER_SITES]
    check(all(S.BANK_OFFSET <= i < S.BANK_OFFSET + 7 * S.SLOT_PAIR for i in data),
          f'seeded r8 -> r9: remaining {len(data)} bytes all inside bank slots 0..6')
    check(all(b == 0xff for b in u9[S.BANK_OFFSET:S.BANK_OFFSET + (S.BANK_END - S.BANK)]),
          'unseeded r9 bank region is empty (0xFF)')

    print(f'\n{base_n} base checks {"PASS" if base_ok else "FAIL"}; '
          f'{n - base_n} r9 code checks; total {n}: ' + ('ALL CHECKS PASS' if ok else 'CHECKS FAILED'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
