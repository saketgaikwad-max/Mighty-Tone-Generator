#!/usr/bin/env python3
"""Contemporary Western variation of Hamsadhwani fingerpicking intro.

Travis picking bass (alternating thumb S6/S5), syncopated melody,
Western chord progression feel — think John Mayer, Nick Drake, Iron & Wine.

16 bars, 6/8, 140 BPM. Tuning: D-A-D-F#-C#-E (low to high).
Hamsadhwani notes ONLY: D(Sa), E(Ri), F#(Ga), A(Pa), C#(Ni).

Format: (pitch, string, fret, duration, flags_dict)
  pitch    — note name with octave, e.g. 'D2', or 'rest'
  string   — MusicXML string number (1=highest E4, 6=lowest D2), 0 for rests
  fret     — fret number, 0 for open strings and rests
  duration — in 16th-note units: 16th=1, 8th=2, q=4, q.=6, h.=12
  flags_dict — {} normal; recognized keys:
               chord=True    (simultaneous, doesn't count toward bar total)
               grace=True    (ornamental, doesn't count toward bar total)
               accent=True   (accent marking)
               hammer=True   (hammer-on articulation)
               pulloff=True  (pull-off articulation)
               slide=True    (slide articulation)
               mute=True     (percussive muted slap)
               dynamic='pp'|'p'|'mp'|'mf'|'f'  (dynamic marking)

Rules:
  - Each bar sums to exactly 12 duration units (chord/grace excluded)
  - S6 on beat 1, S5 on beat 4 in every bar (except bar 16)
  - Hamsadhwani pitches only: D E F# A C#
"""

# ═══════════════════════════════════════════════════════════════════
# STRING/FRET REFERENCE (tuning D-A-D-F#-C#-E low to high)
# ═══════════════════════════════════════════════════════════════════
# String 1 (E4): 0=E4  2=F#4  5=A4  9=C#5  10=D5
# String 2 (C#4): 0=C#4  1=D4  3=E4  5=F#4  8=A4
# String 3 (F#3): 0=F#3  3=A3  7=C#4  8=D4  10=E4
# String 4 (D3): 0=D3  2=E3  4=F#3  7=A3  11=C#4  12=D4
# String 5 (A2): 0=A2  4=C#3  5=D3  7=E3  9=F#3  12=A3
# String 6 (D2): 0=D2  2=E2  4=F#2  7=A2
#
# VOICING PROGRESSION (frets: S6-S5-S4-S3-S2-S1)
# ═══════════════════════════════════════════════════════════════════
# Bars 1-2:   "Dmaj9"     (0-0-0-0-0-0)  D2-A2-D3-F#3-C#4-E4     — home
# Bars 3-4:   "F#m"       (4-0-0-0-0-0)  F#2-A2-D3-F#3-C#4-E4   — Ga bass
# Bars 5-6:   "Aadd9"     (7-0-0-0-0-0)  A2-A2-D3-F#3-C#4-E4    — Pa bass
# Bars 7-8:   "Dmaj7"     (0-0-0-0-1-0)  D2-A2-D3-F#3-D4-E4     — warm maj7
# Bars 9-10:  "Esus"      (2-0-2-0-3-0)  E2-A2-E3-F#3-E4-E4     — Ri tension
# Bars 11-12: "A"         (0-0-0-3-0-5)  D2-A2-D3-A3-C#4-A4     — Pa dominant
# Bars 13-14: "Dmaj7/F#"  (4-0-0-0-1-2)  F#2-A2-D3-F#3-D4-F#4   — warm resolve
# Bars 15-16: "Dmaj9"     (0-0-0-0-0-0)  D2-A2-D3-F#3-C#4-E4    — home
#
# BASS: S6 beat 1 (pos 0), S5 beat 4 (pos 6) — every bar except 16
# SYNCOPATION: melody on "&" beats (pos 1,3,5,7,9,11)

