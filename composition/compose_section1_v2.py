#!/usr/bin/env python3
"""Generate complete MusicXML with TAB + notation for Hamsadhwani Section 1.
Every note has string/fret data. Single part, single instrument."""

# Note-to-string/fret mapping for tuning D-A-D-F#-C#-E (low to high)
# MusicXML string 1 = highest (E4), string 6 = lowest (D2)
STRING_FRET = {
    'D2':  (6, 0),
    'E2':  (6, 2),
    'F#2': (6, 4),
    'A2':  (5, 0),
    'C#3': (5, 4),
    'D3':  (4, 0),
    'E3':  (4, 2),
    'F#3': (3, 0),
    'A3':  (3, 3),
    'C#4': (2, 0),
    'D4':  (2, 1),
    'E4':  (1, 0),
    'F#4': (1, 2),
    'A4':  (1, 5),
}

DIV = 4  # divisions per quarter note
# Duration map: name -> (divisions, type_name, dots)
DUR = {
    '16':  (1,  'sixteenth', 0),
    '8':   (2,  'eighth',    0),
    'q':   (4,  'quarter',   0),
    'q.':  (6,  'quarter',   1),
    'h':   (8,  'half',      0),
    'h.':  (12, 'half',      1),
}

def note_xml(pitch, dur_key, is_grace=False, is_chord=False, dynamic=None):
    """Generate XML for a single note with string/fret technical data."""
    dur_val, dur_type, dots = DUR[dur_key]
    string, fret = STRING_FRET[pitch]
    
    lines = []
    if dynamic:
        lines.append(f'      <direction placement="below"><direction-type><dynamics><{dynamic}/></dynamics></direction-type></direction>')
    
    if is_grace:
        lines.append('      <note>')
        lines.append(f'        <grace slash="yes"/>')
    elif is_chord:
        lines.append('      <note>')
        lines.append('        <chord/>')
    else:
        lines.append('      <note>')
    
    # Pitch
    step = pitch[:-1].replace('#', '')
    alter = '1' if '#' in pitch else None
    octave = pitch[-1]
    lines.append('        <pitch>')
    lines.append(f'          <step>{step}</step>')
    if alter:
        lines.append(f'          <alter>{alter}</alter>')
    lines.append(f'          <octave>{octave}</octave>')
    lines.append('        </pitch>')
    
    # Duration (not for grace notes)
    if not is_grace:
        lines.append(f'        <duration>{dur_val}</duration>')
    
    lines.append('        <voice>1</voice>')
    lines.append(f'        <type>{dur_type}</type>')
    for _ in range(dots):
        lines.append('        <dot/>')
    lines.append('        <stem>none</stem>')
    
    # Technical: string + fret
    lines.append('        <notations>')
    lines.append('          <technical>')
    lines.append(f'            <string>{string}</string>')
    lines.append(f'            <fret>{fret}</fret>')
    lines.append('          </technical>')
    lines.append('        </notations>')
    lines.append('      </note>')
    return '\n'.join(lines)

def rest_xml(dur_key):
    dur_val, dur_type, dots = DUR[dur_key]
    lines = [
        '      <note>',
        '        <rest/>',
        f'        <duration>{dur_val}</duration>',
        '        <voice>1</voice>',
        f'        <type>{dur_type}</type>',
    ]
    for _ in range(dots):
        lines.append('        <dot/>')
    lines.append('      </note>')
    return '\n'.join(lines)

# Build the full MusicXML
xml_parts = []

# Header
xml_parts.append('''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">
<score-partwise version="4.0">
  <work><work-title>Hamsadhwani - Section 1 - Resonance</work-title></work>
  <identification>
    <creator type="composer">Saket Gaikwad</creator>
  </identification>
  <part-list>
    <score-part id="P1">
      <part-name>Acoustic Guitar</part-name>
      <score-instrument id="P1-I1">
        <instrument-name>Acoustic Guitar</instrument-name>
      </score-instrument>
      <midi-instrument id="P1-I1">
        <midi-channel>1</midi-channel>
        <midi-program>26</midi-program>
      </midi-instrument>
    </score-part>
  </part-list>
  <part id="P1">''')

