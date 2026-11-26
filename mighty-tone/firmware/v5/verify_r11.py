#!/usr/bin/env python3
"""Verify r11 against r10: global-EQ call removed from the V5 audio path,
preset bank unchanged.

Changes from r10:
- stock_chain_firmware.cpp no longer calls stock 0x1692f (global EQ). The
  source is the r10a diagnostic with the commented-out block deleted, so the
  ELF and payload are bit-identical to r10a.
- The seeded bank region is byte-identical to r10 (same cabs, levels, marker).

The 98 per-slot checks are verify_r10_presets.py's, against r10 instead of r9.
The 12 global checks replace r10's "no code change" checks with "EQ call gone,
bank untouched, r11 == r10a".

Usage: verify_r11.py [slots=0,1]
"""
import hashlib, re, sys

import seed_v5_bank as S
from verify_r7_presets import LABELS, record
from verify_r10_presets import LEVELS, OUTS, CAB_HEAD, CAB_NAMES, MARKER_SITES_R9

OUT = S.HERE / 'out'
R10 = OUT / 'NGA30W_SPCNAM01_v5_seeded_r10.bin'
R11 = OUT / 'NGA30W_SPCNAM01_v5_seeded_r11.bin'
R10A = OUT / 'NGA30W_SPCNAM01_v5_seeded_r10a.bin'
R10P = OUT / 'spcnam01-v5-payload-seeded_r10.bin'
R11P = OUT / 'spcnam01-v5-payload-seeded_r11.bin'
R11U = OUT / 'spcnam01-v5-payload.bin'               # unseeded r11
R10AU = OUT / 'r10a-base/spcnam01-v5-payload.bin'    # unseeded r10a
SIZE = 15009675
BANK_LO, BANK_HI = S.BANK_OFFSET, S.BANK_OFFSET + 0x1c000
CODE_LO, CODE_HI = 0x1f35c, 0x20730
EQ_LITERAL = bytes.fromhex('2f690100')   # Thumb 0x1692f
SYSEX_ID4 = bytes.fromhex('05f13020')    # mpp_probe_query 0x2030f105

LABELS = dict(LABELS)
LABELS[9] = 'CAB head (model | bypass_bit)'