WESTERN_BARS = [

    # ═══ Bar 1: "Dmaj9" — opening groove, cool & spare ═══
    # Pinch on beat 1 sets the tone. Syncopated Ni on &2, groove gap on beat 5.
    # Like the first bar of "Pink Moon" — just enough to breathe.
    [
        ('D2',  6, 0,  2, {'dynamic': 'mp'}),       # B1: thumb bass Sa
        ('E4',  1, 0,  2, {'chord': True}),          # B1: pinch Ri (rings over bar)
        ('F#3', 3, 0,  1, {}),                       # B2: quick Ga inner
        ('C#4', 2, 0,  1, {}),                       # &2: Ni syncopated ★
        ('D3',  4, 0,  2, {}),                       # B3: Sa pedal tone
        ('A2',  5, 0,  2, {}),                       # B4: thumb alt bass Pa
        ('rest', 0, 0, 1, {'mute': True}),           # B5: percussive mute slap
        ('E4',  1, 0,  1, {}),                       # &5: Ri anticipates ★
        ('F#3', 3, 0,  2, {}),                       # B6: Ga resolves
    ],
    # dur: 2+1+1+2+2+1+1+2 = 12 ✓

    # ═══ Bar 2: "Dmaj9" — groove settles, single syncopation ═══
    # More flowing — Ni leads the melody, Ga pushes off beat 3.
    [
        ('D2',  6, 0,  2, {}),                       # B1: thumb bass Sa
        ('C#4', 2, 0,  2, {}),                       # B2: Ni melody floats
        ('E4',  1, 0,  1, {'accent': True}),         # B3: Ri quick accent
        ('F#3', 3, 0,  1, {}),                       # &3: Ga off-beat ★
        ('A2',  5, 0,  2, {}),                       # B4: thumb alt bass Pa
        ('D3',  4, 0,  2, {'accent': True}),         # B5: Sa backbeat accent!
        ('E4',  1, 0,  2, {}),                       # B6: Ri rings out
    ],
    # dur: 2+2+1+1+2+2+2 = 12 ✓

    # ═══ Bar 3: "F#m" — Ga bass shifts the mood ═══
    # Bass drops to F#2, giving a minor quality. Pattern echoes bar 1
    # but the root change transforms the harmony. Nick Drake mood shift.
    [
        ('F#2', 6, 4,  2, {}),                       # B1: Ga bass — mood shifts!
        ('E4',  1, 0,  2, {'chord': True}),          # B1: pinch Ri
        ('D3',  4, 0,  1, {}),                       # B2: Sa inner voice
        ('C#4', 2, 0,  1, {}),                       # &2: Ni syncopated ★
        ('F#3', 3, 0,  2, {}),                       # B3: Ga mid (echoes bass)
        ('A2',  5, 0,  2, {}),                       # B4: Pa alt bass
        ('E4',  1, 0,  1, {}),                       # B5: Ri melody
        ('F#3', 3, 0,  1, {}),                       # &5: Ga ★
        ('D3',  4, 0,  2, {}),                       # B6: Sa pedal
    ],
    # dur: 2+1+1+2+2+1+1+2 = 12 ✓

    # ═══ Bar 4: "F#m" — variation with breath ═══
    # Deliberate rest on beat 3 — space IS the groove.
    # Like the pause in "Stop This Train" between phrases.
    [
        ('F#2', 6, 4,  2, {}),                       # B1: Ga bass
        ('C#4', 2, 0,  1, {}),                       # B2: Ni
        ('E4',  1, 0,  1, {'accent': True}),         # &2: Ri pushed accent ★
        ('rest', 0, 0, 2, {}),                       # B3: open space — groove breathes
        ('A2',  5, 0,  2, {}),                       # B4: Pa alt bass
        ('F#3', 3, 0,  1, {}),                       # B5: Ga descending
        ('D3',  4, 0,  1, {}),                       # &5: Sa ★
        ('E4',  1, 0,  2, {}),                       # B6: Ri rings
    ],
    # dur: 2+1+1+2+2+1+1+2 = 12 ✓

    # ═══ Bar 5: "Aadd9" — Pa bass opens up the harmony ═══
    # A2 on both S6(f7) and S5(f0) — massive doubled Pa bass.
    # The harmony lifts like a IV chord. Energy building.
    [
        ('A2',  6, 7,  2, {}),                       # B1: Pa bass — dramatic!
        ('E4',  1, 0,  2, {'chord': True}),          # B1: pinch Ri rings
        ('F#3', 3, 0,  1, {}),                       # B2: Ga
        ('C#4', 2, 0,  1, {'accent': True}),         # &2: Ni accent ★
        ('D3',  4, 0,  2, {}),                       # B3: Sa pedal
        ('A2',  5, 0,  2, {}),                       # B4: Pa alt bass (doubled!)
        ('C#4', 2, 0,  1, {}),                       # B5: Ni melody
        ('E4',  1, 0,  1, {}),                       # &5: Ri syncopated ★
        ('F#3', 3, 0,  2, {}),                       # B6: Ga
    ],
    # dur: 2+1+1+2+2+1+1+2 = 12 ✓

    # ═══ Bar 6: "Aadd9" — hammer-on ornament, building drive ═══
    # Ri→Ga hammer on string 1 (E4→F#4) — the ornament that says "guitar."
    # Eighth notes + 16ths mix keeps the push going.
    [
        ('A2',  6, 7,  2, {}),                       # B1: Pa bass
        ('C#4', 2, 0,  2, {}),                       # B2: Ni melody
        ('E4',  1, 0,  1, {}),                       # B3: Ri (sets up hammer)
        ('F#4', 1, 2,  1, {'hammer': True}),         # &3: Ga hammer! Ri→Ga ★
        ('A2',  5, 0,  2, {}),                       # B4: Pa alt bass
        ('D3',  4, 0,  1, {}),                       # B5: Sa inner
        ('C#4', 2, 0,  1, {'accent': True}),         # &5: Ni accent ★
        ('F#3', 3, 0,  2, {}),                       # B6: Ga rings
    ],
    # dur: 2+2+1+1+2+1+1+2 = 12 ✓

    # ═══ Bar 7: "Dmaj7" — warm straight groove (contrast!) ═══
    # All 8th notes — sudden simplicity after the 16th-note bars.
    # The D4 on S2(f1) gives a lush major 7th warmth.
    # Think the "down" moment in a John Mayer verse.
    [
        ('D2',  6, 0,  2, {}),                       # B1: Sa bass (home root)
        ('E4',  1, 0,  2, {'chord': True}),          # B1: pinch Ri
        ('F#3', 3, 0,  2, {}),                       # B2: Ga inner
        ('D4',  2, 1,  2, {}),                       # B3: Sa upper — warm maj7!
        ('A2',  5, 0,  2, {}),                       # B4: Pa alt bass
        ('E4',  1, 0,  2, {'accent': True}),         # B5: Ri backbeat accent!
        ('D3',  4, 0,  2, {}),                       # B6: Sa pedal
    ],
    # dur: 2+2+2+2+2+2 = 12 ✓

    # ═══ Bar 8: "Dmaj7" — intimate, held Sa + Ni→Sa ornament ═══
    # Quarter-note Sa floats over the bass. Then the classic Hamsadhwani
    # Ni→Sa hammer (C#4→D4) on string 2 — raga meets folk.
    [
        ('D2',  6, 0,  2, {}),                       # B1: Sa bass
        ('D4',  2, 1,  4, {}),                       # B2–B3: Sa upper HELD (quarter)
        ('A2',  5, 0,  2, {}),                       # B4: Pa alt bass
        ('C#4', 2, 0,  1, {'grace': True}),          # grace: Ni ornament →
        ('D4',  2, 1,  1, {'hammer': True}),         # B5: Sa hammer from Ni!
        ('E4',  1, 0,  1, {}),                       # &5: Ri ★
        ('F#3', 3, 0,  2, {}),                       # B6: Ga resolves
    ],
    # dur: 2+4+2+1+1+2 = 12 ✓ (grace doesn't count)

    # ═══ Bar 9: "Esus" — TENSION PEAK, driving Ri ═══
    # E2-E3-E4 stacked: three octaves of Ri create urgency.
    # Ga accents on the off-beats cut through like a rhythm guitar stab.
    # This is the "chorus energy" section.
    [
        ('E2',  6, 2,  2, {'dynamic': 'mf'}),       # B1: Ri bass — TENSION!
        ('E4',  1, 0,  2, {'chord': True}),          # B1: pinch — doubled Ri!
        ('E3',  4, 2,  1, {}),                       # B2: Ri inner
        ('F#3', 3, 0,  1, {'accent': True}),         # &2: Ga accent ★
        ('E4',  2, 3,  2, {}),                       # B3: Ri upper (three octaves!)
        ('A2',  5, 0,  2, {}),                       # B4: Pa alt bass
        ('F#3', 3, 0,  1, {}),                       # B5: Ga
        ('E4',  1, 0,  1, {'accent': True}),         # &5: Ri accent push ★
        ('E3',  4, 2,  2, {}),                       # B6: Ri inner pedal
    ],
    # dur: 2+1+1+2+2+1+1+2 = 12 ✓

    # ═══ Bar 10: "Esus" — driving forward, tension sustains ═══
    # Ga provides the only relief from Ri saturation.
    # Accents on Ri create a pulsing, urgent feel.
    [
        ('E2',  6, 2,  2, {}),                       # B1: Ri bass
        ('F#3', 3, 0,  2, {}),                       # B2: Ga (relief!)
        ('E4',  2, 3,  1, {'accent': True}),         # B3: Ri high accent
        ('E4',  1, 0,  1, {}),                       # &3: Ri open ★
        ('A2',  5, 0,  2, {}),                       # B4: Pa alt bass
        ('E3',  4, 2,  1, {}),                       # B5: Ri inner
        ('F#3', 3, 0,  1, {}),                       # &5: Ga ★
        ('E4',  2, 3,  2, {'accent': True}),         # B6: Ri rings — tension holds
    ],
    # dur: 2+2+1+1+2+1+1+2 = 12 ✓

    # ═══ Bar 11: "A" — Pa dominant, strong & confident ═══
    # A4 on S1(f5) is the highest note so far. Pa in three octaves.
    # The Ni (C#4) gives it a dominant 7th flavour — V chord energy.
    [
        ('D2',  6, 0,  2, {'dynamic': 'f'}),         # B1: Sa bass (A/D inversion)
        ('A4',  1, 5,  2, {'chord': True,            # B1: pinch — HIGH Pa!
                           'accent': True}),
        ('A3',  3, 3,  1, {}),                       # B2: Pa mid
        ('C#4', 2, 0,  1, {'accent': True}),         # &2: Ni syncopated ★
        ('D3',  4, 0,  2, {}),                       # B3: Sa pedal
        ('A2',  5, 0,  2, {}),                       # B4: Pa alt bass
        ('C#4', 2, 0,  1, {}),                       # B5: Ni
        ('A4',  1, 5,  1, {'accent': True}),         # &5: high Pa push ★
        ('A3',  3, 3,  2, {}),                       # B6: Pa mid resolves
    ],
    # dur: 2+1+1+2+2+1+1+2 = 12 ✓

    # ═══ Bar 12: "A" — descending, deliberate breath ═══
    # Pa cascades down through octaves. Rest on beat 5 creates
    # tension before Ni anticipates the resolution home.
    [
        ('D2',  6, 0,  2, {}),                       # B1: Sa bass
        ('C#4', 2, 0,  1, {}),                       # B2: Ni
        ('A4',  1, 5,  1, {}),                       # &2: Pa high ★
        ('A3',  3, 3,  2, {}),                       # B3: Pa mid (descending)
        ('A2',  5, 0,  2, {}),                       # B4: Pa bass (three octaves!)
        ('rest', 0, 0, 1, {'mute': True}),           # B5: muted slap — breath
        ('C#4', 2, 0,  1, {'accent': True}),         # &5: Ni anticipates home ★
        ('D3',  4, 0,  2, {}),                       # B6: Sa (turning toward home)
    ],
    # dur: 2+1+1+2+2+1+1+2 = 12 ✓

    # ═══ Bar 13: "Dmaj7/F#" — warm resolution approach ═══
    # F#2 bass + D4 Sa + F#4 high Ga = the warmest voicing.
    # Like the penultimate chord in a hymn — you know home is next.
    [
        ('F#2', 6, 4,  2, {}),                       # B1: Ga bass (warm!)
        ('F#4', 1, 2,  2, {'chord': True}),          # B1: pinch high Ga
        ('D3',  4, 0,  1, {}),                       # B2: Sa inner
        ('D4',  2, 1,  1, {}),                       # &2: Sa upper syncopated ★
        ('F#3', 3, 0,  2, {}),                       # B3: Ga mid (root unison)
        ('A2',  5, 0,  2, {}),                       # B4: Pa alt bass
        ('F#4', 1, 2,  1, {'accent': True}),         # B5: high Ga accent
        ('D4',  2, 1,  1, {}),                       # &5: Sa warmth ★
        ('D3',  4, 0,  2, {}),                       # B6: Sa pedal
    ],
    # dur: 2+1+1+2+2+1+1+2 = 12 ✓

    # ═══ Bar 14: "Dmaj7/F#" — pull-off leads home ═══
    # Ga→Ri pull-off on S1 (F#4→E4) is the "sigh" before resolution.
    # Ni (C#4) on &5 acts as leading tone into bar 15's home key.
    [
        ('F#2', 6, 4,  2, {}),                       # B1: Ga bass
        ('D4',  2, 1,  2, {}),                       # B2: Sa upper (yearning)
        ('F#4', 1, 2,  1, {}),                       # B3: high Ga
        ('E4',  1, 0,  1, {'pulloff': True}),        # &3: Ri pull-off! Ga→Ri ★
        ('A2',  5, 0,  2, {}),                       # B4: Pa alt bass
        ('D3',  4, 0,  1, {}),                       # B5: Sa inner
        ('C#4', 2, 0,  1, {}),                       # &5: Ni — leading tone! ★
        ('F#3', 3, 0,  2, {}),                       # B6: last Ga before home
    ],
    # dur: 2+2+1+1+2+1+1+2 = 12 ✓

    # ═══ Bar 15: "Dmaj9" — gentle homecoming ═══
    # Mirror of bar 1 — same syncopation pattern, now at p.
    # The groove recognizable from the opening, but softer, resolved.
    [
        ('D2',  6, 0,  2, {'dynamic': 'p'}),         # B1: Sa bass — home!
        ('E4',  1, 0,  2, {'chord': True}),          # B1: pinch Ri
        ('F#3', 3, 0,  1, {}),                       # B2: Ga
        ('C#4', 2, 0,  1, {}),                       # &2: Ni syncopated ★
        ('D3',  4, 0,  2, {}),                       # B3: Sa pedal
        ('A2',  5, 0,  2, {}),                       # B4: Pa alt bass
        ('E4',  1, 0,  1, {}),                       # B5: Ri
        ('F#3', 3, 0,  1, {}),                       # &5: Ga ★
        ('D3',  4, 0,  2, {}),                       # B6: Sa resolves
    ],
    # dur: 2+1+1+2+2+1+1+2 = 12 ✓

    # ═══ Bar 16: "Dmaj9" — all open strings ring out ═══
    # Full Hamsadhwani drone chord. Let it decay naturally.
    # D-A-D-F#-C#-E: every note of the raga, all open strings.
    [
        ('D2',  6, 0, 12, {'dynamic': 'pp'}),        # Full bar: Hamsadhwani chord
        ('A2',  5, 0, 12, {'chord': True}),           # Pa
        ('D3',  4, 0, 12, {'chord': True}),           # Sa
        ('F#3', 3, 0, 12, {'chord': True}),           # Ga
        ('C#4', 2, 0, 12, {'chord': True}),           # Ni
        ('E4',  1, 0, 12, {'chord': True}),           # Ri
    ],
    # dur: 12 (chord notes excluded) ✓
]


