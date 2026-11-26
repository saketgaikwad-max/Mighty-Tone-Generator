#!/usr/bin/env python3
"""Offline check: V5's guitar front end equals stock V3.0.4 for identical RX.

Feeds the same Space dual-ADC RX blocks (see probe_audio_gate.py input=dual) to
stock (IRQ 0xac4c -> 0x11444) and to a V5 payload (IRQ word 0x25fe0). Stock's
mono guitar buffer 0x2000b100 is read at 0x114fa (after the 0x4c gain, before
the input gate); V5's is the r0 buffer at entry to the stock chain 0x6f98.

Usage: python3 probe_frontend_vs_stock.py <v5-seeded-payload.bin> [blocks=N]
"""
import math, struct, sys
from pathlib import Path
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.arm_const import *
import emu
import emulate_v5 as E
import probe_audio_gate as P

STOCK = Path('/Users/saket.gaikwad/Guitar/mighty-tone/research/firmware/space-firmware-pure.bin')


def rx_block(k):
    out = b''
    for i in range(8):
        v = 0.02 * math.sin(2 * math.pi * 1000 * (k * 8 + i) / 48000)
        out += struct.pack('<4i', 0, 0, int(max(-0.999, min(0.999, -10 * v)) * 2**31), int(v * 2**31))
    return out


def boot(img):
    e = E.machine(img)
    P.serve_flash_reads(e, img)
    e.run(struct.unpack_from('<I', img, 4)[0], 0x5b30, timeout_s=180)
    e.u.reg_write(UC_ARM_REG_SP, 0x20035f00)
    e.u.reg_write(UC_ARM_REG_LR, emu.RET | 1)
    e.run(0x5672, emu.RET, timeout_s=120)
    for a, v in P.CLOCK.items():
        e.stub(a, v)
    e.u.hook_add(UC_HOOK_MEM_READ, lambda u, *a: u.mem_write(0x2001492c, (50).to_bytes(4, 'little')),
                 begin=0x2001492c, end=0x2001492f)
    return e


def run(e, irq, hook_pc, grab, blocks, warm=None):
    seen = {}
    e.u.hook_add(UC_HOOK_CODE, lambda u, a, s, d: seen.setdefault(e.k, grab(u)), begin=hook_pc, end=hook_pc)
    for k in range(blocks):
        e.k = k
        h = k & 1
        e.u.mem_write(P.RX[h], rx_block(k))
        e.stub(P.TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
        if warm:
            warm(e)
        E.call(e, irq, timeout=120)
    return seen


def main():
    img = Path(sys.argv[1]).read_bytes()
    blocks = int(P.ARGS.get('blocks', 120))
    s = boot(STOCK.read_bytes())
    stock = run(s, 0xac4d, 0x114fa, lambda u: struct.unpack('<8f', u.mem_read(0x2000b100, 32)), blocks)
    v = boot(img)
    E.call(v, P.SYMS['mpp_bank_service'], timeout=300)

    def warm(e):
        if e.word(P.SYMS['mpp_listen_enabled']):
            e.stub(P.SYMS['mpp_listen_warm'], 0)
    v5 = run(v, struct.unpack_from('<I', img, 0x25fe0)[0], 0x6f98,
             lambda u: struct.unpack('<8f', u.mem_read(u.reg_read(UC_ARM_REG_R0), 32)), blocks, warm)
    common = sorted(set(stock) & set(v5))
    worst = max((abs(a - b) for k in common for a, b in zip(stock[k], v5[k])), default=None)
    peak = max((abs(a) for k in common for a in stock[k]), default=0)
    print(f'stock blocks={len(stock)} v5 blocks={len(v5)} compared={len(common)} '
          f'stock_peak={peak:.6f} max_abs_diff={worst}')
    print('FRONT END MATCHES STOCK:', bool(common) and worst == 0.0)


if __name__ == '__main__':
    main()