# ═══ Measure 1: attributes + first bar ═══
xml_parts.append('''    <measure number="1">
      <attributes>
        <divisions>4</divisions>
        <key print-object="no">
          <fifths>2</fifths>
          <mode>major</mode>
        </key>
        <time>
          <beats>6</beats>
          <beat-type>8</beat-type>
        </time>
        <clef>
          <sign>TAB</sign>
          <line>5</line>
        </clef>
        <staff-details>
          <staff-lines>6</staff-lines>
          <staff-tuning line="1">
            <tuning-step>D</tuning-step>
            <tuning-octave>2</tuning-octave>
          </staff-tuning>
          <staff-tuning line="2">
            <tuning-step>A</tuning-step>
            <tuning-octave>2</tuning-octave>
          </staff-tuning>
          <staff-tuning line="3">
            <tuning-step>D</tuning-step>
            <tuning-octave>3</tuning-octave>
          </staff-tuning>
          <staff-tuning line="4">
            <tuning-step>F</tuning-step>
            <tuning-alter>1</tuning-alter>
            <tuning-octave>3</tuning-octave>
          </staff-tuning>
          <staff-tuning line="5">
            <tuning-step>C</tuning-step>
            <tuning-alter>1</tuning-alter>
            <tuning-octave>4</tuning-octave>
          </staff-tuning>
          <staff-tuning line="6">
            <tuning-step>E</tuning-step>
            <tuning-octave>4</tuning-octave>
          </staff-tuning>
        </staff-details>
      </attributes>
      <direction placement="above">
        <direction-type>
          <metronome><beat-unit>eighth</beat-unit><per-minute>120</per-minute></metronome>
        </direction-type>
        <sound tempo="60"/>
      </direction>''')

# Bar 1: Low Sa held, then Ri slides in on beat 6
xml_parts.append(note_xml('D2', 'q.', dynamic='pp'))     # Sa drone, 3 beats
xml_parts.append(rest_xml('q'))                            # silence beats 4-5
xml_parts.append(note_xml('E3', '8'))                      # Ri enters beat 6
xml_parts.append('    </measure>')

# Bar 2: Bass walks. Ga appears. Phrase breathes.
xml_parts.append('    <measure number="2">')
xml_parts.append(note_xml('D2', '8'))                      # Bass Sa
xml_parts.append(note_xml('F#3', '8'))                     # Ga (melody)
xml_parts.append(note_xml('E3', '8'))                      # Ri
xml_parts.append(note_xml('A2', '8'))                      # Bass Pa
xml_parts.append(note_xml('D3', 'q'))                      # Mid Sa held
xml_parts.append('    </measure>')

# Bar 3: Alaap gesture. Grace note into Ri.
xml_parts.append('    <measure number="3">')
xml_parts.append(note_xml('D2', '8', dynamic='p'))         # Bass Sa
xml_parts.append(note_xml('D3', '8'))                      # Mid Sa pickup
xml_parts.append(note_xml('D3', '8', is_grace=True))       # Grace (hammer)
xml_parts.append(note_xml('E3', 'q'))                      # Ri HELD (vaadi!)
xml_parts.append(note_xml('A2', '8'))                      # Bass Pa
xml_parts.append(note_xml('F#3', '8'))                     # Ga arrives
xml_parts.append('    </measure>')

# Bar 4: Ga-Pa leap! Then descent. First Ni peek.
xml_parts.append('    <measure number="4">')
xml_parts.append(note_xml('A3', 'q'))                      # Pa! The leap
xml_parts.append(note_xml('F#3', '8'))                     # Pull-off to Ga
xml_parts.append(note_xml('D2', '8'))                      # Bass Sa
xml_parts.append(note_xml('E3', '8'))                      # Ri
xml_parts.append(note_xml('C#4', '8'))                     # Ni! First appearance
xml_parts.append('    </measure>')

# Bar 5: Ni-Sa hammer-on. Upper register opens.
xml_parts.append('    <measure number="5">')
xml_parts.append(note_xml('D2', 'q.', dynamic='mp'))       # Bass drone 3 beats
xml_parts.append(note_xml('C#4', '8', is_grace=True))      # Grace Ni
xml_parts.append(note_xml('D4', 'q'))                      # Hammer to upper Sa
xml_parts.append(note_xml('C#4', '8'))                     # Ni pulls back
xml_parts.append('    </measure>')

