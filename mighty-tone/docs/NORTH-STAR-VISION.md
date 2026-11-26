# Space Tones — North Star Vision

**What this amp could become.**

This document captures the vision Saket and Claude built together across multiple conversations. It is not a build plan or a spec — it's the destination. The phased roadmap (V1 → V2 → V3) exists elsewhere. This is what all of it points toward.

---

## The Starting Question: Can We Run Multiple NAM Models?

The dream was straightforward: load multiple Neural Amp Modeler captures into the signal chain. A NAM amp model in the amp slot, a NAM pedal capture in the drive slot, maybe even NAM-based modulation effects. Turn every block in the chain into a machine-learned model instead of the stock NUX DSP algorithms.

**We hit the wall fast.**

Each NAM A2-Lite inference instance needs ~84 KB of RAM for its working state. The Mighty Space has 2 MB SRAM total, but after the stock firmware, audio buffers, preset state, BLE stack, and DSP scratch memory, there are roughly **644 bytes free**. Not 644 KB. 644 *bytes*. One NAM instance already runs at the edge of the CPU budget — the Cortex-M7 at 1 GHz gets about 166.7 GPT ticks per audio frame at 48 kHz, and a single A2-Lite inference consumes a substantial portion of that.

Santismo's mighty-nam project (the original Plug Pro NAM firmware that our work is based on) never attempted multiple NAM blocks either. Their architecture is exactly 1 NAM amp + conventional DSP for everything else. They explored it and arrived at the same conclusion.

**Multiple simultaneous NAM instances on the Mighty Space hardware is not possible.** Not "hard" — impossible. The RAM arithmetic doesn't work, and the CPU arithmetic doesn't work.

---

## The Pivot: What Can We Actually Do?

Once we accepted that constraint, the conversation shifted from "how do we run all NAM" to "how do we build the best possible guitar amp experience within what the hardware allows." This is where the real vision took shape.

The Mighty Space has one killer advantage: it already runs one NAM model better than any comparably priced hardware. The amp modeling — the thing that matters most to how a guitar sounds — is now world-class. What surrounds it (the stock NUX compressor, drive, modulation, delay, reverb, cabinet IR, EQ) is decent but generic.

The vision became: **keep NAM where it matters most (the amp model), and systematically upgrade everything else around it.**

---

## The Three-Layer Vision

### Layer 1 — NAM Amp Core (What We Have Now)

One NAM amp model slot, running A2-Lite captures from TONE3000's library of 100,000+ community-made models. Fender Twins, Marshall Plexis, Dumbles, boutique amps that cost $5,000+ in real life — all running on a $200 portable amp with a battery. This alone is a revolution.

The signal chain:

```
Gate → Comp → FX A → FX B → Drive → [NAM AMP] → Cab/IR → EQ → Mod → Delay → Reverb
                                        ↑
                                   the star of the show
```

Seven preset slots, each with a different NAM model and its own effect chain configuration. Switch between a pristine Fender clean, a crunchy Marshall, and a saturated Mesa with one button press. The stock NUX effects handle everything before and after the NAM model.

### Layer 2 — DaisySP Effect Overlays (The Upgrade Path)

This is where things get interesting. The stock NUX effects are fine, but they're "preset amp in a box" quality. The open-source DaisySP library (from Electrosmith, the Daisy platform makers) has studio-quality DSP algorithms that run on Cortex-M7:

- **Reverbs**: Plate reverb, shimmer reverb, reverb with modulated tails
- **Delays**: Tape delay with wow/flutter, granular delay, reverse delay, ping-pong with filtering
- **Modulation**: Through-zero flanger, analog chorus modeling, rotary speaker simulation, vibrato with drift
- **Drive/Distortion**: Tube screamer modeling, fuzz algorithms, asymmetric soft clipping
- **Filters**: State-variable filter, Moog ladder filter, formant filter
- **Utilities**: Compressor with sidechain, noise gate with lookahead, limiter

The key insight: **each DaisySP effect fits in roughly 4 KB of code**. The firmware has reclaimable space in the retired amp model region (model 16 and beyond — roughly 217 KB of data that the NAM firmware no longer uses because those amp models are replaced by NAM). That's room for **50+ DaisySP effect overlays**.

The strategy:
1. Compile each DaisySP effect as a standalone 4 KB overlay
2. Store the overlays in the retired-model flash region
3. When the user selects a DaisySP effect for a slot, the firmware loads the 4 KB overlay into RAM and patches the slot's process function pointer
4. The effect runs in-place alongside the stock NUX effects — no additional RAM allocation needed beyond the 4 KB overlay and its working state

