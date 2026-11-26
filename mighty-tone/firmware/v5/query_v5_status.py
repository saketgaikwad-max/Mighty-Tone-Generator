#!/usr/bin/env python3
"""Read V5 audio-engine status from the amp over USB MIDI (SysEx id 4 'N' 'P').

Request  F0 43 58 70 04 02 'N' 'P' <page> F7
Reply    F0 43 58 70 04 02 01 <page> <error> v0 v1 v2 v3 v4 F7   (value = sum v_i << 7i)

Pages 0..11 are mpp_link words. Page 12 latches the IRQ DWT snapshot, 13..22 read it.
Works on r6 and later (SysEx id 4 handler A installed). Read-only: no state is changed.

Usage: .venv-midi/bin/python query_v5_status.py [port-substring]
"""
import sys, time
import mido

LINK = ['magic', 'schema', 'ready', 'callbacks', 'faults', 'model_crc', 'generation', 'runs',
        'timer_max_us', 'running', 'context_rejections', 'last_output_bits']
IRQ = ['sequence', 'accepted', 'rejected', 'flags', 'last_cycles', 'max_cycles',
       'entry_ctrl', 'exit_ctrl', 'entry_epoch', 'exit_epoch']


def pick(names, want):
    for n in names:
        if want.lower() in n.lower():
            return n
    sys.exit(f'No MIDI port matching {want!r}. Ports: {names}')


def query(out, inp, page):
    for _ in inp.iter_pending():
        pass
    out.send(mido.Message('sysex', data=[0x43, 0x58, 0x70, 0x04, 0x02, ord('N'), ord('P'), page]))
    end = time.time() + 1.0
    while time.time() < end:
        for m in inp.iter_pending():
            d = list(m.data) if m.type == 'sysex' else []
            if d[:6] == [0x43, 0x58, 0x70, 0x04, 0x02, 0x01] and len(d) >= 13 and d[6] == page:
                return d[7], sum(v << (7 * i) for i, v in enumerate(d[8:13]))
        time.sleep(0.01)
    return None, None


def main():
    want = sys.argv[1] if len(sys.argv) > 1 else 'NUX'
    print('MIDI inputs:', mido.get_input_names())
    print('MIDI outputs:', mido.get_output_names())
    with mido.open_output(pick(mido.get_output_names(), want)) as out, \
         mido.open_input(pick(mido.get_input_names(), want)) as inp:
        vals = {}
        for page, name in enumerate(LINK):
            err, v = query(out, inp, page)
            vals[name] = v
            print(f'page {page:2d} {name:18s} ' + ('NO REPLY' if err is None else f'err={err} value={v} (0x{v:08x})'))
        err, v = query(out, inp, 12)
        if err == 0:
            for i, name in enumerate(IRQ):
                e2, v2 = query(out, inp, 13 + i)
                print(f'page {13 + i:2d} irq.{name:14s} ' + ('NO REPLY' if e2 is None else f'err={e2} value={v2}'))
        else:
            print('page 12 IRQ snapshot:', 'NO REPLY' if err is None else f'err={err}')
        err, v = query(out, inp, 23)
        print('page 23 listen (bit0 enabled, bit1 warming, bit2 ramp done):', v)
        err, v = query(out, inp, 25)
        print('page 25 bank (bits0-7 current slot, 8-15 occupied mask):', None if v is None else hex(v))

        print('\nVERDICT:')
        if vals.get('faults') is None:
            print('  no reply - V5 SysEx probe not reachable on this port')
        elif vals['faults'] == 0 and vals['running'] == 1:
            print('  engine running, no faults: silence is NOT the fault latch (look at gain/route)')
        elif vals['timer_max_us'] is not None and vals['timer_max_us'] >= 150:
            print(f'  FAULT LATCH from IRQ overrun: worst block {vals["timer_max_us"]} us >= 150 us limit')
        else:
            print(f'  FAULT LATCH (faults={vals["faults"]}, running={vals["running"]}, '
                  f'timer_max={vals["timer_max_us"]} us < 150): non-finite output or GPT/DMA guard')


if __name__ == '__main__':
    main()
