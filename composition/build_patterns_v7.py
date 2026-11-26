#!/usr/bin/env python3
"""3 GENUINELY DISTINCT picking patterns based on real guitar techniques.
Each has a different rhythmic engine, different bass behavior, different density."""

import re

DUR = {'16':(1,'16th',0), '8':(2,'eighth',0), 'q':(4,'quarter',0),
       'q.':(6,'quarter',1), 'h.':(12,'half',1)}

def px(pit):
    s=pit[0]; a=1 if '#' in pit else 0; o=pit[-1]
    x=f'        <pitch><step>{s}</step>'
    if a: x+=f'<alter>{a}</alter>'
    return x+f'<octave>{o}</octave></pitch>'

def N(pit,st,fr,dur,**kw):
    dv,dt,dots=DUR[dur]
    L=['      <note>']
    if kw.get('g'): L.append('        <grace slash="yes"/>')
    if kw.get('c'): L.append('        <chord/>')
    L.append(px(pit))
    if not kw.get('g'): L.append(f'        <duration>{dv}</duration>')
    L.append(f'        <voice>1</voice><type>{dt}</type>')
    for _ in range(dots): L.append('        <dot/>')
    L.append('        <stem>none</stem><notations><technical>')
    L.append(f'            <string>{st}</string><fret>{fr}</fret>')
    if kw.get('h'): L.append('            <hammer-on type="start" number="1">H</hammer-on>')
    if kw.get('po'): L.append('            <pull-off type="start" number="1">P</pull-off>')
    if kw.get('sl'): L.append('            <slide type="start" number="1"/>')
    L.append('        </technical></notations></note>')
    return '\n'.join(L)

def DY(lv):
    return f'      <direction placement="below"><direction-type><dynamics><{lv}/></dynamics></direction-type></direction>'

def HM(name, root, alter, frets):
    """Proper MusicXML <harmony> element with chord frame diagram."""
    L = ['      <harmony default-y="40">',
         f'        <root><root-step>{root}</root-step>']
    if alter: L.append(f'          <root-alter>{alter}</root-alter>')
    L.append('        </root>')
    L.append(f'        <kind text="{name}">other</kind>')
    L.append('        <frame><frame-strings>6</frame-strings><frame-frets>9</frame-frets>')
    rev = list(reversed(frets))
    for i,f in enumerate(rev,1):
        L.append(f'          <frame-note><string>{i}</string><fret>{f}</fret></frame-note>')
    L.append('        </frame></harmony>')
    return '\n'.join(L)

