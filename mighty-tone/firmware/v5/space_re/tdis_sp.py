#!/usr/bin/env python3
"""dis.py sp|pp START [END|+N] : Thumb disassembly with resolved PC-relative literals."""
import struct, sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
from capstone.arm import ARM_OP_MEM, ARM_REG_PC

RF = Path.home() / 'Guitar/mighty-tone/research/firmware'
IMG = {'sp': RF / 'space-firmware-pure.bin', 'pp': RF / 'plugpro-firmware-pure.bin'}


def dis(b, start, end):
    cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS); cs.detail = True; cs.skipdata = True
    out = []
    for i in cs.disasm(b[start:end], start):
        note = ''
        if i.id:
            for o in i.operands:
                if o.type == ARM_OP_MEM and o.mem.base == ARM_REG_PC:
                    t = ((i.address + 4) & ~3) + o.mem.disp
                    if t + 4 <= len(b):
                        note = f'  ; [{t:#x}] = {struct.unpack_from("<I", b, t)[0]:#010x}'
        out.append(f'{i.address:#07x}: {i.bytes.hex():<9} {i.mnemonic:<8} {i.op_str}{note}')
    return out


if __name__ == '__main__':
    b = IMG[sys.argv[1]].read_bytes()
    s = int(sys.argv[2], 16)
    e = sys.argv[3] if len(sys.argv) > 3 else '+0x80'
    e = s + int(e[1:], 16) if e.startswith('+') else int(e, 16)
    print('\n'.join(dis(b, s & ~1, e)))
