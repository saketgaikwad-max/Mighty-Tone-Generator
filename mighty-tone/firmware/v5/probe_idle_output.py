#!/usr/bin/env python3
"""Offline probe: what does link.last_output_bits read with an idle guitar?

Boots as probe_audio_gate.py, optionally selects a bank slot, then runs audio
IRQs with a dual-ADC input of the given peak level (0 = digital silence) and
prints link.last_output_bits as a float, plus the main-route TX peak.

Usage: python3 probe_idle_output.py <payload.bin> [syms=..] [slot=N] [level=0.0]
                                    [blocks=N] [noise=1] [every=N]
  level: low-gain ADC peak (1 kHz sine, or uniform noise with noise=1).
"""
import json, math, random, struct, sys
from pathlib import Path
from unicorn import UC_HOOK_MEM_READ
import emu
import emulate_v5 as E
from probe_audio_gate import CLOCK, RX, TX, TCD, serve_flash_reads, link_state
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_R0

ARGS = dict(a.split('=', 1) for a in sys.argv[2:] if '=' in a)
HERE = Path(__file__).resolve().parent
SYMS = {k: int(v, 16) for k, v in json.loads(Path(ARGS.get('syms', HERE / 'out/spcnam01-v5-symbols.json')).read_text()).items()}


def f32(bits):
    return struct.unpack('<f', struct.pack('<I', bits))[0]


def main():
    img = Path(sys.argv[1]).read_bytes()
    level = float(ARGS.get('level', 0))
    noise = ARGS.get('noise') == '1'
    rng = random.Random(1)
    e = E.machine(img)
    serve_flash_reads(e, img)
    e.run(struct.unpack_from('<I', img, 4)[0], 0x5b30, timeout_s=180)
    e.u.reg_write(UC_ARM_REG_SP, 0x20035f00)
    e.u.reg_write(UC_ARM_REG_LR, emu.RET | 1)
    e.run(0x5672, emu.RET, timeout_s=120)
    for a, v in CLOCK.items():
        e.stub(a, v)
    if 'slot' in ARGS:
        E.call(e, SYMS['mpp_bank_service'], timeout=300)
        E.call(e, SYMS['mpp_bank_request'], (int(ARGS['slot']),))
    E.call(e, SYMS['mpp_bank_service'], timeout=300)
    E.call(e, SYMS['mpp_bank_page'])
    print('bank_page', hex(e.u.reg_read(UC_ARM_REG_R0)))
    e.u.hook_add(UC_HOOK_MEM_READ, lambda u, *a: u.mem_write(0x2001492c, (50).to_bytes(4, 'little')),
                 begin=0x2001492c, end=0x2001492f)
    s = e.word(0x20006884)
    print('settings byte6(route)', e.read(s, 0x30)[6], 'byte7', e.read(s, 0x30)[7], 'byte0x17(master)', e.read(s, 0x30)[0x17])
    irq = struct.unpack_from('<I', img, 0x25fe0)[0]
    n = int(ARGS.get('blocks', 600))
    for k in range(n):
        h = k & 1
        rx = b''
        for i in range(8):
            v = level * (rng.uniform(-1, 1) if noise else math.sin(2 * math.pi * 1000 * (k * 8 + i) / 48000))
            rx += struct.pack('<4i', 0, 0, int(max(-0.999, min(0.999, -10 * v)) * 2**31), int(v * 2**31))
        e.u.mem_write(RX[h], rx)
        e.stub(TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
        if k >= 1 and e.word(SYMS['mpp_listen_enabled']):
            e.stub(SYMS['mpp_listen_warm'], 0)
        before = link_state(e)['faults']
        r = E.call(e, irq, timeout=300)
        if link_state(e)['faults'] != before:
            out = struct.unpack('<8f', e.read(SYMS['mpp_link_output'], 32))
            print(f'FIRST FAULT at block {k}: call={r} link={link_state(e)} out={out} '
                  f'ticks={e.word(0x2001492c)} ccm={e.word(0x400ec000):#x} clk={e.word(0x20014928)} ccm10={e.word(0x400ec010)} preset={e.word(0x2000687c):#x}',
                  flush=True)
            break
        if k % int(ARGS.get('every', 100)) == int(ARGS.get('every', 100)) - 1 or k == n - 1:
            L = link_state(e)
            tx = struct.unpack('<32i', e.read(TX[h], 0x80))
            peak = max(abs(tx[4 * i]) for i in range(8)) / 2**31
            print(f'block {k:4d} last_output_bits=0x{L["last_output_bits"]:08x} '
                  f'({f32(L["last_output_bits"]):.3e}) main_tx_peak={peak:.3e} '
                  f'({20 * math.log10(max(peak, 1e-30)):.1f} dBFS) faults={L["faults"]} running={L["running"]}',
                  flush=True)


if __name__ == '__main__':
    main()
