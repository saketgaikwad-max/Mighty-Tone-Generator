#!/usr/bin/env python3
"""Offline probe: stock vs candidate DAC output level for the same guitar input.

Each image: reset -> 0x5b30, amp_init via 0x5b30, then N audio IRQs through the
image's own IRQ word (0x25fe0) with an identical RX block. Candidate images
also run the V5 boot bank recall and skip its 200 ms settle window, exactly as
probe_audio_gate.py does. Reports per-image steady-state TX peak per slot and
the stock-relative level in dB. FlexSPI IP reads (stock 0x99b0) are served from
the payload image.

chain=A replaces dispatcher 0xda00 in both images with a +-A square wave, so the
comparison isolates the identical post-chain path (preset level, master/route
volume, limiting, DMA packing). route=1 selects the stock headphone route
(byte 6); level sets the preset level byte 0x54 (50 = 0 dB).

Usage: python3 probe_output_level.py <candidate_payload.bin> [blocks=N] [master=0..99]
       [route=0|1] [level=0..100] [chain=A] [syms=symbols.json] [--json out.json]
"""
import json, math, struct, sys
from pathlib import Path
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.arm_const import *
import emu
import emulate_v5 as E

HERE = Path(__file__).resolve().parent
STOCK = E.RF / 'space-firmware-pure.bin'
SYMS = {k: int(v, 16) for k, v in json.loads((HERE / 'out/spcnam01-v5-symbols.json').read_text()).items()}
RX = (0x2001a800, 0x2001a880)
TX = (0x2001a900, 0x2001a980)
TCD = 0x40071018
CLOCK = {0x400ec000: 0x46, 0x400ec004: 23, 0x400ec00c: 1, 0x400ec010: 100_000}
STATE = 0x2000aec8
AMPLITUDE = 0.25


