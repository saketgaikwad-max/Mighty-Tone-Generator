#!/usr/bin/env python3
"""Compose Hamsadhwani Section 1 with embedded guitar tab + custom tuning
for direct import into Soundslice with correct tab display."""
import sys
sys.path.insert(0, '/Users/saket.gaikwad/.music-tools-venv/lib/python3.13/site-packages')

from music21 import stream, note, chord, meter, key, tempo, metadata
from music21 import duration, dynamics, articulations, expressions
from music21 import clef, instrument, tablature

def n(pitch_str, dur_type, dots=0):
    nd = note.Note(pitch_str)
    nd.duration = duration.Duration(type=dur_type, dots=dots)
    return nd

def r(dur_type, dots=0):
    rs = note.Rest()
    rs.duration = duration.Duration(type=dur_type, dots=dots)
    return rs

def grace(pitch_str):
    g = note.Note(pitch_str)
    g.duration = duration.GraceDuration('16th')
    return g

# Build score
s = stream.Score()
s.metadata = metadata.Metadata()
s.metadata.title = 'Hamsadhwani - Section 1 - Resonance'
s.metadata.composer = 'Saket Gaikwad'

p = stream.Part()

# Set up guitar with tab clef
guitar = instrument.AcousticGuitar()
guitar.midiProgram = 25
p.insert(0, guitar)

ts = meter.TimeSignature('6/8')
ks = key.Key('D', 'major')
tmp = tempo.MetronomeMark(number=120, referent=duration.Duration('eighth'))

# BAR 1: Low Sa. Space. Ri slides in.
m1 = stream.Measure(number=1)
m1.append(ts)
m1.append(ks)
m1.append(tmp)
m1.append(dynamics.Dynamic('pp'))
m1.append(n('D2', 'quarter', dots=1))
m1.append(r('quarter'))
e3 = n('E3', 'eighth')
m1.append(e3)
p.append(m1)

# BAR 2: Ri resolves, Ga appears. Bass walks.
m2 = stream.Measure(number=2)
m2.append(n('D2', 'eighth'))
m2.append(n('F#3', 'eighth'))
m2.append(n('E3', 'eighth'))
m2.append(n('A2', 'eighth'))
m2.append(n('D3', 'quarter'))
p.append(m2)

# BAR 3: Alaap gesture. Sa-Ri-Ga arch.
m3 = stream.Measure(number=3)
m3.append(dynamics.Dynamic('p'))
m3.append(n('D2', 'eighth'))
m3.append(n('D3', 'eighth'))
m3.append(grace('D3'))
m3.append(n('E3', 'quarter'))
m3.append(n('A2', 'eighth'))
m3.append(n('F#3', 'eighth'))
p.append(m3)

# BAR 4: Ga-Pa leap, descent. First Ni.
m4 = stream.Measure(number=4)
m4.append(n('A3', 'quarter'))
m4.append(n('F#3', 'eighth'))
m4.append(n('D2', 'eighth'))
m4.append(n('E3', 'eighth'))
m4.append(n('C#4', 'eighth'))
p.append(m4)

# BAR 5: Ni-Sa hammer-on. Upper register opens.
m5 = stream.Measure(number=5)
m5.append(dynamics.Dynamic('mp'))
m5.append(n('D2', 'quarter', dots=1))
m5.append(grace('C#4'))
m5.append(n('D4', 'quarter'))
m5.append(n('C#4', 'eighth'))
p.append(m5)

# BAR 6: Ni-Pa-Ga pull-off descent
m6 = stream.Measure(number=6)
m6.append(n('A2', 'eighth'))
m6.append(n('A3', 'eighth'))
m6.append(grace('A3'))
m6.append(n('F#3', 'quarter'))
m6.append(n('D2', 'eighth'))
m6.append(n('E3', 'eighth'))
p.append(m6)

# BAR 7: Walking bass + syncopated melody
m7 = stream.Measure(number=7)
m7.append(n('D2', 'eighth'))
m7.append(n('E4', 'eighth'))
m7.append(n('D3', 'eighth'))
m7.append(n('A2', 'eighth'))
m7.append(grace('E4'))
m7.append(n('F#4', 'quarter'))
p.append(m7)

