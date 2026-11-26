#!/usr/bin/env python3
"""Offline probe: instructions executed per audio IRQ inside the GPT1-timed window.

Same boot and input as probe_audio_gate.py (input=dual). Counts every executed
instruction between the stock GPT1 start (0x9762) and stop (0x9770) calls,
which is the window the V5 150-tick fault latch measures, plus the instructions
spent inside the global EQ 0x1692e and the whole IRQ.

Usage: python3 probe_irq_cost.py <payload.bin> [blocks=N] [syms=symbols.json] [--json out.json]
"""
import json, math, struct, sys
from pathlib import Path
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.arm_const import *
import emu
import emulate_v5 as E
from probe_audio_gate import CLOCK, RX, TX, TCD, serve_flash_reads, link_state

ARGS = dict(a.split('=', 1) for a in sys.argv[2:] if '=' in a)
HERE = Path(__file__).resolve().parent
SYMS = {k: int(v, 16) for k, v in json.loads(Path(ARGS.get('syms', HERE / 'out/spcnam01-v5-symbols.json')).read_text()).items()}


def main():
    img = Path(sys.argv[1]).read_bytes()
    e = E.machine(img)
    serve_flash_reads(e, img)
    e.run(struct.unpack_from('<I', img, 4)[0], 0x5b30, timeout_s=180)
    e.u.reg_write(UC_ARM_REG_SP, 0x20035f00)
    e.u.reg_write(UC_ARM_REG_LR, emu.RET | 1)
    e.run(0x5672, emu.RET, timeout_s=120)
    for a, v in CLOCK.items():
        e.stub(a, v)
    E.call(e, SYMS['mpp_bank_service'], timeout=300)
    e.u.hook_add(UC_HOOK_MEM_READ, lambda u, *a: u.mem_write(0x2001492c, (50).to_bytes(4, 'little')),
                 begin=0x2001492c, end=0x2001492f)

    c = dict(total=0, window=0, eq=0, in_window=False, eq_ret=None)

    def count(u, addr, size, data):
        c['total'] += 1
        if addr == 0x9762:
            c['in_window'] = True
        elif addr == 0x9770:
            c['in_window'] = False
        if c['in_window']:
            c['window'] += 1
        if addr == 0x1692e and c['eq_ret'] is None:
            c['eq_ret'] = u.reg_read(UC_ARM_REG_LR) & ~1
        elif c['eq_ret'] is not None and addr == c['eq_ret']:
            c['eq_ret'] = None
        if c['eq_ret'] is not None:
            c['eq'] += 1
    e.u.hook_add(UC_HOOK_CODE, count)

    irq = struct.unpack_from('<I', img, 0x25fe0)[0]
    rows = []
    for k in range(int(ARGS.get('blocks', 24))):
        h = k & 1
        rx = b''
        for i in range(8):
            v = 0.02 * math.sin(2 * math.pi * 1000 * (k * 8 + i) / 48000)
            rx += struct.pack('<4i', 0, 0, int(max(-0.999, min(0.999, -10 * v)) * 2**31), int(v * 2**31))
        e.u.mem_write(RX[h], rx)
        e.stub(TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
        if k >= 1 and e.word(SYMS['mpp_listen_enabled']):
            e.stub(SYMS['mpp_listen_warm'], 0)
        c.update(total=0, window=0, eq=0, in_window=False, eq_ret=None)
        E.call(e, irq, timeout=300)
        L = link_state(e)
        rows.append(dict(block=k, total=c['total'], window=c['window'], eq=c['eq'],
                         running=L['running'], faults=L['faults']))
        print(rows[-1], flush=True)
    steady = rows[len(rows) // 2:]
    summ = {f: max(r[f] for r in steady) for f in ('total', 'window', 'eq')}
    print('STEADY MAX', json.dumps(summ))
    if '--json' in sys.argv:
        Path(sys.argv[sys.argv.index('--json') + 1]).write_text(json.dumps(dict(rows=rows, steady_max=summ), indent=1) + '\n')


if __name__ == '__main__':
    main()
