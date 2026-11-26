#!/usr/bin/env python3
"""Hamsadhwani Section 1 — RAGA EXPLORATION variation.
Alap-like: held notes, grace-note gamakas, sparse attacks, drone strings ring.
Think Ravi Shankar's alap translated to fingerpicked guitar.

Tuning (low→high): D-A-D-F#-C#-E
MusicXML strings: 1=E4(highest), 6=D2(lowest)
Raga: Hamsadhwani — D(Sa) E(Ri) F#(Ga) A(Pa) C#(Ni)
Pakad: Pa-Ga-Ri-Sa

Voicing progression (S6-S5-S4-S3-S2-S1):
  Bars 1-2:   Sa drone      (0-0-0-0-0-0)
  Bars 3-4:   Ri emergence  (0-0-2-0-0-0)
  Bars 5-6:   Ga-Pa         (0-0-4-3-0-0)
  Bars 7-8:   Full raga     (0-0-0-0-0-0) + melody on S1/S2
  Bars 9-10:  Ni yearning   (0-4-0-0-0-0)
  Bars 11-12: Pakad phrase   Pa-Ga-Ri-Sa
  Bars 13-14: Vaadi climax   Ri everywhere
  Bars 15-16: Return to Sa

Each tuple: (pitch, string, fret, duration, flags_dict)
  duration: '16'=1, '8'=2, 'q'=4, 'q.'=6, 'h.'=12
  flags: {} | {'chord':True} | {'grace':True} | {'hammer':True} etc.
  Chord/grace notes don't count toward bar total of 12.
"""

