#!/usr/bin/env python3
"""Verify the r7 seeded bank against r6: preset byte map, NAM marker, levels, diff scope.

Usage: verify_r7_presets.py [slot=0]
"""
import hashlib, struct, sys
from pathlib import Path

import seed_v5_bank as S

OUT = S.HERE / 'out'
R6 = OUT / 'NGA30W_SPCNAM01_v5_seeded_r6.bin'
R7 = OUT / 'NGA30W_SPCNAM01_v5_seeded_r7.bin'
R6P = OUT / 'spcnam01-v5-payload-seeded_r6.bin'
R7P = OUT / 'spcnam01-v5-payload-seeded_r7.bin'
SIZE = 15009675
LEVELS = (97, 56, 87, 90, 58, 55, 80)
R6_HOOKS = {                            # r6 code that must be byte-identical (payload offsets)
    'global EQ call block 0x201dc..0x201fa': (0x201dc, 0x201fb - 0x201dc),
    'EQ fn-pointer literal 0x202ac': (0x202ac, 4),
    'SysEx id 4 handler A word 0x24407': (0x24407, 4),
}

LABELS = {}
def label(lo, hi, text):
    for i in range(lo, hi + 1):
        LABELS[i] = text
for i, n in enumerate(['WAH', 'CMP', 'EFX', 'AMP/NAM', 'EQ', 'NG', 'MOD', 'DLY', 'RVB', 'CAB', 'SR']):
    label(i, i, f'node {i} head ({n}): model | 0x40 bypass')
label(11, 11, 'WAH count'); label(12, 13, 'WAH P1-P2')
label(14, 14, 'CMP count'); label(15, 18, 'CMP P1-P4')
label(19, 19, 'EFX count'); label(20, 25, 'EFX P1-P6')
label(26, 26, 'AMP count')
for i, n in enumerate(['input gain', 'bass', 'mid', 'treble', 'dry/wet mix %', 'output level']):
    label(27 + i, 27 + i, f'NAM {n}')
label(33, 33, "NAM marker 'N' (78)"); label(34, 34, 'NAM marker version (1|2)')
label(35, 35, 'EQ count / record level if p[34]==2'); label(36, 47, 'EQ P1-P12')
label(48, 48, 'NG count'); label(49, 52, 'NG P1-P4')
label(53, 53, 'MOD count'); label(54, 59, 'MOD P1-P6')
label(60, 60, 'DLY count'); label(61, 68, 'DLY P1-P8')
label(69, 69, 'RVB count'); label(70, 73, 'RVB P1-P4')
label(74, 74, 'CAB count'); label(75, 80, 'CAB P1-P6 (P4 level, P5 lo cut, P6 hi cut)')
label(81, 81, 'SR count'); label(82, 83, 'SR P1-P2')
label(84, 84, 'PRESET LEVEL (CC 73), (v-50)*0.24 dB')
label(85, 85, 'delay-time flag'); label(86, 87, 'BPM H/L'); label(88, 88, 'route bits')
for i in range(11):
    label(89 + i, 89 + i, f'LINK{i + 1} (chain pos {i})')
label(100, 115, 'preset name'); label(116, 118, 'SW select 1-3'); label(119, 120, 'PD select 1-2')
label(121, 121, 'format version'); label(122, 124, 'scene 1-3'); label(125, 127, 'unknown tail')
assert sorted(LABELS) == list(range(128))


def record(payload, slot, copy=0):
    at = S.BANK_OFFSET + slot * S.SLOT_PAIR + copy * S.SLOT_RECORD
    return payload[at:at + S.SLOT_RECORD]


