#!/usr/bin/env python3
"""Verify the r8 seeded bank against r7: cleanup bytes, per-slot levels, diff scope.

Usage: verify_r8_presets.py [slots=0,5]
"""
import hashlib, sys

import seed_v5_bank as S
from verify_r7_presets import LABELS, record

OUT = S.HERE / 'out'
R7 = OUT / 'NGA30W_SPCNAM01_v5_seeded_r7.bin'
R8 = OUT / 'NGA30W_SPCNAM01_v5_seeded_r8.bin'
R7P = OUT / 'spcnam01-v5-payload-seeded_r7.bin'
R8P = OUT / 'spcnam01-v5-payload-seeded_r8.bin'
SIZE = 15009675
LEVELS = (87, 40, 78, 89, 46, 56, 70)   # p[84]
OUTS = (48, 48, 48, 48, 48, 48, 48)     # p[32]
CAB_HEAD = (0x01, 0x01, 0x01, 0x01, 0x01, 0x41, 0x01)
CHANGED = {4, 8, 9, 32, 84} | set(range(36, 48)) | set(range(70, 74))
R6_HOOKS = {
    'global EQ call block 0x201dc..0x201fa': (0x201dc, 0x201fb - 0x201dc),
    'EQ fn-pointer literal 0x202ac': (0x202ac, 4),
    'SysEx id 4 handler A word 0x24407': (0x24407, 4),
}


def main():
    kv = dict(a.split('=') for a in sys.argv[1:] if '=' in a)
    dump = [int(s) for s in kv.get('slots', '0,5').split(',')]
    c7, c8, p7, p8 = (f.read_bytes() for f in (R7, R8, R7P, R8P))
    ok = True
    n = 0
    def check(cond, text):
        nonlocal ok, n
        ok &= bool(cond); n += 1
        print(f"  [{'PASS' if cond else 'FAIL'}] {text}")

    print('== container')
    check(len(c8) == SIZE, f'r8 size {len(c8):,} == {SIZE:,}')
    print(f'  r8 sha256 {hashlib.sha256(c8).hexdigest()}')
    print(f'  r8 payload sha256 {hashlib.sha256(p8).hexdigest()}')
    print(f'  r7 sha256 {hashlib.sha256(c7).hexdigest()}')

    for s in dump:
        print(f'\n== slot {s} preset (record bytes 128..255)')
        p = record(p8, s)[128:256]
        q = record(p7, s)[128:256]
        for i in range(128):
            ch = chr(p[i]) if 32 <= p[i] < 127 and 100 <= i <= 115 else ''
            diff = f'   (r7 {q[i]})' if p[i] != q[i] else ''
            print(f'  p[{i:3d}] 0x{i:02X} = {p[i]:3d} 0x{p[i]:02X} {ch:1s}  {LABELS[i]}{diff}')

    print('\n== per-slot checks')
    stray = []
    for s in range(7):
        rec = record(p8, s)
        e = rec[128:256]
        old = record(p7, s)[128:256]
        check(S.validate_against_v5(bytes(rec), s) and rec == record(p8, s, 1),
              f'slot {s}: V5 Bank::valid() replica, backup copy identical')
        check(e[33] == 78 and e[34] == 1 and e[125] == 0 and e[126] == 0,
              f'slot {s}: marker p[33]={e[33]} p[34]={e[34]} (not moved; p[0x7D..0x7E]={e[125]},{e[126]})')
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
        check(rec[256:256 + 7516] == record(p7, s)[256:256 + 7516]
              and rec[:128] == record(p7, s)[:128] and rec[7808:7844] == record(p7, s)[7808:7844],
              f'slot {s}: header, name, model and FX13 identical to r7')
        stray += [(s, i) for i in range(128) if e[i] != old[i] and i not in CHANGED]
    check(not stray, f'all r7 -> r8 preset changes are in bytes {{4, 8, 9, 32, 36..47, 70..73, 84}} (stray: {stray})')

    print('\n== r7 -> r8 diff')
    pd = [i for i in range(len(p7)) if p7[i] != p8[i]]
    allowed = set()
    for s in range(7):
        for copy in (0, 1):
            base = S.BANK_OFFSET + s * S.SLOT_PAIR + copy * S.SLOT_RECORD
            allowed |= set(range(base + 128, base + 256)) | set(range(base + 8184, base + 8188))
    check(len(p7) == len(p8), 'payload sizes equal')
    check(pd and set(pd) <= allowed,
          f'payload: {len(pd)} bytes differ, all in preset bytes 128..255 or record CRC 8184..8187')
    sys.path.insert(0, str(S.RF))
    from space_patcher import NuxContainer
    check(NuxContainer(R7).extract_payload() == p7 and NuxContainer(R8).extract_payload() == p8,
          'containers extract to the r7 / r8 seeded payloads')
    cd = [i for i in range(len(c7)) if c7[i] != c8[i]]
    check(cd == sorted(NuxContainer.payload_offset_to_file(i) for i in pd),
          f'container: {len(cd)} bytes differ, exactly the payload diff mapped through the page layout')
    for name, (at, k) in R6_HOOKS.items():
        check(p7[at:at + k] == p8[at:at + k], f'{name} unchanged ({p8[at:at + k].hex()})')

    print(f'\n{n} checks: ' + ('ALL CHECKS PASS' if ok else 'CHECKS FAILED'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
