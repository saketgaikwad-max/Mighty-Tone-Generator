# Space Tones — DSP Effects Library Specification (Primitive-Graph Engine)

Status: **planning spec, v1 (2026-11-23).** Research only; no code. This is the definitive catalog of the
downloadable effects for the primitive-graph engine described in `AI-TONE-GENERATION.md` §North Star.

Read with:
- `SPACE-PLATFORM-REFERENCE.md` (authoritative platform spec; wins on any conflict)
- `FIRMWARE-HANDOFF-V3.md` (memory map, arenas, SDRAM confirmation, Plan A)
- `NORTH-STAR-VISION.md` (destination; see §0.4 for where this spec departs from it)
- `AI-TONE-GENERATION.md` (consumer of this library; ToneCompiler CPU gate)

Every cost in this document is an **estimate until microbenchmarked on hardware** (see §0.2). Every firmware fact
is cited to a doc, to V5 source, or to REA output captured for this spec.

---

## 0. Ground rules this library is designed against

### 0.1 Platform facts used (with source)

| Fact | Value | Source | C |
|---|---|---|---|
| Audio block | 8 samples at 48 kHz = 166.7 µs per block | Platform ref §6; Handoff V3 "Deep audit" | H |
| Tick | 1 GPT1 tick = 1 µs (GPT1 at 24 MHz, prescaler 23+1) | `firmware/space-re-full-report.md` (GPT1 timing guard) | H |
| Fault latch | ≥ 150 ticks per block silences the amp | Platform ref §1.6.8 page 8, §3.5 step 6 | H |
| NAM A2-Lite cost | ≈ 50–60 ticks per block (emulation pinned at 50; hardware unmeasured, U12) | Platform ref §3.5, §8 U12 | M |
| Effects budget after NAM | ≈ 90–100 ticks to the latch. The ToneCompiler caps the **total** at 135 ticks (estimated) and rolls back above 140 ticks (measured). So the **planning budget for all effects is about 75–85 ticks**. | AI-TONE-GENERATION §CPU gate | H |
| CPU | NXP MIMXRT1176 Cortex-M7, rated up to 1 GHz. **Actual core clock is unverified** (platform ref §6 CPU-proxy row). At 1 GHz, 1 tick ≈ 1,000 cycles ≈ 62 cycles per channel-sample of a stereo block. | FIRMWARE-MOD-RESEARCH §2; platform ref §6 | M |
| Pre-amp signal is mono | The stock "mono-input wrapper" feeds the dispatcher one signal, and NAM processes the left input only (`model.process(left, l, 8)`, then `r = l`) | `stock_chain_firmware.cpp` lines 474–494, 610–612 | H |
| Free STATE RAM | ≈ 396 B. **Graph state cannot live here.** | Handoff V3 "Deep audit" | H |
| Idle stock arenas | RVB 256 KB @ `0x2021C000`, DLY 256 KB @ `0x2025C000`, CMP/EFX/MOD 32 KB each (OCRAM). Free only while the stock node that owns the arena is overridden or bypassed. | Handoff V3 "Arena borrowing" | M |
| SDRAM | 16 MB at `0x80000000`, confirmed (boot clears all 16 MB at `0x59ee`). Stock uses a ring at `0x80100000`. | Handoff V3 | H |
| SDRAM cache policy | MPU region `0x80000000`, 512 MB window: **Normal memory, write-back, read-allocate, no write-allocate**, full access, executable. D-cache and I-cache are enabled by the same routine. | **REA, this spec:** stock payload `FUN_00008310` (contains `0x83d0`), literal pool `0x8528` = `0x80000011` (RBAR region 1), `0x852c` = `0x03030039` (RASR: AP=011, TEX=0, C=1, B=1, SIZE=512 MB) | H |
| OCRAM cache policy | `0x20200000` 1 MB and `0x20300000` 512 KB: Normal, write-back (RASR `0x03030027` / `0x03030025`) | Same REA routine, literals `0x854c`–`0x8550`, `0x8548` | H |
| Per-preset record spare bytes | 340 B free (record bytes 7844–8183), after `FX13` @7808 | Platform ref §2.3, §3.5 step 1 | H |
| Free flash for new data | 16 KB at `0x303A0000`–`0x303A4000`; ~217 KB more in the retired model-16 region once an audit proves it unreferenced | Platform ref §2.3, §4.5 | M |
| BLE throughput | ≈ 3.1 kB/s raw (UART 31,250 baud), ≤ 330 B per N frame | Platform ref §1.2, §4.3 | H |

### 0.2 Cost model (how the tick numbers below were derived)

All numbers are **per 8-sample block**. "Mono" means one channel (all pre-amp effects); "stereo" means two.
These per-primitive costs are engineering estimates for float32 code on a Cortex-M7 at ~1 GHz, anchored to the
one in-repo figure (parametric EQ: 4 biquads × 2 channels ≈ 1–2 ticks, platform ref §6). Treat each as **±50 %**.
They must be replaced by measured numbers. The tooling exists: NP page 8 (worst ticks), pages 12 → 17/18 (DWT
cycles), and `effect_profiler.cpp` (not compiled into r6, platform ref §1.6.4 `D`/`T`).

Effect tiers in this document: **Low < 10 ticks, Medium 10–25, High 25–50.** Each effect also gets a point
estimate, so chains can be summed.

### 0.3 Memory placement policy (applies to every effect)

| Tier | Where | Use for | Why |
|---|---|---|---|
| T0: node state | A per-slot state block carved from the **idle arena of the stock node being replaced**, or from SDRAM | Filter states, LFO phases, envelopes (8–200 B per effect) | STATE has ~396 B free for the whole engine |
| T1: hot buffers | OCRAM arenas (RVB/DLY 256 KB, CMP/EFX/MOD 32 KB) | Reverb tanks, diffusers, chorus/flanger rings, anything read at many random taps | On-chip and write-back cached. Fewer stalls, and less eviction of NAM's working set. |
| T2: bulk buffers | SDRAM (16 MB, cached WB / read-allocate / no write-allocate) | Long delays (> ~0.5 s), pre-delays, cathedral tails, looper, freeze, reverse buffers | Delay-line writes bypass the cache (no write-allocate), so they don't pollute it. Sequential reads fill one 32-byte line per 8 floats, which suits 8-sample blocks. |

Memory sizing rule: **1 s of mono float32 = 192 KB; stereo = 384 KB; int16 halves it.**

Two cache risks need measurement, not assumption:
1. Reverb tanks with many random taps in SDRAM could evict NAM's weights and state from the L1 D-cache, which
   would make **NAM itself** slower. Keep tanks in T1 whenever an arena is free.
2. The extent of stock SDRAM use (beyond the ring at `0x80100000`) is unknown. **We need to check the RE** before
   designing the SDRAM allocator. Treat everything below a fenced boundary as stock-owned until then.

### 0.4 North Star alignment (flagged per workspace rule)

| Point | North Star says | This spec does | Status |
|---|---|---|---|
| Effect delivery | Layer 3: downloadable **compiled ARM Thumb-2 blobs** (~4 KB) | **Data-only graphs** of firmware-resident primitives (AI-TONE-GENERATION §North Star) | **Conflict, deliberate.** Graphs give no code execution and deterministic CPU cost. Compiled blobs remain the escape hatch for the "native-only" effects (§11.1). Needs a DECISIONS.md entry. |
| Phone library | Handoff V3 decision 4: "Phone-side DSP library = UI catalog of compiled effects, NOT downloadable effect files" | Library = downloadable graph files | **Conflict.** Supersede decision 4 explicitly when this spec is adopted. |
| Sequencing | AI-TONE-GENERATION step 8: build the graph engine only after the demand log shows real gaps | Defines the full catalog now; §11 orders the build by priority | Compatible if the AI MVL (§11.2) is checked against the demand log before firmware work starts |
| RAM | "~644 bytes free, no SDRAM" | SDRAM confirmed; arenas borrowable | North Star text is stale on this point; the vision itself is unchanged |

---

## 1. The primitive set

These are the user-specified primitives plus the additions this catalog needs. Every effect below is built only
from this table.

| ID | Primitive | What it does | Est. ticks (mono / stereo) | Status | Why it's needed |
|---|---|---|---|---|---|
| `DL` | Delay line | Ring buffer write plus N read taps. Integer, linear and cubic interpolation. Optional internal feedback with an in-loop filter slot. Placed in T1 or T2. | 0.1 per tap / 0.2 (plus 0.2–0.4 per modulated cubic tap) | Given | Every time-based effect |
| `BQ` | Biquad | DF2-T, all RBJ types. Coefficients recomputed per block only when parameters change. | 0.2 / 0.4 | Given | EQ, tone stacks, crossovers |
| `AP` | Allpass (delay-based) | Schroeder/Gerzon allpass with optional modulated length | 0.2 / 0.4 | Given | Reverb diffusion, phaser stages |
| `LFO` | LFO / oscillator | Sine, triangle, square, saw, S&H-random, custom curve. Tempo-syncable. Runs at audio rate (ring mod) or block rate. | 0.05–0.1 | Given | All modulation |
| `ENV` | Envelope follower | Peak / RMS, separate attack and release, optional 2-stage program-dependent release | 0.15 / 0.3 | Given | Dynamics, auto-wah, gates, ducking |
| `WS` | Waveshaper | Polynomial or table curve (≤ 1 KB table), asymmetric, bias input | 0.2 / 0.4 at 1× | Given | All drives |
| `SAT` | Saturator | Smooth tanh-like soft clip with drive and level; cheap tape/console colour | 0.2 / 0.4 | Given | Feedback loops (tape delay), soft limiting |
| `MIX` | Mixer / VCA | Sum, crossfade, gain, multiply (audio × audio), pan, mid/side matrix | 0.05–0.1 | Given | Everywhere |
| `PS` | Pitch-shifter core | Today: monophonic YIN-guided grain shifter in `fx_blocks.cpp` (2,048-sample ring) | 3–6 (mono; unmeasured) | Given (mono only) | Whammy, octave, shimmer |
| `OS` | Oversampler | 2× / 4× polyphase half-band up/down that wraps a `WS`/`SAT` sub-chain | 0.8–1.2 per 4× pair (mono), plus the inner nonlinearity × 4 | **Proposed** | Without it, every drive aliases audibly at 48 kHz (§11.4) |
| `MTX` | Feedback matrix | Hadamard / Householder N×N mix (N = 4, 8, 16) as one node | 0.2 (N=8) | **Proposed** (could be a `MIX` mode) | Dense reverbs (FDN) without 64 `MIX` edges |
| `SVF` | State-variable filter | Simultaneous LP/BP/HP/notch, stable under audio-rate cutoff modulation | 0.25 / 0.5 | **Proposed** | Envelope filters and sweeps. Recomputing `BQ` coefficients every block is costlier and zippers. |
| `APC` | Allpass cascade | K first-order allpass stages in one node (K ≤ 128) | 0.04 per stage (mono) | **Proposed** | Spring dispersion ("chirp"), Uni-Vibe, phasers |
| `NZ` | Noise / random | White, pink, smoothed-random (wow/flutter, drift) | 0.05 | **Proposed** | Tape, BBD, lo-fi, reverb modulation |
| `GC` | Gain computer | dB-domain threshold / ratio / knee / makeup; log2/exp2 approximations | 0.1 at block rate, 0.5 at sample rate | **Proposed** | Every compressor, limiter and gate |
| `SH` | Sample & hold / quantizer | Rate reduction and bit-depth quantize; comparator / flip-flop mode | 0.05 / 0.1 | **Proposed** | Bitcrusher, analog octave-down divider |
| `SEG` | Segment / grain reader | Reads a `DL` region in reverse, looped or stuttered, with windowed crossfades | 0.3 / 0.6 | **Proposed** | Reverse delay/reverb, freeze, stutter, looper playback |
| `CLK` | Tempo clock | Derives note divisions from preset BPM (p[86..87], platform ref §2.1) and tap tempo | ~0 | **Proposed** | Synced delays, tremolo, slicer, sidechain pump |
| `FIR` | Short FIR | ≤ 256 taps, direct form | ~0.3 per 32 taps (mono) | **Proposed, optional** | Speaker or body colour where biquads fall short. Long IRs go to the stock cab node 9 (AS-03). |

