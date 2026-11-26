#!/usr/bin/env python3
"""3 Fingerpicking Patterns — built on the 15 chord voicings.
Each uses voice-leading between distinct chord colors with melodic embellishment."""

DUR = {'16':(1,'16th',0), '8':(2,'eighth',0), 'q':(4,'quarter',0),
       'q.':(6,'quarter',1), 'h.':(12,'half',1)}

def px(p):
    s=p[0]; a=1 if '#' in p else 0; o=p[-1]
    x=f'        <pitch><step>{s}</step>'
    if a: x+=f'<alter>{a}</alter>'
    return x+f'<octave>{o}</octave></pitch>'

def N(pit,st,fr,dur,**kw):
    """Note: pitch, string, fret, duration, keyword flags"""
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
    if kw.get('p'): L.append('            <pull-off type="start" number="1">P</pull-off>')
    if kw.get('sl'): L.append('            <slide type="start" number="1"/>')
    L.append('        </technical></notations></note>')
    return '\n'.join(L)

def R(d):
    dv,dt,dots=DUR[d]
    return f'      <note><rest/><duration>{dv}</duration><voice>1</voice><type>{dt}</type></note>'

def D(lv):
    return f'      <direction placement="below"><direction-type><dynamics><{lv}/></dynamics></direction-type></direction>'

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

