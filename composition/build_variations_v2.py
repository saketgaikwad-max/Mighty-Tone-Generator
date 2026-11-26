#!/usr/bin/env python3
"""3 Variations built ON TOP of v4 baseline.
Same approach: voicing-based picking, fretted shapes, walking bass, dense 16th patterns.
Differences: voicing choices, flourish complexity, rhythmic character."""

DUR_MAP = {'16':(1,'16th',0), '8':(2,'eighth',0), 'q':(4,'quarter',0),
           'q.':(6,'quarter',1), 'h.':(12,'half',1)}

def px(p):
    s=p[0]; a=1 if '#' in p else 0; o=p[-1]
    x=f'        <pitch><step>{s}</step>'
    if a: x+=f'<alter>{a}</alter>'
    return x+f'<octave>{o}</octave></pitch>'

def N(pitch,string,fret,dur,chord=False,grace=False,hammer=False,pulloff=False,slide=False):
    d,t,dots=DUR_MAP[dur]
    L=['      <note>']
    if grace: L.append('        <grace slash="yes"/>')
    if chord: L.append('        <chord/>')
    L.append(px(pitch))
    if not grace: L.append(f'        <duration>{d}</duration>')
    L.append(f'        <voice>1</voice><type>{t}</type>')
    for _ in range(dots): L.append('        <dot/>')
    L.append('        <stem>none</stem><notations><technical>')
    L.append(f'            <string>{string}</string><fret>{fret}</fret>')
    if hammer: L.append('            <hammer-on type="start" number="1">H</hammer-on>')
    if pulloff: L.append('            <pull-off type="start" number="1">P</pull-off>')
    if slide: L.append('            <slide type="start" number="1"/>')
    L.append('        </technical></notations></note>')
    return '\n'.join(L)

def R(dur):
    d,t,dots=DUR_MAP[dur]
    x=f'      <note><rest/><duration>{d}</duration><voice>1</voice><type>{t}</type>'
    for _ in range(dots): x+='<dot/>'
    return x+'</note>'

def D(level):
    return f'      <direction placement="below"><direction-type><dynamics><{level}/></dynamics></direction-type></direction>'

# === V4 PATTERNS (the approved baseline) ===
def da(v):
    """Dense A: pinch + 16th pair + pedal + bass + 16th pair + pedal"""
    return [N(v[6][0],6,v[6][1],'8'), N(v[1][0],1,v[1][1],'8',chord=True),
            N(v[3][0],3,v[3][1],'16'), N(v[2][0],2,v[2][1],'16'),
            N(v[4][0],4,v[4][1],'8'), N(v[5][0],5,v[5][1],'8'),
            N(v[3][0],3,v[3][1],'16'), N(v[1][0],1,v[1][1],'16'),
            N(v[4][0],4,v[4][1],'8')]

# === EVEN DENSER PATTERN (for Pro) ===
def da_pro(v):
    """All 16ths except pinch: 11 notes per bar"""
    return [N(v[6][0],6,v[6][1],'8'), N(v[1][0],1,v[1][1],'8',chord=True),
            N(v[3][0],3,v[3][1],'16'), N(v[2][0],2,v[2][1],'16'),
            N(v[4][0],4,v[4][1],'16'), N(v[5][0],5,v[5][1],'16'),
            N(v[3][0],3,v[3][1],'16'), N(v[1][0],1,v[1][1],'16'),
            N(v[2][0],2,v[2][1],'16'), N(v[4][0],4,v[4][1],'16')]
    # 2 + 1+1 + 1+1 + 1+1 + 1+1 = 10... need 12
    # Fix: make pinch a quarter to fill the gap

# Actually let me recalculate: 2(pinch) + 8×1(16ths) = 10. Need 12.
# Solution: pinch as quarter (4) + 8 16ths (8) = 12 ✓
def da_pro(v):
    """Pro dense: quarter pinch + 8 sixteenths = 12"""
    return [N(v[6][0],6,v[6][1],'q'), N(v[1][0],1,v[1][1],'q',chord=True),
            N(v[3][0],3,v[3][1],'16'), N(v[2][0],2,v[2][1],'16'),
            N(v[4][0],4,v[4][1],'16'), N(v[5][0],5,v[5][1],'16'),
            N(v[3][0],3,v[3][1],'16'), N(v[1][0],1,v[1][1],'16'),
            N(v[2][0],2,v[2][1],'16'), N(v[4][0],4,v[4][1],'16')]
    # 4 + 8×1 = 12 ✓

# === VOICINGS ===
# Same as v4 plus additional shapes for variety
V1  = {1:('E4',0), 2:('C#4',0), 3:('F#3',0), 4:('D3',0), 5:('A2',0), 6:('D2',0)}
Vb  = {1:('F#4',2), 2:('E4',3), 3:('A3',3), 4:('E3',2), 5:('A2',0), 6:('D2',0)}
Vd  = {1:('E4',0), 2:('C#4',0), 3:('A3',3), 4:('D3',0), 5:('C#3',4), 6:('F#2',4)}
Vc  = {1:('A4',5), 2:('C#4',0), 3:('F#3',0), 4:('A3',7), 5:('A2',0), 6:('E2',2)}
Vf  = {1:('E4',0), 2:('D4',1), 3:('F#3',0), 4:('D3',0), 5:('C#3',4), 6:('D2',0)}
Ve  = {1:('E4',0), 2:('E4',3), 3:('A3',3), 4:('E3',2), 5:('A2',0), 6:('E2',2)}
V2  = {1:('E4',0), 2:('C#4',0), 3:('A3',3), 4:('D3',0), 5:('A2',0), 6:('D2',0)}