This means the user opens the app, taps the Delay slot, and instead of seeing "NUX Tape Echo / NUX Analog Delay / NUX Mod Delay," they see those PLUS "DaisySP Tape Delay / DaisySP Granular Delay / DaisySP Shimmer Delay." The stock effects stay available as fallbacks. The DaisySP effects are strictly upgrades.

### Layer 3 — Modular BLE-Installable Plugin System (The End Game)

Layer 2 bakes the DaisySP effects into the firmware at build time. Layer 3 makes them **installable from the phone**.

The app becomes a plugin marketplace:
1. Browse a library of DSP effects in the app
2. Download a 4 KB compiled effect overlay to your phone
3. The app transfers it to the amp over BLE (takes about 1 second for 4 KB)
4. The firmware writes it to flash in the plugin region
5. The effect appears in the slot picker immediately — no firmware reflash needed

This is the guitar amp equivalent of installing apps on your phone. The amp ships with a core set of effects, and you add more as you discover them. A developer community could contribute effects. Each plugin is small, safe (runs in a sandboxed DSP slot with no access to the boot sequence or system state), and instantly swappable.

The plugin manifest would include:
- Effect name, author, description
- Target slot type (drive, mod, delay, reverb, etc.)
- CPU cost estimate (so the app can warn if the chain is too heavy)
- Parameter definitions (name, range, default, CC mapping)
- The compiled ARM Thumb-2 code blob

---

## The NAM Pedal Slot

There's one more NAM possibility we explored beyond the amp model: **running a NAM capture as a pedal in the drive slot**.

This is the question of "can we have TWO neural network models in the chain — one as the amp, one as a drive/overdub pedal?" The answer is *maybe*, with two approaches:

**Option A — Trampoline (Single NAM, Time-Shared)**

The firmware doesn't run two NAM instances simultaneously. Instead, when the user enables "NAM Pedal Mode" for a preset, the amp model slot reverts to a stock NUX amp (through a code trampoline that calls the displaced original amp processing function), and the NAM instance moves to the drive/EFX position in the chain. The result:

```
Gate → Comp → [NAM PEDAL] → Stock NUX Amp → Cab → EQ → Mod → Delay → Reverb
```

One NAM model at a time, but it can be either an amp model OR a pedal model depending on the preset configuration. The user picks:
- "NAM as amp" — the current behavior, NAM replaces the amp modeling
- "NAM as pedal" — NAM runs as a drive/overdrive pedal, stock amp does the amp modeling