RAGA_BARS = [

    # ═══════════════════════════════════════════════════════════════
    # Bars 1-2: Sa drone (0-0-0-0-0-0) — pure Sa-Pa, barely stirring
    # Like the first breath of an alap: tanpura-like, establishing tonic
    # ═══════════════════════════════════════════════════════════════

    # Bar 1: Opening breath — Sa and Pa ring together, then Sa octave
    # 3 attacks only. Stillness.
    [
        ('D2',  6, 0,  'q.', {'dynamic': 'pp'}),   # Sa bass drone              (6)
        ('A2',  5, 0,  'q.', {'chord': True}),      #   Pa rings with Sa
        ('D3',  4, 0,  'q',  {}),                    # Sa octave, warm             (4)
        ('A2',  5, 0,  '8',  {}),                    # Pa pluck — tanpura echo     (2)
    ],  # Total: 6 + 4 + 2 = 12

    # Bar 2: First movement — Ri whispers on top string via gamaka
    # 3 attacks + 3 grace notes (Ri-Ga-Ri oscillation = andolan)
    [
        ('D2',  6, 0,  'q',  {}),                    # Sa bass                     (4)
        ('A2',  5, 0,  'q',  {'chord': True}),       #   Pa drone
        ('E4',  1, 0,  '8',  {'grace': True}),       #   ~Ri grace (andolan start)
        ('F#4', 1, 2,  '8',  {'grace': True}),       #   ~Ga grace (oscillation)
        ('E4',  1, 0,  '8',  {'grace': True}),       #   ~Ri grace (settles back)
        ('D3',  4, 0,  'q.', {}),                    # Sa mid — held, warm         (6)
        ('E4',  1, 0,  '8',  {}),                    # Ri emerges on top           (2)
    ],  # Total: 4 + 6 + 2 = 12

    # ═══════════════════════════════════════════════════════════════
    # Bars 3-4: Ri emergence (0-0-2-0-0-0) — E3(Ri) enters inner voice
    # Vaadi note gets its first sustained statement
    # ═══════════════════════════════════════════════════════════════

    # Bar 3: Ri held long — first real melodic statement
    # Meend (slide) from Sa into Ri
    [
        ('D2',  6, 0,  'q',  {}),                    # Sa bass drone               (4)
        ('A2',  5, 0,  'q',  {'chord': True}),       #   Pa drone
        ('D3',  4, 0,  '8',  {'grace': True}),       #   ~Sa approaching Ri (meend)
        ('E3',  4, 2,  'q.', {'slide': True}),       # Ri held — vaadi revealed    (6)
        ('E4',  1, 0,  '8',  {}),                    # Ri echoes high, open string (2)
    ],  # Total: 4 + 6 + 2 = 12

    # Bar 4: Ri develops with Ga gamaka — oscillation ornament
    # 4 attacks + 3 grace notes
    [
        ('F#3', 3, 0,  '8',  {'grace': True}),       #   ~Ga grace (gamaka: Ri-Ga-Ri)
        ('E3',  4, 2,  '8',  {'grace': True}),       #   ~Ri grace (oscillation back)
        ('E3',  4, 2,  'q',  {}),                    # Ri settles, held            (4)
        ('D2',  6, 0,  'q',  {'chord': True}),       #   Sa drone underneath
        ('A2',  5, 0,  '8',  {}),                    # Pa drone pluck              (2)
        ('D3',  4, 0,  '8',  {'grace': True}),       #   ~Sa grace (meend to Ri)
        ('E3',  4, 2,  'q',  {'hammer': True}),      # Ri hammered again           (4)
        ('E4',  1, 0,  '8',  {}),                    # Ri high echo                (2)
    ],  # Total: 4 + 2 + 4 + 2 = 12

    # ═══════════════════════════════════════════════════════════════
    # Bars 5-6: Ga-Pa (0-0-4-3-0-0) — F#3(Ga) and A3(Pa) in middle
    # The raga opens up: Ga and Pa are the expansive interval
    # ═══════════════════════════════════════════════════════════════

    # Bar 5: Ga enters with meend from Ri — held, contemplative
    [
        ('D2',  6, 0,  'q',  {}),                    # Sa bass                     (4)
        ('A2',  5, 0,  'q',  {'chord': True}),       #   Pa drone
        ('E3',  4, 2,  '8',  {'grace': True}),       #   ~Ri approaching Ga (meend)
        ('F#3', 4, 4,  'q.', {'slide': True}),       # Ga held — slide arrival     (6)
        ('A3',  3, 3,  '8',  {}),                    # Pa answers                  (2)
    ],  # Total: 4 + 6 + 2 = 12

    # Bar 6: Ga-Pa interplay — gamaka oscillation between the two
    # 4 attacks + 3 grace notes (Pa-Ga-Pa andolan)
    [
        ('F#3', 4, 4,  '8',  {'grace': True}),       #   ~Ga grace
        ('A3',  3, 3,  '8',  {'grace': True}),       #   ~Pa grace (oscillation)
        ('F#3', 4, 4,  '8',  {'grace': True}),       #   ~Ga grace (settles on Pa)
        ('A3',  3, 3,  'q',  {}),                    # Pa held                     (4)
        ('D2',  6, 0,  'q',  {'chord': True}),       #   Sa drone underneath
        ('F#3', 4, 4,  'q',  {}),                    # Ga answers                  (4)
        ('A2',  5, 0,  '8',  {}),                    # Pa drone low                (2)
        ('E4',  1, 0,  '8',  {}),                    # Ri on top — vaadi present   (2)
    ],  # Total: 4 + 4 + 2 + 2 = 12

    # ═══════════════════════════════════════════════════════════════
    # Bars 7-8: Full raga (0-0-0-0-0-0) + melody on S1/S2
    # All five notes now active — the raga is fully stated
    # ═══════════════════════════════════════════════════════════════

    # Bar 7: Ascending melody — Sa-Ri-Ga-Pa on top strings
    # More attacks here (5) — the raga gains momentum
    [
        ('D2',  6, 0,  'q',  {}),                    # Sa drone bass               (4)
        ('A2',  5, 0,  'q',  {'chord': True}),       #   Pa drone
        ('E4',  1, 0,  '8',  {'grace': True}),       #   ~Ri grace before Ga
        ('F#4', 1, 2,  '8',  {}),                    # Ga — melody ascends         (2)
        ('A4',  1, 5,  '8',  {}),                    # Pa — higher!                (2)
        ('D4',  2, 1,  '8',  {}),                    # Sa octave above             (2)
        ('E4',  1, 0,  '8',  {}),                    # Ri — lands on vaadi         (2)
    ],  # Total: 4 + 2 + 2 + 2 + 2 = 12

    # Bar 8: Landing on vaadi — Ri held with gamaka ornament
    # Ni grace approaches Sa, then triple-gamaka on Ri
    [
        ('C#4', 2, 0,  '8',  {'grace': True}),       #   ~Ni grace approaching Sa
        ('D4',  2, 1,  'q',  {}),                    # Sa — resolution moment      (4)
        ('D2',  6, 0,  'q',  {'chord': True}),       #   Sa drone
        ('E4',  1, 0,  '8',  {'grace': True}),       #   ~Ri gamaka start
        ('F#4', 1, 2,  '8',  {'grace': True}),       #   ~Ga (oscillation)
        ('E4',  1, 0,  '8',  {'grace': True}),       #   ~Ri (settles)
        ('E4',  1, 0,  'q.', {}),                    # Ri HELD — vaadi moment      (6)
        ('A2',  5, 0,  '8',  {}),                    # Pa drone punctuation        (2)
    ],  # Total: 4 + 6 + 2 = 12

    # ═══════════════════════════════════════════════════════════════
    # Bars 9-10: Ni yearning (0-4-0-0-0-0) — C#3(Ni) in bass register
    # Ni creates tension/yearning before the pakad
    # ═══════════════════════════════════════════════════════════════

    # Bar 9: Ni held in bass — meend from Sa above into Ni
    # Haunting quality: low Ni against Sa drone
    [
        ('D3',  5, 5,  '8',  {'grace': True}),       #   ~Sa grace (meend from above)
        ('C#3', 5, 4,  'q.', {'slide': True}),       # Ni low — yearning, held     (6)
        ('D2',  6, 0,  'q.', {'chord': True}),       #   Sa drone below — tension
        ('C#4', 2, 0,  '8',  {'grace': True}),       #   ~Ni high echo (octave)
        ('D4',  2, 1,  'q',  {}),                    # Sa resolves above           (4)
        ('D3',  4, 0,  '8',  {}),                    # Sa mid — grounding          (2)
    ],  # Total: 6 + 4 + 2 = 12

    # Bar 10: Ni-Pa oscillation — characteristic Hamsadhwani phrase
    # Pa and Ni dance: Pa→Ni→Sa→Ni
    [
        ('D2',  6, 0,  'q',  {}),                    # Sa drone                    (4)
        ('C#3', 5, 4,  'q',  {'chord': True}),       #   Ni bass (held from bar 9)
        ('A3',  3, 3,  '8',  {'grace': True}),       #   ~Pa grace (approaching Ni)
        ('C#4', 3, 7,  'q',  {}),                    # Ni upper — octave yearning  (4)
        ('D4',  3, 8,  '8',  {'grace': True}),       #   ~Sa grace above
        ('C#4', 3, 7,  '8',  {}),                    # Ni again — won't let go     (2)
        ('D3',  4, 0,  '8',  {}),                    # Sa — gentle resolution      (2)
    ],  # Total: 4 + 4 + 2 + 2 = 12

    # ═══════════════════════════════════════════════════════════════
    # Bars 11-12: Pakad phrase — Pa-Ga-Ri-Sa descending
    # THE characteristic Hamsadhwani phrase, played deliberately
    # ═══════════════════════════════════════════════════════════════

    # Bar 11: Pa-Ga — first half of pakad, Ni grace ornaments Pa
    [
        ('D2',  6, 0,  '8',  {}),                    # Sa drone anchor             (2)
        ('A2',  5, 0,  '8',  {'chord': True}),       #   Pa drone
        ('C#5', 1, 9,  '16', {'grace': True}),       #   ~Ni grace before Pa
        ('A4',  1, 5,  'q',  {}),                    # Pa — pakad begins           (4)
        ('A4',  1, 5,  '16', {'grace': True}),       #   ~Pa grace (meend to Ga)
        ('F#4', 1, 2,  'q',  {'slide': True}),       # Ga — second note of pakad   (4)
        ('E4',  1, 0,  '8',  {}),                    # Ri — third note             (2)
    ],  # Total: 2 + 4 + 4 + 2 = 12

    # Bar 12: Ri resolves to Sa — pakad completes with Ga gamaka
    # Triple gamaka on Ri (Ga-Ri-Ga oscillation) before resolution
    [
        ('F#4', 1, 2,  '8',  {'grace': True}),       #   ~Ga gamaka (meend)
        ('E4',  1, 0,  '8',  {'grace': True}),       #   ~Ri oscillation
        ('F#4', 1, 2,  '8',  {'grace': True}),       #   ~Ga (oscillation peak)
        ('E4',  1, 0,  'q',  {}),                    # Ri held — vaadi savored     (4)
        ('D2',  6, 0,  'q',  {'chord': True}),       #   Sa drone below
        ('A2',  5, 0,  '8',  {}),                    # Pa drone                    (2)
        ('E4',  2, 3,  '16', {'grace': True}),       #   ~Ri grace approaching Sa
        ('D4',  2, 1,  'q.', {}),                    # Sa — HOME. Pakad resolves.  (6)
    ],  # Total: 4 + 2 + 6 = 12

    # ═══════════════════════════════════════════════════════════════
    # Bars 13-14: Vaadi climax — Ri (E) everywhere
    # Ri in three octaves simultaneously: E2, E3, E4
    # ═══════════════════════════════════════════════════════════════

    # Bar 13: Ri in bass, mid, and high — triple-octave vaadi statement
    [
        ('D2',  6, 0,  '8',  {'grace': True}),       #   ~Sa grace (meend into Ri)
        ('E2',  6, 2,  'q',  {}),                    # Ri DEEP bass!               (4)
        ('E3',  4, 2,  'q',  {'chord': True}),       #   Ri middle octave
        ('D4',  2, 1,  '16', {'grace': True}),       #   ~Sa approaching Ri
        ('E4',  1, 0,  'q.', {}),                    # Ri HIGH — vaadi climax      (6)
        ('E3',  4, 2,  '8',  {}),                    # Ri echo — middle register   (2)
    ],  # Total: 4 + 6 + 2 = 12

    # Bar 14: Ri sustained with intense gamaka — the emotional peak
    # Triple-gamaka + hammer-on = most ornamented bar
    [
        ('E2',  6, 2,  '8',  {}),                    # Ri bass returns             (2)
        ('A2',  5, 0,  '8',  {'chord': True}),       #   Pa drone
        ('F#4', 1, 2,  '16', {'grace': True}),       #   ~Ga gamaka
        ('E4',  1, 0,  '16', {'grace': True}),       #   ~Ri (oscillation)
        ('F#4', 1, 2,  '16', {'grace': True}),       #   ~Ga (intense andolan)
        ('E4',  1, 0,  'q',  {}),                    # Ri held — emotional peak    (4)
        ('D3',  4, 0,  '8',  {'grace': True}),       #   ~Sa grace (meend to Ri)
        ('E3',  4, 2,  'q',  {'hammer': True}),      # Ri hammered — middle        (4)
        ('E4',  2, 3,  '8',  {}),                    # Ri high — vaadi fades       (2)
    ],  # Total: 2 + 4 + 4 + 2 = 12

    # ═══════════════════════════════════════════════════════════════
    # Bars 15-16: Return to Sa drone — resolution, homecoming
    # Mirror of opening: sparse, still, Sa rings everywhere
    # ═══════════════════════════════════════════════════════════════

    # Bar 15: Ri whispers goodbye, then Sa takes over
    [
        ('E4',  1, 0,  '8',  {'grace': True}),       #   ~Ri — last whisper of vaadi
        ('D2',  6, 0,  'q.', {}),                    # Sa HOME — bass drone        (6)
        ('A2',  5, 0,  'q.', {'chord': True}),       #   Pa drone rings
        ('D3',  4, 0,  'q',  {}),                    # Sa mid octave               (4)
        ('D4',  2, 1,  '8',  {}),                    # Sa high — three octaves     (2)
    ],  # Total: 6 + 4 + 2 = 12

    # Bar 16: Final Sa — all resonance, absolute stillness
    # Only 2 attacks. The raga dissolves back into drone.
    [
        ('D2',  6, 0,  'q.', {'dynamic': 'pp'}),    # Sa bass — final             (6)
        ('A2',  5, 0,  'q.', {'chord': True}),       #   Pa drone
        ('D3',  4, 0,  'q.', {'chord': True}),       #   Sa mid
        ('E4',  1, 0,  '16', {'grace': True}),       #   ~Ri — vanishing trace
        ('D4',  2, 1,  'q.', {}),                    # Sa resolve — stillness      (6)
    ],  # Total: 6 + 6 = 12

]

