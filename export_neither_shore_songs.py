#!/usr/bin/env python3
"""Three experiments, one goal (ambiguous C# → major reveal → minor reveal → unresolved).

Each version tests a DIFFERENT subset of mechanics and a DIFFERENT form.
Concert pitch (capo 4 already baked into the open-string map).
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field
from pathlib import Path

from export_neither_shore_midi import STEEL_ACOUSTIC, encode_track, meta, tempo_meta, vlq
from midi_expression import PB_CENTER, cc, pitch_bend, rpn_bend_range, semitone_bend

ROOT = Path(__file__).resolve().parent
PPQ = 480

# Capo 4 open strings: G#2 C#3 F#3 B3 D#4 G#4  →  5, 1, 4, b7, 9, 5
S = {6: 44, 5: 49, 4: 54, 3: 59, 2: 63, 1: 68}


def m(string: int, fret: int = 0) -> int:
    return S[string] + fret


def swing_beat(beat: float, amount: float) -> float:
    """Delay off-eighths. amount 0=straight, 1=triplet."""
    if amount <= 0:
        return beat
    frac = beat - math.floor(beat)
    if abs(frac - 0.5) < 0.03:
        return math.floor(beat) + 0.5 * (1 - amount) + (2.0 / 3.0) * amount
    return beat


@dataclass
class Song:
    bpm: float
    notes: list = field(default_factory=list)
    perc: list = field(default_factory=list)
    markers: list = field(default_factory=list)
    terraces: list = field(default_factory=list)
    bends: list = field(default_factory=list)
    timesigs: list = field(default_factory=list)  # (tick, num, den_exp)
    last_beat: float = 0.0

    def tick(self, beat: float, behind: int = 0, swing: float = 0.0) -> int:
        return int(round(swing_beat(beat, swing) * PPQ)) + behind

    def note(self, beat, midi, dur, vel, ch=0, behind=0, swing=0.0):
        t = self.tick(beat, behind, swing)
        d = max(18, int(dur * PPQ))
        self.notes.append((t, midi, d, int(max(16, min(124, vel))), ch))
        self.last_beat = max(self.last_beat, beat + dur)

    def mark(self, beat, name, cc11):
        self.markers.append((self.tick(beat), name))
        self.terraces.append((self.tick(beat), cc11))

    def sig(self, beat, num, den_exp=2):
        self.timesigs.append((self.tick(beat), num, den_exp))

    def thump(self, beat, vel=64):
        self.perc.append((self.tick(beat), 36, vel))

    def tap(self, beat, vel=48):
        self.perc.append((self.tick(beat), 76, vel))

    def rim(self, beat, vel=56):
        self.perc.append((self.tick(beat), 37, vel))

    def bend_ramp(self, beat, dur, st0, st1, steps=12):
        t0 = self.tick(beat)
        t1 = t0 + int(dur * PPQ)
        for i in range(steps + 1):
            frac = i / steps
            self.bends.append((int(t0 + (t1 - t0) * frac), semitone_bend(st0 + (st1 - st0) * frac)))


def stab(song: Song, beat, midis, vel, dur=0.35, swing=0.0, behind=2):
    """Chord as a grip — same instant, not a roll."""
    for i, midi in enumerate(midis):
        song.note(beat, midi, dur, vel - i, behind=behind + i, swing=swing)


def write_song(path: Path, song: Song, guitar_name: bytes, perc_name: bytes | None) -> None:
    by_pitch: dict[tuple[int, int], list] = {}
    for tick, midi, dur, vel, ch in song.notes:
        by_pitch.setdefault((ch, midi), []).append([tick, midi, dur, vel, ch])
    events: list[tuple[int, int, bytes]] = []
    for hits in by_pitch.values():
        hits.sort()
        for i, row in enumerate(hits):
            tick, midi, dur, vel, ch = row
            if i + 1 < len(hits) and hits[i + 1][0] <= tick + dur:
                dur = max(16, hits[i + 1][0] - tick - 2)
            events.append((tick, 1, bytes([0x90 | ch, midi, vel])))
            events.append((tick + dur, 0, bytes([0x80 | ch, midi, 0])))

    c_msgs: list[tuple[int, int, bytes]] = [
        (0, -30, bytes([0xFF, 0x51, 3]) + int(round(60_000_000 / song.bpm)).to_bytes(3, "big")),
        (0, -29, bytes([0xFF, 0x03, len(path.stem.encode()[:20])]) + path.stem.encode()[:20]),
    ]
    if not song.timesigs:
        c_msgs.append((0, -28, bytes([0xFF, 0x58, 4, 4, 2, 24, 8])))
    for tick, num, den in song.timesigs:
        c_msgs.append((tick, -10, bytes([0xFF, 0x58, 4, num, den, 24, 8])))
    for tick, name in song.markers:
        nm = name.encode("ascii")[:20]
        c_msgs.append((tick, -5, bytes([0xFF, 0x06, len(nm)]) + nm))
    c_msgs.sort(key=lambda x: (x[0], x[1]))
    c_bytes: list[bytes] = []
    last = 0
    for tick, _p, payload in c_msgs:
        c_bytes.append(vlq(max(0, tick - last)) + payload)
        last = tick
    cond_track = encode_track(c_bytes)

    g_msgs = (
        [(0, -20, bytes([0xFF, 0x03, len(guitar_name)]) + guitar_name), (0, -19, bytes([0xC0, STEEL_ACOUSTIC]))]
        + rpn_bend_range(0, 2)
        + [(t, -1, cc(0, 11, v)) for t, v in song.terraces]
        + [(t, 2, pitch_bend(0, v)) for t, v in song.bends]
        + events
    )
    g_msgs.sort(key=lambda x: (x[0], x[1]))
    g_bytes = []
    last = 0
    for tick, _p, payload in g_msgs:
        g_bytes.append(vlq(max(0, tick - last)) + payload)
        last = tick
    tracks = [cond_track, encode_track(g_bytes)]

    if song.perc and perc_name:
        p_ev = [(0, -5, bytes([0xFF, 0x03, len(perc_name)]) + perc_name)]
        for tick, drum, vel in song.perc:
            p_ev.append((tick, 1, bytes([0x99, drum, vel])))
            p_ev.append((tick + 36, 0, bytes([0x89, drum, 0])))
        p_ev.sort(key=lambda x: (x[0], x[1]))
        p_bytes = []
        last = 0
        for tick, _p, payload in p_ev:
            p_bytes.append(vlq(max(0, tick - last)) + payload)
            last = tick
        tracks.append(encode_track(p_bytes))

    path.write_bytes(b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), PPQ) + b"".join(tracks))


# Composition lessons from the source styles (not copies):
# Reid: flowing treble + moving bass, campanella 8ths that never stop (Suite in F / Esus).
# Mayer Stop This Train: ~90 BPM, Travis + thumb-slap on 2 and 4 — the train does not pause.
# D'Angelo / Nile: a 16th-note GRID (ghosts count); pocket is late accents, not empty bars.
# Phrase grammar: 4- and 8-bar periods. Density contrast is chorus vs verse, not silence vs note.


def reid_flow(s: Song, start: float, n_bars: int, s2: int, vel: int, bass_for_bar=None, melody=None):
    """Unbroken campanella. 8 overlapping 8ths/bar. String order inside-out (not 6→1).
    bass_for_bar(i) -> midi for the thumb that bar. melody[i] extra treble on beat 3 or None.
    """
    # 5=C#, 3=B, 4=F#, 1=G#, 2=mood (9 / 3 / b3)
    order = [5, 3, 4, 1, 5, 2, 3, 1]
    for b in range(n_bars):
        bar = start + b * 4.0
        bass = bass_for_bar(b) if bass_for_bar else m(5)
        for i, st in enumerate(order):
            t = bar + i * 0.5
            if st == 5:
                midi, dur, v = bass, 2.1, vel
            elif st == 2:
                midi, dur, v = m(2, s2), 1.5, vel - 2
            elif st == 1:
                midi, dur, v = m(1), 1.7, vel - 6
            elif st == 3:
                midi, dur, v = m(3), 1.4, vel - 10
            else:
                midi, dur, v = m(4), 1.4, vel - 8
            s.note(t, midi, dur, v, behind=3 + (i % 4))
        if melody and b < len(melody) and melody[b] is not None:
            s.note(bar + 2.0, melody[b], 1.35, min(120, vel + 10), behind=9)


def mayer_bar(s: Song, start: float, bass: int, inner: int, high: int, mood: int, vel: int, slap: bool = True):
    """Stop This Train grammar in 4/4: bass+treble on 1/3, slap+inner on 2/4, 8ths in between."""
    s.note(start + 0.0, bass, 1.05, vel, behind=3)
    s.note(start + 0.0, high, 0.85, vel - 8, behind=5)
    s.note(start + 0.5, inner, 0.42, vel - 14, behind=7)
    s.note(start + 1.0, bass, 0.10, 26, behind=2)  # muted slap
    s.note(start + 1.0, mood, 0.48, vel - 4, behind=6)
    if slap:
        s.rim(start + 1.0, max(36, vel - 22))
    s.note(start + 1.5, high, 0.40, vel - 12, behind=8)
    s.note(start + 2.0, bass, 1.0, vel - 2, behind=4)
    s.note(start + 2.0, inner, 0.55, vel - 10, behind=6)
    s.note(start + 2.5, high, 0.40, vel - 12, behind=7)
    s.note(start + 3.0, bass, 0.10, 26, behind=2)
    s.note(start + 3.0, mood, 0.48, vel - 6, behind=6)
    if slap:
        s.rim(start + 3.0, max(34, vel - 24))
    s.note(start + 3.5, inner, 0.40, vel - 14, behind=8)


def funk_bar(s: Song, start: float, voicing: list, swing: float, vel: int, answer=False, fill_grid=True):
    """16th grid always moving. Ghosts are the density; stabs are the accent."""
    stab(s, start + 0.00, voicing, vel, dur=0.22, swing=swing, behind=1)
    slots = [0.25, 0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00, 2.25, 2.50, 2.75, 3.00, 3.25, 3.50, 3.75]
    accent = {2.00, 2.50} if answer else {2.00}
    for sl in slots:
        if fill_grid:
            s.note(start + sl, m(4), 0.07, 22 if sl not in accent else 34, behind=3, swing=swing)
    if answer:
        stab(s, start + 2.50, [m(4), m(3)], vel - 16, dur=0.16, swing=swing)
    s.rim(start + 2.0, max(32, vel - 28))


def build_hearth() -> Song:
    """Reid: 76 BPM, 8-bar periods, campanella 8ths never stop. Theme & variations."""
    s = Song(bpm=76)
    s.sig(0, 4)
    DSH, GSH, FSH, B3 = m(2), m(1), m(4), m(3)
    tune = [DSH, None, GSH, None, FSH, None, DSH, GSH, None, GSH, FSH, None, B3, None, DSH, None]

    def C_sharp(_i):
        return m(5)

    def mixo(i):
        return [m(5), m(5), m(6, 3), m(6), m(4), m(4), m(5), m(5)][i % 8]

    p = 0.0
    s.mark(p, "Theme", 58)
    reid_flow(s, p, 16, s2=0, vel=68, melody=tune)
    p += 64.0

    s.mark(p, "Var I", 66)
    reid_flow(s, p, 16, s2=0, vel=72, melody=tune)
    p += 64.0

    s.mark(p, "Bass walk", 72)
    reid_flow(s, p, 16, s2=0, vel=70, bass_for_bar=mixo, melody=tune)
    p += 64.0

    s.mark(p, "The hang", 84)
    # mood string plays the 4 (F#4) — sus4 hanging inside the same motor
    reid_flow(s, p, 8, s2=3, vel=76, melody=[FSH, None, FSH, GSH, FSH, None, DSH, None])
    p += 32.0

    s.mark(p, "The Sun", 112)
    s.bend_ramp(p, 1.0, 0.0, 2.0)
    s.bend_ramp(p + 1.0, 0.5, 2.0, 0.0)
    maj_tune = [m(2, 2), None, GSH, None, m(2, 2), GSH, FSH, None, m(2, 2), None, GSH, None, DSH, m(2, 2), GSH, None]
    reid_flow(s, p, 16, s2=2, vel=88, melody=maj_tune)
    p += 64.0

    s.mark(p, "Afterimage", 62)
    reid_flow(s, p, 8, s2=0, vel=70, melody=tune[:8])
    p += 32.0

    s.mark(p, "Undertow", 74)
    def under_bass(i):
        return m(1, 1) if i >= 4 else m(4)  # F# then A (b6) in the treble-as-bass color

    reid_flow(s, p, 4, s2=0, vel=72, bass_for_bar=lambda i: m(4))
    p += 16.0
    reid_flow(s, p, 4, s2=1, vel=78, bass_for_bar=lambda i: m(6, 1))  # A2-ish via s6 fret1 = 45 A2
    p += 16.0

    s.mark(p, "Depth", 96)
    min_tune = [m(2, 1), None, GSH, None, m(2, 1), GSH, FSH, None, m(2, 1), None, GSH, None, B3, m(2, 1), GSH, None]
    reid_flow(s, p, 16, s2=1, vel=82, melody=min_tune)
    p += 64.0

    s.mark(p, "Neither", 50)
    reid_flow(s, p, 8, s2=0, vel=60, melody=[DSH, None, GSH, None, None, None, DSH, None])
    p += 32.0
    s.note(p, m(5), 8.0, 40)
    s.note(p, m(1), 8.0, 36)
    return s


def build_wire() -> Song:
    """Mayer train: 92 BPM, pattern never stops. 3+3+2 accents. Chorus = same engine + 3rd."""
    s = Song(bpm=92)
    s.sig(0, 4)
    p = 0.0

    def run(n, mood_fret, vel, name, cc11, extra_melody=None):
        nonlocal p
        s.mark(p, name, cc11)
        for i in range(n):
            bass = m(5) if i % 2 == 0 else m(6)  # C# / G# alternating like a train
            inner = m(4, 2)  # G#3
            high = m(1)
            mood = m(2, mood_fret)
            mayer_bar(s, p, bass, inner, high, mood, vel, slap=True)
            # 3+3+2: extra pop on the 'a' of 2 (8th index 3)
            if i % 2 == 1:
                s.note(p + 1.5, m(3), 0.25, vel - 18, behind=5)
            if extra_melody and i < len(extra_melody) and extra_melody[i]:
                s.note(p + 2.0, extra_melody[i], 1.1, vel + 6, behind=8)
            p += 4.0

    run(8, 0, 70, "Train", 60)
    run(16, 0, 76, "Verse 1", 70, extra_melody=[m(2), None, m(1), None, m(4), None, m(2), m(1)] * 2)
    run(8, 0, 82, "Climb", 86, extra_melody=[m(2), m(1), m(2), m(1), m(4), m(1), m(2), m(1)])

    s.mark(p, "Hitch", 40)
    for i in range(2):
        mayer_bar(s, p, m(5), m(4), m(1), m(2), 58, slap=True)  # thins voicing, motor stays
        p += 4.0

    sun_mel = [m(2, 2), m(1), m(2, 2), None, m(2, 2), m(1), m(4), m(2, 2)] * 2
    s.bend_ramp(p, 0.8, 0.0, 2.0)
    s.bend_ramp(p + 0.8, 0.4, 2.0, 0.0)
    run(16, 2, 92, "The Sun", 114, extra_melody=sun_mel)

    run(8, 0, 68, "Verse 2", 64, extra_melody=[m(2), None, m(1), None, m(4), None, m(2), None])

    s.mark(p, "Undertow", 76)
    for i in range(8):
        bass = m(6, 1) if i >= 4 else m(4)  # F# then A
        mood = m(2, 1 if i >= 4 else 0)
        mayer_bar(s, p, bass, m(4, 2), m(1), mood, 80, slap=True)
        p += 4.0

    min_mel = [m(2, 1), m(1), m(2, 1), None, m(2, 1), m(1), m(3), m(2, 1)] * 2
    run(16, 1, 86, "Depth", 100, extra_melody=min_mel)
    run(8, 0, 62, "Outro", 52, extra_melody=[m(2), None, m(1), None, None, None, m(2), None])
    s.note(p, m(5), 6.0, 38)
    s.note(p, m(1), 6.0, 34)
    return s


def build_pocket() -> Song:
    """Funk/soul: 100 BPM, 16th grid always on. Ghosts = density. 8-bar vamps."""
    s = Song(bpm=100)
    s.sig(0, 4)
    sw = 0.72
    SUS = [m(5), m(3), m(2), m(1)]
    BVII = [m(6, 3), m(4), m(2)]
    MAJ = [m(5), m(4, 2), m(2, 2), m(1)]
    MIN = [m(5), m(4, 2), m(2, 1), m(1)]
    SIX = [m(6, 1), m(5), m(2, 1)]
    p = 0.0

    def vamp(n, voicing_fn, swing, vel, name, cc11, answers=True):
        nonlocal p
        s.mark(p, name, cc11)
        for i in range(n):
            v = voicing_fn(i)
            funk_bar(s, p, v, swing, vel, answer=(answers and i % 2 == 1))
            p += 4.0

    vamp(4, lambda i: SUS, sw, 72, "Count in", 58, answers=False)
    vamp(32, lambda i: BVII if i % 8 == 7 else SUS, sw, 80, "Vamp", 72)
    # Break: grid stays, stabs only on 1 — still 16th ghosts
    s.mark(p, "Break", 48)
    for i in range(4):
        funk_bar(s, p, SUS, sw, 88, answer=False, fill_grid=True)
        p += 4.0

    vamp(16, lambda i: BVII if i % 4 == 3 else SUS, sw, 82, "Vamp + bVII", 78)

    s.mark(p, "Door", 55)
    funk_bar(s, p, SUS, sw, 86, answer=False)
    p += 4.0
    s.note(p + 2.0, m(2), 0.35, 88, swing=sw)
    s.note(p + 3.0, m(2, 2), 0.7, 104)
    funk_bar(s, p, SUS, sw, 70, answer=False)
    p += 4.0

    s.mark(p, "The Sun", 116)
    s.bend_ramp(p, 0.6, 0.0, 2.0)
    s.bend_ramp(p + 0.6, 0.35, 2.0, 0.0)
    for i in range(24):
        funk_bar(s, p, MAJ, 0.08, 96, answer=(i % 2 == 1))  # almost straight
        s.note(p + 2.5, m(2, 2), 0.45, 92, swing=0.08)
        p += 4.0

    vamp(8, lambda i: SUS, sw, 70, "Swing back", 60)
    s.mark(p, "Depth", 98)
    for i in range(16):
        funk_bar(s, p, MIN if i % 2 == 0 else SIX, 0.2, 88, answer=True, fill_grid=True)
        p += 4.0

    vamp(8, lambda i: SUS, sw, 58, "Neither", 46, answers=False)
    s.note(p, m(5), 8.0, 36)
    s.note(p, m(1), 8.0, 32)
    return s


def main() -> None:
    jobs = [
        ("neither-shore-hearth.mid", build_hearth, b"Campanella", None),
        ("neither-shore-wire.mid", build_wire, b"Train", b"Slap"),
        ("neither-shore-pocket.mid", build_pocket, b"Grid", b"Rim"),
    ]
    for name, builder, gname, extra in jobs:
        song = builder()
        path = ROOT / name
        write_song(path, song, gname, extra)
        dur = song.last_beat * 60.0 / song.bpm
        print(
            f"{name:32s} notes={len(song.notes):4d}  "
            f"~{dur:.0f}s  {song.bpm:g} BPM  markers={len(song.markers)}"
        )
        for tick, mname in song.markers:
            sec = tick / PPQ * 60.0 / song.bpm
            print(f"    {int(sec)//60}:{int(sec)%60:02d}  {mname}")


if __name__ == "__main__":
    main()
