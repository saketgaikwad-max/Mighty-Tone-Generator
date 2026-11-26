#!/usr/bin/env python3
"""
Rough guitar sketch of "Neither Shore" — capo 4, sounding C#.
Synthesized plucked strings (Karplus–Strong). Not a human performance;
meant so you can hear the dramatic arc.
"""

from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

import numpy as np

SR = 44100
BPM = 72.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT  # 4/4
SIXTEENTH = BEAT / 4.0

# Standard tuning MIDI, then +4 for capo.
OPEN_MIDI = [40, 45, 50, 55, 59, 64]  # 6 → 1
CAPO = 4

# Voicings: fret numbers relative to capo. None = mute.
VOICINGS = {
    "open": [0, 0, 0, 0, 0, 0],  # C#9sus4
    "C#7sus2": [None, 0, 2, 0, 0, 0],  # x02000
    "C#sus2/G#": [0, 0, 2, 2, 0, 0],  # 002200
    "C#sus2": [None, 0, 2, 2, 0, 0],  # x02200
    "C#7sus2/B": [3, None, 2, 2, 0, 0],  # 3x2200
    "F#sus2": [None, 0, 0, 2, 3, 0],  # x00230 (A-string drone kept)
    "C#sus4": [None, 0, 2, 2, 3, 0],  # x02230
    "B": [3, 2, 0, 0, 0, 3],  # 320003  (bVII)
    "C#": [None, 0, 2, 2, 2, 0],  # x02220
    "C#add9": [None, 0, 2, 4, 2, 0],  # x02420
    "F#/C#": [None, 0, 0, 2, 3, 2],  # x00232
    "C#maj7": [None, 0, 2, 1, 2, 0],  # x02120
    "A#m": [2, 4, 4, 2, 2, 2],  # 244222
    "F#": [None, None, 0, 2, 3, 2],  # xx0232
    "G#": [0, 2, 2, 1, 0, 0],  # 022100
    "G#sus4": [0, 2, 2, 2, 0, 0],  # 022200
    "F#m": [None, 0, 0, 2, 3, 1],  # x00231
    "C#m": [None, 0, 2, 2, 1, 0],  # x02210
    "C#m/B": [3, 0, 2, 2, 1, 0],  # 302010
    "A": [1, 3, 3, 2, 1, 1],  # 133211  (VI of C#m)
    "C#5": [None, 0, None, None, None, 0],  # pedal 5th
}

# 16th-note cycles. Entries: string number 1–6, tuple = pinch, None = rest.
PATTERNS = {
    "horizon_sparse": [
        5, None, None, 1, None, 3, None, 2,
        5, None, 4, None, 1, None, 2, None,
    ],
    "horizon": [
        5, None, 1, 3, None, 2, 4, None,
        1, None, 3, 2, 5, None, 1, 2,
    ],
    "travis": [
        5, 2, 4, 1, 5, 3, 4, 2,
        5, 2, 4, 1, 5, 3, 4, 1,
    ],
    "gold": [
        (5, 2), 4, 3, 1, 3, 4, 2, 1,
        (5, 2), 1, 3, 2, 4, 1, 3, 2,
    ],
    "sun": [
        (5, 2, 1), 3, (4, 1), 2, (5, 3, 1), 4, 2, 1,
        (5, 2, 1), 3, (4, 1), 2, (5, 3), 4, 3, 1,
    ],
    "afterimage": [
        (5, 1), None, 3, 2, (5, 1), None, 4, 3,
        5, None, 2, 1, 5, None, 3, None,
    ],
    "undertow": [
        5, None, None, 2, 5, None, 1, None,
        4, None, None, 3, 5, None, 2, 1,
    ],
    "depth": [
        (5, 4, 2), 3, 1, 2, (5, 2), 4, 3, 1,
        (5, 4, 2), 3, 1, 2, (5, 3), 4, 2, 1,
    ],
    "neither": [
        5, None, 1, 3, None, 2, 4, None,
        1, None, 3, 2, 5, None, 1, 2,
    ],
    "fade": [
        5, None, None, None, 1, None, None, None,
        5, None, None, None, 1, None, None, None,
    ],
}


def midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def string_midi(string_1to6: int, fret: int) -> int:
    idx = 6 - string_1to6  # 0 = low E
    return OPEN_MIDI[idx] + CAPO + fret


def sounding_map(voicing: list) -> dict[int, int]:
    """string number 1–6 → fret"""
    out = {}
    for i, fret in enumerate(voicing):
        if fret is not None:
            out[6 - i] = fret
    return out


def nearest_sounding(want, sounding: dict[int, int]) -> int | None:
    if not sounding:
        return None
    if isinstance(want, tuple):
        return None
    if want in sounding:
        return want
    available = sorted(sounding)
    return min(available, key=lambda s: (abs(s - want), -s))