def serve_flash_reads(e, img):
    def h(u, addr, size, data):
        dst, src, n = (u.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        off = (src & 0x0fffffff) - 0x40000
        u.mem_write(dst, img[off:off + n])
        u.reg_write(UC_ARM_REG_R0, 0)
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
    e.u.hook_add(UC_HOOK_CODE, h, begin=0x99b0, end=0x99b0)


def f32(e, a):
    return struct.unpack('<f', e.read(a, 4))[0]


def volume_state(e):
    p8 = e.word(0x2000687c + 8)
    p0 = e.word(0x2000687c)
    ok = lambda p: 0x20000000 <= p < 0x20040000
    return dict(
        route_gain_0x70=f32(e, STATE + 0x70), route_gain_0x74=f32(e, STATE + 0x74),
        hp_gain_0x60_0x64=(f32(e, STATE + 0x60), f32(e, STATE + 0x64)),
        main_gain_0x68_0x6c=(f32(e, STATE + 0x68), f32(e, STATE + 0x6c)),
        master_byte_0x17=e.read(p8 + 0x17, 1)[0] if ok(p8) else None,
        route_byte_6=e.read(p8 + 6, 1)[0] if ok(p8) else None,
        mute_byte_7=e.read(p8 + 7, 1)[0] if ok(p8) else None,
        preset_level_0x54=e.read(p0 + 0x54, 1)[0] if ok(p0) else None,
        level_smoother_0x200102e0=(f32(e, 0x200102e0), f32(e, 0x200102e4)))


def stub_chain(e, amplitude):
    """Replace the active-node dispatcher 0xda00 (stock in both images' caller 0x6f98)
    with a 1 kHz sine at its outputs 0x20010280 (L) / 0x200102a0 (R)."""
    phase = [0]

    def h(u, addr, size, data):
        n = phase[0]
        block = struct.pack('<8f', *[amplitude * math.sin(2 * math.pi * 1000 * (n + i) / 48000) for i in range(8)])
        phase[0] = n + 8
        u.mem_write(0x20010280, block)
        u.mem_write(0x200102a0, block)
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
    e.u.hook_add(UC_HOOK_CODE, h, begin=0xda00, end=0xda00)


def run(path, candidate, blocks, master=None, route=None, level=None, chain=None):
    img = path.read_bytes()
    e = E.machine(img)
    serve_flash_reads(e, img)
    st = e.run(struct.unpack_from('<I', img, 4)[0], 0x5b30, timeout_s=180)
    R = dict(payload=str(path), boot=st)
    e.events.clear()
    e.u.reg_write(UC_ARM_REG_SP, 0x20035f00)
    e.u.reg_write(UC_ARM_REG_LR, emu.RET | 1)
    R['amp_init'] = e.run(0x5672, emu.RET, timeout_s=120)
    # Pin (not just seed) the clock words the V5 IRQ guard reads every block;
    # the harness poll escape would otherwise invert them after 2000 reads.
    e.pins.update(CLOCK)

    def clock_pin(u, kind, addr, size, value, data):
        a = addr & ~3
        u.mem_write(a, CLOCK[a].to_bytes(4, 'little'))
    for a in CLOCK:
        e.u.hook_add(UC_HOOK_MEM_READ, clock_pin, begin=a, end=a + 3)
    # Stock callback 0x11502: input gain target state+0x28 is 1.0 only when byte 5
    # or 9 of [0x20006884] is set (instrument-present status, not modelled here).
    p8 = e.word(0x20006884)
    e.u.mem_write(p8 + 5, b'\x01')
    # Stock preset crossfader 0x119f0 (state 0x2000b3e4) waits for a timer ISR that is
    # not modelled; put it in its settled state: slot current, fade-in done (index 127).
    slot = e.read(p8 + 2, 1)
    e.u.mem_write(0x2000b3e4, slot + slot)
    e.u.mem_write(0x2000b3f0, struct.pack('<3I', 127, 1, 0))
    # Stock global EQ 0x1692e reads 12 band bytes at [0x2000687c+0x18]; main init (not
    # emulated) loads them. 50 per band measures -0.3 dB at 1 kHz (flat).
    e.u.mem_write(e.word(0x2000687c + 0x18), bytes([50] * 12))
    if master is not None:
        e.u.mem_write(p8 + 0x17, bytes([master]))
    if route is not None:
        e.u.mem_write(p8 + 6, bytes([route]))
    if candidate:
        R['bank_service'] = E.call(e, SYMS['mpp_bank_service'], timeout=300)['ok']

    if level is not None:
        e.u.mem_write(e.word(0x2000687c) + 0x54, bytes([level]))
    if chain is not None:
        stub_chain(e, chain)

    def gpt_pin(u, kind, addr, size, value, data):
        u.mem_write(0x2001492c, (50).to_bytes(4, 'little'))
    e.u.hook_add(UC_HOOK_MEM_READ, gpt_pin, begin=0x2001492c, end=0x2001492f)

    # Slot 3 of each 4-word RX frame is the mono guitar ADC channel; square wave.
    rx = b''.join(struct.pack('<4i', 0, 0, 0, int(AMPLITUDE * 2**31 * (1 if (i & 1) else -1)))
                  for i in range(8))
    irq = struct.unpack_from('<I', img, 0x25fe0)[0]
    peaks = []
    for k in range(blocks):
        h = k & 1
        e.u.mem_write(RX[h], rx)
        e.u.mem_write(TX[h], b'\x00' * 0x80)
        e.stub(TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
        if candidate and k >= 1 and e.word(SYMS['mpp_listen_enabled']):
            e.stub(SYMS['mpp_listen_warm'], 0)
        r = E.call(e, irq, timeout=120)
        if not r['ok']:
            R['irq_fault'] = dict(block=k, **r)
            break
        tx = struct.unpack('<32i', e.read(TX[h], 0x80))
        peaks.append([max(abs(tx[4 * i + s]) for i in range(8)) for s in range(4)])
    R['volume_state'] = volume_state(e)
    if candidate:
        n = ('magic', 'schema', 'ready', 'callbacks', 'faults', 'model_crc', 'generation', 'runs',
             'timer_max', 'running', 'context_rejections', 'last_output_bits')
        R['link'] = dict(zip(n, struct.unpack('<12I', e.read(SYMS['mpp_link'], 48))))
        R['listen_enabled'] = e.word(SYMS['mpp_listen_enabled'])
        R['last_nonzero_block'] = next((len(peaks) - 1 - i for i, p in enumerate(reversed(peaks)) if any(p)), None)
    R['blocks_run'] = len(peaks)
    tail = peaks[-60:] if peaks else []
    R['steady_peak_per_slot'] = [max(p[s] for p in tail) for s in range(4)] if tail else None
    R['first_nonzero_block'] = next((i for i, p in enumerate(peaks) if any(p)), None)
    return R


def db(a, b):
    return None if not a or not b else round(20 * math.log10(a / b), 2)


def main():
    cand = Path(sys.argv[1])
    kv = dict(a.split('=') for a in sys.argv[2:] if '=' in a)
    blocks = int(kv.get('blocks', 400))
    if 'syms' in kv:
        SYMS.clear()
        SYMS.update({k: int(v, 16) for k, v in json.loads(Path(kv['syms']).read_text()).items()})
    opt = lambda k: int(kv[k]) if k in kv else None
    settings = dict(master=opt('master'), route=opt('route'), level=opt('level'),
                    chain=float(kv['chain']) if 'chain' in kv else None)
    out = dict(input_peak=int(AMPLITUDE * 2**31), blocks=blocks, **settings)
    out['stock'] = run(STOCK, False, blocks, **settings)
    print('stock', json.dumps(out['stock'], default=str), flush=True)
    out['candidate'] = run(cand, True, blocks, **settings)
    print('candidate', json.dumps(out['candidate'], default=str), flush=True)
    s, c = out['stock']['steady_peak_per_slot'], out['candidate']['steady_peak_per_slot']
    if s and c:
        out['candidate_vs_stock_db'] = [db(c[i], s[i]) for i in range(4)]
        out['stock_peak_overall'], out['candidate_peak_overall'] = max(s), max(c)
        out['overall_candidate_vs_stock_db'] = db(max(c), max(s))
    print(json.dumps({k: out.get(k) for k in ('candidate_vs_stock_db', 'stock_peak_overall',
                                              'candidate_peak_overall', 'overall_candidate_vs_stock_db')}))
    if '--json' in sys.argv:
        Path(sys.argv[sys.argv.index('--json') + 1]).write_text(json.dumps(out, indent=1, default=str) + '\n')


if __name__ == '__main__':
    main()