Executor rules this catalog assumes:
- **Per-node overhead** ≈ 0.05 tick. A 30-node reverb pays ~1.5 ticks of dispatch, so heavy loops must be single
  nodes (`APC`, `MTX`, `DL` with internal feedback).
- **Feedback between nodes costs one block (8 samples, 0.167 ms) of loop delay**, because the graph runs per
  block. That is harmless for reverbs and delays (loops of 10 ms or more). It is **wrong for flangers, phasers,
  comb filters and Karplus-style resonators**, which need loop delays below 1 ms. Those primitives must close their
  feedback internally.
- **Parameter smoothing** is built into the executor: per-block linear ramps on every user knob. Primitives never
  see stepped values.
- **Mono flag:** a graph placed before the NAM node declares `mono`. The executor processes L only and copies it to
  R (grounded in §0.1, pre-amp signal is mono). This halves the cost of every drive, compressor and pre-amp filter.

---

## 2. Reverb (14 variants — the most important category)

Shared knobs on every reverb: **Mix, Decay, Pre-delay, Tone (damping), Low cut**, plus 1–2 algorithm-specific
knobs. Every reverb defaults to 100 % wet when inserted after a "dry kill" option, for parallel-style use.

How to choose: **size** (Ambience < Room < Chamber < Plate ≈ Hall < Church < Cathedral), **density build**
(Plate is instantly dense; Halls build), **colour** (Spring is boingy and dispersive; Plate is bright and
smooth; Chamber is warm), and **effect-type** (Shimmer, Reverse, Gated and Bloom are sound-design tools, not
spaces).

#### RV-01 Room — 🔴 Must have
- **Sound:** A small, natural space. Adds depth and "air" without an audible tail. Good on everything.
- **Used by:** jazz and clean pop, funk, country, studio rhythm guitars. The "is there any reverb on this?" setting.
- **Choose over Hall** when the part is busy or rhythmic and a tail would smear it.
- **CPU:** Low (~7 ticks stereo) · **Memory:** ~40 KB (T1)
- **Primitives:** `DL` (6-tap early reflections), `AP`×2, 4-line FDN (`DL`×4 with internal damping, `MTX` N=4), `BQ`×2 (low cut, tone), `MIX`
- **Params:** Mix, Size, Decay (0.2–1.5 s), Tone, Early/Late balance

#### RV-02 Hall — 🔴 Must have
- **Sound:** A concert hall. A smooth tail that builds over time and lifts sustained leads and chords.
- **Used by:** David Gilmour-style leads, ballads, worship, cinematic cleans.
- **Choose over Plate** when you want distance and a gradual build rather than an instant bright wash.
- **CPU:** Medium (~12 ticks) · **Memory:** ~250 KB (tank ~90 KB in T1; 500 ms pre-delay ~190 KB in T2)
- **Primitives:** `DL` (pre-delay), `AP`×4 (input diffusion), 8-line FDN (`DL`×8, 2 with modulated taps, internal one-pole damping), `MTX` N=8, `LFO`×2, `BQ`×3, `MIX`
- **Params:** Mix, Decay (1–10 s), Pre-delay (0–500 ms), Tone, Modulation, Low cut

#### RV-03 Plate — 🔴 Must have
- **Sound:** A metal-plate reverb (EMT 140). Instantly dense, bright and smooth, with no sense of a "room".
- **Used by:** countless 60s–80s records (Motown, the Beatles at Abbey Road), modern indie/pop leads, snare-like guitar stabs.
- **Choose over Hall** when you want reverb as a sheen *on* the guitar rather than space *around* it.
- **CPU:** Medium (~10 ticks) · **Memory:** ~120 KB (T1)
- **Primitives:** Dattorro-style figure-8 tank: `AP`×4 input diffusers, 2 tank branches each with `AP`×2 (one modulated) and `DL` with damping, `LFO`, `BQ`×2, `MIX`
- **Params:** Mix, Decay (0.5–6 s), Pre-delay, Damping, Brightness

#### RV-04 Spring — 🔴 Must have
- **Sound:** The "boing" and drip of a Fender amp's spring tank. Chirpy, splashy and lo-fi in a good way.
- **Used by:** surf (Dick Dale), rockabilly, blues and country through Fender-style cleans, reggae/dub.
- **Choose it** whenever the NAM capture is a Fender-type clean and you want the amp's own reverb character. The stock Space reverbs don't do dispersion.
- **CPU:** Medium (~12 ticks; mostly the dispersion cascades) · **Memory:** ~60 KB (T1)
- **Primitives:** 2–3 "springs", each `APC` (40–60 stages, the chirp) plus `DL` with feedback and `BQ`; `NZ` (drip modulation); `SAT` (tank drive); `BQ`×2; `MIX`
- **Params:** Mix (Dwell), Decay, Tone, Springs (2/3), Drip

#### RV-05 Ambience — 🟡 Should have
- **Sound:** Early reflections only, with almost no tail. Makes a dry DI sound like it was recorded in a real room.
- **Used by:** modern mixing on rhythm guitars, country and funk, acoustic DI, anyone who hates "reverb".
- **Choose over Room** when even a short tail is too much, or for double-tracked rhythm parts.
- **CPU:** Low (~5 ticks) · **Memory:** ~25 KB (T1)
- **Primitives:** `DL` (8–12 tap early-reflection pattern, panned), `AP`×2 (short diffusion), `BQ`×2, `MIX`
- **Params:** Mix, Size, Distance (pre-delay), Tone

#### RV-06 Chamber — 🟡 Should have
- **Sound:** A classic studio echo chamber (a tiled room with a speaker and mic). Warmer and more mid-forward than a hall, and dense quickly.
- **Used by:** 50s–60s records (Capitol, Gold Star; Beach Boys-era), retro soul and doo-wop guitar, vintage-pop vocals.
- **Choose over Plate** for a darker, more "real" vintage space; choose over Hall for shorter, warmer tails.
- **CPU:** Medium (~10 ticks) · **Memory:** ~120 KB (T1)
- **Primitives:** `DL` (dense ER taps), `AP`×3, 8-line FDN (`DL`×8, `MTX`), `BQ`×3 (mid-forward voicing), `MIX`
- **Params:** Mix, Decay (0.8–4 s), Pre-delay, Warmth, Low cut

