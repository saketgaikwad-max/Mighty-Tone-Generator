#!/usr/bin/env python3
"""Offline end-to-end level audit: guitar RX -> chain input -> NAM in/out -> pre-volume -> DAC TX.

Boots the image (reset -> 0x5b30, amp_init), applies the same harness settings
as probe_output_level.py (input-present byte 5, crossfader settled, EQ bands 50),
then feeds a plucked-string DI on the Space dual-ADC RX (slot 3 = v, slot 2 =
-10 v clipped). For a candidate, each requested slot is recalled through the
real mpp_bank_request + mpp_bank_service path and the 200 ms settle is skipped.
Stock runs its own boot preset (stock amp); its retired-in-V5 AMP background
0x568a is called every 4 blocks so the stock amp overlay loads (state 0x20019916 = 2).
The first warm=N blocks (default 400) settle the gain smoothers and are not measured.

Taps (RMS and peak over the steady part):
  chain_in  : r0 buffer at 0x6f98 entry (both images)
  nam_in    : r0 at mpp_stock_amp_process entry (candidate; before NAM input gain)
  nam_out   : r2 buffer at mpp_nam_output entry (raw model output)
  pre_vol   : stock 0x2000b160 at 0x1169e / V5 mpp_link_output at mpp_output_volume
  tx        : DMA TX slot 0 (main L) and slot 2 (headphone L), normalised to 2^31

Usage: probe_r5_levels.py <payload|stock> [slots=0,1,..] [peak=0.1] [master=50]
       [blocks=N] [warm=N] [stock_slot=0..6] [syms=symbols.json] [--json out.json]
"""
import json, math, struct, sys
from pathlib import Path
import numpy as np
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.arm_const import *
import emu
import emulate_v5 as E
import probe_audio_gate as P

HERE = Path(__file__).resolve().parent
STOCK = E.RF / 'space-firmware-pure.bin'
FRONT_GAIN = 1.8076  # 0x2000af14; slot 2 path is -10 x 0.1 x -1.0 = slot 3 level


