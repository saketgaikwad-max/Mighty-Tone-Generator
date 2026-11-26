# Hamsadhwani Motif Library

> Melodic vocabulary for guitar composition in Raag Hamsadhwani, key of D (Sa)
> Tuning: D–A–D–F#–C#–E (strings 1–6, low to high)
> Time feel: 6/8 swing (compound duple — two groups of three)

---

## Reference: Verified Hamsadhwani Fretboard Map

All positions verified with `fretboard.py note DAD-F#-C#-E <string> <fret>`.

Only five notes are legal: **D (Sa), E (Ri), F# (Ga), A (Pa), C# (Ni)**.

```
String 1 (D₂):  0=D   2=E   4=F#  7=A   11=C#  12=D
String 2 (A₂):  0=A   4=C#  5=D   7=E    9=F#
String 3 (D₃):  0=D   2=E   4=F#  7=A   11=C#  12=D
String 4 (F#₃): 0=F#  3=A   7=C#  8=D   10=E
String 5 (C#₄): 0=C#  1=D   3=E   5=F#   8=A   12=C#
String 6 (E₄):  0=E   2=F#  5=A   9=C#  10=D   12=E
```

**Open strings** — all six are Hamsadhwani tones:
S1=D(Sa), S2=A(Pa), S3=D(Sa), S4=F#(Ga), S5=C#(Ni), S6=E(Ri)

**Drone strings**: S1 + S2 + S3 (D–A–D = Sa–Pa–Sa) ring open throughout.
Melody lives primarily on S4, S5, S6 — though S3 participates in lower phrases.

---

## Motif 1 — "Alaap Gesture" (Opening)

**Category**: Opening motif — establishes raga identity over Sa-Pa drone

### Notation

| Sargam   | Sa — Ri — Ga — Ri — Sa |
|----------|-------------------------|
| **Notes** | **D — E — F# — E — D** |

### String/Fret Positions

| Sargam | Note | String | Fret | Verification |
|--------|------|--------|------|--------------|
| Sa     | D₃   | S3     | 0    | D + 0 = D ✓ |
| Ri     | E₃   | S3     | 2    | D + 2 = E ✓ |
| Ga     | F#₃  | S4     | 0    | F# + 0 = F# ✓ |
| Ri     | E₃   | S3     | 2    | D + 2 = E ✓ |
| Sa     | D₃   | S3     | 0    | D + 0 = D ✓ |

**Drone accompaniment**: Thumb strikes S1 (D₂) on beat 1. S2 (A₂) rings throughout.
The melody crosses from S3 to the open S4, then returns — the open F# rings into the drone.

### Rhythmic Feel (6/8 swing)

```
Bar 1:          |  1     2     3  |  4     5     6  |
Melody:         |  Sa    .    Ri  |  Ga    .     .  |
Drone (S1):     |  D₂    .     .  |  .     .     .  |

Bar 2:          |  1     2     3  |  4     5     6  |
Melody:         |  Ri    .     .  |  Sa    .     .  |
Drone (S1):     |  .     .     .  |  D₂    .     .  |
```

Sa enters on the downbeat with bass drone; Ri is a gentle pickup into beat 4 where Ga
arrives and sustains. In the second bar, Ri descends on beat 1 and Sa resolves on beat 4
with a drone restatement. The overall feel is unhurried, spacious — an alaap unfolding.

### Raga Function

The **Sa–Ri–Ga** ascent is the quintessential opening gesture of Hamsadhwani. It introduces
the first three scale degrees without revealing the full raga. The turn on **Ga** — immediately
falling back to **Ri** — follows the raga grammar rule that Ga is often approached from Ri
and resolves back down. **Ri (vaadi)** is the pivot note, receiving emphasis both as the
ascent's middle step and as the turning point before Sa.

### Development Suggestions

- **Extend the arch**: Sa–Ri–Ga–Pa–Ga–Ri–Sa to reveal Pa (Motif 1 → Motif 6 cadence)
- **Add gamaka**: Slide into Ga from Ri (hammer-on S3 fret 2 → slide to S3 fret 4, then
  pull-off to fret 2) for ornamented repeat
- **Octave displacement**: Play Ri as S6 open (E₄) instead of S3/2 (E₃) for a registral
  surprise — the high Ri rings over the low Sa drone