# ═══════════════════════════════════════════════════════════════════
# VALIDATION
# ═══════════════════════════════════════════════════════════════════

HAMSADHWANI = {'D', 'E', 'F#', 'A', 'C#'}

STRING_OPEN = {
    6: ('D',  2),   # D2
    5: ('A',  2),   # A2
    4: ('D',  3),   # D3
    3: ('F#', 3),   # F#3
    2: ('C#', 4),   # C#4
    1: ('E',  4),   # E4
}

CHROMATIC = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

def pitch_from_string_fret(string, fret):
    """Compute expected pitch from string number and fret."""
    open_name, open_oct = STRING_OPEN[string]
    open_idx = CHROMATIC.index(open_name) + open_oct * 12
    target_idx = open_idx + fret
    target_name = CHROMATIC[target_idx % 12]
    target_oct = target_idx // 12
    return f'{target_name}{target_oct}'

def validate():
    errors = []
    assert len(WESTERN_BARS) == 16, f'Expected 16 bars, got {len(WESTERN_BARS)}'

    for bar_idx, bar in enumerate(WESTERN_BARS):
        bar_num = bar_idx + 1
        total_dur = 0
        has_s6_beat1 = False
        s5_position = None
        position = 0

        for note_idx, (pitch, string, fret, dur, flags) in enumerate(bar):
            is_chord = flags.get('chord', False)
            is_grace = flags.get('grace', False)

            # Check pitch is Hamsadhwani (skip rests)
            if pitch != 'rest':
                note_name = pitch[:-1]
                if note_name not in HAMSADHWANI:
                    errors.append(f'Bar {bar_num}, note {note_idx}: '
                                  f'{pitch} ({note_name}) not in Hamsadhwani')

                # Verify string/fret matches pitch
                if string >= 1:
                    expected = pitch_from_string_fret(string, fret)
                    if expected != pitch:
                        errors.append(f'Bar {bar_num}, note {note_idx}: '
                                      f'{pitch} on S{string} f{fret} should be {expected}')

            # Track duration (exclude chord and grace)
            if not is_chord and not is_grace:
                if not has_s6_beat1 and position == 0 and string == 6:
                    has_s6_beat1 = True
                if string == 5:
                    s5_position = position
                position += dur
                total_dur += dur

        # Check bar duration
        if total_dur != 12:
            errors.append(f'Bar {bar_num}: duration = {total_dur}, expected 12')

        # Check bass pattern (bars 1-15)
        if bar_num <= 15:
            if not has_s6_beat1:
                errors.append(f'Bar {bar_num}: missing S6 on beat 1')
            if s5_position != 6:
                errors.append(f'Bar {bar_num}: S5 at position {s5_position}, '
                              f'expected 6 (beat 4)')

    return errors

