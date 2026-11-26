#!/usr/bin/env python3
"""Shared MIDI expression: dynamics, CC11, pitch-bend gestures.

GarageBand's acoustic guitar responds to velocity, CC11 (expression),
CC7 (volume), and pitch bend. Pitch bend is per-channel, so the mood
string (guitar string 2) lives on channel 1 and can slide independently.
"""

from __future__ import annotations

PPQ = 480
TICKS_BAR = PPQ * 4

PB_CENTER = 8192
PB_MAX = 16383

# (start_bar, end_bar exclusive, velocity multiplier, CC11 start, CC11 end)
# Shape of the drama, not a volume knob on the mix bus.
SECTION_DYNAMICS = [
    (0, 12, 0.68, 46, 62),  # Horizon — close, quiet
    (12, 24, 0.84, 62, 76),  # Tide Line — pulse arrives
    (24, 32, 0.96, 78, 102),  # Gold Edge — inhale toward the 3rd
    (32, 44, 1.14, 104, 118),  # The Sun — peak
    (44, 48, 0.78, 92, 68),  # Afterimage — air leaks out
    (48, 60, 0.86, 70, 78),  # Tide Line 2
    (60, 68, 0.74, 58, 76),  # Undertow — heavier, not louder
    (68, 80, 1.06, 86, 108),  # Depth
    (80, 90, 0.72, 74, 32),  # Neither Shore — dissolve
]


def bar_of(tick: int) -> int:
    return tick // TICKS_BAR


def section_at(bar: int) -> tuple[float, int, int, int, int]:
    for start, end, vel, a, b in SECTION_DYNAMICS:
        if start <= bar < end:
            return vel, a, b, start, end
    return 0.7, 50, 50, 80, 90


def scale_velocity(vel: int, tick: int) -> int:
    mul, *_ = section_at(bar_of(tick))
    # slight pick-noise variation
    jitter = ((tick * 13) % 11) - 5
    return int(max(22, min(122, round(vel * mul) + jitter)))


def cc(ch: int, control: int, value: int) -> bytes:
    return bytes([0xB0 | ch, control, max(0, min(127, value))])


def pitch_bend(ch: int, value: int) -> bytes:
    value = max(0, min(PB_MAX, int(value)))
    return bytes([0xE0 | ch, value & 0x7F, (value >> 7) & 0x7F])


def semitone_bend(semitones: float, range_st: float = 2.0) -> int:
    """semitones relative to note, given pitch-bend range."""
    return int(PB_CENTER + (semitones / range_st) * (PB_MAX - PB_CENTER))


def rpn_bend_range(ch: int = 0, semitones: int = 2) -> list[tuple[int, int, bytes]]:
    return [
        (0, -8, cc(ch, 101, 0)),
        (0, -7, cc(ch, 100, 0)),
        (0, -6, cc(ch, 6, semitones)),
        (0, -5, cc(ch, 38, 0)),
        (0, -4, pitch_bend(ch, PB_CENTER)),
    ]


def cc11_rides(ch: int = 0) -> list[tuple[int, int, bytes]]:
    """Expression curve, one write per half-bar."""
    ev: list[tuple[int, int, bytes]] = []
    half = TICKS_BAR // 2
    for start, end, _vel, a, b in SECTION_DYNAMICS:
        span = max(1, (end - start) * 2)
        for i in range(span):
            bar = start + i // 2
            if bar >= end:
                break
            t = bar * TICKS_BAR + (i % 2) * half
            frac = i / span
            val = int(round(a + (b - a) * frac))
            ev.append((t, -1, cc(ch, 11, val)))
    return ev


def _ramp(ch: int, t0: int, t1: int, st0: float, st1: float, steps: int = 12) -> list[tuple[int, int, bytes]]:
    ev = []
    for i in range(steps + 1):
        frac = i / steps
        tick = int(t0 + (t1 - t0) * frac)
        st = st0 + (st1 - st0) * frac
        ev.append((tick, 2, pitch_bend(ch, semitone_bend(st))))
    return ev


def dramatic_bends(ch: int = 1) -> list[tuple[int, int, bytes]]:
    """Gestures that serve the major/minor/ambiguous story. Channel = mood string."""
    ev: list[tuple[int, int, bytes]] = []
    beat = PPQ

    # Into The Sun (bar 32): 9th slides up a whole step into the major 3rd.
    t = 32 * TICKS_BAR
    ev += _ramp(ch, t - beat, t, 0.0, 2.0, 16)
    ev += _ramp(ch, t, t + beat, 2.0, 0.0, 8)

    # Afterimage (bar 44): a short reverse — 3rd falling off the instrument.
    t = 44 * TICKS_BAR
    ev += _ramp(ch, t, t + beat, 0.0, -1.0, 10)
    ev += _ramp(ch, t + beat, t + 2 * beat, -1.0, 0.0, 8)

    # Undertow (bar 60): no channel-1 dive (bass is on ch0). Tiny downward
    # inflections so the treble sags with the floor.
    t = 60 * TICKS_BAR
    ev += _ramp(ch, t, t + 2 * beat, 0.0, -0.5, 10)
    ev += _ramp(ch, t + 2 * beat, t + 4 * beat, -0.5, 0.0, 10)

    # Neither Shore (bars 80–84): B-string mood dial as one motion.
    # 0 (D#) → +1 (E, minor 3rd) → +2 (E#/F, major 3rd) → 0 (neither).
    t = 80 * TICKS_BAR
    ev += _ramp(ch, t, t + 2 * TICKS_BAR, 0.0, 2.0, 24)  # through major
    ev += _ramp(ch, t + 2 * TICKS_BAR, t + 4 * TICKS_BAR, 2.0, 1.0, 16)  # rest on minor
    ev += _ramp(ch, t + 4 * TICKS_BAR, t + 6 * TICKS_BAR, 1.0, 0.0, 20)  # release to open

    # Always leave the wheel centered at the end.
    ev.append((90 * TICKS_BAR, 2, pitch_bend(ch, PB_CENTER)))
    return ev


def bass_dives(ch: int = 0) -> list[tuple[int, int, bytes]]:
    """Whole-chord-safe? No — only fire when we want the whole guitar to sag.
    Used once: last beat before Undertow as a pickup, then reset.
    """
    t = 60 * TICKS_BAR
    beat = PPQ
    return (
        _ramp(ch, t - beat // 2, t, 0.0, -0.4, 6)
        + _ramp(ch, t, t + beat, -0.4, 0.0, 8)
    )


def scale_onset_list(onsets: list[tuple]) -> list[tuple]:
    """Onsets are (tick, string, midi, vel) or (tick, string, midi, vel, max_dur)."""
    out = []
    for row in onsets:
        tick, string, midi, vel = row[0], row[1], row[2], row[3]
        vel = scale_velocity(vel, tick)
        if len(row) == 5:
            out.append((tick, string, midi, vel, row[4]))
        else:
            out.append((tick, string, midi, vel))
    return out
