#!/usr/bin/env python3
"""
Virtuosic Pro Guitarist Variation — Hamsadhwani Fingerpicking Intro
16 bars · 6/8 · 140 BPM

Tuning (low→high): D-A-D-F#-C#-E
MusicXML strings: 1=E4(highest), 6=D2(lowest)
Raga: Hamsadhwani — D(Sa) E(Ri) F#(Ga) A(Pa) C#(Ni)

Style reference: Tommy Emmanuel / Antoine Dufour / Andy McKee fingerstyle density.
Dense 16th-note patterns, double hammer-on/pull-off cascades, fast scale runs
spanning frets 0-12, high positions, octave doublings, aggressive dynamic arc.

Each tuple: (pitch, string, fret, duration, flags_dict)
  duration: '16'=1, '8'=2, 'q'=4, 'q.'=6, 'h.'=12  (units in 16th notes)
  flags: {} | {'chord':True} | {'grace':True} | {'hammer':True}
         | {'pulloff':True} | {'slide':True} | {'dynamic':'ff'} | combos
  Chord/grace notes don't count toward bar total of 12 units.

Voicing progression (S6-S5-S4-S3-S2-S1 frets):
  Bars 1-2:   Home          (0-0-0-0-0-0)   D-A-D-F#-C#-E
  Bars 3-4:   Ri-Ga cluster (0-0-2-3-3-2)   D-A-E-A-E-F#
  Bars 5-6:   Ga-Ni found.  (4-4-0-3-0-0)   F#-C#-D-A-C#-E
  Bars 7-8:   High Pa spread(2-0-0-7-0-5)   E-A-D-A-C#-A   *** CLIMAX ***
  Bars 9-10:  Ni-Sa close   (0-0-0-0-0-0)+  D-A-D-F#-C#-D
  Bars 11-12: Walking Ri    (2-0-2-3-3-0)   E-A-E-A-E-E
  Bars 13-14: Pa return     (0-0-0-3-0-0)   D-A-D-A-C#-E
  Bars 15-16: Home          (0-0-0-0-0-0)   D-A-D-F#-C#-E

Dynamic arc: mp → mf → f → ff (bars 7-8) → f → mf → mp
"""

# ── Reference tables ────────────────────────────────────────────────────

FRET_MAP = {
    (1, 0): 'E4',  (1, 2): 'F#4', (1, 5): 'A4',  (1, 9): 'C#5', (1, 10): 'D5',
    (2, 0): 'C#4', (2, 1): 'D4',  (2, 3): 'E4',  (2, 5): 'F#4', (2, 8): 'A4',
    (3, 0): 'F#3', (3, 3): 'A3',  (3, 7): 'C#4', (3, 8): 'D4',  (3, 10): 'E4',
    (3, 12): 'F#4',
    (4, 0): 'D3',  (4, 2): 'E3',  (4, 4): 'F#3', (4, 7): 'A3',  (4, 11): 'C#4',
    (4, 12): 'D4',
    (5, 0): 'A2',  (5, 4): 'C#3', (5, 5): 'D3',  (5, 7): 'E3',  (5, 9): 'F#3',
    (5, 12): 'A3',
    (6, 0): 'D2',  (6, 2): 'E2',  (6, 4): 'F#2', (6, 7): 'A2',  (6, 11): 'C#3',
    (6, 12): 'D3',
}

HAMSADHWANI_NOTES = {'D', 'E', 'F#', 'A', 'C#'}

DUR_UNITS = {'16': 1, '8': 2, 'q': 4, 'q.': 6, 'h.': 12}

BAR_DESCRIPTIONS = [
    "Home — mp, cascading open strings + double hammer on s3",
    "Home — slide-up then pull-back ornament on s3",
    "Ri-Ga cluster — mf, building energy + pull-off s4",
    "Ri-Ga — ALL 16th (12 notes), pull-off s1 + hammer s3",
    "Ga-Ni foundation — triple legato cascade s3 (H-H-P)",
    "Ga-Ni — f, ALL 16th (12 notes), quad legato s3 (H-H-P-P)",
    "High Pa — ff, ASCENDING TAAN s4→s3→s1 frets 0→12",
    "High Pa — DESCENDING TAAN D5→D2, 3+ octave waterfall",
    "Ni-Sa close — f, double hammer cascades s5+s3, taan cont.",
    "Ni-Sa close — mf, settling, ornamental H-P pairs",
    "Walking Ri — walking bass with pull-off on s3",
    "Walking Ri — ALL 16th (12 notes), slide s4 + double pull-offs",
    "Pa return — mp, gentle cascade with pull-off",
    "Pa return — ornamental hammer-pulloff pairs s4+s3",
    "Home return — slide-pulloff ornament chain on s3",
    "Home FINAL — grace cascade → arpeggio → full chord ring",
]