# Bar 6: Descending Ni-Pa-Ga with pull-offs
xml_parts.append('    <measure number="6">')
xml_parts.append(note_xml('A2', '8'))                      # Bass Pa
xml_parts.append(note_xml('A3', '8'))                      # Melody Pa
xml_parts.append(note_xml('A3', '8', is_grace=True))       # Grace pull-off
xml_parts.append(note_xml('F#3', 'q'))                     # Ga HELD
xml_parts.append(note_xml('D2', '8'))                      # Bass Sa
xml_parts.append(note_xml('E3', '8'))                      # Ri answers
xml_parts.append('    </measure>')

# Bar 7: Walking bass + syncopated high melody
xml_parts.append('    <measure number="7">')
xml_parts.append(note_xml('D2', '8'))                      # Bass Sa
xml_parts.append(note_xml('E4', '8'))                      # HIGH Ri! Register jump
xml_parts.append(note_xml('D3', '8'))                      # Bass mid-Sa
xml_parts.append(note_xml('A2', '8'))                      # Bass Pa
xml_parts.append(note_xml('E4', '8', is_grace=True))       # Grace slide
xml_parts.append(note_xml('F#4', 'q'))                     # High Ga HELD
xml_parts.append('    </measure>')

# Bar 8: High Pa — moment of arrival. Two voices sustain.
xml_parts.append('    <measure number="8">')
xml_parts.append(note_xml('D2', 'q.', dynamic='mf'))       # Bass drone
xml_parts.append(note_xml('A4', 'q.'))                     # HIGH Pa peak! Full bar
xml_parts.append('    </measure>')

# Bar 9: Cascading descent from the peak
xml_parts.append('    <measure number="9">')
xml_parts.append(note_xml('A2', '8'))                      # Bass Pa
xml_parts.append(note_xml('A4', '8', is_grace=True))       # Grace from peak
xml_parts.append(note_xml('F#4', '8'))                     # Pull to Ga
xml_parts.append(note_xml('E4', '8'))                      # Ri
xml_parts.append(note_xml('D2', '8'))                      # Bass Sa
xml_parts.append(note_xml('C#4', '8'))                     # Ni
xml_parts.append(note_xml('A3', '8'))                      # Pa (lower octave)
xml_parts.append('    </measure>')

# Bar 10: Pull-off chain resolving to Sa
xml_parts.append('    <measure number="10">')
xml_parts.append(note_xml('D2', '8'))                      # Bass Sa
xml_parts.append(note_xml('A3', '8', is_grace=True))       # Grace Pa
xml_parts.append(note_xml('F#3', '8'))                     # Pull to Ga
xml_parts.append(note_xml('E3', '8', is_grace=True))       # Grace Ri
xml_parts.append(note_xml('D3', 'q'))                      # Sa HELD (resolution)
xml_parts.append(note_xml('A2', '8'))                      # Bass Pa
xml_parts.append(rest_xml('8'))                             # Breath
xml_parts.append('    </measure>')

# Bar 11: Syncopated ascending figure
xml_parts.append('    <measure number="11">')
xml_parts.append(note_xml('D2', '8', dynamic='mp'))        # Bass Sa
xml_parts.append(rest_xml('8'))                             # Space (syncopation!)
xml_parts.append(note_xml('F#3', '8'))                     # Ga off-beat
xml_parts.append(note_xml('A2', '8'))                      # Bass Pa
xml_parts.append(note_xml('A3', '8'))                      # Pa melody
xml_parts.append(note_xml('C#4', '8', is_grace=True))      # Grace Ni
xml_parts.append(note_xml('D4', '8'))                      # Hammer to Sa
xml_parts.append('    </measure>')

# Bar 12: Taan — fast ornamental 16ths then descent
xml_parts.append('    <measure number="12">')
xml_parts.append(note_xml('F#3', '16', dynamic='mf'))      # Quick Ga
xml_parts.append(note_xml('A3', '16'))                     # Quick Pa
xml_parts.append(note_xml('C#4', '8'))                     # Ni lands
xml_parts.append(note_xml('D4', '8'))                      # Upper Sa
xml_parts.append(note_xml('D2', '8'))                      # Bass anchor
xml_parts.append(note_xml('C#4', '8'))                     # Ni
xml_parts.append(note_xml('A3', '8'))                      # Pa
xml_parts.append('    </measure>')