# ═══════════════════════════════════════════════════════════════
# VERIFICATION
# ═══════════════════════════════════════════════════════════════

DUR_UNITS = {'16': 1, '8': 2, 'q': 4, 'q.': 6, 'h.': 12}
HAMSADHWANI = {'D', 'E', 'F#', 'A', 'C#'}

STRING_FRET_MAP = {
    (1, 0): 'E4', (1, 2): 'F#4', (1, 5): 'A4', (1, 9): 'C#5', (1, 10): 'D5',
    (2, 0): 'C#4', (2, 1): 'D4', (2, 3): 'E4', (2, 5): 'F#4', (2, 8): 'A4',
    (3, 0): 'F#3', (3, 3): 'A3', (3, 7): 'C#4', (3, 8): 'D4',
    (3, 10): 'E4', (3, 12): 'F#4',
    (4, 0): 'D3', (4, 2): 'E3', (4, 4): 'F#3', (4, 7): 'A3',
    (4, 11): 'C#4', (4, 12): 'D4',
    (5, 0): 'A2', (5, 4): 'C#3', (5, 5): 'D3', (5, 7): 'E3',
    (5, 9): 'F#3', (5, 12): 'A3',
    (6, 0): 'D2', (6, 2): 'E2', (6, 4): 'F#2', (6, 7): 'A2',
    (6, 11): 'C#3', (6, 12): 'D3',
}