# ╔═══════════════════════════════════════════════════════════════╗
# ║ VERSION 1: "RAGA JOURNEY" — Classical raga voice-leading     ║
# ║ Full Raga → Suspended → Quartal → Minor → Pa Peak → Home    ║
# ╚═══════════════════════════════════════════════════════════════╝
V1 = [
  # Bar 1: D Full Raga (0-0-0-0-0-0) — establish with held bass + melodic upper
  [D('p'),
   N('D2',6,0,'q'), N('E4',1,0,'q',c=1),          # Sa+Ri pinch held (4)
   N('F#3',3,0,'16'), N('C#4',2,0,'16'),            # Ga Ni quick (2)
   N('A2',5,0,'8'),                                  # Pa bass (2)
   N('C#4',2,0,'16'), N('E4',1,0,'16'),             # Ni Ri upper (2)
   N('D3',4,0,'8')],                                 # Sa pedal (2) = 12 ✓

  # Bar 2: Melody within Full Raga + transition to Suspended
  [N('D2',6,0,'8'),                                   # Bass Sa (2)
   N('E4',1,0,'16'), N('E4',1,0,'16',g=1),           # Ri
   N('F#4',1,2,'16',h=1),                             # H: Ri→Ga on S1 (1)
   N('E4',1,0,'16',p=1),                              # P: Ga→Ri (1)
   N('A2',5,0,'8'),                                   # Pa bass (2)
   N('C#4',2,0,'16'),                                 # Ni (1)
   N('F#3',3,0,'16'),                                 # Ga (1)
   N('E3',4,2,'8',sl=1)],                             # slide to Ri on S4 (transition) (2)
   # dur: 2+1+0+1+1+2+1+1+2 = 11... grace=0 so: 2+1+1+1+2+1+1+2=11. Need 12.
   # Fix: make bass a quarter

  # Bar 3: D Suspended Air (0-0-2-3-0-0) — no Ga, open
  [D('mp'),
   N('D2',6,0,'8'), N('E4',1,0,'8',c=1),            # pinch (2)
   N('A3',3,3,'16'), N('C#4',2,0,'16'),              # Pa Ni (2)
   N('E3',4,2,'q'),                                   # Ri HELD — the voice that changed (4)
   N('A2',5,0,'8'),                                   # Pa bass (2)
   N('C#4',2,0,'8')],                                 # Ni (2) = 12 ✓

  # Bar 4: Melody in Suspended + walk bass to E
  [N('D2',6,0,'8'),                                   # Bass (2)
   N('E4',1,0,'16'), N('C#4',2,0,'16'),              # Ri Ni (2)
   N('A3',3,3,'8'),                                   # Pa (2)
   N('E3',4,2,'16'), N('A2',5,0,'16'),               # Ri Pa quick (2)
   N('C#4',2,0,'16',g=1), N('E3',4,2,'16',sl=1),    # grace slide (0+1)
   N('A3',3,3,'16',p=1),                              # P: pull to Pa (1)
   N('E2',6,2,'8',sl=1)],                             # slide to E bass (2) = 12 ✓

  # Bar 5: E Quartal (2-0-0-3-1-0) — massive open fourths
  [N('E2',6,2,'q'), N('E4',1,0,'q',c=1),            # pinch held (4)
   N('A3',3,3,'16'), N('D4',2,1,'16'),               # Pa, Sa-high (2)
   N('A2',5,0,'8'),                                   # Pa bass (2)
   N('D3',4,0,'16'), N('A3',3,3,'16'),               # Sa Pa (2)
   N('D4',2,1,'8')],                                  # Sa high (2) = 12 ✓

  # Bar 6: Melody in Quartal + transition to F#m
  [N('E2',6,2,'8'),                                   # Bass (2)
   N('D4',2,1,'16',g=1), N('E4',2,3,'16',h=1),      # H: Sa→Ri on S2 (0+1)
   N('D4',2,1,'16',p=1),                              # P: back to Sa (1)
   N('A3',3,3,'8'),                                   # Pa (2)
   N('D3',4,0,'8'),                                   # Sa (2)
   N('A2',5,0,'16'),                                  # Pa (1)
   N('A3',3,3,'16',g=1), N('F#3',3,0,'16',p=1),     # P: Pa→Ga (0+1)
   N('F#2',6,4,'8',sl=1)],                            # slide to F# bass (2) = 12 ✓

  # Bar 7: F# Minor Cathedral (4-0-4-3-0-0) — dark turn
  [D('mf'),
   N('F#2',6,4,'8'), N('E4',1,0,'8',c=1),           # pinch (2)
   N('C#4',2,0,'16'), N('A3',3,3,'16'),              # Ni Pa (2)
   N('F#3',4,4,'8'),                                  # Ga fretted (2)
   N('A2',5,0,'8'),                                   # Pa bass (2)
   N('A3',3,3,'16',g=1), N('C#4',3,7,'16',sl=1),    # slide Pa→Ni on S3 (0+1)
   N('E4',1,0,'16'),                                  # Ri (1)
   N('F#3',4,4,'8')],                                 # Ga (2) = 12 ✓

  # Bar 8: F#m melody + walk to A
  [N('F#2',6,4,'8'),                                  # Bass (2)
   N('E4',1,0,'16'), N('C#4',2,0,'16'),              # Ri Ni (2)
   N('A3',3,3,'16'), N('F#3',3,0,'16',p=1),          # Pa, P→Ga (2)
   N('E3',4,2,'16'),                                  # Ri low (1)
   N('A2',5,0,'16'),                                  # Pa (1)
   N('F#3',3,0,'16',g=1), N('A3',3,3,'16',h=1),     # H: Ga→Pa (0+1)
   N('C#4',2,0,'16'),                                 # Ni (1)
   N('A2',6,7,'8',sl=1)],                             # slide to A bass (2) = 12 ✓

  # Bar 9: A Warm Triad (7-0-0-3-1-2) — Pa peak, warm
  [D('f'),
   N('A2',6,7,'q'), N('F#4',1,2,'q',c=1),           # pinch held — A+F#! (4)
   N('A3',3,3,'16'), N('D4',2,1,'16'),               # Pa Sa (2)
   N('A2',5,0,'8'),                                   # Pa drone (2)
   N('D3',4,0,'16'), N('A3',3,3,'16'),               # Sa Pa (2)
   N('F#4',1,2,'8')],                                 # Ga high (2) = 12 ✓

  # Bar 10: Peak melody + begin descent
  [N('A2',6,7,'8'),                                   # Bass (2)
   N('F#4',1,2,'16'), N('F#4',1,2,'16',g=1),         # Ga
   N('A4',1,5,'16',sl=1),                             # slide to HIGH Pa! (1)
   N('F#4',1,2,'16',p=1),                             # P: back (1)
   N('D4',2,1,'8'),                                   # Sa (2)
   N('A3',3,3,'16'), N('D3',4,0,'16'),               # Pa Sa (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('F#2',6,4,'8',sl=1)],                            # slide to F# (2) = 12 ✓
   # recheck: 2+1+0+1+1+2+1+1+2+2 = 13. Grace=0 so real: 2+1+1+1+2+1+1+2+2=13 WRONG
   
  # Bar 11: F# Power Drone (4-4-4-0-0-0) — dramatic
  [N('F#2',6,4,'8'), N('E4',1,0,'8',c=1),           # pinch (2)
   N('C#4',2,0,'16'), N('F#3',3,0,'16'),             # Ni Ga (2)
   N('C#3',5,4,'8'),                                  # Ni low (2)
   N('F#3',4,4,'8'),                                  # Ga (2)
   N('C#4',2,0,'16'), N('E4',1,0,'16'),              # Ni Ri (2)
   N('F#3',3,0,'8')],                                 # Ga (2) = 12 ✓

  # Bar 12: F# Power → E Dark Fifth transition
  [N('F#2',6,4,'8'),                                  # Bass (2)
   N('C#3',5,4,'16'), N('F#3',3,0,'16'),             # Ni Ga (2)
   N('E4',1,0,'8'),                                   # Ri (2)
   N('C#4',2,0,'16'), N('F#3',3,0,'16'),             # Ni Ga (2)
   N('E3',4,2,'8'),                                   # Ri low (2)
   N('E2',6,2,'8',sl=1)],                             # slide to E bass (2) = 12 ✓

  # Bar 13: E Dark Fifth (2-4-2-0-0-0) — tension
  [D('mp'),
   N('E2',6,2,'q'), N('E4',1,0,'q',c=1),            # pinch held (4)
   N('C#3',5,4,'16'), N('E3',4,2,'16'),              # Ni Ri low (2)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('F#3',3,0,'16'), N('E4',1,0,'16'),              # Ga Ri (2)
   N('E3',4,2,'8')],                                  # Ri low (2) = 12 ✓

  # Bar 14: E Dark → Home resolution
  [N('E2',6,2,'8'),                                   # Bass (2)
   N('E4',1,0,'16'), N('C#4',2,0,'16'),              # Ri Ni (2)
   N('C#3',5,4,'8'),                                  # Ni low (2)
   N('F#3',3,0,'16'), N('E3',4,2,'16'),              # Ga Ri (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D2',6,0,'8',sl=1)],                             # slide HOME (2) = 12 ✓

  # Bar 15: D Full Raga HOME — resolution
  [D('p'),
   N('D2',6,0,'q'), N('E4',1,0,'q',c=1),            # pinch held (4)
   N('F#3',3,0,'16'), N('C#4',2,0,'16'),             # Ga Ni (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D3',4,0,'16'), N('E4',1,0,'16'),               # Sa Ri (2)
   N('C#4',2,0,'8')],                                 # Ni (2) = 12 ✓

  # Bar 16: Full chord
  [D('pp')] + FC,
]

# Fix bar 2 (was 11): make first note quarter
V1[1] = [
   N('D2',6,0,'q'),                                   # Bass Sa held (4)
   N('E4',1,0,'16'), N('E4',1,0,'16',g=1),           # Ri grace
   N('F#4',1,2,'16',h=1),                             # H: →Ga (1)
   N('E4',1,0,'16',p=1),                              # P: →Ri (1)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('C#4',2,0,'16'), N('F#3',3,0,'16'),             # Ni Ga (2)
   N('E3',4,2,'8',sl=1)]                              # slide to Ri (2) = 4+1+0+1+1+2+1+1+2=13
# Still wrong. Let me simplify:
V1[1] = [
   N('D2',6,0,'8'),                                   # Bass (2)
   N('E4',1,0,'16',g=1), N('F#4',1,2,'16',h=1),     # grace+H (0+1)
   N('E4',1,0,'16',p=1),                              # P back (1)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('F#3',3,0,'16'), N('D3',4,0,'16'),              # Ga Sa (2)
   N('E3',4,2,'8',sl=1)]                              # slide Ri (2) = 2+0+1+1+2+2+1+1+2=12 ✓

# Fix bar 10 (was 13):
V1[9] = [
   N('A2',6,7,'8'),                                   # Bass (2)
   N('F#4',1,2,'16',g=1), N('A4',1,5,'16',sl=1),    # grace slide to HIGH Pa (0+1)
   N('F#4',1,2,'16',p=1),                             # P back (1)
   N('D4',2,1,'8'),                                   # Sa (2)
   N('A3',3,3,'16'), N('D3',4,0,'16'),               # Pa Sa (2)
   N('A2',5,0,'8'),                                   # Pa bass (2)
   N('F#2',6,4,'8',sl=1)]                             # slide to F# (2) = 2+0+1+1+2+1+1+2+2=12 ✓

# ╔═══════════════════════════════════════════════════════════════╗
# ║ VERSION 2: "JAZZ COLORS" — Shimmer, Suspended, Modal         ║
# ╚═══════════════════════════════════════════════════════════════╝
V2 = [
  # Bar 1: D Jazz Shimmer (0-4-0-0-0-2) — C#-D semitone tension
  [D('mp'),
   N('D2',6,0,'8'), N('F#4',1,2,'8',c=1),           # pinch (2)
   N('C#3',5,4,'16'), N('F#3',3,0,'16'),             # Ni-low Ga (2)
   N('C#4',2,0,'q'),                                  # Ni held — shimmering (4)
   N('D3',4,0,'16'), N('F#4',1,2,'16'),              # Sa Ga-high (2)
   N('C#3',5,4,'8')],                                 # Ni-low (2) = 12 ✓

  # Bar 2: Jazz Shimmer melody + internal movement
  [N('D2',6,0,'8'),                                   # Bass (2)
   N('F#4',1,2,'16'), N('F#4',1,2,'16',g=1),         # Ga grace
   N('E4',1,0,'16',p=1),                              # P: Ga→Ri (1)
   N('F#4',1,2,'16',h=1),                             # H: back to Ga (1)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('C#3',5,4,'16'), N('D3',4,0,'16'),              # Ni-low Sa (2)
   N('F#3',3,0,'8')],                                 # Ga (2) = 2+1+0+1+1+2+1+1+2=11
   # Fix: 

  # Bar 3: D Suspended Air (0-0-2-3-0-0) — contrast: no Ga
  [N('D2',6,0,'q'), N('E4',1,0,'q',c=1),            # pinch held (4)
   N('E3',4,2,'16'), N('A3',3,3,'16'),               # Ri Pa (2)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('A2',5,0,'16'), N('E3',4,2,'16'),               # Pa Ri (2)
   N('A3',3,3,'8')],                                  # Pa (2) = 12 ✓

  # Bar 4: Suspended melody
  [N('D2',6,0,'8'),                                   # (2)
   N('E4',1,0,'8'),                                   # (2)
   N('A3',3,3,'16',g=1), N('C#4',3,7,'16',sl=1),    # slide Pa→Ni on S3 (0+1)
   N('A3',3,3,'16',p=1),                              # P: back (1)
   N('E3',4,2,'8'),                                   # Ri (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('F#2',6,4,'8',sl=1)],                            # slide to F# bass (2) = 12 ✓

  # Bar 5: F# Bright Inversion (4-0-0-0-0-0) — just bass shifts
  [N('F#2',6,4,'q'), N('E4',1,0,'q',c=1),           # pinch held (4)
   N('C#4',2,0,'16'), N('F#3',3,0,'16'),             # Ni Ga (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D3',4,0,'16'), N('C#4',2,0,'16'),              # Sa Ni (2)
   N('E4',1,0,'8')],                                  # Ri (2) = 12 ✓

  # Bar 6: F# melody + transition
  [N('F#2',6,4,'8'),                                  # (2)
   N('E4',1,0,'16'), N('C#4',2,0,'16'),              # Ri Ni (2)
   N('F#3',3,0,'16',g=1), N('A3',3,3,'16',h=1),     # H: Ga→Pa (0+1)
   N('F#3',3,0,'16',p=1),                             # P: back (1)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D3',4,0,'8'),                                   # Sa (2)
   N('E2',6,2,'8',sl=1)],                             # slide to E (2) = 12 ✓

  # Bar 7: E Full Raga from Ri (2-0-0-0-0-5) — wide voicing
  [D('mf'),
   N('E2',6,2,'8'), N('A4',1,5,'8',c=1),            # pinch — E bass + A high! (2)
   N('C#4',2,0,'16'), N('F#3',3,0,'16'),             # Ni Ga (2)
   N('A2',5,0,'q'),                                   # Pa held (4)
   N('D3',4,0,'16'), N('C#4',2,0,'16'),              # Sa Ni (2)
   N('A4',1,5,'8')],                                  # Pa high (2) = 12 ✓

  # Bar 8: E melody with high Pa ornament
  [N('E2',6,2,'8'),                                   # (2)
   N('A4',1,5,'16'), N('A4',1,5,'16',g=1),           # Pa
   N('F#4',1,2,'16',p=1),                             # P: Pa→Ga (1)
   N('E4',1,0,'16',p=1),                              # P: Ga→Ri (1)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('A2',5,0,'8'),                                   # Pa bass (2)
   N('D3',4,0,'16'), N('A2',6,7,'16',sl=1)],         # Sa, slide to A (2) = 2+1+0+1+1+2+2+1+1=11
   # Fix:

  # Bar 9: A Suspended Pa (7-0-2-3-0-0) 
  [D('f'),
   N('A2',6,7,'8'), N('E4',1,0,'8',c=1),            # pinch (2)
   N('E3',4,2,'16'), N('A3',3,3,'16'),               # Ri Pa (2)
   N('C#4',2,0,'q'),                                  # Ni HELD (4)
   N('A2',5,0,'16'), N('E3',4,2,'16'),               # Pa Ri (2)
   N('A3',3,3,'8')],                                  # Pa (2) = 12 ✓

  # Bar 10: A Sus melody
  [N('A2',6,7,'8'),                                   # (2)
   N('E4',1,0,'16'), N('C#4',2,0,'16'),              # Ri Ni (2)
   N('A3',3,3,'8'),                                   # Pa (2)
   N('E3',4,2,'16',g=1), N('E3',4,2,'16'),           # grace Ri (0+1)
   N('C#4',2,0,'16'),                                 # Ni (1)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('E2',6,2,'8',sl=1)],                             # slide to E (2) = 12 ✓

  # Bar 11: C# Leading Tone (2-4-2-3-0-0) — tension
  [N('E2',6,2,'8'), N('E4',1,0,'8',c=1),            # E bass pinch (2)
   N('C#3',5,4,'16'), N('A3',3,3,'16'),              # Ni Pa (2)
   N('E3',4,2,'q'),                                   # Ri held (4)
   N('C#4',2,0,'16'), N('E4',1,0,'16'),              # Ni Ri (2)
   N('A3',3,3,'8')],                                  # Pa (2) = 12 ✓

  # Bar 12: C# tension → resolve
  [N('E2',6,2,'8'),                                   # (2)
   N('C#4',2,0,'16'), N('A3',3,3,'16'),              # Ni Pa (2)
   N('C#3',5,4,'16'), N('E3',4,2,'16'),              # Ni-low Ri (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('E4',1,0,'16'), N('D3',4,0,'16'),               # Ri Sa (2)
   N('D2',6,0,'8',sl=1)],                             # slide HOME (2) = 12 ✓

  # Bar 13: D Full Raga (0-0-0-0-0-0) — relief
  [D('mp'),
   N('D2',6,0,'q'), N('E4',1,0,'q',c=1),            # (4)
   N('F#3',3,0,'16'), N('A2',5,0,'16'),              # Ga Pa (2)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('D3',4,0,'16'), N('F#3',3,0,'16'),              # Sa Ga (2)
   N('A2',5,0,'8')],                                  # Pa (2) = 12 ✓

  # Bar 14: Full Raga melody → back to shimmer
  [N('D2',6,0,'8'),                                   # (2)
   N('E4',1,0,'16'), N('C#4',2,0,'16'),              # Ri Ni (2)
   N('F#3',3,0,'8'),                                  # Ga (2)
   N('A2',5,0,'16'), N('D3',4,0,'16'),               # Pa Sa (2)
   N('C#4',2,0,'16'), N('C#3',5,4,'16',sl=1),        # Ni, slide to low Ni (2)
   N('D3',4,0,'8')],                                  # Sa pedal (2) = 12 ✓

  # Bar 15: D Jazz Shimmer (0-4-0-0-0-2) — bookend
  [D('p'),
   N('D2',6,0,'q'), N('F#4',1,2,'q',c=1),           # (4)
   N('C#3',5,4,'16'), N('C#4',2,0,'16'),             # Ni pair (2)
   N('D3',4,0,'8'),                                   # Sa (2)
   N('F#3',3,0,'16'), N('C#3',5,4,'16'),             # Ga Ni (2)
   N('F#4',1,2,'8')],                                 # Ga high (2) = 12 ✓

  # Bar 16: Full chord
  [D('pp')] + FC,
]

# Fix bar 2 of V2:
V2[1] = [
   N('D2',6,0,'8'),                                   # (2)
   N('F#4',1,2,'16'), N('E4',1,0,'16',g=1),          # Ga, grace
   N('F#4',1,2,'16',h=1),                             # H: back (1)
   N('C#4',2,0,'16'),                                 # Ni (1)
   N('D3',4,0,'8'),                                   # Sa (2)
   N('C#3',5,4,'16'), N('F#3',3,0,'16'),             # Ni Ga (2)
   N('D3',4,0,'8')]                                   # Sa (2) = 2+1+0+1+1+2+1+1+2=11
# Still 11. grace doesn't count, but neither does chord. Real: 2+1+1+1+2+1+1+2=11. 
# Make D3 at end a quarter:
V2[1] = [
   N('D2',6,0,'8'),                                   # (2)
   N('F#4',1,2,'8'),                                  # Ga (2)
   N('E4',1,0,'16',g=1), N('F#4',1,2,'16',h=1),     # grace+H (0+1)
   N('C#4',2,0,'16'),                                 # Ni (1)
   N('D3',4,0,'8'),                                   # Sa (2)
   N('C#3',5,4,'16'), N('F#3',3,0,'16'),             # Ni Ga (2)
   N('D3',4,0,'8')]                                   # Sa (2) = 2+2+0+1+1+2+1+1+2=12 ✓

# Fix bar 8 of V2:
V2[7] = [
   N('E2',6,2,'8'),                                   # (2)
   N('A4',1,5,'16'), N('A4',1,5,'16',g=1),           # Pa, grace
   N('F#4',1,2,'16',p=1),                             # P (1)
   N('E4',1,0,'16',p=1),                              # P (1)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('A2',6,7,'q',sl=1)]                              # slide to A (4) = 2+1+0+1+1+2+2+4=13
# Too much. Simpler:
V2[7] = [
   N('E2',6,2,'8'),                                   # (2)
   N('A4',1,5,'16',g=1), N('F#4',1,2,'16',p=1),     # grace P: Pa→Ga (0+1)
   N('E4',1,0,'16',p=1),                              # P: →Ri (1)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D3',4,0,'8'),                                   # Sa (2)
   N('A2',6,7,'8',sl=1)]                              # slide A (2) = 2+0+1+1+2+2+2+2=12 ✓

# ╔═══════════════════════════════════════════════════════════════╗
# ║ VERSION 3: "CONTEMPORARY FLOW" — Modern fingerstyle          ║
# ╚═══════════════════════════════════════════════════════════════╝
V3 = [
  # Bar 1: D Full Raga — groovy entrance
  [D('mf'),
   N('D2',6,0,'8'), N('E4',1,0,'8',c=1),            # (2)
   N('C#4',2,0,'16'), N('F#3',3,0,'16'),             # (2)
   N('A2',5,0,'8'),                                   # (2)
   N('D3',4,0,'16'), N('C#4',2,0,'16'),              # (2)
   N('F#3',3,0,'16'), N('E4',1,0,'16'),              # (2)
   N('A2',5,0,'8')],                                  # (2) = 12 ✓

  # Bar 2: Groove with hammer
  [N('D2',6,0,'8'),                                   # (2)
   N('F#3',3,0,'16'), N('F#3',3,0,'16',g=1),         # grace
   N('A3',3,3,'16',h=1),                              # H: Ga→Pa (1)
   N('E4',1,0,'16'),                                  # Ri (1)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('C#4',2,0,'16'), N('D3',4,0,'16'),              # Ni Sa (2)
   N('A2',6,7,'q',sl=1)],                             # slide A bass (4) = 2+1+0+1+1+2+1+1+4=13
   # Fix: shorten last note

  # Bar 3: A Full Raga from Pa (7-0-0-0-0-0)
  [N('A2',6,7,'8'), N('E4',1,0,'8',c=1),            # (2)
   N('F#3',3,0,'16'), N('C#4',2,0,'16'),             # (2)
   N('D3',4,0,'8'),                                   # (2)
   N('A2',5,0,'16'), N('F#3',3,0,'16'),              # (2)
   N('E4',1,0,'16'), N('C#4',2,0,'16'),              # (2)
   N('D3',4,0,'8')],                                  # (2) = 12 ✓

  # Bar 4: A melody + transition
  [N('A2',6,7,'8'),                                   # (2)
   N('E4',1,0,'16'), N('E4',1,0,'16',g=1),           # grace
   N('F#4',1,2,'16',h=1),                             # H: Ri→Ga (1)
   N('E4',1,0,'16',p=1),                              # P: back (1)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('A2',5,0,'16'), N('D3',4,0,'16'),               # Pa Sa (2)
   N('F#2',6,4,'q',sl=1)],                            # slide F# (4) = 2+1+0+1+1+2+1+1+4=13
   # Fix

  # Bar 5: F# Minor Cathedral (4-0-4-3-0-0)
  [N('F#2',6,4,'8'), N('E4',1,0,'8',c=1),           # (2)
   N('A3',3,3,'16'), N('C#4',2,0,'16'),              # Pa Ni (2)
   N('F#3',4,4,'8'),                                  # Ga (2)
   N('A2',5,0,'16'), N('A3',3,3,'16'),               # Pa Pa (2)
   N('C#4',2,0,'16'), N('E4',1,0,'16'),              # Ni Ri (2)
   N('F#3',4,4,'8')],                                 # Ga (2) = 12 ✓

  # Bar 6: F#m dark melody
  [N('F#2',6,4,'8'),                                  # (2)
   N('E4',1,0,'16'), N('C#4',2,0,'16'),              # (2)
   N('A3',3,3,'16',g=1), N('F#3',3,0,'16',p=1),     # P: Pa→Ga (0+1)
   N('E3',4,2,'16'),                                  # Ri (1)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('D2',6,0,'8',sl=1)],                             # slide home (2) = 12 ✓

  # Bar 7: D Suspended Air (0-0-2-3-0-0) — contrast
  [N('D2',6,0,'q'), N('E4',1,0,'q',c=1),            # (4)
   N('E3',4,2,'16'), N('A3',3,3,'16'),               # Ri Pa (2)
   N('A2',5,0,'8'),                                   # (2)
   N('C#4',2,0,'16'), N('A3',3,3,'16'),              # Ni Pa (2)
   N('E3',4,2,'8')],                                  # Ri (2) = 12 ✓

  # Bar 8: Suspended melody
  [N('D2',6,0,'8'),                                   # (2)
   N('E4',1,0,'16'), N('C#4',2,0,'16'),              # (2)
   N('E3',4,2,'16',g=1), N('A3',3,3,'16',h=1),      # H: Ri→Pa (0+1)
   N('E3',4,2,'16',p=1),                              # P: back (1)
   N('A2',5,0,'8'),                                   # (2)
   N('C#4',2,0,'8'),                                  # (2)
   N('E2',6,2,'8',sl=1)],                             # slide E (2) = 12 ✓

  # Bar 9: E Quartal (2-0-0-3-1-0) — massive
  [D('f'),
   N('E2',6,2,'8'), N('E4',1,0,'8',c=1),            # (2)
   N('D4',2,1,'16'), N('A3',3,3,'16'),               # Sa Pa (2)
   N('D3',4,0,'8'),                                   # Sa (2)
   N('A2',5,0,'16'), N('D4',2,1,'16'),               # Pa Sa (2)
   N('A3',3,3,'16'), N('E4',1,0,'16'),               # Pa Ri (2)
   N('D3',4,0,'8')],                                  # Sa (2) = 12 ✓

  # Bar 10: Quartal → A Barre
  [N('E2',6,2,'8'),                                   # (2)
   N('D4',2,1,'16'), N('D4',2,1,'16',g=1),           # grace
   N('E4',2,3,'16',h=1),                              # H: Sa→Ri on S2 (1)
   N('D4',2,1,'16',p=1),                              # P: back (1)
   N('A3',3,3,'8'),                                   # Pa (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D3',4,0,'8'),                                   # Sa (2)
   N('A2',6,7,'8',sl=1)],                             # slide A (2) = 2+1+0+1+1+2+2+2+2=13
   # Fix

  # Bar 11: C# A Barre (7-0-7-7-0-0) — massive A
  [N('A2',6,7,'8'), N('E4',1,0,'8',c=1),            # (2)
   N('C#4',3,7,'16'), N('C#4',2,0,'16'),             # Ni pair (2)
   N('A3',4,7,'8'),                                   # Pa (2)
   N('A2',5,0,'16'), N('C#4',2,0,'16'),              # Pa Ni (2)
   N('E4',1,0,'16'), N('C#4',3,7,'16'),              # Ri Ni (2)
   N('A3',4,7,'8')],                                  # Pa (2) = 12 ✓

  # Bar 12: A → F# Power
  [N('A2',6,7,'8'),                                   # (2)
   N('E4',1,0,'16'), N('C#4',2,0,'16'),              # (2)
   N('A3',4,7,'16'), N('A2',5,0,'16'),               # (2)
   N('C#4',3,7,'16',g=1), N('A3',3,3,'16',p=1),     # P: Ni→Pa on S3 (0+1)
   N('F#3',3,0,'16',p=1),                             # P: Pa→Ga (1)
   N('F#2',6,4,'q',sl=1)],                            # slide F# (4) = 2+1+1+1+1+0+1+1+4=12 ✓

  # Bar 13: F# Power (4-4-4-0-0-0) — relentless
  [D('mf'),
   N('F#2',6,4,'8'), N('E4',1,0,'8',c=1),           # (2)
   N('C#3',5,4,'16'), N('C#4',2,0,'16'),             # (2)
   N('F#3',4,4,'8'),                                  # (2)
   N('C#3',5,4,'16'), N('F#3',3,0,'16'),             # (2)
   N('E4',1,0,'16'), N('C#4',2,0,'16'),              # (2)
   N('F#3',4,4,'8')],                                 # (2) = 12 ✓

  # Bar 14: F# → Home
  [N('F#2',6,4,'8'),                                  # (2)
   N('C#4',2,0,'16'), N('E4',1,0,'16'),              # (2)
   N('F#3',3,0,'16',g=1), N('E3',4,2,'16',p=1),     # P: Ga→Ri (0+1)
   N('D3',4,0,'16',p=1),                              # P: Ri→Sa (1)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D3',4,0,'16'), N('E4',1,0,'16'),               # Sa Ri (2)
   N('D2',6,0,'8',sl=1)],                             # slide HOME (2) = 12 ✓

  # Bar 15: D Home resolution
  [D('p'),
   N('D2',6,0,'q'), N('E4',1,0,'q',c=1),            # (4)
   N('F#3',3,0,'16'), N('C#4',2,0,'16'),             # (2)
   N('A2',5,0,'8'),                                   # (2)
   N('D3',4,0,'16'), N('E4',1,0,'16'),               # (2)
   N('C#4',2,0,'8')],                                 # (2) = 12 ✓

  # Bar 16: full chord
  [D('pp')] + FC,
]

# Fix V3 bar 2:
V3[1] = [
   N('D2',6,0,'8'),                                   # (2)
   N('F#3',3,0,'16',g=1), N('A3',3,3,'16',h=1),     # H: Ga→Pa (0+1)
   N('E4',1,0,'16'),                                  # Ri (1)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('C#4',2,0,'16'), N('D3',4,0,'16'),              # Ni Sa (2)
   N('E4',1,0,'8'),                                   # Ri (2)
   N('A2',6,7,'8',sl=1)]                              # slide A (2) = 2+0+1+1+2+1+1+2+2=12 ✓

# Fix V3 bar 4:
V3[3] = [
   N('A2',6,7,'8'),                                   # (2)
   N('E4',1,0,'16',g=1), N('F#4',1,2,'16',h=1),     # H: Ri→Ga (0+1)
   N('E4',1,0,'16',p=1),                              # P: back (1)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('A2',5,0,'16'), N('D3',4,0,'16'),               # Pa Sa (2)
   N('F#3',3,0,'8'),                                  # Ga (2)
   N('F#2',6,4,'8',sl=1)]                             # slide F# (2) = 2+0+1+1+2+1+1+2+2=12 ✓

# Fix V3 bar 10:
V3[9] = [
   N('E2',6,2,'8'),                                   # (2)
   N('D4',2,1,'16',g=1), N('E4',2,3,'16',h=1),      # H: Sa→Ri on S2 (0+1)
   N('D4',2,1,'16',p=1),                              # P: back (1)
   N('A3',3,3,'8'),                                   # Pa (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D3',4,0,'8'),                                   # Sa (2)
   N('A2',6,7,'8',sl=1)]                              # slide A (2) = 2+0+1+1+2+2+2+2=12 ✓

# ════════════ WRITE FILES ════════════
import re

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
        if i==16: xml.append('      <barline location="right"><bar-style>light-heavy</bar-style></barline>')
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
    print(f'{"✓" if ok else "✗"} {path}')

base = '/Users/saket.gaikwad/Guitar/composition'
write('Hamsadhwani S1 - Raga Journey', V1, f'{base}/section1_raga_journey.musicxml')
write('Hamsadhwani S1 - Jazz Colors', V2, f'{base}/section1_jazz_colors.musicxml')
write('Hamsadhwani S1 - Contemporary Flow', V3, f'{base}/section1_contemporary.musicxml')