# ── 16 bars of virtuosic Hamsadhwani fingerpicking ─────────────────────

PRO_BARS = [

    # ╔══ BAR 1: Home (D-A-D-F#-C#-E) ══════════════════════════════════╗
    # ║ mp · Bass + chord → treble cascade → double hammer s3           ║
    # ║ 10 counting notes + 1 chord = 11 elements                       ║
    # ║ Duration: 2+1+1+1+1+1+1+1+1+2 = 12                             ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('D2',  6, 0,  '8',  {'dynamic': 'mp'}),     # bass foundation
        ('D3',  4, 0,  '8',  {'chord': True}),        # octave chord
        ('E4',  1, 0,  '16', {}),                      # treble cascade begins
        ('C#4', 2, 0,  '16', {}),                      #   Ni
        ('F#3', 3, 0,  '16', {}),                      #   Ga — hammer approach
        ('A3',  3, 3,  '16', {'hammer': True}),        # H: s3 f0→f3 (Ga→Pa)
        ('C#4', 3, 7,  '16', {'hammer': True}),        # H: s3 f3→f7 (Pa→Ni)
        ('E4',  1, 0,  '16', {}),                      # treble return
        ('D3',  4, 0,  '16', {}),                      # bass walk
        ('A2',  5, 0,  '16', {}),                      #   Pa bass
        ('D2',  6, 0,  '8',  {}),                      # low D anchor
    ],

    # ╔══ BAR 2: Home continued ═════════════════════════════════════════╗
    # ║ Slide up s3 then pull back — open string alternation             ║
    # ║ 10 counting + 1 chord = 11 elements                             ║
    # ║ Duration: 2+1+1+1+1+1+1+1+1+2 = 12                             ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('A2',  5, 0,  '8',  {}),                      # bass pedal
        ('F#3', 4, 4,  '8',  {'chord': True}),         # Ga chord tone
        ('E4',  1, 0,  '16', {}),                      # treble
        ('C#4', 2, 0,  '16', {}),                      #   Ni
        ('A3',  3, 3,  '16', {}),                      # s3 position at Pa
        ('C#4', 3, 7,  '16', {'slide': True}),         # S: s3 f3→f7 (slide to Ni)
        ('A3',  3, 3,  '16', {'pulloff': True}),       # P: s3 f7→f3 (pull back)
        ('E4',  1, 0,  '16', {}),                      # treble flash
        ('D3',  4, 0,  '16', {}),                      # inner bass
        ('A2',  5, 0,  '16', {}),                      #   Pa
        ('D2',  6, 0,  '8',  {}),                      # low anchor
    ],

    # ╔══ BAR 3: Ri-Ga cluster (D2-A2-E3-A3-E4-F#4) ══════════════════╗
    # ║ mf · Building energy — pull-off ornament on s4                   ║
    # ║ 10 counting + 1 chord = 11 elements                             ║
    # ║ Duration: 2+1+1+1+1+1+1+1+1+2 = 12                             ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('D2',  6, 0,  '8',  {'dynamic': 'mf'}),      # bass
        ('E3',  4, 2,  '8',  {'chord': True}),         # Ri chord
        ('F#4', 1, 2,  '16', {}),                      # high Ga
        ('E4',  2, 3,  '16', {}),                      #   Ri upper
        ('A3',  3, 3,  '16', {}),                      #   Pa mid
        ('E3',  4, 2,  '16', {}),                      # s4 Ri approach
        ('D3',  4, 0,  '16', {'pulloff': True}),       # P: s4 f2→f0 (Ri→Sa)
        ('A2',  5, 0,  '16', {}),                      # Pa bass
        ('F#4', 1, 2,  '16', {}),                      # high Ga return
        ('E4',  2, 3,  '16', {}),                      #   Ri
        ('A3',  3, 3,  '8',  {}),                      # Pa settle
    ],

    # ╔══ BAR 4: Ri-Ga — ALL 16th ═════════════════════════════════════╗
    # ║ 12 sixteenth notes · pull-off on s1 + hammer on s3              ║
    # ║ Duration: 16×12 = 12                                            ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('D2',  6, 0,  '16', {}),                      # bass launch
        ('E3',  4, 2,  '16', {}),                      #   Ri
        ('A3',  3, 3,  '16', {}),                      #   Pa
        ('E4',  2, 3,  '16', {}),                      #   Ri upper
        ('F#4', 1, 2,  '16', {}),                      # top — Ga
        ('E4',  1, 0,  '16', {'pulloff': True}),       # P: s1 f2→f0 (Ga→Ri)
        ('A2',  5, 0,  '16', {}),                      # bass return
        ('E3',  4, 2,  '16', {}),                      #   Ri
        ('F#3', 3, 0,  '16', {}),                      # Ga — hammer approach
        ('A3',  3, 3,  '16', {'hammer': True}),        # H: s3 f0→f3 (Ga→Pa)
        ('E4',  2, 3,  '16', {}),                      # Ri upper
        ('F#4', 1, 2,  '16', {}),                      # Ga top — bar peaks high
    ],

    # ╔══ BAR 5: Ga-Ni foundation (F#2-C#3-D3-A3-C#4-E4) ═════════════╗
    # ║ Triple legato on s3: A3→C#4→D4 hammer cascade, pull back        ║
    # ║ 10 counting + 1 chord = 11 elements                             ║
    # ║ Duration: 2+1+1+1+1+1+1+1+1+2 = 12                             ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('F#2', 6, 4,  '8',  {}),                      # Ga bass
        ('C#3', 5, 4,  '8',  {'chord': True}),         # Ni chord
        ('E4',  1, 0,  '16', {}),                      # Ri treble
        ('C#4', 2, 0,  '16', {}),                      #   Ni
        ('A3',  3, 3,  '16', {}),                      # Pa — cascade start
        ('C#4', 3, 7,  '16', {'hammer': True}),        # H: s3 f3→f7 (Pa→Ni)
        ('D4',  3, 8,  '16', {'hammer': True}),        # H: s3 f7→f8 (Ni→Sa!)
        ('C#4', 3, 7,  '16', {'pulloff': True}),       # P: s3 f8→f7 (back to Ni)
        ('D3',  4, 0,  '16', {}),                      # Sa inner
        ('C#3', 5, 4,  '16', {}),                      # Ni bass echo
        ('F#2', 6, 4,  '8',  {}),                      # Ga bass anchor
    ],

    # ╔══ BAR 6: Ga-Ni — ALL 16th ════════════════════════════════════╗
    # ║ f · QUAD legato cascade s3: F#3→A3→C#4→A3→F#3 + treble flashes ║
    # ║ Duration: 16×12 = 12                                            ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('C#3', 5, 4,  '16', {'dynamic': 'f'}),       # Ni bass pedal
        ('D3',  4, 0,  '16', {}),                      # Sa inner
        ('F#3', 3, 0,  '16', {}),                      # Ga — quad cascade start
        ('A3',  3, 3,  '16', {'hammer': True}),        # H: s3 f0→f3 (Ga→Pa)
        ('C#4', 3, 7,  '16', {'hammer': True}),        # H: s3 f3→f7 (Pa→Ni) PEAK
        ('A3',  3, 3,  '16', {'pulloff': True}),       # P: s3 f7→f3 (Ni→Pa)
        ('F#3', 3, 0,  '16', {'pulloff': True}),       # P: s3 f3→f0 (Pa→Ga) BOTTOM
        ('E4',  1, 0,  '16', {}),                      # treble flash — Ri
        ('C#4', 2, 0,  '16', {}),                      #   Ni
        ('F#2', 6, 4,  '16', {}),                      # Ga bass pedal
        ('D3',  4, 0,  '16', {}),                      # Sa inner
        ('E4',  1, 0,  '16', {}),                      # Ri top — bar ends bright
    ],

    # ╔══ BAR 7: High Pa spread — ff, ASCENDING TAAN ══════════════════╗
    # ║ Full Hamsadhwani ascent across 3 strings, frets 0→12:           ║
    # ║   s4: D3→E3→F#3→A3  ·  s3: C#4→D4→E4→F#4  ·  s1: A4→C#5     ║
    # ║ 9 hammer-ons in the run — extreme legato velocity               ║
    # ║ Duration: 16×12 = 12                                            ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('E2',  6, 2,  '16', {'dynamic': 'ff'}),      # bass launch — Ri
        ('A2',  5, 0,  '16', {}),                      # Pa bass approach
        ('D3',  4, 0,  '16', {}),                      # ── TAAN START ──
        ('E3',  4, 2,  '16', {'hammer': True}),        # H: s4 f0→f2 (Sa→Ri)
        ('F#3', 4, 4,  '16', {'hammer': True}),        # H: s4 f2→f4 (Ri→Ga)
        ('A3',  4, 7,  '16', {'hammer': True}),        # H: s4 f4→f7 (Ga→Pa)
        ('C#4', 3, 7,  '16', {}),                      # cross to s3 — Ni
        ('D4',  3, 8,  '16', {'hammer': True}),        # H: s3 f7→f8 (Ni→Sa)
        ('E4',  3, 10, '16', {'hammer': True}),        # H: s3 f8→f10 (Sa→Ri)
        ('F#4', 3, 12, '16', {'hammer': True}),        # H: s3 f10→f12 (Ri→Ga)
        ('A4',  1, 5,  '16', {}),                      # cross to s1 — Pa high
        ('C#5', 1, 9,  '16', {'hammer': True}),        # H: s1 f5→f9 (Pa→Ni) PEAK!
    ],

    # ╔══ BAR 8: High Pa — DESCENDING TAAN ═══════════════════════════╗
    # ║ Waterfall from D5 down to D2 — 3+ octave cascade               ║
    # ║   s1: D5→C#5→A4→F#4→E4  ·  s2/s3: C#4→A3→F#3                 ║
    # ║   s4→s5→s6: D3→A2→E2→D2                                       ║
    # ║ Duration: 16×12 = 12                                            ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('D5',  1, 10, '16', {}),                      # ── PEAK NOTE ──
        ('C#5', 1, 9,  '16', {'pulloff': True}),       # P: s1 f10→f9 (Sa→Ni)
        ('A4',  1, 5,  '16', {'pulloff': True}),       # P: s1 f9→f5  (Ni→Pa)
        ('F#4', 1, 2,  '16', {'pulloff': True}),       # P: s1 f5→f2  (Pa→Ga)
        ('E4',  1, 0,  '16', {'pulloff': True}),       # P: s1 f2→f0  (Ga→Ri)
        ('C#4', 2, 0,  '16', {}),                      # cross to s2 — Ni
        ('A3',  3, 3,  '16', {}),                      # cross to s3 — Pa
        ('F#3', 3, 0,  '16', {'pulloff': True}),       # P: s3 f3→f0 (Pa→Ga)
        ('D3',  4, 0,  '16', {}),                      # Sa bass descent
        ('A2',  5, 0,  '16', {}),                      #   Pa
        ('E2',  6, 2,  '16', {}),                      #   Ri — near bottom
        ('D2',  6, 0,  '16', {'pulloff': True}),       # P: s6 f2→f0 (Ri→Sa) GROUND
    ],

    # ╔══ BAR 9: Ni-Sa close — taan continuation ═════════════════════╗
    # ║ f · Double ascending hammer cascades on s5 + s3                 ║
    # ║   s5: A2→C#3→D3  ·  s3: F#3→A3→C#4  ·  s2: D4→C#4 pull-off  ║
    # ║ Duration: 16×12 = 12                                            ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('D2',  6, 0,  '16', {'dynamic': 'f'}),       # bass anchor
        ('A2',  5, 0,  '16', {}),                      # s5 cascade start — Pa
        ('C#3', 5, 4,  '16', {'hammer': True}),        # H: s5 f0→f4 (Pa→Ni)
        ('D3',  5, 5,  '16', {'hammer': True}),        # H: s5 f4→f5 (Ni→Sa)
        ('F#3', 3, 0,  '16', {}),                      # s3 cascade start — Ga
        ('A3',  3, 3,  '16', {'hammer': True}),        # H: s3 f0→f3 (Ga→Pa)
        ('C#4', 3, 7,  '16', {'hammer': True}),        # H: s3 f3→f7 (Pa→Ni)
        ('D4',  2, 1,  '16', {}),                      # Sa peak of phrase
        ('C#4', 2, 0,  '16', {'pulloff': True}),       # P: s2 f1→f0 (Sa→Ni)
        ('A3',  3, 3,  '16', {}),                      # Pa — descent begins
        ('D3',  4, 0,  '16', {}),                      # Sa inner
        ('D2',  6, 0,  '16', {}),                      # low Sa anchor
    ],

    # ╔══ BAR 10: Ni-Sa close — winding down ═════════════════════════╗
    # ║ mf · Ornamental hammer-pulloff pairs, settling energy           ║
    # ║ 10 counting + 1 chord = 11 elements                             ║
    # ║ Duration: 2+1+1+1+1+1+1+1+1+2 = 12                             ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('A2',  5, 0,  '8',  {'dynamic': 'mf'}),      # bass settle
        ('D3',  4, 0,  '8',  {'chord': True}),         # Sa chord
        ('C#4', 2, 0,  '16', {}),                      # Ni
        ('D4',  2, 1,  '16', {'hammer': True}),        # H: s2 f0→f1 (Ni→Sa)
        ('C#4', 2, 0,  '16', {'pulloff': True}),       # P: s2 f1→f0 (Sa→Ni)
        ('F#3', 3, 0,  '16', {}),                      # Ga
        ('A3',  3, 3,  '16', {'hammer': True}),        # H: s3 f0→f3 (Ga→Pa)
        ('D3',  4, 0,  '16', {}),                      # Sa inner
        ('A2',  5, 0,  '16', {}),                      # Pa bass
        ('C#3', 5, 4,  '16', {'hammer': True}),        # H: s5 f0→f4 (Pa→Ni)
        ('D2',  6, 0,  '8',  {}),                      # low Sa
    ],

    # ╔══ BAR 11: Walking Ri (E-A-E-A-E-E) ═══════════════════════════╗
    # ║ Walking bass motion with pull-off ornament on s3                ║
    # ║ 10 counting + 1 chord = 11 elements                             ║
    # ║ Duration: 2+1+1+1+1+1+1+1+1+2 = 12                             ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('E2',  6, 2,  '8',  {}),                      # Ri walking bass
        ('E3',  4, 2,  '8',  {'chord': True}),         # Ri octave chord
        ('E4',  1, 0,  '16', {}),                      # Ri high
        ('E4',  2, 3,  '16', {}),                      # Ri unison alt string
        ('A3',  3, 3,  '16', {}),                      # Pa — pull-off approach
        ('F#3', 3, 0,  '16', {'pulloff': True}),       # P: s3 f3→f0 (Pa→Ga)
        ('E3',  4, 2,  '16', {}),                      # Ri inner
        ('A2',  5, 0,  '16', {}),                      # Pa bass
        ('E4',  1, 0,  '16', {}),                      # Ri high repeat
        ('A3',  3, 3,  '16', {}),                      # Pa
        ('E2',  6, 2,  '8',  {}),                      # Ri bass anchor
    ],

    # ╔══ BAR 12: Walking Ri — ALL 16th ═══════════════════════════════╗
    # ║ 12 notes · hammer + slide on s4, double pull-off endings        ║
    # ║ Duration: 16×12 = 12                                            ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('A2',  5, 0,  '16', {}),                      # Pa bass
        ('E3',  4, 2,  '16', {}),                      # Ri — legato start
        ('F#3', 4, 4,  '16', {'hammer': True}),        # H: s4 f2→f4 (Ri→Ga)
        ('A3',  4, 7,  '16', {'slide': True}),         # S: s4 f4→f7 (Ga→Pa slide)
        ('E4',  2, 3,  '16', {}),                      # Ri treble
        ('E4',  1, 0,  '16', {}),                      # Ri alt string
        ('A3',  3, 3,  '16', {}),                      # Pa mid
        ('E3',  4, 2,  '16', {}),                      # Ri — pull approach
        ('D3',  4, 0,  '16', {'pulloff': True}),       # P: s4 f2→f0 (Ri→Sa)
        ('A2',  5, 0,  '16', {}),                      # Pa bass
        ('E2',  6, 2,  '16', {}),                      # Ri — pull approach
        ('D2',  6, 0,  '16', {'pulloff': True}),       # P: s6 f2→f0 (Ri→Sa)
    ],

    # ╔══ BAR 13: Pa return (D-A-D-A-C#-E) ═══════════════════════════╗
    # ║ mp · Gentle return, pull-off on s3                              ║
    # ║ 10 counting + 1 chord = 11 elements                             ║
    # ║ Duration: 2+1+1+1+1+1+1+1+1+2 = 12                             ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('D2',  6, 0,  '8',  {'dynamic': 'mp'}),      # Sa bass
        ('A2',  5, 0,  '8',  {'chord': True}),         # Pa chord
        ('E4',  1, 0,  '16', {}),                      # Ri treble
        ('C#4', 2, 0,  '16', {}),                      #   Ni
        ('A3',  3, 3,  '16', {}),                      # Pa — pull approach
        ('F#3', 3, 0,  '16', {'pulloff': True}),       # P: s3 f3→f0 (Pa→Ga)
        ('D3',  4, 0,  '16', {}),                      # Sa
        ('A2',  5, 0,  '16', {}),                      # Pa bass
        ('C#4', 2, 0,  '16', {}),                      # Ni
        ('E4',  1, 0,  '16', {}),                      # Ri
        ('A3',  3, 3,  '8',  {}),                      # Pa settle
    ],

    # ╔══ BAR 14: Pa return continued ═════════════════════════════════╗
    # ║ Ornamental hammer-pulloff pairs on s4 + s3                      ║
    # ║ 10 counting, 0 chord/grace = 10 elements                        ║
    # ║ Duration: 2+1+1+1+1+1+1+1+1+2 = 12                             ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('A2',  5, 0,  '8',  {}),                      # Pa bass
        ('D3',  4, 0,  '16', {}),                      # Sa — ornament start
        ('E3',  4, 2,  '16', {'hammer': True}),        # H: s4 f0→f2 (Sa→Ri)
        ('D3',  4, 0,  '16', {'pulloff': True}),       # P: s4 f2→f0 (Ri→Sa)
        ('F#3', 3, 0,  '16', {}),                      # Ga — ornament start
        ('A3',  3, 3,  '16', {'hammer': True}),        # H: s3 f0→f3 (Ga→Pa)
        ('C#4', 2, 0,  '16', {}),                      # Ni treble
        ('E4',  1, 0,  '16', {}),                      # Ri high
        ('C#4', 2, 0,  '16', {}),                      # Ni echo
        ('D2',  6, 0,  '8',  {}),                      # Sa bass anchor
    ],

    # ╔══ BAR 15: Home return (D-A-D-F#-C#-E) ════════════════════════╗
    # ║ Slide-pulloff ornament chain on s3, settling into resolution    ║
    # ║ 10 counting + 1 chord = 11 elements                             ║
    # ║ Duration: 2+1+1+1+1+1+1+1+1+2 = 12                             ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('D2',  6, 0,  '8',  {}),                      # Sa bass
        ('D3',  4, 0,  '8',  {'chord': True}),         # Sa chord
        ('E4',  1, 0,  '16', {}),                      # Ri treble
        ('C#4', 2, 0,  '16', {}),                      #   Ni
        ('F#3', 3, 0,  '16', {}),                      # Ga — ornament chain start
        ('A3',  3, 3,  '16', {'hammer': True}),        # H: s3 f0→f3 (Ga→Pa)
        ('C#4', 3, 7,  '16', {'slide': True}),         # S: s3 f3→f7 (Pa→Ni slide)
        ('A3',  3, 3,  '16', {'pulloff': True}),       # P: s3 f7→f3 (Ni→Pa back)
        ('D3',  4, 0,  '16', {}),                      # Sa inner
        ('A2',  5, 0,  '16', {}),                      # Pa
        ('D2',  6, 0,  '8',  {}),                      # Sa ground — home
    ],

    # ╔══ BAR 16: Home FINAL ══════════════════════════════════════════╗
    # ║ Grace-note cascade → ascending arpeggio → full open chord ring  ║
    # ║ 7 counting + 4 grace + 5 chord = 16 elements                    ║
    # ║ Duration: 1+1+1+1+1+1+6 = 12 (grace & chord = 0)              ║
    # ╚══════════════════════════════════════════════════════════════════╝
    [
        ('E4',  1, 0,  '16', {'grace': True}),         # grace cascade ↓ Ri
        ('C#4', 2, 0,  '16', {'grace': True}),         #   Ni
        ('A3',  3, 3,  '16', {'grace': True}),         #   Pa
        ('F#3', 3, 0,  '16', {'grace': True}),         #   Ga
        ('D2',  6, 0,  '16', {}),                      # bass launch — Sa
        ('A2',  5, 0,  '16', {}),                      # arpeggio ↑ Pa
        ('D3',  4, 0,  '16', {}),                      #   Sa
        ('F#3', 3, 0,  '16', {}),                      #   Ga
        ('C#4', 2, 0,  '16', {}),                      #   Ni
        ('E4',  1, 0,  '16', {}),                      #   Ri — arpeggio peak
        ('D2',  6, 0,  'q.', {}),                      # ═══ FULL CHORD RING ═══
        ('A2',  5, 0,  'q.', {'chord': True}),         #   Pa
        ('D3',  4, 0,  'q.', {'chord': True}),         #   Sa
        ('F#3', 3, 0,  'q.', {'chord': True}),         #   Ga
        ('C#4', 2, 0,  'q.', {'chord': True}),         #   Ni
        ('E4',  1, 0,  'q.', {'chord': True}),         #   Ri — all 6 strings ring
    ],
]


