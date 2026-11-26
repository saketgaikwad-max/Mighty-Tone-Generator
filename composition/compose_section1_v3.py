#!/usr/bin/env python3
"""Hamsadhwani Section 1 - Resonance (v3)
Proper fingerpicking: picking through chord voicings with walking bass.

HARMONIC PLAN (2 bars per voicing):
Bass melody: Sa-Sa-Ri-Ga-Pa-Ga-Ri-Sa (ascending arch, then descent = raga arc)

Bars 1-2:  V1  (0-0-0-0-0-0) D-A-D-F#-C#-E   Bass: D2(Sa) HOME
Bars 3-4:  V6  (0-0-2-0-0-0) D-A-E-F#-C#-E   Bass: D2(Sa) inner Ri
Bars 5-6:  V14 (2-0-0-0-0-0) E-A-D-F#-C#-E   Bass: E2(Ri)
Bars 7-8:  V11 (4-0-0-0-0-0) F#-A-D-F#-C#-E  Bass: F#2(Ga)
Bars 9-10: V10 (7-0-0-0-0-0) A-A-D-F#-C#-E   Bass: A2(Pa) PEAK
Bars 11-12:V13 (4-0-0-3-0-0) F#-A-D-A-C#-E   Bass: F#2(Ga) descent
Bars 13-14:V15 (2-0-0-3-0-0) E-A-D-A-C#-E    Bass: E2(Ri) descent
Bars 15-16:V1  (0-0-0-0-0-0) D-A-D-F#-C#-E   Bass: D2(Sa) HOME

Picking pattern per bar (6/8):
Beat 1: [Bass + Top] pinch
Beat 2: S4 inner voice
Beat 3: S5 upper voice
Beat 4: S2 Pa drone
Beat 5: S4 inner voice
Beat 6: S3 pedal/mid
"""

# String/fret mapping for each voicing
VOICINGS = {
    'V1':  {1: ('E4',  0), 2: ('C#4', 0), 3: ('F#3', 0), 4: ('D3',  0), 5: ('A2', 0), 6: ('D2',  0)},
    'V6':  {1: ('E4',  0), 2: ('C#4', 0), 3: ('F#3', 0), 4: ('E3',  2), 5: ('A2', 0), 6: ('D2',  0)},
    'V14': {1: ('E4',  0), 2: ('C#4', 0), 3: ('F#3', 0), 4: ('D3',  0), 5: ('A2', 0), 6: ('E2',  2)},
    'V11': {1: ('E4',  0), 2: ('C#4', 0), 3: ('F#3', 0), 4: ('D3',  0), 5: ('A2', 0), 6: ('F#2', 4)},
    'V10': {1: ('E4',  0), 2: ('C#4', 0), 3: ('F#3', 0), 4: ('D3',  0), 5: ('A2', 0), 6: ('A2',  7)},
    'V13': {1: ('E4',  0), 2: ('C#4', 0), 3: ('A3',  3), 4: ('D3',  0), 5: ('A2', 0), 6: ('F#2', 4)},
    'V15': {1: ('E4',  0), 2: ('C#4', 0), 3: ('A3',  3), 4: ('D3',  0), 5: ('A2', 0), 6: ('E2',  2)},
}
# Note: string numbering here: 1=highest(E4), 6=lowest(D2)
# Matching MusicXML convention

DIV = 4  # divisions per quarter

def pitch_xml(pitch):
    step = pitch[0]
    alter = 1 if '#' in pitch else 0
    octave = pitch[-1]
    lines = [f'        <pitch><step>{step}</step>']
    if alter:
        lines.append(f'          <alter>{alter}</alter>')
    lines.append(f'          <octave>{octave}</octave></pitch>')
    return '\n'.join(lines)

def note(pitch, string, fret, dur, is_chord=False, is_grace=False, 
         hammer=False, pulloff=False, slide=False):
    """Generate one <note> element."""
    dur_map = {'16': (1,'16th',0), '8': (2,'eighth',0), 'q': (4,'quarter',0),
               'q.': (6,'quarter',1), 'h': (8,'half',0), 'h.': (12,'half',1)}
    dur_val, dur_type, dots = dur_map[dur]
    
    lines = ['      <note>']
    if is_grace:
        lines.append('        <grace slash="yes"/>')
    if is_chord:
        lines.append('        <chord/>')
    lines.append(pitch_xml(pitch))
    if not is_grace:
        lines.append(f'        <duration>{dur_val}</duration>')
    lines.append('        <voice>1</voice>')
    lines.append(f'        <type>{dur_type}</type>')
    for _ in range(dots):
        lines.append('        <dot/>')
    lines.append('        <stem>none</stem>')
    
    # Notations with technical data
    tech_extras = []
    if hammer:
        tech_extras.append('            <hammer-on type="start" number="1">H</hammer-on>')
    if pulloff:
        tech_extras.append('            <pull-off type="start" number="1">P</pull-off>')
    if slide:
        tech_extras.append('            <slide type="start" number="1"/>')
    
    lines.append('        <notations>')
    lines.append('          <technical>')
    lines.append(f'            <string>{string}</string>')
    lines.append(f'            <fret>{fret}</fret>')
    for te in tech_extras:
        lines.append(te)
    lines.append('          </technical>')
    lines.append('        </notations>')
    lines.append('      </note>')
    return '\n'.join(lines)

