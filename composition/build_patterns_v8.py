#!/usr/bin/env python3
"""4 Fingerpicking patterns inspired by real iconic songs.
Key principle: short repeating picking CELL, chord changes UNDER it.
NOT all 6 strings every beat — only 3-4 strings per pattern."""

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

def REST(dur):
    dv,dt,dots=DUR[dur]
    return f'      <note><rest/><duration>{dv}</duration><voice>1</voice><type>{dt}</type></note>'

def DY(lv):
    return f'      <direction placement="below"><direction-type><dynamics><{lv}/></dynamics></direction-type></direction>'

def HM(name, root, alter, frets):
    L = ['      <harmony default-y="40">',
         f'        <root><root-step>{root}</root-step>']
    if alter: L.append(f'          <root-alter>{alter}</root-alter>')
    L.append('        </root>')
    L.append(f'        <kind text="{name}">other</kind>')
    L.append('        <frame><frame-strings>6</frame-strings><frame-frets>9</frame-frets>')
    for i,f in enumerate(reversed(frets),1):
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

# ═══════════════════════════════════════════════════════════════
# CHORD VOICINGS — each as (name, root, alter, frets, 
#   {string: (pitch, fret)} for strings used in that pattern)
# Strings: 6=D2, 5=A2, 4=D3, 3=F#3, 2=C#4, 1=E4
# ═══════════════════════════════════════════════════════════════

# ╔══════════════════════════════════════════════════════════════╗
# ║ PATTERN 1: "DUST" — Pinch-Roll                              ║
# ║ Inspired by: Dust in the Wind                                ║
# ║ Engine: Pinch(bass+S2) then S4-S3-S2-S4-S3                 ║
# ║ Only 4 strings: S6(bass), S4, S3, S2                        ║
# ║ The S2 note carries the melody (highest picked string)      ║
# ║ In 6/8: pinch(8th) + 4×16th + 8th = 2+4+2 = 8. Need 12.  ║
# ║ Fix: pinch(8th) + 5×16th + q = 2+5+4 = 11. Hmm.           ║
# ║ Better: pinch(q) + 4×16th + q = 4+4+4 = 12                ║
# ╚══════════════════════════════════════════════════════════════╝

def dust_bar(bass, s4, s3, s2):
    """Dust pattern: pinch(bass+s2, q) → s4-s3-s2-s4(16ths) → s3(q)
    Total: 4+4×1+4 = 12 ✓"""
    bp,bs,bf = bass
    return [
        N(bp,bs,bf,'q'), N(s2[0],s2[1],s2[2],'q',c=1),  # Pinch held (4)
        N(s4[0],s4[1],s4[2],'16'),                        # Roll start (1)
        N(s3[0],s3[1],s3[2],'16'),                        # (1)
        N(s2[0],s2[1],s2[2],'16'),                        # Melody string (1)
        N(s4[0],s4[1],s4[2],'16'),                        # (1)
        N(s3[0],s3[1],s3[2],'q'),                         # Rest point held (4)
    ]  # 4+1+1+1+1+4 = 12 ✓

# Dust chords: bass walks, inner voices change
DUST_CHORDS = [
    ('Dmaj7','D',0,[0,4,0,0,0,2], ('D2',6,0),('D3',4,0),('F#3',3,0),('C#4',2,0)),
    ('Dsus','D',0,[0,0,2,3,0,0], ('D2',6,0),('E3',4,2),('A3',3,3),('C#4',2,0)),
    ('F#m7','F',1,[4,0,4,3,0,0], ('F#2',6,4),('F#3',4,4),('A3',3,3),('C#4',2,0)),
    ('Esus4','E',0,[2,0,0,3,1,0], ('E2',6,2),('D3',4,0),('A3',3,3),('D4',2,1)),
    ('Amaj','A',0,[7,0,7,7,0,0], ('A2',6,7),('A3',4,7),('C#4',3,7),('C#4',2,0)),
    ('F#5','F',1,[4,4,4,0,0,0], ('F#2',6,4),('F#3',4,4),('C#3',5,4),('C#4',2,0)),
    ('Dsus','D',0,[0,0,2,3,0,0], ('D2',6,0),('E3',4,2),('A3',3,3),('C#4',2,0)),
    ('Dmaj7','D',0,[0,4,0,0,0,2], ('D2',6,0),('D3',4,0),('F#3',3,0),('C#4',2,0)),
]