# ── Verification ────────────────────────────────────────────────────────

def pitch_name(pitch_str):
    """Extract note name without octave: 'C#4' → 'C#', 'D2' → 'D'."""
    return pitch_str.rstrip('0123456789')


def verify():
    errors = []
    stats = {
        'total_notes': 0,
        'counting_notes': 0,
        'hammers': 0,
        'pulloffs': 0,
        'slides': 0,
        'graces': 0,
        'chords': 0,
        'max_fret': 0,
        'strings_used': set(),
        'all_16th_bars': [],
        'notes_per_bar': [],
    }

    print("=" * 72)
    print("  VIRTUOSIC PRO GUITARIST — Hamsadhwani Verification Report")
    print("  16 bars · 6/8 · 140 BPM · Tuning: D-A-D-F#-C#-E")
    print("=" * 72)
    print()

    for bar_idx, bar in enumerate(PRO_BARS):
        bar_num = bar_idx + 1
        dur_total = 0
        counting = 0
        bar_hammers = 0
        bar_pulloffs = 0
        bar_slides = 0
        bar_graces = 0
        bar_chords = 0
        bar_errors = []

        for note_idx, note in enumerate(bar):
            pitch, string, fret, duration, flags = note
            stats['total_notes'] += 1
            stats['strings_used'].add(string)
            stats['max_fret'] = max(stats['max_fret'], fret)

            pn = pitch_name(pitch)
            if pn not in HAMSADHWANI_NOTES:
                bar_errors.append(
                    f"  Note {note_idx}: {pitch} → '{pn}' NOT in Hamsadhwani!")

            expected = FRET_MAP.get((string, fret))
            if expected is None:
                bar_errors.append(
                    f"  Note {note_idx}: string {string} fret {fret} not in "
                    f"FRET_MAP (pitch claimed: {pitch})")
            elif expected != pitch:
                bar_errors.append(
                    f"  Note {note_idx}: string {string} fret {fret} should be "
                    f"{expected}, got {pitch}")

            is_chord = flags.get('chord', False)
            is_grace = flags.get('grace', False)

            if not is_chord and not is_grace:
                units = DUR_UNITS.get(duration)
                if units is None:
                    bar_errors.append(
                        f"  Note {note_idx}: unknown duration '{duration}'")
                else:
                    dur_total += units
                counting += 1
                stats['counting_notes'] += 1

            if flags.get('hammer'):
                bar_hammers += 1
                stats['hammers'] += 1
            if flags.get('pulloff'):
                bar_pulloffs += 1
                stats['pulloffs'] += 1
            if flags.get('slide'):
                bar_slides += 1
                stats['slides'] += 1
            if is_grace:
                bar_graces += 1
                stats['graces'] += 1
            if is_chord:
                bar_chords += 1
                stats['chords'] += 1

        dur_ok = dur_total == 12
        if not dur_ok:
            bar_errors.append(f"  Duration total = {dur_total}, expected 12")

        all_16th = (
            counting == 12
            and all(
                n[3] == '16'
                for n in bar
                if not n[4].get('chord') and not n[4].get('grace')
            )
        )
        if all_16th:
            stats['all_16th_bars'].append(bar_num)

        stats['notes_per_bar'].append(counting)

        status = "✓" if dur_ok and not bar_errors else "✗"
        tech_parts = []
        if bar_hammers:
            tech_parts.append(f"{bar_hammers}H")
        if bar_pulloffs:
            tech_parts.append(f"{bar_pulloffs}P")
        if bar_slides:
            tech_parts.append(f"{bar_slides}S")
        tech_str = " [" + "+".join(tech_parts) + "]" if tech_parts else ""

        dyn_str = ""
        for n in bar:
            d = n[4].get('dynamic')
            if d:
                dyn_str = f" ({d})"
                break

        all_tag = " ★ALL-16th" if all_16th else ""
        vis = counting + bar_graces + bar_chords

        print(f"  Bar {bar_num:2d} {status} │ {counting:2d} counting │ "
              f"{vis:2d} visible │ dur={dur_total:2d}/12"
              f"{dyn_str}{tech_str}{all_tag}")
        print(f"         │ {BAR_DESCRIPTIONS[bar_idx]}")

        if bar_errors:
            for e in bar_errors:
                print(f"       ✗ {e}")
            errors.extend(bar_errors)

    print()
    print("─" * 72)
    print("  SUMMARY")
    print("─" * 72)
    print(f"  Total bars:            {len(PRO_BARS)}")
    print(f"  Total elements:        {stats['total_notes']}")
    print(f"  Counting notes:        {stats['counting_notes']}")
    print(f"  Chord notes:           {stats['chords']}")
    print(f"  Grace notes:           {stats['graces']}")
    print(f"  ─── Techniques ───")
    print(f"  Hammer-ons:            {stats['hammers']}")
    print(f"  Pull-offs:             {stats['pulloffs']}")
    print(f"  Slides:                {stats['slides']}")
    print(f"  Total legato:          "
          f"{stats['hammers'] + stats['pulloffs'] + stats['slides']}")
    print(f"  ─── Range ───")
    print(f"  Max fret used:         {stats['max_fret']}")
    print(f"  Strings used:          {sorted(stats['strings_used'])}")
    print(f"  Fret span:             0–{stats['max_fret']}")
    print(f"  ─── Density ───")
    print(f"  All-16th bars:         {stats['all_16th_bars']} "
          f"({len(stats['all_16th_bars'])} bars)")
    print(f"  Counting notes/bar:    {stats['notes_per_bar']}")
    print(f"  Avg counting/bar:      "
          f"{stats['counting_notes'] / len(PRO_BARS):.1f}")
    print(f"  Avg total/bar:         "
          f"{stats['total_notes'] / len(PRO_BARS):.1f}")
    print(f"  ─── Dynamic arc ───")
    dynamics_map = {}
    for i, bar in enumerate(PRO_BARS):
        for n in bar:
            d = n[4].get('dynamic')
            if d:
                dynamics_map[i + 1] = d
                break
    dyn_line = "  "
    current_dyn = "–"
    for b in range(1, 17):
        if b in dynamics_map:
            current_dyn = dynamics_map[b]
        dyn_line += f"{current_dyn:>3}"
    print(f"  Bar:                   " +
          "".join(f"{b:>3}" for b in range(1, 17)))
    print(f"  Dynamic:             {dyn_line}")

    print()
    if errors:
        print(f"  ✗ ERRORS FOUND: {len(errors)}")
        for e in errors:
            print(f"    {e}")
    else:
        print("  ✓ ALL CHECKS PASSED")
        print("    Every bar sums to 12 duration units")
        print("    All string/fret → pitch mappings verified")
        print("    Hamsadhwani purity confirmed (D E F# A C# only)")

    print("=" * 72)
    return len(errors) == 0


if __name__ == '__main__':
    ok = verify()
    raise SystemExit(0 if ok else 1)