This is medium risk. The trampoline code is tricky (displacing the stock amp's prologue and calling it from the new location), and the combined CPU cost of NAM inference + stock amp processing is unknown until measured. But it's achievable with the existing RAM.

**Option B — Dual NAM via SDRAM**

The Mighty Space's PCB *might* have an unpopulated SDRAM footprint on the SEMC bus. Many NXP RT1062-based designs include SDRAM pads that aren't populated in cheaper SKUs. If we can probe the SEMC controller and find working SDRAM (or solder on a chip), that opens up megabytes of additional RAM — easily enough for two or more NAM instances.

We estimated maybe a ~30% chance the SDRAM pads exist and are routed. This is a hardware exploration task: flash a probe firmware image that pokes the SEMC controller and reports back. If it works, dual NAM becomes straightforward. If not, Option A is the fallback.

---

## The Complete App Vision: Empty Signal Chain Architecture

This is the UI/UX north star that ties everything together. Instead of the stock NUX app's approach (here are 29 preset amp models, pick one), Space Tones presents:

**An empty signal chain. You build your tone from scratch.**

The main screen shows an empty horizontal chain of slots. You tap a slot to add a block. The block picker shows everything available:

- **NAM Models**: Your downloaded TONE3000 captures (Fender Twin, Marshall JTM45, Mesa IIC+, Boutique XYZ...)
- **Stock NUX Effects**: The 43+ built-in algorithms (always available, no download needed)
- **DaisySP Effects**: Downloaded/installed DSP upgrades (Layer 2/3)
- **Cab IRs**: The 20 built-in impulse responses, plus any custom IRs uploaded

All presented in one unified library. No distinction in the UI between "firmware effect" and "downloaded effect" — it's all just "effects you can use." The source (stock, DaisySP, NAM) shows as a subtle badge, not as a navigation boundary.

### CPU Meter: The Reality Check

A real-time CPU usage meter shows how much headroom remains. As you add effects to the chain, the meter rises. If you're running a heavy NAM model + a DaisySP reverb + a DaisySP delay, the meter might show 85%. Add a DaisySP chorus and it climbs to 92%. The app warns you before you hit the ceiling.

The firmware already tracks GPT (General Purpose Timer) ticks — 166.7 ticks per audio frame at 48 kHz. NP page 8 reports the worst-case tick count. The CPU meter is `ticks / 166.7 * 100%`. Above ~90%, the app shows a warning. Above ~95%, audio dropouts begin.

This turns what would otherwise be a mysterious "why does my amp crackle sometimes" into a visible, understandable constraint that the user can manage.

### Auto-Flash Effects from Phone

When you download a new DaisySP effect or NAM capture on your phone, the app can transfer it to the amp automatically in the background. The user experience:

1. Browse effects in the app's library
2. Tap "Download" on a DaisySP plate reverb
3. The effect downloads to your phone (instant — it's 4 KB)
4. If the amp is connected, the app says "Installing to amp..." with a 1-second progress bar
5. The effect appears in the reverb slot picker

For NAM captures, the transfer takes longer (~55 seconds over BLE for a 7.5 KB model, or ~3 seconds over USB). The app shows a progress bar and queues multiple transfers.

### The Unified Effect Library

The library screen shows everything in one place:

```
┌─────────────────────────────────────────────┐
│  🔍 Search effects...                       │
├─────────────────────────────────────────────┤
│  ON AMP (7/7 NAM slots used)                │
│  ├── Fender Twin Reverb 1973      [NAM]     │
│  ├── Dumble Steel String Singer   [NAM]     │
│  ├── Marshall JTM 45              [NAM]     │
│  └── ...                                    │
│                                             │
│  ON AMP (12 DaisySP effects installed)      │
│  ├── Tape Delay                   [DSP]     │
│  ├── Plate Reverb                 [DSP]     │
│  ├── Tube Screamer                [DSP]     │
│  └── ...                                    │
│                                             │
│  ON PHONE (Ready to install)                │
│  ├── Granular Delay               [DSP]     │
│  ├── Vox AC30 Top Boost           [NAM]     │
│  └── ...                                    │
│                                             │
│  BROWSE TONE3000                   →        │
│  BROWSE EFFECT STORE               →        │
└─────────────────────────────────────────────┘
```

---

## Drums, Looper, and the Practice Companion

The Mighty Space has a built-in drum machine and looper in its stock firmware. On the NAM firmware (SPCNAM01), these are currently not processed — the NAM audio callback replaces the stock callback, and the drum/looper audio mixing happens in the stock path only.

### The Vision for Drums

**Short term (V1):** Hide the drums/looper tab when SPCNAM01 is detected. It simply doesn't work on the NAM firmware, and showing a non-functional UI is worse than hiding it.

**Medium term (V2/V3):** Re-enable drum audio by calling the stock drum mixer from the NAM audio callback. The drum patterns are stored in firmware ROM and play autonomously on the hardware — the CPU cost is minimal (a simple sample playback and mix). This gets us:
- All existing NUX drum patterns (rock, pop, blues, metal, jazz, latin, etc.)
- BPM control with tap tempo
- Drum volume and 3-band EQ (bass/mid/treble)
- Metronome mode (simple click pattern)

**Long term (the dream):** A smart practice companion. The amp knows what key you're playing in (from the tuner), what tempo you're at (from tap tempo), and what genre your NAM model suggests. It could:
- Auto-suggest drum patterns that match your playing style
- Provide a simple "play along" mode: drums + a bassline (synth) backing track
- Record loop phrases and overdub layers (the stock looper protocol supports this — NO SysEx with independent overdub lanes since NAMLNK29)
- Gradually increase tempo for practice exercises (tempo trainer)

The looper in particular is valuable for a practice amp. Record a chord progression, loop it, solo over it. With the NAM amp model providing studio-quality tone, the looper turns the Mighty Space into a self-contained practice studio.

---

## Parametric EQ: Precision Tone Shaping

The stock firmware has a graphic EQ — fixed frequency bands with adjustable gain. Good enough for broad tone shaping, but not precise. The vision:

**A true parametric EQ with 4 fully adjustable bands:**
- Each band: frequency (20 Hz – 20 kHz, logarithmic), gain (±12 dB), Q factor (0.3 – 10)
- Visual EQ curve display in the app — drag the nodes to shape your tone
- High-pass and low-pass filters with adjustable cutoff and slope

This is a firmware modification (EQ type 5 in the effect node table, 12 bytes at p[36..47], biquad filters with coefficient smoothing). The DSP cost is minimal — about 1-2 GPT ticks, well within budget. The app gets a beautiful interactive frequency response curve.

For guitarists, PEQ is the difference between "this NAM model sounds a bit boxy" and being able to surgically notch out the 400 Hz mud and add presence at 3 kHz. It makes every NAM capture more usable.

---

## AI Tone Generator: Describe It, Play It

The final piece of the vision. You open the app, tap the AI icon, and type:

> "I want a warm, slightly overdriven blues tone. Think BB King with a bit of room reverb. I'm playing a Strat with single coils."

The AI (on-device Gemini) responds:

> "Here's what I'd suggest for a BB King-style blues tone on your Strat:
> - **Amp:** Loading the Fender Twin Reverb NAM capture (clean headroom + warmth)
> - **Drive:** Tube Screamer at low gain (just enough to push the amp)
> - **EQ:** Cut 400 Hz slightly (reduce boxiness), boost 2 kHz (presence)
> - **Reverb:** Room reverb, medium decay, mix at 25%
> 
> [Apply This Tone]  [Modify]  [Try Another]"

The AI knows:
- What NAM models are loaded on your amp (from NP page queries)
- What NAM models are available on your phone (from the local library)
- What NAM models exist on TONE3000 (from search API)
- Your guitar and pickup configuration (from your profile)
- The full parameter ranges and sonic character of every stock effect
- Genre conventions and famous guitar tones

It generates a complete preset configuration as structured JSON, the app applies it via MIDI CC and SysEx, and you hear the result immediately. If it's close but not right, you describe what to change: "a bit more grit" or "less reverb" and the AI adjusts.

The rule engine from the Mighty Tone Generator (the TypeScript/Vite PWA project already in the repo) has the knowledge base — 29 amps, 34 cabs, all effects with parameter mappings, genre associations. This gets ported to Dart and paired with Gemini's natural language understanding.

---

## The Complete Picture

When all layers are realized, the Mighty Space transforms from "a decent portable amp with an app that changes presets" to something genuinely new:

**A modular, upgradeable, AI-assisted guitar tone platform.**

```
┌──────────────────────────────────────────────────────────┐
│                    SPACE TONES                            │
│                                                          │
│  ┌────────────────────────────────────────────────────┐  │
│  │  Signal Chain (drag to reorder)                    │  │
│  │                                                    │  │
│  │  [GATE] → [COMP] → [TS9] → [NAM:Twin] → [IR:JZ120]│  │
│  │     → [PEQ] → [Chorus] → [Tape Delay] → [Plate]   │  │
│  │                                                    │  │
│  │  CPU: ████████████░░░░ 73%     OUT: ▮▮▮▮▯▯▯ -6dB  │  │
│  └────────────────────────────────────────────────────┘  │
│                                                          │
│  ┌─ Preset Bank ──────────────────────────────────────┐  │
│  │  🟢 Clean   🟠 Blues   🔴 Crunch   🔵 Lead        │  │
│  │  🩵 Jazz    🩷 Acoustic  💜 Ambient                │  │
│  └────────────────────────────────────────────────────┘  │
│                                                          │
│  [🎸 AMP]  [📋 PATCHES]  [📦 LIBRARY]  [🥁 DRUMS]  [⚙️]│
└──────────────────────────────────────────────────────────┘
```

The hardware is a $200 battery-powered amp. The software turns it into a platform that grows with you — new amp models from TONE3000, new effects from the DaisySP ecosystem, intelligent tone suggestions from AI, and a practice companion with drums and looping. Every piece stays within the hardware's real constraints (1 NAM instance, ~644 bytes free RAM, 166.7 tick CPU budget), but the user experience is unbounded.

---

## What Makes This Vision Coherent

Every piece connects:

1. **NAM gives us the amp modeling** — the most impactful part of guitar tone, and the hardest to do well with traditional DSP
2. **DaisySP overlays upgrade the supporting effects** — without needing more RAM, using space freed by the retired stock amp models
3. **The modular plugin system makes upgrades seamless** — download from phone, install over BLE, available instantly
4. **The empty-chain UI makes it approachable** — no presets to learn, no menus to navigate, just build what you hear
5. **The CPU meter makes constraints visible** — you can experiment freely and the app tells you when you're pushing too hard
6. **The AI tone generator makes it accessible** — describe what you want in words, get a tone that's close, tweak from there
7. **Drums and looper make it self-contained** — practice, jam, and perform without external gear
8. **PEQ gives precision** — every NAM capture becomes usable with surgical EQ shaping

No single feature is the vision. The vision is all of them working together on a portable, battery-powered amp that fits in a backpack.

---

*This is what we're building toward. The phases (V1, V2, V3) are the path. This document is the destination.*
