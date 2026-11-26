#!/usr/bin/env python3
"""Write neither-shore.mid — same form as the WAV sketch, concert pitch (C#)."""

from __future__ import annotations

import struct
from pathlib import Path

from render_neither_shore import (
    FORM,
    PATTERNS,
    VOICINGS,
    nearest_sounding,
    sounding_map,
    string_midi,
)

PPQ = 480  # ticks per quarter note
TICKS_16TH = PPQ // 4
TICKS_BAR = PPQ * 4
BPM = 72
STEEL_ACOUSTIC = 25  # GM program (Acoustic Guitar steel)

# Section markers: (bar_index, name)
MARKERS = [
    (0, "I Horizon"),
    (12, "II Tide Line"),
    (24, "III Gold Edge"),
    (32, "IV The Sun"),
    (44, "V Afterimage"),
    (48, "VI Tide Line 2"),
    (60, "VII Undertow"),
    (68, "VIII Depth"),
    (80, "IX Neither Shore"),
]


def vlq(value: int) -> bytes:
    value = int(value)
    if value < 0:
        value = 0
    buf = [value & 0x7F]
    value >>= 7
    while value:
        buf.append((value & 0x7F) | 0x80)
        value >>= 7
    return bytes(reversed(buf))


def meta(delta: int, meta_type: int, data: bytes) -> bytes:
    return vlq(delta) + bytes([0xFF, meta_type, len(data)]) + data


def tempo_meta(bpm: float) -> bytes:
    us = int(round(60_000_000 / bpm))
    return meta(0, 0x51, us.to_bytes(3, "big"))


def encode_track(events: list[bytes]) -> bytes:
    body = b"".join(events) + meta(0, 0x2F, b"")
    return b"MTrk" + struct.pack(">I", len(body)) + body


def collect_onsets() -> list[tuple[int, int, int, int]]:
    """(tick, string, midi_note, velocity 1-127)"""
    onsets: list[tuple[int, int, int, int]] = []
    bar_tick = 0
    for chord, bars, pattern_name, world, vel_scale in FORM:
        voicing = VOICINGS[chord]
        sounding = sounding_map(voicing)
        pattern = PATTERNS[pattern_name]
        for _ in range(bars):
            for slot, item in enumerate(pattern):
                if item is None:
                    continue
                strings = item if isinstance(item, tuple) else (item,)
                for j, s in enumerate(strings):
                    use = s if s in sounding else nearest_sounding(s, sounding)
                    if use is None:
                        continue
                    midi = string_midi(use, sounding[use])
                    vel = vel_scale
                    if slot == 0:
                        vel *= 1.12
                    if use == 2 and world in ("major", "minor"):
                        vel *= 1.22
                    if use >= 5:
                        vel *= 1.08
                    velocity = int(max(36, min(118, round(vel * 110))))
                    tick = bar_tick + slot * TICKS_16TH + j * 4
                    onsets.append((tick, use, midi, velocity))
            bar_tick += TICKS_BAR
    return onsets


def onsets_to_midi_events(
    onsets: list[tuple[int, int, int, int]],
    channel_for_string=None,
) -> list[tuple[int, int, bytes]]:
    """Return (tick, priority, payload_without_delta). priority: 0=off, 1=on.

    channel_for_string: fn(string) -> 0–15. Default: string 1–2 on ch1 (bends), rest ch0.
    """
    from midi_expression import scale_velocity

    if channel_for_string is None:
        channel_for_string = lambda s: 1 if s <= 2 else 0

    by_key: dict[tuple[int, int], list[tuple[int, int, int]]] = {}
    for tick, string, note, vel in onsets:
        vel = scale_velocity(vel, tick)
        ch = channel_for_string(string)
        by_key.setdefault((ch, string), []).append((tick, note, vel))

    max_len = TICKS_BAR * 2
    min_len = TICKS_16TH * 3
    raw: list[tuple[int, int, bytes]] = []

    for (ch, _string), hits in by_key.items():
        hits.sort()
        for i, (tick, note, vel) in enumerate(hits):
            if i + 1 < len(hits):
                off = hits[i + 1][0] - 2
            else:
                off = tick + TICKS_BAR
            dur = max(min_len, min(max_len, off - tick))
            off_tick = tick + dur
            raw.append((tick, 1, bytes([0x90 | ch, note, vel])))
            raw.append((off_tick, 0, bytes([0x80 | ch, note, 0])))

    return raw


def _force_ch0(payload: bytes) -> bytes:
    st = payload[0]
    if 0x80 <= st < 0xF0:
        return bytes([(st & 0xF0) | 0]) + payload[1:]
    return payload


def _msgs_to_track(name: bytes, program: int, msgs: list[tuple[int, int, bytes]]) -> bytes:
    all_msgs = [
        (0, -20, bytes([0xFF, 0x03, len(name)]) + name),
        (0, -19, bytes([0xC0, program])),
        *[(t, p, _force_ch0(b)) for t, p, b in msgs],
    ]
    all_msgs.sort(key=lambda x: (x[0], x[1]))
    out: list[bytes] = []
    last = 0
    for tick, _pri, payload in all_msgs:
        out.append(vlq(tick - last) + payload)
        last = tick
    return encode_track(out)


def build_midi() -> bytes:
    from midi_expression import (
        bass_dives,
        cc11_rides,
        dramatic_bends,
        rpn_bend_range,
    )

    onsets = collect_onsets()
    note_events = onsets_to_midi_events(onsets)

    conductor: list[bytes] = [
        tempo_meta(BPM),
        meta(0, 0x58, bytes([4, 2, 24, 8])),  # 4/4
        meta(0, 0x03, b"Neither Shore"),
    ]
    last = 0
    for bar, name in MARKERS:
        tick = bar * TICKS_BAR
        conductor.append(meta(tick - last, 0x06, name.encode("ascii")))
        last = tick
    conductor_track = encode_track(conductor)

    body_notes = [e for e in note_events if (e[2][0] & 0x0F) == 0]
    mood_notes = [e for e in note_events if (e[2][0] & 0x0F) == 1]

    body = _msgs_to_track(
        b"Guitar body",
        STEEL_ACOUSTIC,
        rpn_bend_range(0, 2) + cc11_rides(0) + bass_dives(0) + body_notes,
    )
    mood = _msgs_to_track(
        b"Mood string",
        STEEL_ACOUSTIC,
        rpn_bend_range(0, 2) + cc11_rides(0) + dramatic_bends(0) + mood_notes,
    )

    header = b"MThd" + struct.pack(">IHHH", 6, 1, 3, PPQ)
    return header + conductor_track + body + mood


def main() -> None:
    out = Path(__file__).resolve().parent / "neither-shore.mid"
    data = build_midi()
    out.write_bytes(data)
    onsets = collect_onsets()
    last_tick = max(t for t, *_ in onsets) if onsets else 0
    seconds = (last_tick / PPQ) * (60.0 / BPM)
    print(f"Wrote {out}")
    print(f"  notes: {len(onsets)}  ~{seconds:.1f}s at {BPM} BPM  (GM steel acoustic, program 25)")


if __name__ == "__main__":
    main()