if __name__ == '__main__':
    print('═' * 60)
    print('WESTERN VARIATION — Hamsadhwani Travis Picking Intro')
    print('═' * 60)
    print(f'Bars: {len(WESTERN_BARS)}')
    print(f'Time: 6/8 at 140 BPM')
    print(f'Tuning: D-A-D-F#-C#-E')
    print()

    errs = validate()
    if errs:
        print('VALIDATION ERRORS:')
        for e in errs:
            print(f'  ✗ {e}')
    else:
        print('All validation checks passed ✓')

    print()
    print('Bar summary:')
    for i, bar in enumerate(WESTERN_BARS):
        bar_num = i + 1
        notes = [n for n in bar if n[0] != 'rest'
                 and not n[4].get('chord') and not n[4].get('grace')]
        rest_count = sum(1 for n in bar if n[0] == 'rest')
        chord_count = sum(1 for n in bar if n[4].get('chord'))
        grace_count = sum(1 for n in bar if n[4].get('grace'))
        dur = sum(n[3] for n in bar
                  if not n[4].get('chord') and not n[4].get('grace'))
        bass_s6 = bar[0][0] if bar[0][1] == 6 else '?'

        syncopated = []
        pos = 0
        for pitch, s, f, d, fl in bar:
            if fl.get('chord') or fl.get('grace'):
                continue
            if pos % 2 == 1 and pitch != 'rest':
                syncopated.append(pitch)
            pos += d

        sync_str = f' sync:[{",".join(syncopated)}]' if syncopated else ''
        print(f'  Bar {bar_num:2d}: {len(notes):2d} notes, '
              f'{rest_count} rests, {chord_count} chords, '
              f'{grace_count} grace | dur={dur:2d} | '
              f'bass={bass_s6}{sync_str}')
