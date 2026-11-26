# AI Tone Generation — Architecture (Session 8)

This document records the architecture decisions made in Session 8 and provides
actionable guidance for all future agents working on the AI tone-generation feature.

**Related docs:**
- `TONE3000-API.md` — API client reference (search, makes, tags endpoints)
- `SPACE-PLATFORM-REFERENCE.md` — Authoritative firmware protocol (CC map, preset bytes)
- `EXECUTION-PLAN.md` — Overall task list; AI tone generation is task T10

---

## Architecture Decisions

### Model: Cloud LLM via owned proxy

- **Model:** Gemini Flash with Search grounding (best cost/quality balance for reference research).
- **Proxy:** A thin Cloudflare Worker we own. It holds the Google API key, enforces per-user rate
  limits, and writes anonymous usage logs (no PII). The key **never** ships inside the app binary.
- **Fallback when offline:** Deterministic rule engine ported from `knowledge/engine/`. Same
  `ToneSpec` output shape; no network required.

### Two-step pipeline (Research → Planning)

Every user prompt flows through two sequential LLM calls, each with its own cache:

```
User prompt
  │
  ▼
[Step 1] Research call — search-grounded Gemini Flash
  Input : raw prompt text
  Output: GearBrief {
    signalPath    : electricAmp | acousticMic | acousticDi
    instrument    : guitar | bass | acoustic | ...
    amp           : string (canonical amp name, may be null for acoustic)
    effects       : string[]  (plain English list)
    character     : string    (adjective list: "compressed clean", "vintage crunch", …)
    confidence    : 0.0–1.0
    citations     : string[]  (search result URLs used)
  }
  │
  ▼
[Step 2] Planning call — Gemini Flash with function calling
  Input : GearBrief + capability manifest (see below)
  Output: ToneSpec (structured; fed directly to ToneCompiler)
```

**Caching:** Both GearBrief and ToneSpec are cached keyed on the SHA-256 of the
canonicalised prompt text. Cache is per-user, stored in the app's local DB.

### Safety boundary: LLM proposes, Dart compiles

The LLM never writes directly to the amp. The pipeline is:

```
LLM.planTone(GearBrief) → ToneSpec (proposal)
ToneCompiler.compile(ToneSpec) → List<MidiMessage>  ← ONLY code that emits CC/SysEx
AmpSession.applyBatch(messages) → ack
```

