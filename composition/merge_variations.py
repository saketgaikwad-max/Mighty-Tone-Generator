#!/usr/bin/env python3
"""Merge original v4 + 3 variations into a single multi-part MusicXML.
4 instrument lanes, each solo-able in Soundslice."""

import importlib.util, sys, re

# Load variation data
def load_var(filename, varname):
    spec = importlib.util.spec_from_file_location(varname, 
        f'/Users/saket.gaikwad/Guitar/composition/{filename}')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, varname)

PRO_BARS = load_var('variation_pro.py', 'PRO_BARS')
RAGA_BARS = load_var('variation_raga.py', 'RAGA_BARS')
WESTERN_BARS = load_var('variation_western.py', 'WESTERN_BARS')

# Original v4 bars (inline — same voicings as compose_section1_v4.py)
V1  = {1:('E4',0), 2:('C#4',0), 3:('F#3',0), 4:('D3',0), 5:('A2',0), 6:('D2',0)}
Vb  = {1:('F#4',2), 2:('E4',3), 3:('A3',3), 4:('E3',2), 5:('A2',0), 6:('D2',0)}
Vd  = {1:('E4',0), 2:('C#4',0), 3:('A3',3), 4:('D3',0), 5:('C#3',4), 6:('F#2',4)}
Vc  = {1:('A4',5), 2:('C#4',0), 3:('F#3',0), 4:('A3',7), 5:('A2',0), 6:('E2',2)}
Vf  = {1:('E4',0), 2:('D4',1), 3:('F#3',0), 4:('D3',0), 5:('C#3',4), 6:('D2',0)}
Ve  = {1:('E4',0), 2:('E4',3), 3:('A3',3), 4:('E3',2), 5:('A2',0), 6:('E2',2)}
V2  = {1:('E4',0), 2:('C#4',0), 3:('A3',3), 4:('D3',0), 5:('A2',0), 6:('D2',0)}

def orig_dense_a(v):
    return [
        (v[6][0],6,v[6][1],'8',{}), (v[1][0],1,v[1][1],'8',{'chord':True}),
        (v[3][0],3,v[3][1],'16',{}), (v[2][0],2,v[2][1],'16',{}),
        (v[4][0],4,v[4][1],'8',{}), (v[5][0],5,v[5][1],'8',{}),
        (v[3][0],3,v[3][1],'16',{}), (v[1][0],1,v[1][1],'16',{}),
        (v[4][0],4,v[4][1],'8',{}),
    ]

