#!/usr/bin/env python3
"""3 Fingerpicking Patterns v6 — with chord shape annotations and classical raga pakad."""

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

def CH(name):
    """Chord shape annotation — shows above the tab"""
    return f'      <direction placement="above"><direction-type><words font-size="10" font-weight="bold">{name}</words></direction-type></direction>'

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
# ║ VERSION 1: "RAGA JOURNEY" — Classical Hamsadhwani Alaap          ║
# ║ Follows pakad: Pa-Ga-Ri-Sa                                       ║
# ║ Alaap structure: Sa→Ri→Ga→Pa→Ni→Sa'→avarohanam→pakad→resolve   ║
# ╚══════════════════════════════════════════════════════════════════╝
V1 = [
  # Bar 1: Sa drone — just Sa-Pa, melody: Sa holds, Ri whispers
  [DY('p'), CH('Full Raga (0-0-0-0-0-0)'),
   N('D2',6,0,'q'), N('E4',1,0,'q',c=1),            # Sa+Ri pinch (4)
   N('D3',4,0,'16'), N('A2',5,0,'16'),               # Sa Pa (2)
   N('D3',4,0,'q'),                                   # Sa held — drone emphasis (4)
   N('E3',4,2,'8',h=1)],                              # H: Sa→Ri (first hint) (2) = 12✓

  # Bar 2: Sa-Ri-Sa — the first alaap gesture
  [N('D2',6,0,'8'),                                   # Bass Sa (2)
   N('E4',1,0,'16'), N('E4',1,0,'16',g=1),           # Ri grace
   N('D3',4,0,'16',po=1),                             # P: back to Sa (1)
   N('E3',4,2,'16',h=1),                              # H: Sa-Ri again (1)
   N('A2',5,0,'8'),                                   # Pa drone (2)
   N('D3',4,0,'16'), N('C#4',2,0,'16'),              # Sa, Ni peek (2)
   N('E4',1,0,'8')],                                  # Ri (vaadi) rings (2) = 12✓

  # Bar 3: Ri established, melody: Sa-Ri-Ga-Ri (first ascent)
  [CH('Suspended Air (0-0-2-3-0-0)'),
   N('D2',6,0,'8'), N('E4',1,0,'8',c=1),            # (2)
   N('E3',4,2,'16'),                                  # Ri low (1)
   N('E3',4,2,'16',g=1), N('A3',3,3,'16',sl=1),     # slide Ri→Pa on S3! (0+1) [Ga skipped = raga movement]
   N('A2',5,0,'8'),                                   # Pa drone (2)
   N('A3',3,3,'16'), N('E3',4,2,'16',po=1),          # Pa→Ri descent (2)... wait
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('E3',4,2,'8')],                                  # Ri settles (2) = 2+1+0+1+2+1+1+2+2=12✓

  # Bar 4: Ga appears! melody: Ri-Ga-Ri-Sa (Ga as turning point)
  [N('D2',6,0,'8'),                                   # Bass (2)
   N('E3',4,2,'16'),                                  # Ri (1)
   N('F#3',3,0,'16'),                                 # Ga! First clear appearance (1)
   N('F#3',3,0,'16',g=1), N('E3',4,2,'16',po=1),    # grace P: Ga→Ri (classic turn) (0+1)
   N('D3',4,0,'16'),                                  # Sa (1)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D3',4,0,'8'),                                   # Sa (2)
   N('F#2',6,4,'8',sl=1)],                            # slide to Ga bass (2) = 12✓

  # Bar 5: Ga exploration, melody: Ga-Ri-Sa...Ga-Pa! (the leap)
  [DY('mp'), CH('F#m Cathedral (4-0-4-3-0-0)'),
   N('F#2',6,4,'8'), N('E4',1,0,'8',c=1),           # Ga bass + Ri (2)
   N('F#3',4,4,'16'), N('E3',4,2,'16',po=1),         # P: Ga→Ri on S4 (2)... 
   N('A3',3,3,'q'),                                   # Pa! THE LEAP — held (4)
   N('F#3',4,4,'16'), N('A2',5,0,'16'),              # Ga Pa (2)
   N('E4',1,0,'8')],                                  # Ri (2) = 12✓

  # Bar 6: Pa-Ga oscillation, then Pa-Ga-Ri-Sa pakad preview
  [N('F#2',6,4,'8'),                                  # Ga bass (2)
   N('A3',3,3,'16'), N('F#3',3,0,'16',po=1),         # P: Pa→Ga on S3 (2)
   N('A3',3,3,'16',h=1),                              # H: back to Pa (1)
   N('F#3',3,0,'16',po=1),                            # P: Pa→Ga again (oscillation!) (1)
   N('E3',4,2,'8'),                                   # Ri (2)
   N('D3',4,0,'8',po=1),                              # P: Ri→Sa (2)
   N('A2',6,7,'8',sl=1)],                             # slide to Pa bass (2) = 12✓

  # Bar 7: THE PAKAD — Pa-Ga-Ri-Sa as the melody within picking
  [DY('mf'), CH('A Warm (7-0-0-3-1-2)'),
   N('A2',6,7,'q'), N('F#4',1,2,'q',c=1),           # Pa bass + Ga high pinch (4)
   N('A3',3,3,'16'),                                  # Pa (pakad starts!) (1)
   N('F#3',3,0,'16',po=1),                            # P: Ga (pakad note 2) (1)
   N('D3',4,0,'8'),                                   # [breath] Sa pedal (2)
   N('E3',4,2,'16'),                                  # Ri (pakad note 3) (1)
   N('D3',4,0,'16',po=1),                             # P: Sa (pakad note 4!) (1)
   N('A2',5,0,'8')],                                  # Pa drone confirms (2) = 12✓

  # Bar 8: Pakad extension — Ri held (vaadi emphasis before Ni)
  [N('A2',6,7,'8'),                                   # Pa bass (2)
   N('E4',1,0,'q'),                                   # Ri HELD — vaadi moment (4)
   N('D4',2,1,'16'), N('A3',3,3,'16'),               # Sa Pa quick (2)
   N('E3',4,2,'8'),                                   # Ri low (2)
   N('D2',6,0,'8',sl=1)],                             # slide to Sa bass (2) = 12✓

  # Bar 9: Ni introduction! melody: Pa-Ni-Sa' (upper reach)
  [DY('f'), CH('Jazz Shimmer (0-4-0-0-0-2)'),
   N('D2',6,0,'8'), N('F#4',1,2,'8',c=1),           # Sa + Ga-high (2)
   N('A3',3,3,'16'),                                  # Pa (1)
   N('A3',3,3,'16',g=1), N('C#4',3,7,'16',sl=1),    # slide Pa→Ni! on S3 (first Ni!) (0+1)
   N('C#4',2,0,'8'),                                  # Ni rings (2)
   N('C#4',2,0,'16',g=1), N('D4',2,1,'16',h=1),     # H: Ni→Sa'! (the goal!) (0+1)
   N('C#4',2,0,'8'),                                  # Ni settles back (2)
   N('A2',5,0,'8')],                                  # Pa (2) = 2+1+0+1+2+0+1+2+2=11...
   # Fix: make Pa at end quarter

  # Bar 10: Ni-Pa oscillation, then Sa'-Ni-Pa descent
  [N('D2',6,0,'8'),                                   # Sa bass (2)
   N('C#4',2,0,'16'), N('C#4',2,0,'16',g=1),         # Ni grace
   N('D4',2,1,'16',h=1),                              # H: Ni→Sa' (1)
   N('C#4',2,0,'16',po=1),                            # P: Sa'→Ni (1)
   N('A3',3,3,'8'),                                   # Pa (descent) (2)
   N('F#3',3,0,'8',po=1),                             # P: →Ga (descent continues) (2)
   N('A2',5,0,'8'),                                   # Pa drone (2)
   N('E2',6,2,'8',sl=1)],                             # slide to Ri bass (2) = 12✓

  # Bar 11: Full avarohanam — Sa'-Ni-Pa-Ga-Ri-Sa as melody!
  [DY('mf'), CH('E Quartal (2-0-0-3-1-0)'),
   N('E2',6,2,'8'), N('E4',1,0,'8',c=1),            # Ri bass + Ri high (2)
   # Sa'-Ni-Pa-Ga-Ri-Sa in 16ths — the full descent!
   N('D4',2,1,'16'),                                  # Sa' (1)
   N('C#4',2,0,'16',po=1),                            # Ni (1)
   N('A3',3,3,'16'),                                  # Pa (1)
   N('F#3',3,0,'16',po=1),                            # Ga (1)
   N('E3',4,2,'16'),                                  # Ri (1)
   N('D3',4,0,'16',po=1),                             # Sa! Complete avarohanam (1)
   N('A2',5,0,'8')],                                  # Pa drone (2) = 12✓

  # Bar 12: Pakad reprise — Pa-Ga-Ri-Sa with ornaments
  [N('E2',6,2,'8'),                                   # Ri bass (2)
   N('A3',3,3,'16'),                                  # Pa (1)
   N('A3',3,3,'16',g=1), N('F#3',3,0,'16',po=1),    # P: Pa→Ga (with grace) (0+1)
   N('F#3',3,0,'16',g=1), N('E3',4,2,'16',po=1),    # P: Ga→Ri (gamaka) (0+1)
   N('E3',4,2,'q'),                                   # Ri HELD — vaadi savored (4)
   N('D3',4,0,'8',po=1),                              # P: finally Sa (2)
   N('D2',6,0,'8',sl=1)],                             # slide home (2) = 2+1+0+1+0+1+4+2+2=13
   # Fix: make Ri held an 8th

  # Bar 13: Gentle return — Ri resolving to Sa
  [DY('p'), CH('Full Raga (0-0-0-0-0-0)'),
   N('D2',6,0,'q'), N('E4',1,0,'q',c=1),            # Sa+Ri pinch (4)
   N('F#3',3,0,'16'), N('E3',4,2,'16'),              # Ga Ri (2)
   N('D3',4,0,'8'),                                   # Sa (2)
   N('A2',5,0,'16'), N('C#4',2,0,'16'),              # Pa Ni (2)
   N('E4',1,0,'8')],                                  # Ri final (2) = 12✓

  # Bar 14: Ri→Sa — final resolution gesture
  [N('D2',6,0,'8'),                                   # Sa bass (2)
   N('E4',1,0,'16'), N('E4',1,0,'16',g=1),           # Ri grace
   N('D3',4,0,'q',po=1),                              # P: Ri→Sa HELD (4) [the resolution]
   N('A2',5,0,'8'),                                   # Pa (2)
   N('F#3',3,0,'16'), N('D3',4,0,'16'),              # Ga Sa (2)
   N('D2',6,0,'8')],                                  # Sa bass confirms (2) = 12✓

  # Bar 15: Sa home — peaceful
  [DY('pp'), CH('Full Raga (0-0-0-0-0-0)'),
   N('D2',6,0,'q'), N('E4',1,0,'q',c=1),            # (4)
   N('C#4',2,0,'16'), N('F#3',3,0,'16'),             # Ni Ga (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D3',4,0,'16'), N('E4',1,0,'16'),               # Sa Ri (2)
   N('D3',4,0,'8')],                                  # Sa (2) = 12✓

  # Bar 16: Final chord
  [CH('Dmaj9 — Full Hamsadhwani')] + FC,
]

