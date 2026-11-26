#!/usr/bin/env python3
"""Brute-force callers: decode BL/B.W/B<c>.W at every halfword in the code image. Usage: xref_brute.py sp|pp ADDR..."""
import struct, sys
from pathlib import Path
RF = Path.home() / 'Guitar/mighty-tone/research/firmware'
B = (RF / ('space-firmware-pure.bin' if sys.argv[1] == 'sp' else 'plugpro-firmware-pure.bin')).read_bytes()
def t32(a):
    h1, h2 = struct.unpack_from('<HH', B, a)
    if (h1 & 0xf800) != 0xf000 or (h2 & 0x8000) != 0x8000: return None
    s = (h1 >> 10) & 1; j1 = (h2 >> 13) & 1; j2 = (h2 >> 11) & 1
    if h2 & 0x1000:  # BL / B.W (T4)
        i1 = 1 ^ (j1 ^ s); i2 = 1 ^ (j2 ^ s)
        off = (s << 24) | (i1 << 23) | (i2 << 22) | ((h1 & 0x3ff) << 12) | ((h2 & 0x7ff) << 1)
        if s: off -= 1 << 25
        kind = 'bl' if h2 & 0x4000 else 'b.w'
    else:  # B<c>.W (T3)
        if (h1 >> 6) & 0xf in (0xe, 0xf): return None
        off = (s << 20) | (j2 << 19) | (j1 << 18) | ((h1 & 0x3f) << 12) | ((h2 & 0x7ff) << 1)
        if s: off -= 1 << 21
        kind = 'bcc.w'
    return kind, a + 4 + off
want = {int(x, 16) & ~1 for x in sys.argv[2:]}
for a in range(0x400, 0x2c000, 2):
    r = t32(a)
    if r and r[1] in want: print(f'{a:#x} {r[0]} -> {r[1]:#x}')