# Additional voicings for variety across variations
Vg = {1:('A4',5), 2:('E4',3), 3:('A3',3), 4:('E3',2), 5:('A2',0), 6:('E2',2)}  # Ri bass, high Pa
Vh = {1:('F#4',2), 2:('C#4',0), 3:('A3',3), 4:('F#3',4), 5:('C#3',4), 6:('F#2',4)} # Ga bass, all fretted
Vi = {1:('E4',0), 2:('D4',1), 3:('A3',3), 4:('E3',2), 5:('A2',0), 6:('D2',0)}  # Sa bass, Ri cluster

# Verify new voicings
CHROM = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
OPEN = {6:'D2',5:'A2',4:'D3',3:'F#3',2:'C#4',1:'E4'}
for name,v in [('Vg',Vg),('Vh',Vh),('Vi',Vi)]:
    for s,(p,f) in v.items():
        op=OPEN[s]; oi=CHROM.index(op[:-1])+int(op[-1])*12
        ti=CHROM.index(p[:-1])+int(p[-1])*12
        assert ti-oi==f, f'{name} S{s}: {op}+{f}≠{p}'
        assert p[:-1] in {'D','E','F#','A','C#'}, f'{name} S{s}: {p} not Hamsadhwani!'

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

FINAL_CHORD = [N('D2',6,0,'h.'), N('A2',5,0,'h.',chord=True), N('D3',4,0,'h.',chord=True),
               N('F#3',3,0,'h.',chord=True), N('C#4',2,0,'h.',chord=True), N('E4',1,0,'h.',chord=True)]