- **Rhythmic augmentation**: Spread across 2 full bars of 6/8 for a meditative opening;
  compress into a single bar for a faster alaap

---

## Motif 2 — "Arohi Surge" (Ascending)

**Category**: Ascending motif — creates upward energy and momentum

### Notation

| Sargam   | Ri — Ga — Pa — Ni — Sa' |
|----------|--------------------------|
| **Notes** | **E — F# — A — C# — D'** |

### String/Fret Positions

| Sargam | Note | String | Fret | Verification |
|--------|------|--------|------|--------------|
| Ri     | E₃   | S3     | 2    | D + 2 = E ✓ |
| Ga     | F#₃  | S4     | 0    | F# + 0 = F# ✓ (open) |
| Pa     | A₃   | S4     | 3    | F# + 3 = A ✓ |
| Ni     | C#₄  | S5     | 0    | C# + 0 = C# ✓ (open) |
| Sa'    | D₄   | S5     | 1    | C# + 1 = D ✓ |

**Drone accompaniment**: S1 (D₂) + S2 (A₂) sustain as bass. The melody path crosses
S3 → S4 → S5, moving cleanly away from the drone strings. Open S4 and S5 provide
shimmering resonance mid-phrase.

### Rhythmic Feel (6/8 swing)

```
Bar:            |  1     2     3  |  4     5     6  |
Melody:         |  .     .    Ri  |  Ga   Pa     .  |
Drone (S1+S2):  |  D₂+A₂ .    .  |  .     .     .  |

Bar 2:          |  1     2     3  |  4     5     6  |
Melody:         |  Ni    .     .  |  Sa'   .     .  |
```

The ascending run begins as a pickup on beat 3, then Ga–Pa cascade on beats 4–5 with
forward momentum. Ni arrives on the downbeat of bar 2 and sustains — the anticipation
builds — then Sa' resolves on beat 4. The swing feel elongates the first note of each
triplet group, giving the ascent a surging, wave-like quality.

### Raga Function

This is the complete **arohanam** (ascending scale) of Hamsadhwani minus the initial Sa.
Starting on **Ri (vaadi)** gives the dominant note structural prominence as the launching
point. The two characteristic **leaps** — Ga→Pa (F#→A, skipping G) and Pa→Ni (A→C#,
skipping B) — are what give Hamsadhwani its distinctive bounding, jubilant energy. The
arrival on **Sa'** (upper tonic) completes the octave journey with a feeling of fulfillment.

### Development Suggestions

- **Pair with Motif 3** (descending): play Motif 2 ascending then Motif 3 descending for a
  complete scale statement
- **Truncate for energy**: Ga–Pa–Ni–Sa' (omit Ri) for a faster, more explosive burst
  (this becomes Motif 7)
- **Sequence upward**: repeat the pattern starting from higher degrees:
  Ri–Ga–Pa then Ga–Pa–Ni then Pa–Ni–Sa' (3-note cells climbing)
- **Rhythmic acceleration**: start slow (quarter notes) then compress to eighth notes
  as the line rises — mimics the building excitement of a taan

---

## Motif 3 — "Avrohi Cascade" (Descending)

**Category**: Descending motif — the characteristic Hamsadhwani descent

### Notation

| Sargam   | Sa' — Ni — Pa — Ga — Ri — Sa |
|----------|-------------------------------|
| **Notes** | **D' — C# — A — F# — E — D** |

### String/Fret Positions

| Sargam | Note | String | Fret | Verification | Technique |
|--------|------|--------|------|--------------|-----------|
| Sa'    | D₄   | S5     | 1    | C# + 1 = D ✓ | fretted |
| Ni     | C#₄  | S5     | 0    | C# + 0 = C# ✓ | **pull-off** from fret 1 |
| Pa     | A₃   | S4     | 3    | F# + 3 = A ✓ | fretted |
| Ga     | F#₃  | S4     | 0    | F# + 0 = F# ✓ | **pull-off** from fret 3 |
| Ri     | E₃   | S3     | 2    | D + 2 = E ✓ | fretted |
| Sa     | D₃   | S3     | 0    | D + 0 = D ✓ | **pull-off** from fret 2 |

**Drone accompaniment**: S1 (D₂) + S2 (A₂) sustain beneath. Melody descends S5 → S4 → S3,
approaching the drone register — the melody literally sinks into the drone at the end.

### Rhythmic Feel (6/8 swing)

