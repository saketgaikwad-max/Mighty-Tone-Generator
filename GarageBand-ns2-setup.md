# Neither Shore v2 — GarageBand Setup Guide

Three files, each a 3–5 minute composition. Open → assign instrument → play.
The MIDI already has fine-grained CC11 expression curves, phrase-breathing
dynamics, and pitch bends embedded. GarageBand will respond to all of these.

---

## Quick start (2 minutes per file)

1. Open GarageBand
2. **File → New** → Empty Project → Add Track → Software Instrument
3. **File → Import** (`⇧⌘I`) → select the `.mid` file
4. GarageBand will ask to create tracks from MIDI — click **OK** / **Use Existing**
5. For each track: open the **Library** (`Y`) and assign the instrument (see below)
6. Set **tempo** in the LCD (click the number) — **do not let GarageBand guess it**
7. Press **Space** to play

> **Important:** Do NOT transpose. The MIDI is already in concert pitch (capo 4 baked in).

---

## ns2-hearth.mid — Harvey Reid campanella style
**Tempo: 76 BPM**

### Tracks
| MIDI track | Instrument to assign | Why |
|---|---|---|
| Campanella (Track 1) | **Fingerstyle Acoustic** | Cleanest acoustic with velocity response |

*Path:* Library → Guitar → Acoustic → **Fingerstyle Acoustic**
(If not installed, click the download arrow next to it)

### Smart Controls (press B)
- **Reverb:** turn up to ~35% — Reid's fingerstyle breathes in a large space
- **Treble:** +1 or 0 — keep it natural, not bright
- **Bass:** 0 or slight cut at 200Hz if it sounds boomy

### Space Designer (optional but recommended)
- Click the reverb slot → Space Designer
- Preset: **Large Hall** or **Cathedral Hall**
- Wet: 20–25%
- Pre-delay: 18ms

### Automation (optional)
The CC11 expression curves are already in the MIDI. To see them in GarageBand:
- Right-click the track header → **Show Automation** (`A`)
- The expression curve will appear as a green line — it's already drawn

### What to listen for
| Timestamp | Event |
|---|---|
| 0:00 | Theme — open C#sus9 drone, campanella motor starts |
| 0:50 | Walking Bass — bass line moves every bar under the same melody |
| 1:41 | The Hang — sus4 tension, the F#4 "wants" to resolve |
| 2:06 | **The Sun** — pitch bend brings in the major 3rd, same motor |
| 2:56 | Afterimage — major 3rd holds 2 bars then retreats |
| 3:22 | Undertow — A bass (b6) makes the floor dark without changing melody |
| 3:47 | **Depth** — minor 3rd arrives, motor same, only the mood note changed |
| 4:37 | Neither Shore — motor stills, ends on root + 5th open |

---

## ns2-wire.mid — John Mayer "Stop This Train" style
**Tempo: 92 BPM**

### Tracks
| MIDI track | Instrument | Notes |
|---|---|---|
| Train (Track 1) | **Fingerstyle Acoustic** | Guitar melody + Travis picking |
| Slap (Track 2) | **Brushes Kit** or **Live Trap Kit** | Rim shots on the train "chk" |

*Guitar path:* Library → Guitar → Acoustic → **Fingerstyle Acoustic**

*Drum path:* Library → Drums → **Brushes** (for warmth) or **Live Trap Kit** (more snap)
- The percussion track uses MIDI note 37 (rimshot). Both kits will trigger it correctly.
- **Set the drum track volume to -8 dB** relative to guitar. The rim is a texture, not a feature.