def verify():
    errors = []
    stats = {'grace_notes': 0, 'held_notes': 0, 'attacks_per_bar': [],
             'total_notes': 0}

    for bar_idx, bar in enumerate(RAGA_BARS, 1):
        total = 0
        attacks = 0
        for pitch, string, fret, dur, flags in bar:
            stats['total_notes'] += 1

            # Check pitch is Hamsadhwani
            note_name = pitch[:-1]
            if note_name not in HAMSADHWANI:
                errors.append(f'Bar {bar_idx}: {pitch} not in Hamsadhwani')

            # Check string/fret mapping
            expected = STRING_FRET_MAP.get((string, fret))
            if expected is None:
                errors.append(
                    f'Bar {bar_idx}: string {string} fret {fret} not in reference')
            elif expected != pitch:
                errors.append(
                    f'Bar {bar_idx}: string {string} fret {fret} should be '
                    f'{expected}, got {pitch}')

            # Check duration validity
            if dur not in DUR_UNITS:
                errors.append(f'Bar {bar_idx}: unknown duration {dur!r}')

            # Count durations (skip chord and grace)
            is_chord = flags.get('chord', False)
            is_grace = flags.get('grace', False)
            if not is_chord and not is_grace:
                total += DUR_UNITS.get(dur, 0)
                attacks += 1

            if is_grace:
                stats['grace_notes'] += 1
            if dur in ('q', 'q.', 'h.') and not is_chord and not is_grace:
                stats['held_notes'] += 1

        if total != 12:
            errors.append(f'Bar {bar_idx}: duration = {total}, expected 12')

        stats['attacks_per_bar'].append(attacks)

    return errors, stats