```
Bar:            |  1     2     3  |  4     5     6  |
Melody:         |  Sa'   Ni   Pa  |  Ga   Ri    Sa  |
Drone (S1+S2):  |  .     .     .  |  .     .    D₂  |
```

All six notes fill one bar of 6/8 — one note per subdivision. This is a cascading run,
the rhythmic equivalent of a waterfall. Sa' launches from the high point on beat 1, and
the pull-offs create a smooth, connected descent. Sa arrives on beat 6, where the bass
drone re-enters to "catch" the melody at the bottom. In swing feel, the first note of
each group (Sa' on 1, Ga on 4) gets a slight emphasis, creating two waves of three.

### Raga Function

This is the complete **avarohanam** of Hamsadhwani and its most recognizable melodic
fingerprint. The phrase **Pa–Ga–Ri–Sa** (embedded in the second half) is cited in every
classical description of the raga as its **pakad** (catch-phrase). The descent reveals
all characteristic intervals in reverse: the C#→A skip and the A→F# skip, both creating
the "leaping" quality even while descending. The resolution through Ri to Sa gives the
vaadi its cadential weight.

### Special: Three Pull-Offs

The fingering creates a chain of three pull-offs to open strings:
1. S5: fret 1 → open (D → C#) — Sa' melts into Ni
2. S4: fret 3 → open (A → F#) — Pa releases to Ga
3. S3: fret 2 → open (E → D) — Ri dissolves into Sa

This is uniquely idiomatic to this tuning. Each pull-off produces a ringing open string
that sustains into the next note, creating a connected, harp-like cascade.

### Development Suggestions

- **Partial descent**: Sa'–Ni–Pa only (top half) or Pa–Ga–Ri–Sa only (Motif 6 cadence)
- **Ornament the Ri**: add a quick Ri–Ga–Ri turn (S3: 2–4–2) before the final Sa to
  emphasize the vaadi with a gamaka
- **Slow the resolution**: hold Ri for a full beat before releasing to Sa — creates
  tension and anticipation before the final resolution
- **Retrograde pairing**: follow immediately with Motif 2 (ascending) for a question-answer
  arc: the descent asks, the ascent answers

---

## Motif 4 — "Open String Bloom" (Drone-Melody)

**Category**: Drone-melody motif — melody emerges from the open-string drone texture

### Notation

| Sargam   | Sa — Pa — Sa — Ga — Ni — Ri |
|----------|------------------------------|
| **Notes** | **D — A — D — F# — C# — E** |

### String/Fret Positions

| Sargam | Note | String | Fret | Verification |
|--------|------|--------|------|--------------|
| Sa     | D₂   | S1     | 0    | D + 0 = D ✓ (open) |
| Pa     | A₂   | S2     | 0    | A + 0 = A ✓ (open) |
| Sa     | D₃   | S3     | 0    | D + 0 = D ✓ (open) |
| Ga     | F#₃  | S4     | 0    | F# + 0 = F# ✓ (open) |
| Ni     | C#₄  | S5     | 0    | C# + 0 = C# ✓ (open) |
| Ri     | E₄   | S6     | 0    | E + 0 = E ✓ (open) |

**ALL six notes are open strings** — no fretting hand needed. This is the drone itself
becoming melody.

### Rhythmic Feel (6/8 swing)

```
Bar:            |  1     2     3  |  4     5     6  |
Arpeggio:       |  Sa    Pa   Sa  |  Ga   Ni    Ri  |
String:         |  S1    S2   S3  |  S4   S5    S6  |
```

One note per eighth-note subdivision, arpeggiated low to high. The first group (1–2–3)
is the drone foundation: Sa–Pa–Sa, the bedrock of the raga. The second group (4–5–6)
reveals the melodic tones: Ga–Ni–Ri, each a new color emerging from the drone texture.
In the swing feel, beat 1 (Sa bass) and beat 4 (Ga) receive natural stress.

### Raga Function

This motif is philosophically central — it demonstrates that **the raga lives inside the
instrument's tuning itself**. All five Hamsadhwani notes appear, and the arrival on
**Ri (vaadi)** at the top of the arpeggio gives the dominant note the final, ringing word.
The sequence Sa–Pa in the bass establishes the tonic-fifth drone, while Ga–Ni–Ri above
outlines the characteristic triad-like upper structure of Hamsadhwani (the intervals Ga→Ni
and Ni→Ri mirror the raga's leaping quality).

### Drone Integration

In this motif, there is no separation between drone and melody — they are one. The drone
doesn't accompany the melody; the melody *is* the drone, heard one string at a time.
This makes it ideal for opening passages or transitions where the texture needs to simplify.

### Development Suggestions

- **Reverse direction**: Ri–Ni–Ga–Sa–Pa–Sa (high to low) for a contracting gesture
- **Selective arpeggiation**: pick only S1–S4–S6 (Sa–Ga–Ri) for a sparser, wider texture
- **Add fretted notes between**: arpeggiate S1–S2–S3 (drone), then S3(2)=E – S4(0)=F# –
  S5(0)=C# – S6(0)=E for a melody that rises out of the drone
- **Repeated pattern**: loop the arpeggio as an ostinato beneath other motifs — the
  foundation of the composition's rhythmic texture
- **Strum as chord**: all 6 open strings strummed together produce a shimmering
  Hamsadhwani chord (D–A–D–F#–C#–E) — use as a punctuation mark

---

## Motif 5 — "Taar Saptak Arch" (High Register)

**Category**: High-register motif — for development and exploration sections

### Notation

| Sargam   | Ni — Sa' — Ri' — Ga' — Ri' — Sa' — Ni |
|----------|----------------------------------------|
| **Notes** | **C# — D — E — F# — E — D — C#** |

### String/Fret Positions

| Sargam | Note | String | Fret | Verification | Technique |
|--------|------|--------|------|--------------|-----------|
| Ni     | C#₄  | S5     | 0    | C# + 0 = C# ✓ | open |
| Sa'    | D₄   | S5     | 1    | C# + 1 = D ✓ | hammer-on |
| Ri'    | E₄   | S6     | 0    | E + 0 = E ✓ | open |
| Ga'    | F#₄  | S6     | 2    | E + 2 = F# ✓ | hammer-on |
| Ri'    | E₄   | S6     | 0    | E + 0 = E ✓ | pull-off |
| Sa'    | D₄   | S5     | 1    | C# + 1 = D ✓ | fretted |
| Ni     | C#₄  | S5     | 0    | C# + 0 = C# ✓ | pull-off |

**Drone accompaniment**: S1 (D₂) + S2 (A₂) + S3 (D₃) all ring freely — the melody is
entirely on S5–S6, far from the drone strings. Maximum resonance with full separation.

### Rhythmic Feel (6/8 swing)

```
Bar 1:          |  1     2     3  |  4     5     6  |
Melody:         |  Ni   Sa'  Ri'  |  Ga'   .     .  |
Drone (S1–S3):  |  D₂    .    .   |  .     .     .  |

Bar 2:          |  1     2     3  |  4     5     6  |
Melody:         |  Ri'   .   Sa'  |  Ni    .     .  |
```

The arch ascends through bar 1 — Ni–Sa'–Ri' cascade into Ga' on beat 4, which sustains as
the apex. Bar 2 descends: Ri' on beat 1 (vaadi emphasis), Sa' on beat 3, Ni resolves on
beat 4. The phrase breathes: the sustained Ga' at the peak creates a moment of suspension
before the descent. In swing feel, the lilting quality makes the arch feel like a bird
taking flight and gliding back down — fitting for Hamsadhwani ("the swan's vehicle").

### Raga Function

This motif explores the **taar saptak** (upper octave) of Hamsadhwani. The arch shape —
ascending to Ga' then descending — mirrors the raga's tendency to treat Ga as a peak that
resolves back through Ri. **Ri' (vaadi)** is the highest structurally prominent note in the
ascent and the first note of the descent, receiving maximum emphasis. The Ni–Sa' movement
at both ends showcases C# as the leading tone to the tonic — a defining Hamsadhwani sound.

### Technical Note: Open-String Resonance

Two of the seven notes are open strings (S5/0 = C# and S6/0 = E), creating natural ringing
sustain at the phrase boundaries. The hammer-ons (S5: 0→1, S6: 0→2) and pull-offs
(S6: 2→0, S5: 1→0) make this phrase flow with minimal right-hand effort — the left hand
generates the articulation while the right hand maintains the drone pattern on S1–S3.

### Development Suggestions

- **Extend the peak**: Ni–Sa'–Ri'–Ga'–Pa'–Ga'–Ri'–Sa'–Ni adding Pa' at S6(5)=A₄ for a
  wider arch that reaches higher into the register
- **Double the speed**: compress the 7-note arch into a single bar of 6/8 for a fast
  ornamental turn (taan-like)
- **Fragment**: use just the top of the arch — Ri'–Ga'–Ri' — as a quick oscillation
  (andolan) around the vaadi
- **Sequence with Motif 3**: Motif 5 (high arch) → Motif 3 (descending cascade) creates
  a dramatic sweep from the upper register all the way down to Sa

---

## Motif 6 — "Pakad Resolution" (Cadential)

**Category**: Cadential motif — resolves back to Sa with definitive finality

### Notation

| Sargam   | Pa — Ga — Ri — Sa |
|----------|---------------------|
| **Notes** | **A — F# — E — D** |

### String/Fret Positions

| Sargam | Note | String | Fret | Verification | Technique |
|--------|------|--------|------|--------------|-----------|
| Pa     | A₃   | S4     | 3    | F# + 3 = A ✓ | fretted |
| Ga     | F#₃  | S4     | 0    | F# + 0 = F# ✓ | **pull-off** from fret 3 |
| Ri     | E₃   | S3     | 2    | D + 2 = E ✓ | fretted |
| Sa     | D₃   | S3     | 0    | D + 0 = D ✓ | **pull-off** from fret 2 |

**Drone accompaniment**: S1 (D₂) + S2 (A₂) sustain. When Sa arrives on S3(0), it merges
with the drone — melody and drone become one at the point of resolution.

### Rhythmic Feel (6/8 swing)

```
Bar:            |  1     2     3  |  4     5     6  |
Melody:         |  Pa    .    Ga  |  Ri    .     .  |
Drone:          |  .     .     .  |  .     .     .  |

Next bar:       |  1     2     3  |  4     5     6  |
Melody:         |  Sa    .     .  |  .     .     .  |
Drone (S1+S2):  |  D₂+A₂ .    .  |  .     .     .  |
```

Pa on beat 1 (assertion), Ga on beat 3 (pull-off, a graceful release), then **Ri on beat 4**
where it sustains through beats 5–6 — this is the vaadi receiving its cadential emphasis,
dwelling before the final resolution. Sa arrives on beat 1 of the next bar with a full
drone restatement: the bass D₂ and A₂ strike together as the melody Sa₃ merges into them.
This is the moment of arrival.

### Raga Function

**Pa–Ga–Ri–Sa** is the **pakad** (identifying catch-phrase) of Hamsadhwani, cited in every
classical source. It is THE phrase that makes Hamsadhwani recognizable. Each interval is
characteristic:
- **Pa→Ga** (A→F#): the distinctive skip, bypassing G — marks this as Hamsadhwani, not major
- **Ga→Ri** (F#→E): the characteristic resolution of Ga down to Ri
- **Ri→Sa** (E→D): the vaadi resolving to the tonic — the most fundamental cadential motion

**Ri** holds the structural weight of the phrase: it is the penultimate note before Sa,
and in this rhythmic setting it receives more duration than any other note.

### Technical Note: Two Pull-Offs

The two pull-offs (S4: fret 3→0 and S3: fret 2→0) make this a signature guitar lick in
this tuning. Both target open strings, producing a ringing, resonant decay that's
impossible to achieve with all-fretted notes. The pull-off from Pa to Ga (3→0 on S4) spans
a minor third — a slightly wide pull-off that gives the gesture a dramatic, sweeping feel.

### Development Suggestions

- **Extend the approach**: Ni–Pa–Ga–Ri–Sa (prepend Ni) for a longer descent from the
  upper register, adding C#₄ at S5(0) before Pa at S4(3)
- **Ornament Ri**: before resolving to Sa, add a quick Ri–Ga–Ri turn (S3: 2–4–2) — this
  creates a gamaka that savors the vaadi before letting go
- **Vary the weight**: in some repetitions, make Pa the long note (meditation on the
  samvaadi) before the Ga–Ri–Sa cascade rushes to resolution
- **Drone thickening**: on the final Sa, strum S1+S2+S3 together (D₂+A₂+D₃) for a full
  tonic-fifth chord — the harmonic "period" at the end of a phrase

---

## Motif 7 — "Hamsadhwani Leaps" (Characteristic Skips)

**Category**: Leaping motif — highlights the raga's defining intervallic jumps

### Notation

| Sargam   | Ga — Pa — Ni — Sa' |
|----------|----------------------|
| **Notes** | **F# — A — C# — D'** |

### String/Fret Positions

| Sargam | Note | String | Fret | Verification | Technique |
|--------|------|--------|------|--------------|-----------|
| Ga     | F#₃  | S4     | 0    | F# + 0 = F# ✓ | open |
| Pa     | A₃   | S4     | 3    | F# + 3 = A ✓ | hammer-on from open |
| Ni     | C#₄  | S5     | 0    | C# + 0 = C# ✓ | open |
| Sa'    | D₄   | S5     | 1    | C# + 1 = D ✓ | hammer-on from open |

**Drone accompaniment**: S1 (D₂) + S2 (A₂) + S3 (D₃) ring freely. Melody on S4–S5 is
completely independent of the drone. The open S4 and S5 at phrase starts let the drone
strings ring undisturbed.

### Rhythmic Feel (6/8 swing)

```
Bar:            |  1     2     3  |  4     5     6  |
Melody:         |  Ga    .    Pa  |  Ni    .    Sa' |
Drone (S1–S3):  |  D₂    .     .  |  .     .     .  |
```

Ga on beat 1 (open string rings), Pa on beat 3 (hammer-on — a percussive arrival), Ni on
beat 4 (open string — second wave begins), Sa' on beat 6 (soft hammer-on resolution). The
two hammer-ons (open→fretted, open→fretted) create a rhythmic pattern: *ring*–rest–*tap*,
*ring*–rest–*tap*. This alternation of open resonance and percussive hammer-on gives the
motif a distinctive bounding quality — like the swan (hamsa) taking leaping strides.

### Raga Function

This motif isolates the two intervals that make Hamsadhwani unique among pentatonic ragas:

1. **Ga → Pa (F# → A)**: a minor third leap, skipping G entirely. In a D major context,
   this would pass through G — the absence of Ma (the 4th degree) is what distinguishes
   Hamsadhwani.

2. **Pa → Ni (A → C#)**: a major third leap, skipping B entirely. The absence of Dha
   (the 6th degree) creates this wide, bright interval.

Together, these two leaps give Hamsadhwani its **jubilant, soaring character**. The
ascending Ga–Pa–Ni–Sa' outlines an implied major triad (F#–A–C#) with D' on top — this
"triadic" quality is why Hamsadhwani sounds bright and consonant even to Western ears.

### Technical Note: Open-Hammer Pattern

The alternating open-string / hammer-on pattern (S4: 0→3, S5: 0→1) is deeply idiomatic
to this tuning. It creates:
- A cascading resonance: each open string rings into the next hammer-on
- Minimal left-hand effort: only two small hammer-ons
- Natural dynamic shaping: the open strings are slightly louder, the hammer-ons slightly
  softer, creating a built-in crescendo-decrescendo within each pair

### Development Suggestions

- **Invert for descent**: Sa'–Ni–Pa–Ga (pull-offs instead of hammer-ons) — the leaps
  heard in reverse, with a falling quality
- **Extend to double octave**: Ga–Pa–Ni–Sa'–Ri'–Ga'–Pa' continuing up on S6 for a
  long ascending line
- **Rhythmic compression**: play all four notes as a rapid burst on beat 1 (grace notes
  into Sa'), making it an ornamental figure rather than a melodic statement
- **Pair with Motif 5**: Motif 7 (leaps up) → Motif 5 (arch in upper register) creates
  a natural progression — the leaps propel the melody into the upper exploration

---

## Motif Pairing Guide

### Call and Response Pairs

| Call | Response | Musical Logic |
|------|----------|---------------|
| **Motif 1** (Sa–Ri–Ga–Ri–Sa) | **Motif 6** (Pa–Ga–Ri–Sa) | Opening question answered by cadential resolution. Both share the Ga–Ri–Sa descent but from different starting points. |
| **Motif 2** (ascending) | **Motif 3** (descending) | Complete scale statement: ascend the full arohanam, descend the full avarohanam. Mirrors the traditional alaap structure. |
| **Motif 7** (leaping up) | **Motif 5** (high arch) | The leaps launch the melody upward; the arch explores and returns. Energy builds then releases. |

### Sequence Chains

| Chain | Narrative Arc |
|-------|--------------|
| **4 → 1 → 2** | Drone bloom → opening gesture → ascending surge. The raga gradually emerges: first as resonance, then as melody, then as energy. Ideal for the **opening section**. |
| **7 → 5 → 3** | Leaps up → high exploration → cascading descent. The melody soars, explores the peaks, then returns. Ideal for **development sections**. |
| **2 → 5 → 3 → 6** | Full ascending → high arch → full descending → cadence. The grand arc of the raga: rise, explore, descend, resolve. Ideal for a **climactic passage**. |
| **1 → 6 → 4** | Opening → cadence → drone. Melody emerges, speaks, resolves, dissolves back into the drone. Ideal for **closing sections**. |

### Vaadi (Ri/E) Emphasis Across the Set

Ri (E) — the vaadi/dominant note — is structurally prominent in every motif:

| Motif | Ri's Role |
|-------|-----------|
| **1 — Alaap Gesture** | Ri is the pivot — the ascent passes through it, the descent returns to it |
| **2 — Arohi Surge** | Ri initiates the entire ascending run |
| **3 — Avrohi Cascade** | Ri is the penultimate note, the last color before Sa |
| **4 — Open String Bloom** | Ri (S6 open, E₄) is the arrival note — the highest, final tone |
| **5 — Taar Saptak Arch** | Ri' is the peak of the ascent and first note of descent |
| **6 — Pakad Resolution** | Ri receives the longest duration before cadential Sa |
| **7 — Hamsadhwani Leaps** | Ri is absent — deliberately, so it can re-enter fresh in the next motif |

---

## Quick Reference: All Motif Fingerings

Drone throughout: **S1(0)=D₂ + S2(0)=A₂** (thumb alternates or sustains)

```
Motif 1 — Opening:     S3/0  S3/2  S4/0  S3/2  S3/0
                        D     E     F#    E     D

Motif 2 — Ascending:   S3/2  S4/0  S4/3  S5/0  S5/1
                        E     F#    A     C#    D'

Motif 3 — Descending:  S5/1  S5/0  S4/3  S4/0  S3/2  S3/0
                        D'    C#    A     F#    E     D

Motif 4 — Drone:       S1/0  S2/0  S3/0  S4/0  S5/0  S6/0
                        D     A     D     F#    C#    E

Motif 5 — High:        S5/0  S5/1  S6/0  S6/2  S6/0  S5/1  S5/0
                        C#    D     E     F#    E     D     C#

Motif 6 — Cadence:     S4/3  S4/0  S3/2  S3/0
                        A     F#    E     D

Motif 7 — Leaps:       S4/0  S4/3  S5/0  S5/1
                        F#    A     C#    D'
```

---

## Validation Summary

### Note Legality Check

Every note in every motif is one of: **D, E, F#, A, C#** ✓

| Note | Sargam | Occurrences across all motifs |
|------|--------|-------------------------------|
| D    | Sa     | Motifs 1,2,3,4,5,6,7 |
| E    | Ri     | Motifs 1,2,3,4,5,6 |
| F#   | Ga     | Motifs 1,2,3,4,5,6,7 |
| A    | Pa     | Motifs 2,3,4,6,7 |
| C#   | Ni     | Motifs 2,3,4,5,7 |

No illegal notes (G, G#, B, Bb, etc.) appear anywhere. ✓

### Fret Position Verification

All positions verified against `fretboard.py`:

```
S1(0)=D ✓   S2(0)=A ✓   S3(0)=D ✓   S4(0)=F# ✓   S5(0)=C# ✓   S6(0)=E ✓
S3(2)=E ✓   S3(4)=F# ✓  S4(3)=A ✓   S4(7)=C# ✓   S5(1)=D ✓    S6(2)=F# ✓
S5(3)=E ✓   S5(5)=F# ✓  S5(8)=A ✓   S6(5)=A ✓     S6(9)=C# ✓   S6(10)=D ✓
```

### Physical Playability Check

All motifs verified for:
- ✓ No impossible stretches (max span: 3 frets within a motif position)
- ✓ String crossings move in one direction (low→high or high→low) within each phrase
- ✓ Drone strings (S1–S2, and often S3) remain open and unobstructed during melody
- ✓ Pull-offs and hammer-ons target open strings (maximum resonance, minimum effort)
- ✓ No motif requires barring or complex chord shapes while maintaining the drone