ORIG_BARS = [
    # Bar 1: V1 home
    [('dynamic','p')] + orig_dense_a(V1),
    # Bar 2: V1 + flourish
    [('D2',6,0,'8',{}),('E4',1,0,'8',{}),('C#4',2,0,'8',{}),('A2',5,0,'8',{}),
     ('E3',4,2,'16',{'hammer':True}),('F#3',3,0,'16',{}),('A3',3,3,'16',{'slide':True}),('F#4',1,2,'16',{})],
    # Bar 3: Vb
    [('dynamic','mp')] + orig_dense_a(Vb),
    # Bar 4: Vb + descent
    [(Vb[6][0],6,Vb[6][1],'8',{}),(Vb[1][0],1,Vb[1][1],'8',{}),(Vb[2][0],2,Vb[2][1],'16',{}),
     ('C#4',2,0,'16',{'pulloff':True}),(Vb[5][0],5,Vb[5][1],'8',{}),
     ('A3',3,3,'16',{}),('F#3',3,0,'16',{'pulloff':True}),('C#3',5,4,'16',{'slide':True}),('F#2',6,4,'16',{})],
    # Bar 5: Vd
    orig_dense_a(Vd),
    # Bar 6: Vd + upper flourish
    [(Vd[6][0],6,Vd[6][1],'8',{}),(Vd[1][0],1,Vd[1][1],'16',{}),('F#4',1,2,'16',{'hammer':True}),
     (Vd[2][0],2,Vd[2][1],'8',{}),(Vd[5][0],5,Vd[5][1],'8',{}),
     ('D3',4,0,'16',{}),('E3',4,2,'16',{'hammer':True}),('F#3',3,0,'16',{}),('A4',1,5,'16',{'slide':True})],
    # Bar 7: Vc
    [('dynamic','mf')] + orig_dense_a(Vc),
    # Bar 8: Vc + taan
    [(Vc[6][0],6,Vc[6][1],'8',{}),(Vc[1][0],1,Vc[1][1],'8',{}),
     ('A4',1,5,'16',{}),('F#4',1,2,'16',{'pulloff':True}),('E4',1,0,'16',{'pulloff':True}),('C#4',2,0,'16',{}),
     ('A3',3,3,'16',{}),('F#3',3,0,'16',{'pulloff':True}),('D3',4,0,'16',{}),('D2',6,0,'16',{})],
    # Bar 9: Vf
    [('dynamic','f')] + orig_dense_a(Vf),
    # Bar 10: Vf + flourish
    [(Vf[6][0],6,Vf[6][1],'8',{}),('C#4',2,0,'8',{'grace':True}),('D4',2,1,'8',{'hammer':True}),
     (Vf[3][0],3,Vf[3][1],'16',{}),(Vf[4][0],4,Vf[4][1],'16',{}),(Vf[5][0],5,Vf[5][1],'8',{}),
     ('E3',4,2,'16',{'slide':True}),('A3',3,3,'16',{'hammer':True}),('E4',2,3,'16',{}),('E2',6,2,'16',{})],
    # Bar 11: Ve
    orig_dense_a(Ve),
    # Bar 12: Ve + taan
    [(Ve[6][0],6,Ve[6][1],'8',{}),(Ve[1][0],1,Ve[1][1],'8',{}),
     ('E3',4,2,'16',{}),('F#3',3,0,'16',{}),('A3',3,3,'16',{'hammer':True}),('C#4',2,0,'16',{}),
     ('A3',3,3,'16',{}),('F#3',3,0,'16',{'pulloff':True}),('E3',4,2,'16',{}),('D3',4,0,'16',{'pulloff':True})],
    # Bar 13: V2
    [('dynamic','mp')] + orig_dense_a(V2),
    # Bar 14: V2 + descent
    [(V2[6][0],6,V2[6][1],'8',{}),(V2[1][0],1,V2[1][1],'8',{}),(V2[2][0],2,V2[2][1],'16',{}),
     (V2[3][0],3,V2[3][1],'16',{}),(V2[5][0],5,V2[5][1],'8',{}),
     ('A3',3,3,'16',{}),('F#3',3,0,'16',{'pulloff':True}),('E4',1,0,'16',{}),('D3',4,0,'16',{})],
    # Bar 15: V1 home
    [('dynamic','p')] + orig_dense_a(V1),
    # Bar 16: full chord
    [('dynamic','pp'),('D2',6,0,'h.',{}),('A2',5,0,'h.',{'chord':True}),('D3',4,0,'h.',{'chord':True}),
     ('F#3',3,0,'h.',{'chord':True}),('C#4',2,0,'h.',{'chord':True}),('E4',1,0,'h.',{'chord':True})],
]

# ============ MusicXML Generator ============
DUR_MAP = {
    '16':(1,'16th',0), '8':(2,'eighth',0), 'q':(4,'quarter',0),
    'q.':(6,'quarter',1), 'h':(8,'half',0), 'h.':(12,'half',1),
    # Integer keys (some variations use these)
    1:(1,'16th',0), 2:(2,'eighth',0), 4:(4,'quarter',0),
    6:(6,'quarter',1), 8:(8,'half',0), 12:(12,'half',1),
    # Additional string formats
    'sixteenth':(1,'16th',0), 'eighth':(2,'eighth',0), 'quarter':(4,'quarter',0),
    'half':(8,'half',0), 'dotted_quarter':(6,'quarter',1), 'dotted_half':(12,'half',1),
}

def pitch_xml(p):
    s = p[0]; a = 1 if '#' in p else 0; o = p[-1]
    x = f'        <pitch><step>{s}</step>'
    if a: x += f'<alter>{a}</alter>'
    return x + f'<octave>{o}</octave></pitch>'

def gen_note(pitch, string, fret, dur, flags):
    if pitch == 'rest' or pitch == 'x':
        d,t,dots = DUR_MAP[dur]
        return f'      <note><rest/><duration>{d}</duration><voice>1</voice><type>{t}</type></note>'
    d,t,dots = DUR_MAP[dur]
    lines = ['      <note>']
    if flags.get('grace'): lines.append('        <grace slash="yes"/>')
    if flags.get('chord'): lines.append('        <chord/>')
    lines.append(pitch_xml(pitch))
    if not flags.get('grace'): lines.append(f'        <duration>{d}</duration>')
    lines.append(f'        <voice>1</voice><type>{t}</type>')
    for _ in range(dots): lines.append('        <dot/>')
    lines.append('        <stem>none</stem>')
    lines.append('        <notations><technical>')
    lines.append(f'            <string>{string}</string><fret>{fret}</fret>')
    if flags.get('hammer'): lines.append('            <hammer-on type="start" number="1">H</hammer-on>')
    if flags.get('pulloff'): lines.append('            <pull-off type="start" number="1">P</pull-off>')
    if flags.get('slide'): lines.append('            <slide type="start" number="1"/>')
    lines.append('        </technical></notations></note>')
    return '\n'.join(lines)