TAB = '''      <attributes>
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

FC = [N('D2',6,0,'h.'), N('A2',5,0,'h.',c=1), N('D3',4,0,'h.',c=1),
      N('F#3',3,0,'h.',c=1), N('C#4',2,0,'h.',c=1), N('E4',1,0,'h.',c=1)]

# ╔══════════════════════════════════════════════════════════════════╗
# ║ PATTERN 1: TRAVIS PICKING                                        ║
# ║ Thumb alternates bass on EVERY beat (1-2-3-4-5-6)               ║
# ║ Fingers fill chord tones between bass hits                       ║
# ║ Steady, groovy, like John Mayer / Chet Atkins                   ║
# ║                                                                   ║
# ║ Engine: T i T+m T i T+m (thumb always present)                  ║
# ║ Bass alternates: root-5th-root-5th or root-3rd depending         ║
# ╚══════════════════════════════════════════════════════════════════╝

def travis(bass1, bass2, mid, top, chord_label):
    """Travis pattern: T-i-T+m-T-i-T+m. 
    bass1/bass2 = (pitch,string,fret) for alternating thumb
    mid = (pitch,string,fret) for index
    top = (pitch,string,fret) for middle finger
    Returns 2 bars (A pattern + B variation)."""
    b1p,b1s,b1f = bass1
    b2p,b2s,b2f = bass2
    mp,ms,mf = mid
    tp,ts,tf = top
    
    bar_a = [
        N(b1p,b1s,b1f,'8'),                 # Beat 1: T bass1
        N(mp,ms,mf,'8'),                     # Beat 2: i mid
        N(b2p,b2s,b2f,'8'), N(tp,ts,tf,'8',c=1),  # Beat 3: T+m bass2+top
        N(b1p,b1s,b1f,'8'),                 # Beat 4: T bass1
        N(mp,ms,mf,'8'),                     # Beat 5: i mid
        N(b2p,b2s,b2f,'8'), N(tp,ts,tf,'8',c=1),  # Beat 6: T+m bass2+top
    ]  # 6×2 = 12 ✓
    
    bar_b = [
        N(b1p,b1s,b1f,'8'),                 # Beat 1: T bass1
        N(tp,ts,tf,'8'),                     # Beat 2: m top (swapped!)
        N(b2p,b2s,b2f,'8'), N(mp,ms,mf,'8',c=1),  # Beat 3: T+i (swapped)
        N(b1p,b1s,b1f,'8'),                 # Beat 4: T bass1  
        N(mp,ms,mf,'16'), N(tp,ts,tf,'16'), # Beat 5: quick i-m
        N(b2p,b2s,b2f,'8'),                 # Beat 6: T bass2
    ]  # 2+2+2+2+1+1+2 = 12 ✓
    
    return bar_a, bar_b

# Travis chord voicings — mostly fretted, different bass for each
# Using close voicings that sound distinct
T_chords = [
    # name, root, alter, frets, bass1, bass2, mid, top
    ('Dmaj7', 'D', 0, [0,4,0,0,0,2],
     ('D2',6,0), ('C#3',5,4), ('F#3',3,0), ('F#4',1,2)),
    
    ('F#m7', 'F', 1, [4,0,4,3,0,0],
     ('F#2',6,4), ('A2',5,0), ('A3',3,3), ('E4',1,0)),
    
    ('Esus4', 'E', 0, [2,0,0,3,1,0],
     ('E2',6,2), ('A2',5,0), ('A3',3,3), ('E4',1,0)),
    
    ('Amaj', 'A', 0, [7,0,2,3,0,0],
     ('A2',6,7), ('A2',5,0), ('A3',3,3), ('E4',1,0)),
    
    ('Dsus', 'D', 0, [0,0,2,3,0,0],
     ('D2',6,0), ('A2',5,0), ('A3',3,3), ('E4',1,0)),
    
    ('F#5', 'F', 1, [4,4,4,0,0,0],
     ('F#2',6,4), ('C#3',5,4), ('F#3',3,0), ('E4',1,0)),

    ('Dmaj7', 'D', 0, [0,4,0,0,0,2],
     ('D2',6,0), ('C#3',5,4), ('F#3',3,0), ('F#4',1,2)),
]

V1 = []
for i, (name,root,alt,frets,b1,b2,mid,top) in enumerate(T_chords):
    bar_a, bar_b = travis(b1, b2, mid, top, name)
    if i == 0:
        bar_a = [DY('mp'), HM(name,root,alt,frets)] + bar_a
    else:
        bar_a = [HM(name,root,alt,frets)] + bar_a
    if i == 2: bar_a = [DY('mf')] + bar_a
    if i == 3: bar_a = [DY('f')] + bar_a
    if i == 5: bar_a = [DY('mp')] + bar_a
    
    # Add melody transition on beat 5-6 of bar_b connecting to next chord
    if i < len(T_chords) - 1:
        next_b1 = T_chords[i+1][4]
        # Replace last 2 beats with walk to next bass
        bar_b[-3:] = [
            N(mid[0],mid[1],mid[2],'16'), N(top[0],top[1],top[2],'16'),
            N(next_b1[0],next_b1[1],next_b1[2],'8',sl=1),
        ]  # 1+1+2 = 4 replacing 1+1+2 = 4 ✓
    
    V1.append(bar_a)
    V1.append(bar_b)

# Bars 15-16
V1[-2] = [DY('p'), HM('Dmaj9','D',0,[0,0,0,0,0,0])] + travis(
    ('D2',6,0), ('A2',5,0), ('F#3',3,0), ('E4',1,0), 'Dmaj9')[0]
V1.append([DY('pp')] + FC)


# ╔══════════════════════════════════════════════════════════════════╗
# ║ PATTERN 2: ARPEGGIATED CASCADE                                   ║
# ║ Sweep through chord bottom→top then top→bottom                  ║
# ║ Mixed durations: some notes held (quarter), some quick (16th)   ║
# ║ Flowing, harp-like, like Nick Drake / Elliott Smith              ║
# ║                                                                   ║
# ║ Engine: sweep up bar A, sweep down bar B                         ║
# ║ Bass note starts each sweep, held notes at turning points       ║
# ╚══════════════════════════════════════════════════════════════════╝

def cascade_up(s6,s5,s4,s3,s2,s1):
    """Sweep bottom to top with varied rhythm. Quarter start, 16th middle, 8th end."""
    return [
        N(s6[0],s6[1],s6[2],'q'),           # Bass held (4)
        N(s5[0],s5[1],s5[2],'16'),           # (1)
        N(s4[0],s4[1],s4[2],'16'),           # (1)
        N(s3[0],s3[1],s3[2],'16'),           # (1)
        N(s2[0],s2[1],s2[2],'16'),           # (1)
        N(s1[0],s1[1],s1[2],'q'),           # Top held (4) = 12 ✓
    ]

def cascade_down(s1,s2,s3,s4,s5,s6):
    """Sweep top to bottom with pull-offs where possible."""
    return [
        N(s1[0],s1[1],s1[2],'8'),           # Top (2)
        N(s2[0],s2[1],s2[2],'16'),           # (1)
        N(s3[0],s3[1],s3[2],'16',po=1),     # P (1)
        N(s4[0],s4[1],s4[2],'8'),           # (2)
        N(s5[0],s5[1],s5[2],'16'),           # (1)
        N(s6[0],s6[1],s6[2],'16'),           # Bass landing (1)
        N(s4[0],s4[1],s4[2],'q'),           # Pedal held (4) = 12 ✓
    ]

# Cascade chords — wide voicings with lots of fretted notes
C_chords = [
    # (name, root, alter, frets, [s6,s5,s4,s3,s2,s1] as (pitch,string,fret))
    ('Dsus', 'D', 0, [0,0,2,3,0,0],
     [('D2',6,0),('A2',5,0),('E3',4,2),('A3',3,3),('C#4',2,0),('E4',1,0)]),
    ('F#m7', 'F', 1, [4,4,2,0,0,0],
     [('F#2',6,4),('C#3',5,4),('E3',4,2),('F#3',3,0),('C#4',2,0),('E4',1,0)]),
    ('Amaj', 'A', 0, [7,0,7,7,0,0],
     [('A2',6,7),('A2',5,0),('A3',4,7),('C#4',3,7),('C#4',2,0),('E4',1,0)]),
    ('Esus4', 'E', 0, [2,0,0,3,1,0],
     [('E2',6,2),('A2',5,0),('D3',4,0),('A3',3,3),('D4',2,1),('E4',1,0)]),
    ('Dmaj7', 'D', 0, [0,4,4,0,0,2],
     [('D2',6,0),('C#3',5,4),('F#3',4,4),('F#3',3,0),('C#4',2,0),('F#4',1,2)]),
    ('F#5', 'F', 1, [4,4,4,0,3,0],
     [('F#2',6,4),('C#3',5,4),('F#3',4,4),('F#3',3,0),('E4',2,3),('E4',1,0)]),
    ('Dmaj9', 'D', 0, [0,0,0,0,0,0],
     [('D2',6,0),('A2',5,0),('D3',4,0),('F#3',3,0),('C#4',2,0),('E4',1,0)]),
]

V2 = []
for i, (name,root,alt,frets,strings) in enumerate(C_chords):
    s6,s5,s4,s3,s2,s1 = strings
    bar_a = cascade_up(s6,s5,s4,s3,s2,s1)
    bar_b = cascade_down(s1,s2,s3,s4,s5,s6)
    
    bar_a = [HM(name,root,alt,frets)] + bar_a
    if i == 0: bar_a = [DY('p')] + bar_a
    if i == 2: bar_a = [DY('mf')] + bar_a
    if i == 4: bar_a = [DY('mp')] + bar_a
    
    V2.append(bar_a)
    V2.append(bar_b)

V2[-2] = [DY('p'), HM('Dmaj9','D',0,[0,0,0,0,0,0])] + cascade_up(
    ('D2',6,0),('A2',5,0),('D3',4,0),('F#3',3,0),('C#4',2,0),('E4',1,0))
V2.append([DY('pp')] + FC)


# ╔══════════════════════════════════════════════════════════════════╗
# ║ PATTERN 3: SYNCOPATED PINCH                                      ║
# ║ Chord stabs on off-beats, bass on downbeat                      ║
# ║ Rests as rhythmic elements, punchy and angular                  ║
# ║ Like Stop This Train / contemporary fingerstyle                  ║
# ║                                                                   ║
# ║ Engine: T . pinch . T pinch (emphasis on 1 and syncopated 3/6) ║
# ╚══════════════════════════════════════════════════════════════════╝

def R(dur):
    dv,dt,dots=DUR[dur]
    return f'      <note><rest/><duration>{dv}</duration><voice>1</voice><type>{dt}</type></note>'

def synco(bass, chord_low, chord_high, melody):
    """Syncopated: bass-rest-pinch-rest-bass-pinch+melody.
    bass = (p,s,f), chord_low/high = (p,s,f), melody = (p,s,f)"""
    bp,bs,bf = bass
    clp,cls,clf = chord_low
    chp,chs,chf = chord_high
    mp,ms,mf = melody
    
    bar_a = [
        N(bp,bs,bf,'8'),                     # Beat 1: Bass hit (2)
        R('16'),                             # Beat 2a: REST (syncopation!) (1)
        N(clp,cls,clf,'16'), N(chp,chs,chf,'16',c=1),  # Beat 2b: pinch! (1)
        R('16'),                             # Beat 3a: rest (1)
        N(bp,bs,bf,'8'),                     # Beat 3b-4a: bass (2)
        R('16'),                             # Beat 4b: rest (1)
        N(clp,cls,clf,'16'), N(chp,chs,chf,'16',c=1),  # Beat 5a: pinch (1)
        N(mp,ms,mf,'16'),                   # Beat 5b: melody note (1)
        N(bp,bs,bf,'8'),                     # Beat 6: bass (2) = 12 ✓
    ]
    
    bar_b = [
        N(bp,bs,bf,'16'),                    # (1)
        N(mp,ms,mf,'16'),                    # (1)
        N(clp,cls,clf,'8'), N(chp,chs,chf,'8',c=1),  # pinch held (2)
        R('8'),                              # REST — the groove breathes (2)
        N(bp,bs,bf,'16'),                    # (1)
        N(chp,chs,chf,'16'),                # (1)
        N(mp,ms,mf,'8'),                     # melody (2)
        N(clp,cls,clf,'8'),                  # low chord tone (2) = 12 ✓
    ]
    
    return bar_a, bar_b

# Syncopated chords — punchy, angular voicings
S_chords = [
    ('Dmaj7', 'D', 0, [0,4,0,0,0,2],
     ('D2',6,0), ('C#3',5,4), ('F#4',1,2), ('C#4',2,0)),
    ('Asus', 'A', 0, [7,0,2,3,0,0],
     ('A2',6,7), ('E3',4,2), ('E4',1,0), ('A3',3,3)),
    ('F#m', 'F', 1, [4,0,4,3,0,0],
     ('F#2',6,4), ('F#3',4,4), ('E4',1,0), ('C#4',2,0)),
    ('Esus', 'E', 0, [2,0,0,3,1,0],
     ('E2',6,2), ('D3',4,0), ('E4',1,0), ('D4',2,1)),
    ('Amaj', 'A', 0, [7,0,7,7,0,0],
     ('A2',6,7), ('A3',4,7), ('E4',1,0), ('C#4',3,7)),
    ('F#5', 'F', 1, [4,4,4,0,0,0],
     ('F#2',6,4), ('C#3',5,4), ('E4',1,0), ('F#3',3,0)),
    ('Dmaj9', 'D', 0, [0,0,0,0,0,0],
     ('D2',6,0), ('D3',4,0), ('E4',1,0), ('C#4',2,0)),
]

V3 = []
for i, (name,root,alt,frets,bass,clow,chigh,mel) in enumerate(S_chords):
    bar_a, bar_b = synco(bass, clow, chigh, mel)
    
    bar_a = [HM(name,root,alt,frets)] + bar_a
    if i == 0: bar_a = [DY('mf')] + bar_a
    if i == 2: bar_a = [DY('f')] + bar_a
    if i == 4: bar_a = [DY('mf')] + bar_a
    
    # Transition: replace last note of bar_b with slide to next bass
    if i < len(S_chords) - 1:
        next_bass = S_chords[i+1][4]
        bar_b[-1] = N(next_bass[0],next_bass[1],next_bass[2],'8',sl=1)
    
    V3.append(bar_a)
    V3.append(bar_b)

V3[-2] = [DY('p'), HM('Dmaj9','D',0,[0,0,0,0,0,0])] + synco(
    ('D2',6,0), ('D3',4,0), ('E4',1,0), ('C#4',2,0))[0]
V3.append([DY('pp')] + FC)


# ════════════ WRITE ════════════
def write(title, bars, path):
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
        if i==1: xml.append(TAB)
        for item in bar:
            if isinstance(item, str): xml.append(item)
        if i==len(bars): xml.append('      <barline location="right"><bar-style>light-heavy</bar-style></barline>')
        xml.append('    </measure>')
    xml.append('  </part></score-partwise>')
    content = '\n'.join(xml)
    with open(path,'w') as f: f.write(content)
    ok=True
    for mm in re.finditer(r'<measure number="(\d+)">(.*?)</measure>',content,re.DOTALL):
        bn=mm.group(1); bc=mm.group(2); total=0
        for n in bc.split('<note>')[1:]:
            if '<chord/>' in n or '<grace' in n: continue
            dm=re.search(r'<duration>(\d+)</duration>',n)
            if dm: total+=int(dm.group(1))
        if total!=12: print(f'  {title} bar {bn}: {total} ✗'); ok=False
    print(f'{"✓" if ok else "✗"} {path} ({len(bars)} bars)')

base = '/Users/saket.gaikwad/Guitar/composition'
write('Hamsadhwani - Travis Picking', V1, f'{base}/section1_travis.musicxml')
write('Hamsadhwani - Cascade Arpeggio', V2, f'{base}/section1_cascade.musicxml')
write('Hamsadhwani - Syncopated Pinch', V3, f'{base}/section1_syncopated.musicxml')