def karplus_strong(freq: float, duration: float, brightness: float, decay: float, rng: np.random.Generator) -> np.ndarray:
    n_out = int(duration * SR)
    n_delay = max(2, int(round(SR / freq)))
    burst = rng.uniform(-1.0, 1.0, n_delay)
    # pluck position: zero a slice so it is less noisy/harsh
    cut = max(1, n_delay // 5)
    burst[:cut] *= 0.15
    kernel = np.array([brightness, 1.0 - brightness])
    burst = np.convolve(burst, kernel, mode="same")
    burst -= burst.mean()
    peak = np.max(np.abs(burst)) or 1.0
    burst /= peak

    buf = burst.astype(np.float64)
    out = np.empty(n_out, dtype=np.float64)
    idx = 0
    n = n_delay
    # slight inharmonic stretch via decay drift
    for i in range(n_out):
        nxt = (idx + 1) % n
        x = buf[idx]
        out[i] = x
        buf[idx] = decay * 0.5 * (x + buf[nxt])
        idx = nxt
    # body envelope
    t = np.arange(n_out) / SR
    env = np.exp(-t * 1.35)
    # quick attack
    att = np.minimum(1.0, np.arange(n_out) / (0.004 * SR))
    return (out * env * att).astype(np.float32)


class PluckBank:
    def __init__(self, seed: int = 7):
        self.rng = np.random.default_rng(seed)
        self.cache: dict[tuple, np.ndarray] = {}

    def get(self, midi: int, brightness: float, decay: float) -> np.ndarray:
        key = (midi, round(brightness, 3), round(decay, 4))
        if key not in self.cache:
            self.cache[key] = karplus_strong(
                midi_to_hz(midi), 3.2, brightness, decay, self.rng
            )
        return self.cache[key]


def brightness_for_string(s: int, world: str) -> float:
    base = {6: 0.22, 5: 0.26, 4: 0.34, 3: 0.40, 2: 0.50, 1: 0.58}[s]
    if world == "major":
        base += 0.12
    elif world == "minor":
        base -= 0.06
    return float(min(0.75, max(0.15, base)))


def decay_for_string(s: int, world: str) -> float:
    base = {6: 0.9965, 5: 0.9962, 4: 0.9955, 3: 0.9950, 2: 0.9940, 1: 0.9935}[s]
    if world == "minor":
        base += 0.001
    return float(min(0.9985, base))


def mix_note(buf: np.ndarray, sample: np.ndarray, start: int, velocity: float) -> None:
    if start >= len(buf):
        return
    end = min(len(buf), start + len(sample))
    sl = sample[: end - start] * velocity
    buf[start:end] += sl


def simple_room(x: np.ndarray) -> np.ndarray:
    y = x.copy()
    for delay_s, g in ((0.028, 0.22), (0.053, 0.14), (0.091, 0.09), (0.137, 0.05)):
        d = int(delay_s * SR)
        y[d:] += g * x[:-d]
    return y


# Form: (chord_name, bars, pattern_name, world, velocity_scale)
# 90 bars × 3.333s = 300s
FORM: list[tuple[str, int, str, str, float]] = []

def add(chord: str, bars: int, pattern: str, world: str, vel: float) -> None:
    FORM.append((chord, bars, pattern, world, vel))


# I. Horizon 12 bars
add("open", 2, "horizon_sparse", "amb", 0.42)
add("open", 1, "horizon", "amb", 0.48)
add("C#7sus2", 3, "horizon", "amb", 0.52)
add("C#sus2/G#", 3, "horizon", "amb", 0.55)
add("C#sus2", 3, "horizon", "amb", 0.58)

# II. Tide Line 12 bars (3 cycles)
for _ in range(3):
    add("C#sus2", 1, "travis", "amb", 0.62)
    add("C#7sus2/B", 1, "travis", "amb", 0.62)
    add("C#sus2/G#", 1, "travis", "amb", 0.62)
    add("F#sus2", 1, "travis", "amb", 0.62)

# III. Gold Edge 8 bars
add("C#sus4", 2, "gold", "amb", 0.68)
add("C#sus2", 1, "gold", "amb", 0.70)
add("C#sus4", 1, "gold", "amb", 0.72)
add("C#sus2/G#", 1, "gold", "amb", 0.74)
add("B", 1, "gold", "amb", 0.76)
add("F#sus2", 2, "gold", "amb", 0.78)

# IV. The Sun 12 bars
add("C#", 1, "sun", "major", 0.88)
add("C#add9", 1, "sun", "major", 0.90)
add("F#/C#", 1, "sun", "major", 0.90)
add("C#maj7", 1, "sun", "major", 0.88)
add("A#m", 1, "sun", "major", 0.86)
add("F#", 1, "sun", "major", 0.88)
add("G#", 1, "sun", "major", 0.90)
add("G#sus4", 1, "sun", "major", 0.82)
add("C#", 1, "sun", "major", 0.88)
add("C#add9", 1, "sun", "major", 0.86)
add("F#/C#", 1, "sun", "major", 0.84)
add("G#sus4", 1, "sun", "major", 0.72)

# V. Afterimage 4 bars
add("C#", 1, "afterimage", "major", 0.70)
add("C#add9", 1, "afterimage", "amb", 0.62)
add("C#sus2", 1, "afterimage", "amb", 0.55)
add("open", 1, "afterimage", "amb", 0.50)

# VI. Tide Line 2  12 bars
for i in range(3):
    add("C#sus2", 1, "travis", "amb", 0.64)
    add("B" if i == 2 else "C#7sus2/B", 1, "travis", "amb", 0.64)
    add("C#sus2/G#", 1, "travis", "amb", 0.64)
    add("F#sus2", 1, "travis", "amb", 0.66 if i == 2 else 0.64)

# VII. Undertow 8 bars
add("F#sus2", 2, "undertow", "amb", 0.60)
add("F#m", 2, "undertow", "minor", 0.62)
add("C#m", 1, "undertow", "minor", 0.66)
add("C#m/B", 1, "undertow", "minor", 0.68)
add("A", 1, "depth", "minor", 0.72)
add("B", 1, "depth", "minor", 0.74)

# VIII. Depth 12 bars
add("C#m", 2, "depth", "minor", 0.80)
add("A", 1, "depth", "minor", 0.82)
add("B", 1, "depth", "minor", 0.82)
add("C#m", 1, "depth", "minor", 0.84)
add("F#m", 1, "depth", "minor", 0.82)
add("G#sus4", 1, "depth", "minor", 0.78)
add("G#", 1, "depth", "minor", 0.80)
add("C#m", 2, "depth", "minor", 0.78)
add("A", 1, "depth", "minor", 0.76)
add("B", 1, "depth", "minor", 0.70)

# IX. Neither Shore 10 bars  (90 total)
add("C#", 2, "sun", "major", 0.70)
add("C#m", 2, "depth", "minor", 0.70)
add("C#sus2", 2, "neither", "amb", 0.58)
add("C#7sus2/B", 1, "neither", "amb", 0.52)
add("C#sus2", 1, "neither", "amb", 0.48)
add("open", 1, "horizon_sparse", "amb", 0.40)
add("C#5", 1, "fade", "amb", 0.32)


def events_for_bar(chord: str, pattern_name: str, world: str, vel_scale: float, rng: random.Random):
    voicing = VOICINGS[chord]
    sounding = sounding_map(voicing)
    pattern = PATTERNS[pattern_name]
    ev = []
    for slot, item in enumerate(pattern):
        if item is None:
            continue
        t = slot * SIXTEENTH + rng.uniform(-0.012, 0.012)
        t = max(0.0, t)
        strings = item if isinstance(item, tuple) else (item,)
        for j, s in enumerate(strings):
            use = s if s in sounding else nearest_sounding(s, sounding)
            if use is None:
                continue
            fret = sounding[use]
            midi = string_midi(use, fret)
            # accent beat 1 and the B-string (mood string) in major/minor
            vel = vel_scale * rng.uniform(0.82, 1.0)
            if slot == 0:
                vel *= 1.12
            if use == 2 and world in ("major", "minor"):
                vel *= 1.22
            if use >= 5:
                vel *= 1.08  # bass presence
            jitter = j * 0.006
            ev.append((t + jitter, use, midi, vel, world))
    return ev


def render() -> np.ndarray:
    rng = random.Random(42)
    bank = PluckBank(7)
    total_bars = sum(b for _, b, _, _, _ in FORM)
    n_samples = int(total_bars * BAR * SR) + int(4.0 * SR)  # tail
    buf = np.zeros(n_samples, dtype=np.float32)
    t_bar = 0.0
    bar_i = 0
    for chord, bars, pattern, world, vel in FORM:
        for _ in range(bars):
            for t, s, midi, velocity, w in events_for_bar(chord, pattern, world, vel, rng):
                start = int((t_bar + t) * SR)
                tone = bank.get(midi, brightness_for_string(s, w), decay_for_string(s, w))
                mix_note(buf, tone, start, velocity)
            t_bar += BAR
            bar_i += 1
        print(f"  {chord:12s}  {pattern:16s}  {world:5s}  x{bars}", flush=True)

    # Extra B-string 0-1-2-0 ghost in Neither Shore (bars 85–86 region):
    # already covered by C# / C#m / C#sus2 sequence.

    print("room + normalize…", flush=True)
    wet = simple_room(buf.astype(np.float64))
    peak = np.max(np.abs(wet)) or 1.0
    wet = wet / peak * 0.89
    # fade last 3 seconds
    fade_n = int(3.0 * SR)
    if fade_n < len(wet):
        wet[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)
    return wet.astype(np.float32)


def write_wav(path: Path, audio: np.ndarray) -> None:
    pcm = np.int16(np.clip(audio, -1.0, 1.0) * 32767)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def main() -> None:
    out = Path(__file__).resolve().parent / "neither-shore.wav"
    print("Rendering Neither Shore…")
    audio = render()
    write_wav(out, audio)
    dur = len(audio) / SR
    print(f"Wrote {out}  ({dur:.1f}s)")


if __name__ == "__main__":
    main()