def rest(dur):
    dur_map = {'16': (1,'16th',0), '8': (2,'eighth',0), 'q': (4,'quarter',0),
               'q.': (6,'quarter',1), 'h.': (12,'half',1)}
    dur_val, dur_type, dots = dur_map[dur]
    lines = ['      <note>', '        <rest/>',
             f'        <duration>{dur_val}</duration>',
             '        <voice>1</voice>', f'        <type>{dur_type}</type>']
    for _ in range(dots):
        lines.append('        <dot/>')
    lines.append('      </note>')
    return '\n'.join(lines)

def dynamic(level):
    return f'      <direction placement="below"><direction-type><dynamics><{level}/></dynamics></direction-type></direction>'

def picking_bar_a(v, dyn=None):
    """Standard picking pattern through voicing v.
    Beat 1: [S6+S1] pinch, Beat 2: S3, Beat 3: S2, Beat 4: S5, Beat 5: S3, Beat 6: S4"""
    lines = []
    if dyn:
        lines.append(dynamic(dyn))
    s6 = v[6]; s1 = v[1]; s3 = v[3]; s2 = v[2]; s5 = v[5]; s4 = v[4]
    lines.append(note(s6[0], 6, s6[1], '8'))                    # Beat 1: Bass
    lines.append(note(s1[0], 1, s1[1], '8', is_chord=True))     # Beat 1: Top (pinch)
    lines.append(note(s3[0], 3, s3[1], '8'))                    # Beat 2: Inner
    lines.append(note(s2[0], 2, s2[1], '8'))                    # Beat 3: Upper
    lines.append(note(s5[0], 5, s5[1], '8'))                    # Beat 4: Pa drone
    lines.append(note(s3[0], 3, s3[1], '8'))                    # Beat 5: Inner
    lines.append(note(s4[0], 4, s4[1], '8'))                    # Beat 6: Mid pedal
    return '\n'.join(lines)

def picking_bar_b(v, transition_note=None):
    """Variation pattern. Beat 1: Bass alone, Beat 2: Top, Beat 3: Upper, 
    Beat 4: Pa, Beat 5: Inner, Beat 6: Mid or transition"""
    lines = []
    s6 = v[6]; s1 = v[1]; s3 = v[3]; s2 = v[2]; s5 = v[5]; s4 = v[4]
    lines.append(note(s6[0], 6, s6[1], '8'))                    # Beat 1: Bass alone
    lines.append(note(s1[0], 1, s1[1], '8'))                    # Beat 2: Top
    lines.append(note(s2[0], 2, s2[1], '8'))                    # Beat 3: Upper
    lines.append(note(s5[0], 5, s5[1], '8'))                    # Beat 4: Pa
    lines.append(note(s3[0], 3, s3[1], '8'))                    # Beat 5: Inner
    if transition_note:
        tn = transition_note
        lines.append(note(tn[0], tn[1], tn[2], '8', slide=True)) # Beat 6: Walk to next
    else:
        lines.append(note(s4[0], 4, s4[1], '8'))                # Beat 6: Mid pedal
    return '\n'.join(lines)

# ============================================
# BUILD THE FULL MUSICXML
# ============================================
xml = []

xml.append('''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN"
  "http://www.musicxml.org/dtds/partwise.dtd">
<score-partwise version="4.0">
  <work><work-title>Hamsadhwani - Section 1 - Resonance</work-title></work>
  <identification><creator type="composer">Saket Gaikwad</creator></identification>
  <part-list>
    <score-part id="P1">
      <part-name>Acoustic Guitar</part-name>
      <midi-instrument id="P1-I1">
        <midi-channel>1</midi-channel><midi-program>26</midi-program>
      </midi-instrument>
    </score-part>
  </part-list>
  <part id="P1">''')

