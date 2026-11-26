#!/usr/bin/env python3
"""Offline probe: global EQ 0x1692e inputs and output on a booted V5 image.

Boot as probe_audio_gate.py, then report settings pointer 0x20006884 (byte 6
route, byte 0x1b GEQ bank), the live GEQ block *0x20006894, the 13 parameter
bytes 0x20000828 built by 0x1692e, and per-block EQ in/out RMS of mpp_link_output.

Usage: python3 probe_geq_state.py <payload.bin> [blocks=N] [syms=..] [geq=v0,v1,..,v11]
  geq=...: overwrite the 12 live GEQ bytes after boot (e.g. factory bank 0).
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


def rms(v):
    return 20 * math.log10(max(1e-30, math.sqrt(sum(x * x for x in v) / len(v))))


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
    s = e.word(0x20006884)
    geq = e.word(0x20006894)
    print('settings ptr', hex(s), 'byte6(route)', e.read(s, 0x30)[6], 'byte0x1b(geq bank)', e.read(s, 0x30)[0x1b])
    print('geq ptr', hex(geq), 'live', list(e.read(geq, 14)))
    print('banks 0x2000ad5c', [list(e.read(0x2000ad5c + 14 * i, 14)) for i in range(4)])
    if 'geq' in ARGS:
        e.u.mem_write(geq, bytes(int(x) for x in ARGS['geq'].split(',')))
        print('geq overridden ->', list(e.read(geq, 14)))

    out = SYMS['mpp_link_output']
    io = {}

    def pre(u, a, sz, d):
        io['in'] = struct.unpack('<8f', u.mem_read(out, 32))
        io['ret'] = u.reg_read(UC_ARM_REG_LR) & ~1

    def post(u, a, sz, d):
        if io.get('ret') == a:
            io['out'] = struct.unpack('<8f', u.mem_read(out, 32)); io['ret'] = None
    e.u.hook_add(UC_HOOK_CODE, pre, begin=0x1692e, end=0x1692e)
    e.u.hook_add(UC_HOOK_CODE, post)

    irq = struct.unpack_from('<I', img, 0x25fe0)[0]
    acc_in, acc_out = [], []
    for k in range(int(ARGS.get('blocks', 400))):
        h = k & 1
        rx = b''
        for i in range(8):
            v = 0.02 * math.sin(2 * math.pi * 1000 * (k * 8 + i) / 48000)
            rx += struct.pack('<4i', 0, 0, int(max(-0.999, min(0.999, -10 * v)) * 2**31), int(v * 2**31))
        e.u.mem_write(RX[h], rx)
        e.stub(TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
        if k >= 1 and e.word(SYMS['mpp_listen_enabled']):
            e.stub(SYMS['mpp_listen_warm'], 0)
        io.clear()
        E.call(e, irq, timeout=300)
        if 'out' in io:
            acc_in += io['in']; acc_out += io['out']
        if k % 50 == 49:
            p = list(e.read(0x20000828, 13))
            gi, go = (rms(acc_in), rms(acc_out)) if acc_in else (None, None)
            print(f'blocks {k-49:3d}-{k:3d}: eq_in {gi} dB  eq_out {go} dB  gain {None if gi is None else round(go-gi,2)} dB  p={p} faults={link_state(e)["faults"]}', flush=True)
            acc_in, acc_out = [], []


if __name__ == '__main__':
    main()