if __name__ == '__main__':
    print('Hamsadhwani Raga Exploration — variation_raga.py')
    print('=' * 55)

    errors, stats = verify()

    if errors:
        print('\n❌ ERRORS:')
        for e in errors:
            print(f'  {e}')
    else:
        print('✓ All 16 bars pass verification')

    print(f'\nStats:')
    print(f'  Total notes/events:  {stats["total_notes"]}')
    print(f'  Grace notes:         {stats["grace_notes"]}')
    print(f'  Held notes (q/q./h.): {stats["held_notes"]}')
    print(f'  Attacks per bar:     {stats["attacks_per_bar"]}')
    print(f'  Sparsest bar:        {min(stats["attacks_per_bar"])} attacks')
    print(f'  Densest bar:         {max(stats["attacks_per_bar"])} attacks')
    print(f'  Avg attacks/bar:     {sum(stats["attacks_per_bar"])/16:.1f}')

    # Summary of raga character
    print(f'\nRaga character check:')
    print(f'  Grace notes > 20?    {"✓" if stats["grace_notes"] > 20 else "✗"} '
          f'({stats["grace_notes"]})')
    print(f'  Held notes > 20?     {"✓" if stats["held_notes"] > 20 else "✗"} '
          f'({stats["held_notes"]})')
    print(f'  Avg attacks < 5?     {"✓" if sum(stats["attacks_per_bar"])/16 < 5 else "✗"} '
          f'({sum(stats["attacks_per_bar"])/16:.1f})')