V1 = []
for i,(nm,rt,al,fr,bass,s4,s3,s2) in enumerate(DUST_CHORDS):
    bar = dust_bar(bass,s4,s3,s2)
    bar = [HM(nm,rt,al,fr)] + bar
    if i==0: bar = [DY('mp')] + bar
    if i==4: bar = [DY('f')] + bar
    if i==6: bar = [DY('mp')] + bar
    V1.append(bar)
    # Variation bar: melody note moves on S2
    if i < len(DUST_CHORDS)-1:
        next_s2 = DUST_CHORDS[i+1][7]
        vbar = [
            N(bass[0],bass[1],bass[2],'q'),               # Bass held (4)
            N(s3[0],s3[1],s3[2],'16'),                     # (1)
            N(s2[0],s2[1],s2[2],'16'),                     # (1)
            N(s4[0],s4[1],s4[2],'16'),                     # (1)
            N(s3[0],s3[1],s3[2],'16'),                     # (1)
            N(next_s2[0],next_s2[1],next_s2[2],'q',sl=1),  # Slide to next melody (4)
        ]  # 4+4×1+4 = 12 ✓
        V1.append(vbar)
    else:
        V1.append([DY('pp')] + FC)


# ╔══════════════════════════════════════════════════════════════╗
# ║ PATTERN 2: "LANDSLIDE" — Travis Walk                         ║
# ║ Engine: T-i-T-m-T-i-T (7 notes, last held)                 ║
# ║ In 6/8: T(8)-i(8)-T(8)-m(8)-T(8)-i(q) = 5×2+4 = nope     ║
# ║ Better: T(8)-i(16)-T(8)-m(16)-T(8)-i(16)-T(q) = 12        ║
# ║ Wait: 2+1+2+1+2+1+... need to sum to 12                    ║
# ║ Simplest: 6 eighth notes = T-i-T-m-T-i = 12                ║
# ║ With bass alternation on T positions (beats 1,3,5)          ║
# ╚══════════════════════════════════════════════════════════════╝

def landslide_bar(bass1, bass2, idx_str, mid_str):
    """Landslide Travis: T1-i-T2-m-T1-i = 6 eighths.
    bass1/bass2 alternate, idx/mid = finger strings."""
    b1p,b1s,b1f = bass1
    b2p,b2s,b2f = bass2
    ip,ist,ifr = idx_str
    mp,ms,mf = mid_str
    return [
        N(b1p,b1s,b1f,'8'),  # T1 (2)
        N(ip,ist,ifr,'8'),    # i (2)
        N(b2p,b2s,b2f,'8'),  # T2 (2)
        N(mp,ms,mf,'8'),      # m (2)
        N(b1p,b1s,b1f,'8'),  # T1 (2)
        N(ip,ist,ifr,'8'),    # i (2)
    ]  # 12 ✓

LAND_CHORDS = [
    ('Dmaj7','D',0,[0,4,0,0,0,2], ('D2',6,0),('C#3',5,4),('F#3',3,0),('C#4',2,0)),
    ('Dsus','D',0,[0,0,2,3,0,0], ('D2',6,0),('A2',5,0),('A3',3,3),('C#4',2,0)),
    ('F#m7','F',1,[4,4,2,0,0,0], ('F#2',6,4),('C#3',5,4),('F#3',3,0),('E4',1,0)),
    ('Esus4','E',0,[2,0,0,3,1,0], ('E2',6,2),('A2',5,0),('A3',3,3),('D4',2,1)),
    ('Amaj','A',0,[7,0,2,3,0,0], ('A2',6,7),('A2',5,0),('A3',3,3),('E4',1,0)),
    ('F#m','F',1,[4,0,4,3,0,0], ('F#2',6,4),('A2',5,0),('A3',3,3),('C#4',2,0)),
    ('Esus4','E',0,[2,0,0,3,1,0], ('E2',6,2),('A2',5,0),('A3',3,3),('E4',1,0)),
    ('Dmaj7','D',0,[0,4,0,0,0,2], ('D2',6,0),('C#3',5,4),('F#3',3,0),('C#4',2,0)),
]

