#!/usr/bin/env python3
"""r14 offline probe: the emulated firmware's mpp_global_eq against geq_coeffs_r14.py.

Boot as probe_audio_gate.py (input=dual, 1 kHz), then audio IRQs. Every block the
main L/R buffers are read at mpp_global_eq entry (input) and at the following
mpp_output_volume entry (output). Phase 1 (route byte 6 = 0, speaker): the
concatenated L and R outputs must equal the float32 model of the same inputs
bit for bit, from the very first call (state starts at zero). Phase 2 (byte 6 = 1,
headphone): the EQ must leave both buffers untouched.

Usage: probe_geq_r14.py <payload.bin> [blocks=N] [hp_blocks=N] [syms=symbols.json] [--json out.json]
"""
import json, math, struct, sys
from pathlib import Path
import numpy as np
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.arm_const import *
import emu
import emulate_v5 as E
from probe_audio_gate import CLOCK, RX, TX, TCD, serve_flash_reads
import geq_coeffs_r14 as G

ARGS = dict(a.split('=', 1) for a in sys.argv[2:] if '=' in a)
HERE = Path(__file__).resolve().parent
SYMS = {k: int(v, 16) for k, v in json.loads(Path(ARGS.get('syms', HERE / 'out/spcnam01-v5-symbols.json')).read_text()).items()}


def main():
    img = Path(sys.argv[1]).read_bytes()
    blocks = int(ARGS.get('blocks', 600)); hp_blocks = int(ARGS.get('hp_blocks', 50))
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
    p8 = e.word(0x20006884)
    e.u.mem_write(p8 + 5, b'\x01')
    route0 = e.read(p8 + 6, 1)[0]

    cap = dict(inL=[], inR=[], outL=[], outR=[], calls=0)

    def rd8(u, reg):
        return list(struct.unpack('<8f', u.mem_read(u.reg_read(reg), 32)))

    def at_eq(u, a, s, d):
        cap['calls'] += 1
        cap['inL'].append(rd8(u, UC_ARM_REG_R0)); cap['inR'].append(rd8(u, UC_ARM_REG_R1))

    def at_vol(u, a, s, d):
        cap['outL'].append(rd8(u, UC_ARM_REG_R0)); cap['outR'].append(rd8(u, UC_ARM_REG_R1))
    e.u.hook_add(UC_HOOK_CODE, at_eq, begin=SYMS['mpp_global_eq'] & ~1, end=SYMS['mpp_global_eq'] & ~1)
    e.u.hook_add(UC_HOOK_CODE, at_vol, begin=SYMS['mpp_output_volume'] & ~1, end=SYMS['mpp_output_volume'] & ~1)

    irq = struct.unpack_from('<I', img, 0x25fe0)[0]
    faults = []
    for k in range(blocks + hp_blocks):
        if k == blocks:
            e.u.mem_write(p8 + 6, b'\x01')
        h = k & 1
        rx = b''
        for i in range(8):
            v = 0.02 * math.sin(2 * math.pi * 1000 * (k * 8 + i) / 48000)
            rx += struct.pack('<4i', 0, 0, int(max(-0.999, min(0.999, -10 * v)) * 2**31), int(v * 2**31))
        e.u.mem_write(RX[h], rx)
        e.u.mem_write(TX[h], b'\x00' * 0x80)
        e.stub(TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
        r = E.call(e, irq, timeout=120)
        if not r['ok']:
            faults.append(dict(block=k, **r)); break
    link = dict(zip(('magic', 'schema', 'ready', 'callbacks', 'faults', 'model_crc', 'generation', 'runs',
                     'timer_max', 'running', 'context_rejections', 'last_output_bits'),
                    struct.unpack('<12I', e.read(SYMS['mpp_link'], 48))))
    n = min(len(cap['inL']), len(cap['outL']))
    sp = slice(0, min(n, blocks)); hp = slice(blocks, n)
    res = dict(route_byte_6_initial=route0, eq_calls=cap['calls'], volume_calls=len(cap['outL']), link=link, emu_faults=faults)
    for ch in ('L', 'R'):
        x = np.array(cap['in' + ch][sp], np.float32).ravel(); y = np.array(cap['out' + ch][sp], np.float32).ravel()
        m = G.run_f32(x)
        res[f'speaker_{ch}_samples'] = int(len(x))
        res[f'speaker_{ch}_bit_exact'] = bool(np.array_equal(m.view(np.uint32), y.view(np.uint32)))
        res[f'speaker_{ch}_max_abs_err'] = float(np.max(np.abs(m.astype(float) - y.astype(float)))) if len(x) else None
        nz = np.abs(x) > 0
        res[f'speaker_{ch}_rms_gain_db'] = (round(20 * math.log10(np.sqrt(np.mean(y[len(y)//2:].astype(float)**2)) /
                                                                 np.sqrt(np.mean(x[len(x)//2:].astype(float)**2))), 3)
                                            if nz.any() else None)
        xh = np.array(cap['in' + ch][hp], np.float32); yh = np.array(cap['out' + ch][hp], np.float32)
        res[f'headphone_{ch}_blocks'] = int(len(xh))
        res[f'headphone_{ch}_untouched'] = bool(len(xh) and np.array_equal(xh.view(np.uint32), yh.view(np.uint32)))
    res['PASS'] = bool(not faults and link['faults'] == 0 and link['running'] == 1 and route0 == 0 and
                       cap['calls'] == blocks + hp_blocks and
                       all(res[f'speaker_{c}_bit_exact'] and res[f'headphone_{c}_untouched'] for c in 'LR'))
    print(json.dumps(res, indent=1))
    if '--json' in sys.argv:
        Path(sys.argv[sys.argv.index('--json') + 1]).write_text(json.dumps(res, indent=1) + '\n')
    return 0 if res['PASS'] else 1


if __name__ == '__main__':
    sys.exit(main())
