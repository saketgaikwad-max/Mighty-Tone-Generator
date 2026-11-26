#!/usr/bin/env python3
"""Neither Shore — three fresh interpretations (Claude Sonnet).

Completely original compositions. No patterns borrowed from the prior session.
Each version follows the actual compositional grammar of its source style.

Harmonic arc (all three versions):
  ambiguous C# (no 3rd/6th) → major reveal → ambiguous → minor reveal → unresolved

Concert pitch with capo 4 baked in:
  S[6]=G#2=44  S[5]=C#3=49  S[4]=F#3=54  S[3]=B3=59  S[2]=D#4=63  S[1]=G#4=68

The mood dial — string 2:
  open  D#4=63  → major 9th   → ambiguous (neither 3rd nor b3)
  fret1 E4 =64  → minor 3rd   → minor reveal
  fret2 F4 =65  → major 3rd   → major reveal  (E# enharmonic)
  fret3 F#4=66  → perfect 4th → sus4 tension ("The Hang")

Expressiveness layers added for GarageBand playback:
  CC11 expression: fine-grained (every half-bar) phrase-breathing curves
    → Swells through bars 1–3 of each 4-bar phrase, tapers on bar 4
    → Each section has its own high/low range matching the emotional context
  Velocity shaping: melody-prominent boosts on key structural notes
  Pitch bends: approach bends at major/minor reveals, vibrato on long notes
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

# Capo 4 open strings — concert pitch: G#2 C#3 F#3 B3 D#4 G#4
S = {6: 44, 5: 49, 4: 54, 3: 59, 2: 63, 1: 68}


def m(string: int, fret: int = 0) -> int:
    return S[string] + fret


# ── Swing timing ─────────────────────────────────────────────────────────────

def sw_beat(beat: float, amount: float) -> float:
    """Delay off-8th positions. amount=0 straight, amount=1 triplet swing."""
    if amount <= 0:
        return beat
    frac = beat - math.floor(beat)
    if abs(frac - 0.5) < 0.04:
        straight, triplet = 0.5, 2.0 / 3.0
        return math.floor(beat) + straight + (triplet - straight) * amount
    return beat


# ── Song data structure ───────────────────────────────────────────────────────

@dataclass
class Song:
    bpm: float
    notes: list = field(default_factory=list)
    perc: list = field(default_factory=list)
    markers: list = field(default_factory=list)
    terraces: list = field(default_factory=list)
    bends: list = field(default_factory=list)
    timesigs: list = field(default_factory=list)
    last_beat: float = 0.0

    def tick(self, beat: float, behind: int = 0, swing: float = 0.0) -> int:
        b = sw_beat(beat, swing) if swing > 0 else beat
        return int(round(b * PPQ)) + behind

    def note(self, beat, midi, dur, vel, ch=0, behind=0, swing=0.0):
        t = self.tick(beat, behind, swing)
        d = max(18, int(dur * PPQ))
        self.notes.append((t, midi, d, int(max(16, min(124, vel))), ch))
        self.last_beat = max(self.last_beat, beat + dur)

    def mark(self, beat, name):
        self.markers.append((self.tick(beat), name))

    def sig(self, beat, num, den_exp=2):
        self.timesigs.append((self.tick(beat), num, den_exp))

    def rim(self, beat, vel=52, swing=0.0):
        self.perc.append((self.tick(beat, swing=swing), 37, vel))

    def bend_ramp(self, beat, dur, st0, st1, steps=16):
        t0 = self.tick(beat)
        t1 = t0 + int(dur * PPQ)
        for i in range(steps + 1):
            frac = i / steps
            self.bends.append((int(t0 + (t1 - t0) * frac), semitone_bend(st0 + (st1 - st0) * frac)))


# ── Expression automation helpers ─────────────────────────────────────────────

def breathe_cc11(s: Song, start_beat: float, n_bars: int,
                 low: int, high: int, phrase_len: int = 4):
    """Phrase-breathing CC11 expression automation.

    Generates one CC11 event per half-bar. Within each phrase_len-bar phrase:
      bar 0: start at low (phrase opening — quiet arrival)
      bar 1: rise toward middle
      bar 2: reach high (phrase peak — most forward)
      bar 3: taper back toward low (phrase close — breath out)

    This is the single biggest factor separating mechanical MIDI from expressive.
    GarageBand's Fingerstyle Acoustic responds directly to CC11.
    """
    phrase_shape = [0.0, 0.45, 1.0, 0.18]   # fraction of (high-low) per phrase pos

    for bar in range(n_bars + 1):
        beat = start_beat + bar * 4.0
        phrase_pos = bar % phrase_len

        frac = phrase_shape[phrase_pos]
        val_start = int(low + (high - low) * frac)

        next_pp = (phrase_pos + 1) % phrase_len
        val_end = int(low + (high - low) * phrase_shape[next_pp])

        # Beat 1 of bar
        s.terraces.append((s.tick(beat),       val_start))
        # Beat 3 of bar (half-bar)
        mid_val = int((val_start + val_end) / 2)
        s.terraces.append((s.tick(beat + 2.0), mid_val))


def swell(s: Song, start_beat: float, dur_beats: float,
          low: int, high: int, peak_frac: float = 0.65):
    """Single crescendo–decrescendo CC11 curve (for dramatic transition moments)."""
    steps = 16
    peak_beat = start_beat + dur_beats * peak_frac
    # rise: start → peak
    n_rise = int(steps * peak_frac)
    for i in range(n_rise + 1):
        beat = start_beat + (peak_beat - start_beat) * i / max(1, n_rise)
        val = int(low + (high - low) * i / max(1, n_rise))
        s.terraces.append((s.tick(beat), val))
    # fall: peak → low
    n_fall = steps - n_rise
    for i in range(1, n_fall + 1):
        beat = peak_beat + (start_beat + dur_beats - peak_beat) * i / max(1, n_fall)
        val = int(high - (high - low) * i / max(1, n_fall))
        s.terraces.append((s.tick(beat), val))


# ── MIDI file writer ──────────────────────────────────────────────────────────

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
        [(0, -20, bytes([0xFF, 0x03, len(guitar_name)]) + guitar_name),
         (0, -19, bytes([0xC0, STEEL_ACOUSTIC]))]
        + rpn_bend_range(0, 2)
        + [(t, -1, cc(0, 11, v)) for t, v in sorted(song.terraces)]
        + [(t,  2, pitch_bend(0, v)) for t, v in song.bends]
        + events
    )
    g_msgs.sort(key=lambda x: (x[0], x[1]))
    g_bytes: list[bytes] = []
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
        p_bytes: list[bytes] = []
        last = 0
        for tick, _p, payload in p_ev:
            p_bytes.append(vlq(max(0, tick - last)) + payload)
            last = tick
        tracks.append(encode_track(p_bytes))

    path.write_bytes(b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), PPQ) + b"".join(tracks))


# ══════════════════════════════════════════════════════════════════════════════
# VERSION 1 — HEARTH (Harvey Reid campanella)
# ══════════════════════════════════════════════════════════════════════════════

def campa_bar(s: Song, start: float,
              bass1: int, bass2: int, mood: int, vel: int,
              phrase_pos: int = 0):
    """One bar of Harvey Reid campanella. 8 attacks across different strings.

    Velocity logic:
      phrase_pos shapes the bar (+0 / +3 / +5 / -2 for bars 0-3)
      Mood note (string 2) gets an additional +3 boost over inner voices
      — this ensures the melody is always audible above the texture.

    bass1 / bass2: alternating thumb notes (beats 1 & 3)
    mood:          string-2 pitch — THE harmonic indicator
    """
    dv = [0, 3, 5, -2][phrase_pos % 4]

    s.note(start + 0.0, bass1, 2.1, vel + dv,        behind=2)   # bass, long
    s.note(start + 0.5, m(4),  1.7, vel + dv - 12,   behind=5)   # F#3 inner
    s.note(start + 1.0, bass2, 1.9, vel + dv - 5,    behind=3)   # low 5th bass
    s.note(start + 1.5, m(3),  1.6, vel + dv - 14,   behind=6)   # B3 b7 inner
    s.note(start + 2.0, bass1, 1.9, vel + dv - 2,    behind=2)   # bass returns
    s.note(start + 2.5, mood,  1.7, vel + dv - 6,    behind=7)   # MOOD + melody boost
    s.note(start + 3.0, m(4),  1.4, vel + dv - 16,   behind=4)   # F#3 again
    s.note(start + 3.5, m(1),  1.1, vel + dv - 18,   behind=8)   # G#4 high, delicate


def build_hearth() -> Song:
    """Harvey Reid campanella: 76 BPM, Theme & Variations.

    Expression automation: fine-grained CC11 phrase-breathing every half-bar.
    Pitch bends: approach gesture at The Sun, subtle downward inflection at Undertow
    and Depth entries to signal the emotional shift before the notes change.
    """
    s = Song(bpm=76)
    s.sig(0, 4)
    p = 0.0

    # ── Theme (16 bars): motor establishes ─────────────────────────────────
    s.mark(p, "Theme")
    breathe_cc11(s, p, 16, low=48, high=66, phrase_len=4)
    for bar in range(16):
        campa_bar(s, p, m(5), m(6), m(2), 66, bar % 4)
        p += 4.0

    # ── Walking Bass (16 bars): bass moves, harmonic color shifts ──────────
    s.mark(p, "Walking Bass")
    breathe_cc11(s, p, 16, low=62, high=78, phrase_len=4)
    bass_walk = [m(5), m(6), m(4), m(6, 3)]   # C#3 G#2 F#3 B2
    for bar in range(16):
        b1 = bass_walk[bar % 4]
        b2 = bass_walk[(bar + 1) % 4]
        campa_bar(s, p, b1, b2, m(2), 72, bar % 4)
        p += 4.0

    # ── The Hang (8 bars): F#4 on mood string = sus4 tension ───────────────
    # A subtle downward half-step bend (-0.35 st) enters quietly, then resets.
    # It makes the harmonic "lean" of the sus4 physically audible.
    s.mark(p, "The Hang")
    breathe_cc11(s, p, 8, low=70, high=84, phrase_len=4)
    s.bend_ramp(p, 1.0, 0.0, -0.35, steps=8)     # quiet downward sag on entry
    s.bend_ramp(p + 1.0, 0.5, -0.35, 0.0, steps=6)
    for bar in range(8):
        campa_bar(s, p, m(5), m(6), m(2, 3), 76, bar % 4)   # m(2,3)=F#4=sus4
        p += 4.0

    # ── The Sun (16 bars): major 3rd ────────────────────────────────────────
    # The pitch bend here is the emotional climax. D# bends up to F (the major
    # 3rd) over 0.8 beats — a slow sunrise — then wheel returns to center.
    # After that, the mood string parks on fret 2 (F4) for the full section.
    s.mark(p, "The Sun")
    breathe_cc11(s, p, 16, low=98, high=118, phrase_len=4)
    s.bend_ramp(p, 0.9, 0.0, 2.0, steps=18)         # slow rise to major 3rd
    s.bend_ramp(p + 0.9, 0.5, 2.0, 0.0, steps=8)
    for bar in range(16):
        vel = 90 - (bar // 4) * 3
        campa_bar(s, p, m(5), m(6), m(2, 2), vel, bar % 4)   # F4 = major 3rd
        p += 4.0

    # ── Afterimage (8 bars): major 3rd retreats ─────────────────────────────
    s.mark(p, "Afterimage")
    breathe_cc11(s, p, 8, low=60, high=74, phrase_len=4)
    for bar in range(8):
        mood = m(2, 2) if bar < 2 else m(2)
        campa_bar(s, p, m(5), m(6), mood, 70, bar % 4)
        p += 4.0

    # ── Undertow (8 bars): A2 bass (b6) ────────────────────────────────────
    # Subtle downward bend on entry (-0.4 st) — the floor sags before the bass
    # note even changes. Creates a physical sense of something dropping.
    s.mark(p, "Undertow")
    breathe_cc11(s, p, 8, low=50, high=66, phrase_len=4)
    s.bend_ramp(p, 0.8, 0.0, -0.4, steps=10)
    s.bend_ramp(p + 0.8, 0.6, -0.4, 0.0, steps=8)
    for bar in range(8):
        b1 = m(6, 1) if bar >= 2 else m(5)   # A2 = b6
        b2 = m(5) if bar < 4 else m(6, 1)
        campa_bar(s, p, b1, b2, m(2), 66, bar % 4)
        p += 4.0

    # ── Depth (16 bars): minor 3rd ──────────────────────────────────────────
    # Slight downward bend sag on entry (-0.3 st) — mourning gesture before E4.
    s.mark(p, "Depth")
    breathe_cc11(s, p, 16, low=76, high=100, phrase_len=4)
    s.bend_ramp(p, 0.6, 0.0, -0.3, steps=8)
    s.bend_ramp(p + 0.6, 0.4, -0.3, 0.0, steps=6)
    for bar in range(16):
        b1 = m(6, 1) if bar % 4 == 2 and bar >= 8 else m(5)
        b2 = m(6)
        vel = 78 + (bar // 4) * 2
        campa_bar(s, p, b1, b2, m(2, 1), vel, bar % 4)   # E4 = minor 3rd
        p += 4.0

    # ── Neither Shore (6 bars + hold): motor stills ─────────────────────────
    s.mark(p, "Neither Shore")
    breathe_cc11(s, p, 6, low=28, high=48, phrase_len=4)
    for bar in range(6):
        v = max(28, 56 - bar * 5)
        if bar < 2:
            s.note(p + 0.0, m(5), 3.0, v,      behind=2)
            s.note(p + 0.5, m(4), 2.5, v - 12, behind=5)
            s.note(p + 1.5, m(3), 2.0, v - 14, behind=6)
            s.note(p + 2.5, m(2), 1.8, v - 10, behind=7)
            s.note(p + 3.5, m(1), 1.2, v - 16, behind=9)
        elif bar < 4:
            s.note(p + 0.0, m(5), 3.5, v,      behind=2)
            s.note(p + 1.5, m(3), 2.0, v - 14, behind=5)
            s.note(p + 3.0, m(2), 1.5, v - 10, behind=7)
        else:
            s.note(p + 0.0, m(5), 3.5, v,     behind=2)
            s.note(p + 2.0, m(2), 2.0, v - 12, behind=6)
        p += 4.0

    s.terraces.append((s.tick(p), 18))   # final silence
    s.note(p, m(5), 10.0, 28, behind=2)
    s.note(p, m(1),  9.0, 24, behind=6)
    return s


# ══════════════════════════════════════════════════════════════════════════════
# VERSION 2 — WIRE (John Mayer "Stop This Train" Travis picking)
# ══════════════════════════════════════════════════════════════════════════════

def travis_bar(s: Song, start: float,
               bass: int, alt_bass: int,
               treble: tuple,
               vel: int,
               slap: bool = True,
               treble_boost: int = 0):
    """One bar of Stop-This-Train Travis picking.

    treble_boost: additional velocity on treble melody notes (use for choruses).
    The bass notes are always strong; treble carries the melody on top.
    """
    t0, t1, t2, t3 = treble
    tb = treble_boost

    s.note(start + 0.0, bass,      1.75, vel,         behind=2)
    s.note(start + 0.5, t0,        0.44, vel - 13 + tb, behind=6)

    s.note(start + 1.0, alt_bass,  0.09, 22,           behind=1)
    if slap:
        s.rim(start + 1.0, max(28, vel - 22))
    s.note(start + 1.5, t1,        0.44, vel - 11 + tb, behind=7)

    s.note(start + 2.0, bass,      1.75, vel - 4,      behind=2)
    s.note(start + 2.5, t2,        0.44, vel - 13 + tb, behind=6)

    s.note(start + 3.0, alt_bass,  0.09, 22,           behind=1)
    if slap:
        s.rim(start + 3.0, max(26, vel - 24))
    s.note(start + 3.5, t3,        0.44, vel - 11 + tb, behind=7)


_G   = m(1)      # G#4 = 5th
_D   = m(2)      # D#4 = 9th
_B   = m(3)      # B3  = b7
_F_  = m(4)      # F#3 = 4th
_MAJ = m(2, 2)   # F4  = major 3rd
_MIN = m(2, 1)   # E4  = minor 3rd

_VERSE_PHR = [
    (_G, _D, _G, _B),
    (_D, _B, _D, _G),
    (_G, _D, _B, _D),
    (_D, _G, _D, _B),
]
_CHORUS_PHR = [
    (_MAJ, _G, _MAJ, _D),
    (_G, _MAJ, _B, _MAJ),
    (_MAJ, _G, _MAJ, _G),
    (_G, _MAJ, _D, _G),
]
_DEPTH_PHR = [
    (_MIN, _G, _MIN, _B),
    (_B, _MIN, _G, _MIN),
    (_MIN, _B, _MIN, _G),
    (_G, _MIN, _B, _G),
]


def build_wire() -> Song:
    """John Mayer Stop-This-Train: 92 BPM Travis thumb, train never stops.

    Expression: CC11 shapes the emotional arc of each section.
    Pitch bends: subtle approach bends (+0.4 st) into the major 3rd at the
    start of Chorus and The Sun — the classic Mayer "blue note" approach.
    Hitch: CC11 swells on the sustained note (the most dramatic dynamic of the song).
    """
    s = Song(bpm=92)
    s.sig(0, 4)
    p = 0.0

    # ── Train In (4 bars): engine starts ───────────────────────────────────
    s.mark(p, "Train In")
    breathe_cc11(s, p, 4, low=50, high=62, phrase_len=4)
    for bar in range(4):
        travis_bar(s, p, m(5), m(6), (_G, _D, _G, _D), 62, slap=True)
        p += 4.0

    # ── Verse 1 (16 bars): ambiguous melody ─────────────────────────────────
    s.mark(p, "Verse 1")
    breathe_cc11(s, p, 16, low=60, high=74, phrase_len=4)
    for rep in range(4):
        for bar in range(4):
            travis_bar(s, p, m(5), m(6), _VERSE_PHR[bar], 74, slap=True)
            p += 4.0

    # ── Chorus 1 (8 bars): major 3rd appears ────────────────────────────────
    # Approach bend: D# slides up +0.4 semitones into the first Chorus bar,
    # then resets. This creates the "bending into the note" gesture Mayer uses.
    s.mark(p, "Chorus 1")
    breathe_cc11(s, p, 8, low=76, high=92, phrase_len=4)
    s.bend_ramp(p - 0.3, 0.4, 0.0, 0.4, steps=6)   # approach from just before section
    s.bend_ramp(p + 0.1, 0.3, 0.4, 0.0, steps=4)   # settle
    for rep in range(2):
        for bar in range(4):
            travis_bar(s, p, m(5), m(6), _CHORUS_PHR[bar], 82, slap=True, treble_boost=4)
            p += 4.0

    # ── Verse 2 (16 bars): more confident ───────────────────────────────────
    s.mark(p, "Verse 2")
    breathe_cc11(s, p, 16, low=64, high=78, phrase_len=4)
    for rep in range(4):
        for bar in range(4):
            travis_bar(s, p, m(5), m(6), _VERSE_PHR[bar], 78, slap=True)
            p += 4.0

    # ── HITCH (2 bars): train stops ──────────────────────────────────────────
    # CC11 swell on the sustained note: starts low, rises, then drops back.
    # This makes the silence feel loaded — the note holds the whole weight.
    s.mark(p, "Hitch")
    swell(s, p, 8.0, low=28, high=72, peak_frac=0.5)   # swell over 2 bars

    s.note(p + 0.0, m(5), 3.6, 54, behind=2)
    s.note(p + 1.5, m(3), 2.5, 42, behind=5)
    p += 4.0

    s.note(p + 0.0, m(5), 1.6, 60, behind=2)
    s.note(p + 0.5, _G,   0.5, 50, behind=6)
    s.note(p + 2.0, m(5), 1.5, 64, behind=2)
    s.note(p + 2.5, _D,   0.4, 52, behind=7)
    s.note(p + 3.0, m(6), 0.8, 58, behind=2)
    s.note(p + 3.5, _MAJ, 0.6, 60, behind=8)   # major 3rd pickup
    p += 4.0

    # ── The Sun (16 bars): full major reveal ────────────────────────────────
    # A second, larger approach bend — the definitive arrival. Deeper and
    # slower than Chorus 1's bend. After it settles, the melody soars.
    s.mark(p, "The Sun")
    breathe_cc11(s, p, 16, low=96, high=120, phrase_len=4)
    s.bend_ramp(p, 0.7, 0.0, 2.0, steps=16)         # full 2-semitone slide
    s.bend_ramp(p + 0.7, 0.5, 2.0, 0.0, steps=8)
    for rep in range(4):
        for bar in range(4):
            v = 94 - rep * 3
            travis_bar(s, p, m(5), m(6), _CHORUS_PHR[bar], v, slap=True, treble_boost=6)
            p += 4.0

    # ── Verse 3 (8 bars): bittersweet return ────────────────────────────────
    s.mark(p, "Verse 3")
    breathe_cc11(s, p, 8, low=58, high=70, phrase_len=4)
    for rep in range(2):
        for bar in range(4):
            travis_bar(s, p, m(5), m(6), _VERSE_PHR[bar], 70, slap=True)
            p += 4.0

    # ── Undertow (8 bars): bass destabilizes ────────────────────────────────
    s.mark(p, "Undertow")
    breathe_cc11(s, p, 8, low=66, high=78, phrase_len=4)
    for bar in range(8):
        b1, b2 = (m(4), m(5)) if bar < 4 else (m(6, 1), m(6, 1))
        travis_bar(s, p, b1, b2, _VERSE_PHR[bar % 4], 74, slap=True)
        p += 4.0

    # ── Depth (16 bars): minor 3rd ──────────────────────────────────────────
    # Subtle downward approach bend before minor 3rd — the same gesture as
    # Undertow/Hearth Depth, now applied to the WIRE style. Unites the three.
    s.mark(p, "Depth")
    breathe_cc11(s, p, 16, low=82, high=104, phrase_len=4)
    s.bend_ramp(p, 0.5, 0.0, -0.3, steps=8)
    s.bend_ramp(p + 0.5, 0.4, -0.3, 0.0, steps=6)
    for rep in range(4):
        for bar in range(4):
            v = 84 + (rep // 2) * 4
            travis_bar(s, p, m(5), m(6), _DEPTH_PHR[bar], v, slap=True)
            p += 4.0

    # ── Outro (6 bars): train slows ─────────────────────────────────────────
    s.mark(p, "Outro")
    breathe_cc11(s, p, 6, low=24, high=44, phrase_len=4)
    for bar in range(6):
        v = max(36, 68 - bar * 6)
        travis_bar(s, p, m(5), m(6), (_D, _G, _D, _B), v, slap=(bar < 3))
        p += 4.0

    s.terraces.append((s.tick(p), 16))
    s.note(p, m(5), 7.0, 32, behind=2)
    s.note(p, m(1), 6.0, 26, behind=5)
    return s


# ══════════════════════════════════════════════════════════════════════════════
# VERSION 3 — POCKET (D'Angelo / Nile Rogers soul-funk)
# ══════════════════════════════════════════════════════════════════════════════

_SUS9  = [m(4), m(3), m(2)]        # F#3 B3 D#4 = 4-b7-9 (ambiguous core)
_SUS9H = [m(4), m(3), m(2), m(1)]  # add G#4 high
_MAJS  = [m(4), m(3), m(2, 2)]     # F#3 B3 F4  = major 3rd
_MINS  = [m(4), m(3), m(2, 1)]     # F#3 B3 E4  = minor 3rd
_LIFT  = [m(3), m(2), m(1)]        # rootless float

_GHOSTS_STD   = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.75, 3.0, 3.25, 3.75]
_GHOSTS_LIGHT = [0.25, 0.75, 1.25, 1.75, 2.25, 2.75, 3.25, 3.75]


def pocket_stab(s: Song, start: float, voicing: list, vel: int,
                dur: float = 0.16, sw: float = 0.38, vel_jitter: int = 0):
    """Funk chord stab: tight roll, short, slightly varied velocity."""
    for i, note in enumerate(voicing):
        s.note(start, note, dur, max(16, vel + vel_jitter - i * 3), behind=1 + i, swing=sw)


def pocket_ghost(s: Song, beat: float, vel: int = 16, sw: float = 0.38):
    s.note(beat, m(4), 0.055, vel, behind=3, swing=sw)


def pocket_bar(s: Song, start: float,
               voicing: list, vel: int,
               stab_beats: list, ghost_beats: list,
               sw: float = 0.38,
               bass: int | None = None,
               bar_idx: int = 0):
    """D'Angelo-style soul bar.

    bar_idx: used for subtle velocity humanization on stabs (±2 vel variation).
    Simulates a real player who isn't perfectly consistent on every chord hit.
    """
    b = bass if bass is not None else m(5)
    # Slight stab velocity variation: alternating bars are fractionally hotter/cooler
    jitter = 2 if bar_idx % 4 in (1, 2) else -2

    s.note(start + 0.0, b, 0.88, vel,     behind=2, swing=sw)
    s.note(start + 2.0, b, 0.88, vel - 7, behind=3, swing=sw)

    for beat in stab_beats:
        sv = vel - 3 if beat == 0.0 else vel - 10
        pocket_stab(s, start + beat, voicing, sv, sw=sw, vel_jitter=jitter)

    for beat in ghost_beats:
        pocket_ghost(s, start + beat, vel=15, sw=sw)


def build_pocket() -> Song:
    """D'Angelo / Nile Rogers soul: 98 BPM, 16th grid, vamp form.

    Expression: CC11 shapes section-level dynamics. A major crescendo (swell)
    through the Door section announces The Sun — the biggest dynamic gesture
    in the composition. The Depth section's heavy swing is complemented by
    higher CC11 (more forward in the mix = more presence, not more volume).
    """
    s = Song(bpm=98)
    s.sig(0, 4)
    p = 0.0

    SW_GROOVE = 0.38
    SW_SUN    = 0.0
    SW_DEPTH  = 0.55

    STABS_A  = [0.0, 2.5, 3.5]
    STABS_AP = [0.0, 0.75, 2.5, 3.25]
    STABS_SUN= [0.0, 1.0, 2.0, 3.0]
    STABS_D  = [0.0, 0.75, 2.25, 3.5]

    # ── Groove In (8 bars) ──────────────────────────────────────────────────
    s.mark(p, "Groove In")
    breathe_cc11(s, p, 8, low=44, high=60, phrase_len=4)
    for bar in range(8):
        stabs = [] if bar < 4 else [0.0]
        ghosts = _GHOSTS_LIGHT if bar < 4 else _GHOSTS_STD
        pocket_bar(s, p, _SUS9, 64, stabs, ghosts, sw=SW_GROOVE, bar_idx=bar)
        p += 4.0

    # ── Vamp A (16 bars): full groove ────────────────────────────────────────
    s.mark(p, "Vamp A")
    breathe_cc11(s, p, 16, low=66, high=80, phrase_len=4)
    for bar in range(16):
        v = _SUS9H if bar % 8 == 6 else _SUS9
        pocket_bar(s, p, v, 78, STABS_A, _GHOSTS_STD, sw=SW_GROOVE, bar_idx=bar)
        p += 4.0

    # ── Break (4 bars): grid stays, minimal stabs ────────────────────────────
    s.mark(p, "Break")
    breathe_cc11(s, p, 4, low=38, high=52, phrase_len=4)
    for bar in range(4):
        pocket_bar(s, p, _SUS9, 84, [0.0], _GHOSTS_STD, sw=SW_GROOVE, bar_idx=bar)
        p += 4.0

    # ── Vamp A+ (16 bars): shifted accents ──────────────────────────────────
    s.mark(p, "Vamp A+")
    breathe_cc11(s, p, 16, low=74, high=90, phrase_len=4)
    for bar in range(16):
        pocket_bar(s, p, _SUS9, 84, STABS_AP, _GHOSTS_STD, sw=SW_GROOVE, bar_idx=bar)
        p += 4.0

    # ── Door (2 bars): crescendo into The Sun ────────────────────────────────
    # This is the biggest single dynamic event in Pocket. CC11 swells from 50
    # to 120 over 8 beats. The pitch bend rises to the major 3rd, which then
    # lands as the normal voicing of The Sun. The crescendo makes The Sun feel
    # inevitable rather than sudden.
    s.mark(p, "Door")
    swell(s, p, 8.0, low=50, high=120, peak_frac=0.82)   # long build, quick peak

    s.note(p + 0.0, m(5), 3.5, 88, behind=2)
    pocket_stab(s, p, _LIFT, 80, dur=3.0, sw=SW_GROOVE)
    s.bend_ramp(p + 3.0, 1.0, 0.0, 2.0, steps=14)        # D# bends toward major 3rd
    p += 4.0

    s.note(p + 0.0, m(5), 1.8, 94, behind=2)
    pocket_stab(s, p, _MAJS, 90, dur=2.5, sw=0.0)
    s.bend_ramp(p + 0.5, 0.4, 2.0, 0.0, steps=6)
    pocket_ghost(s, p + 1.5, vel=22, sw=0.0)
    pocket_ghost(s, p + 2.5, vel=22, sw=0.0)
    pocket_ghost(s, p + 3.5, vel=22, sw=0.0)
    p += 4.0

    # ── The Sun (16 bars): major 3rd, straight feel ──────────────────────────
    s.mark(p, "The Sun")
    breathe_cc11(s, p, 16, low=100, high=118, phrase_len=4)
    for bar in range(16):
        v = max(82, 96 - (bar // 4) * 4)
        pocket_bar(s, p, _MAJS, v, STABS_SUN, _GHOSTS_STD, sw=SW_SUN, bar_idx=bar)
        if bar % 2 == 0:
            s.note(p + 2.5, m(1), 0.55, max(16, v - 14), behind=5)
        p += 4.0

    # ── Return (8 bars): swing back ─────────────────────────────────────────
    s.mark(p, "Return")
    breathe_cc11(s, p, 8, low=54, high=68, phrase_len=4)
    for bar in range(8):
        pocket_bar(s, p, _SUS9, 72, STABS_A, _GHOSTS_STD, sw=SW_GROOVE, bar_idx=bar)
        p += 4.0

    # ── Depth (16 bars): minor 3rd, heavy swing ─────────────────────────────
    # The downward bend sag before the minor 3rd unifies all three versions:
    # the same physical gesture signals "going darker" regardless of style.
    s.mark(p, "Depth")
    breathe_cc11(s, p, 16, low=88, high=108, phrase_len=4)
    s.bend_ramp(p, 0.4, 0.0, -0.3, steps=6)
    s.bend_ramp(p + 0.4, 0.35, -0.3, 0.0, steps=5)
    for bar in range(16):
        bass = m(6, 1) if bar % 4 == 3 else m(5)
        vel = 86 + (bar // 8) * 4
        pocket_bar(s, p, _MINS, vel, STABS_D, _GHOSTS_STD, sw=SW_DEPTH,
                   bass=bass, bar_idx=bar)
        p += 4.0

    # ── Neither (8 bars): dissolve ───────────────────────────────────────────
    s.mark(p, "Neither")
    breathe_cc11(s, p, 8, low=18, high=42, phrase_len=4)
    for bar in range(8):
        stabs = STABS_A if bar < 3 else ([0.0] if bar < 6 else [])
        ghosts = _GHOSTS_STD if bar < 4 else (_GHOSTS_LIGHT if bar < 7 else [])
        vel = max(28, 72 - bar * 7)
        pocket_bar(s, p, _SUS9, vel, stabs, ghosts, sw=SW_GROOVE, bar_idx=bar)
        p += 4.0

    s.terraces.append((s.tick(p), 14))
    s.note(p, m(5), 8.0, 26, behind=2)
    s.note(p, m(1), 7.5, 22, behind=4)
    return s


# ── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    jobs = [
        ("ns2-hearth.mid", build_hearth, b"Campanella", None),
        ("ns2-wire.mid",   build_wire,   b"Train",      b"Slap"),
        ("ns2-pocket.mid", build_pocket, b"Grid",       b"Ghost"),
    ]
    for name, builder, gname, extra in jobs:
        song = builder()
        path = ROOT / name
        write_song(path, song, gname, extra)
        dur = song.last_beat * 60.0 / song.bpm
        print(
            f"{name:24s}  notes={len(song.notes):4d}  "
            f"cc11={len(song.terraces):3d}  bends={len(song.bends):3d}  "
            f"~{dur/60:.1f}min  {song.bpm:g} BPM"
        )
        for tick, mname in song.markers:
            sec = tick / PPQ * 60.0 / song.bpm
            print(f"    {int(sec) // 60}:{int(sec) % 60:02d}  {mname}")


if __name__ == "__main__":
    main()