def write_variation(title, bars, filepath):
    xml = [f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN"
  "http://www.musicxml.org/dtds/partwise.dtd">
<score-partwise version="4.0">
  <work><work-title>{title}</work-title></work>
  <identification><creator type="composer">Saket Gaikwad</creator></identification>
  <part-list><score-part id="P1"><part-name>Acoustic Guitar</part-name>
    <midi-instrument id="P1-I1"><midi-channel>1</midi-channel><midi-program>26</midi-program></midi-instrument>
  </score-part></part-list>
  <part id="P1">''']
    for i,bar in enumerate(bars,1):
        xml.append(f'    <measure number="{i}">')
        if i==1: xml.append(TAB_ATTRS)
        xml.extend(bar)
        if i==16: xml.append('      <barline location="right"><bar-style>light-heavy</bar-style></barline>')
        xml.append('    </measure>')
    xml.append('  </part></score-partwise>')
    content = '\n'.join(xml)
    with open(filepath,'w') as f: f.write(content)
    # Verify
    import re
    ok=True
    for mm in re.finditer(r'<measure number="(\d+)">(.*?)</measure>',content,re.DOTALL):
        bn=mm.group(1); bc=mm.group(2); total=0
        for n in bc.split('<note>')[1:]:
            if '<chord/>' in n or '<grace' in n: continue
            dm=re.search(r'<duration>(\d+)</duration>',n)
            if dm: total+=int(dm.group(1))
        if total!=12: print(f'  {title} bar {bn}: {total} (WRONG!)'); ok=False
    status = '✓' if ok else 'ERRORS'
    print(f'  {filepath} — {status}')

# ╔══════════════════════════════════════════════════════════════╗
# ║  VARIATION 1: PRO GUITARIST                                  ║
# ║  Same voicing progression as v4 but:                         ║
# ║  - da_pro pattern (quarter pinch + 8 sixteenths = denser)   ║
# ║  - Longer flourishes (6-8 note 16th runs)                   ║
# ║  - Double hammer/pull-off cascades                           ║
# ║  - Uses higher positions on S3/S4 for octave reach          ║
# ╚══════════════════════════════════════════════════════════════╝
PRO = [
    # Bar 1: V1 home — pro dense pattern
    [D('mp')] + da_pro(V1),
    # Bar 2: V1 → Vb with 6-note flourish
    [N('D2',6,0,'q'), N('E4',1,0,'q',chord=True),  # Pinch held (4 div)
     # 8 sixteenths = fast Ri→Ga→Pa→Ni→Sa→Ni→Pa→Ga run
     N('E3',4,2,'16',hammer=True), N('F#3',3,0,'16'), N('A3',3,3,'16',slide=True),
     N('C#4',2,0,'16'), N('D4',2,1,'16',hammer=True), N('C#4',2,0,'16',pulloff=True),
     N('A3',3,3,'16'), N('F#4',1,2,'16',slide=True)],  # 4+8=12 ✓
    # Bar 3: Vb — pro dense
    [D('mf')] + da_pro(Vb),
    # Bar 4: Vb → Vd with descending cascade
    [N('D2',6,0,'8'), N('F#4',1,2,'8'),  # bass+top (4 div)
     # Pull-off cascade: F#4→E4→C#4→A3→F#3→C#3→F#2→D2 — 8 sixteenths
     N('F#4',1,2,'16'), N('E4',1,0,'16',pulloff=True),
     N('C#4',2,0,'16'), N('A3',3,3,'16',slide=True),
     N('F#3',3,0,'16',pulloff=True), N('C#3',5,4,'16',slide=True),
     N('F#2',6,4,'16'), N('A2',5,0,'16')],  # 2+2+8=12 ✓
    # Bar 5: Vd — pro dense
    da_pro(Vd),
    # Bar 6: Vd → Vc ascending taan
    [N('F#2',6,4,'8'), N('E4',1,0,'8'),  # bass+top (4 div)
     # Ascending taan: D3→E3→F#3→A3→C#4→D4→E4→F#4
     N('D3',4,0,'16'), N('E3',4,2,'16',hammer=True),
     N('F#3',3,0,'16'), N('A3',3,3,'16',hammer=True),
     N('C#4',2,0,'16'), N('D4',2,1,'16',hammer=True),
     N('E4',1,0,'16'), N('A4',1,5,'16',slide=True)],  # 2+2+8=12 ✓
    # Bar 7: Vc PEAK — all sixteenths!
    [D('f'),
     N('E2',6,2,'16'), N('A4',1,5,'16',chord=True),  # pinch (1 div, chord=0)
     N('C#4',2,0,'16'), N('F#3',3,0,'16'),
     N('A3',4,7,'16'), N('A2',5,0,'16'),
     N('F#3',3,0,'16'), N('C#4',2,0,'16'),
     N('A4',1,5,'16'), N('E2',6,2,'16'),
     N('A3',4,7,'16'), N('F#3',3,0,'16'),
     N('D3',4,0,'16')],  # 13×1=13, minus chord=12 ✓
    # Bar 8: Vc — 3-octave descending waterfall
    [N('A4',1,5,'16'), N('F#4',1,2,'16',pulloff=True), N('E4',1,0,'16',pulloff=True),
     N('C#4',2,0,'16'), N('A3',3,3,'16'), N('F#3',3,0,'16',pulloff=True),
     N('D3',4,0,'16'), N('C#3',5,4,'16',slide=True),
     N('A2',5,0,'16'), N('F#2',6,4,'16',slide=True),
     N('E2',6,2,'16',pulloff=True), N('D2',6,0,'16',pulloff=True)],  # 12 ✓
    # Bar 9: Vf — pro dense
    [D('mf')] + da_pro(Vf),
    # Bar 10: Vf → Ve with hammer cascade
    [N('D2',6,0,'16'), N('E4',1,0,'16'),
     N('C#4',2,0,'16',grace=True), N('D4',2,1,'16',hammer=True),
     N('E4',2,3,'16',hammer=True),
     N('F#3',3,0,'16'), N('A3',3,3,'16',hammer=True), N('C#4',3,7,'16',hammer=True),
     N('A3',3,3,'16'), N('F#3',3,0,'16',pulloff=True),
     N('E3',4,2,'16'), N('E2',6,2,'16',slide=True), N('A2',5,0,'16')],
    # non-grace: 13×1=13, grace=0 → 12 counted ✓
    # Bar 11: Ve — pro dense
    da_pro(Ve),
    # Bar 12: Ve → V2 ascending+descending double taan
    [N('E2',6,2,'16'), N('A2',5,0,'16'),  # bass pair
     # Up: E3→F#3→A3→C#4
     N('E3',4,2,'16'), N('F#3',3,0,'16'), N('A3',3,3,'16',hammer=True), N('C#4',2,0,'16'),
     # Down: A3→F#3→E3→D3
     N('A3',3,3,'16'), N('F#3',3,0,'16',pulloff=True), N('E3',4,2,'16'), N('D3',4,0,'16',pulloff=True)],  # 10×1 + 2 bass = wait
    # Recount: 10 sixteenths = 10. Need 12. Fix: make first 2 eighths
    # Actually 12 sixteenths = 12 ✓ (I have 10 events but they're all 16ths... let me count: 12 notes × 1 div = 12. But I only have 10 notes. Need 12.)
    # Fix: add 2 more notes
    # Let me redo bar 12:
]
# Fix bar 12:
PRO[11] = [
    N('E2',6,2,'16'), N('E4',1,0,'16'),  # bass+top
    N('E3',4,2,'16'), N('F#3',3,0,'16'), N('A3',3,3,'16',hammer=True), N('C#4',2,0,'16'),  # ascending
    N('A3',3,3,'16'), N('F#3',3,0,'16',pulloff=True), N('E3',4,2,'16'), N('D3',4,0,'16',pulloff=True),  # descending  
    N('A2',5,0,'16'), N('D2',6,0,'16')  # bass landing
]  # 12×1 = 12 ✓

PRO.extend([
    # Bar 13: V2 — pro dense
    [D('mp')] + da_pro(V2),
    # Bar 14: V2 → V1 gentle descent with ornaments
    [N('D2',6,0,'8'), N('E4',1,0,'8'),  # 4 div
     N('C#4',2,0,'16'), N('A3',3,3,'16'),
     N('A2',5,0,'8'),  # 2 div
     N('A3',3,3,'16',grace=True), N('F#3',3,0,'16',pulloff=True),
     N('E3',4,2,'16',grace=True), N('D3',4,0,'16',pulloff=True),
     N('E4',1,0,'16'), N('D2',6,0,'16')],  # 2+2+1+1+2+0+1+0+1+1+1=12 ✓
    # Bar 15: V1 — pro dense home
    [D('p')] + da_pro(V1),
    # Bar 16: full chord
    [D('pp')] + FINAL_CHORD,
])

# ╔══════════════════════════════════════════════════════════════╗
# ║  VARIATION 2: RAGA EXPLORATION                               ║
# ║  Same voicing approach but:                                  ║
# ║  - Some beats use quarter notes (held, meditative)           ║
# ║  - Grace notes for gamakas within the voicing picking       ║
# ║  - Different voicing progression (more drone, different path)║
# ║  - Pakad phrase (Pa-Ga-Ri-Sa) woven into picking pattern   ║
# ║  Still picks through voicings, still has walking bass       ║
# ╚══════════════════════════════════════════════════════════════╝
RAGA = [
    # Bar 1: V1 home — but with held notes and grace
    [D('pp'),
     N('D2',6,0,'q.'), N('E4',1,0,'q.',chord=True),  # Sa+Ri pinch HELD (6 div)
     N('F#3',3,0,'16',grace=True), N('A3',3,3,'16',slide=True),  # grace Ga→Pa meend
     N('A2',5,0,'q')],  # Pa held (4 div) → 6+0+1+1+4=12 wait that's 12 but grace=0
    # Recount: 6(q.) + 0(grace) + 1(16) + 1(16) + 4(q) = 12 ✓
]
# Hmm, the grace note takes 0 duration but the 16th after it takes 1. But I have grace→slide, which means the grace plays then the A3 lands. So: q.(6) + grace(0) + 16th(1) + 16th... wait, the grace is on F#3 and the slide is on A3. The A3 is a regular 16th. Then I need:
# q.(6) + grace(0) + 16(1) = only 7 so far. Then A2 q(4) = 11. Need 1 more.
# Let me fix: q.(6) + 16(1) + 16(1) + q(4) = 12 ✓ with the grace before one of the 16ths

RAGA[0] = [D('pp'),
    N('D2',6,0,'q.'), N('E4',1,0,'q.',chord=True),  # Sa+Ri held 3 beats
    N('F#3',3,0,'16'), N('C#4',2,0,'16'),  # Ga, Ni (voicing tones)
    N('A2',5,0,'q')]  # Pa held 2 beats → 6+1+1+4=12 ✓

RAGA.extend([
    # Bar 2: V1 — da pattern (same density as v4)
    da(V1),
    # Bar 3: Vi (Ri cluster) — held Ri with gamaka
    [D('p'),
     N('D2',6,0,'8'), N('E4',1,0,'8',chord=True),  # pinch
     N('E3',4,2,'16',grace=True), N('F#3',3,0,'16',hammer=True),  # gamaka Ri→Ga
     N('E3',4,2,'q'),  # Ri HELD — vaadi emphasis (4 div)
     N('A2',5,0,'8'),  # Pa
     N('D3',4,0,'8')],  # Sa pedal → 2+0+1+4+2+2=11... 
    # Fix: 2(pinch) + 0(grace) + 1(16) + 4(q) + 2(8) + 2(8) = 11. Need 12.
    # Add one more 16th: 2+0+1+1+4+2+2=12 ✓
])
RAGA[2] = [D('p'),
    N('D2',6,0,'8'), N('E4',1,0,'8',chord=True),
    N('E3',4,2,'16',grace=True), N('F#3',3,0,'16',hammer=True),
    N('E3',4,2,'16'),  # Ri extra
    N('C#4',2,0,'q'),  # Ni held
    N('A2',5,0,'8'),
    N('D3',4,0,'8')]  # 2+0+1+1+4+2+2=12 ✓

RAGA.extend([
    # Bar 4: Vi → Vd transition with Ga-Ri-Sa phrase
    [N('D2',6,0,'8'), N('E4',1,0,'8'),
     N('A3',3,3,'16',grace=True), N('F#3',3,0,'16',pulloff=True),  # Pa→Ga pull
     N('E3',4,2,'16'), N('D3',4,0,'16',pulloff=True),  # Ri→Sa pull
     N('A2',5,0,'8'),
     N('F#2',6,4,'8',slide=True)],  # walk to Vd bass → 2+2+0+1+1+1+2+2=11... 
])
# Fix bar 4: 2+2+0+1+1+1+2+2 = 11 with grace. Grace=0, so: 2+2+1+1+1+2+2=11. Need 12.
# Make the last note a quarter: 2+2+1+1+1+1+4=12 ✓
RAGA[3] = [
    N('D2',6,0,'8'), N('E4',1,0,'8'),
    N('A3',3,3,'16',grace=True), N('F#3',3,0,'16',pulloff=True),
    N('E3',4,2,'16'), N('D3',4,0,'16',pulloff=True),
    N('C#4',2,0,'16'), N('A2',5,0,'16'),
    N('F#2',6,4,'q',slide=True)]  # 2+2+0+1+1+1+1+1+4=13... still wrong
# Let me just be precise: grace doesn't count. So real notes: 8+8+16+16+16+16+q = 2+2+1+1+1+1+4=12 ✓
RAGA[3] = [
    N('D2',6,0,'8'), N('E4',1,0,'8'),
    N('F#3',3,0,'16'), N('E3',4,2,'16'),  # Ga, Ri
    N('D3',4,0,'16'), N('C#4',2,0,'16'),  # Sa, Ni
    N('A2',5,0,'8'),
    N('F#2',6,4,'q',slide=True)]  # 2+2+1+1+1+1+2+4=14... no.
# 2+2+1+1+1+1+2+4 = 14. Too many. Let me simplify:
RAGA[3] = [
    N('D2',6,0,'8'), N('E4',1,0,'8'),
    N('F#3',3,0,'8'),  # Ga
    N('E3',4,2,'8'),  # Ri  
    N('D3',4,0,'8'),  # Sa
    N('F#2',6,4,'8',slide=True)]  # 6×2 = 12 ✓

RAGA.extend([
    # Bar 5: Vd — da pattern
    da(Vd),
    # Bar 6: Vd with grace ornaments on inner voices
    [N('F#2',6,4,'8'), N('E4',1,0,'8',chord=True),
     N('C#4',2,0,'16',grace=True), N('A3',3,3,'q',slide=True),  # grace Ni→Pa meend, Pa held
     N('C#3',5,4,'8'),  # low Ni
     N('D3',4,0,'16'), N('E3',4,2,'16',hammer=True),  # Sa→Ri hammer
     N('F#3',3,0,'8')],  # Ga → 2+0+4+2+1+1+2=12 ✓
    # Bar 7: Vc (peak) — da pattern
    [D('mf')] + da(Vc),
    # Bar 8: Vc with sustained high Pa + gamaka
    [N('E2',6,2,'8'), N('A4',1,5,'q.',chord=True),  # Ri bass + HIGH Pa held 3 beats
     N('C#4',2,0,'16'), N('F#3',3,0,'16'),
     N('A2',5,0,'8'),
     N('F#3',3,0,'16',grace=True), N('A3',3,3,'16',hammer=True),  # grace Ga→Pa gamaka
     N('C#4',2,0,'8')],  # Ni → 2+1+1+2+0+1+2=9... 
])
# Recount bar 8: pinch takes 2 for bass (8th), chord takes 0 (held). Then: 2+1+1+2+0+1+2 = 9. Need 12.
# The chord q. = 6 div, bass 8th = 2 div. The chord overlaps with bass. After the pinch (beat 1, 2 div), forward position is 2. Then 16+16+8+grace+16+8 = 1+1+2+0+1+2 = 7. Total = 2+7 = 9.
# Fix: make bass a q. too so it fills 6, then remaining = 6 div of notes.
# Actually: bass 8(2 div). The chord doesn't advance. So after beat 1: position = 2. Remaining = 10 div.
# I need 10 div of notes: 16+16+8+16+16+8+8 = 1+1+2+1+1+2+2 = 10 ✓
RAGA[7] = [
    N('E2',6,2,'8'), N('A4',1,5,'8',chord=True),  # pinch (2 div)
    N('C#4',2,0,'16'), N('F#3',3,0,'16'),  # Ni, Ga (2 div)
    N('A2',5,0,'8'),  # Pa (2 div)
    N('F#3',3,0,'16',grace=True), N('A3',3,3,'16',hammer=True),  # gamaka (0+1 div)
    N('C#4',2,0,'16'), N('D4',2,1,'16',hammer=True),  # Ni→Sa (2 div)
    N('A3',4,7,'8'),  # Pa on S4 (2 div)
    N('F#3',3,0,'8')]  # Ga → 2+1+1+2+0+1+1+1+2+2 = 13... still wrong!
# I keep making arithmetic errors. Let me be super careful.
# Each duration: 8th=2, 16th=1, grace=0, chord=0
# bass(2) + chord(0) + 16(1) + 16(1) + 8(2) + grace(0) + 16(1) + 16(1) + 16(1) + 8(2) + 8(2) 
# = 2+0+1+1+2+0+1+1+1+2+2 = 13. That's 13!
# Remove one note. Drop the last 8th: 2+0+1+1+2+0+1+1+1+2 = 11. Still wrong.
# Simpler approach:
RAGA[7] = [
    N('E2',6,2,'8'), N('A4',1,5,'8',chord=True),  # pinch 2
    N('C#4',2,0,'8'),  # Ni 2
    N('A2',5,0,'8'),  # Pa 2
    N('F#3',3,0,'16',grace=True), N('A3',3,3,'16',hammer=True),  # gamaka 0+1
    N('F#3',3,0,'16'), N('D3',4,0,'16'),  # Ga, Sa 1+1
    N('A3',4,7,'q')]  # Pa held 4 → 2+2+2+0+1+1+1+4 = 13... NO.
# OK: 2+0+2+2+0+1+1+1+4 = 13. The chord(0) doesn't count but I'm overcounting somewhere.
# Let me list only non-chord non-grace:
# E2(8)=2, C#4(8)=2, A2(8)=2, A3(16)=1, F#3(16)=1, D3(16)=1, A3(q)=4 = 2+2+2+1+1+1+4=13
# TOO MANY. Remove the q, make it 8th: 2+2+2+1+1+1+2 = 11. Not enough.
# Make A2 a 16th instead: 2+2+1+1+1+1+4 = 12 ✓!
RAGA[7] = [
    N('E2',6,2,'8'), N('A4',1,5,'8',chord=True),  # pinch
    N('C#4',2,0,'8'),  # Ni
    N('A2',5,0,'16'),  # Pa (shorter)
    N('F#3',3,0,'16',grace=True), N('A3',3,3,'16',hammer=True),  # gamaka
    N('F#3',3,0,'16'),  # Ga
    N('D3',4,0,'16'),  # Sa
    N('A3',4,7,'q')]  # Pa held → 2+2+1+0+1+1+1+4=12 ✓

RAGA.extend([
    # Bar 9: Vf — da pattern  
    [D('mp')] + da(Vf),
    # Bar 10: Vf with pakad: Pa-Ga-Ri-Sa within picking
    [N('D2',6,0,'8'), N('E4',1,0,'8'),
     N('A3',3,3,'8'),  # Pa (pakad start)
     N('F#3',3,0,'8',pulloff=True),  # Ga
     N('E3',4,2,'8'),  # Ri (vaadi)
     N('D3',4,0,'8',pulloff=True)],  # Sa → 6×2=12 ✓ — the pakad IS the picking pattern
    # Bar 11: Ve — da pattern
    da(Ve),
    # Bar 12: Ve with Ri emphasis — held vaadi
    [N('E2',6,2,'8'), N('E4',1,0,'8',chord=True),
     N('E3',4,2,'q'),  # Ri HELD prominently (vaadi moment)
     N('A2',5,0,'8'),
     N('A3',3,3,'16'), N('E4',2,3,'16'),  # Pa, Ri high
     N('E3',4,2,'8')],  # Ri again → 2+4+2+1+1+2=12 ✓
    # Bar 13: V2 — da pattern
    [D('p')] + da(V2),
    # Bar 14: V2 → V1 with Ri-Sa resolution
    [N('D2',6,0,'8'), N('E4',1,0,'8'),
     N('C#4',2,0,'8'),  # Ni
     N('A3',3,3,'8'),  # Pa
     N('E3',4,2,'16',grace=True), N('F#3',3,0,'16',hammer=True),  # gamaka
     N('E3',4,2,'q')],  # Ri held → 2+2+2+2+0+1+4=13... grace=0 so: 2+2+2+2+1+4=13 NOPE
])
# Fix bar 14: 2+2+2+2+1+4=13. Drop one 8th or shorten:
RAGA[13] = [
    N('D2',6,0,'8'), N('E4',1,0,'8'),
    N('C#4',2,0,'8'),
    N('A2',5,0,'8'),
    N('E3',4,2,'16',grace=True), N('F#3',3,0,'16',hammer=True),  # gamaka
    N('E3',4,2,'16'),  # Ri
    N('D3',4,0,'16',pulloff=True)]  # Sa → 2+2+2+2+0+1+1+1=11... no.
# Non-grace: 2+2+2+2+1+1+1 = 11. Need 12. Make C#4 a quarter:
RAGA[13] = [
    N('D2',6,0,'8'), N('E4',1,0,'8'),
    N('C#4',2,0,'q'),  # Ni held
    N('A2',5,0,'8'),
    N('E3',4,2,'16',grace=True), N('F#3',3,0,'16',hammer=True),
    N('E3',4,2,'8')]  # Ri → 2+2+4+2+0+1+2=13... STILL 13 because grace=0 means I have 2+2+4+2+1+2=13
# Real notes only: D2(2)+E4(2)+C#4(4)+A2(2)+F#3(1)+E3(2)=13. One note too many.
# Remove A2: 2+2+4+1+2=11. Add a 16th: 2+2+4+1+1+2=12 ✓
RAGA[13] = [
    N('D2',6,0,'8'), N('E4',1,0,'8'),
    N('C#4',2,0,'q'),  # Ni held (4)
    N('F#3',3,0,'16',grace=True), N('E3',4,2,'16',pulloff=True),  # gamaka Ga→Ri
    N('D3',4,0,'16'),  # Sa
    N('E3',4,2,'8')]  # Ri → 2+2+4+0+1+1+2=12 ✓

RAGA.extend([
    # Bar 15: V1 home — da pattern with pp
    [D('pp')] + da(V1),
    # Bar 16: full chord
    FINAL_CHORD,
])

# ╔══════════════════════════════════════════════════════════════╗
# ║  VARIATION 3: CONTEMPORARY WESTERN                           ║
# ║  Same voicing approach but:                                  ║
# ║  - Consistent Travis bass (S6 beat 1, S5 beat 4)            ║
# ║  - Syncopated upper voices (16ths on "and" beats)           ║
# ║  - Different voicing path (Western chord-progression feel)  ║
# ║  - Some rests as rhythmic elements                           ║
# ║  Still picks through voicings, walking bass                 ║
# ╚══════════════════════════════════════════════════════════════╝

def travis_a(v):
    """Travis pattern: bass on 1, 16th pairs on 2+3, bass on 4, syncopated upper on 5+6"""
    return [N(v[6][0],6,v[6][1],'8'),  # Beat 1: Bass
            N(v[3][0],3,v[3][1],'16'), N(v[1][0],1,v[1][1],'16'),  # Beat 2: syncopated pair
            N(v[2][0],2,v[2][1],'16'), N(v[4][0],4,v[4][1],'16'),  # Beat 3: upper+pedal
            N(v[5][0],5,v[5][1],'8'),  # Beat 4: Pa bass
            N(v[1][0],1,v[1][1],'16'), N(v[3][0],3,v[3][1],'16'),  # Beat 5: top+inner syncopated
            N(v[4][0],4,v[4][1],'8')]  # Beat 6: pedal
    # 2+1+1+1+1+2+1+1+2 = 12 ✓

WEST = [
    # Bar 1: V1 home — Travis pattern
    [D('mp')] + travis_a(V1),
    # Bar 2: V1 with syncopated flourish
    [N('D2',6,0,'8'), N('E4',1,0,'8'),
     N('F#3',3,0,'16'), N('C#4',2,0,'16'),
     N('A2',5,0,'8'),
     N('E4',1,0,'16'), N('F#3',3,0,'16',hammer=True),
     N('D3',4,0,'16'), N('E3',4,2,'16',hammer=True)],  # 2+2+1+1+2+1+1+1+1=12 ✓
    # Bar 3: Vh (Ga bass, all fretted — "F#m" feel) — Travis
    [D('mf')] + travis_a(Vh),
    # Bar 4: Vh with pull-off embellishment
    [N('F#2',6,4,'8'), N('F#4',1,2,'8'),
     N('C#4',2,0,'16'), N('A3',3,3,'16'),
     N('C#3',5,4,'8'),  # low Ni bass
     N('F#3',3,0,'16',grace=True), N('A3',3,3,'16',hammer=True),  # Ga→Pa
     N('C#4',2,0,'16'), N('F#3',4,4,'16')],  # 2+2+1+1+2+0+1+1+1=11... grace=0: 2+2+1+1+2+1+1+1=11
]
# Fix bar 4: need 12. Make C#3 a quarter: 2+2+1+1+4+1+1+1=13. Too much.
# Make first 2 notes a pinch: 2(chord)+1+1+2+0+1+1+1+2=11... 
# Simplify: all 8ths except one spot:
WEST[3] = [
    N('F#2',6,4,'8'), N('F#4',1,2,'8'),
    N('C#4',2,0,'16'), N('A3',3,3,'16'),
    N('C#3',5,4,'8'),
    N('A3',3,3,'16'), N('F#3',3,0,'16',pulloff=True),
    N('C#4',2,0,'8')]  # 2+2+1+1+2+1+1+2=12 ✓

WEST.extend([
    # Bar 5: Vc (Pa bass — "A" chord feel) — Travis
    travis_a(Vc),
    # Bar 6: Vc with high Pa ornament
    [N('E2',6,2,'8'), N('A4',1,5,'8'),  # Ri bass + high Pa
     N('C#4',2,0,'16'), N('F#3',3,0,'16'),
     N('A2',5,0,'8'),  # Pa bass
     N('E4',1,0,'16',grace=True), N('F#4',1,2,'16',hammer=True),  # Ri→Ga slide
     N('A3',4,7,'16'), N('D3',4,0,'16')],  # Pa, Sa → 2+2+1+1+2+0+1+1+1=11
])
# Fix bar 6: 2+2+1+1+2+1+1+1=11. Need 12. Add one more 16th:
WEST[5] = [
    N('E2',6,2,'8'), N('A4',1,5,'8'),
    N('C#4',2,0,'16'), N('F#3',3,0,'16'),
    N('A2',5,0,'8'),
    N('E4',1,0,'16',grace=True), N('F#4',1,2,'16',hammer=True),
    N('A3',4,7,'16'), N('D3',4,0,'16'),
    N('A2',5,0,'8')]  # → 2+2+1+1+2+0+1+1+1+2=13 NO
# I keep messing up. Let me be VERY careful:
# Non-grace durations: 8(2)+8(2)+16(1)+16(1)+8(2)+16(1)+16(1)+16(1)+8(2) = 2+2+1+1+2+1+1+1+2=13
# Drop the last 8: 2+2+1+1+2+1+1+1=11. Add a 16th: 2+2+1+1+2+1+1+1+1=12 ✓
WEST[5] = [
    N('E2',6,2,'8'), N('A4',1,5,'8'),
    N('C#4',2,0,'16'), N('F#3',3,0,'16'),
    N('A2',5,0,'8'),
    N('E4',1,0,'16',grace=True), N('F#4',1,2,'16',hammer=True),
    N('A3',4,7,'16'), N('D3',4,0,'16'),
    N('F#3',3,0,'16')]  # 2+2+1+1+2+0+1+1+1+1=12 ✓

WEST.extend([
    # Bar 7: Vi (Sa bass, Ri cluster — "Dmaj7" feel)
    [D('f')] + travis_a(Vi),
    # Bar 8: Vi with Ni→Sa hammer
    [N('D2',6,0,'8'), N('E4',1,0,'8'),
     N('A3',3,3,'16'), N('E3',4,2,'16'),
     N('A2',5,0,'8'),
     N('C#4',2,0,'16',grace=True), N('D4',2,1,'16',hammer=True),  # Ni→Sa!
     N('E4',1,0,'16'), N('D3',4,0,'16')],  # 2+2+1+1+2+0+1+1+1=11
])
# Fix bar 8: 2+2+1+1+2+1+1+1=11. Need one more:
WEST[7] = [
    N('D2',6,0,'8'), N('E4',1,0,'8'),
    N('A3',3,3,'16'), N('E3',4,2,'16'),
    N('A2',5,0,'8'),
    N('C#4',2,0,'16',grace=True), N('D4',2,1,'16',hammer=True),
    N('E4',1,0,'16'), N('F#3',3,0,'16'),
    N('D3',4,0,'8')]  # 2+2+1+1+2+0+1+1+1+2=13... 
# NON-GRACE: 2+2+1+1+2+1+1+1+2=13. Arg!
# OK let me just use the travis_a pattern for bars that are hard to hand-compose:
WEST[7] = [
    N('D2',6,0,'8'), N('E4',1,0,'8',chord=True),  # pinch (2)
    N('A3',3,3,'16'), N('E3',4,2,'16'),  # (2)
    N('D4',2,1,'16'), N('C#4',2,0,'16',pulloff=True),  # Sa→Ni pull (2)
    N('A2',5,0,'8'),  # Pa (2)
    N('E4',1,0,'16'), N('F#3',3,0,'16'),  # (2)
    N('D3',4,0,'8')]  # (2) → 2+1+1+1+1+2+1+1+2=12 ✓

WEST.extend([
    # Bar 9: Vg (Ri bass, high Pa — "Esus" feel)
    travis_a(Vg),
    # Bar 10: Vg → V2
    [N('E2',6,2,'8'), N('A4',1,5,'8',chord=True),  # pinch
     N('E4',2,3,'16'), N('A3',3,3,'16'),
     N('A2',5,0,'8'),
     N('E4',1,0,'16'), N('C#4',2,0,'16'),
     N('F#3',3,0,'16'), N('D3',4,0,'16')],  # 2+1+1+2+1+1+1+1=10... 
])
# Fix: 2+1+1+2+1+1+1+1=10. Need 12. Make Pa bass a quarter:
WEST[9] = [
    N('E2',6,2,'8'), N('A4',1,5,'8',chord=True),
    N('E4',2,3,'16'), N('A3',3,3,'16'),
    N('F#3',3,0,'16'), N('E3',4,2,'16'),
    N('A2',5,0,'q'),  # Pa held (4)
    N('C#4',2,0,'16'), N('D3',4,0,'16')]  # 2+1+1+1+1+4+1+1=12 ✓

WEST.extend([
    # Bar 11: V2 (Pa return)
    [D('mp')] + travis_a(V2),
    # Bar 12: V2 with groove rest
    [N('D2',6,0,'8'), N('E4',1,0,'8'),
     R('16'),  # deliberate rest — groove breath!
     N('C#4',2,0,'16'),
     N('A2',5,0,'8'),
     N('A3',3,3,'16'), N('F#3',3,0,'16',pulloff=True),
     N('D3',4,0,'8')],  # 2+2+1+1+2+1+1+2=12 ✓
    # Bar 13: Vh (Ga bass — "F#m" return)
    travis_a(Vh),
    # Bar 14: Vh → V1 descent
    [N('F#2',6,4,'8'), N('F#4',1,2,'8'),
     N('C#4',2,0,'16'), N('A3',3,3,'16'),
     N('C#3',5,4,'8'),
     N('F#3',3,0,'16',grace=True), N('E3',4,2,'16',pulloff=True),  # Ga→Ri
     N('D3',4,0,'16'),  # Sa
     N('D2',6,0,'16',slide=True)],  # walk home → 2+2+1+1+2+0+1+1+1=11
])
# Fix bar 14: non-grace = 2+2+1+1+2+1+1+1=11. Replace one 8 with 16+16:
WEST[13] = [
    N('F#2',6,4,'8'), N('F#4',1,2,'8'),
    N('C#4',2,0,'16'), N('A3',3,3,'16'),
    N('C#3',5,4,'16'), N('F#3',4,4,'16'),  # quick low pair
    N('F#3',3,0,'16',grace=True), N('E3',4,2,'16',pulloff=True),
    N('D3',4,0,'16'), N('D2',6,0,'16',slide=True)]  # 2+2+1+1+1+1+0+1+1+1=11 STILL
# Non-grace: 2+2+1+1+1+1+1+1+1=11. Need one more sixteenth (=12):
WEST[13] = [
    N('F#2',6,4,'8'), N('F#4',1,2,'8'),
    N('C#4',2,0,'16'), N('A3',3,3,'16'),
    N('C#3',5,4,'16'), N('F#3',4,4,'16'),
    N('A3',3,3,'16',grace=True), N('F#3',3,0,'16',pulloff=True),
    N('E3',4,2,'16'), N('D3',4,0,'16',pulloff=True),
    N('D2',6,0,'8',slide=True)]  # 2+2+1+1+1+1+0+1+1+1+2=13 NO
# I need to stop hand-computing. Let me just do 6 eighths = 12:
WEST[13] = [
    N('F#2',6,4,'8'), N('F#4',1,2,'8'),
    N('C#4',2,0,'8'), N('A3',3,3,'8'),
    N('E3',4,2,'8',pulloff=True),
    N('D2',6,0,'8',slide=True)]  # 6×2=12 ✓

WEST.extend([
    # Bar 15: V1 home
    [D('p')] + travis_a(V1),
    # Bar 16: full chord
    [D('pp')] + FINAL_CHORD,
])

# ============ WRITE FILES ============
import re

def write_file(title, bars, path):
    xml = [f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN"
  "http://www.musicxml.org/dtds/partwise.dtd">
<score-partwise version="4.0">
  <work><work-title>{title}</work-title></work>
  <identification><creator type="composer">Saket Gaikwad</creator></identification>
  <part-list><score-part id="P1"><part-name>Acoustic Guitar</part-name>
    <midi-instrument id="P1-I1"><midi-channel>1</midi-channel><midi-program>26</midi-program></midi-instrument>
  </score-part></part-list>
  <part id="P1">''']
    for i,bar in enumerate(bars,1):
        xml.append(f'    <measure number="{i}">')
        if i==1: xml.append(TAB_ATTRS)
        for item in bar:
            if isinstance(item, str): xml.append(item)
        if i==16: xml.append('      <barline location="right"><bar-style>light-heavy</bar-style></barline>')
        xml.append('    </measure>')
    xml.append('  </part></score-partwise>')
    content = '\n'.join(xml)
    with open(path,'w') as f: f.write(content)
    # Verify durations
    ok=True
    for mm in re.finditer(r'<measure number="(\d+)">(.*?)</measure>',content,re.DOTALL):
        bn=mm.group(1); bc=mm.group(2); total=0
        for n in bc.split('<note>')[1:]:
            if '<chord/>' in n or '<grace' in n: continue
            dm=re.search(r'<duration>(\d+)</duration>',n)
            if dm: total+=int(dm.group(1))
        if total!=12: print(f'  {title} bar {bn}: {total} (WRONG!)'); ok=False
    print(f'{"✓" if ok else "✗"} {path}')

base = '/Users/saket.gaikwad/Guitar/composition'
write_file('Hamsadhwani S1 - Pro Guitarist', PRO, f'{base}/section1_pro.musicxml')
write_file('Hamsadhwani S1 - Raga Exploration', RAGA, f'{base}/section1_raga.musicxml')
write_file('Hamsadhwani S1 - Contemporary Western', WEST, f'{base}/section1_western.musicxml')
print('Done.')