# MEASURE 1 — with attributes
xml.append('''    <measure number="1">
      <attributes>
        <divisions>4</divisions>
        <key print-object="no"><fifths>2</fifths><mode>major</mode></key>
        <time><beats>6</beats><beat-type>8</beat-type></time>
        <clef><sign>TAB</sign><line>5</line></clef>
        <staff-details>
          <staff-lines>6</staff-lines>
          <staff-tuning line="1">
            <tuning-step>D</tuning-step><tuning-octave>2</tuning-octave>
          </staff-tuning>
          <staff-tuning line="2">
            <tuning-step>A</tuning-step><tuning-octave>2</tuning-octave>
          </staff-tuning>
          <staff-tuning line="3">
            <tuning-step>D</tuning-step><tuning-octave>3</tuning-octave>
          </staff-tuning>
          <staff-tuning line="4">
            <tuning-step>F</tuning-step><tuning-alter>1</tuning-alter><tuning-octave>3</tuning-octave>
          </staff-tuning>
          <staff-tuning line="5">
            <tuning-step>C</tuning-step><tuning-alter>1</tuning-alter><tuning-octave>4</tuning-octave>
          </staff-tuning>
          <staff-tuning line="6">
            <tuning-step>E</tuning-step><tuning-octave>4</tuning-octave>
          </staff-tuning>
        </staff-details>
      </attributes>
      <direction placement="above">
        <direction-type><metronome><beat-unit>eighth</beat-unit><per-minute>120</per-minute></metronome></direction-type>
        <sound tempo="60"/>
      </direction>''')

# Bar 1: V1 pattern A
xml.append(picking_bar_a(VOICINGS['V1'], dyn='pp'))
xml.append('    </measure>')

# Bar 2: V1 pattern B, transition walk to V6 (S4 gets E3 in next voicing)
xml.append('    <measure number="2">')
v = VOICINGS['V1']
xml.append(note(v[6][0], 6, v[6][1], '8'))           # Bass D2
xml.append(note(v[1][0], 1, v[1][1], '8'))           # Top E4
xml.append(note(v[2][0], 2, v[2][1], '8'))           # C#4
xml.append(note(v[5][0], 5, v[5][1], '8'))           # A2
xml.append(note('D3', 4, 0, '8'))                     # D3 pedal
xml.append(note('D3', 4, 0, '8', is_grace=True))      # Grace: D3 hammer...
xml.append(note('E3', 4, 2, '8', hammer=True))        # ...to E3 (tease next voicing)
xml.append('    </measure>')

# Bar 3: V6 pattern A — inner voice is now Ri(E3) on S4
xml.append('    <measure number="3">')
xml.append(picking_bar_a(VOICINGS['V6'], dyn='p'))
xml.append('    </measure>')

# Bar 4: V6 pattern B, transition: bass will walk D2→E2
xml.append('    <measure number="4">')
xml.append(picking_bar_b(VOICINGS['V6'], transition_note=('E2', 6, 2)))
xml.append('    </measure>')

# Bar 5: V14 pattern A — bass is Ri(E2)
xml.append('    <measure number="5">')
xml.append(picking_bar_a(VOICINGS['V14']))
xml.append('    </measure>')

# Bar 6: V14 pattern B, transition: bass walks E2→F#2
xml.append('    <measure number="6">')
xml.append(picking_bar_b(VOICINGS['V14'], transition_note=('F#2', 6, 4)))
xml.append('    </measure>')

# Bar 7: V11 pattern A — bass is Ga(F#2)
xml.append('    <measure number="7">')
xml.append(picking_bar_a(VOICINGS['V11'], dyn='mp'))
xml.append('    </measure>')

# Bar 8: V11 with melodic embellishment — S1 slides E4→F#4
xml.append('    <measure number="8">')
v = VOICINGS['V11']
xml.append(note(v[6][0], 6, v[6][1], '8'))           # Bass F#2
xml.append(note('E4', 1, 0, '8', is_grace=True))      # Grace: Ri...
xml.append(note('F#4', 1, 2, '8', slide=True))        # ...slides to Ga (top voice moves!)
xml.append(note(v[2][0], 2, v[2][1], '8'))            # C#4
xml.append(note(v[5][0], 5, v[5][1], '8'))            # A2
xml.append(note(v[3][0], 3, v[3][1], '8'))            # F#3
xml.append(note('A2', 6, 7, '8', slide=True))         # Walk F#2→A2 (to next bass)
xml.append('    </measure>')

# Bar 9: V10 pattern A — bass is Pa(A2) THE PEAK
xml.append('    <measure number="9">')
xml.append(picking_bar_a(VOICINGS['V10'], dyn='mf'))
xml.append('    </measure>')