def pluck(n, fs=48000, seed=1):
    rng = np.random.default_rng(seed)
    out = np.zeros(n)
    t0 = 0
    for f in [110.0, 146.8, 196.0, 82.4, 246.9, 329.6]:
        m = min(n // 6 + 1, n - t0)
        if m <= 0:
            break
        N = int(fs / f); buf = rng.uniform(-1, 1, N); y = np.zeros(m)
        for k in range(m):
            y[k] = buf[k % N]; buf[k % N] = 0.996 * 0.5 * (buf[k % N] + buf[(k + 1) % N])
        out[t0:t0 + m] = y; t0 += m
    return out / np.max(np.abs(out))


def stats(x):
    x = np.asarray(x, dtype=np.float64)
    if not len(x):
        return None
    rms = float(np.sqrt(np.mean(x * x))); pk = float(np.max(np.abs(x)))
    return dict(rms=rms, peak=pk, rms_dbfs=round(20 * math.log10(max(rms, 1e-12)), 2),
                peak_dbfs=round(20 * math.log10(max(pk, 1e-12)), 2))


def boot(img, master):
    e = E.machine(img)
    P.serve_flash_reads(e, img)
    e.run(struct.unpack_from('<I', img, 4)[0], 0x5b30, timeout_s=180)
    e.u.reg_write(UC_ARM_REG_SP, 0x20035f00)
    e.u.reg_write(UC_ARM_REG_LR, emu.RET | 1)
    e.run(0x5672, emu.RET, timeout_s=120)
    # Pin (not just seed) the clock words the V5 IRQ guard reads every block;
    # the harness poll escape would otherwise invert them after 2000 reads.
    e.pins.update(P.CLOCK)
    for a in P.CLOCK:
        e.u.hook_add(UC_HOOK_MEM_READ, lambda u, k, ad, s, v, d: u.mem_write(ad & ~3, P.CLOCK[ad & ~3].to_bytes(4, 'little')),
                     begin=a, end=a + 3)
    e.u.hook_add(UC_HOOK_MEM_READ, lambda u, *a: u.mem_write(0x2001492c, (50).to_bytes(4, 'little')),
                 begin=0x2001492c, end=0x2001492f)
    p8 = e.word(0x20006884)
    e.u.mem_write(p8 + 5, b'\x01')
    slot = e.read(p8 + 2, 1)
    e.u.mem_write(0x2000b3e4, slot + slot)
    e.u.mem_write(0x2000b3f0, struct.pack('<3I', 127, 1, 0))
    e.u.mem_write(e.word(0x2000687c + 0x18), bytes([50] * 12))
    e.u.mem_write(p8 + 0x17, bytes([master]))
    return e


def feed(e, img, sig, syms, candidate):
    taps = {k: [] for k in ('chain_in', 'nam_in', 'nam_out', 'pre_vol')}
    on = [False]

    def grab(name, reg, n=8):
        def h(u, a, s, d):
            if on[0]:
                taps[name].extend(struct.unpack('<8f', u.mem_read(u.reg_read(reg), 32)))
        return h
    hs = [e.u.hook_add(UC_HOOK_CODE, grab('chain_in', UC_ARM_REG_R0), begin=0x6f98, end=0x6f98)]
    if candidate:
        for name, sym, reg in (('nam_in', 'mpp_stock_amp_process', UC_ARM_REG_R0),
                               ('nam_out', 'mpp_nam_output', UC_ARM_REG_R2),
                               ('pre_vol', 'mpp_output_volume', UC_ARM_REG_R0)):
            a = syms[sym] & ~1
            hs.append(e.u.hook_add(UC_HOOK_CODE, grab(name, reg), begin=a, end=a))
    else:
        def pv(u, a, s, d):
            if on[0]:
                taps['pre_vol'].extend(struct.unpack('<8f', u.mem_read(0x2000b160, 32)))
        hs.append(e.u.hook_add(UC_HOOK_CODE, pv, begin=0x1169e, end=0x1169e))
    irq = struct.unpack_from('<I', img, 0x25fe0)[0] if candidate else 0xac4d
    tx0, tx2 = [], []
    blocks = len(sig) // 8
    warm = int(KV.get('warm', 400))
    blocks += warm
    for k in range(blocks):
        if not candidate and k % 4 == 0:
            E.call(e, 0x568b, timeout=60)
        h = k & 1
        rx = b''
        for i in range(8):
            v = float(sig[(k * 8 + i) % len(sig)])
            rx += struct.pack('<4i', 0, 0, int(max(-0.999, min(0.999, -10 * v)) * 2**31), int(v * 2**31))
        e.u.mem_write(P.RX[h], rx)
        e.u.mem_write(P.TX[h], b'\x00' * 0x80)
        e.stub(P.TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
        if candidate and e.word(syms['mpp_listen_enabled']):
            e.stub(syms['mpp_listen_warm'], 0)
        on[0] = k >= warm
        r = E.call(e, irq, timeout=120)
        if not r['ok']:
            return dict(fault=dict(block=k, **r))
        if k >= warm:
            tx = struct.unpack('<32i', e.read(P.TX[h], 0x80))
            tx0 += [tx[4 * i] / 2**31 for i in range(8)]
            tx2 += [tx[4 * i + 2] / 2**31 for i in range(8)]
    for h_ in hs:
        e.u.hook_del(h_)
    out = {k: stats(v) for k, v in taps.items() if v}
    out['tx_main'] = stats(tx0); out['tx_headphone'] = stats(tx2)
    if candidate:
        n = ('magic', 'schema', 'ready', 'callbacks', 'faults', 'model_crc', 'generation', 'runs',
             'timer_max', 'running', 'context_rejections', 'last_output_bits')
        out['link'] = dict(zip(n, struct.unpack('<12I', e.read(syms['mpp_link'], 48))))
        out['listen_enabled'] = e.word(syms['mpp_listen_enabled'])
    return out


KV = dict(a.split('=', 1) for a in sys.argv[2:] if '=' in a)


def main():
    target = sys.argv[1]
    kv = KV
    candidate = target != 'stock'
    path = STOCK if not candidate else Path(target)
    img = path.read_bytes()
    syms = {k: int(v, 16) for k, v in json.loads(Path(kv.get('syms', HERE / 'out/spcnam01-v5-symbols.json')).read_text()).items()}
    peak = float(kv.get('peak', 0.1)); master = int(kv.get('master', 50)); blocks = int(kv.get('blocks', 900))
    sig = pluck((blocks + int(kv.get('warm', 400))) * 8) * (peak / FRONT_GAIN)
    e = boot(img, master)
    R = dict(payload=str(path), chain_in_target_peak=peak, master=master, blocks=blocks, slots={})
    if candidate:
        E.call(e, syms['mpp_bank_service'], timeout=300)
        slots = [int(s) for s in kv.get('slots', '0,1,2,3,4,5,6').split(',')]
        for s in slots:
            E.call(e, syms['mpp_bank_request'], (s,), timeout=60)
            E.call(e, syms['mpp_bank_service'], timeout=300)
            p0 = e.word(0x2000687c)
            res = feed(e, img, sig, syms, True)
            res['preset_level_0x54'] = e.read(p0 + 0x54, 1)[0]
            res['nam_ctrl_27_35'] = list(e.read(p0 + 27, 9))
            res['route_byte_6'] = e.read(e.word(0x20006884) + 6, 1)[0]
            R['slots'][s] = res
            print('slot', s, json.dumps({k: (v['rms_dbfs'], v['peak_dbfs']) if isinstance(v, dict) and 'rms' in v else v
                                         for k, v in res.items() if k != 'link'}), 'faults', res.get('link', {}).get('faults'), flush=True)
    else:
        if 'stock_slot' in kv:
            E.call(e, 0x73d1, (int(kv['stock_slot']),), timeout=60)
            p8 = e.word(0x20006884)
            e.u.mem_write(p8 + 0x17, bytes([master]))
        res = feed(e, img, sig, syms, False)
        res['preset_level_0x54'] = e.read(e.word(0x2000687c) + 0x54, 1)[0]
        res['amp_type_byte3'] = e.read(e.word(0x2000687c) + 3, 1)[0]
        res['route_byte_6'] = e.read(e.word(0x20006884) + 6, 1)[0]
        R['slots']['stock'] = res
        print('stock', json.dumps({k: (v['rms_dbfs'], v['peak_dbfs']) if isinstance(v, dict) and 'rms' in v else v
                                   for k, v in res.items()}), flush=True)
    if '--json' in sys.argv:
        Path(sys.argv[sys.argv.index('--json') + 1]).write_text(json.dumps(R, indent=1, default=str) + '\n')


if __name__ == '__main__':
    main()