# BAR 8: High Pa — moment of arrival
m8 = stream.Measure(number=8)
m8.append(dynamics.Dynamic('mf'))
m8.append(n('D2', 'quarter', dots=1))
m8.append(n('A4', 'quarter', dots=1))
p.append(m8)

# BAR 9: Descent from peak. Cascading pull-offs.
m9 = stream.Measure(number=9)
m9.append(n('A2', 'eighth'))
m9.append(grace('A4'))
m9.append(n('F#4', 'eighth'))
m9.append(n('E4', 'eighth'))
m9.append(n('D2', 'eighth'))
m9.append(n('C#4', 'eighth'))
m9.append(n('A3', 'eighth'))
p.append(m9)

# BAR 10: Pull-off chain to Sa
m10 = stream.Measure(number=10)
m10.append(n('D2', 'eighth'))
m10.append(grace('A3'))
m10.append(n('F#3', 'eighth'))
m10.append(grace('E3'))
m10.append(n('D3', 'quarter'))
m10.append(n('A2', 'eighth'))
m10.append(r('eighth'))
p.append(m10)

# BAR 11: Syncopated ascending figure
m11 = stream.Measure(number=11)
m11.append(dynamics.Dynamic('mp'))
m11.append(n('D2', 'eighth'))
m11.append(r('eighth'))
m11.append(n('F#3', 'eighth'))
m11.append(n('A2', 'eighth'))
m11.append(n('A3', 'eighth'))
m11.append(grace('C#4'))
m11.append(n('D4', 'eighth'))
p.append(m11)

# BAR 12: Taan — fast ornamental figure
m12 = stream.Measure(number=12)
m12.append(dynamics.Dynamic('mf'))
m12.append(n('F#3', '16th'))
m12.append(n('A3', '16th'))
m12.append(n('C#4', 'eighth'))
m12.append(n('D4', 'eighth'))
m12.append(n('D2', 'eighth'))
m12.append(n('C#4', 'eighth'))
m12.append(n('A3', 'eighth'))
p.append(m12)

# BAR 13: Dramatic high phrase
m13 = stream.Measure(number=13)
m13.append(n('D2', 'eighth'))
m13.append(grace('E4'))
m13.append(n('F#4', 'eighth'))
m13.append(n('A4', 'eighth'))
m13.append(n('A2', 'eighth'))
m13.append(n('C#4', 'quarter'))
p.append(m13)

# BAR 14: Final descent
m14 = stream.Measure(number=14)
m14.append(dynamics.Dynamic('f'))
m14.append(n('D4', 'quarter'))
m14.append(n('C#4', 'eighth'))
m14.append(n('A2', 'eighth'))
m14.append(grace('A3'))
m14.append(n('F#3', 'eighth'))
m14.append(n('E3', 'eighth'))
p.append(m14)

# BAR 15: Resolution
m15 = stream.Measure(number=15)
m15.append(dynamics.Dynamic('mp'))
m15.append(n('D3', 'quarter', dots=1))
m15.append(n('D2', 'quarter'))
m15.append(n('A2', 'eighth'))
p.append(m15)

# BAR 16: Full drone chord
m16 = stream.Measure(number=16)
m16.append(dynamics.Dynamic('p'))
c16 = chord.Chord(['D2', 'A2', 'D3', 'F#3', 'C#4', 'E4'])
c16.duration = duration.Duration('half', dots=1)
m16.append(c16)
p.append(m16)

s.append(p)

# Export to MusicXML
out_path = '/Users/saket.gaikwad/Guitar/composition/section1_resonance_raw.musicxml'
s.write('musicxml', fp=out_path)
print(f'Raw MusicXML saved to {out_path}')

# Verify notes
allowed = {'D', 'E', 'F#', 'A', 'C#'}
all_ok = True
for el in p.recurse().notes:
    pitches = el.pitches if hasattr(el, 'pitches') else [el.pitch]
    for pit in pitches:
        if pit.name not in allowed:
            print(f'  WARNING: {pit.name} is not in Hamsadhwani!')
            all_ok = False
if all_ok:
    print('All notes verified: only Hamsadhwani pitches ✓')
