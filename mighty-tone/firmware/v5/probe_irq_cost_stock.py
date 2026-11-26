#!/usr/bin/env python3
"""Offline probe: stock V3.0.4 instructions per audio IRQ in the GPT1 window (0x9762..0x9770).

Boots the stock image (no EEPROM, so the CRT preset template / defaults) and
prints the live preset heads p[0..10] so the enabled blocks are known.
Usage: python3 probe_irq_cost_stock.py [blocks=N]
"""
import struct
from unicorn import UC_HOOK_CODE
import probe_frontend_vs_stock as F
import emulate_v5 as E


def main():
    e = F.boot(F.STOCK.read_bytes())
    c = dict(window=0, on=False, total=0)

    def count(u, a, s, d):
        c['total'] += 1
        if a == 0x9762: c['on'] = True
        elif a == 0x9770: c['on'] = False
        if c['on']: c['window'] += 1
    e.u.hook_add(UC_HOOK_CODE, count)
    p = e.read(e.word(0x2000687c), 128) if 0x20000000 <= e.word(0x2000687c) < 0x20040000 else b''
    print('live preset heads p[0..10]:', p[:11].hex(' '), 'p[84]', p[84] if p else None)
    for k in range(int(F.P.ARGS.get('blocks', 16))):
        h = k & 1
        e.u.mem_write(F.P.RX[h], F.rx_block(k))
        e.stub(F.P.TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
        c.update(window=0, on=False, total=0)
        E.call(e, 0xac4d, timeout=120)
        print(dict(block=k, total=c['total'], window=c['window']), flush=True)


if __name__ == '__main__':
    main()