# Bar 13: Dramatic high phrase
xml_parts.append('    <measure number="13">')
xml_parts.append(note_xml('D2', '8'))                      # Bass Sa
xml_parts.append(note_xml('E4', '8', is_grace=True))       # Grace slide
xml_parts.append(note_xml('F#4', '8'))                     # High Ga
xml_parts.append(note_xml('A4', '8'))                      # High Pa
xml_parts.append(note_xml('A2', '8'))                      # Bass Pa
xml_parts.append(note_xml('C#4', 'q'))                     # Ni HELD (yearning)
xml_parts.append('    </measure>')

# Bar 14: Final weighted descent
xml_parts.append('    <measure number="14">')
xml_parts.append(note_xml('D4', 'q', dynamic='f'))         # Upper Sa held
xml_parts.append(note_xml('C#4', '8'))                     # Ni pull-off
xml_parts.append(note_xml('A2', '8'))                      # Bass Pa
xml_parts.append(note_xml('A3', '8', is_grace=True))       # Grace Pa
xml_parts.append(note_xml('F#3', '8'))                     # Pull to Ga
xml_parts.append(note_xml('E3', '8'))                      # Ri (penultimate)
xml_parts.append('    </measure>')

# Bar 15: Resolution — Sa holds, bass confirms
xml_parts.append('    <measure number="15">')
xml_parts.append(note_xml('D3', 'q.', dynamic='mp'))       # Sa HELD 3 beats
xml_parts.append(note_xml('D2', 'q'))                      # Low Sa confirms
xml_parts.append(note_xml('A2', '8'))                      # Pa seals it
xml_parts.append('    </measure>')

# Bar 16: Full Hamsadhwani chord rings out
xml_parts.append('    <measure number="16">')
xml_parts.append(note_xml('D2', 'h.', dynamic='p'))        # Sa bass
xml_parts.append(note_xml('A2', 'h.', is_chord=True))      # Pa
xml_parts.append(note_xml('D3', 'h.', is_chord=True))      # Sa
xml_parts.append(note_xml('F#3', 'h.', is_chord=True))     # Ga
xml_parts.append(note_xml('C#4', 'h.', is_chord=True))     # Ni
xml_parts.append(note_xml('E4', 'h.', is_chord=True))      # Ri
xml_parts.append('''      <barline location="right">
        <bar-style>light-heavy</bar-style>
      </barline>''')
xml_parts.append('    </measure>')

# Footer
xml_parts.append('  </part>')
xml_parts.append('</score-partwise>')

# Write
xml_content = '\n'.join(xml_parts)
out_path = '/Users/saket.gaikwad/Guitar/composition/section1_resonance.musicxml'
with open(out_path, 'w', encoding='utf-8') as f:
    f.write(xml_content)

print(f'Saved: {out_path}')
print(f'Size: {len(xml_content)} bytes')

# Verify all pitches
all_pitches = set()
for pitch in STRING_FRET:
    note_name = pitch[:-1]  # strip octave
    all_pitches.add(note_name)
hamsadhwani = {'D', 'E', 'F#', 'A', 'C#'}
extra = all_pitches - hamsadhwani
if extra:
    print(f'WARNING: Non-raga pitches in mapping: {extra}')
else:
    print('All pitch mappings verified: only Hamsadhwani notes ✓')
    
# Verify string/fret math
CHROMATIC = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
OPEN_STRINGS = {6: 'D2', 5: 'A2', 4: 'D3', 3: 'F#3', 2: 'C#4', 1: 'E4'}
for pitch, (string, fret) in STRING_FRET.items():
    open_note = OPEN_STRINGS[string]
    open_step = open_note[:-1]
    open_oct = int(open_note[-1])
    open_idx = CHROMATIC.index(open_step) + open_oct * 12
    target_step = pitch[:-1]
    target_oct = int(pitch[-1])
    target_idx = CHROMATIC.index(target_step) + target_oct * 12
    calc_fret = target_idx - open_idx
    if calc_fret != fret:
        print(f'FRET ERROR: {pitch} on string {string}: expected fret {calc_fret}, got {fret}')
    
print('All string/fret calculations verified ✓')