def main():
    dump_slot = int(dict(a.split('=') for a in sys.argv[1:] if '=' in a).get('slot', 0))
    c6, c7, p6, p7 = (f.read_bytes() for f in (R6, R7, R6P, R7P))
    ok = True
    def check(cond, text):
        nonlocal ok
        ok &= bool(cond)
        print(f"  [{'PASS' if cond else 'FAIL'}] {text}")

    print('== container')
    check(len(c7) == SIZE, f'r7 size {len(c7):,} == {SIZE:,}')
    print(f'  r7 sha256 {hashlib.sha256(c7).hexdigest()}')
    print(f'  r7 payload sha256 {hashlib.sha256(p7).hexdigest()}')
    print(f'  r6 sha256 {hashlib.sha256(c6).hexdigest()}')

    print(f'\n== slot {dump_slot} preset (record bytes 128..255)')
    p = record(p7, dump_slot)[128:256]
    q = record(p6, dump_slot)[128:256]
    for i in range(128):
        ch = chr(p[i]) if 32 <= p[i] < 127 and 100 <= i <= 115 else ''
        diff = f'   (r6 {q[i]})' if p[i] != q[i] else ''
        print(f'  p[{i:3d}] 0x{i:02X} = {p[i]:3d} 0x{p[i]:02X} {ch:1s}  {LABELS[i]}{diff}')

    print('\n== per-slot checks')
    for s in range(7):
        rec = record(p7, s)
        e = rec[128:256]
        check(S.validate_against_v5(bytes(rec), s) and rec == record(p7, s, 1),
              f'slot {s}: V5 Bank::valid() replica, backup copy identical')
        check(e[33] == 78 and e[34] in (1, 2), f'slot {s}: p[33]={e[33]} p[34]={e[34]}')
        check(tuple(e[27:33]) == S.NAM_DEFAULTS and e[31] == 100,
              f'slot {s}: NAM p[27..32]={list(e[27:33])}, mix p[31]={e[31]}')
        check(e[9] == 0x01, f'slot {s}: cab p[9]=0x{e[9]:02X} (enabled, IR 1)')
        check(tuple(e[75:81]) == S.CAB_PARAMS, f'slot {s}: cab params p[75..80]={list(e[75:81])}')
        check(e[84] == LEVELS[s], f'slot {s}: preset level p[84]={e[84]} (expected {LEVELS[s]})')
        name = S.CAPTURES[s]['label'].encode()
        check(bytes(e[100:116]) == name.ljust(16, b'\0'), f'slot {s}: name p[100..115]={name.decode()!r}')
        check(e[89] == 0 and list(e[90:99]) == list(range(1, 10)) and e[99] == 10,
              f'slot {s}: chain p[89..99]={list(e[89:100])}, NAM node 3 at position 3')
        check(e[3] == 0x01, f'slot {s}: NAM block p[3]=0x{e[3]:02X} (enabled)')
        old = record(p6, s)[128:256]
        check(e[4] == old[4] and e[36:48] == old[36:48],
              f'slot {s}: EQ head + p[36..47] identical to r6 (calibrated stage 4)')
        check(e[8] == old[8] and (e[8] & 0x40 or e[70:74] == old[70:74]),
              f'slot {s}: RVB head (+params if enabled) identical to r6')
        check(rec[256:256 + 7516] == record(p6, s)[256:256 + 7516]
              and rec[:128] == record(p6, s)[:128] and rec[7808:7844] == record(p6, s)[7808:7844],
              f'slot {s}: header, name, model and FX13 identical to r6')

    print('\n== r6 -> r7 diff')
    pd = [i for i in range(len(p6)) if p6[i] != p7[i]]
    allowed = set()
    for s in range(7):
        for copy in (0, 1):
            base = S.BANK_OFFSET + s * S.SLOT_PAIR + copy * S.SLOT_RECORD
            allowed |= set(range(base + 128, base + 256)) | set(range(base + 8184, base + 8188))
    check(len(p6) == len(p7), 'payload sizes equal')
    check(pd and set(pd) <= allowed,
          f'payload: {len(pd)} bytes differ, all in preset bytes 128..255 or record CRC 8184..8187')
    sys.path.insert(0, str(S.RF))
    from space_patcher import NuxContainer
    check(NuxContainer(R6).extract_payload() == p6 and NuxContainer(R7).extract_payload() == p7,
          'containers extract to the r6 / r7 seeded payloads')
    cd = [i for i in range(len(c6)) if c6[i] != c7[i]]
    check(cd == sorted(NuxContainer.payload_offset_to_file(i) for i in pd),
          f'container: {len(cd)} bytes differ, exactly the payload diff mapped through the page layout')
    for name, (at, n) in R6_HOOKS.items():
        check(p6[at:at + n] == p7[at:at + n], f'{name} unchanged ({p7[at:at + n].hex()})')

    print('\nALL CHECKS PASS' if ok else '\nCHECKS FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
