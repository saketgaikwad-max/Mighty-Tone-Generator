#!/usr/bin/env python3
"""Build r9 marker-location test payloads (slot 0, both copies; CRC recomputed).

Every variant sets NAM output p[32] = 60 (+6 dB vs the default 48), so pre-volume
moves +6 dB only when decode() accepts the marker and reads p[27..32]:
  tail     p[0x7D..0x7E] = 78/1, p[33..34] = 50/50  (r9 layout)       -> +6 dB
  legacy   p[0x7D..0x7E] = 0/0,  p[33..34] = 78/1   (r1..r8 layout)   -> 0 dB (defaults)
  cc2930   p[0x7D..0x7E] = 78/1, p[33..34] = 0/127  (app CC 29/30 written) -> +6 dB

Usage: probe_r9_marker.py  (writes out/r9-work/marker-<variant>.bin)
Then:  probe_r5_levels.py out/r9-work/marker-<variant>.bin slots=0 peak=0.3 master=50
"""
import struct

import seed_v5_bank as S

SRC = S.HERE / 'out/spcnam01-v5-payload-seeded_r9.bin'
VARIANTS = {
    'tail':   {32: 60},
    'legacy': {32: 60, 125: 0, 126: 0, 33: 78, 34: 1},
    'cc2930': {32: 60, 33: 0, 34: 127},
}


def main():
    src = SRC.read_bytes()
    for name, edits in VARIANTS.items():
        p = bytearray(src)
        for copy in (0, 1):
            at = S.BANK_OFFSET + copy * S.SLOT_RECORD
            for i, v in edits.items():
                p[at + 128 + i] = v
            struct.pack_into('<I', p, at + 8184, S.crc32(bytes(p[at:at + 8184])))
        out = S.HERE / f'out/r9-work/marker-{name}.bin'
        out.write_bytes(bytes(p))
        e = p[S.BANK_OFFSET + 128:S.BANK_OFFSET + 256]
        print(f'{name:7s} p[32]={e[32]} p[33..34]={e[33]},{e[34]} p[0x7D..0x7E]={e[125]},{e[126]} -> {out.name}')


if __name__ == '__main__':
    main()