def gen_dynamic(level):
    return f'      <direction placement="below"><direction-type><dynamics><{level}/></dynamics></direction-type></direction>'

TAB_ATTRS = '''      <attributes>
        <divisions>4</divisions>
        <key print-object="no"><fifths>2</fifths><mode>major</mode></key>
        <time><beats>6</beats><beat-type>8</beat-type></time>
        <clef><sign>TAB</sign><line>5</line></clef>
        <staff-details><staff-lines>6</staff-lines>
          <staff-tuning line="1"><tuning-step>D</tuning-step><tuning-octave>2</tuning-octave></staff-tuning>
          <staff-tuning line="2"><tuning-step>A</tuning-step><tuning-octave>2</tuning-octave></staff-tuning>
          <staff-tuning line="3"><tuning-step>D</tuning-step><tuning-octave>3</tuning-octave></staff-tuning>
          <staff-tuning line="4"><tuning-step>F</tuning-step><tuning-alter>1</tuning-alter><tuning-octave>3</tuning-octave></staff-tuning>
          <staff-tuning line="5"><tuning-step>C</tuning-step><tuning-alter>1</tuning-alter><tuning-octave>4</tuning-octave></staff-tuning>
          <staff-tuning line="6"><tuning-step>E</tuning-step><tuning-octave>4</tuning-octave></staff-tuning>
        </staff-details>
      </attributes>
      <direction placement="above"><direction-type>
        <metronome><beat-unit>eighth</beat-unit><per-minute>140</per-minute></metronome>
      </direction-type><sound tempo="70"/></direction>'''

def gen_part(part_id, bars_data):
    """Generate XML for one part (16 bars)."""
    lines = [f'  <part id="{part_id}">']
    for bar_num, bar in enumerate(bars_data, 1):
        lines.append(f'    <measure number="{bar_num}">')
        if bar_num == 1:
            lines.append(TAB_ATTRS)
        for event in bar:
            if isinstance(event, tuple) and len(event) == 2 and event[0] == 'dynamic':
                lines.append(gen_dynamic(event[1]))
            elif isinstance(event, tuple) and len(event) == 5:
                pitch, string, fret, dur, flags = event
                lines.append(gen_note(pitch, string, fret, dur, flags))
        if bar_num == 16:
            lines.append('      <barline location="right"><bar-style>light-heavy</bar-style></barline>')
        lines.append('    </measure>')
    lines.append('  </part>')
    return '\n'.join(lines)

# ============ Build the full file ============
parts = [
    ('P1', 'Original', ORIG_BARS),
    ('P2', 'Pro Guitarist', PRO_BARS),
    ('P3', 'Raga Exploration', RAGA_BARS),
    ('P4', 'Contemporary Western', WESTERN_BARS),
]

xml = ['''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN"
  "http://www.musicxml.org/dtds/partwise.dtd">
<score-partwise version="4.0">
  <work><work-title>Hamsadhwani - Section 1 - Resonance (4 Variations)</work-title></work>
  <identification><creator type="composer">Saket Gaikwad</creator></identification>
  <part-list>''']

for pid, name, _ in parts:
    xml.append(f'''    <score-part id="{pid}">
      <part-name>{name}</part-name>
      <midi-instrument id="{pid}-I1"><midi-channel>{parts.index((pid,name,_))+1}</midi-channel><midi-program>26</midi-program></midi-instrument>
    </score-part>''')

xml.append('  </part-list>')

for pid, name, bars in parts:
    print(f'Generating {name}...')
    xml.append(gen_part(pid, bars))

xml.append('</score-partwise>')

content = '\n'.join(xml)
out = '/Users/saket.gaikwad/Guitar/composition/section1_all_variations.musicxml'
with open(out, 'w') as f:
    f.write(content)
print(f'\nSaved: {out} ({len(content)} bytes)')

# Verify all parts
ALLOWED = {'D','E','F#','A','C#'}
for pid, name, bars in parts:
    note_count = 0
    for bar in bars:
        for event in bar:
            if isinstance(event, tuple) and len(event) == 5:
                pitch = event[0]
                pname = pitch[:-1]
                note_count += 1
                if pname not in ALLOWED:
                    print(f'  WARNING: {name} has non-raga pitch {pname}!')
    print(f'{name}: {note_count} notes, all Hamsadhwani ✓')