#### RV-07 Shimmer — 🟡 Should have (also listed in Pitch)
- **Sound:** A huge reverb whose tail keeps rising an octave (and optionally a fifth), like an organ or a choir pad.
- **Used by:** the Eno/Lanois technique, ambient, worship and post-rock.
- **Choose it** for pads and swells. The stock Space Shimmer exists (RVB model 5) as a fallback.
- **CPU:** High (~25 ticks: hall ~12 + `PS` ~5 in the loop + filters) · **Memory:** ~300 KB (tank T1, pitch ring T1 or T2)
- **Primitives:** RV-02 hall core; `PS` inside the FDN feedback path (+12, optional +7); `BQ`×2 (HPF/LPF on the shifted path, so it doesn't build mud); `ENV` (pitch-path ducking); `MIX`
- **Params:** Mix, Decay, Shimmer amount, Interval (+12 / +7 / +12+7), Tone, Modulation
- **Note:** `PS` is monophonic (§0.1). Inside a diffuse reverb loop its warble is masked, so quality is good **here** even though the same core warbles on dry chords.

#### RV-08 Dense Hall ("Lexicon-style" random/concert hall) — 🟡 Should have
- **Sound:** The lush, chorused, very dense 80s/90s rack-reverb hall. A tail that seems to move and breathe.
- **Used by:** the 80s L.A. session sound (Lexicon 224/480L era, Lukather/Landau-style rack rigs), fusion, big ballads.
- **Choose over Hall** when you want the tail to be an *effect*: richer, wider and more modulated, at the cost of naturalness and CPU.
- **CPU:** High (~22 ticks) · **Memory:** ~350 KB (T1 if the RVB arena is free, else T2)
- **Primitives:** `AP`×6 (diffusion), 16-line FDN or nested modulated-allpass loops (`DL`×16 with 8 modulated cubic taps), `MTX` N=16, `LFO`×4 + `NZ` (randomised modulation), `BQ`×4, `MIX`
- **Params:** Mix, Decay (1–20 s), Pre-delay, Spin (mod rate), Wander (mod depth), Bass multiplier, Tone

#### RV-09 Church — 🟢 Nice to have
- **Sound:** A stone church. Strong, discrete early reflections and a 3–5 s tail with a hard, bright character.
- **Used by:** worship, sacred/choral-inspired cleans, post-rock.
- **Choose over Hall** for audible "stone" reflections; choose over Cathedral when 8+ seconds would swamp the part.
- **CPU:** Medium (~13 ticks) · **Memory:** ~500 KB (tank T1, long ER/pre-delay T2)
- **Primitives:** `DL` (sparse long ER taps, 40–120 ms), `AP`×4, 8-line FDN (`MTX`), `LFO`, `BQ`×3, `MIX`
- **Params:** Mix, Decay (2–6 s), Pre-delay, Reflections, Tone
- **Note:** Church and Cathedral can share one graph with different ER tables. They are separate catalog entries for the AI and the user.

#### RV-10 Cathedral — 🟢 Nice to have
- **Sound:** An enormous space. A slow build and a 6–15 s tail; notes hang in the air.
- **Used by:** ambient, post-rock (Explosions in the Sky-style swells), film-score textures.
- **CPU:** Medium (~16 ticks) · **Memory:** ~1 MB (T2)
- **Primitives:** as RV-09 with longer `DL` lines (in T2), 12-line FDN, stronger damping, `LFO`×2
- **Params:** Mix, Decay (4–15 s), Pre-delay (up to 1 s), Tone, Modulation

#### RV-11 Abbey Road-style Plate — 🟡 Should have
- **Sound:** A plate fed through a tape-slap pre-delay, with the famous "Abbey Road trick": high-pass at ~600 Hz and low-pass at ~10 kHz on the reverb return. Big and vintage, but it never muddies the guitar.
- **Used by:** Beatles-era recordings, retro pop/rock, anyone whose reverb keeps turning to mush.
- **Choose over Plate** when the reverb must stay out of the way of the low end (high-gain or a busy mix).
- **CPU:** Medium (~12 ticks) · **Memory:** ~200 KB (T1; tape pre-delay ~100 ms)
- **Primitives:** RV-03 plate core; `DL` pre-delay with `SAT` and `NZ` wow (tape slap); `BQ`×2 (600 Hz HPF, 10 kHz LPF); `MIX`
- **Params:** Mix, Decay, Slap time (60–150 ms), Return HPF, Return LPF

#### RV-12 Gated — 🟢 Nice to have
- **Sound:** A big, dense reverb that is chopped off abruptly. The 80s "In the Air Tonight" drum sound, applied to guitar stabs.
- **Used by:** 80s power-pop and synth-rock, industrial, modern retro-wave.
- **CPU:** Medium (~10 ticks) · **Memory:** ~120 KB (T1)
- **Primitives:** plate or room core; `ENV` on the **dry input** controlling a `MIX`-VCA gate on the reverb output (hold + release); `BQ`; `MIX`
- **Params:** Mix, Gate time (hold 50–500 ms), Threshold, Release shape, Density

#### RV-13 Reverse Reverb — 🟢 Nice to have
- **Sound:** A reverb that swells up *into* each note instead of decaying after it. Ghostly and backwards.
- **Used by:** the Jimmy Page "reverse echo" production trick, shoegaze (My Bloody Valentine-style reverse-reverb textures), psychedelic.
- **CPU:** Medium (~12 ticks) · **Memory:** ~400 KB (T2)
- **Primitives:** room/plate core feeding `DL` + `SEG` (reverse windows of 200–1000 ms with crossfades); or the classic rising-envelope version, where dense `DL` taps get a rising gain ramp; `BQ`; `MIX`
- **Params:** Mix, Length (swell time), Density, Tone, Mode (true reverse / swell)

#### RV-14 Bloom / Cloud (ambient swell reverb) — 🟢 Nice to have (the one you didn't know you needed)
- **Sound:** A reverb whose density keeps increasing after the note: soft attack, endless modulated cloud. It sits behind a part like a synth pad.
- **Used by:** ambient guitarists, worship pad players, film/game composers (Strymon BigSky "Bloom/Cloud" territory).
- **CPU:** High (~20 ticks) · **Memory:** ~400 KB (T1/T2)
- **Primitives:** cascaded diffusers whose feedback rises with `ENV` (bloom), 8-line FDN, `LFO`×2 + `NZ`, `BQ`×2, `MIX`
- **Params:** Mix, Decay, Bloom (build time), Modulation, Tone, Freeze-hold

---

## 3. Delay (8 variants + shared features)

Shared on every delay graph:
- **Time** in ms or as a tempo division (via `CLK`)
- **Ducking**: an `ENV` on the dry signal ducks the repeats while you play. This is what makes lead delays sound expensive.
- **Trails**: repeats continue when bypassed (executor-level).
- **Kill dry** for parallel use

#### DL-01 Tape Echo — 🔴 Must have
- **Sound:** Echoplex / Roland Space Echo. Warm repeats that wobble slightly, darken and saturate as they repeat. Cranking feedback gives the classic runaway self-oscillation.
- **Used by:** Jimmy Page and Eddie Van Halen (Echoplex), dub reggae and Radiohead-style Space Echo textures, rockabilly, psych.
- **CPU:** Low (~5 ticks stereo) · **Memory:** 2.5 s max stereo ≈ 960 KB (T2)
- **Primitives:** `DL` (cubic-interpolated modulated read, internal feedback loop containing `SAT` + `BQ`×2 for head bump and HF loss), `LFO` (wow) + `NZ` (flutter), `NZ` (hiss, optional), `ENV` (duck), `MIX`
- **Params:** Time, Feedback, Mix, Wow/Flutter (age), Saturation, Tone

#### DL-02 Digital Delay — 🔴 Must have
- **Sound:** Clean, precise repeats that sound exactly like what you played (Boss DD-3, TC 2290).
- **Used by:** everyone; 80s rack leads, modern pop and worship rhythm delays.
- **CPU:** Low (~2.5 ticks) · **Memory:** 4 s stereo ≈ 1.5 MB (T2)
- **Primitives:** `DL` (integer tap, internal feedback with optional `BQ` HPF/LPF), `CLK`, `ENV` (duck), `MIX`
- **Params:** Time / Division, Feedback, Mix, High cut, Low cut, Ducking
- **Modes (same graph, different preset):** Single · Dotted-eighth (DL-06) · Ping-pong (DL-05) · Dual. The AI addresses them as separate catalog entries.

#### DL-03 Analog Delay (BBD) — 🔴 Must have
- **Sound:** A bucket-brigade pedal (Boss DM-2, MXR Carbon Copy). Dark, soft repeats that melt into the background, with gentle modulation.
- **Used by:** blues and indie leads, "delay you feel more than hear", Americana.
- **Choose over Tape** for darker, softer, less wobbly repeats; over Digital when repeats must not compete with the dry note.
- **CPU:** Low (~4 ticks) · **Memory:** 1 s stereo ≈ 384 KB (T2)
- **Primitives:** `DL` (modulated read, feedback through `BQ`×2 LPF at 2–4 kHz + `SAT` (companding/clip)), `LFO`, `NZ` (clock noise, optional), `MIX`
- **Params:** Time (≤ 600 ms classic, 1 s extended), Feedback, Mix, Mod depth, Mod rate, Tone

#### DL-04 Slapback — 🟡 Should have
- **Sound:** One very short repeat (60–140 ms) that thickens the attack. The Sun Records sound.
- **Used by:** Scotty Moore / Elvis, Brian Setzer, Brad Paisley, country chicken-pickin', rockabilly.
- **CPU:** Low (~2 ticks) · **Memory:** ~60 KB stereo (T1)
- **Primitives:** `DL` (one tap, 0–1 repeat), `SAT` + `BQ` (tape colour), `MIX`
- **Params:** Time (40–200 ms), Level, Tone, Tape colour
- **Note:** functionally a preset of DL-01. Kept separate because "slapback" is a first-class AI vocabulary word and needs only T1 memory.

#### DL-05 Ping-Pong — 🟡 Should have
- **Sound:** Repeats bounce left-right across the two speakers.
- **Used by:** stereo/ambient rigs, worship, psychedelic, headphone practice.
- **CPU:** Low (~3 ticks) · **Memory:** 2 s stereo ≈ 768 KB (T2)
- **Primitives:** `DL`×2 cross-fed (L→R→L feedback), `CLK`, `BQ`, `ENV` (duck), `MIX`
- **Params:** Time / Division, Feedback, Mix, Width, Tone
- **Note:** this only makes sense post-amp, since pre-amp is mono (§0.1).

#### DL-06 Dotted-Eighth Rhythmic Delay — 🟡 Should have
- **Sound:** Repeats at a dotted-eighth (often blended with a quarter), so simple eighth-note picking turns into a cascading 16th-note pattern.
- **Used by:** The Edge / U2 ("Where the Streets Have No Name"), Gilmour ("Run Like Hell"), modern worship.
- **CPU:** Low (~4 ticks) · **Memory:** 2 s stereo ≈ 768 KB (T2)
- **Primitives:** `DL` with 2 taps (dotted-eighth + quarter), `CLK` (needs BPM; tap tempo from the app), `BQ`×2, `ENV` (duck), `MIX`
- **Params:** BPM / Tap, Mix, Feedback, Tap blend (dotted vs quarter), Tone, Modulation

#### DL-07 Reverse Delay — 🟢 Nice to have
- **Sound:** Each phrase plays back backwards a moment later. A psychedelic swell-in.
- **Used by:** psychedelic rock (the Hendrix "Castles Made of Sand" backwards-solo vibe), ambient, experimental.
- **CPU:** Low (~4 ticks) · **Memory:** 2 s stereo ≈ 768 KB (T2)
- **Primitives:** `DL`, `SEG` (reverse read with 2 overlapping Hann windows), feedback `MIX`, `BQ`, `MIX`
- **Params:** Length (window 200–2000 ms), Feedback, Mix, Crossfade, Tone

#### DL-08 Multi-Tap / Multi-Head — 🟢 Nice to have
- **Sound:** Several repeats at different spacings: rhythmic patterns, or the multi-head tape echoes (Binson Echorec, RE-201 head modes).
- **Used by:** early Pink Floyd (Echorec), Brian May ("Brighton Rock", multiple echo units), dub, ambient rhythm.
- **CPU:** Low (~7 ticks for 4 taps with per-tap filter/pan) · **Memory:** 2 s stereo ≈ 768 KB (T2)
- **Primitives:** `DL` (4–8 taps), per-tap `MIX` (level/pan) and optional `BQ`, shared feedback with `SAT`, `LFO`+`NZ` (head wobble), `CLK`
- **Params:** Pattern (head combination), Time, Feedback, Mix, Spread, Tone

---

## 4. Distortion / Overdrive / Fuzz (14 variants — the highest-impact category)

Why this matters: the stock EFX node (13 models, platform ref §3.2) is the weakest part of the chain, and drive
pedals sit **in front of NAM**, where they shape how the amp capture reacts. All drives below:
- run **mono** (pre-amp, §1 mono flag), so the costs are mono costs
- use `OS` 4× around the nonlinearity (2× for "light" settings)
- follow the Wiener-Hammerstein structure (pre-filter → static nonlinearity → post-filter). Where the real circuit has
  memory (bias shift, sag), an `ENV`-driven bias or gain is added.

**Amp-style drives (DR-06 to DR-09) are "amp-in-a-box pedals".** With NAM as the amp, the normal use is a crunchy
pedal in front of a **clean** capture. A user who wants a real Plexi should load a Plexi NAM capture. The NAM pedal
slot (platform ref §6, Option A) would later allow TONE3000 *pedal* captures in this position. These graphs remain
the zero-download, low-CPU alternative.

#### DR-01 Clean Boost — 🔴 Must have
- **Sound:** More volume and a touch of sparkle without obvious distortion. It pushes the NAM amp into breakup.
- **Used by:** the Echoplex-preamp / EP Booster "always on" trick (EVH, Page), blues and country solo boosts.
- **CPU:** Low (~1.5 ticks) · **Memory:** < 100 B
- **Primitives:** `BQ`×2 (input HPF, optional bright shelf), `SAT` (very gentle, headroom ceiling), `MIX`
- **Params:** Gain (0–+20 dB), Bright, Bass cut, Headroom

#### DR-02 Transparent OD ("Klon Centaur-style") — 🔴 Must have
- **Sound:** Adds drive while keeping your guitar's own voice and note definition. Clean signal is blended with soft-clipped signal, so it never gets mushy.
- **Used by:** Jeff Beck, John Mayer, Nels Cline; the most-cloned boutique overdrive.
- **CPU:** Low (~6 ticks mono) · **Memory:** < 2 KB (curve table)
- **Primitives:** split `MIX` into a clean path (`BQ`) and a drive path (`BQ` mid emphasis → `OS`[`WS` germanium-diode curve] → `BQ`); gain-linked crossfade `MIX`; `BQ` treble (active tone); `SAT` (output headroom)
- **Params:** Gain, Treble, Output, (Clean blend, hidden/advanced)

#### DR-03 Tube Screamer-style (TS808 / TS9) — 🔴 Must have
- **Sound:** Smooth, compressed overdrive with the famous mid-hump. Tightens the low end and makes solos sing.
- **Used by:** Stevie Ray Vaughan, John Mayer, blues and rock; metal players use it at low gain to tighten high-gain amps.
- **CPU:** Low (~5 ticks mono) · **Memory:** < 2 KB
- **Primitives:** `BQ` (720 Hz HPF of the op-amp feedback network), `OS`[`WS` symmetric soft-clip, gain-dependent], dry+clip sum `MIX` (the TS clips in the feedback loop, so clean is always present), `BQ`×2 (tone LPF sweep + output), `MIX`
- **Params:** Drive, Tone, Level, Voice (808 / TS9: slight output-stage brightness difference)

#### DR-04 Blues Driver-style (BD-2) — 🟡 Should have
- **Sound:** Amp-like, more open and dynamic than a TS. Sharper attack, fuller lows, and it cleans up well with your volume knob.
- **Used by:** blues, indie and garage rock; often called the most amp-like Boss pedal.
- **CPU:** Low (~6 ticks mono) · **Memory:** < 2 KB
- **Primitives:** `BQ` (input), `OS`[`WS` stage 1 asymmetric → `BQ` interstage → `WS` stage 2], `ENV`-to-bias (touch sensitivity), `BQ`×2 (tone), `MIX`
- **Params:** Gain, Tone, Level, Bass (advanced)

#### DR-05 RAT-style Distortion — 🔴 Must have
- **Sound:** Gritty, flexible distortion from crunch to near-fuzz, with a single filter knob that goes from thick to cutting.
- **Used by:** Jeff Beck, 80s/90s alt-rock and grunge, punk, noise rock.
- **CPU:** Low (~6 ticks mono) · **Memory:** < 2 KB
- **Primitives:** `BQ` (gain-dependent op-amp bandwidth: the RAT's GBW roll-off is core to its sound), `OS`[`WS` hard diode clip], `BQ` (Filter: sweepable LPF), `BQ` (output), `MIX`
- **Params:** Distortion, Filter, Volume, Clip type (silicon / LED / germanium)

#### DR-06 Plexi Crunch (amp-in-a-box) — 🟡 Should have
- **Sound:** A late-60s Marshall at medium gain. Chewy, open crunch with a bright top. Classic rock rhythm.
- **Used by:** Hendrix, early Van Halen, AC/DC-style rhythm.
- **CPU:** Medium (~12 ticks mono) · **Memory:** < 4 KB
- **Primitives:** `BQ` (bright cap), `OS`[`WS` preamp triode ×2 with `BQ` interstage coupling], `BQ`×3 (passive tone stack approximation), `ENV`-driven `MIX` (power-amp sag), `SAT` (power stage), `BQ` (presence)
- **Params:** Gain, Bass, Mid, Treble, Presence, Level

#### DR-07 Brit 800 High Gain (amp-in-a-box) — 🟡 Should have
- **Sound:** JCM800-style. Tighter, more aggressive, more gain than the Plexi, with an upper-mid bite that cuts.
- **Used by:** Slash, Zakk Wylde, 80s hard rock and metal.
- **CPU:** Medium (~14 ticks mono) · **Memory:** < 4 KB
- **Primitives:** as DR-06 plus a third `WS` cascaded stage, `BQ` tight-HPF before clipping, `BQ` mid-peak voicing
- **Params:** Gain, Bass, Mid, Treble, Presence, Level

#### DR-08 Modern Recto (amp-in-a-box) — 🟢 Nice to have
- **Sound:** Mesa Dual Rectifier-style. Scooped mids, huge low end, saturated and tight; modern metal rhythm.
- **Used by:** 90s/2000s nu-metal and modern rock and metal.
- **CPU:** Medium (~16 ticks mono) · **Memory:** < 4 KB
- **Primitives:** 3–4 `OS`[`WS`] stages with `BQ` interstage, `BQ`×3 (scooped tone stack), `ENV` sag (rectifier "bloom"), `SAT`, `BQ` (tight)
- **Params:** Gain, Bass, Mid, Treble, Presence, Tight
- **Note:** NAM captures of a real Rectifier will be far better than this graph. It exists for "metal tone with a clean capture loaded" and for low-CPU presets.

#### DR-09 Modern Transparent High Gain (Suhr Riot-style) — 🟡 Should have
- **Sound:** High gain that stays articulate and touch-sensitive. Less compressed than a Recto, more open than an 800.
- **Used by:** modern session and fusion players, hard rock where clarity matters.
- **CPU:** Low (~8 ticks mono) · **Memory:** < 2 KB
- **Primitives:** `BQ` (pre-emphasis), `OS`[`WS` op-amp gain + `WS` diode clip], `BQ`×2 (tone + "voice" switch), `MIX`
- **Params:** Distortion, Tone, Level, Voice (3-position: tight / mid / loose)

#### DR-10 Big Muff-style Fuzz — 🟡 Should have
- **Sound:** A thick, sustaining "wall" of fuzz with scooped mids; notes go on forever.
- **Used by:** David Gilmour ("Comfortably Numb" solo), Billy Corgan / Smashing Pumpkins, Jack White, Dan Auerbach. (The brief's Hendrix association belongs to the Fuzz Face, DR-11.)
- **CPU:** Low (~7 ticks mono) · **Memory:** < 2 KB
- **Primitives:** `BQ`, `OS`[`WS` clip stage 1 → `BQ` → `WS` clip stage 2], `BQ`×2 (the Muff tone stack: LPF/HPF crossfade with a mid notch), `MIX`
- **Params:** Sustain, Tone, Volume, Mids (scooped / flat / boosted)

#### DR-11 Fuzz Face-style — 🟡 Should have
- **Sound:** Warm, woolly vintage fuzz that cleans up when you roll your guitar's volume down, and sputters when you choke it.
- **Used by:** Jimi Hendrix, Eric Johnson, early-70s Gilmour, blues-rock.
- **CPU:** Low (~6 ticks mono) · **Memory:** < 2 KB
- **Primitives:** `BQ` (input coupling), `OS`[`WS` asymmetric transistor curve with bias input], `ENV` → bias offset (sag, gating, "sputter"), `BQ` (output), `MIX`
- **Params:** Fuzz, Volume, Bias (gated ↔ smooth), Type (germanium / silicon)
- **Limitation (honest):** the real pedal's clean-up depends on guitar pickup impedance loading the fuzz input. That interaction happens *before* the ADC and cannot be modelled. The graph fakes it by responding to input level. See §11.4.

#### DR-12 Treble Booster (Rangemaster-style) — 🟢 Nice to have
- **Sound:** A germanium treble boost that makes a darker amp scream. Mid-forward and singing.
- **Used by:** Brian May, Tony Iommi, Clapton (Bluesbreakers "Beano" era).
- **CPU:** Low (~3 ticks mono) · **Memory:** < 1 KB
- **Primitives:** `BQ` (HPF ~1.5–3 kHz emphasis), `OS`[`WS` mild asymmetric], `MIX`
- **Params:** Boost, Range (frequency), Level

#### DR-13 Bitcrusher — 🟢 Nice to have
- **Sound:** Lo-fi digital grit: 8-bit video-game crunch, aliasing and fizz.
- **Used by:** chiptune, glitch, lo-fi indie, electronic-leaning guitarists.
- **CPU:** Low (~2 ticks) · **Memory:** < 100 B
- **Primitives:** `SH` (rate reduction, 1–48 kHz), `SH` (bit quantize, 1–16 bits), `BQ` (optional smoothing), `MIX`
- **Params:** Bits, Sample rate, Mix, Smoothing
- **Note:** intentionally *not* oversampled; aliasing is the effect.

#### DR-14 Tape / Console Saturation — 🟢 Nice to have (the one you didn't know you needed)
- **Sound:** Barely-there warmth and glue, like recording to tape. Rounds off pick spikes and adds density without sounding "distorted".
- **Used by:** studio engineers on almost everything; great post-NAM for DI/headphone/recording use.
- **CPU:** Low (~3 ticks stereo) · **Memory:** < 100 B
- **Primitives:** `BQ` (pre-emphasis), `SAT`, `BQ` (de-emphasis + head bump), `MIX`
- **Params:** Drive, Bump, Tone, Mix

Ring Modulator: see MD-10 (one graph, listed once).

---

## 5. Modulation (12 variants)

Already native today (do **not** rebuild first; graph versions are optional upgrades): FX A/B modes Chorus 3,
Flanger 4, Phaser 5, Tremolo 6, Vibrato 7, AutoWah 2 (`fx_blocks.cpp`; platform ref §1.6.7), and Plan A
algos Tremolo, Phaser and AutoWah (Handoff V3). Stock MOD node 6 has 13 savable models, including U-Vibe and
Rotary (platform ref §3.2).

Modulation effects usually go **post-amp** (stereo). The exceptions, which classically sit before the amp, are
Uni-Vibe, vintage Phaser, and Envelope Filter. These run mono there.

#### MD-01 Stereo Chorus (CE-1 / CE-2 quality) — 🔴 Must have
- **Sound:** A shimmering, slightly detuned doubling that widens clean chords. 80s sparkle.
- **Used by:** The Police era cleans, Nirvana "Come As You Are" (EHX Small Clone), Frusciante (CE-1), 80s pop and new wave.
- **CPU:** Low (~3 ticks stereo) · **Memory:** ~16 KB (T1 ring)
- **Primitives:** `DL` (2 modulated cubic taps, quadrature LFO for stereo), `LFO`, `BQ`×2 (BBD-style dark wet path), `SAT` (subtle BBD grit), `MIX`
- **Params:** Rate, Depth, Mix, Tone, Mode (CE-1 mono vibrato-ish / CE-2 / stereo)
- **Status:** improves on FX A/B mode 3, which is a single linear-interpolated tap with no BBD colour (`fx_blocks.cpp`)

#### MD-02 Phaser — 🔴 Must have (native exists)
- **Sound:** A swirling, whooshing sweep (MXR Phase 90 / Small Stone).
- **Used by:** Eddie Van Halen ("Eruption"), 70s funk and rock, Brian May-style swirl.
- **CPU:** Low (~3 ticks mono pre-amp) · **Memory:** < 100 B
- **Primitives:** `APC` (4/6/8 first-order stages with **internal** feedback), `LFO`, `MIX`
- **Params:** Rate, Depth, Feedback (Resonance), Stages (4/6/8), Mix
- **Status:** Plan A Phaser exists. Its known allpass bug is being fixed (Handoff V3 bug 4). A graph version is only worth it for stage count and feedback control.

#### MD-03 Tremolo — 🔴 Must have (native exists)
- **Sound:** Rhythmic volume pulsing, from gentle shimmer to hard chop.
- **Used by:** surf, Bo Diddley, Johnny Marr ("How Soon Is Now?"), country and Americana.
- **CPU:** Low (~1 tick) · **Memory:** < 50 B
- **Primitives:** `LFO` (shape morph sine→square, tempo sync via `CLK`), `MIX` (VCA), optional stereo-pan mode
- **Params:** Rate / Division, Depth, Shape, Stereo (mono / pan)
- **Status:** Plan A + FX A/B have it. The graph version adds tempo sync, shape and pan.

#### MD-04 Vibrato — 🟡 Should have (native exists)
- **Sound:** Pure pitch wobble with no dry signal, like a warped record or a Magnatone amp. Unlike chorus, there's no doubling.
- **Used by:** Lonnie Mack and Buddy Holly (Magnatone vibrato), modern lo-fi indie (Mac DeMarco-style).
- **CPU:** Low (~2 ticks) · **Memory:** ~8 KB (T1)
- **Primitives:** `DL` (one modulated cubic tap, 100 % wet), `LFO`, `CLK`, `MIX`
- **Params:** Rate, Depth, Shape, Rise time (onset fade-in)

#### MD-05 Uni-Vibe — 🟡 Should have
- **Sound:** A throbbing, liquid, chewy phase shift. Thicker and more lopsided than a phaser, in "chorus" and "vibrato" modes.
- **Used by:** Hendrix ("Machine Gun"), Robin Trower ("Bridge of Sighs"), Stevie Ray Vaughan, David Gilmour.
- **CPU:** Low (~4 ticks mono pre-amp) · **Memory:** < 200 B
- **Primitives:** `APC` (4 first-order stages at **staggered** centre frequencies, the vibe's signature), `LFO` with photocell-shaped asymmetric curve + one-pole lag (bulb inertia), `MIX` (chorus = dry+wet; vibrato = wet only), `BQ` (input voicing)
- **Params:** Speed, Intensity, Mode (Chorus / Vibrato), Volume
- **Status:** the stock MOD model 10 "U-Vibe" exists; this is the quality upgrade

#### MD-06 Rotary Speaker (Leslie) — 🟡 Should have
- **Sound:** A spinning-speaker cabinet: swirling doppler pitch and volume movement. Ramping between slow "chorale" and fast "tremolo" is the magic.
- **Used by:** Clapton ("Badge"), Stevie Ray Vaughan ("Cold Shot", Fender Vibratone), John Mayer, organ-style rhythm parts.
- **CPU:** Medium (~10 ticks stereo) · **Memory:** ~16 KB (T1)
- **Primitives:** `BQ`×4 (Linkwitz-Riley crossover ~800 Hz), horn: `DL` (2 modulated taps, stereo doppler) + `MIX` AM; drum: `DL` modulated tap + AM; 2 `LFO`s with **rate slew** (motor acceleration/braking, different for horn vs drum); `SAT` (optional preamp drive); `BQ`×2 (cabinet colour), `MIX`
- **Params:** Speed (slow/fast), Acceleration, Horn/Drum balance, Drive, Mic distance (width)
- **Note:** speed switching should map to a footswitch or expression pedal for real use.

#### MD-07 Harmonic Tremolo — 🟡 Should have
- **Sound:** A vintage Fender "brownface" tremolo. The lows and highs pulse in opposite phase, giving a subtle, phasey, watery throb rather than a volume chop.
- **Used by:** early-60s Fender brownface amps, modern indie and Americana, surf ballads.
- **CPU:** Low (~3 ticks) · **Memory:** < 100 B
- **Primitives:** `BQ`×4 (LR crossover at ~600 Hz), `LFO` (one phase to the low band, inverted to the high band), `MIX`×2 VCA, `MIX` sum, `CLK`
- **Params:** Rate / Division, Depth, Crossover, Shape

#### MD-08 Flanger — 🟡 Should have (native exists)
- **Sound:** A jet-plane sweep, from subtle swoosh to metallic resonance.
- **Used by:** Eddie Van Halen ("Unchained"), Heart ("Barracuda"), Andy Summers (Electric Mistress).
- **CPU:** Low (~3 ticks) · **Memory:** ~4 KB (T1)
- **Primitives:** `DL` (very short modulated cubic tap with **internal** feedback; ±polarity), `LFO`, `MIX`
- **Params:** Rate, Depth, Manual (delay centre), Feedback (±), Mix
- **Note:** the feedback must be internal to `DL`; a graph-level loop would add 8 samples and ruin the comb (§1).

#### MD-09 Envelope Filter / Auto-Wah — 🟡 Should have (native exists)
- **Sound:** A wah that opens with your pick attack: quacky funk.
- **Used by:** Jerry Garcia (Mu-Tron III), funk (Bootsy-style), Stevie Wonder-style clav parts on guitar.
- **CPU:** Low (~3 ticks mono) · **Memory:** < 100 B
- **Primitives:** `ENV` → curve → `SVF` cutoff (BP/LP selectable), `MIX`
- **Params:** Sensitivity, Range, Resonance (Q), Direction (up/down), Mode (BP/LP), Mix
- **Status:** FX A/B mode 2 and Plan A AutoWah exist. Plan A has a right-channel/sensitivity bug (Handoff V3 bug 5). The graph adds direction and filter mode.

#### MD-10 Ring Modulator — 🟢 Nice to have
- **Sound:** Metallic, bell-like, robotic tones; notes become inharmonic clangs.
- **Used by:** experimental and noise rock, Radiohead-style weirdness, synth-like sci-fi textures.
- **CPU:** Low (~1 tick) · **Memory:** < 50 B
- **Primitives:** `LFO` at audio rate (20 Hz–4 kHz carrier), `MIX` multiply, `LFO` (optional carrier sweep), `MIX` blend
- **Params:** Frequency, Mix, Sweep rate, Sweep depth

#### MD-11 Vibrato-Chorus (JC-120-style stereo chorus) — 🟢 Nice to have
- **Sound:** The Roland JC-120 trick: one speaker plays dry, the other plays vibrato, and the chorus happens *in the air* between them. Very wide, very clean.
- **Used by:** 80s new-wave cleans (The Cure, Johnny Marr, Andy Summers' JC-120 sounds).
- **CPU:** Low (~2 ticks) · **Memory:** ~8 KB (T1)
- **Primitives:** `DL` (one modulated tap, R channel only), `LFO`, `MIX` (L dry / R wet)
- **Params:** Rate, Depth, Mode (Chorus = split / Vibrato = both wet)
- **Note:** this needs the Space's two speakers and to sit post-amp; on headphones it becomes a stereo chorus.

#### MD-12 Lo-Fi Warble (vinyl / worn tape) — 🟢 Nice to have (the one you didn't know you needed)
- **Sound:** Random, seasick pitch drift, filtered and slightly crunchy, like an old cassette or a warped record.
- **Used by:** lo-fi indie, bedroom pop, Chase Bliss Warped Vinyl / "Mood"-style textures.
- **CPU:** Low (~4 ticks) · **Memory:** ~16 KB (T1)
- **Primitives:** `DL` (modulated cubic tap), `NZ` (smoothed random) + `LFO` (wow), `BQ`×2 (band-limit), `SAT`, `NZ` (hiss), `MIX`
- **Params:** Warp (depth), Wobble rate, Age (filter + hiss), Mix

---

## 6. Dynamics (7 variants)

Compressors and gates normally sit **first** (pre-amp, mono). The limiter sits **last**.

#### DY-01 Optical Compressor (LA-2A-style) — 🔴 Must have
- **Sound:** Smooth, musical squeeze that evens out picking without audible pumping. Release slows down the harder it works.
- **Used by:** clean pop and funk sustain, singer-songwriter clean electric, smooth leads; studio LA-2A character.
- **CPU:** Low (~3 ticks mono) · **Memory:** < 100 B
- **Primitives:** `ENV` (RMS, **2-stage program-dependent release**: fast ~60 ms + slow 0.5–5 s, the opto cell), `GC` (soft knee, ratio ~3:1), `MIX` VCA, `BQ` (sidechain HPF), `MIX` (blend)
- **Params:** Peak reduction (amount), Gain (makeup), Blend (parallel), Sidechain HPF

#### DY-02 FET Compressor (1176-style) — 🔴 Must have
- **Sound:** Fast, punchy and aggressive. Snappy attack, squashed sustain, and a bit of grit when pushed.
- **Used by:** country chicken-pickin' (that "spank"), funk rhythm squish (Nile Rodgers-style), modern rock rhythm.
- **CPU:** Low (~3 ticks mono) · **Memory:** < 100 B
- **Primitives:** `ENV` (peak, attack 20 µs–1 ms, release 50 ms–1.1 s), `GC` (ratios 4/8/12/20, "all-buttons" mode = knee + overshoot), `MIX` VCA, `SAT` (FET colour), `MIX` blend
- **Params:** Input, Output, Attack, Release, Ratio, Blend

#### DY-03 Studio Compressor (VCA, transparent) — 🟡 Should have
- **Sound:** Clean, precise control; you hear more consistent levels, not "compression".
- **Used by:** session cleans, acoustic DI, jazz, recording via USB.
- **CPU:** Low (~3 ticks) · **Memory:** < 100 B (+ ~2 KB if 2 ms lookahead)
- **Primitives:** `ENV` (RMS/peak blend), `GC` (threshold, ratio 1–20, knee 0–12 dB), `MIX` VCA, `BQ` (sidechain HPF), optional `DL` (lookahead), `MIX` blend
- **Params:** Threshold, Ratio, Attack, Release, Knee, Makeup
- **Status:** the stock CMP node "Studio Comp" exists (platform ref §3.2). This is the higher-quality, stereo-capable replacement.

#### DY-04 Noise Gate (improved) — 🔴 Must have
- **Sound:** Silence between notes with no choppy tails. Essential for high-gain NAM captures.
- **Used by:** metal and djent (ISP Decimator / Fortin Zuul style), any high-gain rig.
- **CPU:** Low (~1.5 ticks mono) · **Memory:** ~1 KB (with 1 ms lookahead)
- **Primitives:** `ENV` (fast peak), `GC` (expander mode: threshold + **hysteresis** + range), `ENV` (hold/release smoothing), optional `DL` lookahead, `MIX` VCA
- **Params:** Threshold, Release, Hold, Range (depth), Hysteresis (advanced)
- **Note:** best placed *before* drives/NAM. A "key from input, gate after NAM" mode (detector before, VCA after) is the Decimator-G-String trick. It needs a **cross-slot sidechain**: an executor feature letting one graph read another slot's input.

#### DY-05 Limiter (brick wall) — 🟡 Should have
- **Sound:** Invisible unless you hit it. Stops sudden peaks from clipping the output or the USB recording.
- **Used by:** live and recording safety, acoustic DI, headphone practice.
- **CPU:** Low (~3 ticks stereo) · **Memory:** ~1 KB (1–2 ms lookahead)
- **Primitives:** `DL` (lookahead), `ENV` (peak, stereo-linked), `GC` (∞:1, ceiling), `MIX` VCA
- **Params:** Ceiling, Release, Input gain
- **Note:** V5 already has a protective ceiling (`mpp_output_protect`, platform ref §6 clipping indicator), so this is a musical limiter, not a safety device.

#### DY-06 Sidechain Pump / Rhythmic Ducker — 🟢 Nice to have
- **Sound:** The EDM "breathing" effect: volume ducks on every beat and swells back.
- **Used by:** EDM-crossover guitar, synthwave, modern pop production.
- **CPU:** Low (~1 tick) · **Memory:** < 50 B
- **Primitives:** `CLK` → `LFO` (one-shot ramp curve per beat), `MIX` VCA
- **Params:** Division, Depth, Release curve, Offset (swing)
- **Note:** there is no external sidechain input, so the pump is tempo-driven, not kick-driven.

#### DY-07 Auto-Swell (Slow Gear-style) — 🟢 Nice to have (the one you didn't know you needed)
- **Sound:** Removes the pick attack and fades each note in, like a violin or a volume-knob swell.
- **Used by:** Roy Buchanan-style volume swells, ambient pads (into delay + reverb), country pedal-steel imitations.
- **CPU:** Low (~1.5 ticks mono) · **Memory:** < 50 B
- **Primitives:** `ENV` (onset detect) → retriggered ramp (`LFO` one-shot mode) → `MIX` VCA
- **Params:** Sensitivity, Attack (swell time 50 ms–2 s), Curve

---

## 7. EQ / Tone Shaping (7 variants)

All EQs are cheap. The value is in good voicing and UI (curve display), not DSP.

#### EQ-01 Parametric EQ — 🔴 Must have
- **Sound:** Surgical: notch a boxy 400 Hz, add 3 kHz presence. This is what makes every NAM capture usable.
- **Used by:** everyone.
- **CPU:** Low (~2 ticks for 4 bands stereo; platform ref §6) · **Memory:** < 100 B
- **Primitives:** `BQ`×4–6 (bell / shelf), plus `BQ` HPF + LPF bands
- **Params:** per band Freq / Gain / Q (4 bands), Low cut, High cut
- **Status:** planned as **native EQ type 5** (platform ref §6, p[36..47]). The graph version is only needed for 6 bands, or for PEQ in a slot other than node 4.

#### EQ-02 Graphic EQ — 🟡 Should have (stock exists)
- **Sound:** Fixed-band sliders (MXR 10-band / Boss GE-7). Fast, visual tone sculpting and a classic solo boost.
- **Used by:** Zakk Wylde-style mid boost, cover-band quick fixes.
- **CPU:** Low (~4 ticks for 10 bands stereo) · **Memory:** < 100 B
- **Primitives:** `BQ`×7–10 (constant-Q bells), `MIX` (level)
- **Params:** 7 or 10 band gains, Level
- **Status:** stock EQ types 1 and 3 exist on node 4. Build the graph only if it's needed in another slot.

#### EQ-03 Tilt EQ — 🟡 Should have
- **Sound:** One knob that tilts the whole tone darker or brighter around a pivot. The fastest "fix" control there is.
- **Used by:** mixing engineers; ideal for the AI's "a bit brighter / warmer" feedback chips.
- **CPU:** Low (~1 tick) · **Memory:** < 50 B
- **Primitives:** `BQ`×2 (complementary low and high shelves), `MIX`
- **Params:** Tilt (±6 dB), Pivot frequency (300 Hz–3 kHz)

#### EQ-04 High-Pass / Low-Pass Filter — 🔴 Must have
- **Sound:** Removes rumble and boom below, or fizz and hiss above, cleanly and steeply.
- **Used by:** everyone, especially high-gain (low-cut tightens) and fizz control after NAM (high-cut).
- **CPU:** Low (~2 ticks at 24 dB/oct both) · **Memory:** < 50 B
- **Primitives:** `BQ`×1–4 per side (12/24/36/48 dB/oct Butterworth/LR)
- **Params:** Low cut freq, Low slope, High cut freq, High slope
- **Status:** stock EQ type 4 (V5 cut EQ, platform ref §2.1) exists on node 4 with fixed slope.

#### EQ-05 Presence Boost — 🟢 Nice to have
- **Sound:** Adds upper-mid "sparkle" and cut (2–5 kHz) like an amp's presence knob. Makes a dull capture speak.
- **Used by:** the classic amp-tech trick; useful on dark NAM captures and for acoustic.
- **CPU:** Low (~0.5 tick) · **Memory:** < 50 B
- **Primitives:** `BQ` (wide high-shelf/bell), `MIX`
- **Params:** Amount, Frequency, Width

#### EQ-06 Low-End Sculptor — 🟡 Should have
- **Sound:** Removes sub-bass mud while adding a controllable "thump" just above it, so you get tight but heavy. Essential for small speakers and full mixes.
- **Used by:** metal and modern rock players, bassists, anyone using a 2×4" speaker amp at volume.
- **CPU:** Low (~1.5 ticks) · **Memory:** < 50 B
- **Primitives:** `BQ` (steep HPF 30–120 Hz), `BQ` (resonant bell above HPF), `ENV` (optional dynamic: thump only on attacks), `MIX`
- **Params:** Cut, Weight (bump gain), Weight freq, Dynamic

#### EQ-07 Dynamic De-Harsh EQ — 🟢 Nice to have (the one you didn't know you needed)
- **Sound:** Cuts ice-pick harshness (2–5 kHz) **only** on hard pick attacks or loud notes, so soft playing stays bright.
- **Used by:** studio de-essing technique applied to guitar; ideal for bright NAM captures and single coils.
- **CPU:** Low (~3 ticks) · **Memory:** < 100 B
- **Primitives:** `BQ` (sidechain band-pass), `ENV`, `GC`, `BQ` (bell whose gain is driven by `GC`), `MIX`
- **Params:** Frequency, Threshold, Max cut, Speed

---

## 8. Pitch / Harmony (6 variants + shimmer cross-reference)

**Critical constraint:** the only pitch core in firmware today is **monophonic** (YIN-guided grain shifter,
`fx_blocks.cpp`). Single notes are fine. Chords warble and smear. Effects are marked accordingly.

#### PT-01 Polyphonic Pitch Shifter — 🟡 Should have — ⚠️ native `PS` upgrade required
- **Sound:** Shifts everything you play, chords included, up or down by semitones. Virtual capo or drop tuning.
- **Used by:** drop-tuning without retuning (DigiTech Drop / Whammy DT), singers' key changes, cover bands.
- **CPU:** High (~25–40 ticks, estimate for a native frequency-domain or polyphonic time-domain shifter; unmeasured) · **Memory:** ~64–200 KB (T1)
- **Primitives:** `PS` **(poly mode, new native code)**, `BQ`, `MIX`
- **Params:** Shift (±24 semitones), Fine (cents), Mix, Tracking/Latency mode
- **Why native:** see §11.1, item 1.

#### PT-02 Intelligent Harmonizer — 🟢 Nice to have — ⚠️ native support required
- **Sound:** Adds a harmony voice (3rd, 5th, 6th, octave) that follows the **key and scale**, so the intervals stay musically correct as you play.
- **Used by:** twin-lead harmonies (Thin Lizzy / Iron Maiden-style), Steve Vai-style Eventide H3000 sounds, country harmony leads.
- **CPU:** Medium–High (~15–25 ticks mono for 1 voice with the existing `PS` + detector; more per voice) · **Memory:** ~32 KB (T1)
- **Primitives:** `PS` (detector output + per-note ratio input: needs a new **scale-quantize** mode), `MIX`, `BQ`
- **Params:** Key, Scale (major/minor/modes), Interval, Voice level, Mix
- **Works for:** single-note lines only (mono core). That is the main use case, so this is acceptable.

#### PT-03 Whammy (expression pitch bend) — 🟡 Should have
- **Sound:** Sweep pitch up or down with an expression pedal: dive bombs, octave screams, "Killing in the Name" squeals.
- **Used by:** Tom Morello, Jack White, Jonny Greenwood-style experiments.
- **CPU:** Medium (~7 ticks mono) · **Memory:** ~16 KB (T1)
- **Primitives:** `PS` (target ratio driven by expression / app slider / `LFO` "auto-whammy"), ratio slew, `MIX`
- **Params:** Interval range (e.g. +1 oct, −1 oct, +2 oct), Position (expression), Mix, Glide speed
- **Note:** single-note use is excellent; chords warble (the real Whammy also has a separate "chords" mode). Expression input: the Space has 2 TRS footswitch jacks (FIRMWARE-HANDOFF §hardware). Whether they read a continuous expression pedal is **unknown — we need to check the RE**. App-slider control works regardless.

#### PT-04 Octave Up (Octavia-style) — 🟢 Nice to have
- **Sound:** A ringing, sitar-like upper octave fused with fuzz, strongest above the 12th fret.
- **Used by:** Jimi Hendrix ("Purple Haze" solo, Octavia), Jack White, garage fuzz.
- **CPU:** Low (~3 ticks mono) · **Memory:** < 1 KB
- **Primitives:** `BQ`, `OS`[`WS` **full-wave rectifier** curve → `WS` fuzz], `BQ`, `MIX`
- **Params:** Octave (level), Fuzz, Tone, Volume
- **Note:** this is an analog rectifier effect, not a pitch shifter. It is fully graph-compatible and works on chords (messily, as in the original).

#### PT-05 Octave Down — 🟡 Should have
- **Sound:** A deep sub-octave beneath your note: instant bass line or huge riff.
- **Used by:** Jack White ("Seven Nation Army" is a DigiTech Whammy set one octave down), Royal Blood-style riffing, doom.
- **CPU:** Low (~3 ticks mono, analog-divider mode) or Medium (~6 ticks, `PS` mode) · **Memory:** < 1 KB / ~16 KB
- **Primitives:** analog mode (Boss OC-2-style): `BQ` LPF → `SH` (comparator flip-flop divider) → `MIX` multiply with `ENV` → `BQ`. Pitch mode: `PS` at −12.
- **Params:** Sub level, Sub-2 level (−2 oct, analog mode), Dry, Tone, Mode (Analog / Pitch)
- **Note:** both modes are single-note only. A polyphonic octave (EHX POG-style) needs PT-01's native core.

#### PT-06 Detune / Doubler — 🟡 Should have
- **Sound:** A subtle micro-pitch thickener: a "second guitarist" playing the same part, slightly out of tune and out of time.
- **Used by:** the Eventide H3000 micro-pitch sound on 80s/90s rack rigs, double-tracked rhythm guitars, Edge-style widening.
- **CPU:** Low (~2 ticks stereo) · **Memory:** ~16 KB (T1)
- **Primitives:** `DL` (2 slowly-ramping taps = ±5–15 cents via sawtooth delay modulation with crossfade), `LFO`/`NZ`, `MIX` (pan L/R)
- **Params:** Detune (cents), Delay (0–40 ms), Width, Mix
- **Note:** this uses delay modulation, not `PS`, so it works fine on chords.

Shimmer Reverb: see RV-07.

---

## 9. Spatial / Special (6 variants)

#### SP-01 Stereo Widener — 🟡 Should have
- **Sound:** Makes the (mono) amp sound spread across both speakers or headphones.
- **Used by:** headphone and USB recording, ambient players, anyone who wants the Space to sound bigger.
- **CPU:** Low (~1.5 ticks) · **Memory:** ~4 KB (Haas delay)
- **Primitives:** `MIX` (M/S matrix), `DL` (Haas 5–25 ms on the side signal), `BQ` (side HPF, keeps lows mono), `MIX`
- **Params:** Width, Haas time, Low mono freq
- **Note:** post-amp only. Mono-compatible design (side-HPF) keeps it safe when summed.

#### SP-02 Dimension Chorus (SDD-320 / Dimension D-style) — 🟡 Should have
- **Sound:** A very subtle, almost subliminal widening and thickening: chorus without the wobble.
- **Used by:** 80s L.A. session cleans, keys and vocals; anyone who finds chorus "too much".
- **CPU:** Low (~3 ticks) · **Memory:** ~8 KB (T1)
- **Primitives:** `DL` (2 short taps, anti-phase triangle `LFO`, cross-mixed L/R), `BQ`×2 (BBD band-limit), `MIX`
- **Params:** Mode (1–4, the classic preset buttons), Mix

#### SP-03 Freeze / Infinite Sustain — 🟢 Nice to have
- **Sound:** Hit a button and the current note or chord sustains forever as a pad (E-Bow-like), while you play over it.
- **Used by:** ambient and worship pads, EHX Freeze / Superego-style; E-Bow tones (Big Country, Daniel Lanois-style).
- **CPU:** Low (~4 ticks, granular) · **Memory:** ~400 KB (2 s stereo capture, T2)
- **Primitives:** `DL` (capture), `SEG` (looped multi-grain read with randomised start, `NZ`, Hann crossfades), `BQ`, `ENV` (auto-capture on attack), `MIX`
- **Params:** Mode (latch / momentary / auto), Fade-in, Fade-out, Grain smoothness, Level
- **Quality note:** a granular freeze is good on sustained notes and audibly "grainy" on complex chords. A spectral (FFT) freeze is smoother but native-only (§11.1).

#### SP-04 Stutter / Slicer — 🟢 Nice to have
- **Sound:** Rhythmic chopping or repeated micro-loops synced to tempo: glitch, kill-switch effects, buffer repeats.
- **Used by:** Tom Morello and Buckethead (kill-switch stutter), glitch and electronic guitar.
- **CPU:** Low (~2 ticks) · **Memory:** ~200 KB (1 s stereo buffer for repeat mode, T2)
- **Primitives:** `CLK`, pattern sequencer (`LFO` step mode, 16-step pattern in graph data), `MIX` VCA (slice mode); `DL` + `SEG` (repeat/retrigger mode)
- **Params:** Division, Pattern, Depth, Mode (slice / repeat), Smoothing

#### SP-05 Looper (improved) — 🟡 Should have — ⚠️ native required
- **Sound:** Record a phrase, loop it, overdub, undo; solo over yourself.
- **Used by:** Ed Sheeran-style live looping, practice.
- **CPU:** Low (~3 ticks) · **Memory:** 60 s mono int16 ≈ 5.8 MB (T2)
- **Primitives:** `DL`/`SEG` for audio, **but the transport is native** (§11.1, item 4)
- **Params:** Rec/Play/Overdub, Undo, Level, Length, Quantize to tempo
- **Status:** the stock looper (`0x13f48`) is not called on V5 (platform ref §3.6). Re-enabling it is an RE spike (BUILD-PLAN looper row). A native looper module that borrows SDRAM is the alternative.

#### SP-06 Live Reverse — 🟢 Nice to have
- **Sound:** Your playing comes out backwards in chunks, fully wet, with no repeats. It sounds like a reversed tape solo.
- **Used by:** psychedelic and shoegaze experiments.
- **CPU:** Low (~3 ticks) · **Memory:** ~400 KB (T2)
- **Primitives:** `DL`, `SEG` (reverse windows, 2 overlapping), `MIX`
- **Params:** Window length, Crossfade, Mix
- **Note:** this is DL-07 with feedback 0 and mix 100 %. It ships as a preset of that graph, listed separately for discoverability.

---

## 10. Amp / Speaker Simulation (4 variants, supplementary to NAM)

#### AS-01 Acoustic Simulator — 🟡 Should have
- **Sound:** Turns a magnetic-pickup electric into a convincing strummed acoustic for the "unplugged" song in a set.
- **Used by:** cover and worship bands (Boss AC-3 / Fishman Aura-style), one-guitar gigs.
- **CPU:** Low (~4 ticks mono) · **Memory:** < 1 KB
- **Primitives:** `BQ`×6–8 (pickup-to-body correction: cut the 2–4 kHz pickup resonance, add body resonances ~100–250 Hz and top-end "air"), `DY-03`-style light compression (`ENV`/`GC`/`MIX`), `MIX`
- **Params:** Body (Dreadnought / Jumbo / Parlour), Top (air), Body resonance, Compression, Level
- **Best result:** combine with NAM bypassed **and** the stock cab node 9 loaded with an acoustic body IR (G-HBIRD, G-J15, M-D45; platform ref §5 cab list 32–34). The graph handles pickup correction; the IR handles the body.

#### AS-02 12-String Simulator — 🟢 Nice to have — ⚠️ quality depends on native poly `PS`
- **Sound:** The jangle of a 12-string: an octave course on the low strings plus a slightly detuned unison.
- **Used by:** the Byrds / Roger McGuinn (Rickenbacker 12), Tom Petty, Led Zeppelin ("Stairway"), "Hotel California" intro.
- **CPU:** Low (~6 ticks) with PT-06 doubler only; High (~30 ticks) with poly octave
- **Memory:** ~32 KB (T1)
- **Primitives:** PT-06 detune/doubler (unison course) + `PS` +12 (octave course) + `BQ` (octave path HPF: only the low strings have octave courses, approximated by a crossover) + `MIX`
- **Params:** Octave level, Detune, Delay (strum offset), Tone
- **Honest:** strummed chords are this effect's whole purpose. With the **mono** `PS` the octave course warbles. Ship the doubler-only "jangle" variant first, and the octave version only after PT-01.

#### AS-03 Speaker Cab Simulator — 🟡 Should have — ⚠️ use the stock cab node
- **Sound:** The speaker and mic colour that turns a raw amp into a "recorded" sound, for USB/headphones or a capture without a cab.
- **Used by:** direct recording; amp-only (non "amp-cab") NAM captures.
- **CPU:** stock node 9 (unmeasured) or a graph `FIR` ~8–10 ticks for 1024 taps mono (direct form)
- **Memory:** 4 KB per 1024-tap IR (float)
- **Primitives:** **stock cab node 9** (34 factory IRs; 20 user slots 35–54, but V5 saves only ≤ 34, platform ref §2.3) **or** `FIR` (≤ 256 taps, "tone-cab" quality) + `BQ`×4
- **Params:** IR select, Low cut, High cut, Mic position (graph version: `BQ` tilt), Level
- **Recommendation:** don't build a graph cab. Raise the V5 cab limit to 54 (AI-TONE-GENERATION step 7) and use IR uploads. The graph `FIR` exists only for a second cab (stereo dual-cab) or for body IRs placed elsewhere.

#### AS-04 Pickup Simulator — 🟢 Nice to have (the one you didn't know you needed)
- **Sound:** Makes single coils sound fatter (humbucker-like) or humbuckers sound glassier (single-coil-like); also smooths harsh piezo pickups.
- **Used by:** players with one guitar covering many songs; acoustic-electric players with quacky piezos.
- **CPU:** Low (~2 ticks mono) · **Memory:** < 100 B
- **Primitives:** `BQ`×3–4 (inverse of source pickup resonance, target pickup resonance peak and Q), `MIX`
- **Params:** Source (SC / HB / P90 / Piezo), Target (SC / HB / P90), Amount, Resonance
- **AI hook:** the AI already knows the user's guitar and pickups (profile). It can auto-insert this to match a reference tone recorded on a different pickup type.

---

## 11. Answers to the four questions

### 11.1 Which effects are NOT compatible with the primitive-graph approach?

"Compatible" means: buildable entirely from the primitive table (§1) with acceptable quality and bounded CPU.

| # | Effect | Verdict | Why |
|---|---|---|---|
| 1 | **PT-01 Polyphonic Pitch Shifter** (and poly modes of PT-03 Whammy, PT-05 octave, AS-02 12-string) | **Needs new native code** (a poly `PS` mode) | Polyphonic shifting needs a phase vocoder or multi-band transient-aware resynthesis. That is hundreds of lines of tightly optimised code with FFT. It is not expressible as wiring of biquads and delays. There is also a structural problem: FFT work arrives in **bursts** (e.g. one 1024-point FFT every 256 samples), but this engine runs every 8 samples with a hard per-block latch at 150 ticks. A native implementation must **amortise FFT stages across ~32 callbacks**, and only native code can schedule that. |
| 2 | **PT-02 Harmonizer** | Graph-compatible **only after** a native `PS` extension | The graph can wire it. But the *key-aware interval* logic (detected pitch → scale degree → ratio) has to live inside `PS` as a new "scale-quantize" mode, because a graph can't express table logic on a detected frequency. |
| 3 | **SP-03 Freeze, spectral version** | Native only | FFT freeze has the same burst-scheduling issue as #1. The **granular** freeze in SP-03 *is* graph-compatible and is what this spec ships. |
| 4 | **SP-05 Looper** | **Native module** (audio buffers can use graph primitives) | A looper is a state machine: record / play / overdub / undo / redo, footswitch handling, loop-length quantise, persistence across preset changes, and coexistence with the stock looper SysEx 0x18 and CC 81 (platform ref §1.6.3, §1.7). A per-block data graph has no event/state model. It must also survive preset recall, while graphs are per-slot and get reset on recall. |
| 5 | **AS-03 Cab Sim with long IRs** | Use the **existing native stock cab node 9** | A 1024–4096-tap IR costs 8–40 ticks as a direct `FIR`. Efficient long convolution needs partitioned FFT convolution, which has the burst issue again. The stock node already does this job. |
| 6 | **Cross-slot sidechains** (DY-04 "key from input" gate mode; any ducker keyed off another point in the chain) | Needs a small **executor feature**, not native DSP | One graph must read a tap from another chain position. That is an executor routing feature, not a primitive. |
| 7 | **Anything needing sub-1 ms feedback across nodes** (flanger, phaser feedback, comb/Karplus resonators) | Compatible **only** with internal-feedback primitives | Inter-node feedback costs 8 samples per loop (§1). Already handled by putting feedback inside `DL`, `APC` and `SVF`. Listed because a naive graph author would get it wrong. The graph validator should reject inter-node feedback loops shorter than ~2 ms. |
| 8 | **Expression-pedal-driven effects** (PT-03 Whammy, wah) | Graph-compatible; **input path unknown** | The graph can take a control input. Whether the Space's TRS jacks deliver a continuous expression value is **unknown — we need to check the RE** (CC 75 "PEDAL" is ignored by the firmware, platform ref §1.7). App-slider and `LFO` control work regardless. |

Everything else in this catalog (all reverbs, all delays, all drives, all modulation, all dynamics, all EQ,
PT-03/04/05/06, SP-01/02/03-granular/04/06, AS-01/04) is graph-compatible.

### 11.2 Realistic total library size

**Graph descriptor size, estimated from a node/edge encoding** (node record ~12 B: type, id, 4–6 × 16-bit params;
edge ~3 B; user-knob mapping ~8 B each; header ~32 B):

| Effect class | Example | Nodes / edges | Descriptor size | Optional tables | Total |
|---|---|---|---|---|---|
| Simple | Tremolo, Boost, Tilt EQ | 3–5 / 4–6 | ~100 B | — | ~0.1 KB |
| Typical | Chorus, Tape delay, Opto comp | 8–12 / 12–18 | ~250 B | — | ~0.25 KB |
| Drive | TS, Klon, Muff | 8–14 / 12–20 | ~250 B | waveshaper curve 0.5–1 KB | ~0.8–1.3 KB |
| Reverb | Hall, Plate, Spring | 20–35 / 30–50 | ~500–700 B | ER tap table ~100 B | ~0.6–0.8 KB |
| FIR-bearing | AS-03 graph cab | 4 / 4 | ~100 B | 1 KB (256 taps f32) | ~1.1 KB |

**Catalog: 78 effects** (14 + 8 + 14 + 12 + 7 + 7 + 6 + 6 + 4, cross-references excluded). Average ≈ **450 B**
including tables. Whole catalog ≈ **35 KB** of graph data.

Your 300-byte question, answered directly:
- **16 MB SDRAM ÷ 300 B = 55,924 graphs.** That number is real but irrelevant. SDRAM is **volatile** (cleared at
  every boot) and is needed as the **buffer pool** for delay, reverb and looper memory. Graph descriptors should
  never be "stored" there; they're loaded into it.
- **On the amp, graphs must persist in flash** so that preset recall from the hardware button works with the phone
  absent:
  - 16 KB free region (`0x303A0000`–`0x303A4000`): **~50 graphs** at 300 B, ~35 at 450 B
  - Retired model-16 region (~217 KB, pending the platform-ref §4.5 audit): **~700 graphs** at 300 B, ~480 at 450 B
  - Per-preset record spare: **340 B**, not enough for 9 inline graphs. Presets should store **references**:
    9 × (graph hash 4 B + slot 1 B + ~8 knob bytes) ≈ 120 B, which fits in the 340 B extension.
  - Recommendation: a content-addressed **graph cache** in flash (hash → descriptor), with presets referencing
    hashes. The app re-sends any missing graph on save.
- **SDRAM buffer budget** (what 16 MB really buys), a worst-case "everything on" preset:

  | Item | Size |
  |---|---|
  | Tape delay, 2.5 s stereo f32 | 0.96 MB |
  | Second delay (ping-pong 2 s) | 0.77 MB |
  | Cathedral tail + 1 s pre-delay | 1.2 MB |
  | Freeze capture 2 s stereo | 0.4 MB |
  | Looper 60 s mono int16 | 5.8 MB |
  | **Total** | **≈ 9.1 MB of 16 MB**, leaving room for the stock-owned region (extent: needs RE, §0.3) |

- **Phone storage:** ~35 KB of graphs + ~3 KB of metadata per effect (name, description, artist tags, parameter
  labels/units/curves, 3–5 factory presets, AI vocabulary) ≈ **0.3 MB for the full catalog**, excluding artwork.
  Even a 1,000-effect community store is ~3–4 MB. **Storage is a non-issue on both ends.**
- **Transfer time:** at ~3.1 kB/s BLE with pack7 overhead (+1/7), a 300 B graph is one N frame (≤ 330 B), about
  **0.15–0.3 s** including the round trip. A 1.3 KB drive with its curve is about 0.6 s. Loading a full 9-slot
  preset of new graphs is under 5 s, worst case.

### 11.3 AI Minimum Viable Library (20 effects)

Selection rule: cover the effects named in the 40-tone eval suite (AI-TONE-GENERATION §Eval) and the common
genre signatures. Rely on existing native and stock blocks where their quality is acceptable. Validate against the
demand log before building (§0.4).

| # | ID | Effect | Why it's in the MVL |
|---|---|---|---|
| 1 | DY-04 | Noise Gate | Every high-gain prompt |
| 2 | DY-01 | Optical Comp | Clean pop, funk, country, ballad leads |
| 3 | DY-02 | FET Comp | Chicken-pickin', funk squish: the two biggest "compressor" prompts |
| 4 | DR-02 | Klon-style | "Transparent overdrive" / "light boost": the most-requested modern pedal; also covers clean boost |
| 5 | DR-03 | Tube Screamer | Blues, SRV, Mayer, metal tightening |
| 6 | DR-05 | RAT | Grunge, punk, alt-rock distortion |
| 7 | DR-10 | Big Muff | Gilmour, Corgan, Jack White, stoner/doom |
| 8 | DR-11 | Fuzz Face | Hendrix, classic-rock fuzz |
| 9 | EQ-01 | Parametric EQ (with HP/LP bands) | Every refinement chip ("less boxy", "more bite"); covers EQ-04 |
| 10 | MD-01 | Stereo Chorus | 80s cleans, Nirvana, Police, Frusciante |
| 11 | MD-02 | Phaser | EVH, 70s rock, funk (native Plan A acceptable) |
| 12 | MD-03 | Tremolo | Surf, Marr, Americana (native acceptable; graph adds sync) |
| 13 | MD-05 | Uni-Vibe | Hendrix, Trower, SRV, Gilmour |
| 14 | MD-06 | Rotary | Clapton "Badge", SRV "Cold Shot", organ-style prompts |
| 15 | DL-01 | Tape Echo (+ slapback preset) | Vintage delay, rockabilly/country slapback, dub |
| 16 | DL-02 | Digital Delay (+ dotted-eighth and ping-pong presets) | Edge/U2, worship, modern lead delay |
| 17 | RV-01 | Room | "A bit of room": the most common reverb request |
| 18 | RV-03 | Plate | Studio sheen; most "classic record" references |
| 19 | RV-02 | Hall | Gilmour, ballads, ambient |
| 20 | RV-04 | Spring | Surf, Fender cleans, rockabilly, reggae |

Covered at launch by **existing native or stock** blocks, outside the 20: Flanger, Vibrato, AutoWah (FX A/B),
Shimmer (stock RVB 5), Studio Comp (stock CMP 3), Graphic and cut EQ (node 4), Cab IR (node 9).

Genre coverage check:

| Genre / archetype | Chain (MVL IDs) | Covered? |
|---|---|---|
| Blues (SRV, Mayer) | Gate → Opto → TS → NAM clean/crunch → PEQ → Spring/Room | ✅ |
| Classic rock (Hendrix, Page) | Fuzz Face / Uni-Vibe → NAM Plexi → Tape → Room | ✅ |
| Country / chicken-pickin' | FET → Klon → NAM Fender → Tape (slapback) → Spring | ✅ |
| Metal / modern high gain | Gate → TS → NAM high-gain → PEQ → Digital → Room/Hall | ✅ |
| Grunge / alt | RAT or Muff → NAM → Chorus → Room | ✅ |
| Psych / 70s | Uni-Vibe, Phaser, Fuzz, Rotary → Tape → Plate | ✅ |
| 80s clean / new wave | Comp → NAM clean → Chorus → Digital → Plate/Hall | ✅ |
| U2 / worship / ambient | Klon → NAM → Digital (dotted-eighth) → Hall (+ stock Shimmer) | ✅ (shimmer via stock) |
| Funk | FET → AutoWah (native) → NAM clean → Room | ✅ |
| Surf | NAM Fender → Tremolo → Spring (high mix) | ✅ |
| Jazz | Opto (light) → NAM clean → PEQ → Room | ✅ |
| Acoustic (DI/mic) | Opto → PEQ → stock acoustic IR → Room/Plate | ✅ |
| Lo-fi / experimental / pitch | Bitcrusher, Ring mod, Whammy, Octave | ❌ deliberately excluded (long tail, < 10 % of prompts) |

The first five to add after launch, in order: **RV-07 Shimmer (graph), PT-05 Octave Down, DL-03 Analog Delay,
DY-05 Limiter, AS-01 Acoustic Sim.**

### 11.4 Where will primitive graphs be noticeably worse than native code? (honest answer)

| Area | Quality gap vs. best native | Why | Mitigation |
|---|---|---|---|
| **Polyphonic pitch** (PT-01, chord use of PT-03/05, AS-02) | **Large**, unusable on chords with today's mono core | No poly `PS` exists; it can't be composed from primitives | Native poly `PS` mode (§11.1 #1). Until then, market these as single-note effects. |
| **Fuzz / drive "feel"** (DR-11 most, DR-10, DR-04) | **Moderate**, perceptible to experienced players | A static waveshaper plus filters (Wiener-Hammerstein) misses some circuit memory: bias drift, sag interacting with frequency, the germanium "spit". The Fuzz Face's volume-knob cleanup depends on pickup impedance, which can't be reproduced after the ADC by *any* digital method, native included. | `ENV`-driven bias and sag get ~80–90 % of the way. The NAM pedal slot (platform ref §6) is the route to truly accurate pedals: a 2nd NAM is impossible, but Option A swaps NAM into the drive slot. |
| **Aliasing in all drives** | **Large if `OS` is missing; negligible with it** | High-gain waveshaping at 48 kHz folds harmonics back as inharmonic fizz | `OS` is mandatory (§1). This is the single most important primitive for drive quality. |
| **Amp-in-a-box drives** (DR-06–DR-09) | **Moderate vs. NAM captures of the same amp** | A 3-stage waveshaper amp model is a 2000s-era technique; NAM is far better at amps | Position them as pedals in front of a clean NAM capture, not amp replacements |
| **Dense modulated reverbs** (RV-08, RV-14) | **Small** in sound; **CPU cost is the gap** | Equal in principle (the graph runs the same maths), but per-node dispatch (~0.05 tick × 30+ nodes) and the lack of hand-fused loops cost ~15–25 % more CPU than a hand-optimised native reverb | Fused primitives (`MTX`, `APC`, `DL` with internal feedback); keep tanks in T1 |
| **Spring reverb** (RV-04) | **Small–moderate** | Real springs have non-linear, amplitude-dependent behaviour (the "crash" when kicked) that's hard to express | `SAT` in the tank + `ENV`-modulated dispersion. Acceptable. |
| **Granular freeze** (SP-03) | **Moderate** on chords | Grains audibly loop on complex material; spectral freeze is smoother | Ship granular; spectral is native-only |
| **Through-zero flanging** | **Small** | Needs two synchronised modulated delays crossing each other within one sample; possible inside one `DL` node but not across nodes | Implement as a `DL` mode if wanted |
| **Everything else** (EQ, compressors, gates, chorus, tremolo, delays, plate/hall/room) | **Effectively none** | These effects *are* compositions of biquads, delays, envelopes and VCAs. A graph runs the same arithmetic as a native implementation. | — |

Bottom line: for ~85 % of this catalog, graph versions are indistinguishable from native. The real gaps are
polyphonic pitch (needs native), circuit-accurate fuzz (needs NAM pedal captures), and aliasing (fixed by `OS`).

---

## 12. CPU reality check: typical chains

NAM at ≈ 55 ticks (platform ref §3.5; unmeasured on hardware, U12). The ToneCompiler limit is 135 total. The
stock cab IR node and the global EQ also cost ticks; **both are unmeasured** (AI-TONE-GENERATION step 5).

| Preset | Effects (graph ticks) | Effects total | + NAM | Verdict |
|---|---|---|---|---|
| Blues | Gate 1.5 · Opto 3 · TS 5 · PEQ 2 · Spring 12 | 23.5 | ≈ 79 | ✅ Lots of headroom |
| Country | FET 3 · Klon 6 · Slapback 2 · Spring 12 | 23 | ≈ 78 | ✅ |
| 80s clean | Studio comp 3 · Chorus 3 · Digital 2.5 · Dense Hall 22 | 30.5 | ≈ 86 | ✅ |
| Ambient | Opto 3 · Klon 6 · Chorus 3 · Dotted-eighth 4 · Shimmer 25 | 41 | ≈ 96 | ✅ Under 135; above the latch-margin comfort zone if NAM is heavier than estimated |
| Psych | Fuzz Face 6 · Uni-Vibe 4 · Rotary 10 · Tape 5 · Plate 10 | 35 | ≈ 90 | ✅ |
| Overloaded | Recto 16 · Plexi 12 · Rotary 10 · Multi-tap 7 · Shimmer 25 · Dense Hall 22 | 92 | ≈ 147 | ❌ Over the compiler cap, 3 ticks from the latch. The compiler must reject it and the AI simplifies. |

Takeaway: with this catalog's costs, **any realistic one-of-each chain fits**. Only stacking two heavy reverbs
(or reverb + shimmer) plus amp-in-a-box drives breaks the budget. That's exactly what the CPU meter is for.

---

## 13. Priority Summary

### 13.1 Must-have effects: the first build batch

| # | ID | Effect | Ticks (est.) | Memory | Status |
|---|---|---|---|---|---|
| 1 | DY-04 | Noise Gate (improved) | 1.5 | ~1 KB | New graph |
| 2 | DY-01 | Optical Compressor | 3 | < 100 B | New graph |
| 3 | DY-02 | FET Compressor | 3 | < 100 B | New graph |
| 4 | DR-01 | Clean Boost | 1.5 | < 100 B | New graph |
| 5 | DR-02 | Transparent OD (Klon-style) | 6 | < 2 KB | New graph |
| 6 | DR-03 | Tube Screamer-style | 5 | < 2 KB | New graph |
| 7 | DR-05 | RAT-style | 6 | < 2 KB | New graph |
| 8 | EQ-01 | Parametric EQ | 2 | < 100 B | **Native EQ type 5 planned** (platform ref §6) |
| 9 | EQ-04 | High/Low-Pass | 2 | < 50 B | New graph (stock type 4 exists on node 4 only) |
| 10 | MD-01 | Stereo Chorus | 3 | ~16 KB | New graph (upgrade of FX A/B mode 3) |
| 11 | MD-02 | Phaser | 3 | < 100 B | **Native exists** (Plan A, after bug fix) |
| 12 | MD-03 | Tremolo | 1 | < 50 B | **Native exists** (Plan A / FX A/B) |
| 13 | DL-01 | Tape Echo | 5 | ~1 MB SDRAM | New graph |
| 14 | DL-02 | Digital Delay | 2.5 | ~1.5 MB SDRAM | New graph |
| 15 | DL-03 | Analog Delay | 4 | ~0.4 MB SDRAM | New graph |
| 16 | RV-01 | Room | 7 | ~40 KB | New graph |
| 17 | RV-02 | Hall | 12 | ~250 KB | New graph |
| 18 | RV-03 | Plate | 10 | ~120 KB | New graph |
| 19 | RV-04 | Spring | 12 | ~60 KB | New graph |

That's **19 must-haves: 16 new graphs, plus 3 that already exist or are planned natively.** Before any of these
graphs, the firmware must provide the primitives they need: `DL`, `BQ`, `AP`, `LFO`, `ENV`, `WS`, `SAT`, `MIX`,
plus the proposed **`OS`, `MTX`, `APC`, `NZ`, `GC`, `CLK`**. `SEG`, `SH`, `SVF` and `FIR` wait for batch 2;
poly `PS` waits for batch 3.

### 13.2 The AI minimum viable library (20)

DY-04 Gate · DY-01 Opto · DY-02 FET · DR-02 Klon · DR-03 TS · DR-05 RAT · DR-10 Muff · DR-11 Fuzz Face ·
EQ-01 PEQ · MD-01 Chorus · MD-02 Phaser · MD-03 Tremolo · MD-05 Uni-Vibe · MD-06 Rotary · DL-01 Tape ·
DL-02 Digital · RV-01 Room · RV-03 Plate · RV-02 Hall · RV-04 Spring

(Must-have batch minus Boost, HP/LP and Analog Delay, which the MVL covers via Klon, PEQ and Tape; plus Muff,
Fuzz Face, Uni-Vibe and Rotary for genre coverage. Full reasoning in §11.3.)

### 13.3 Full catalog by priority

| Category | 🔴 Must | 🟡 Should | 🟢 Nice | Total |
|---|---|---|---|---|
| Reverb | Room, Hall, Plate, Spring | Ambience, Chamber, Shimmer, Dense Hall, Abbey Road | Church, Cathedral, Gated, Reverse, Bloom | 14 |
| Delay | Tape, Digital, Analog | Slapback, Ping-Pong, Dotted-eighth | Reverse, Multi-tap | 8 |
| Drive | Clean Boost, Klon, TS, RAT | BD-2, Plexi, 800, Riot, Muff, Fuzz Face | Recto, Treble Booster, Bitcrusher, Tape Sat | 14 |
| Modulation | Chorus, Phaser*, Tremolo* | Vibrato*, Uni-Vibe, Rotary, Harmonic Trem, Flanger*, Env Filter* | Ring Mod, JC Vibrato-Chorus, Lo-Fi Warble | 12 |
| Dynamics | Opto, FET, Gate | Studio, Limiter | Sidechain Pump, Auto-Swell | 7 |
| EQ | PEQ*, HP/LP | Graphic*, Tilt, Low-End | Presence, Dynamic De-Harsh | 7 |
| Pitch | — | Poly Shifter (native), Whammy, Octave Down, Detune | Harmonizer (native), Octave Up | 6 |
| Spatial | — | Widener, Dimension, Looper (native) | Freeze, Stutter, Live Reverse | 6 |
| Amp/Speaker | — | Acoustic Sim, Cab Sim (stock node) | 12-String, Pickup Sim | 4 |
| **Total** | **19** | **34** | **25** | **78** (+ Shimmer, Ring Mod cross-listed) |

`*` = native or stock version already exists; the graph version is an optional upgrade.

### 13.4 Library size estimate

| Measure | Value |
|---|---|
| Effects in catalog | 78 |
| Average graph (incl. curve/tap tables) | ~450 B (range 0.1–1.3 KB) |
| Whole catalog, graph data | ~35 KB |
| Whole catalog incl. metadata and presets (phone) | ~0.3 MB |
| Amp flash cache, today's free 16 KB | ~35 graphs (enough when presets share graphs; a bank with 63 unique graphs would not fit) |
| Amp flash cache, after retired-region audit | ~480 graphs (the whole catalog, 6× over) |
| SDRAM buffers, worst realistic preset | ~9 MB of 16 MB |
| Typical full chain CPU (effects only) | 23–41 ticks (budget ~75–85) |

---

## 14. Open items before firmware work starts

| # | Item | Why | How |
|---|---|---|---|
| O1 | Measure every primitive's cost on hardware (OCRAM vs SDRAM placement) | Every tick number here is ±50 % | Compile `effect_profiler.cpp`; read NP 8 / 12→17/18 per primitive microbenchmark |
| O2 | Map stock SDRAM usage beyond the ring at `0x80100000` | Allocator safety | **We need to check the RE**: xrefs to `0x80xxxxxx` in the stock payload |
| O3 | Confirm the actual M7 core clock | Converts cycles to ticks | Read the CCM clock-root config in RE, or DWT cycles vs GPT ticks (NP 17 vs NP 8) |
| O4 | Measure NAM + stock cab node + global EQ on hardware | Real effects budget | U12 (platform ref §8); AI-TONE-GENERATION step 5 |
| O5 | Confirm whether the TRS jacks deliver continuous expression | Whammy, wah, rotary speed | **We need to check the RE**: footswitch ADC/GPIO handling |
| O6 | Measure L1 D-cache interaction (SDRAM-resident reverb taps vs NAM speed) | Hidden NAM slowdown risk | A/B: Hall tank in RVB arena vs SDRAM, while watching NAM ticks |
| O7 | Supersede Handoff V3 decision 4 and record the North Star Layer-3 deviation | Governance (§0.4) | DECISIONS.md entry |
| O8 | Reconcile the stock reverb index list in AI-TONE-GENERATION ("0=Room, 1=Hall, 2=Arena, 3=Plate, 4=Spring, 5=Shimmer") with platform ref §3.2 (1 Room, 2 Hall, 3 Plate, 4 Spring, 5 Shimmer, 6 Damp) | The AI manifest would select the wrong stock reverb | Fix AI-TONE-GENERATION; the platform ref wins |
