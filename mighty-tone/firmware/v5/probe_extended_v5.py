#!/usr/bin/env python3
"""Extended, read-only V5 status probe over USB MIDI. Answers "master/route or chain?".

What the firmware can actually report (source audit, src/target/link/*.cpp):
  V5 'N' 'P' pages  F0 43 58 70 04 02 'N' 'P' <page> F7 -> F0 43 58 70 04 02 01 <page> <err> v0..v4 F7
     0..11   mpp_link words (faults, running, timer_max, last_output_bits = ONE sample of main L)
     12      latch IRQ DWT snapshot, 13..22 read it          (irq_timing.cpp)
     23      listen state, 24 buffer, 25 bank                 (listening.cpp, preset_runtime.cpp)
     26..116 err 1 here: the effect profiler is not linked in --active-chain builds
     117     codec filter page                                (codec_startup.cpp)
     118     0xac010001 graph identity, 119..123 mpp_graph_stats (active_chain.cpp):
             plan node count, plan rebuilds, stock node calls and custom node calls
             in the last block, invalid plans
  No page, and no stock command, returns settings[6] (route), settings[7] or
  settings[0x17] (master), a per-block peak or NAM in/out levels. Master/route
  are therefore tested indirectly (knob sweep below).
  Stock NUX read commands (handler A, read-only, same as the NUX app/editor):
     0x0c    live preset: F0 43 58 70 0C 02 <slot> <128 preset bytes> F7  (p[9] cab, p[84] level)
     0x15    status: settings[2], [0x18], [0x76], [0x77], [0x78], [0x1b] (GEQ bank)
     0x1c    GEQ bank: request byte >= 4 returns the LIVE bank 0x20006a68 (12 used bytes)
  V5 'N' 'G' op 0: decoded NAM controls p[27..32] of the live preset.
  Stock wire encoding (0x14fa8) sends b & 0x7f, or b & 0x0f when bit 7 is set: a
  stored 0xFF byte therefore reads back as 15.

Usage:  .venv-midi/bin/python probe_extended_v5.py [port-substring] [samples=N] [knob=SECONDS]
                                                   [pages=0-50] [--json out.json]
  samples=N  page-11 samples while you strum (default 150, ~2-4 s)
  knob=S     after the scan: strum continuously and sweep MASTER min->max->min for S seconds
             (default 0 = skip). The master table spans ~100 dB (byte 0 = -94 dB, 99 = +5.8 dB
             incl. the 2.0 main route gain); a stuck master shows no change at all.
Read-only: no write, save, reset or listen-arm command is ever sent.
"""
import json, math, struct, sys, time
import mido

HDR = [0x43, 0x58, 0x70]
LINK = ['magic', 'schema', 'ready', 'callbacks', 'faults', 'model_crc', 'generation', 'runs',
        'timer_max_us', 'running', 'context_rejections', 'last_output_bits']
IRQ = ['sequence', 'accepted', 'rejected', 'flags', 'last_cycles', 'max_cycles',
       'entry_ctrl', 'exit_ctrl', 'entry_epoch', 'exit_epoch']
GRAPH = {119: 'plan_nodes', 120: 'plan_rebuilds', 121: 'stock_calls_last_block',
         122: 'custom_calls_last_block', 123: 'invalid_plans'}
NODE = {1: 'CMP', 2: 'EFX', 3: 'AMP/NAM', 4: 'EQ', 5: 'NG', 6: 'MOD', 7: 'DLY', 8: 'RVB', 9: 'CAB'}
GEQ = ['levelA', 'rc1', 'b1', 'b2', 'b3', 'b4', 'b5', 'b6', 'b7', 'b8', 'rc2', 'levelB', 'x12', 'x13']
MASTER_DB = {0: -94.0, 1: -63.7, 5: -50.0, 10: -44.0, 20: -34.0, 50: -14.0, 80: 0.0, 99: 5.8}


def f32(bits):
    return struct.unpack('<f', struct.pack('<I', bits & 0xffffffff))[0]