V2 = []
for i,(nm,rt,al,fr,b1,b2,idx,mid) in enumerate(LAND_CHORDS):
    bar = landslide_bar(b1,b2,idx,mid)
    bar = [HM(nm,rt,al,fr)] + bar
    if i==0: bar = [DY('p')] + bar
    if i==4: bar = [DY('mf')] + bar
    if i==6: bar = [DY('p')] + bar
    V2.append(bar)
    # Variation: swap i and m positions, add hammer-on
    if i < len(LAND_CHORDS)-1:
        nb1 = LAND_CHORDS[i+1][4]
        vbar = [
            N(b1[0],b1[1],b1[2],'8'),    # T1 (2)
            N(mid[0],mid[1],mid[2],'8'),  # m (swapped!) (2)
            N(b2[0],b2[1],b2[2],'8'),     # T2 (2)
            N(idx[0],idx[1],idx[2],'8'),  # i (swapped!) (2)
            N(b1[0],b1[1],b1[2],'8'),     # T1 (2)
            N(nb1[0],nb1[1],nb1[2],'8',sl=1), # Walk to next bass (2)
        ]  # 12 ✓
        V2.append(vbar)
    else:
        V2.append([DY('pp')] + FC)


# ╔══════════════════════════════════════════════════════════════╗
# ║ PATTERN 3: "NOTHING" — Wide Arpeggio Sweep                  ║
# ║ Engine: S6-S3-S2-S1-S2-S3 (up then down, 6 eighths)        ║
# ║ Every 2 bars: sweep bar + melody embellishment bar          ║
# ╚══════════════════════════════════════════════════════════════╝

def nothing_bar(s6, s3, s2, s1):
    """Sweep: bass-mid-upper-top-upper-mid = 6 eighths."""
    return [
        N(s6[0],s6[1],s6[2],'8'),  # Bass (2)
        N(s3[0],s3[1],s3[2],'8'),  # Mid (2)
        N(s2[0],s2[1],s2[2],'8'),  # Upper (2)
        N(s1[0],s1[1],s1[2],'8'),  # Top (2)
        N(s2[0],s2[1],s2[2],'8'),  # Upper back (2)
        N(s3[0],s3[1],s3[2],'8'),  # Mid back (2)
    ]  # 12 ✓

NOTH_CHORDS = [
    ('Dmaj9','D',0,[0,0,0,0,0,0], ('D2',6,0),('F#3',3,0),('C#4',2,0),('E4',1,0)),
    ('Dmaj7','D',0,[0,4,0,0,0,2], ('D2',6,0),('F#3',3,0),('C#4',2,0),('F#4',1,2)),
    ('F#m7','F',1,[4,0,4,3,0,0], ('F#2',6,4),('A3',3,3),('C#4',2,0),('E4',1,0)),
    ('Esus4','E',0,[2,0,0,3,1,0], ('E2',6,2),('A3',3,3),('D4',2,1),('E4',1,0)),
    ('Amaj','A',0,[7,0,7,7,0,0], ('A2',6,7),('C#4',3,7),('C#4',2,0),('E4',1,0)),
    ('F#5','F',1,[4,4,4,0,3,0], ('F#2',6,4),('F#3',3,0),('E4',2,3),('E4',1,0)),
    ('Dsus','D',0,[0,0,2,3,0,0], ('D2',6,0),('A3',3,3),('C#4',2,0),('E4',1,0)),
    ('Dmaj9','D',0,[0,0,0,0,0,0], ('D2',6,0),('F#3',3,0),('C#4',2,0),('E4',1,0)),
]

V3 = []
for i,(nm,rt,al,fr,s6,s3,s2,s1) in enumerate(NOTH_CHORDS):
    bar = nothing_bar(s6,s3,s2,s1)
    bar = [HM(nm,rt,al,fr)] + bar
    if i==0: bar = [DY('p')] + bar
    if i==4: bar = [DY('mf')] + bar
    if i==6: bar = [DY('p')] + bar
    V3.append(bar)
    # Embellishment bar: melody on S1 with hammer-on, rest of pattern same
    if i < len(NOTH_CHORDS)-1:
        ns6 = NOTH_CHORDS[i+1][4]
        ebar = [
            N(s6[0],s6[1],s6[2],'8'),                     # Bass (2)
            N(s3[0],s3[1],s3[2],'8'),                      # Mid (2)
            N(s1[0],s1[1],s1[2],'16',g=1),                # grace
            N(s2[0],s2[1],s2[2],'16',po=1),               # pull-off (1)
            N(s1[0],s1[1],s1[2],'16'),                     # back up (1)
            N(s2[0],s2[1],s2[2],'8'),                      # Upper (2)
            N(s3[0],s3[1],s3[2],'8'),                      # Mid back (2)
            N(ns6[0],ns6[1],ns6[2],'8',sl=1),             # Walk bass (2)
        ]  # 2+2+0+1+1+2+2+2 = 12 ✓
        V3.append(ebar)
    else:
        V3.append([DY('pp')] + FC)