`ToneCompiler` is a pure Dart class with deterministic validation rules. It
rejects any out-of-range or forbidden values (see [ToneSpec Compiler Rules](#tonespec-compiler-rules-dart))
before emitting a single MIDI byte. The LLM can never circumvent these rules.

### Signal path classification — classify FIRST

The LLM must determine signal path in the **Research step**, before searching for
amp captures. Wrong signal path → wrong amp family → wasted API calls.

| Classification   | Meaning                                      | Amp capture needed? |
|------------------|----------------------------------------------|---------------------|
| `electricAmp`    | Electric guitar through an amp               | Yes                 |
| `acousticMic`    | Acoustic guitar recorded with a microphone   | **No** — use acoustic body IR + mic-sim cab |
| `acousticDi`     | Acoustic guitar direct-in (piezo/active)     | **No** — EQ + acoustic body IR only |

**Example:** "Stop This Train" (John Mayer) → `acousticMic`. No NAM capture.
Never search TONE3000 for an amp on an acoustic song.

---

## Capability Manifest

The Planning call receives a machine-readable manifest of everything the amp can
do. This is the LLM's "menu". Agents maintaining the manifest must keep it in sync
with the actual device capabilities (see `SPACE-PLATFORM-REFERENCE.md`).

### Stock effects (all work on V5 firmware)

| Block     | Count | Notes                                                    |
|-----------|-------|----------------------------------------------------------|
| Compressor | 3    |                                                          |
| Drive      | 13   |                                                          |
| Modulation | 13   | Includes chorus, flanger, phaser, tremolo, auto-wah      |
| Delay      | 5    |                                                          |
| Reverb     | 6    | Index 0=Room, 1=Hall, 2=Arena, 3=Plate, 4=Spring, 5=Shimmer |
| EQ         | 3 types | 6-band graphic (CC 31–36), 10-band graphic (CC 31–40), Hi/Lo cut |
| Noise Gate | 1    |                                                          |

### Cab IRs

34 cab IRs shipped on-device, including acoustic body IRs:
- `G-HBIRD` — Gibson Hummingbird acoustic body
- `G-J15`   — Gibson J-45 acoustic body
- `M-D45`   — Martin D-45 acoustic body

The acoustic IRs enable `acousticMic` and `acousticDi` signal paths without
downloading anything from TONE3000.

### FX A/B modes

7 modes. With firmware Plan A (r22 or later), `Tremolo`, `Phaser`, and `AutoWah`
are available in any of 9 chain slots via the FX-A and FX-B blocks.

### NAM slots

7 NAM capture slots on the device (indices 0–6), each holds one A2-Lite model.

### CPU budget

The CPU budget is reported in **ticks**, read from NP page 8. The Planning call
receives the current CPU headroom as part of the manifest. The ToneCompiler
rejects plans estimated over 135 ticks; it rolls back and signals an error if the
measured CPU after apply exceeds 140 ticks.

---

## Handling Missing Pieces

### Missing effect

If the requested effect has no exact match in the stock catalog:

1. Look up the **nearest-neighbour substitution table** (maintained in `knowledge/engine/substitutions.json`).
2. Use the closest available effect.
3. Surface to the user: a grey chip reading `"Not on your amp → using <X>"`.
4. Log the unmet demand to the **demand log** (see [Getting Smarter](#getting-smarter)).

**Never** tell the user the effect is simply unavailable without offering a substitute.

### Missing NAM capture

If the target amp has no matching capture in the user's library:

1. Resolve amp lineage: e.g. Dumble ODS → "D-style" family → Two-Rock as the
   closest widely-captured equivalent.
2. Search TONE3000: resolve make slug via `/makes?query=`, then search with
   `makes=`, `gears=amp_amp-cab`, `architecture=2`, `sort=downloads-all-time`.
3. Apply the [TONE3000 Capture Workflow](#tone3000-capture-workflow) to find the
   best available capture.
4. Surface to the user: `"Using <capture name> (closest to <requested amp>)"`.

**Never** trigger a firmware update automatically to handle a missing effect.

---

## TONE3000 Capture Workflow

This is the standard 5-step workflow for finding, downloading, and staging a NAM
capture as part of an AI-generated tone. All five steps must succeed before the
user is asked to confirm.

### Step 1 — Resolve make name

```
GET /api/v1/makes?query=<partial name>
```

Convert the amp-family name the LLM found (e.g. `"dumble"`, `"marshall"`) to the
canonical TONE3000 make slug. Use `Tone3000Client.makeSearch(query)`. If multiple
makes match, pick the one with the highest lexical similarity to the original name.

### Step 2 — Search

```
GET /api/v1/tones/search?makes=<slug>&gears=amp_amp-cab&architecture=2&sort=downloads-all-time&page=1
```

Use `Tone3000Client.searchTones(makes: slug, gears: 'amp_amp-cab')`. Check whether
the tone's ID is already in `NamLibraryState.compatibleIds` to skip re-validation.

### Step 3 — Phone-side compatibility filter

Before queueing a download, verify the capture will be accepted by the amp:
- `architecture_version == "2"` (server already filters by `architecture=2`, but always check locally)
- After download: weight count == **1871 exactly** (strict §4.1 binary slot check)
- Binary slot CRC32 must match (computed by `crc32` in `tone3000_catalog.dart`)

`Tone3000Client.downloadCapture()` performs all three checks automatically.
Downloads failing the weight check throw `ToneApiException`; the AI workflow must
handle this and try the next candidate.

### Step 4 — Audition (RAM-only)

```
1. Download bytes → validate (Step 3 checks run inside downloadCapture())
2. NL (NAM Listen): send NL SysEx to arm the upload listener
3. NU (NAM Upload): stream the 8192-byte slot via BLE
4. NA 01: re-arm the NAM listener after upload (required — NL disarms after one shot)
5. Auto-level: measure output level and suggest a Level knob adjustment
```

**RAM-only:** The capture occupies the amp's RAM slot only until the user confirms.
Do not write NS op2 (save) automatically.

### Step 5 — Save on user confirmation

```
NS op2  (NUX Save, operation 2)
```

This is the only correct save command on V5. After save:
- The app retains the slot bytes for fast preview playback.
- Never read the model back from the amp to confirm save — this is unnecessary
  and wastes BLE bandwidth. Trust the NS op2 ack.

---

## ToneSpec Compiler Rules (Dart)

`ToneCompiler` is the sole gatekeeper between the LLM's plan and the amp.
Implement every rule as a hard assertion that throws `ToneCompilerException`
(not a warning) so invalid plans can never reach the BLE layer.

### Valid-effect limits

| Effect type | Max index |
|-------------|-----------|
| Drive       | 13        |
| Modulation  | 13        |
| Delay       | 5         |
| Cab IR      | 34        |

### NAM control ranges (enforced before every CC 23–28 write)

| CC  | Parameter | Max |
|-----|-----------|-----|
| 23  | Gain      | 96  |
| 24  | Bass      | 24  |
| 25  | Mid       | 24  |
| 26  | Treble    | 24  |
| 27  | Mix       | 100 |
| 28  | Out       | 96  |

Values outside these ranges cause all 6 NAM controls to silently revert to
defaults on the amp. Never emit an out-of-range value.

### Forbidden operations — NEVER emit

| What                        | Why                                             |
|-----------------------------|-------------------------------------------------|
| `CC 29` / `CC 30`           | Corrupts the NAM marker byte on older firmware  |
| `0x0D` with ≠ 9 chain IDs  | Shifts chain order; amp falls back to stock     |
| `0x0B B` SysEx              | Clears the NAM marker on V5                     |
| `0x75 30 slot`              | EEPROM-only save; V5 ignores it on recall        |

### Batching

Batch all CC changes from one ToneSpec into a single amp-mute transaction:
1. Mute amp (CC 83 value 0 or equivalent)
2. Write all CC values
3. Unmute amp

This avoids audible glitches from partial-state writes and reduces BLE traffic.

### CPU gate

```
if (spec.estimatedTicks > 135) throw ToneCompilerException('CPU budget exceeded');
```

After applying, read NP page 8 to get actual CPU. If measured ticks > 140:
1. Roll back to the previous preset
2. Surface error: `"Tone is too CPU-intensive for your amp"`
3. Retry with a simplified plan (fewer simultaneous effects)

---

## Getting Smarter

### Per-user taste offsets

Track the **diff** between what the AI generated and what the user saved. After
several sessions, weight future plans toward the user's consistent preferences
(e.g. they always raise reverb mix, lower gain by 5).

Stored locally per user; never sent to the server without explicit opt-in.

### Recipe store (opt-in, server-side)

When the user opts in, upload confirmed tone generations as "recipes":

```json
{
  "song":        "Sultans of Swing",
  "artist":      "Dire Straits",
  "gearBrief":   { ... },
  "toneSpec":    { ... },
  "captureIds":  ["tone3000:1234"],
  "rigKind":     "electricAmp",
  "rating":      5
}
```

Recipes feed future planning calls as few-shot examples (most-similar first by
embedding distance). Never upload without user consent.

### Demand log

Every time the AI substitutes an effect or capture, log the unmet demand:

```json
{ "type": "effect",   "requested": "rotary speaker",  "used": "phaser",        "ts": "..." }
{ "type": "capture",  "requested": "Fender Twin",      "used": "tone3000:5678", "ts": "..." }
```

This log is the **firmware roadmap input**. High-demand effects are candidates
for the primitive-graph effects engine (see [North Star](#north-star-effects-architecture)).
Review it before each firmware sprint.

### Eval suite

40 well-known tones maintained in CI (`tests/eval/ai_tones.yaml`). Each entry
specifies: prompt, expected signal path, expected amp family, expected effects,
and parameter bands. The eval suite runs on every PR that touches the AI pipeline.
Target: ≥90% tones match expected signal path and amp family.

---

## What to Build in Order

The following is the recommended build sequence for the AI feature. Do not skip
steps or reorder them — later steps depend on earlier ones being wired to real hardware.

| Step | Task                                                             | Gate                        |
|------|------------------------------------------------------------------|-----------------------------|
| 1    | Flash r22 + install app + run BLE hardware tests (U1/U2)         | Real amp responding to BLE  |
| 2    | Fix TONE3000 search (real `/tones/search` endpoint) ← **done**  | Catalog loads from server   |
| 3    | Capability manifest + ToneSpec compiler in Dart                  | Compiler rejects bad plans  |
| 4    | Calibrate stock knobs in emulator (reverb decay, comp threshold → real units) | Unit table complete |
| 5    | Measure per-block CPU cost on hardware (NP page 8)               | Tick costs table complete   |
| 6    | AI V1: research + planning pipeline, plan card UI, audition flow, refine chips, Keep-to-slot | End-to-end AI tone |
| 7    | Raise cab IR limit to 54 (small firmware change → acoustic body IR downloads from TONE3000) | IR slot works |
| 8    | Only after demand log shows real gaps: primitive-graph effects engine | Demand data exists |

---

## North Star Effects Architecture

The long-term goal for custom effects is **not** a bytecode VM. A VM would be too
slow per-sample and too risky (untrusted code in the DSP hot path). Instead, build
a **primitive-graph effects** system:

### How it works

1. **Compile native DSP primitives into firmware once**, covering the common
   building blocks: biquad filter, delay line, allpass, LFO, envelope follower,
   waveshaper, stereo mixer.
2. A downloadable "effect" is a **small data graph** of those primitives — typically
   100–500 bytes. No executable code is downloaded; only wiring data.
3. The firmware's graph executor processes the effect **per audio frame** (8 samples),
   not per sample — overhead is proportional to graph depth, not sample rate.
   This runs at near-native speed.
4. **Delay memory** comes from idle stock arenas or the confirmed 16 MB SDRAM.
   No recompilation needed to add a long delay line.
5. **No BANKCODE pressure** — data graphs live in a separate flash region, leaving
   the existing code layout intact.

### Content model

Effects are curated data graphs stored in a server-side effects store. The AI picks
from this store during the Planning step. Only verified graphs ship. The demand log
(Section above) feeds the curation queue.

### Why not a bytecode VM

| VM approach           | Primitive-graph approach      |
|-----------------------|-------------------------------|
| Arbitrary code runs at sample rate | Known primitives, run at frame rate |
| Security risk (untrusted bytecode) | No executable download; data only |
| Hard to bound CPU cost | CPU cost = Σ(primitive tick costs) = deterministic |
| Requires JIT or interpreter overhead | Direct C++ function calls, inlined |

The primitive-graph approach gives 90% of the flexibility of a VM at a fraction of
the complexity and risk.