# Fix bar 9 (total was 11):
V1[8] = [DY('f'), CH('Jazz Shimmer (0-4-0-0-0-2)'),
   N('D2',6,0,'8'), N('F#4',1,2,'8',c=1),           # Sa + Ga-high (2)
   N('A3',3,3,'16'),                                  # Pa (1)
   N('A3',3,3,'16',g=1), N('C#4',3,7,'16',sl=1),    # slide Pa→Ni! (0+1)
   N('C#4',2,0,'8'),                                  # Ni rings (2)
   N('C#4',2,0,'16',g=1), N('D4',2,1,'16',h=1),     # H: Ni→Sa'! (0+1)
   N('C#4',2,0,'8'),                                  # Ni back (2)
   N('A2',5,0,'q')]                                   # Pa held (4) = 2+1+0+1+2+0+1+2+4=13
# Still 13. Remove a note:
V1[8] = [DY('f'), CH('Jazz Shimmer (0-4-0-0-0-2)'),
   N('D2',6,0,'8'), N('F#4',1,2,'8',c=1),           # (2)
   N('A3',3,3,'8'),                                   # Pa (2)
   N('A3',3,3,'16',g=1), N('C#4',3,7,'16',sl=1),    # slide Pa→Ni (0+1)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('C#4',2,0,'16',g=1), N('D4',2,1,'16',h=1),     # H: Ni→Sa' (0+1)
   N('C#4',2,0,'8'),                                  # Ni (2)
   N('A2',5,0,'8')]                                   # Pa (2) = 2+2+0+1+2+0+1+2+2=12✓