# ╔══════════════════════════════════════════════════════════════╗
# ║ PATTERN 4: "TRAIN" — Slap-Groove                            ║
# ║ Engine: Pinch(1) - REST(2) - pluck(3) - REST(4) - pluck(5) ║
# ║ Rests = percussive space. Syncopated, groovy.               ║
# ║ In 6/8: pinch(8)-rest(8)-s3(8)-rest(8)-s2(8)-s6(8) = 12   ║
# ╚══════════════════════════════════════════════════════════════╝

def train_bar(bass, s3, s2, s1):
    """Train groove: pinch - rest - pluck - rest - pluck - bass.
    The rests create the groove."""
    return [
        N(bass[0],bass[1],bass[2],'8'), N(s1[0],s1[1],s1[2],'8',c=1),  # Pinch (2)
        REST('8'),                                                        # Groove rest (2)
        N(s3[0],s3[1],s3[2],'8'),                                       # Mid pluck (2)
        REST('8'),                                                        # Groove rest (2)
        N(s2[0],s2[1],s2[2],'8'),                                       # Upper pluck (2)
        N(bass[0],bass[1],bass[2],'8'),                                  # Bass return (2)
    ]  # 12 ✓

TRAIN_CHORDS = [
    ('Dmaj7','D',0,[0,4,0,0,0,2], ('D2',6,0),('F#3',3,0),('C#4',2,0),('F#4',1,2)),
    ('F#m','F',1,[4,0,4,3,0,0], ('F#2',6,4),('A3',3,3),('C#4',2,0),('E4',1,0)),
    ('Esus4','E',0,[2,0,0,3,1,0], ('E2',6,2),('A3',3,3),('D4',2,1),('E4',1,0)),
    ('Amaj','A',0,[7,0,7,7,0,0], ('A2',6,7),('C#4',3,7),('C#4',2,0),('E4',1,0)),
    ('Dsus','D',0,[0,0,2,3,0,0], ('D2',6,0),('A3',3,3),('C#4',2,0),('E4',1,0)),
    ('F#5','F',1,[4,4,4,0,0,0], ('F#2',6,4),('F#3',3,0),('C#4',2,0),('E4',1,0)),
    ('Esus4','E',0,[2,0,0,3,1,0], ('E2',6,2),('A3',3,3),('D4',2,1),('E4',1,0)),
    ('Dmaj7','D',0,[0,4,0,0,0,2], ('D2',6,0),('F#3',3,0),('C#4',2,0),('F#4',1,2)),
]

V4 = []
for i,(nm,rt,al,fr,bass,s3,s2,s1) in enumerate(TRAIN_CHORDS):
    bar = train_bar(bass,s3,s2,s1)
    bar = [HM(nm,rt,al,fr)] + bar
    if i==0: bar = [DY('mf')] + bar
    if i==3: bar = [DY('f')] + bar
    if i==6: bar = [DY('mp')] + bar
    V4.append(bar)
    # Groove variation: double-pinch then fill
    if i < len(TRAIN_CHORDS)-1:
        nb = TRAIN_CHORDS[i+1][4]
        gbar = [
            N(bass[0],bass[1],bass[2],'8'),                # Bass (2)
            N(s2[0],s2[1],s2[2],'16'), N(s3[0],s3[1],s3[2],'16'),  # Quick fill (2)
            REST('8'),                                       # Rest (2)
            N(s1[0],s1[1],s1[2],'8'),                      # Melody (2)
            N(s3[0],s3[1],s3[2],'16'),                     # (1)
            N(nb[0],nb[1],nb[2],'16',sl=1),                # Walk (1)
            REST('8'),                                       # Final rest (2)
        ]  # 2+1+1+2+2+1+1+2 = 12 ✓
        V4.append(gbar)
    else:
        V4.append([DY('pp')] + FC)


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
write('Hamsadhwani - Dust (Pinch-Roll)', V1, f'{base}/pattern_dust.musicxml')
write('Hamsadhwani - Landslide (Travis Walk)', V2, f'{base}/pattern_landslide.musicxml')
write('Hamsadhwani - Nothing (Wide Arpeggio)', V3, f'{base}/pattern_nothing.musicxml')
write('Hamsadhwani - Train (Slap-Groove)', V4, f'{base}/pattern_train.musicxml')