def dbfs(x):
    return 20 * math.log10(abs(x)) if x and math.isfinite(x) else float('-inf')


def pick(names, want):
    for n in names:
        if want.lower() in n.lower():
            return n
    sys.exit(f'No MIDI port matching {want!r}. Ports: {names}')


class Amp:
    def __init__(self, out, inp):
        self.out, self.inp = out, inp

    def ask(self, data, match, minlen, timeout=1.0):
        for _ in self.inp.iter_pending():
            pass
        self.out.send(mido.Message('sysex', data=data))
        end = time.time() + timeout
        while time.time() < end:
            for m in self.inp.iter_pending():
                d = list(m.data) if m.type == 'sysex' else []
                if d[:len(match)] == match and len(d) >= minlen:
                    return d
            time.sleep(0.002)
        return None

    def page(self, page):
        d = self.ask(HDR + [4, 2, ord('N'), ord('P'), page], HDR + [4, 2, 1, page], 13)
        return (None, None) if d is None else (d[7], sum(v << (7 * i) for i, v in enumerate(d[8:13])))

    def stock(self, cmd, extra=(), n=0):
        d = self.ask(HDR + [cmd, 2] + list(extra), HDR + [cmd, 2], 5 + n)
        return None if d is None else d[5:]

    def nam_controls(self):
        d = self.ask(HDR + [4, 2, ord('N'), ord('G'), 1, 0, 127, 0, 1], HDR + [4, 2, ord('N'), ord('G'), 1, 64], 20)
        return None if d is None else dict(error=d[12], active=d[13], controls=d[14:20])


