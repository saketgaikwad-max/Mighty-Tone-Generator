#!/usr/bin/env python3
"""Neither Shore — three genuinely composed songs.

Approach: compose real music, not pattern generators.
Each version has:
  - An actual melody (specific note choices with contour, direction, phrasing)
  - A real chord progression that moves and creates tension/release
  - Multiple instruments, each with its own musical role
  - Section events (not just repeated patterns)
  - Dynamic shaping through velocity and CC11

Multi-track MIDI: each instrument becomes its own GarageBand lane.
GarageBand assigns the sample library when you open the file.

Harmonic universe (capo 4, concert pitch C#):
  Open strings: G#2(44) C#3(49) F#3(54) B3(59) D#4(63) G#4(68)
  Ambiguous palette: 1(C#) 4(F#) 5(G#) b7(B) 9(D#) — no 3rd, no 6th
  Major reveal: add E#/F (65) = major 3rd
  Minor reveal: add E (64) = minor 3rd
  Tension: add F#4(66) = sus4/11th on mood string

Instruments used across the three songs:
  Acoustic Guitar (lead)   GM 25  — Steel String Acoustic
  Acoustic Bass Guitar     GM 32  — Acoustic Bass
  Nylon Guitar (2nd)       GM 24  — for texture/counter-melody
  Mandolin → use GM 105   (Banjo)  — GB user remaps to Mandolin in library
  Drums → channel 10, standard GM drum map
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field
from pathlib import Path

from export_neither_shore_midi import STEEL_ACOUSTIC, encode_track, vlq
from midi_expression import PB_CENTER, cc, pitch_bend, rpn_bend_range, semitone_bend

ROOT = Path(__file__).resolve().parent
PPQ = 480

# ── Note helpers ─────────────────────────────────────────────────────────────
# Guitar string map (capo 4, concert pitch)
S = {6: 44, 5: 49, 4: 54, 3: 59, 2: 63, 1: 68}

def m(string: int, fret: int = 0) -> int:
    return S[string] + fret

# Absolute pitch names for clarity in composition
C_S2 = 37   # C#2  root bass octave
G_S1 = 32   # G#1  5th bass deep
F_S2 = 42   # F#2  4th bass
B_1  = 35   # B1   b7 bass deep
G_S2 = 44   # G#2  5th bass  (= m(6))
B_2  = 47   # B2   b7 bass
A_2  = 45   # A2   b6 bass (dark, for Undertow)
E_S2 = 41   # E#2  major 3rd bass (for Sun bass walk)
A_S2 = 46   # A#2  major 6th bass

C_S3 = 49   # C#3  root (= m(5))
B3   = 59   # B3   b7  (= m(3))
D_S4 = 63   # D#4  9th (= m(2))
G_S4 = 68   # G#4  5th (= m(1))
F_S4 = 66   # F#4  sus4/11th (= m(2,3))
E_S4 = 65   # E#4  major 3rd (= m(2,2))
E4   = 64   # E4   minor 3rd (= m(2,1))
C_S4 = 61   # C#4  root (= m(3,2))
F_S3 = 54   # F#3  4th  (= m(4))

# Octave variants for mandolin / high register
E_S5 = 77   # E#5  major 3rd high
G_S5 = 80   # G#5  5th high
F_S5 = 78   # F#5  4th high
D_S5 = 75   # D#5  9th high
B4   = 71   # B4   b7 high
C_S5 = 73   # C#5  root high


# ── Multi-track MIDI infrastructure ──────────────────────────────────────────

@dataclass
class Trk:
    """One MIDI track = one GarageBand instrument lane."""
    name: str
    program: int        # GM program 0-127
    channel: int        # 0-15 (channel 9 = drums)
    notes: list = field(default_factory=list)    # (tick, pitch, dur_ticks, vel)
    bends: list = field(default_factory=list)    # (tick, bend_value)
    cc11: list = field(default_factory=list)     # (tick, 0-127)

    def n(self, beat, pitch, dur, vel, behind=0):
        """Add a note: beat and dur in quarter-note beats."""
        t = max(0, int(round(beat * PPQ)) + behind)
        d = max(18, int(round(dur * PPQ)))
        self.notes.append((t, pitch, d, max(16, min(124, int(vel)))))

    def b(self, beat, st0, st1, steps=12):
        """Pitch-bend ramp in semitones."""
        t0 = int(round(beat * PPQ))
        for i in range(steps + 1):
            frac = i / steps
            self.bends.append((t0 + int(frac * (steps * PPQ // 4)),
                               semitone_bend(st0 + (st1 - st0) * frac)))

    def cc(self, beat, val):
        self.cc11.append((int(round(beat * PPQ)), max(0, min(127, int(val)))))

    def breathe(self, start_beat, n_bars, lo, hi, plen=4):
        """Phrase-breathing CC11 automation."""
        shape = [0.0, 0.45, 1.0, 0.15]
        for bar in range(n_bars + 1):
            pp = bar % plen
            v = int(lo + (hi - lo) * shape[pp])
            self.cc11.append((int(round((start_beat + bar * 4) * PPQ)), v))
            mid_v = int(lo + (hi - lo) * shape[pp] * 0.85)
            self.cc11.append((int(round((start_beat + bar * 4 + 2) * PPQ)), mid_v))

    def perc(self, beat, gm_note, vel, behind=0):
        """Percussion note (on channel 9)."""
        t = max(0, int(round(beat * PPQ)) + behind)
        self.notes.append((t, gm_note, 36, max(16, min(124, int(vel)))))


@dataclass
class Score:
    """A complete multi-track composition."""
    name: str
    bpm: float
    tracks: list[Trk] = field(default_factory=list)
    markers: list = field(default_factory=list)   # (tick, name)

    def mark(self, beat, name):
        self.markers.append((int(round(beat * PPQ)), name))

    def track(self, name, program, channel=0) -> Trk:
        t = Trk(name=name, program=program, channel=channel)
        self.tracks.append(t)
        return t


def _encode_instrument_track(trk: Trk) -> bytes:
    """Encode one Trk to a MIDI track chunk."""
    # Deduplicate note-offs per pitch to avoid stuck notes
    by_pitch: dict[int, list] = {}
    for tick, pitch, dur, vel in trk.notes:
        by_pitch.setdefault(pitch, []).append((tick, pitch, dur, vel))

    events: list[tuple[int, int, bytes]] = []
    ch = trk.channel
    for hits in by_pitch.values():
        hits.sort()
        for i, (tick, pitch, dur, vel) in enumerate(hits):
            if i + 1 < len(hits) and hits[i+1][0] <= tick + dur:
                dur = max(18, hits[i+1][0] - tick - 2)
            if ch == 9:
                events.append((tick, 1, bytes([0x99, pitch, vel])))
                events.append((tick + dur, 0, bytes([0x89, pitch, 0])))
            else:
                events.append((tick, 1, bytes([0x90 | ch, pitch, vel])))
                events.append((tick + dur, 0, bytes([0x80 | ch, pitch, 0])))

    # Build full message list
    msgs: list[tuple[int, int, bytes]] = [
        (0, -20, bytes([0xFF, 0x03, min(20, len(trk.name.encode()))]) + trk.name.encode()[:20]),
    ]
    if ch != 9:
        msgs.append((0, -19, bytes([0xC0 | ch, trk.program])))
        msgs += [(0, -8, cc(ch, 101, 0)), (0, -7, cc(ch, 100, 0)),
                 (0, -6, cc(ch, 6, 2)), (0, -5, cc(ch, 38, 0)),
                 (0, -4, pitch_bend(ch, PB_CENTER))]
        for tick, val in trk.cc11:
            msgs.append((tick, -1, cc(ch, 11, val)))
        for tick, bend_val in trk.bends:
            msgs.append((tick, 2, pitch_bend(ch, bend_val)))

    msgs += events
    msgs.sort(key=lambda x: (x[0], x[1]))
    out: list[bytes] = []
    last = 0
    for tick, _, payload in msgs:
        out.append(vlq(max(0, tick - last)) + payload)
        last = tick
    return encode_track(out)


def write_score(path: Path, score: Score) -> None:
    us = int(round(60_000_000 / score.bpm))
    cond_bytes: list[bytes] = [
        vlq(0) + bytes([0xFF, 0x51, 3]) + us.to_bytes(3, 'big'),
        vlq(0) + bytes([0xFF, 0x58, 4, 4, 2, 24, 8]),
        vlq(0) + bytes([0xFF, 0x03, len(score.name.encode()[:20])]) + score.name.encode()[:20],
    ]
    last = 0
    for tick, name in sorted(score.markers):
        nm = name.encode('ascii')[:20]
        cond_bytes.append(vlq(max(0, tick - last)) + bytes([0xFF, 0x06, len(nm)]) + nm)
        last = tick
    cond_track = encode_track(cond_bytes)

    tracks = [cond_track] + [_encode_instrument_track(t) for t in score.tracks]
    path.write_bytes(b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), PPQ)
                     + b"".join(tracks))

    dur_beats = max((t + d for trk in score.tracks for (t, _, d, _) in trk.notes),
                    default=0) / PPQ
    print(f"\n{path.name}")
    print(f"  {score.bpm:.0f} BPM  ~{dur_beats * 60 / score.bpm / 60:.1f} min  "
          f"{len(score.tracks)} tracks  "
          f"{sum(len(t.notes) for t in score.tracks)} notes")
    for t in score.tracks:
        print(f"  [{t.name:20s}] prog={t.program:3d}  ch={t.channel}  "
              f"notes={len(t.notes)}  cc11={len(t.cc11)}")
    for tick, name in score.markers:
        sec = tick / PPQ * 60.0 / score.bpm
        print(f"  {int(sec)//60}:{int(sec)%60:02d}  {name}")


# ═══════════════════════════════════════════════════════════════════════════════
#  HEARTH — Harvey Reid campanella style
# ═══════════════════════════════════════════════════════════════════════════════
#
#  Instruments:
#    Lead Guitar  (GM 25)  —  campanella top voice + melody
#    Double Bass  (GM 43)  —  pizzicato, sparse, foundation
#    Mandolin     (GM 105) —  enters only at The Sun, shimmer of the major 3rd
#
#  Composition approach:
#    The melody is a real 4-bar phrase: question (bars 1–2) + answer (bars 3–4).
#    It repeats with variations (harmonization, octave, ornamentation).
#    The bass has its own melodic identity: it walks between chord tones,
#    creating harmonic motion independent of the guitar.
#    The chord progression actually moves — not one static chord.
#
#  Arc:
#    Intro → Theme → Variation (walking bass) → The Hang (sus4 tension)
#    → THE SUN (major 3rd, full bloom) → Afterimage → Undertow (b6 bass)
#    → DEPTH (minor 3rd) → Neither Shore (dissolving)

def build_hearth() -> Score:
    sc = Score("Hearth", 76)
    g  = sc.track("Lead Guitar",  STEEL_ACOUSTIC,  0)   # campanella + melody
    bs = sc.track("Double Bass",  43,              1)   # pizzicato bass
    mn = sc.track("Mandolin",     105,             2)   # sparse high color
    p  = 0.0   # current beat position

    # ── MELODIC MOTIF ────────────────────────────────────────────────────────
    # Question phrase (bars 1-2): falling from 5th, lands on b7
    # Answer phrase  (bars 3-4): rises through root, peaks, rests on 9th
    #
    # This is the heart of the piece. Every section uses this shape,
    # transposing the "colour note" (D#→E#→E→D#) to reveal major/minor.

    def melody(t: Trk, start, colour, vel, ornament=False):
        """One 4-bar melodic statement. colour = the 3rd-area note."""
        # Question: bar 1-2
        t.n(start+0.0,  G_S4,  1.5, vel+2,  behind=3)   # G#4 — 5th, peak note
        t.n(start+1.5,  F_S4,  0.5, vel-4,  behind=5)   # F#4 — sus4, falling
        t.n(start+2.0,  colour,2.0, vel-1,  behind=4)   # THE COLOUR NOTE
        t.n(start+4.0,  G_S4,  1.0, vel-2,  behind=3)   # G#4 — up again
        t.n(start+5.0,  F_S3,  1.0, vel-8,  behind=6)   # F#3 — fall to 4th
        t.n(start+6.0,  B3,    1.5, vel-10, behind=7)   # B3  — b7, open end
        if ornament:                                      # grace into B3
            t.n(start+5.9, C_S4, 0.15, vel-18, behind=9)
        # Answer: bar 3-4
        t.n(start+8.0,  C_S4,  1.0, vel-5,  behind=3)   # C#4 — root arrival
        t.n(start+9.0,  colour,1.0, vel+4,  behind=4)   # colour again (louder!)
        t.n(start+10.0, F_S4,  1.0, vel-2,  behind=5)   # F#4 — rise
        t.n(start+11.0, G_S4,  1.0, vel+6,  behind=3)   # G#4 — phrase peak
        t.n(start+12.0, colour,1.5, vel-1,  behind=4)   # colour — returns
        t.n(start+13.5, C_S4,  0.5, vel-10, behind=6)   # C#4 — step down
        t.n(start+14.0, colour,2.0, vel-6,  behind=5)   # colour hangs and fades

    def texture(t: Trk, start, colour, n_bars, vel):
        """Campanella inner voices — F#3 / B3 / D#4 weaving between melody notes."""
        for bar in range(n_bars):
            b = start + bar * 4
            pp = bar % 4
            dv = [0, 2, 4, -3][pp]   # phrase-internal swell
            # Even beats: low inner voice
            t.n(b+0.5, F_S3, 1.6, vel+dv-14, behind=5)
            t.n(b+1.0, G_S2, 1.8, vel+dv-10, behind=3)   # low 5th bass-texture
            t.n(b+1.5, B3,   1.5, vel+dv-15, behind=6)
            # Odd beats: high inner voice
            t.n(b+2.5, colour, 1.6, vel+dv-9, behind=7)   # colour note (texture layer)
            t.n(b+3.0, F_S3,  1.4, vel+dv-16, behind=4)
            t.n(b+3.5, G_S4,  1.0, vel+dv-17, behind=8)   # high 5th close

    # ── BASS CHORD PROGRESSION ────────────────────────────────────────────────
    # 4-bar cycle: C#sus2 | G#sus | F#add9 | back-to-C#
    # Bass walks between chord tones — own melodic identity

    def bass_theme(b: Trk, start, n_reps, dark=False):
        """4-bar bass cycle, n_reps repetitions."""
        for rep in range(n_reps):
            s = start + rep * 16
            for bar in range(4):
                bt = s + bar * 4
                if bar == 0:   # C# bar: root to 5th
                    b.n(bt+0, C_S2, 1.5, 72, behind=2)
                    b.n(bt+1.5, B_1, 0.5, 62, behind=3)   # b7 passing
                    b.n(bt+2, C_S2, 1.0, 68, behind=2)
                    b.n(bt+3, G_S1, 1.0, 65, behind=4)    # 5th deep
                elif bar == 1:  # G# bar: 5th rests, b7 walk
                    b.n(bt+0, G_S2, 2.0, 70, behind=2)
                    b.n(bt+2, B_2,  1.0, 60, behind=4)    # b7
                    b.n(bt+3, G_S2, 1.0, 64, behind=3)    # back to 5th
                elif bar == 2:  # F# bar: 4th
                    b.n(bt+0, F_S2, 2.0, 68, behind=2)
                    b.n(bt+2, G_S2, 1.0, 62, behind=3)    # 5th passing
                    b.n(bt+3, A_2 if dark else F_S2, 1.0, 60, behind=4)
                else:           # return to C#
                    b.n(bt+0, G_S2, 1.0, 66, behind=2)
                    b.n(bt+1, B_2,  1.0, 58, behind=4)    # b7
                    b.n(bt+2, C_S2, 2.0, 70, behind=2)    # arrive home

    def bass_sun(b: Trk, start, n_reps):
        """Major bass walk — chord tones of C#maj, brighter and more conclusive."""
        for rep in range(n_reps):
            s = start + rep * 16
            for bar in range(4):
                bt = s + bar * 4
                if bar == 0:   # C# major: root → major 3rd → 5th walk
                    b.n(bt+0, C_S2, 1.0, 76, behind=2)
                    b.n(bt+1, E_S2, 1.0, 68, behind=3)    # E#2 = major 3rd!
                    b.n(bt+2, G_S2, 1.0, 72, behind=2)
                    b.n(bt+3, A_S2, 1.0, 64, behind=4)    # A#2 = major 6th
                elif bar == 1:  # F# major bar
                    b.n(bt+0, F_S2, 2.0, 74, behind=2)
                    b.n(bt+2, G_S2, 1.0, 66, behind=3)
                    b.n(bt+3, A_S2, 1.0, 60, behind=4)
                elif bar == 2:  # G# major bar
                    b.n(bt+0, G_S2, 2.0, 72, behind=2)
                    b.n(bt+2, E_S2, 1.0, 64, behind=3)    # major 3rd passing
                    b.n(bt+3, G_S2, 1.0, 68, behind=2)
                else:           # resolution
                    b.n(bt+0, E_S2, 1.0, 70, behind=3)
                    b.n(bt+1, C_S2, 1.0, 66, behind=2)
                    b.n(bt+2, G_S1, 2.0, 74, behind=2)    # deep 5th landing

    def bass_depth(b: Trk, start, n_reps):
        """Minor bass walk — C#m feel, uses E (minor 3rd) and A (b6)."""
        for rep in range(n_reps):
            s = start + rep * 16
            for bar in range(4):
                bt = s + bar * 4
                if bar == 0:   # C#m: root → minor 3rd → 5th
                    b.n(bt+0, C_S2, 1.0, 76, behind=2)
                    b.n(bt+1, 40,   1.0, 68, behind=3)    # E2 = minor 3rd
                    b.n(bt+2, G_S2, 1.0, 72, behind=2)
                    b.n(bt+3, A_2,  1.0, 62, behind=4)    # A2 = b6 (dark)
                elif bar == 1:  # G#m bar
                    b.n(bt+0, G_S1, 2.0, 74, behind=2)
                    b.n(bt+2, B_1,  1.0, 62, behind=3)    # b3 of G#m
                    b.n(bt+3, G_S1, 1.0, 68, behind=2)
                elif bar == 2:  # F#m bar
                    b.n(bt+0, F_S2, 2.0, 72, behind=2)
                    b.n(bt+2, A_2,  1.0, 60, behind=4)    # A = b3 of F#m
                    b.n(bt+3, C_S2, 1.0, 66, behind=2)
                else:
                    b.n(bt+0, G_S1, 1.0, 70, behind=3)
                    b.n(bt+1, A_2,  1.0, 58, behind=4)    # b6 linger
                    b.n(bt+2, C_S2, 2.0, 74, behind=2)

    # ── INTRO (4 bars): bass alone, guitar enters bar 3 ──────────────────────
    sc.mark(p, "Intro")
    g.breathe(p, 4, 36, 52, 4)
    bs.breathe(p, 4, 44, 58, 4)
    # Bass: first 2 bars alone — the listener settles into the space
    bs.n(p+0,  C_S2, 1.5, 60, behind=2)
    bs.n(p+1.5,G_S2, 0.5, 52, behind=4)
    bs.n(p+2,  C_S2, 2.0, 58, behind=2)
    bs.n(p+4,  G_S2, 4.0, 56, behind=2)
    # Guitar enters bar 3: just the first 2 notes of the question phrase
    g.n(p+8,   G_S4, 2.0, 52, behind=3)   # single note — G#4 floats in
    g.n(p+10,  D_S4, 2.0, 48, behind=5)   # D#4 follows — ambiguity stated
    # Bass bar 4: gentle resolution figure
    bs.n(p+12, F_S2, 1.0, 58, behind=3)
    bs.n(p+13, G_S2, 1.0, 54, behind=3)
    bs.n(p+14, C_S2, 2.0, 62, behind=2)
    p += 16

    # ── THEME (16 bars, 4 reps of the 4-bar motif) ───────────────────────────
    sc.mark(p, "Theme")
    g.breathe(p,  16, 52, 72, 4)
    bs.breathe(p, 16, 54, 70, 4)
    for rep in range(4):
        start = p + rep * 16
        vel = 66 + rep * 2    # slight build across 4 reps
        melody(g, start, D_S4, vel, ornament=(rep == 3))
        texture(g, start, D_S4, 4, vel - 8)
    bass_theme(bs, p, 4)
    p += 64

    # ── WALKING BASS VARIATION (16 bars): melody same, bass gets melodic ─────
    sc.mark(p, "Variation")
    g.breathe(p,  16, 60, 76, 4)
    bs.breathe(p, 16, 58, 74, 4)
    for rep in range(4):
        melody(g, p + rep * 16, D_S4, 72, ornament=(rep % 2 == 1))
        texture(g, p + rep * 16, D_S4, 4, 64)
    bass_theme(bs, p, 4, dark=False)   # walking variation (same bass chords)
    p += 64

    # ── THE HANG (8 bars): sus4 tension — melody parks on F#4 ─────────────────
    # The melody changes: instead of D#4 (the 9th), it uses F#4 (the 4th).
    # The 4th is the most suspenseful tone — it pulls toward the 3rd.
    # Bass: stays on C# and G# (no resolution). Slight downward bend.
    sc.mark(p, "The Hang")
    g.breathe(p,  8, 68, 84, 4)
    bs.breathe(p, 8, 60, 72, 4)
    g.b(p, 0.0, -0.35, steps=8)    # slight downward sag — leaning into tension
    g.b(p + 1.0, -0.35, 0.0, steps=6)
    for rep in range(2):
        melody(g, p + rep * 16, F_S4, 74)     # F#4 = sus4 as the colour note
        texture(g, p + rep * 16, F_S4, 4, 62)
    for bar in range(8):
        bt = p + bar * 4
        if bar % 2 == 0:
            bs.n(bt, C_S2, 2.0, 68, behind=2)
            bs.n(bt+2, G_S2, 2.0, 62, behind=3)
        else:
            bs.n(bt, G_S2, 2.0, 70, behind=2)
            bs.n(bt+2, B_2, 1.0, 60, behind=4)
            bs.n(bt+3, G_S2, 1.0, 64, behind=3)
    p += 32

    # ── THE SUN (16 bars): major 3rd arrives ─────────────────────────────────
    # Pitch bend: D#4 rises to E#4 (major 3rd) over 0.9 beats — a sunrise.
    # Melody: E#4 replaces D#4 as the colour note.
    # Bass: major chord walk (C# → E# → G# → A# bass line — unmistakably major).
    # Mandolin: enters here for the first time — high E#5/G#5 chord tones.
    sc.mark(p, "The Sun")
    g.breathe(p,  16, 96, 118, 4)
    bs.breathe(p, 16, 72, 92,  4)
    mn.breathe(p, 16, 40, 62,  4)
    g.b(p, 0.0, 2.0, steps=18)          # slow, deliberate rise to major 3rd
    g.b(p + 0.9, 2.0, 0.0, steps=8)     # settle — wheel returns to center
    for rep in range(4):
        vel = 90 - rep * 3
        melody(g, p + rep * 16, E_S4, vel)      # E#4 = major 3rd
        texture(g, p + rep * 16, E_S4, 4, vel - 8)
    bass_sun(bs, p, 4)
    # Mandolin: high chord tones, very sparse (every 2 bars, single long note)
    for bar in range(0, 16, 2):
        bt = p + bar * 4
        if bar % 4 == 0:
            mn.n(bt, E_S5, 3.5, 44 + (bar // 4) * 3, behind=4)   # E#5
        else:
            mn.n(bt, G_S5, 3.5, 40 + (bar // 4) * 3, behind=6)   # G#5
    p += 64

    # ── AFTERIMAGE (8 bars): major 3rd retreats ───────────────────────────────
    # First 2 reps: E#4 (major). Last 2 reps: D#4 returns (ambiguous again).
    # This IS the emotion — not a sudden switch, but a slow exhale.
    sc.mark(p, "Afterimage")
    g.breathe(p,  8, 60, 74, 4)
    bs.breathe(p, 8, 54, 66, 4)
    for rep in range(2):
        colour = E_S4 if rep == 0 else D_S4
        melody(g, p + rep * 16, colour, 72 - rep * 6)
        texture(g, p + rep * 16, colour, 4, 62 - rep * 4)
    bass_theme(bs, p, 2)   # back to ambiguous bass
    p += 32

    # ── UNDERTOW (8 bars): A bass (b6) — the floor drops ──────────────────────
    # The melody stays on D#4 (9th, ambiguous). Only the bass changes.
    # A2 (b6 of C#) is a genuinely dark note — creates an eerie, floating quality.
    # This is the pre-Depth section: the listener feels something is wrong
    # before the minor 3rd even appears.
    sc.mark(p, "Undertow")
    g.breathe(p,  8, 48, 64, 4)
    bs.breathe(p, 8, 44, 60, 4)
    g.b(p, 0.0, -0.4, steps=10)     # guitar sags as bass drops
    g.b(p + 0.8, -0.4, 0.0, steps=8)
    for rep in range(2):
        melody(g, p + rep * 16, D_S4, 66)
        texture(g, p + rep * 16, D_S4, 4, 56)
    for bar in range(8):
        bt = p + bar * 4
        if bar < 3:
            bs.n(bt, C_S2, 2.0, 66, behind=2)
            bs.n(bt+2, A_2, 2.0, 60, behind=4)   # A2 = b6 (dark)
        elif bar < 6:
            bs.n(bt, A_2, 2.0, 68, behind=2)     # A bass becomes dominant
            bs.n(bt+2, G_S2, 1.0, 58, behind=3)
            bs.n(bt+3, A_2, 1.0, 62, behind=4)
        else:
            bs.n(bt, A_2, 1.5, 70, behind=2)
            bs.n(bt+1.5, G_S1, 0.5, 60, behind=4)
            bs.n(bt+2, C_S2, 2.0, 68, behind=2)  # returns home (but we know something's coming)
    p += 32

    # ── DEPTH (16 bars): minor 3rd arrives ────────────────────────────────────
    # E4 (minor 3rd) replaces D#4 as the colour note. Bass is minor walk.
    # Mandolin returns: B4 and E5 (b7 and minor 3rd in high register).
    sc.mark(p, "Depth")
    g.breathe(p,  16, 72, 98, 4)
    bs.breathe(p, 16, 64, 84, 4)
    mn.breathe(p, 16, 32, 52, 4)
    g.b(p, 0.0, -0.3, steps=8)     # downward gesture — mourning before E4 enters
    g.b(p + 0.6, -0.3, 0.0, steps=6)
    for rep in range(4):
        vel = 76 + rep * 2
        melody(g, p + rep * 16, E4, vel)          # E4 = minor 3rd
        texture(g, p + rep * 16, E4, 4, vel - 8)
    bass_depth(bs, p, 4)
    # Mandolin: B4 (b7) and E5 (minor 3rd) — the opposite of the Sun mandolin
    for bar in range(0, 16, 2):
        bt = p + bar * 4
        mn.n(bt, B4, 3.5, 38, behind=5)     # B4 = b7 in high register
        if bar % 4 == 2:
            mn.n(bt+2, 64+12, 1.5, 34, behind=7)   # E5 = minor 3rd high
    p += 64

    # ── NEITHER SHORE (10 bars): the motor stills ─────────────────────────────
    # The melody slows, then leaves only single held notes.
    # The bass plays its final statement, then falls silent bar 7.
    # Ends on: C#3 + G#4 — a pure 5th. No 3rd. Neither.
    sc.mark(p, "Neither Shore")
    g.breathe(p,  10, 22, 46, 4)
    bs.breathe(p, 10, 24, 44, 4)
    # Bars 1-4: sparse melody, spacing grows
    for bar in range(4):
        bt = p + bar * 4
        v = max(30, 60 - bar * 8)
        if bar < 2:
            g.n(bt,     G_S4, 2.0, v+2,  behind=3)
            g.n(bt+2,   D_S4, 2.0, v-4,  behind=5)
        elif bar == 2:
            g.n(bt,     G_S4, 3.5, v,    behind=3)   # hold longer
            g.n(bt+3.5, B3,   0.5, v-8,  behind=6)
        else:
            g.n(bt,     G_S4, 4.0, v-2,  behind=3)   # one long note
    # Bass bars 1-6
    for bar in range(6):
        bt = p + bar * 4
        v = max(28, 62 - bar * 7)
        bs.n(bt, C_S2, 3.0, v, behind=2)
        if bar < 4:
            bs.n(bt+3, G_S2, 1.0, v-8, behind=4)
    # Bars 5-8: just guitar, single notes, more silence
    for bar in range(4, 8):
        bt = p + bar * 4
        v = max(22, 52 - bar * 6)
        if bar == 4:
            g.n(bt, D_S4, 3.0, v, behind=4)
        elif bar == 5:
            g.n(bt, G_S4, 2.0, v, behind=3)
            g.n(bt+2.5, B3, 1.5, v-8, behind=6)
        elif bar == 6:
            g.n(bt, D_S4, 4.0, v-4, behind=5)
        # bar 7 stays silent
    # Final: two notes that ring and fade. The silence is the ending.
    g.n(p+32, C_S3, 12.0, 26, behind=2)    # C#3 root, very long
    g.n(p+32, G_S4, 10.0, 22, behind=4)    # G#4 5th, fades first
    g.cc(p+32, 24)
    g.cc(p+40, 8)

    return sc


# ═══════════════════════════════════════════════════════════════════════════════
#  WIRE — John Mayer "Stop This Train" style
# ═══════════════════════════════════════════════════════════════════════════════
#
#  Instruments:
#    Lead Guitar    (GM 25)  —  Travis picking + vocal-substitute melody
#    Acoustic Bass  (GM 32)  —  walking bass, melodic, drives the groove
#    Cajon          (channel 9) — body hit on 1&3, slap on 2&4 ("the train")
#    2nd Guitar     (GM 24)  —  enters chorus/The Sun only, chord fills
#
#  Composition approach:
#    The melody is designed as a vocal substitute — singable, lyrical phrases
#    that breathe and have direction. Each section has its OWN melody shape,
#    not just the same pattern with a different note.
#    The bass walks every bar — it has its own melodic identity.
#    The cajon creates the "train" — a steady pulse that never stops.
#    The 2nd guitar appears only at emotional peaks (Chorus, The Sun).
#
#  Arc:
#    Train In → Verse 1 → Chorus 1 → Verse 2 → HITCH → THE SUN →
#    Verse 3 → Undertow → DEPTH → Outro

def build_wire() -> Score:
    sc = Score("Wire", 92)
    g  = sc.track("Lead Guitar",   STEEL_ACOUSTIC, 0)   # Travis + melody
    bs = sc.track("Acoustic Bass",  32,             1)   # walking bass
    cj = sc.track("Cajon",          0,              9)   # drums ch (GM perc)
    g2 = sc.track("2nd Guitar",    24,              2)   # nylon, enters peak sections
    p  = 0.0

    # ── THE TRAIN GROOVE ──────────────────────────────────────────────────────
    # Body hit (MIDI 36) on beats 1 and 3.
    # Slap (MIDI 38) on beats 2 and 4.
    # Hi-hat finger tap (MIDI 42) on every 8th note.
    # This NEVER stops. Even in the Hitch, only the slap disappears.

    def cajon_bar(beat, vel, slap=True, hats=True, body_vel=None):
        bv = body_vel if body_vel else vel
        cj.perc(beat+0.0, 36, bv,         behind=1)    # body 1
        if hats:
            cj.perc(beat+0.5, 42, vel//2,  behind=2)
        if slap: cj.perc(beat+1.0, 38, vel-8, behind=1)  # slap 2
        if hats:
            cj.perc(beat+1.5, 42, vel//2,  behind=2)
        cj.perc(beat+2.0, 36, bv-4,       behind=1)    # body 3
        if hats:
            cj.perc(beat+2.5, 42, vel//2,  behind=2)
        if slap: cj.perc(beat+3.0, 38, vel-10,behind=1)  # slap 4
        if hats:
            cj.perc(beat+3.5, 42, vel//2,  behind=2)

    # ── TRAVIS PICKING + MELODY ───────────────────────────────────────────────
    # The thumb plays bass strings (C# and G# alternating).
    # The fingers carry the melody on treble strings.
    # Key design: the bass thumb IS the rhythm, the fingers ARE the song.

    def travis(t: Trk, beat, bass1, bass2, mel, vel, push=0):
        """One bar of Travis. mel = tuple of 4 treble pitches at .5, 1.5, 2.5, 3.5."""
        t0, t1, t2, t3 = mel
        pb = push   # treble boost for chorus/sun
        t.n(beat+0.0, bass1, 1.7, vel,       behind=2)
        t.n(beat+0.5, t0,   0.44, vel-14+pb, behind=6)
        t.n(beat+1.0, bass2, 0.09, 20,        behind=1)   # muted thumb
        t.n(beat+1.5, t1,   0.44, vel-12+pb, behind=7)
        t.n(beat+2.0, bass1, 1.7, vel-4,      behind=2)
        t.n(beat+2.5, t2,   0.44, vel-14+pb, behind=6)
        t.n(beat+3.0, bass2, 0.09, 20,        behind=1)   # muted thumb
        t.n(beat+3.5, t3,   0.44, vel-12+pb, behind=7)

    # ── MELODY LINES (the actual composition) ─────────────────────────────────
    # Each section has its OWN 4-bar melodic phrase, not just "use these notes."
    # The treble notes in travis() change every bar to form real phrases.

    # Verse: searching, ambiguous, rests create space
    V  = [
        (G_S4, D_S4, G_S4, B3),    # 5-9-5-b7 — question, falls
        (D_S4, B3,   D_S4, G_S4),  # 9-b7-9-5 — answer, rises
        (G_S4, F_S4, D_S4, B3),    # 5-4-9-b7 — chromatic descent
        (D_S4, D_S4, G_S4, D_S4),  # 9-9-5-9  — resolve, hangs on 9th
    ]
    # Chorus: major 3rd triumphant, melody asserts itself
    C1 = [
        (E_S4, G_S4, E_S4, G_S4),  # maj3-5-maj3-5 — major stated twice!
        (G_S4, E_S4, F_S4, E_S4),  # 5-maj3-sus4-maj3 — approaching
        (E_S4, G_S4, E_S4, F_S4),  # maj3-5-maj3-sus4 — leaning
        (G_S4, E_S4, D_S4, G_S4),  # 5-maj3-9-5 — lands on 5th
    ]
    # Depth: minor 3rd, melody becomes heavier, less ornament
    D1 = [
        (E4,   G_S4, E4,   B3),    # min3-5-min3-b7 — dark
        (G_S4, E4,   C_S4, E4),    # 5-min3-root-min3 — falling
        (E4,   B3,   E4,   G_S4),  # min3-b7-min3-5 — circling
        (G_S4, E4,   B3,   C_S4),  # 5-min3-b7-root — resolving down
    ]

    # ── BASS LINES (walking, melodic, changes every bar) ─────────────────────

    def bass_verse(b: Trk, start, n_bars):
        """Verse bass: C# / G# alternating root, b7 walk between."""
        patterns = [
            [(C_S2, 1.5, 72), (B_1, 0.5, 60), (C_S2, 1.0, 68), (G_S1, 1.0, 64)],
            [(G_S2, 2.0, 70), (B_2, 1.0, 60), (G_S2, 1.0, 66)],
            [(F_S2, 1.0, 68), (G_S2, 1.0, 64), (C_S2, 1.0, 70), (B_1, 1.0, 60)],
            [(G_S2, 1.5, 66), (C_S2, 0.5, 62), (C_S2, 1.0, 68), (G_S1, 1.0, 74)],
        ]
        for bar in range(n_bars):
            pat = patterns[bar % 4]
            bt = start + bar * 4
            beat_pos = 0.0
            for (pitch, dur, vel) in pat:
                b.n(bt + beat_pos, pitch, dur, vel, behind=2)
                beat_pos += dur

    def bass_chorus(b: Trk, start, n_bars):
        """Chorus bass: major walk, C# → E# → G# → A# — major unmistakable."""
        patterns = [
            [(C_S2, 1.0, 78), (E_S2, 1.0, 70), (G_S2, 1.0, 74), (A_S2, 1.0, 66)],
            [(A_S2, 1.0, 66), (G_S2, 1.0, 72), (F_S2, 1.0, 68), (G_S2, 1.0, 74)],
            [(C_S2, 1.5, 76), (G_S2, 0.5, 66), (G_S2, 1.0, 70), (A_S2, 1.0, 66)],
            [(A_S2, 0.5, 64), (G_S2, 0.5, 68), (E_S2, 1.0, 70), (C_S2, 2.0, 76)],
        ]
        for bar in range(n_bars):
            pat = patterns[bar % 4]
            bt = start + bar * 4
            beat_pos = 0.0
            for (pitch, dur, vel) in pat:
                b.n(bt + beat_pos, pitch, dur, vel, behind=2)
                beat_pos += dur

    def bass_depth(b: Trk, start, n_bars):
        """Depth bass: minor walk, uses E2 (minor 3rd) and A2 (b6)."""
        patterns = [
            [(C_S2, 1.0, 78), (40, 1.0, 68), (G_S2, 1.0, 74), (A_2, 1.0, 64)],
            [(A_2, 1.5, 66),  (G_S1, 0.5, 68), (B_1, 1.0, 62), (G_S1, 1.0, 72)],
            [(F_S2, 1.0, 70), (A_2, 1.0, 62), (C_S2, 1.0, 70), (40, 1.0, 64)],
            [(G_S1, 1.5, 74), (A_2, 0.5, 62), (C_S2, 2.0, 76)],
        ]
        for bar in range(n_bars):
            pat = patterns[bar % 4]
            bt = start + bar * 4
            beat_pos = 0.0
            for (pitch, dur, vel) in pat:
                b.n(bt + beat_pos, pitch, dur, vel, behind=2)
                beat_pos += dur

    def chord_fill(t: Trk, beat, voicing, vel, dur=0.18):
        """Chord strum (2nd guitar): rolled slightly."""
        for i, n in enumerate(voicing):
            t.n(beat, n, dur, vel - i * 4, behind=2 + i * 2)

    # ── TRAIN IN (4 bars): engine starts ────────────────────────────────────
    sc.mark(p, "Train In")
    g.breathe(p, 4, 48, 60, 4)
    bs.breathe(p, 4, 52, 64, 4)
    for bar in range(4):
        cajon_bar(p + bar * 4, 56, slap=True, hats=True)
        # Guitar: just the bass thumb + single sustained treble notes
        g.n(p + bar*4 + 0, C_S3, 1.8, 60, behind=2)
        g.n(p + bar*4 + 2, G_S2, 1.8, 56, behind=3)
        if bar >= 2:
            g.n(p + bar*4 + 0.5, G_S4, 0.6, 46, behind=6)   # hint of melody
    bass_verse(bs, p, 4)
    p += 16

    # ── VERSE 1 (16 bars): melody emerges ───────────────────────────────────
    sc.mark(p, "Verse 1")
    g.breathe(p, 16, 58, 72, 4)
    bs.breathe(p, 16, 60, 74, 4)
    for bar in range(16):
        cajon_bar(p + bar * 4, 60, slap=True, hats=True)
        travis(g, p + bar * 4, C_S3, G_S2, V[bar % 4], 74)
    bass_verse(bs, p, 16)
    p += 64

    # ── CHORUS 1 (8 bars): major 3rd enters ─────────────────────────────────
    sc.mark(p, "Chorus 1")
    g.breathe(p,  8, 78, 92, 4)
    bs.breathe(p, 8, 72, 88, 4)
    g2.breathe(p, 8, 46, 60, 4)
    # Approach bend before chorus: slide up into the major 3rd
    g.b(p - 0.4, 0.0, 0.45, steps=6)
    g.b(p - 0.0, 0.45, 0.0, steps=4)
    SUS_CHORD = [F_S3, B3, D_S4]       # C#sus9 voicing for 2nd guitar
    MAJ_CHORD = [F_S3, B3, E_S4]       # C# major voicing (with E#)
    for bar in range(8):
        cajon_bar(p + bar * 4, 66, slap=True, hats=True)
        travis(g, p + bar * 4, C_S3, G_S2, C1[bar % 4], 82, push=5)
        # 2nd guitar: chord strums on beats 1 and 3
        chord_fill(g2, p + bar * 4,     MAJ_CHORD, 52)
        chord_fill(g2, p + bar * 4 + 2, MAJ_CHORD, 46)
    bass_chorus(bs, p, 8)
    p += 32

    # ── VERSE 2 (16 bars): more confident ───────────────────────────────────
    sc.mark(p, "Verse 2")
    g.breathe(p,  16, 62, 76, 4)
    bs.breathe(p, 16, 64, 78, 4)
    for bar in range(16):
        cajon_bar(p + bar * 4, 62, slap=True, hats=True)
        travis(g, p + bar * 4, C_S3, G_S2, V[bar % 4], 78)
    bass_verse(bs, p, 16)
    p += 64

    # ── HITCH (2 bars): the train stops ─────────────────────────────────────
    # This is the most dramatic moment. Everything stops for exactly 4 beats,
    # then carefully restarts. The listener's heart skips.
    sc.mark(p, "Hitch")
    g.breathe(p, 2, 26, 56, 4)
    bs.breathe(p, 2, 28, 50, 4)
    # Bar 1: single C#3 root, sustained. Cajon body hits continue (no slap).
    cajon_bar(p, 44, slap=False, hats=False)   # body only — the ghost of the train
    g.n(p + 0, C_S3, 3.5, 54, behind=2)
    g.n(p + 1.5, B3,  2.5, 42, behind=5)       # B3 breathes in
    bs.n(p + 0, C_S2, 3.5, 52, behind=2)
    p += 4
    # Bar 2: careful restart — bass + single treble notes (no slap yet, no hats)
    cajon_bar(p, 50, slap=False, hats=False)
    g.n(p + 0.0, C_S3, 1.5, 58, behind=2)
    g.n(p + 0.5, G_S4, 0.6, 48, behind=6)
    g.n(p + 2.0, C_S3, 1.5, 62, behind=2)
    g.n(p + 2.5, D_S4, 0.4, 50, behind=7)
    g.n(p + 3.0, G_S2, 0.8, 56, behind=2)
    g.n(p + 3.5, E_S4, 0.6, 60, behind=8)   # major 3rd pickup — ANTICIPATION
    bs.n(p + 0, G_S2, 2.0, 58, behind=2)
    bs.n(p + 2, C_S2, 2.0, 64, behind=2)
    p += 4

    # ── THE SUN (16 bars): full major revelation ─────────────────────────────
    sc.mark(p, "The Sun")
    g.breathe(p,  16, 96, 120, 4)
    bs.breathe(p, 16, 78, 96,  4)
    g2.breathe(p, 16, 52, 68,  4)
    # Large approach bend: D# slides up 2 full semitones to E# (major 3rd)
    g.b(p, 0.0, 2.0, steps=18)
    g.b(p + 0.9, 2.0, 0.0, steps=8)
    for bar in range(16):
        vel = 92 - (bar // 4) * 3
        cajon_bar(p + bar * 4, 70, slap=True, hats=True)
        travis(g, p + bar * 4, C_S3, G_S2, C1[bar % 4], vel, push=7)
        # 2nd guitar: adds warmth and fullness
        if bar % 2 == 0:
            chord_fill(g2, p + bar * 4,     MAJ_CHORD, 56)
            chord_fill(g2, p + bar * 4 + 2, MAJ_CHORD, 50)
    bass_chorus(bs, p, 16)
    p += 64

    # ── VERSE 3 (8 bars): bittersweet return ────────────────────────────────
    sc.mark(p, "Verse 3")
    g.breathe(p,  8, 56, 70, 4)
    bs.breathe(p, 8, 58, 70, 4)
    for bar in range(8):
        cajon_bar(p + bar * 4, 58, slap=True, hats=True)
        travis(g, p + bar * 4, C_S3, G_S2, V[bar % 4], 70)
    bass_verse(bs, p, 8)
    p += 32

    # ── UNDERTOW (8 bars): bass destabilises ────────────────────────────────
    sc.mark(p, "Undertow")
    g.breathe(p,  8, 62, 76, 4)
    bs.breathe(p, 8, 58, 74, 4)
    for bar in range(8):
        cajon_bar(p + bar * 4, 60, slap=True, hats=True)
        b1 = F_S2 if bar < 4 else A_2   # F# bass (sus), then A bass (b6)
        b2 = C_S3 if bar < 4 else A_2
        travis(g, p + bar * 4, b1, b2, V[bar % 4], 72)
    for bar in range(8):
        bt = p + bar * 4
        if bar < 4:   # F# bass section
            bs.n(bt, F_S2, 2.0, 70, behind=2)
            bs.n(bt+2, G_S2, 2.0, 64, behind=3)
        else:         # A2 (b6) bass section — darkness fully arrives
            bs.n(bt, A_2, 2.0, 72, behind=2)
            bs.n(bt+2, G_S2, 1.0, 60, behind=3)
            bs.n(bt+3, A_2, 1.0, 66, behind=4)
    p += 32

    # ── DEPTH (16 bars): minor melody, same engine ──────────────────────────
    sc.mark(p, "Depth")
    g.breathe(p,  16, 80, 102, 4)
    bs.breathe(p, 16, 68, 88,  4)
    g.b(p, 0.0, -0.3, steps=8)
    g.b(p + 0.5, -0.3, 0.0, steps=6)
    for bar in range(16):
        vel = 82 + (bar // 4) * 3
        cajon_bar(p + bar * 4, 66, slap=True, hats=True)
        travis(g, p + bar * 4, C_S3, G_S2, D1[bar % 4], vel)
    bass_depth(bs, p, 16)
    p += 64

    # ── OUTRO (8 bars): train slows to a stop ───────────────────────────────
    sc.mark(p, "Outro")
    g.breathe(p, 8, 22, 44, 4)
    bs.breathe(p, 8, 24, 42, 4)
    for bar in range(7):
        vel = max(36, 66 - bar * 6)
        slap = bar < 4    # slap disappears first
        hats = bar < 5
        cajon_bar(p + bar * 4, vel, slap=slap, hats=hats)
        travis(g, p + bar * 4, C_S3, G_S2, V[bar % 4], vel)
    bass_verse(bs, p, 7)
    g.n(p+28, C_S3, 8.0, 28, behind=2)
    g.n(p+28, G_S4, 7.0, 24, behind=4)
    g.cc(p+32, 18)

    return sc


# ═══════════════════════════════════════════════════════════════════════════════
#  POCKET — D'Angelo / Nile Rogers soul-funk
# ═══════════════════════════════════════════════════════════════════════════════
#
#  Instruments:
#    Lead Guitar    (GM 25)  —  stabs + melodic lines
#    Acoustic Bass  (GM 32)  —  the groove driver: syncopated, walking, melodic
#    Drum Kit       (channel 9) — hi-hat, kick, snare (brush kit feel)
#    2nd Guitar     (GM 24)  —  counter-rhythm response, sparse
#
#  Composition approach:
#    The BASS LINE is the composition. Everything else is built on top.
#    It's syncopated (doesn't just play root on 1 and 3).
#    The chord progression MOVES every 4 bars (C#sus → G#sus → F#sus → C#sus).
#    The guitar stabs are syncopated (1 - "and of 2" - "and of 3").
#    The melody only fully emerges in The Sun — ambiguous sections let the groove talk.
#    The groove's swing changes per section (subtle → straight → heavy).

def build_pocket() -> Score:
    sc = Score("Pocket", 98)
    g  = sc.track("Lead Guitar",   STEEL_ACOUSTIC, 0)
    bs = sc.track("Acoustic Bass",  32,             1)
    dk = sc.track("Drum Kit",       0,              9)
    g2 = sc.track("2nd Guitar",    24,              2)
    p  = 0.0

    SW = 0.34   # swing amount for ambiguous sections
    STS = 0.0   # straight (The Sun)
    HVY = 0.52  # heavy swing (Depth)

    # ── DRUM GROOVE ───────────────────────────────────────────────────────────
    # Hi-hat on every 8th (slightly swung for the pocket feel)
    # Kick on beats 1 and 3 (with occasional off-beat anticipation)
    # Snare on beats 2 and 4
    # Ghost snare notes between (very quiet) on certain 16th positions

    def groove_bar(beat, vel, swing=SW, kick2=False, roll_end=False, hats=True):
        """D'Angelo-style drum bar."""
        # Hi-hats (every 8th note)
        for i in range(8):
            if not hats:
                break
            hv = vel // 2 + (4 if i % 2 == 0 else 0)
            ht = beat + i * 0.5
            # Apply subtle swing to off-8ths
            if i % 2 == 1 and swing > 0:
                ht = beat + (i // 2 + (0.5 + (1/3 - 0.5) * swing))
            dk.perc(ht, 42, hv, behind=2)
        # Kick drum (1 and 3, with optional 2.75 anticipation)
        dk.perc(beat+0.0, 36, vel+4,  behind=1)
        dk.perc(beat+2.0, 36, vel,    behind=1)
        if kick2:
            dk.perc(beat+2.75, 36, vel-12, behind=2)  # anticipation kick
        # Snare (2 and 4)
        dk.perc(beat+1.0, 38, vel-2,  behind=1)
        dk.perc(beat+3.0, 38, vel-4,  behind=1)
        # Ghost snares (very quiet, at key 16th positions)
        dk.perc(beat+0.5,  38, vel//4, behind=3)   # "e" of beat 1
        dk.perc(beat+2.25, 38, vel//5, behind=3)   # "a" of beat 2
        if roll_end:
            dk.perc(beat+3.5, 38, vel//3, behind=2)  # "and" of beat 4

    # ── BASS LINE (the actual composition) ────────────────────────────────────
    # D'Angelo's bass: syncopated, melodic, owns the groove.
    # The vamp progression: C#sus9(2) → G#sus(2) → F#sus(2) → C#sus9(2) = 8 bar cycle

    def bass_vamp(b: Trk, start, n_bars, swing=SW):
        """8-bar vamp bass cycle. Syncopated, C#→G#→F#→C# harmony implied."""
        cycle = [
            # bars 0-1: C# area
            [(C_S2, 0.0, 1.0, 78), (G_S2, 1.0, 0.5, 66), (B_2, 1.5, 0.5, 60),
             (C_S2, 2.0, 0.75, 72), (G_S2, 2.75, 0.25, 58), (C_S2, 3.0, 0.5, 68),
             (B_1,  3.5, 0.5,  56)],
            # bar 1
            [(G_S1, 0.0, 1.5, 76), (C_S2, 1.5, 0.5, 62), (G_S2, 2.0, 0.75, 70),
             (B_2,  2.75,0.25, 56), (C_S2, 3.0, 0.5, 66), (G_S1, 3.5, 0.5, 58)],
            # bars 2-3: G# area
            [(G_S2, 0.0, 1.0, 76), (C_S2, 1.0, 0.5, 62), (G_S2, 1.5, 0.5, 68),
             (B_2,  2.0, 0.75, 60), (G_S2, 2.75, 0.25, 64), (G_S1, 3.0, 1.0, 72)],
            [(G_S1, 0.0, 1.5, 74), (B_1,  1.5, 0.5, 58), (C_S2, 2.0, 0.75, 66),
             (G_S2, 2.75,0.25, 56), (G_S1, 3.0, 1.0, 70)],
            # bars 4-5: F# area
            [(F_S2, 0.0, 1.0, 74), (G_S2, 1.0, 0.5, 62), (F_S2, 1.5, 0.5, 66),
             (G_S2, 2.0, 0.75, 58), (F_S2, 2.75, 0.25, 62), (C_S2, 3.0, 1.0, 70)],
            [(C_S2, 0.0, 0.75, 72), (F_S2, 0.75, 0.25, 58), (G_S2, 1.0, 0.75, 66),
             (C_S2, 1.75, 0.25, 54), (F_S2, 2.0, 1.0, 68), (G_S2, 3.0, 0.5, 60),
             (C_S2, 3.5, 0.5, 64)],
            # bars 6-7: back to C# (resolve)
            [(C_S2, 0.0, 1.0, 76), (G_S2, 1.0, 0.5, 62), (C_S2, 1.5, 0.5, 70),
             (B_2,  2.0, 0.5, 58), (G_S2, 2.5, 0.5, 66), (C_S2, 3.0, 0.5, 72),
             (B_1,  3.5, 0.5, 56)],
            [(G_S1, 0.0, 1.5, 74), (C_S2, 1.5, 0.5, 64), (G_S2, 2.0, 0.5, 68),
             (C_S2, 2.5, 0.5, 70), (G_S1, 3.0, 1.0, 76)],
        ]
        for bar in range(n_bars):
            events = cycle[bar % 8]
            bt = start + bar * 4
            for (pitch, off, dur, vel) in events:
                b.n(bt + off, pitch, dur, vel, behind=2)

    def bass_sun(b: Trk, start, n_bars):
        """The Sun bass: major walk C# → E# → G# → A#."""
        for bar in range(n_bars):
            bt = start + bar * 4
            chord_bar = bar % 4
            if chord_bar == 0:
                b.n(bt+0.0, C_S2, 1.0, 80, behind=2)
                b.n(bt+1.0, E_S2, 1.0, 72, behind=3)
                b.n(bt+2.0, G_S2, 1.0, 76, behind=2)
                b.n(bt+3.0, A_S2, 1.0, 68, behind=4)
            elif chord_bar == 1:
                b.n(bt+0.0, A_S2, 1.0, 68, behind=3)
                b.n(bt+1.0, G_S2, 1.0, 74, behind=2)
                b.n(bt+2.0, F_S2, 1.0, 70, behind=3)
                b.n(bt+3.0, G_S2, 1.0, 74, behind=2)
            elif chord_bar == 2:
                b.n(bt+0.0, C_S2, 1.5, 78, behind=2)
                b.n(bt+1.5, E_S2, 0.5, 64, behind=4)
                b.n(bt+2.0, G_S2, 2.0, 74, behind=2)
            else:
                b.n(bt+0.0, G_S2, 1.0, 72, behind=2)
                b.n(bt+1.0, E_S2, 1.0, 66, behind=3)
                b.n(bt+2.0, C_S2, 2.0, 78, behind=2)

    def bass_depth(b: Trk, start, n_bars):
        """Depth bass: C#m feel, uses E2 (min 3rd) and A2 (b6), heavier."""
        for bar in range(n_bars):
            bt = start + bar * 4
            chord_bar = bar % 4
            if chord_bar == 0:
                b.n(bt+0.0, C_S2, 1.0, 82, behind=2)
                b.n(bt+1.0, 40,   1.0, 72, behind=3)    # E2 = minor 3rd
                b.n(bt+2.0, G_S2, 0.75, 76, behind=2)
                b.n(bt+2.75, A_2, 0.25, 60, behind=4)
                b.n(bt+3.0, C_S2, 1.0, 74, behind=2)
            elif chord_bar == 1:
                b.n(bt+0.0, G_S1, 1.5, 80, behind=2)
                b.n(bt+1.5, A_2,  0.5, 62, behind=4)    # b6 passing
                b.n(bt+2.0, G_S1, 0.75, 76, behind=2)
                b.n(bt+2.75, B_1, 0.25, 56, behind=5)
                b.n(bt+3.0, G_S1, 1.0, 74, behind=2)
            elif chord_bar == 2:
                b.n(bt+0.0, F_S2, 1.0, 78, behind=2)
                b.n(bt+1.0, A_2,  1.0, 64, behind=3)
                b.n(bt+2.0, C_S2, 1.0, 74, behind=2)
                b.n(bt+3.0, 40,   1.0, 66, behind=3)
            else:
                b.n(bt+0.0, G_S1, 1.5, 82, behind=2)
                b.n(bt+1.5, C_S2, 0.5, 66, behind=3)
                b.n(bt+2.0, A_2,  1.0, 62, behind=4)
                b.n(bt+3.0, G_S1, 1.0, 80, behind=2)

    # ── GUITAR STABS ──────────────────────────────────────────────────────────
    # Syncopated: 1, "and of 2" (2.5), "and of 3" (3.5)
    # Chord voicings change with the harmonic progression

    SUS_STAB  = [F_S3, B3, D_S4]       # C#sus9 stab (no root, no 3rd)
    LIFT_STAB = [B3, D_S4, G_S4]       # rootless float (pre-Sun)
    MAJ_STAB  = [F_S3, B3, E_S4]       # C# major stab
    MIN_STAB  = [F_S3, B3, E4]         # C# minor stab

    def stab(t: Trk, beat, voicing, vel, dur=0.16):
        for i, n in enumerate(voicing):
            t.n(beat, n, dur, max(16, vel - i * 4), behind=1 + i)

    def guitar_groove(t: Trk, start, n_bars, voicing, vel, swing=SW, boost=0):
        """Guitar stabs on 1, 2.5, 3.5. Ghost single note fills between."""
        for bar in range(n_bars):
            bt = start + bar * 4
            pp = bar % 4
            dv = [0, 2, 4, -3][pp] + boost
            # Stabs at syncopated positions
            stab(t, bt+0.0, voicing, vel + dv)
            stab(t, bt+2.5, voicing, vel + dv - 10)
            stab(t, bt+3.5, voicing, vel + dv - 8)
            # Ghost notes (single string 4 pick, very quiet)
            for off in [0.25, 0.75, 1.0, 1.5, 1.75, 2.0, 2.25, 2.75, 3.0, 3.25, 3.75]:
                t.n(bt + off, F_S3, 0.06, 15, behind=3)

    def sun_melody(t: Trk, start, n_bars, vel):
        """The Sun melody: full melodic line, major 3rd stated gloriously."""
        phrases = [
            # 4-bar major melody phrase
            [(0.0, E_S4, 1.5, vel+4),  (1.5, G_S4, 0.5, vel-4),
             (2.0, E_S4, 2.0, vel+2)],
            [(0.0, G_S4, 1.0, vel),    (1.0, E_S4, 1.0, vel-2),
             (2.0, F_S4, 1.0, vel-6),  (3.0, E_S4, 1.0, vel)],
            [(0.0, E_S4, 0.5, vel+6),  (0.5, G_S4, 0.5, vel+2),
             (1.0, E_S4, 1.0, vel+4),  (2.0, G_S4, 2.0, vel+6)],   # peak bar
            [(0.0, F_S4, 1.0, vel-2),  (1.0, E_S4, 1.0, vel),
             (2.0, D_S4, 2.0, vel-4)],  # settle after peak
        ]
        for bar in range(n_bars):
            bt = start + bar * 4
            for (off, pitch, dur, v) in phrases[bar % 4]:
                t.n(bt + off, pitch, dur, max(16, v), behind=4)

    def counter_guitar(t: Trk, start, n_bars, voicing, vel):
        """2nd guitar: call-response figure on beats 2 and 4."""
        for bar in range(n_bars):
            bt = start + bar * 4
            if bar % 2 == 1:   # answer bars only
                stab(t, bt+1.0, voicing, vel - 8, dur=0.22)
                stab(t, bt+3.0, voicing, vel - 10, dur=0.18)

    # ── GROOVE IN (8 bars): skeleton, feel locks in ────────────────────────
    sc.mark(p, "Groove In")
    g.breathe(p,  8, 40, 56, 4)
    bs.breathe(p, 8, 52, 68, 4)
    dk.breathe(p, 8, 44, 60, 4)
    for bar in range(8):
        kick2 = bar >= 5
        groove_bar(p + bar * 4, 56, swing=SW, kick2=kick2)
        if bar >= 4:
            stab(g, p + bar * 4, SUS_STAB, 60)    # stabs enter bar 5
    bass_vamp(bs, p, 8)
    p += 32

    # ── VAMP A (16 bars): full pocket ─────────────────────────────────────
    sc.mark(p, "Vamp A")
    g.breathe(p,  16, 62, 78, 4)
    bs.breathe(p, 16, 64, 80, 4)
    dk.breathe(p, 16, 58, 72, 4)
    for bar in range(16):
        groove_bar(p + bar * 4, 62, swing=SW, kick2=(bar % 4 == 2))
    guitar_groove(g, p, 16, SUS_STAB, 72, swing=SW)
    bass_vamp(bs, p, 16)
    p += 64

    # ── BREAK (4 bars): grid stays, stabs stripped ─────────────────────────
    sc.mark(p, "Break")
    g.breathe(p,  4, 36, 52, 4)
    bs.breathe(p, 4, 56, 68, 4)
    dk.breathe(p, 4, 62, 74, 4)    # drums actually slightly louder (more exposed)
    for bar in range(4):
        groove_bar(p + bar * 4, 68, swing=SW)
        stab(g, p + bar * 4, SUS_STAB, 78)    # stab on 1 only
    bass_vamp(bs, p, 4)
    p += 16

    # ── VAMP A+ (16 bars): shifted accents, building ────────────────────────
    sc.mark(p, "Vamp A+")
    g.breathe(p,  16, 70, 88, 4)
    bs.breathe(p, 16, 68, 84, 4)
    dk.breathe(p, 16, 64, 78, 4)
    for bar in range(16):
        groove_bar(p + bar * 4, 66, swing=SW, kick2=(bar % 2 == 1), roll_end=(bar % 4 == 3))
    guitar_groove(g, p, 16, SUS_STAB, 78, swing=SW)
    # 2nd guitar enters: counter-rhythm responses
    g2.breathe(p, 16, 38, 54, 4)
    counter_guitar(g2, p, 16, SUS_STAB, 54)
    bass_vamp(bs, p, 16)
    p += 64

    # ── DOOR (2 bars): swell and pivot into The Sun ─────────────────────────
    sc.mark(p, "Door")
    g.cc(p, 52)
    for i in range(16):
        g.cc(p + i * 0.5, min(118, 52 + int(i * 4.5)))   # long crescendo swell
    # Bar 1: rootless LIFT chord floats — the harmonic floor disappears
    stab(g, p, LIFT_STAB, 84, dur=3.5)
    g.n(p, G_S2, 3.5, 80, behind=2)        # low 5th bass sustains
    groove_bar(p, 68, swing=SW)
    bs.n(p, C_S2, 3.5, 84, behind=2)
    g.b(p + 3.0, 0.0, 2.0, steps=14)       # D# starts bending up
    p += 4
    # Bar 2: major chord lands — The Sun begins on the next bar
    stab(g, p, MAJ_STAB, 92, dur=3.0)
    g.n(p, C_S2, 1.8, 96, behind=2)
    g.b(p + 0.3, 2.0, 0.0, steps=8)        # wheel settles
    groove_bar(p, 72, swing=STS)
    bs.n(p, C_S2, 4.0, 88, behind=2)
    p += 4

    # ── THE SUN (16 bars): major 3rd, feel straightens ──────────────────────
    sc.mark(p, "The Sun")
    g.breathe(p,  16, 98, 120, 4)
    bs.breathe(p, 16, 80, 98,  4)
    dk.breathe(p, 16, 70, 84,  4)
    g2.breathe(p, 16, 50, 68,  4)
    for bar in range(16):
        vel = max(82, 96 - (bar // 4) * 4)
        groove_bar(p + bar * 4, 74, swing=STS, kick2=(bar % 4 == 1))
    guitar_groove(g, p, 16, MAJ_STAB, 86, swing=STS)
    sun_melody(g, p, 16, 80)          # melody line riding on top of stabs
    counter_guitar(g2, p, 16, MAJ_STAB, 60)
    bass_sun(bs, p, 16)
    p += 64

    # ── RETURN (8 bars): swing comes back ───────────────────────────────────
    sc.mark(p, "Return")
    g.breathe(p,  8, 52, 66, 4)
    bs.breathe(p, 8, 58, 72, 4)
    dk.breathe(p, 8, 56, 68, 4)
    for bar in range(8):
        groove_bar(p + bar * 4, 60, swing=SW)
    guitar_groove(g, p, 8, SUS_STAB, 68, swing=SW)
    bass_vamp(bs, p, 8)
    p += 32

    # ── DEPTH (16 bars): minor 3rd, heavy swing ─────────────────────────────
    sc.mark(p, "Depth")
    g.breathe(p,  16, 84, 108, 4)
    bs.breathe(p, 16, 72, 92,  4)
    dk.breathe(p, 16, 68, 82,  4)
    g.b(p, 0.0, -0.3, steps=8)
    g.b(p + 0.4, -0.3, 0.0, steps=6)
    for bar in range(16):
        groove_bar(p + bar * 4, 70, swing=HVY, kick2=(bar % 2 == 0))
    guitar_groove(g, p, 16, MIN_STAB, 84, swing=HVY)
    bass_depth(bs, p, 16)
    p += 64

    # ── NEITHER (8 bars): dissolve ────────────────────────────────────────
    sc.mark(p, "Neither")
    g.breathe(p, 8, 18, 42, 4)
    bs.breathe(p, 8, 22, 40, 4)
    dk.breathe(p, 8, 36, 52, 4)
    for bar in range(8):
        vel = max(32, 66 - bar * 8)
        # Drums thin: hats gone bar 5, kick only after bar 6
        groove_bar(p + bar * 4, vel, swing=SW,
                   hats=(bar < 5), kick2=False)
        if bar < 6:
            stab(g, p + bar * 4, SUS_STAB, max(28, vel - 4))
        if bar < 6:
            bass_vamp(bs, p + bar * 4, 1)
    g.n(p+32, C_S3, 10.0, 24, behind=2)
    g.n(p+32, G_S4,  9.0, 20, behind=4)
    g.cc(p+36, 12)

    return sc


# ── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    jobs = [
        ("ns3-hearth.mid", build_hearth),
        ("ns3-wire.mid",   build_wire),
        ("ns3-pocket.mid", build_pocket),
    ]
    for filename, builder in jobs:
        sc = builder()
        write_score(ROOT / filename, sc)


if __name__ == "__main__":
    main()
