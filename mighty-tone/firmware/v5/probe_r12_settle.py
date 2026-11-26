#!/usr/bin/env python3
"""Offline probe: does an app-style live preset edit mute the output (listen settle)?

Same boot and dual-ADC 1 kHz input as probe_audio_gate.py. The 200 ms settle is
allowed to finish naturally (no mpp_listen_warm stub) and the output ramp to
complete, then one live-preset byte (*0x2000687c) is rewritten the way a NUX app
CC/SysEx parameter write does, and the next blocks are watched for TX silence.

Edits (one fresh boot each):
  param_reverb : p[70] RVB P1 50 -> 80        (parameter of a bypassed block)
  param_cab    : p[78] CAB P4 level 50 -> 30  (parameter of the active cab)
  param_delay  : p[86] BPM H 0 -> 1           (delay-time byte)
  head_reverb  : p[8] 0x41 -> 0x01            (reverb enabled: structural)
  chain_swap   : p[96]/p[97] swapped          (chain order: structural)

Usage: probe_r12_settle.py <payload.bin> [syms=symbols.json] [edits=a,b] [--json out.json]
"""
import json, math, struct, sys
from pathlib import Path
from unicorn import UC_HOOK_MEM_READ
from unicorn.arm_const import *
import emu
import emulate_v5 as E
from probe_audio_gate import CLOCK, RX, TX, TCD, serve_flash_reads, link_state

ARGS = dict(a.split('=', 1) for a in sys.argv[2:] if '=' in a)
HERE = Path(__file__).resolve().parent
SYMS = {k: int(v, 16) for k, v in json.loads(Path(ARGS.get('syms', HERE / 'out/spcnam01-v5-symbols.json')).read_text()).items()}
SETTLE = 1500   # > 1200-block boot settle + 128-block ramp
WATCH = 400
EDITS = {
    'param_reverb': lambda p: {70: 80},
    'param_cab': lambda p: {78: 30},
    'param_delay': lambda p: {86: 1},
    'head_reverb': lambda p: {8: 0x01},
    'chain_swap': lambda p: {96: p[97], 97: p[96]},
}


def rx_block(k):
    out = b''
    for i in range(8):
        v = 0.02 * math.sin(2 * math.pi * 1000 * (k * 8 + i) / 48000)
        out += struct.pack('<4i', 0, 0, int(max(-0.999, min(0.999, -10 * v)) * 2**31), int(v * 2**31))
    return out


def run(img, edit):
    e = E.machine(img)
    serve_flash_reads(e, img)
    e.run(struct.unpack_from('<I', img, 4)[0], 0x5b30, timeout_s=180)
    e.u.reg_write(UC_ARM_REG_SP, 0x20035f00)
    e.u.reg_write(UC_ARM_REG_LR, emu.RET | 1)
    e.run(0x5672, emu.RET, timeout_s=120)
    for a, v in CLOCK.items():
        e.stub(a, v)
    e.pins.update(CLOCK)
    E.call(e, SYMS['mpp_bank_service'], timeout=300)
    e.u.hook_add(UC_HOOK_MEM_READ, lambda u, *a: u.mem_write(0x2001492c, (50).to_bytes(4, 'little')),
                 begin=0x2001492c, end=0x2001492f)
    irq = struct.unpack_from('<I', img, 0x25fe0)[0]
    silent_after, warm_max, faults, before_silent = 0, 0, 0, 0
    first_silent = None
    for k in range(SETTLE + WATCH):
        h = k & 1
        if k == SETTLE:
            p0 = e.word(0x2000687c)
            cur = e.read(p0, 128)
            for off, val in EDITS[edit](cur).items():
                e.u.mem_write(p0 + off, bytes([val]))
        e.u.mem_write(RX[h], rx_block(k))
        e.u.mem_write(TX[h], b'\x00' * 0x80)
        e.stub(TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
        r = E.call(e, irq, timeout=120)
        if not r['ok']:
            return dict(edit=edit, fault_block=k, **r)
        tx = struct.unpack('<32i', e.read(TX[h], 0x80))
        silent = not any(tx[4 * i] for i in range(8))
        if SETTLE - 100 <= k < SETTLE and silent:
            before_silent += 1
        if k >= SETTLE:
            warm_max = max(warm_max, e.word(SYMS['mpp_listen_warm']))
            if silent:
                silent_after += 1
                if first_silent is None:
                    first_silent = k - SETTLE
    link = link_state(e)
    return dict(edit=edit, silent_blocks_before=before_silent, silent_blocks_after=silent_after,
                silent_ms_after=round(silent_after * 8 / 48, 1), first_silent_block=first_silent,
                listen_warm_max_after=warm_max, faults=link['faults'], running=link['running'],
                listen_enabled=e.word(SYMS['mpp_listen_enabled']))


def main():
    img = Path(sys.argv[1]).read_bytes()
    edits = ARGS.get('edits', ','.join(EDITS)).split(',')
    R = {'payload': sys.argv[1], 'results': []}
    for ed in edits:
        res = run(img, ed)
        R['results'].append(res)
        print(json.dumps(res), flush=True)
    if '--json' in sys.argv:
        Path(sys.argv[sys.argv.index('--json') + 1]).write_text(json.dumps(R, indent=1) + '\n')


if __name__ == '__main__':
    main()