# Fix bar 12 (total was 13):
V1[11] = [
   N('E2',6,2,'8'),                                   # Ri bass (2)
   N('A3',3,3,'16'),                                  # Pa (1)
   N('A3',3,3,'16',g=1), N('F#3',3,0,'16',po=1),    # P: Pa→Ga (0+1)
   N('F#3',3,0,'16',g=1), N('E3',4,2,'16',po=1),    # P: Ga→Ri (0+1)
   N('E3',4,2,'8'),                                   # Ri (2)
   N('D3',4,0,'8',po=1),                              # P: →Sa (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D2',6,0,'8',sl=1)]                              # slide home (2) = 2+1+0+1+0+1+2+2+2+2=13
# Fix: remove one 8th
V1[11] = [
   N('E2',6,2,'8'),                                   # (2)
   N('A3',3,3,'16'),                                  # Pa — pakad starts (1)
   N('A3',3,3,'16',g=1), N('F#3',3,0,'16',po=1),    # P: →Ga (0+1)
   N('F#3',3,0,'16',g=1), N('E3',4,2,'16',po=1),    # P: →Ri (gamaka) (0+1)
   N('D3',4,0,'8',po=1),                              # Sa! Pakad complete (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D2',6,0,'q',sl=1)]                              # slide home Sa held (4) = 2+1+0+1+0+1+2+2+4=13
# Still 13! The issue is 2 graces + their targets. Let me count only non-grace non-chord:
# E2(2) + A3(1) + F#3(1) + E3(1) + D3(2) + A2(2) + D2(4) = 13. Too much.
# Fix: shorten D2 to 8th:
V1[11] = [
   N('E2',6,2,'8'),                                   # (2)
   N('A3',3,3,'16'),                                  # Pa (1)
   N('A3',3,3,'16',g=1), N('F#3',3,0,'16',po=1),    # P: →Ga (0+1)
   N('F#3',3,0,'16',g=1), N('E3',4,2,'16',po=1),    # P: →Ri (0+1)
   N('D3',4,0,'8',po=1),                              # Sa (2)
   N('A2',5,0,'8'),                                   # Pa (2)
   N('D2',6,0,'8',sl=1)]                              # home (2) = 2+1+1+1+2+2+2=11. 
# 11! Missing 1. Add a 16th:
V1[11] = [
   N('E2',6,2,'8'),                                   # (2)
   N('A3',3,3,'16'),                                  # Pa (1)
   N('A3',3,3,'16',g=1), N('F#3',3,0,'16',po=1),    # P: →Ga (0+1)
   N('F#3',3,0,'16',g=1), N('E3',4,2,'16',po=1),    # P: →Ri (0+1)
   N('D3',4,0,'8',po=1),                              # Sa (2)
   N('A2',5,0,'16'), N('D3',4,0,'16'),               # Pa Sa (2)
   N('D2',6,0,'8',sl=1)]                              # home (2) = 2+1+1+1+2+1+1+2=11... 
# Non-grace: E2(2)+A3(1)+F#3(1)+E3(1)+D3(2)+A2(1)+D3(1)+D2(2) = 11. STILL 11.
# The graces take 0 but I have 2 grace+target pairs. Each grace=0, target=1(16th).
# Real notes: 8+16 + 16+16 + 8 + 16+16 + 8 = 2+1+1+1+2+1+1+2 = 11.
# Need 12. Make the first note a quarter:
V1[11] = [
   N('E2',6,2,'q'),                                   # Ri bass held (4)
   N('A3',3,3,'16'),                                  # Pa (1)
   N('A3',3,3,'16',g=1), N('F#3',3,0,'16',po=1),    # P: →Ga (0+1)
   N('F#3',3,0,'16',g=1), N('E3',4,2,'16',po=1),    # P: →Ri (0+1)
   N('D3',4,0,'8',po=1),                              # Sa (2)
   N('D2',6,0,'q',sl=1)]                              # slide home (4) = 4+1+1+1+2+4=13. NO.
# OK: 4+1+0+1+0+1+2+4=13. Let me just do simple:
V1[11] = [
   N('E2',6,2,'8'),                                   # (2)
   N('A3',3,3,'8'),                                   # Pa — pakad (2)
   N('A3',3,3,'16',g=1), N('F#3',3,0,'16',po=1),    # P: →Ga (0+1)
   N('E3',4,2,'8'),                                   # Ri (2)
   N('D3',4,0,'8',po=1),                              # P: Sa! Complete (2)
   N('A2',5,0,'16'), N('D2',6,0,'16',sl=1),          # Pa, slide home (2)
   N('D3',4,0,'8')]                                   # Sa pedal (2) = 2+2+0+1+2+2+1+1+2=13. 
# 2+2+1+2+2+1+1+2=13 without grace. Ugh.
# Simplest fix: all 8ths, 6 notes:
V1[11] = [
   N('E2',6,2,'8'),                                   # (2)
   N('A3',3,3,'8'),                                   # Pa (2)
   N('F#3',3,0,'8',po=1),                             # P: Ga (2)
   N('E3',4,2,'8'),                                   # Ri (2)
   N('D3',4,0,'8',po=1),                              # P: Sa — pakad done (2)
   N('D2',6,0,'8',sl=1)]                              # slide home (2) = 12✓ Clean pakad as six 8ths!


# ╔══════════════════════════════════════════════════════════════════╗
# ║ VERSION 2: "JAZZ COLORS" — with chord annotations               ║
# ╚══════════════════════════════════════════════════════════════════╝
V2 = [
  [DY('mp'), CH('Jazz Shimmer (0-4-0-0-0-2)'),
   N('D2',6,0,'8'), N('F#4',1,2,'8',c=1),
   N('C#3',5,4,'16'), N('F#3',3,0,'16'),
   N('C#4',2,0,'q'),
   N('D3',4,0,'16'), N('F#4',1,2,'16'),
   N('C#3',5,4,'8')],                                 # 12✓

  [N('D2',6,0,'8'),
   N('F#4',1,2,'8'),
   N('E4',1,0,'16',g=1), N('F#4',1,2,'16',h=1),
   N('C#4',2,0,'16'),
   N('D3',4,0,'8'),
   N('C#3',5,4,'16'), N('F#3',3,0,'16'),
   N('D3',4,0,'8')],                                  # 12✓

  [CH('Suspended Air (0-0-2-3-0-0)'),
   N('D2',6,0,'q'), N('E4',1,0,'q',c=1),
   N('E3',4,2,'16'), N('A3',3,3,'16'),
   N('C#4',2,0,'8'),
   N('A2',5,0,'16'), N('E3',4,2,'16'),
   N('A3',3,3,'8')],                                  # 12✓

  [N('D2',6,0,'8'),
   N('E4',1,0,'8'),
   N('A3',3,3,'16',g=1), N('C#4',3,7,'16',sl=1),
   N('A3',3,3,'16',po=1),
   N('E3',4,2,'8'),
   N('A2',5,0,'8'),
   N('F#2',6,4,'8',sl=1)],                            # 12✓

  [CH('Bright Inversion (4-0-0-0-0-0)'),
   N('F#2',6,4,'q'), N('E4',1,0,'q',c=1),
   N('C#4',2,0,'16'), N('F#3',3,0,'16'),
   N('A2',5,0,'8'),
   N('D3',4,0,'16'), N('C#4',2,0,'16'),
   N('E4',1,0,'8')],                                  # 12✓

  [N('F#2',6,4,'8'),
   N('E4',1,0,'16'), N('C#4',2,0,'16'),
   N('F#3',3,0,'16',g=1), N('A3',3,3,'16',h=1),
   N('F#3',3,0,'16',po=1),
   N('A2',5,0,'8'),
   N('D3',4,0,'8'),
   N('E2',6,2,'8',sl=1)],                             # 12✓

  [DY('mf'), CH('Full from Ri (2-0-0-0-0-5)'),
   N('E2',6,2,'8'), N('A4',1,5,'8',c=1),
   N('C#4',2,0,'16'), N('F#3',3,0,'16'),
   N('A2',5,0,'q'),
   N('D3',4,0,'16'), N('C#4',2,0,'16'),
   N('A4',1,5,'8')],                                  # 12✓

  [N('E2',6,2,'8'),
   N('A4',1,5,'16',g=1), N('F#4',1,2,'16',po=1),
   N('E4',1,0,'16',po=1),
   N('C#4',2,0,'8'),
   N('A2',5,0,'8'),
   N('D3',4,0,'8'),
   N('A2',6,7,'8',sl=1)],                             # 12✓

  [DY('f'), CH('Suspended Pa (7-0-2-3-0-0)'),
   N('A2',6,7,'8'), N('E4',1,0,'8',c=1),
   N('E3',4,2,'16'), N('A3',3,3,'16'),
   N('C#4',2,0,'q'),
   N('A2',5,0,'16'), N('E3',4,2,'16'),
   N('A3',3,3,'8')],                                  # 12✓

  [N('A2',6,7,'8'),
   N('E4',1,0,'16'), N('C#4',2,0,'16'),
   N('A3',3,3,'8'),
   N('E3',4,2,'16',g=1), N('E3',4,2,'16'),
   N('C#4',2,0,'16'),
   N('A2',5,0,'8'),
   N('E2',6,2,'8',sl=1)],                             # 2+1+1+2+0+1+1+2+2=12✓

  [CH('Leading Tone (2-4-2-3-0-0)'),
   N('E2',6,2,'8'), N('E4',1,0,'8',c=1),
   N('C#3',5,4,'16'), N('A3',3,3,'16'),
   N('E3',4,2,'q'),
   N('C#4',2,0,'16'), N('E4',1,0,'16'),
   N('A3',3,3,'8')],                                  # 12✓

  [N('E2',6,2,'8'),
   N('C#4',2,0,'16'), N('A3',3,3,'16'),
   N('C#3',5,4,'16'), N('E3',4,2,'16'),
   N('A2',5,0,'8'),
   N('E4',1,0,'16'), N('D3',4,0,'16'),
   N('D2',6,0,'8',sl=1)],                             # 12✓

  [DY('mp'), CH('Full Raga (0-0-0-0-0-0)'),
   N('D2',6,0,'q'), N('E4',1,0,'q',c=1),
   N('F#3',3,0,'16'), N('A2',5,0,'16'),
   N('C#4',2,0,'8'),
   N('D3',4,0,'16'), N('F#3',3,0,'16'),
   N('A2',5,0,'8')],                                  # 12✓

  [N('D2',6,0,'8'),
   N('E4',1,0,'16'), N('C#4',2,0,'16'),
   N('F#3',3,0,'8'),
   N('A2',5,0,'16'), N('D3',4,0,'16'),
   N('C#4',2,0,'16'), N('C#3',5,4,'16',sl=1),
   N('D3',4,0,'8')],                                  # 12✓

  [DY('p'), CH('Jazz Shimmer (0-4-0-0-0-2)'),
   N('D2',6,0,'q'), N('F#4',1,2,'q',c=1),
   N('C#3',5,4,'16'), N('C#4',2,0,'16'),
   N('D3',4,0,'8'),
   N('F#3',3,0,'16'), N('C#3',5,4,'16'),
   N('F#4',1,2,'8')],                                 # 12✓

  [DY('pp'), CH('Dmaj9 — Full Hamsadhwani')] + FC,
]

# ╔══════════════════════════════════════════════════════════════════╗
# ║ VERSION 3: "CONTEMPORARY FLOW" — with chord annotations         ║
# ╚══════════════════════════════════════════════════════════════════╝
V3 = [
  [DY('mf'), CH('Full Raga (0-0-0-0-0-0)'),
   N('D2',6,0,'8'), N('E4',1,0,'8',c=1),
   N('C#4',2,0,'16'), N('F#3',3,0,'16'),
   N('A2',5,0,'8'),
   N('D3',4,0,'16'), N('C#4',2,0,'16'),
   N('F#3',3,0,'16'), N('E4',1,0,'16'),
   N('A2',5,0,'8')],                                  # 12✓

  [N('D2',6,0,'8'),
   N('F#3',3,0,'16',g=1), N('A3',3,3,'16',h=1),
   N('E4',1,0,'16'),
   N('A2',5,0,'8'),
   N('C#4',2,0,'16'), N('D3',4,0,'16'),
   N('E4',1,0,'8'),
   N('A2',6,7,'8',sl=1)],                             # 12✓

  [CH('Full from Pa (7-0-0-0-0-0)'),
   N('A2',6,7,'8'), N('E4',1,0,'8',c=1),
   N('F#3',3,0,'16'), N('C#4',2,0,'16'),
   N('D3',4,0,'8'),
   N('A2',5,0,'16'), N('F#3',3,0,'16'),
   N('E4',1,0,'16'), N('C#4',2,0,'16'),
   N('D3',4,0,'8')],                                  # 12✓

  [N('A2',6,7,'8'),
   N('E4',1,0,'16',g=1), N('F#4',1,2,'16',h=1),
   N('E4',1,0,'16',po=1),
   N('C#4',2,0,'8'),
   N('A2',5,0,'16'), N('D3',4,0,'16'),
   N('F#3',3,0,'8'),
   N('F#2',6,4,'8',sl=1)],                            # 12✓

  [CH('F#m Cathedral (4-0-4-3-0-0)'),
   N('F#2',6,4,'8'), N('E4',1,0,'8',c=1),
   N('A3',3,3,'16'), N('C#4',2,0,'16'),
   N('F#3',4,4,'8'),
   N('A2',5,0,'16'), N('A3',3,3,'16'),
   N('C#4',2,0,'16'), N('E4',1,0,'16'),
   N('F#3',4,4,'8')],                                 # 12✓

  [N('F#2',6,4,'8'),
   N('E4',1,0,'16'), N('C#4',2,0,'16'),
   N('A3',3,3,'16',g=1), N('F#3',3,0,'16',po=1),
   N('E3',4,2,'16'),
   N('A2',5,0,'8'),
   N('C#4',2,0,'8'),
   N('D2',6,0,'8',sl=1)],                             # 12✓

  [CH('Suspended Air (0-0-2-3-0-0)'),
   N('D2',6,0,'q'), N('E4',1,0,'q',c=1),
   N('E3',4,2,'16'), N('A3',3,3,'16'),
   N('A2',5,0,'8'),
   N('C#4',2,0,'16'), N('A3',3,3,'16'),
   N('E3',4,2,'8')],                                  # 12✓

  [N('D2',6,0,'8'),
   N('E4',1,0,'16'), N('C#4',2,0,'16'),
   N('E3',4,2,'16',g=1), N('A3',3,3,'16',h=1),
   N('E3',4,2,'16',po=1),
   N('A2',5,0,'8'),
   N('C#4',2,0,'8'),
   N('E2',6,2,'8',sl=1)],                             # 12✓

  [DY('f'), CH('E Quartal (2-0-0-3-1-0)'),
   N('E2',6,2,'8'), N('E4',1,0,'8',c=1),
   N('D4',2,1,'16'), N('A3',3,3,'16'),
   N('D3',4,0,'8'),
   N('A2',5,0,'16'), N('D4',2,1,'16'),
   N('A3',3,3,'16'), N('E4',1,0,'16'),
   N('D3',4,0,'8')],                                  # 12✓

  [N('E2',6,2,'8'),
   N('D4',2,1,'16',g=1), N('E4',2,3,'16',h=1),
   N('D4',2,1,'16',po=1),
   N('A3',3,3,'8'),
   N('A2',5,0,'8'),
   N('D3',4,0,'8'),
   N('A2',6,7,'8',sl=1)],                             # 12✓

  [CH('A Barre (7-0-7-7-0-0)'),
   N('A2',6,7,'8'), N('E4',1,0,'8',c=1),
   N('C#4',3,7,'16'), N('C#4',2,0,'16'),
   N('A3',4,7,'8'),
   N('A2',5,0,'16'), N('C#4',2,0,'16'),
   N('E4',1,0,'16'), N('C#4',3,7,'16'),
   N('A3',4,7,'8')],                                  # 12✓

  [N('A2',6,7,'8'),
   N('E4',1,0,'16'), N('C#4',2,0,'16'),
   N('A3',4,7,'16'), N('A2',5,0,'16'),
   N('C#4',3,7,'16',g=1), N('A3',3,3,'16',po=1),
   N('F#3',3,0,'16',po=1),
   N('F#2',6,4,'q',sl=1)],                            # 2+1+1+1+1+0+1+1+4=12✓

  [DY('mf'), CH('Power Drone (4-4-4-0-0-0)'),
   N('F#2',6,4,'8'), N('E4',1,0,'8',c=1),
   N('C#3',5,4,'16'), N('C#4',2,0,'16'),
   N('F#3',4,4,'8'),
   N('C#3',5,4,'16'), N('F#3',3,0,'16'),
   N('E4',1,0,'16'), N('C#4',2,0,'16'),
   N('F#3',4,4,'8')],                                 # 12✓

  [N('F#2',6,4,'8'),
   N('C#4',2,0,'16'), N('E4',1,0,'16'),
   N('F#3',3,0,'16',g=1), N('E3',4,2,'16',po=1),
   N('D3',4,0,'16',po=1),
   N('A2',5,0,'8'),
   N('D3',4,0,'16'), N('E4',1,0,'16'),
   N('D2',6,0,'8',sl=1)],                             # 12✓

  [DY('p'), CH('Full Raga (0-0-0-0-0-0)'),
   N('D2',6,0,'q'), N('E4',1,0,'q',c=1),
   N('F#3',3,0,'16'), N('C#4',2,0,'16'),
   N('A2',5,0,'8'),
   N('D3',4,0,'16'), N('E4',1,0,'16'),
   N('C#4',2,0,'8')],                                 # 12✓

  [DY('pp'), CH('Dmaj9 — Full Hamsadhwani')] + FC,
]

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
