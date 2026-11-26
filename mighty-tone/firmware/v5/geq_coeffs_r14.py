#!/usr/bin/env python3
"""r14: factory Space global-EQ coefficients for the V5 software EQ, plus response check.

Evaluates the decompiled stock coefficient builders (rea-audio-geq-model.py: 0x198bc for
the 3rd-order RC net, 0x19fca for the 8 bands) at factory bank 0, rounds them to float32,
then runs the exact float32 Direct Form II Transposed cascade that stock_chain_firmware.cpp
implements and compares its measured magnitude with the model target.

Usage: geq_coeffs_r14.py [--cpp]   (--cpp prints the C++ coefficient table)
"""
import cmath, importlib.util, io, json, math, os, sys, contextlib
from pathlib import Path
import numpy as np
from scipy.signal import lfilter, tf2sos

HERE = Path(__file__).resolve().parent
MODEL = HERE.parent / 'rea-audio-geq-model.py'

cwd = os.getcwd()
spec = importlib.util.spec_from_file_location('geq_model', MODEL)
M = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):
    spec.loader.exec_module(M)
os.chdir(cwd)

FS = M.FS
FACTORY = list(M.fac)
assert FACTORY == [50, 73, 75, 64, 50, 67, 36, 50, 50, 34, 81, 50], FACTORY
FREQS = [50, 82, 200, 400, 1000, 2000, 3000, 5000, 8000, 12000]
TARGET = {50: 7.1, 82: 6.9, 200: 4.7, 400: 2.5, 1000: 1.1, 2000: 1.9,
          3000: 2.8, 5000: 3.9, 8000: 4.6, 12000: 5.0}


def coeffs(g):
    blk3 = list(M.cf(M.base + 0xe4, 12)); blk3[0] = M.T[g[1]]; blk3[1] = M.T[g[10]]
    rc = M.c198bc(FS, blk3)                      # b0 b1 b2 b3 a1 a2 a3
    bands = []
    for b in range(8):
        p = list(M.cf(M.base + 0x114 + b * 0x20, 8)); p[0] = M.T[100 - g[2 + b]]
        bands.append(M.c19fca(FS, p))            # b0 b1 b2 a1 a2
    level = M.lvl(g[0]) * M.lvl(g[11])
    return rc, bands, level


def f32(x):
    return [float(np.float32(v)) for v in x]


rc64, bands64, level = coeffs(FACTORY)
# Steady-state level A x level B (both ramps settle to tbl_1618c(50) = 0.999975) folded
# into the RC numerator so the firmware needs no extra multiply.
RC = f32([c * level for c in rc64[:4]] + rc64[4:])
BANDS = [f32(b) for b in bands64]
# The 3rd-order RC net (pole radius 0.999) loses ~15 dB of float32 SNR as one direct-form
# section (stock DF1: ~66 dB). Factor it in float64 into first-order + biquad sections.
_rc_sos = tf2sos(np.array([c * level for c in rc64[:4]]), np.array([1.0] + rc64[4:]))
RC_SOS = [f32([s[0], s[1], s[2], s[4], s[5]]) for s in _rc_sos]
SECTIONS = RC_SOS + BANDS                       # 10 x {b0 b1 b2 a1 a2}, as in the firmware


def run_f32(x):
    """Bit-faithful float32 model of v5_geq_channel() (no FMA contraction assumed)."""
    F = np.float32
    y = np.asarray(x, dtype=F).copy()
    for c in SECTIONS:
        b0, b1, b2, a1, a2 = map(F, c)
        s0 = s1 = F(0)
        for i in range(len(y)):
            v = y[i]; o = F(b0 * v + s0)
            s0 = F(F(b1 * v - a1 * o) + s1); s1 = F(b2 * v - a2 * o)
            y[i] = o
    return y  # stock's +-4.5 clamp is not reproduced; mpp_output_protect bounds the output


def H_coeffs(f):
    z = cmath.exp(-2j * math.pi * f / FS)
    h = 1
    for b0, b1, b2, a1, a2 in SECTIONS:
        h *= (b0 + b1 * z + b2 * z * z) / (1 + a1 * z + a2 * z * z)
    return abs(h)


def main():
    if '--cpp' in sys.argv:
        print('static const float v5_geq_coeffs[10][5]={')
        for c in SECTIONS:
            print(' {%s},' % ','.join(f'{np.float32(v).item():.9g}f' for v in c))
        print('};')
        return 0
    ok = True
    poles = [max(abs(np.roots([1, c[3], c[4]]))) for c in SECTIONS]
    print('max |pole| per section (RC1, RC2, band0..7):', ' '.join(f'{p:.6f}' for p in poles))
    ok &= all(p < 1 for p in poles)
    n = 1 << 16
    imp = np.zeros(n, np.float32); imp[0] = 1
    h = run_f32(imp)
    spec_ = np.fft.rfft(h.astype(np.float64))
    fr = np.fft.rfftfreq(n, 1 / FS)
    print(f'level A*B = {level:.7f}; tail |h| last 1k = {np.max(np.abs(h[-1000:])):.2e}')
    print(f"{'Hz':>6} {'target':>7} {'model64':>8} {'f32coef':>8} {'f32 FFT':>8} {'err':>6}")
    rows = []
    for f in FREQS:
        m = M.db(M.H(FACTORY, f)); c = 20 * math.log10(H_coeffs(f))
        k = int(round(f * n / FS)); s = 20 * math.log10(abs(spec_[k]))
        e = s - TARGET[f]; good = abs(e) <= 0.5; ok &= good
        rows.append(dict(f=f, target=TARGET[f], model=m, coeff=c, fft=s, err=e))
        print(f'{f:>6} {TARGET[f]:>+7.1f} {m:>+8.3f} {c:>+8.3f} {s:>+8.3f} {e:>+6.2f} {"PASS" if good else "FAIL"}')
    band = [100 * 1.12**k for k in range(int(math.log(50) / math.log(1.12)))]
    mean = sum(20 * math.log10(H_coeffs(f)) for f in band) / len(band)
    print(f'mean 100 Hz-5 kHz = {mean:+.2f} dB (target +3.0)'); ok &= abs(mean - 3.0) <= 0.5
    # Steady sines through the float32 cascade (block-continuous, same as 8-sample blocks).
    for f, amp in ((82, 0.25), (1000, 0.25), (8000, 0.25)):
        t = np.arange(48000) / FS
        x = (amp * np.sin(2 * math.pi * f * t)).astype(np.float32)
        y = run_f32(x)[24000:]
        g = 20 * math.log10(np.sqrt(np.mean(y.astype(np.float64)**2)) / (amp / math.sqrt(2)))
        print(f'sine {f} Hz amp {amp}: gain {g:+.3f} dB')
    rng = np.random.default_rng(1)
    x = (0.3 * np.sin(2 * math.pi * 110 * np.arange(24000) / FS) + 0.1 * rng.standard_normal(24000)).astype(np.float32)
    ref = x.astype(np.float64)
    for c in SECTIONS:
        ref = lfilter(c[:3], [1] + c[3:], ref)
    err = run_f32(x).astype(np.float64) - ref
    snr = 10 * math.log10(np.mean(ref**2) / np.mean(err**2))
    print(f'float32 round-off SNR vs float64 = {snr:.1f} dB (stock 3rd-order DF1 ~66 dB)'); ok &= snr > 75
    json.dump(dict(sections=SECTIONS, rc_direct=RC, level=level, rows=rows, mean=mean, snr=snr),
              open(HERE / 'out/r14-work/geq-coeffs-r14.json', 'w'), indent=1)
    print('RESPONSE', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