### Smart Controls — Guitar Track
- **Reverb:** 12% — shorter than Hearth (Mayer's guitar is in a room, not a hall)
- **Treble:** +1 — slight bite
- **Compressor:** turn on the built-in compressor
  - Preset: **Guitar Squeeze** if available, or set manually:
    Threshold -14 dB, Ratio 3:1, Attack 12ms, Release 80ms
  - Reason: Travis picking benefits from compression to even out thumb vs. finger dynamics

### What to listen for
| Timestamp | Event |
|---|---|
| 0:00 | Train In — bass + minimal treble, groove establishes |
| 0:10 | Verse 1 — full Travis, treble melody on 9th/5th/b7 |
| 0:52 | Chorus 1 — major 3rd enters treble, approach bend at the start |
| 1:13 | Verse 2 — same groove, slightly more confident |
| **1:54** | **HITCH** — **the train stops.** Single C# bass rings. CC11 swells. |
| 2:00 | The Sun — big approach bend, melody soars on major 3rd |
| 2:41 | Verse 3 — bittersweet return to ambiguity |
| 3:02 | Undertow — F# bass then A bass (floor destabilizes) |
| 3:23 | Depth — minor 3rd in treble melody, same train engine |
| 4:05 | Outro — slap disappears, then melody thins, ends |

---

## ns2-pocket.mid — D'Angelo / Nile Rogers soul style
**Tempo: 98 BPM**

### Tracks
| MIDI track | Instrument | Notes |
|---|---|---|
| Grid (Track 1) | **Fingerstyle Acoustic** | Guitar stabs + ghost notes |
| Ghost (Track 2) | **Brushes Kit** | Rim shots (very quiet texture) |

*Drum track volume:* **-12 dB** relative to guitar. Ghost rim shots should barely register.

### Smart Controls — Guitar Track
- **Reverb:** 6–8% — funk is dry. Short room, not a hall.
- **Treble:** +2 — funk stabs need definition
- **Bass:** slight cut at 180Hz to keep it tight (not boomy)
- **Compressor:**
  - Threshold -10 dB, Ratio 4:1, Attack 3ms, Release 45ms
  - This is more aggressive compression — it makes the stabs punch consistently
  - Funk guitar lives inside a compressor

### The groove feel changes between sections
The MIDI has three distinct swing amounts embedded:
- **Ambiguous vamps** (Groove In, Vamp A, Vamp A+): 8th-note swing ~0.38 — the pocket breathes
- **The Sun**: straight 16ths — assertive, confident
- **Depth**: heavier swing ~0.55 — the pocket leans back, heavier

These are baked into the note timings. GarageBand will play them as-is.

### What to listen for
| Timestamp | Event |
|---|---|
| 0:00 | Groove In — skeleton only, feel locks in |
| 0:19 | Vamp A — full pocket, syncopated stabs at 0, 2.5, 3.5 |
| 0:58 | Break — grid stays but only beat-1 stabs |
| 1:08 | Vamp A+ — shifted accent pattern, building |
| **1:47** | **Door** — long crescendo swell, floor disappears, bend into major |
| 1:52 | **The Sun** — straight feel, major 3rd, stabs go on-the-beat |
| 2:31 | Return — swing comes back, ambiguous |
| 2:51 | Depth — heavy swing, minor 3rd, A bass on bar 4 |
| 3:30 | Neither — stabs thin, fade |

---

## Mixing all three together (if you want a comparison)

1. Open all three as separate GarageBand projects
2. Keep them at the same relative volumes
3. The three versions are NOT meant to be layered — they are three independent interpretations of the same composition idea

## Notes on the expression automation

The MIDI contains:
- **200+ CC11 events per file** — fine-grained expression curves that breathe with phrases
- **Pitch bends** — approach bends at every major/minor reveal, subtle sags at dark sections
- **Velocity shaping** — melody notes are slightly louder than inner voices

GarageBand's Fingerstyle Acoustic responds to all of these. The CC11 curve especially
is the biggest single factor in making MIDI sound human — phrases swell and taper the
way a real player's dynamics naturally do.

If the tracks still sound mechanical to you, try:
1. Enabling **Flex Time** on the guitar track and nudging a few note positions slightly
2. Adding a second layer of CC11 automation by drawing in GarageBand's automation editor
3. Recording your own guitar on top of the MIDI as a reference performance