def main():
    kv = dict(a.split('=') for a in sys.argv[1:] if '=' in a)
    dump = [int(s) for s in kv.get('slots', '0,1').split(',')]

    c10, c11, c10a, p10, p11, u11, u10a = (f.read_bytes() for f in (R10, R11, R10A, R10P, R11P, R11U, R10AU))
    ok = True
    n = 0

    def check(cond, text):
        nonlocal ok, n
        ok &= bool(cond); n += 1
        print(f"  [{'PASS' if cond else 'FAIL'}] {text}")

    print('== container')
    check(len(c11) == SIZE, f'r11 size {len(c11):,} == {SIZE:,}')
    print(f'  r11 sha256         {hashlib.sha256(c11).hexdigest()}')
    print(f'  r11 payload sha256 {hashlib.sha256(p11).hexdigest()}')
    print(f'  r10 sha256         {hashlib.sha256(c10).hexdigest()}')

    for s in dump:
        print(f'\n== slot {s} preset (record bytes 128..255)')
        p = record(p11, s)[128:256]
        q = record(p10, s)[128:256]
        for i in range(128):
            ch = chr(p[i]) if 32 <= p[i] < 127 and 100 <= i <= 115 else ''
            diff = f'   (r10 0x{q[i]:02x}/{q[i]})' if p[i] != q[i] else ''
            print(f'  p[{i:3d}] 0x{i:02X} = {p[i]:3d} 0x{p[i]:02X} {ch:1s}  {LABELS.get(i, "")}{diff}')

    print('\n== per-slot checks')
    stray = []
    for s in range(7):
        rec = record(p11, s)
        e = rec[128:256]
        old = record(p10, s)[128:256]

        check(S.validate_against_v5(bytes(rec), s) and rec == record(p11, s, 1),
              f'slot {s}: V5 Bank::valid() replica, backup copy identical')
        check(e[125] == 78 and e[126] == 1 and e[127] == 7
              and e[33] == 50 and e[34] == 50 and e[35] == 7,
              f'slot {s}: marker p[0x7D]={e[125]} p[0x7E]={e[126]} (p[0x7F]={e[127]}); '
              f'p[33..35]={list(e[33:36])} (stock 50,50,7)')
        check(tuple(e[27:32]) == S.NAM_DEFAULTS[:5] and e[32] == OUTS[s] <= 96,
              f'slot {s}: NAM p[27..32]={list(e[27:33])}, out p[32]={e[32]} (expected {OUTS[s]}, <=96)')
        check(e[9] == CAB_HEAD[s],
              f'slot {s}: cab p[9]=0x{e[9]:02x} (expected 0x{CAB_HEAD[s]:02x} = {CAB_NAMES[s]}, enabled)')
        check(e[9] & 0x40 == 0,
              f'slot {s}: cab p[9]=0x{e[9]:02x} has no bypass flag (0x40 must be clear)')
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
        check(rec == record(p10, s),
              f'slot {s}: whole 8 KB record (header, preset, model, FX13, CRC) identical to r10')
        stray += [(s, i) for i in range(128) if e[i] != old[i]]

    check(all(record(p11, s)[128 + 9] & 0x40 == 0 for s in range(7)),
          'no slot has bypass flag (0x40) on p[9]')
    check(not stray, f'no r10->r11 preset byte changes (stray: {stray})')

    print('\n== r10 -> r11 diff')
    pd = [i for i in range(len(p10)) if p10[i] != p11[i]]
    check(len(p10) == len(p11), 'payload sizes equal')
    check(pd and p10[BANK_LO:BANK_HI] == p11[BANK_LO:BANK_HI]
          and not any(BANK_LO <= i < BANK_HI for i in pd),
          f'payload: {len(pd)} bytes differ ({hex(pd[0])}..{hex(pd[-1])}), none in the '
          f'preset bank {hex(BANK_LO)}..{hex(BANK_HI)} (bank byte-identical to r10)')
    check(all(p10[i] == p11[i] for i in MARKER_SITES_R9),
          'r9/r10 NAM marker BANKCODE bytes unchanged in r11')

    sys.path.insert(0, str(S.RF))
    from space_patcher import NuxContainer
    check(NuxContainer(R10).extract_payload() == p10
          and NuxContainer(R11).extract_payload() == p11,
          'containers extract to the r10 / r11 seeded payloads')
    cd = [i for i in range(len(c10)) if c10[i] != c11[i]]
    check(cd == sorted(NuxContainer.payload_offset_to_file(i) for i in pd),
          f'container: {len(cd)} bytes differ, exactly the payload diff mapped through page layout')

    lit = [hex(m.start()) for m in re.finditer(re.escape(EQ_LITERAL), p11[CODE_LO:CODE_HI])]
    check(p10[0x202ac:0x202b0] == EQ_LITERAL and not lit,
          f'global-EQ fn pointer 0x1692f: present in r10 at 0x202ac, absent from r11 .text '
          f'{hex(CODE_LO)}..{hex(CODE_HI)} (found {lit})')
    check(p11[0x24407:0x2440b] == SYSEX_ID4,
          f'SysEx id 4 handler A word 0x24407 = {p11[0x24407:0x2440b].hex()} (mpp_probe_query)')
    check(c11 == c10a, 'r11 container byte-identical to the r10a diagnostic')
    check(u11 == u10a, f'unseeded r11 payload == r10a ({hashlib.sha256(u11).hexdigest()[:16]}...)')

    print(f'\n{n} checks: ' + ('ALL CHECKS PASS' if ok else 'CHECKS FAILED'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
