#!/usr/bin/env python3
"""Offline probe: does guitar input reach the DMA TX buffer after boot?

boot -> 0x5b30, amp_init (0x5672), mpp_bank_service (boot recall), then audio
IRQs with a non-zero RX block. Reports link.running, mpp_listen_enabled and
whether TX carries non-zero samples. FlexSPI IP reads (stock 0x99b0) are served
from the payload image, since the emulator does not model the FlexSPI engine.

Usage: python3 probe_audio_gate.py <payload.bin> [blocks=N] [input=slot3|dual|slot2]
                                   [syms=symbols.json] [--json out.json]

input=slot3 : legacy Plug Pro layout, square wave in TDM slot 3 only.
input=dual  : Space V3.0.4 dual-ADC layout, 1 kHz sine; slot 3 = low-gain ADC,
              slot 2 = -10x (+20 dB, inverted, clipped) high-gain ADC.
input=slot2 : high-gain ADC only (slot 3 silent).
"""
import json, math, struct, sys
from pathlib import Path
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.arm_const import *
import emu
import emulate_v5 as E

HERE = Path(__file__).resolve().parent
ARGS = dict(a.split('=', 1) for a in sys.argv[2:] if '=' in a)
SYMS = {k: int(v, 16) for k, v in json.loads(Path(ARGS.get('syms', HERE / 'out/spcnam01-v5-symbols.json')).read_text()).items()}
LINK = SYMS['mpp_link']
RX = (0x2001a800, 0x2001a880)
TX = (0x2001a900, 0x2001a980)
TCD = 0x40071018
CLOCK = {0x400ec000: 0x46, 0x400ec004: 23, 0x400ec00c: 1, 0x400ec010: 100_000}


def link_state(e):
    n = ('magic', 'schema', 'ready', 'callbacks', 'faults', 'model_crc',
         'generation', 'runs', 'timer_max', 'running', 'context_rejections', 'last_output_bits')
    return dict(zip(n, struct.unpack('<12I', e.read(LINK, 48))))


def serve_flash_reads(e, img):
    def h(u, addr, size, data):
        dst, src, n = (u.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        off = (src & 0x0fffffff) - 0x40000
        u.mem_write(dst, img[off:off + n])
        u.reg_write(UC_ARM_REG_R0, 0)
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
    e.u.hook_add(UC_HOOK_CODE, h, begin=0x99b0, end=0x99b0)


def main():
    path = Path(sys.argv[1])
    img = path.read_bytes()
    R = {'payload': str(path)}
    e = E.machine(img)
    serve_flash_reads(e, img)
    st = e.run(struct.unpack_from('<I', img, 4)[0], 0x5b30, timeout_s=180)
    R['boot'] = dict(status=st, pc=hex(e.u.reg_read(UC_ARM_REG_PC)))
    print('boot', R['boot'], flush=True)

    e.events.clear()
    e.u.reg_write(UC_ARM_REG_SP, 0x20035f00)
    e.u.reg_write(UC_ARM_REG_LR, emu.RET | 1)
    st = e.run(0x5672, emu.RET, timeout_s=120)
    R['amp_init'] = dict(status=st, pc=hex(e.u.reg_read(UC_ARM_REG_PC)), events=e.events[:2])
    print('amp_init', R['amp_init'], flush=True)

    for a, v in CLOCK.items():
        e.stub(a, v)

    r = E.call(e, SYMS['mpp_bank_service'], timeout=300)
    page = E.call(e, SYMS['mpp_bank_page'])
    R['bank_service'] = dict(r, bank_page=hex(e.u.reg_read(UC_ARM_REG_R0)))
    R['after_bank_service'] = dict(link=link_state(e),
                                   listen_enabled=e.word(SYMS['mpp_listen_enabled']),
                                   listen_warm=e.word(SYMS['mpp_listen_warm']))
    print('bank_service', R['bank_service'], flush=True)
    print('after_bank_service', R['after_bank_service'], flush=True)

    def gpt_pin(u, kind, addr, size, value, data):
        u.mem_write(0x2001492c, (50).to_bytes(4, 'little'))
    e.u.hook_add(UC_HOOK_MEM_READ, gpt_pin, begin=0x2001492c, end=0x2001492f)

    mode = ARGS.get('input', 'slot3')
    R['input'] = mode

    def rx_block(k):
        if mode == 'slot3':
            return b''.join(struct.pack('<4i', 0, 0, 0, int(0.25 * 2**31 * (1 if (i & 1) else -1)))
                            for i in range(8))
        out = b''
        for i in range(8):
            v = 0.02 * math.sin(2 * math.pi * 1000 * (k * 8 + i) / 48000)
            hi = max(-0.999, min(0.999, -10 * v))
            out += struct.pack('<4i', 0, 0, int(hi * 2**31), 0 if mode == 'slot2' else int(v * 2**31))
        return out

    chain_in = []

    def grab(u, addr, size, data):
        chain_in.append(struct.unpack('<8f', u.mem_read(u.reg_read(UC_ARM_REG_R0), 32)))
    e.u.hook_add(UC_HOOK_CODE, grab, begin=0x6f98, end=0x6f98)
    irq = struct.unpack_from('<I', img, 0x25fe0)[0]
    blocks = []
    for k in range(int(dict(a.split("=") for a in sys.argv[2:] if "=" in a).get("blocks", 6))):
        h = k & 1
        e.u.mem_write(RX[h], rx_block(k))
        chain_in.clear()
        e.u.mem_write(TX[h], b'\xa5' * 0x80)
        e.stub(TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
        if k >= 1 and e.word(SYMS['mpp_listen_enabled']):
            e.stub(SYMS['mpp_listen_warm'], 0)  # skip the 200 ms settle window
        r = E.call(e, irq, timeout=120)
        tx = struct.unpack('<32i', e.read(TX[h], 0x80))
        blocks.append(dict(ok=r['ok'], pc=r['pc'], tx_nonzero=sum(1 for v in tx if v),
                           tx_peak=max(abs(v) for v in tx),
                           running=link_state(e)['running'], runs=link_state(e)['runs'],
                           faults=link_state(e)['faults'],
                           listen_enabled=e.word(SYMS['mpp_listen_enabled']),
                           listen_warm=e.word(SYMS['mpp_listen_warm']),
                           chain_in_peak=max((abs(x) for b in chain_in for x in b), default=None),
                           chain_out=[float('%.3e' % x) for x in struct.unpack('<8f', e.read(SYMS['mpp_link_output'], 32))]))
        print('irq', k, blocks[-1], flush=True)
    R['irq_blocks'] = blocks
    R['guitar_reaches_tx'] = any(b['tx_nonzero'] for b in blocks)
    print('GUITAR REACHES TX:', R['guitar_reaches_tx'])
    if '--json' in sys.argv:
        Path(sys.argv[sys.argv.index('--json') + 1]).write_text(json.dumps(R, indent=1, default=str) + '\n')


if __name__ == '__main__':
    main()