# Bar 10: V10 with Ni→Sa hammer on S2
xml.append('    <measure number="10">')
v = VOICINGS['V10']
xml.append(note(v[6][0], 6, v[6][1], '8'))           # Bass A2(low)
xml.append(note(v[1][0], 1, v[1][1], '8'))            # Top E4
xml.append(note('C#4', 2, 0, '8', is_grace=True))     # Grace: Ni...
xml.append(note('D4', 2, 1, '8', hammer=True))        # ...hammers to Sa! Peak moment
xml.append(note(v[5][0], 5, v[5][1], '8'))            # A2 drone
xml.append(note(v[3][0], 3, v[3][1], '8'))            # F#3
xml.append(note('F#2', 6, 4, '8', slide=True))        # Walk A2→F#2 (descent begins)
xml.append('    </measure>')

# Bar 11: V13 pattern A — bass Ga(F#2), S3 now has Pa(A3)
xml.append('    <measure number="11">')
xml.append(picking_bar_a(VOICINGS['V13']))
xml.append('    </measure>')

# Bar 12: V13 with pull-off A3→F#3 on S3
xml.append('    <measure number="12">')
v = VOICINGS['V13']
xml.append(note(v[6][0], 6, v[6][1], '8'))           # Bass F#2
xml.append(note(v[1][0], 1, v[1][1], '8'))            # Top E4
xml.append(note(v[2][0], 2, v[2][1], '8'))            # C#4
xml.append(note(v[5][0], 5, v[5][1], '8'))            # A2
xml.append(note('A3', 3, 3, '8', is_grace=True))      # Grace: Pa...
xml.append(note('F#3', 3, 0, '8', pulloff=True))      # ...pulls off to Ga
xml.append(note('E2', 6, 2, '8', slide=True))         # Walk F#2→E2
xml.append('    </measure>')

# Bar 13: V15 pattern A — bass Ri(E2), S3 has Pa(A3)
xml.append('    <measure number="13">')
xml.append(picking_bar_a(VOICINGS['V15'], dyn='mp'))
xml.append('    </measure>')

# Bar 14: V15 pattern B, transition: bass walks E2→D2 (home!)
xml.append('    <measure number="14">')
xml.append(picking_bar_b(VOICINGS['V15'], transition_note=('D2', 6, 0)))
xml.append('    </measure>')

# Bar 15: V1 HOME — return pattern with dynamic shift
xml.append('    <measure number="15">')
xml.append(picking_bar_a(VOICINGS['V1'], dyn='p'))
xml.append('    </measure>')

# Bar 16: Full Hamsadhwani chord, all 6 strings ring
xml.append('    <measure number="16">')
xml.append(dynamic('pp'))
xml.append(note('D2',  6, 0, 'h.'))                   # All 6 strings
xml.append(note('A2',  5, 0, 'h.', is_chord=True))
xml.append(note('D3',  4, 0, 'h.', is_chord=True))
xml.append(note('F#3', 3, 0, 'h.', is_chord=True))
xml.append(note('C#4', 2, 0, 'h.', is_chord=True))
xml.append(note('E4',  1, 0, 'h.', is_chord=True))
xml.append('      <barline location="right"><bar-style>light-heavy</bar-style></barline>')
xml.append('    </measure>')

xml.append('  </part>')
xml.append('</score-partwise>')

# Write
content = '\n'.join(xml)
out = '/Users/saket.gaikwad/Guitar/composition/section1_resonance.musicxml'
with open(out, 'w') as f:
    f.write(content)
print(f'Saved: {out} ({len(content)} bytes)')

# Verify all notes are Hamsadhwani
ALLOWED = {'D', 'E', 'F#', 'A', 'C#'}
import re
pitches_found = set()
for m in re.finditer(r"<step>(\w+?)</step>.*?(?:<alter>1</alter>)?.*?<octave>(\d)</octave>", content, re.DOTALL):
    step = m.group(1)
    # check for alter
    segment = content[m.start():m.end()]
    if '<alter>1</alter>' in segment:
        step += '#'
    pitches_found.add(step)

non_raga = pitches_found - ALLOWED
if non_raga:
    print(f'WARNING: Non-raga pitches: {non_raga}')
else:
    print(f'All pitches verified: {pitches_found} ⊂ Hamsadhwani ✓')

# Verify bar durations
print('\nBar duration check (should all = 12 divisions):')
bars_ok = True
# Simple check: count duration values between measure tags
import re
for m_match in re.finditer(r'<measure number="(\d+)">(.*?)</measure>', content, re.DOTALL):
    bar_num = m_match.group(1)
    bar_content = m_match.group(2)
    total = 0
    for d_match in re.finditer(r'<duration>(\d+)</duration>', bar_content):
        total += int(d_match.group(1))
    if total != 12 and bar_num != '0':
        print(f'  Bar {bar_num}: {total} divisions (WRONG!)')
        bars_ok = False
if bars_ok:
    print('  All bars = 12 divisions ✓')