def sample_output(amp, n):
    vals = []
    for _ in range(n):
        e, v = amp.page(11)
        if e == 0:
            vals.append(f32(v))
    return vals


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--') and '=' not in a]
    kv = dict(a.split('=', 1) for a in sys.argv[1:] if '=' in a)
    jpath = sys.argv[sys.argv.index('--json') + 1] if '--json' in sys.argv else None
    want = args[0] if args else 'NUX'
    lo, hi = (int(x) for x in kv.get('pages', '0-50').split('-'))
    report = {}
    print('MIDI inputs:', mido.get_input_names())
    print('MIDI outputs:', mido.get_output_names())
    with mido.open_output(pick(mido.get_output_names(), want)) as out, \
         mido.open_input(pick(mido.get_input_names(), want)) as inp:
        amp = Amp(out, inp)

        print('\n== V5 NP page scan')
        pages = {}
        for p in list(range(lo, hi + 1)) + [117, 118, 119, 120, 121, 122, 123]:
            if p in pages:
                continue
            e, v = amp.page(p)
            pages[p] = (e, v)
            if p == 12 and e == 0:
                for q in range(13, 23):
                    pages[q] = amp.page(q)
        responding = sorted(p for p, (e, _) in pages.items() if e == 0)
        erroring = sorted(p for p, (e, _) in pages.items() if e not in (None, 0))
        silent = sorted(p for p, (e, _) in pages.items() if e is None)
        for p in sorted(pages):
            e, v = pages[p]
            name = (LINK[p] if p < 12 else 'irq.latch' if p == 12 else f'irq.{IRQ[p - 13]}' if p < 23 else
                    {23: 'listen', 24: 'buffer', 25: 'bank', 117: 'codec_filter',
                     118: 'graph_identity'}.get(p, GRAPH.get(p, '')))
            if e == 0 or (p <= 25 or p >= 117):
                extra = f'  ({f32(v):.3e} = {dbfs(f32(v)):.1f} dBFS)' if p == 11 and e == 0 else ''
                print(f'  page {p:3d} {name:24s} ' + ('NO REPLY' if e is None else f'err={e} value={v} (0x{v:08x}){extra}'))
        print(f'  responding (err=0): {responding}')
        print(f'  error reply: {len(erroring)} pages ({erroring[0] if erroring else "-"}..{erroring[-1] if erroring else "-"})'
              f'   no reply: {silent}')
        link = {LINK[p]: pages[p][1] for p in range(12) if p in pages}
        graph = {GRAPH[p]: pages[p][1] for p in GRAPH if pages.get(p, (None,))[0] == 0}
        report.update(pages={p: list(v) for p, v in pages.items()}, link=link, graph=graph)

        print('\n== stock 0x0C live preset')
        pre = amp.stock(0x0c, n=129)
        preset = None
        if pre is None:
            print('  NO REPLY')
        else:
            slot, preset = pre[0], pre[1:129]
            heads = {i: preset[i] for i in range(1, 10)}
            print(f'  slot (settings[2]) = {slot}')
            print('  heads: ' + ', '.join(f'{NODE[i]}=0x{h:02x}{"(off)" if h & 64 else ""}' for i, h in heads.items()))
            print(f'  CAB p[9]=0x{preset[9]:02x}: model {preset[9] & 63}, '
                  f'{"BYPASSED" if preset[9] & 64 else "enabled"}; params p[75..80]={preset[75:81]}')
            print(f'  preset level p[84]={preset[84]} ({(preset[84] - 50) * 0.24:+.2f} dB)')
            print(f'  NAM p[27..32]={preset[27:33]}  marker p[0x7D..0x7F]={preset[125:128]}')
            print(f'  chain p[89..99]={preset[89:100]}')
            report['preset'] = dict(slot=slot, bytes=preset)

        print('\n== V5 NG NAM controls (decoded)')
        nam = amp.nam_controls()
        if nam is None:
            print('  NO REPLY')
        else:
            c = nam['controls']
            print(f'  active={nam["active"]} err={nam["error"]} controls={c}: input {(c[0] - 48) * .5:+.1f} dB, '
                  f'tone {c[1] - 12:+d}/{c[2] - 12:+d}/{c[3] - 12:+d} dB, mix {c[4]} %, output {(c[5] - 48) * .5:+.1f} dB')
            report['nam'] = nam

        print('\n== stock 0x15 status')
        st = amp.stock(0x15, n=6)
        if st is None:
            print('  NO REPLY')
        else:
            print(f'  settings[2]={st[0]} [0x18]={st[1]} [0x76..0x78]={st[2:5]} [0x1b] GEQ bank={st[5]}')
            report['status'] = st[:6]

        print('\n== stock 0x1C global EQ (live bank 0x20006a68, then stored banks 0..3)')
        geq = {}
        for bank in (4, 0, 1, 2, 3):
            g = amp.stock(0x1c, [bank], n=15)
            if g is None:
                print(f'  bank {bank}: NO REPLY')
                continue
            geq[bank] = g[1:15]
            label = f'LIVE (selected bank {g[0]})' if bank == 4 else f'stored {bank}'
            print(f'  {label:22s} ' + ' '.join(f'{n}={v}' for n, v in zip(GEQ[:12], g[1:13])))
        report['geq'] = geq

        print('\n== page 11 sampling: STRUM CONTINUOUSLY NOW')
        time.sleep(1.0)
        vals = sample_output(amp, int(kv.get('samples', 150)))
        peak = max((abs(v) for v in vals), default=0.0)
        rms = math.sqrt(sum(v * v for v in vals) / len(vals)) if vals else 0.0
        print(f'  {len(vals)} samples: peak |out| = {peak:.3e} ({dbfs(peak):.1f} dBFS), '
              f'rms {rms:.3e} ({dbfs(rms):.1f} dBFS), exact zeros {sum(v == 0 for v in vals)}')
        report['strum'] = dict(n=len(vals), peak=peak, rms=rms)

        sweep = None
        secs = float(kv.get('knob', 0))
        if secs > 0:
            print(f'\n== master knob sweep, {secs:.0f} s: keep strumming, turn MASTER min -> max -> min')
            time.sleep(1.5)
            windows, end = [], time.time() + secs
            while time.time() < end:
                w = sample_output(amp, 20)
                if w:
                    windows.append(max(abs(v) for v in w))
                    print(f'  window peak {windows[-1]:.3e} ({dbfs(windows[-1]):7.1f} dBFS)', flush=True)
            live = [w for w in windows if w > 0]
            sweep = dbfs(max(live)) - dbfs(min(live)) if len(live) > 1 else 0.0
            print(f'  swing across windows: {sweep:.1f} dB')
            report['knob_sweep_db'] = sweep

    print('\nVERDICT:')
    if link.get('faults') is None:
        print('  no reply - V5 SysEx probe not reachable on this port')
    elif link['faults'] or link.get('running') != 1:
        print(f'  FAULT LATCH (faults={link["faults"]}, running={link.get("running")}, '
              f'timer_max={link.get("timer_max_us")} us): not a gain problem; see query_v5_status.py')
    else:
        print(f'  engine running, 0 faults, worst GPT window {link.get("timer_max_us")} us')
        if graph:
            print(f'  graph plan: {graph.get("plan_nodes")} nodes, {graph.get("stock_calls_last_block")} stock '
                  f'calls last block, {graph.get("invalid_plans")} invalid plans')
            if graph.get('invalid_plans'):
                print('  -> CHAIN: invalid plans were seen; an invalid plan outputs exact zeros')
        if preset is not None:
            enabled = [i for i in range(1, 10) if not preset[i] & 64]
            print(f'  enabled nodes in live preset: {[NODE[i] for i in enabled]}')
            if graph.get('plan_nodes') is not None:
                if graph['plan_nodes'] == len(enabled) - (9 in enabled):
                    print('  -> CAB is enabled in the preset but NOT in the plan: r11b (cab bypass) firmware is running')
                elif graph['plan_nodes'] == len(enabled):
                    print('  -> plan matches the preset (cab IR active if enabled): r10/r10a/r11 firmware')
            if preset[84] < 20:
                print(f'  -> preset level p[84]={preset[84]} is low ({(preset[84] - 50) * .24:+.1f} dB), but bounded at -12 dB')
            if not preset[9] & 64 and graph.get('plan_nodes', 0) == len(enabled):
                print('  -> cab IR is in the chain: its IR data is the main unverified chain stage (r7+, never heard)')
        if 4 in geq and min(geq[4][:12]) < 20:
            print(f'  -> live GEQ bank has low bytes {geq[4][:12]} (only matters to r6..r10, which call the EQ)')
        print(f'  strum peak {dbfs(peak):.1f} dBFS (expect >= -40 dBFS at master max; idle r10 read -177 dBFS)')
        if vals and all(v == 0 for v in vals):
            print('  -> exact zeros: main route gain has decayed to 0 => ROUTE = HEADPHONE (settings[6]=1) or a zero stage')
        elif peak >= 1e-3:
            print('  -> output level is healthy at the engine; silence would be after TX (codec/amp), not gain')
        else:
            print(f'  -> {(-40 - dbfs(peak)):.0f} dB too quiet at the engine output. Route is MAIN (a headphone route '
                  'decays main to exact zero within seconds, this reading is non-zero and follows the strings)')
            if sweep is None:
                print('     MASTER vs CHAIN undecided: re-run with knob=15 and sweep MASTER while strumming')
            elif sweep >= 50:
                print(f'     master knob is LIVE ({sweep:.0f} dB swing) => the deficit is in the CHAIN '
                      '(cab IR first: flash r11b; then NAM/preset level)')
            elif sweep < 25:
                print(f'     master knob is DEAD ({sweep:.0f} dB swing, expect ~100) => MASTER byte 0x17 stuck low '
                      '(table[0] = -94 dB fits the deficit); look at the knob ADC path, not the chain')
            else:
                print(f'     inconclusive {sweep:.0f} dB swing: repeat with a steadier strum and a full knob sweep')
    if jpath:
        with open(jpath, 'w') as f:
            json.dump(report, f, indent=1, default=list)
        print(f'\nJSON: {jpath}')


if __name__ == '__main__':
    main()
