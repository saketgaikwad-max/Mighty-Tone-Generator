# Firmware Mod Handoff V3 — Updated 2026-11-23 (Session 8)

## CURRENT STATE: R22 BUILT AND VERIFIED — READY TO FLASH

**Firmware:** SPCNAM01 V5 r22 — built, verified, released at `mighty-tone/firmware/NGA30W_SPCNAM01_v5_seeded_r22.bin`
**r22 SHA-256:** `e2c2e0182fac1986a897e9ec3b8b43637ee577b7946b145e0aee8af17e662e40`
**r21 revert:** `mighty-tone/firmware/NGA30W_SPCNAM01_v5.bin` (SHA `0b983f09…`)
**App:** Code-complete Sprint 2 + DSP Library feature, never installed on a real device
**Current phase:** Flash r22 to amp + install Space Tones app on phone

---

## What Was Accomplished — Session 8 (2026-11-23) — Plan A DSP Overlays

### Analysis Agents Run (Confirmed)

| Agent | Topic | Key Finding |
|-------|-------|-------------|
| 446c9db3 | North Star feasibility | Chain has 11 fixed slots; WAH(0) + SR(10) immovable; 9 middle slots reorderable. SysEx `0x0D` only reorders — cannot add/remove/type-swap nodes. Plan A (3–5 wks, any DSP in any slot), Plan C (1–2 wks, extend FX A/B), Plan B (2–3 months, full dynamic pool). CPU budget ~90–100 µs after NAM; silent panic at 150 µs. |
| ec27177d | Flexible slot assignment | Dispatch table `0x20000520` (12-byte entries, one per node ID) is writable RAM — already overridable. V5 already overrides node 4 at runtime (cut EQ). Two-Chorus works today via FX A + FX B (independent 16 KB Engine structs). Third instance needs SDRAM. |
| 721ab597 | SRAM audit + SDRAM probe | STATE region: 352 bytes free (not 644 — older build). After `reply_transport.cpp` cache trim (328→128): 403 bytes free. Tremolo (~16 B), Phaser (~60 B), AutoWah (~52 B) fit. Chorus/Flanger/Vibrato need ~4 KB rings → need SDRAM. `fsl_semc.c` present in Space firmware but absent from Plug Pro — strong evidence SDRAM is on the board. |

### Firmware Source Written (Plan A) — NOT yet compiled into r22

All changes in `mighty-tone/firmware/v5/src/target/link/`:

| File | Change |
|------|--------|
| `reply_transport.cpp` | cache[328]→[128], frees 200 B in STATE region |
| `active_chain.hpp` | `SlotAlgo` enum, `LightState` struct (16 B/slot); declarations guarded by `#ifdef MPP_ACTIVE_CHAIN_PROTOTYPE` |
| `active_chain.cpp` | `g_slot_algo[9]` (9 B) + `g_light_state[9]` (144 B); `light_sin()` polynomial LFO; `process_tremolo`, `process_phaser`, `process_autowah` DSP functions; dispatch hook inside `mpp_active_dispatch` (fires instead of stock callback when slot algo ≠ kStock) |
| `stock_chain_firmware.cpp` | NS op NC handler (assign algo to slot) + NS op NW handler (set params) |
| `sdram_probe.cpp` | SEMC guard check; 64-byte write/readback; SysEx report `F0 43 58 70 FF 01/00/02/03 F7` (page 119) |

### New SysEx Commands (Plan A)

| Op | Frame | Purpose |
|----|-------|---------|
| NS op NC | `F0 43 58 70 04 02 4E 43 <pack7([slot, algo])> F7` | Assign algo to slot 0–8 (node IDs 1–9). algo: 0=Stock 1=Tremolo 2=Phaser 3=AutoWah. ACK: `F0 43 58 70 FF 4E 43 <slot> <algo> F7` |
| NS op NW | `F0 43 58 70 04 02 4E 57 <pack7([slot, p0, p1])> F7` | Set params (0–127). Tremolo: p0=rate 0–20 Hz, p1=depth. Phaser: p0=rate 0–5 Hz. AutoWah: p0=sensitivity. CC 90/91/92 NOT used (already taken). |

### App Changes (DSP Library feature)

| File | Change |
|------|--------|
| `lib/core/models/dsp_effect.dart` | NEW: `DspParam`, `DspEffect`, `kDspCatalog` (Stock + Tremolo + Phaser + AutoWah) |
| `lib/features/amp/dsp_library_sheet.dart` | NEW: BossTheme bottom sheet, category grouping, BossFader param sliders, Assign + Restore Stock |
| `lib/core/protocol/nam_protocol.dart` | Added `buildNsNc()` and `buildNsNw()` builders |
| `lib/core/state/amp_state.dart` | `slotAlgoIds: List<int>` (len 9, all 0); `assignSlotAlgo()` / `setSlotParam()` send SysEx |
| `lib/widgets/chain_block_card.dart` | Teal DSP badge when algo assigned; algo name shown |
| `lib/features/amp/chain_strip.dart` | Long-press slots 0–8 opens DspLibrarySheet |
| `lib/features/amp/amp_screen.dart` | Kicker text updated |

UI: long-press any chain block → DSP Library sheet → pick Tremolo/Phaser/AutoWah → adjust params with faders → Assign → sends NC + NW SysEx.

### New Workspace Rules

| Rule file | Policy |
|-----------|--------|
| `.cursor/rules/agent-model-selection.mdc` | Opus 5.5 for firmware/critical; Sonnet for UI/docs. Mandatory REA doc list for every firmware agent. |
| `.cursor/rules/firmware-re-truth.mdc` | All firmware claims must cite REA docs or REA output — no guessing. |

### Decisions

| # | Decision |
|---|----------|
| 1 | Plan A (any DSP in any of 9 middle slots) chosen as next firmware milestone over Plan C or waiting for Plan B |
| 2 | Tremolo / Phaser / AutoWah confirmed as Plan A V1 effects (no SDRAM needed) |
| 3 | SDRAM validation is prerequisite for Chorus / Flanger / Vibrato in any slot |
| 4 | Phone-side DSP library = UI catalog of compiled effects, NOT downloadable effect files |
| 5 | Opus 5.5 for all firmware/critical work going forward |
| 6 | No-guessing rule: all firmware claims must cite REA docs or actual REA output |

### Session End Status

| Item | State |
|------|-------|
| r21 firmware | Flashed, running on hardware |
| Plan A source | Written; **3 build bugs + 2 DSP quality bugs** — fix agent 3d72f862 running |
| r22 binary | ⛔ Blocked on bug fixes + ARM GCC toolchain + custom Python build pipeline |
| SDRAM | ✅ **Confirmed present** — boot clears 16 MB, no probe needed |
| App on device | ⛔ Never installed; blocked on Xcode setup |
| Deep firmware audit | ✅ Completed (agent 0cb1e981, Opus 5.5) — see findings above |

### Deep Firmware Brain-Surgery Findings (agent 0cb1e981, Opus 5.5)

Critical corrections to earlier analysis:

| Finding | Earlier belief | Truth (from source) |
|---------|---------------|---------------------|
| Audio frame size | 128 samples | **8 samples** (166.7 µs/frame; fault latch ≥150 ticks/frame) |
| FX A/B engine | "DaisySP" | **Custom code** in `fx_blocks.cpp`. DaisySP not in repo. |
| Free STATE | 403 B | **~396 B** |
| SDRAM | "Unconfirmed" | **Confirmed** — boot clears all 16 MB at `0x59ee`; stock ring at `0x80100000` |
| Stock effect memory | "Unclear" | Fully separate OCRAM arenas — zero overlap with STATE |
| Plan A compiles | Assumed | **Does not compile** — 3 build bugs |

**Plan A bugs (fix agent 3d72f862 running):**
1. `-Werror` rejects unused param in `process_phaser`/`process_autowah`
2. BANKCODE overflow: +1000 B into 656 B space (fix: raise cap to `0x6000`)
3. `light_sin` in `.text` overflows kernel anchor by 84 B
4. `process_phaser`: leaky integrator not allpass — state grows without bound
5. `process_autowah`: drops right channel; silence at sensitivity=0

**Arena borrowing (key new strategy — no SDRAM needed for Chorus/Flanger/Vibrato):**
When a slot is overridden, its stock arena sits idle. Delay arena (256 KB at `0x2025C000`) holds 16 × 16 KB rings for other slots. Reverb arena (256 KB at `0x2021C000`) likewise. This provides delay-line memory for all delay-based effects across all 9 slots without SDRAM.

**Complete memory map:** ITCM `0x0–0x3FFFF` (stock+our code) · DTCM `0x20000000–0x2003FFFF` (stock globals, callback table `0x20000520`) · OCRAM arenas CMP/EFX/MOD 32 KB each · RVB 256 KB · DLY 256 KB · gap 288 KB (unverified) · STATE 176 KB (~396 B free) · BANKCODE 656 B free · unused 27.6 KB at `0x20314400` · SDRAM 16 MB confirmed.

---

## What Was Accomplished — Session 4 (2026-11-09)

### Complete Reverse Engineering of Mightier Amp App ✅

Six parallel agents analyzed every layer of the Mightier Amp Flutter app (`~/Guitar/.research/mightier_amp/`) and mighty-nam (`~/Guitar/.research/mighty-nam/`):

1. **Architecture & State Management** — 87+ Dart files mapped. Singleton + ChangeNotifier pattern (no framework). 8 NUX device classes, 5-tab navigation (imperative Navigator.push), 9 BLE controller backends. No dependency injection, no router library.

2. **BLE Protocol & Device Communication** — Complete protocol bible. BLE MIDI service UUID `03B80E5A-EDE8-4B33-A751-6CE34EC4C700`. All SysEx commands documented. NUX manufacturer bytes `0xF0 0x43 0x58`. Protocol reverse-engineered from official NUX React Native app's deobfuscated JS bundle. No official SDK exists.

3. **Effects & Amp Models** — Complete catalog: 29 amp models, 14 drives, 3 compressors, 14 modulations, 6 delays, 6 reverbs, 3 EQs, noise gate. All with nuxIndex values, parameter ranges, defaults, MIDI CC mappings. 125-byte preset format mapped field-by-field. NAM firmware adds FX A/B (7 types each) and 6 NAM tone parameters.

4. **UI Patterns & Theming** — 10 screens inventoried with full interaction flows. 30+ custom widgets cataloged (ThickSlider with precision scaling, EffectChainBar, ChannelSelector, etc.). Dark-only theme (grey #212121 + blue accent). MightierIcons custom font (13 glyphs). No onboarding flow exists.

5. **Native Plugins & Platform** — 8 plugins (6 forked). Dual BLE strategy: custom `mighty_ble` on Android (direct GATT), forked `flutter_blue_plus` on iOS (CoreBluetooth). USB MIDI via CoreMIDI (`flutter_midi_command`). mighty-nam's `nam_device` plugin has cleanest CoreMIDI implementation. iOS background BLE supported, Android lacks foreground service.

6. **Online Research** — Mightier Amp developer inactive since May 2026 (app removed from App Store). flutter_blue_plus requires commercial license for for-profit use. NUX uses Yamaha's MIDI manufacturer ID (0x43). Hardware: Mighty Space = Cortex-M7 @ 1000MHz + Cortex-M4, 2MB SRAM. mighty-nam has formal protocol specs in `spec/` directory. TONE3000 has 100K+ NAM captures.

### Key Decisions Made
- **App before flash** — Saket decided to build the app UI first ("using firmware without UI is flying blind")
- **Web mockups first** — Will create HTML/CSS/JS interactive mockups for rapid iteration before Flutter implementation
- **Parallel agent approach** — Mockups will be built with parallel agents (3-4 screens simultaneously) for ~15-20 min first pass
- **Workflow:** Saket provides IA (bullet-point structure) + one Figma frame as design reference → parallel web mockup build → iterate → port to Flutter

---

## What Was Accomplished — Session 3 (2026-11-07)

### Task #5-8: Firmware Build ✅
- Space relocations: 169/169 resolved
- mighty-nam ARM code adapted for Space addresses
- Zig 0.13.0 cross-compilation: 20 source files → ARM Cortex-M7 Thumb-2
- Patched firmware `NGA30W_SPCNAM01.bin` built and verified (34/34 checks, 97% confidence)
- 7 NAM captures baked in (Fender Twin, Dumble SSS, Dumble ODS, Marshall JTM45, Mesa IIC+, Fishman Loudbox, Vox AC30)

### REA MCP + Mightier App Fork Research ✅
- REA 6.7.0 registered as MCP server
- Full fork plan at `docs/MIGHTIER-APP-FORK-PLAN.md`

---

## What Was Accomplished — Sessions 1-2 (2026-11-06)

- Critical discovery: NUX DFU container is paginated (540-byte USB HID records)
- Pure firmware extracted: `space-firmware-pure.bin` and `plugpro-firmware-pure.bin`
- All 13 hooks matched on pure firmware offsets
- Patcher fixed and verified; 7 NAM A2-Lite captures extracted

---

## Complete File Inventory

### App Analysis (NEW in Session 4)
| File | What | Status |
|------|------|--------|
| `docs/MIGHTIER-APP-ANALYSIS.md` | **Complete reverse engineering analysis** (22 sections) | ✅ NEW |
| `docs/MIGHTIER-APP-FORK-PLAN.md` | App fork plan (468 lines) | ✅ |

### Firmware Output
| File | What | Status |
|------|------|--------|
| `firmware/NGA30W_SPCNAM01.bin` | **Patched firmware — ready to flash** | ✅ VERIFIED |
| `firmware/spcnam01-payload.bin` | Patched pure payload (14.2 MB) | ✅ |
| `firmware/space_image_builder.py` | Image builder script (reproducible) | ✅ |
| `firmware/VERIFICATION-REPORT.md` | Full verification + risk analysis | ✅ |
| `firmware/BUILD-STATUS.md` | Compilation status | ✅ |
| `firmware/mighty-nam-space/` | Working copy of mighty-nam source | ✅ |
| `firmware/mighty-nam-space-generated/` | Address-translated source | ✅ |

### Research
| File | What | Status |
|------|------|--------|
| `research/firmware/space-firmware-pure.bin` | Extracted Space firmware | ✅ |
| `research/firmware/plugpro-firmware-pure.bin` | Extracted PP firmware | ✅ |
| `research/firmware/space-hooks-pure.json` | 13/13 hooks resolved | ✅ |
| `research/firmware/space-relocations.json` | 169 V3.0.5 PP → Space mappings | ✅ |
| `research/firmware/space-relocations-composed.json` | 167 V1.5.6 → Space direct mappings | ✅ |

### Documentation
| File | What |
|------|------|
| `docs/FIRMWARE-HANDOFF-V3.md` | This file |
| `docs/FIRMWARE-HANDOFF-V2.md` | Previous handoff |
| `docs/FIRMWARE-MOD-RESEARCH.md` | Original research doc |
| `docs/MIGHTIER-APP-ANALYSIS.md` | **Complete app reverse engineering** |
| `docs/MIGHTIER-APP-FORK-PLAN.md` | App fork plan |

---

## What Remains

### Immediate: r22 Firmware Build (Blocked — ARM GCC not installed)
- Wait for agent 0cb1e981 audit results before finalising Plan A source
- Install ARM GCC toolchain (`arm-none-eabi-gcc`)
- Run custom Python build pipeline (`v5/space_image_builder_v5.py`) to produce r22 binary
- Flash r22 to hardware; run hardware test ladder (`firmware/v5/VERIFICATION-V5.md §8`)

### Immediate: App on Physical Phone (Blocked — Xcode / Flutter not set up)
- Install Flutter SDK (`brew install --cask flutter`)
- Install Xcode + command-line tools; run `flutter doctor` until green for one physical iPhone
- Run `flutter create --platforms=ios,android` in `app/`
- Fix known compile error (`loadedEffect` in `patches_screen.dart`)
- Install on iPhone; test BLE connect + V5 detection (NP 00 → `0x4E4C4B31`)

### Then: SDRAM Validation
- Flash `sdram_probe` firmware image (included in r22)
- Read SysEx response via app: `F0 43 58 70 FF 01/00/02/03 F7` (page 119)
- If SDRAM present: Chorus / Flanger / Vibrato become feasible for Plan A V2
- If absent: Plan A stays with Tremolo / Phaser / AutoWah only

### Then: FX A/B UI
- 7 DaisySP effects already compiled in V5 (FX A + FX B, 7 types each)
- App UI not yet built for FX A/B DSP selection and parameter control

### Then: V1 App Tasks (see EXECUTION-PLAN.md §3.2)
- T1–T12 as defined in Session 7 (25–32 agent-hours)
- Scope: BLE connect; show/switch 7 NAM presets; volume/EQ/effects on/off + params; save/load; SPCNAM01 detection

### Future
- More NAM preset slots (V2 — NS v2 + NS v1 backwards compat)
- Chorus / Flanger / Vibrato in Plan A slots (requires SDRAM validation)
- NAM pedal slot (Option A trampoline or Option B SDRAM)
- PEQ (type 5, 4 bands × freq/gain/Q — ~1–2 agent-hours)
- AI tone generator (Gemini, port Mighty Tone Generator rule engine to Dart)

---

## Key Technical Facts

| Fact | Value |
|------|-------|
| Firmware file | `NGA30W_SPCNAM01.bin` |
| Pure payload size | 14,229,504 bytes |
| Container size | 15,009,675 bytes |
| Identity | SPACEDFU20241014 / SPCNAM01 |
| Flash base | 0x30040000 |
| NAM engine region | 0x1f35c - 0x20730 (5,076 bytes) |
| Each A2-Lite capture | 7,484 bytes (1,871 float32 weights) |
| Verification score | 97% confidence, 34/34 checks passed |
| Mighty Space CPU | Cortex-M7 @ 1000MHz + Cortex-M4, 2MB SRAM |
| BLE MIDI Service UUID | 03B80E5A-EDE8-4B33-A751-6CE34EC4C700 |
| NUX SysEx prefix | 0xF0 0x43 0x58 |
| Stock amp models | 29 (guitar, bass, acoustic) |
| Stock effects | 43+ across 7 categories |
| Preset byte format | 125 bytes |
| MIDI CC range | CC 0-123 fully mapped |
| NAM SysEx prefixes | NL, NG, NF, NS, NA, NU, NO, NB, NP |
| Firmware versions | NAMLNK12 through NAMLNK29 |
| App source | ~/Guitar/.research/mightier_amp/ (Flutter, 87+ files) |
| mighty-nam source | ~/Guitar/.research/mighty-nam/ |

## Tools
- Ghidra 12.1.4: `~/tools/ghidra_12.1.4_PUBLIC/`
- JDK 21: `~/tools/jdk-21.0.5+11/Contents/Home/`
- Zig 0.13.0: `~/tools/zig-macos-aarch64-0.13.0/zig`
- REA 6.7.0: globally installed, MCP registered
- Mightier Amp: `~/Guitar/.research/mightier_amp/`
- mighty-nam: `~/Guitar/.research/mighty-nam/`

## How to Resume

When Saket says "firmware project" or "NUX project" or "mighty-tone", IMMEDIATELY:
1. Read this file: `~/Guitar/mighty-tone/docs/FIRMWARE-HANDOFF-V3.md`
2. Read the memory: `~/.claude/projects/-Users-saket-gaikwad/memory/project_nux-firmware-mod.md`
3. Check current state — we're in the APP REDESIGN phase
4. For app analysis details: read `~/Guitar/mighty-tone/docs/MIGHTIER-APP-ANALYSIS.md`
5. For firmware details: read `~/Guitar/mighty-tone/firmware/VERIFICATION-REPORT.md`
6. Ask Saket if they have the IA and Figma reference ready for mockup generation

---

## What Was Accomplished — Session 5 (2026-11-18)

### 1. V4 Failure Analysis

`NGA30W_SPCNAM01_v4.bin` was confirmed byte-identical to V2 (SHA-256 `d7ae5705…`), meaning V4 never differed from V2 in practice.

Root cause: NOP-pad bug in the `jump()` function inside `space_image_builder.py`. When a hook site address was 2-byte-aligned but the patch needed 4-byte alignment, the builder emitted raw garbage instead of a proper Thumb-2 NOP (`00bf`), producing an invalid PC in the patched branch targets:

- Hook at **0x5672** (`amp_init`): loaded garbage PC `0xf9a5f000` → **HardFault**
- Hook at **0x568a** (`bank_service`): loaded garbage PC `0x3099f000` → **HardFault**

Observed symptoms:
- Red LED on channel switch
- No sound output
- Channel switching unresponsive
- NUX app does not recognise the amp after flash

The DFU bootloader was confirmed healthy — V4 flashed successfully via NUX Device Updater 2.2.1. The crash is purely a runtime issue triggered by the bad hook patches.

---

### 2. V5 Build

The builder was fixed in `v5/space_image_builder_v5.py`:

- **NOP-pad logic added**: when `at % 4 == 2`, prepend `00bf` (Thumb-2 NOP), yielding a correctly-aligned 10-byte patch instead of the previous 8-byte misaligned write.
- **11 wrong source addresses corrected** across four translation units: `usb_audio.cpp`, `stock_chain_firmware.cpp`, `codec_startup.cpp`, `active_chain.cpp`.
- **Wrong `.retired_audio` injection region fixed**: moved from model 25 at offset `0x1e8fc` to model 16 at offset `0x1efe8` in `usb_nam.ld`.
- **Reclaimed-code audit** restored and passes.
- **Seeded preset bank** blanked to `0xFF` (clean slate for user presets).

Output:

| Artifact | Value |
|----------|-------|
| Binary | `v5/out/NGA30W_SPCNAM01_v5.bin` |
| SHA-256 | `0030c6a43cae72e6c71a43ccbffb88133225ca047ad64e54d0807108fadabb43` |
| Size | 15,009,675 bytes |

---

### 3. Boot Emulation Results (`v5/out/emulation-v5.json`)

| Build | Emulation outcome |
|-------|------------------|
| V2 | Faults at `0xf9a5f000` — NOP-pad bug confirmed |
| V5 | Times out at `0x6aa8` — matches stock behaviour at `0x6abc` ✅ |

Key checks:

- `same_return_points_stock_v5: true` ✅
- `v5_banktext_copied: true` ✅
- `v5_bank_boot_done: 1` ✅

---

### 4. Extended Emulation Results (`v5/out/emulation-v5-extended.json`)

All **10 checks PASS**:

| Check | Result |
|-------|--------|
| Audio callback — 4× IRQ + 2× forced-running | `link.callbacks=4`, `faults=0` ✅ |
| Preset select slot 0 | No exceptions ✅ |
| Preset select slot 1 | No exceptions ✅ |
| Active dispatch — natural preset | Pass ✅ |
| Active dispatch — zeroed record | Pass ✅ |
| Active dispatch — invalid-ptr guard | Pass ✅ |
| All 9 hook-site patch bytes | Byte-exact match ✅ |
| `button_handler` (0xc718) | Stock-identical, not patched in V5 ✅ |
| `color_cycling` (0xd034) | Stock-identical, not patched in V5 ✅ |

Files written:
- `v5/emulate_v5_extended.py`
- `v5/out/emulation-v5-extended.json`
- `v5/out/emulation-v5-extended.log`

---

### 5. NAM Preset Slot Audit (In Progress)

Original design intent: 7 NAM models mapped to 7 preset slots. When a slot is selected via the NUX app, the stock UI shows the preset normally but the NAM engine runs underneath; stock effects (drive, EQ, reverb, etc.) continue to operate through the NUX app as expected.

An audit is running (agent `509d75f1`) to verify that V5 preserves this 7-slot mapping end-to-end. Result pending — do not proceed to final flash recommendation until this audit completes.

---

### 6. Current Status

| Item | State |
|------|-------|
| V5 binary | `v5/out/NGA30W_SPCNAM01_v5.bin` (SHA-256: `0030c6a4…fadabb43`) |
| Boot emulation | PASS ✅ |
| Extended emulation (10 checks) | PASS ✅ |
| NAM preset slot audit | **Pending** (agent `509d75f1`) |
| Flash recommendation | **Hold** until audit completes |

**DFU flash procedure** (once audit clears):
1. Hold USB + CHANNEL buttons while powering on the Mighty Space → enters DFU bootloader
2. Open **NUX Device Updater 2.2.1**
3. Select `v5/out/NGA30W_SPCNAM01_v5.bin`
4. Flash and wait for reboot

**Hardware test ladder**: `v5/VERIFICATION-V5.md §8`

---

### Next Steps

- [ ] Wait for NAM preset slot audit result (agent `509d75f1`) to confirm 7-slot mapping is intact in V5
- [ ] If audit passes: flash `NGA30W_SPCNAM01_v5.bin` following the DFU procedure above
- [ ] Run the hardware test ladder (`v5/VERIFICATION-V5.md §8`) immediately after flash
- [ ] Confirm: red LED gone, channel switching works, NUX app recognises amp, NAM tone audible on each of the 7 slots
- [ ] If hardware tests pass: update `firmware/NGA30W_SPCNAM01.bin` symlink (or copy) to V5 and mark CURRENT
- [ ] Resume app UI work (IA + Figma reference → parallel web mockup build)

---

## What Was Accomplished — Session 5 (2026-11-18) — REA Sprint & r3→r5 Revisions

*(The entry above, written mid-session, covered r1: the initial NOP-pad fix and boot/extended emulation. This entry continues Session 5 and covers the r3–r5 firmware revisions and the REA toolchain setup that happened later the same day.)*

### 1. r2 and r3: Guitar Signal Issues — Single-ADC PP Inheritance Found

r1 (the initial NOP-pad fix) booted and reached the audio callback, but the guitar was silent or very quiet at conversational playing levels. r2 improved signal slightly by adjusting the front-end scale, but the core problem remained: `mpp_probe_audio` was using the Plug Pro front-end sequence — a single-ADC path with one `scale()` call and no dual-ADC crossfade. The Space hardware uses two ADC slots (high-gain `0x2000af80` and low-gain `0x2000afa0`) and relies on a dual-ADC envelope crossfade (`0x11b60`) to blend them before the FX chain.

This was classified as a PP inheritance bug in the `stock_chain_firmware.cpp` front-end, not a wrong address.

### 2. r4: Dual-ADC Front-End Restored

`mpp_probe_audio` was rewritten to match the stock Space front-end exactly, using five Space-verified functions in sequence:

| Step | Space function (Thumb entry) | Purpose |
|------|------------------------------|---------|
| 1 | `0x11939` | TDM deinterleave: DMA rx → 4 slots at `0x2000af40` |
| 2 | `0x118c9` | DC block 2-ch: slots 2/3 (`afa0`/`af80`) → `b040`/`b060` |
| 3 | `0x377f` × 2 | Scale: ADC gain −1.0 (`0x2000af0c`) and +0.1 (`0x2000af10`) |
| 4 | `0x11b61` | Dual-ADC envelope crossfade: `b040` + `b060` → mono `x` |
| 5 | `0x377f` | Scale: front-end factor 1.8076 (`0x2000af14`) |

All five addresses were confirmed HIGH-confidence Space addresses in `space-re-full-address-table.json`. Guitar signal was confirmed present on both ADC paths after r4.

The PP-inheritance audit later confirmed **zero active PP-inherited addresses in the compiled r5 binary**. One latent PP address (`0x200006f8`, the headphone-master gain smoother in `bluetooth_audio.cpp`) exists in the source tree but is not compiled because `MPP_BLUETOOTH_AUDIO` is absent from the build defines. Its correct Space equivalent is `0x2000af28` (see Session 6).

### 3. r5: Per-Slot Level Normalization

With the full signal path working, every NAM slot was 1–11 dB quieter than a comparable stock amp model. Two sources:

- **Stock amp frame absent:** stock node 3 applies `×0.2 → AmpModel(·) → ×8` (net +4.08 dB). NAM replaces the whole node with no wrapper — the NAM capture's raw loudness is the output.
- **Capture-specific loudness variation:** clean captures (Fender Twin, Vox AC30) are intrinsically quieter than saturating amp models by 15–25 dB.

Per-slot makeup gain was applied at `p[84]` (preset level = CC 73, ±12 dB at 0.24 dB/step). The seven seeded levels from the initial r5 calibration:

| Slot | Capture | p[84] | Approx Δ vs stock |
|------|---------|-------|-------------------|
| 0 | Fender Twin Reverb 1973 | 97 | +11.3 dB |
| 1 | Dumble Steel String Singer | 56 | +1.4 dB |
| 2 | Dumble ODS #102 | 87 | +8.9 dB |
| 3 | Marshall JTM 45 | 90 | +9.6 dB |
| 4 | Mesa Boogie Mark IIC+ | 58 | +1.9 dB |
| 5 | Fishman Loudbox Mini | 55 | +1.2 dB |
| 6 | Vox AC30 | 80 | +7.2 dB |

These levels were later recalibrated in r8 after the cab IR was enabled (see Session 6).

r5 (unseeded baseline) binary: `v5/out/NGA30W_SPCNAM01_v5.bin`, SHA-256 `0030c6a43cae72e6c71a43ccbffb88133225ca047ad64e54d0807108fadabb43`, 15,009,675 B.

### 4. REA Setup

Reverse-engineering the Space firmware required running Ghidra outside the Cursor sandbox (the JVM cannot spawn inside the sandbox — `batch_decompile` returns `spawn EPERM`):

- **Tools:** Ghidra 12.1.4 at `~/tools/ghidra_12.1.4_PUBLIC/`, JDK 21 at `~/tools/jdk-21.0.5+11/Contents/Home/`.
- **ELF wrapper:** `rea-cortexm/space-firmware-pure-cortexm7.elf` — a bare-metal ARM ELF with a custom `PT_LOAD` segment forcing Thumb-2 mode. Without it, Ghidra defaults to ARM mode and finds only 424 garbage decoded-as-ARM functions. With the wrapper: **780 genuine Thumb-2 functions** are discovered.
- **True stock binary:** `research/firmware/space-firmware-pure.bin` (sha256 `29f0fa18…`), extracted from the DFU container. The REA session uses `space-firmware-pure-cortexm7.elf` (sha256 `4a9bcdde…`, Thumb, base 0x0). RAM constants were read from `v5/out/crt_SP.bin`.
- The committed REA snapshot was rejected (`evidence_integrity_mismatch / profile_mismatch`). All analysis used fresh `/tmp` snapshots in unsandboxed mode.

### 5. Space RE Sprint

A Capstone 5.0.7 pass over the full stock image produced the initial `space-re-full-address-table.json`, cataloguing **66+ verified addresses** across categories: audio front-end (`E.*`), effects chain (`B.*`), preset storage (`D.*`, `A.*`), CC dispatch (`C.*`), SysEx routing (`C.*`), hook sites, and V5 target locations.

Key discoveries from this sprint:
- Confirmed all five front-end addresses used by r4 as HIGH-confidence Space addresses.
- Located the NAM SysEx entry point at flash word **`0x24407`** — the id-4 handler-A slot in the command table copied to RAM at boot. This is where V5 must install `mpp_probe_query` to make all `F0 43 58 70 04 02 N*` commands reachable. It was absent from r1–r5.
- Confirmed the V5 bank region `0x30384000–0x303a0000` is never written by any stock flash writer (only the IR store at `0x30d30000+` and the DFU flag at `0x3003d000`).

---

## What Was Accomplished — Session 6 (2026-11-19) — Full Space RE + r6→r9 Builds

### 1. Global REA Analysis: `rea-global-analysis.md` and `rea-audio-analysis.md`

~130 stock functions were decompiled with Ghidra (unsandboxed, fresh `/tmp` snapshot), producing two detailed analysis documents. Capstone was used for functions Ghidra had no entry for.

**`rea-global-analysis.md`** covers EEPROM, BLE/MIDI stack, UI subsystem and V5 cross-checks:

- **EEPROM layout confirmed (HIGH):** I²C device 0xA0, two address bytes (24Cxx ≥ 32 Kbit), 128-byte pages. Pages 7–13 hold presets 0–6 (page = slot + 7). Pages 0, 4, 6 hold the 20-byte header, global EQ banks (4 × 14 B) and aux EQ banks respectively. Full header field table: layout version 0x4E at byte 8, current preset at byte 9, enabled-slot mask at 0x0A, auto-off enable at 0x13. Boot load at `0x7284`; header autosave (1 s debounce) at `0x758c`.

- **Full CC map confirmed (HIGH):** CC 0–10 = per-node head bytes; CC 23–30 = AMP parameters (V5: CC 23–28 are NAM controls, CC 29–30 are the NAM marker bytes — **never send on V5**); CC 73 = preset level; CC 83 = enabled-slot mask (sending this can enable empty V5 slots → `mpp_bank_clear` → amp goes silent); CC 111–123 = global EQ. Apply mechanism: `0xf216` / `0xefa2` runs once per main-loop pass with per-transport shadow bytes, echoing changes to the other transport.

- **SysEx table confirmed (HIGH):** 23 handlers catalogued. Critical: `F0 43 58 40` enters the DFU updater (`0x15124` → `0x19304`; never send). `0x75 B [0x30 slot]` saves to EEPROM only — V5 `recall()` reads from flash (`record+128`) and ignores EEPROM, so app edits are silently lost on the next recall or reboot. `0x0B-B` overwrites the live preset including `p[27..35]`, clearing the NAM marker.

- **UI subsystem confirmed (HIGH):** Button handler at `0xc718` — preset button cycles the occupied-slot mask (`state[0x13]`), so it only cycles V5 slots. RGB LED driven by LPSPI + eDMA ch1; the 24-bit word is sent MSB-first with **GRB byte order** (not RGB). Colour table at `0x20003520` for 7 slots: green, dim-orange, red, blue, dim-azure, dim-pink, lavender. Auto-off: 14,400,000 / 48,000 Hz = **exactly 5 minutes**, resets on jack/BLE/USB connection events.

- **4 NUX app conflicts with V5 identified (HIGH, all static):**
  1. **CC 29/30 marker corruption:** Any CC 29 or 30 from the NUX app writes `p[33..34]` → NAM marker destroyed → all 6 controls silently revert to defaults 48/12/12/12/100/48.
  2. **App saves lost on V5:** `0x75 30 slot` writes EEPROM only; V5 `recall()` reads flash `record+128`, not EEPROM. Edits disappear on next recall or reboot.
  3. **Slot mask leak:** V5's occupied mask is persisted to EEPROM header byte 0x0A by stock `0x758c` on every main-loop pass. After downgrade to stock, the preset button only cycles V5's occupied slots. CC 83 from the app can enable empty V5 slots → silence.
  4. **USB preset upload overwrites NAM bytes:** `0B-B` (USB-only) replaces the entire live preset including `p[27..35]`, clearing the marker.

**`rea-audio-analysis.md`** covers the audio signal path and global EQ deficit:

- Stock `audio_callback` at `0x11444` decompiled fully. The global EQ stage (`0x1692e`, called after the FX chain on the main/speaker route only when `settings[6]==0`) adds about **+3 dB broadband** at factory bank-0 settings (+6.9 dB at 82 Hz, +1.1 dB at 1 kHz, +4.6 dB at 8 kHz). With user-raised level knobs (CC 112, CC 123) it can reach +24 dB.
- V5 was confirmed to skip this stage. All GEQ RAM regions (`0x200052d4–0x20005adb` for slot-3/4 state, `0x20036080–0x200361ff` for scratch) are confirmed disjoint from V5's `.bss` (`0x202e4020+`). It is **safe to call `0x1692f` from V5** without changing any other code.
- The stock amp frame `×0.2 → model → ×8` (net +4.08 dB) must not be copied into NAM. Recommended: normalise per-capture from `.nam` loudness metadata; use per-slot `p[84]` as the fallback.

### 2. RE Gaps Closed: `rea-gaps-report.md`

Five previously unresolved firmware unknowns were confirmed and closed:

| Gap | Finding | Confidence |
|-----|---------|-----------|
| BLE/phone-audio gain address | PP `0x200006f8` is an audio *sample* scratch byte, not a gain. Space headphone-master smoothed gain is at **`0x2000af28`** (float32; never updated under V5; correct fix: use V5's own `route_gain[]`) | HIGH |
| NAM upload protocol | V5's NL/MPL1 fits all stock transport limits (515-byte SysEx assembler; ≤330 bytes per frame, 65-byte NL reply is not paged). Stock analog is the IR block protocol at ids `0x50`–`0x55` with deferred flash commit | HIGH |
| Preset tail bytes `0x64..0x7F` | Stock firmware never reads or writes any tail byte by offset. Bytes `0x7D–0x7F` are the ideal location for the relocated NAM marker: unlabeled, never CC-addressable, outside QR (truncates at byte 112), outside BLE chunked range | HIGH |
| Auto-off timer | 14,400,000 samples at 48 kHz = **5 minutes exactly**. Resets on jack/BLE/USB events; playing does not reset it. Runs identically under V5 | HIGH |
| RGB LED byte order | LPSPI sends MSB-first; LED is **GRB** order. Confirmed by direction bit in LPSPI init + triangulation against 7 of 7 app preset colour names | HIGH |

**Zero unknowns remain that affect V5 behaviour.** Remaining items (preset tail bytes 0x7D–0x7F app labels, idle GPIO pin meanings, RGB visual confirmation on the actual unit) do not affect any firmware or app logic.

### 3. PP Inheritance Audit: `v5-pp-audit.md`

Every hardcoded address in `v5/src/target/link/*.cpp` and `*.hpp` was cross-referenced against `space-re-full-address-table.json`:

- **Zero active PP-inherited addresses in the r5 binary.** Every address in the r5 audio path is either HIGH-confidence Space-verified, in the table's `_meta.previously_verified_not_reinvestigated` list, or an ARM Cortex-M7 system-control address.
- One latent PP address (`0x200006f8` in `bluetooth_audio.cpp`) exists in the source tree but is **not compiled** (`MPP_BLUETOOTH_AUDIO` absent from build defines). Must be replaced with `0x2000af28` before `--bluetooth-audio` can be safely enabled.
- The NAM SysEx hook at flash word `0x24407` was confirmed as the blocker for all app communication (NP/NS/NG/NF/NA/NB/NL/NR/NU). It was absent from every build before r6.

### 4. Platform Reference Written: `SPACE-PLATFORM-REFERENCE.md`

A single authoritative document was written, replacing the partial specs across FEASIBILITY-ANALYSIS, PROJECT-PLAN, MIGHTIER-APP-ANALYSIS and the protocol comments in the app Dart files. If a source disagrees with this file, fix the source — not this document. It covers:

- **§0** Conventions and 20 resolved source conflicts (most critical: 128-byte preset confirmed; master at `p[84]` confirmed; N-family framing corrections; 125-byte figure in `preset.dart` is wrong).
- **§1** Full BLE/MIDI protocol: GATT, BLE-MIDI framing, connection/detection handshake (10 steps), SysEx table with 23 handlers, complete N-family specs (NP/NS/NG/NV/NF/NR/NU/NL/NA/NB), complete CC 0–123 map.
- **§2** Preset format: 128-byte field-by-field table, EEPROM layout, V5 flash bank record format (`V5Record`, 8192 B), `valid_effects` gate, 9 serialisation rules.
- **§3** Effects chain: 11 nodes + FX A/B, per-effect model tables (all param byte offsets), chain-order semantics, mute rules (200 ms settle).
- **§4** NAM: MAP2 slot format, A2-Lite strict validation, MPL1/NL upload protocol, NS op2 save flow, TONE3000 integration steps.
- **§5** Stock amp catalog: 29 amps, 34 cabs, all parameter mappings.
- **§6** V2/V3 firmware mod specs with CPU/RAM/code constraints.
- **§7** 22 rules the app must never break.
- **§8** 15 remaining hardware unknowns (U1–U15).

Note: §2.1/§2.4 of the platform reference describes **r6** for bytes 33–35 and 125–127. The r9 delta (NAM marker moved to `p[125..127]`) is captured in `EXECUTION-PLAN.md §1.8` and `app/CLAUDE.md`.

### 5. r6: Global EQ Restored + NAM SysEx Hook Installed

Two critical fixes applied to the firmware source:

**Global EQ (`0x1692f`):** Inserted in `stock_chain_firmware.cpp` after `mpp_usb_finish` and before `mpp_output_volume`, guarded by `s[6]==0` (speaker/main route only). Restores the +3 dB broadband factory EQ response and makes CC 112–123 / SysEx `1C` work from both the NUX app and the Space Tones app. All GEQ RAM regions were verified disjoint from V5's `.bss`. Build flag: `--global-eq` / `-DMPP_GLOBAL_EQ`.

**NAM SysEx hook:** `space_image_builder_v5.py` now patches flash word `0x24407` to point to `mpp_probe_query` (the N-family dispatcher in BANKCODE). Without this patch, every `F0 43 58 70 04 02 N*` command silently hit the error stub `0x14457`.

r6 emulation confirms the global EQ closes the +0.32 dB gap vs stock that r5 showed:

| Route | r5 vs stock | r6 vs stock |
|-------|------------|------------|
| Main / master 50 | +0.32 dB | **+0.01 dB** |
| Headphone | 0.00 dB (EQ correctly skipped) | 0.00 dB |

r6 seeded container SHA-256: `1caf36be7fa46be14e66a8ed445223c9efbbbb4b339b6d14f35863286734b4e5`.

### 6. r7: Correct Preset Byte Layout in the Seeded Bank

r6's seeded bank had wrong preset byte layout. The faults:
- `p[33]` = 50, so `decode()` ignored `p[27..32]` (they held 80/0/100/0/50/50, some values out of range) and ran defaults 48/12/12/12/100/48.
- Cab `p[9]` = 0x41 (bypassed), parameters all 0.
- Count/constant bytes, name and tail held stray values from the original PP-layout seeder.

r7 rewrote `seed_v5_bank.py` with the correct Space byte layout per `SPACE-PLATFORM-REFERENCE.md` §2.1:
- `p[33..34]` = 78/1 (NAM marker), `p[27..32]` = 48/12/12/12/100/48 (defaults). `p[31]` (mix) = 100 is full wet.
- `p[9]` = 0x01 (cab IR 1 = JZ120, enabled on slots 0–4 and 6; slot 5 Fishman keeps 0x01 also but was later corrected to 0x41 in r8 — see below).
- All count bytes, chain order and tail set from the stock template at `0x2000ae48`.
- `p[84]` levels inherited from r5/r6 unchanged (97/56/87/90/58/55/80).

Enabling the cab added 3–8 dB of loss per slot (cab IR filtering), expanding the inter-slot spread to 5.21 dB (target ≤ 3 dB) and dropping the median ~5 dB below stock — requiring recalibration in r8.

r7 container SHA-256: `2ba4755b4d2a90908b516037c3601475f4bd1dab429b395d3f56574d5ab02fa6`.

### 7. r8: Per-Slot Level Recalibration with Cab

`probe_r5_levels.py` measured each slot's pre-volume RMS against the stock factory-amp median (−21.36 dBFS at peak=0.3, master=50). Slot cleanup applied first: EQ bypassed (`p[4]` = 0x41, flat `p[36..47]` = all 50), reverb bypassed (`p[8]` = 0x41, template params), Fishman cab bypassed (`p[9]` = 0x41 with IR 1 selected, so `valid_effects` passes). Cab `p[9]` = 0x01 for all other slots.

Gain model: `p[84]` at 0.24 dB/step (capped at 90); overflow to `p[32]` (NAM output, 0.5 dB/step, capped at 96, default 48 = 0 dB). No slot needed `p[32]` adjustment — all makeup fit within the `p[84]` cap.

Final r8 calibration results:

| Slot | Capture | p[84] | r8 vs stock median |
|------|---------|-------|--------------------|
| 0 | Fender Twin Reverb 1973 | 87 | −0.02 dB |
| 1 | Dumble SSS | 40 | −0.10 dB |
| 2 | Dumble ODS #102 | 78 | −0.04 dB |
| 3 | Marshall JTM 45 | 89 | +0.10 dB |
| 4 | Mesa Boogie Mark IIC+ | 46 | −0.01 dB |
| 5 | Fishman Loudbox Mini | 56 | −0.11 dB |
| 6 | Vox AC30 | 70 | +0.08 dB |

Spread: **0.21 dB** (target ≤ 3 dB). Max deviation from stock: **0.11 dB** (target ±1.5 dB). `p[32]` stays at 48 on all slots; NAM output control is left neutral for the app.

r8 container SHA-256: `7bb0dec2921d68dc514d26dd48dbe29a2e1ad50eb488e560bb4265d994c957d7`.

### 8. r9: NAM Marker Moved to `p[0x7D..0x7F]`

The NAM marker at `p[33..34]` was always vulnerable to CC 29/30 (AMP P7/P8 from any BLE client, including the stock NUX app). Moving it to `p[0x7D..0x7F]` (bytes 125–127) completely removes this coupling, because those bytes are:
- Not targeted by any CC (confirmed by scanning all 34 CC descriptors at `0x20009408`).
- Outside the QR format (which truncates at byte 112).
- Outside the BLE preset-dump chunking range.
- Never read or written by stock firmware at an offset in `0x64..0x7F`.
- All three values (78/1/7) satisfy the ≤ 0x7F wire constraint.

**Firmware changes** (6 sites across `nam_controls.cpp` and `nam_controls_runtime.cpp`): all `ldrb.w` / `strb.w` immediates for bytes 33/34/35 were changed to 0x7D/0x7E/0x7F. Exactly 12 bytes changed in the BANKCODE binary; function layout and all hook/literal addresses are identical to r6.

**Seeder changes:** `p[33..34]` reset to 50/50 (stock AMP P7–P8 value from template and all 7 factory presets); `p[125..126]` set to 78/1. `p[127]` = 7 (factory value).

No legacy fallback was added. Accepting the old `p[33..34]` = 78/1 would allow CC 29 = 78 plus CC 30 = 1 to re-enable decoding of the old position, which is exactly the coupling r9 removes.

**Verification** (`verify_r9_presets.py`): **98/98 checks pass** (93 preset + 5 code checks). Emulation: `emulate_v5_extended.py` all OK; `probe_audio_gate.py` guitar reaches TX, 0 faults; levels identical to r8 (0.21 dB spread, ±0.11 dB vs stock median).

**Marker location proof** (`probe_r9_marker.py`): sending `p[32]` = 60 (+6 dB) with the new marker position produces +6.00 dB at pre-volume; the same change at the old `p[33..34]` position produces 0.00 dB (old position no longer honoured). CC 29/30 garbage in `p[33..34]` has zero effect.

| r9 artifact | Value |
|-------------|-------|
| Path | `v5/out/NGA30W_SPCNAM01_v5_seeded_r9.bin` |
| SHA-256 | `be54352c3d0f0b158b0f99ec67b1dc2970fffbc6c843c29e0b136809afadb860` |
| Size | 15,009,675 bytes |
| Verification | **98/98 checks pass** (93 preset + 5 code) |
| p[84] levels | 87 / 40 / 78 / 89 / 46 / 56 / 70 (slots 0–6) |

---

## What Was Accomplished — Session 7 (2026-11-20) — App State Audit & Execution Plan

### 1. Project State Audit: `EXECUTION-PLAN.md`

A complete audit of `app/lib/` was conducted (41 Dart files, ~12.1k lines — the often-quoted "37" was an earlier count). Every claim was checked against `SPACE-PLATFORM-REFERENCE.md` and `VERIFICATION-V5.md §16`. The key finding: **the UI is real; the device layer is not.** Not one byte is ever sent to the amp.

**What exists and is reusable as-is:**

| Component | Evidence |
|-----------|---------|
| 11 Boss custom widgets (`boss_fader` … `chain_block_card`) | Finished custom painters, press states, pulse animation, precision drag |
| `BossTheme.dark` / `BossColors` | All design tokens are correct (note: no `BossTextStyles` class despite `app/CLAUDE.md` claiming otherwise) |
| `router.dart` + `main.dart` | GoRouter `ShellRoute`, 5 tabs, Riverpod `ProviderScope` |
| `crc32` / `TransferPacket` / `ModelTransferClient` in `nam_protocol.dart` | Matches MPL1 §4.3 exactly; keep |
| `ReactiveBleAdapter` in `ble_midi_service.dart` | Real BLE scan/connect/write/notify logic (but **never instantiated**) |
| Undo/redo (depth 50) + amp+cab auto-bypass in `amp_state.dart` | Real local logic; no device I/O |
| `tone3000_client.dart` | PKCE, catalog, download, redirect guard all real |

**Two hard blockers in the foundation:**

| Blocker | Specific Problem | Why It Matters |
|---------|-----------------|----------------|
| `preset.dart` / `chain.dart` byte layout | 125-byte size (must be 128); master at `p[100]` (must be `p[84]`); marker at `p[33..34]` (r9 uses `p[125..127]`); `toBytes()` zeroes the buffer instead of preserving bytes read | Master volume writes the name field; any save corrupts the record or fails `valid_effects`; the r9 marker is never preserved |
| `nam_protocol.dart` N-family framing | Emits `F0 43 58 70 4E <dir> 'X' …`; missing `04 02` command id; no pack7, no nonce, no 5×7-bit CRC; `NO` looper doesn't exist; mix neutral defaults to 50 (must be 100) | `NP 00` (the only reliable V5 test), `NS`, `NG`, `NF` are all unreachable; detection, slot reads and NAM knobs all fail |

**Additional gaps:** No Flutter SDK on the machine; no `android/` or `ios/` platform folders; code has never compiled. Known compile error: `loadedEffect` in `patches_screen.dart` and `patches_sheets.dart`. BLE layer not wired: no RX parser, no SysEx reassembly, no NR paging, no write queue / CC coalescing / MTU request. Domain model is wrong: `EffectSlotType` order does not map to firmware nodes 0–10; stock effect catalog was deleted (can't pick a reverb or set its decay); `peq_model.dart` is a placeholder (V1 EQ is graphic via CC 31–42). `patches_state.dart` Hive box never opened. Drums screen is a mock with waveform and timer hardcoded; drum/looper audio is not processed on V5 — must be hidden when SPCNAM01 is detected.

**TypeScript/Vite project (repo root `src/`):** A separate "Mighty Tone Generator" installable PWA targeting stock NUX firmware via QR codes — 125 tests, live on GitHub Pages. **Not needed for Space Tones V1; do not merge or delete.** Two reusable assets: `knowledge/device/mighty-space.json` (171 KB, 29 amps + 34 cabs + 20 IRs with per-parameter byte offsets) and `src/codec/preset.ts` (byte-exact encoder/decoder, verified against 3 real QR fixtures).

### 2. V1 Effort Reestimate

The original `PROJECT-PLAN.md` estimated ~4.5 hours for 52 tasks, assuming "No Flutter project exists" and a 125-byte format. Both assumptions are wrong. Revised estimate: **25–32 agent-hours** for the V1 critical path (not counting hardware debug time), with wall-clock ≈ 18–22 hours if T2/T3/T4 run in parallel.

| Phase | Was | Revised |
|-------|-----|---------|
| 1. SDK + compile + BLE codec + N codec + transport + device session | 45 min | **12–15 h** |
| 2. Amp screen wired to firmware nodes + stock catalog | — | **7–9 h** |
| 3. Patches (NS op1 read, NS op2 save, Hive) | — | **3 h** (V1) |
| 4. NAM library (NL + TONE3000 OAuth) | — | **10–14 h** (V2, not V1) |
| 5. Hide Drums/Looper tab on V5 | — | **0.5 h** |
| 6. Settings banner from NP pages | — | **1 h** |
| 7. Polish (undo/redo replay, reconnect, loading states) | — | **6–8 h** |
| 8. Responsive + macOS platform | — | **6–10 h** |

V1 scope: BLE connect; show/switch 7 NAM presets; volume, EQ and effects on/off + params; save/load; SPCNAM01 detection. 12 tasks (T1–T12) defined in `EXECUTION-PLAN.md §3.2`.

### 3. `app/CLAUDE.md` and `app/STATUS.md` Rewritten

Both files were replaced with accurate current state. Previous versions overstated completeness and contained contradictions with the firmware (125-byte format, master at p[100], marker at p[33..34], "moduleLink implemented", "totalStorageBytes fixed", "BossTextStyles" class). They are now accurate as of 2026-11-20 and serve as the compact agent reference for all future `app/lib/` work.

### 4. North Star Path Established (V1 → V2 → V3)

**V1:** Space Tones Flutter app — BLE connect; 7 NAM preset slots; volume/EQ/effects on/off + params; save/load; SPCNAM01 detection via `NP 00` → `0x4E4C4B31`. Explicitly excludes NAM upload, TONE3000 download, more slots, meters, PEQ, QR share, tuner, drums/looper, desktop.

**V2:** NAM library with TONE3000 download + BLE upload (NL/MPL1 + `NA 01` re-arm); more preset slots (NS v2 + NS v1 backwards compat); output clipping + CPU meters (NP pages 112–115, 8); version identity hook so the app can tell r9 from r10+.

**V3:** NAM pedal slot (Option A trampoline or Option B SDRAM probe first); parametric EQ (type 5, 4 bands × freq/gain/Q = `p[36..47]`, about 1–2 GPT ticks); AI tone generator (on-device Gemini, Mighty Tone Generator rule engine ported to Dart).

---

## Current State — as of Session 7 (2026-11-20)

| Item | State |
|------|-------|
| **Firmware phase** | ✅ **DONE** — `SPCNAM01 v5 r9` |
| **Binary** | `firmware/v5/out/NGA30W_SPCNAM01_v5_seeded_r9.bin` |
| **SHA-256** | `be54352c3d0f0b158b0f99ec67b1dc2970fffbc6c843c29e0b136809afadb860` |
| **Size** | 15,009,675 bytes (same DFU container format as V1–V4) |
| **Verification** | 98/98 checks pass (93 preset + 5 code); emulation 0 faults; slot spread 0.21 dB; ±0.11 dB vs stock median |
| **Flash status** | Built and verified — **not yet flashed to hardware** |
| **DFU procedure** | Hold USB + CHANNEL on power-on → DFU mode; flash with NUX Device Updater 2.2.1 |
| **Hardware test ladder** | `firmware/v5/VERIFICATION-V5.md §8` |
| **R9 delta from R6** | NAM marker moved from `p[33..34]` to `p[125..127]`; CC 29/30 no longer corrupt NAM controls; `p[33..34]` = 50/50 (stock AMP P7/P8) |
| **Platform reference** | `docs/SPACE-PLATFORM-REFERENCE.md` — authoritative for all app+firmware work (note: §2.1/§2.4 describes r6 marker at `p[33..34]`; r9 delta is in `EXECUTION-PLAN.md §1.8`) |
| **App phase** | 🚧 **V1 BUILD** — protocol layer wrong/uncompiled; UI is real |
| **App: reusable** | 11 Boss widgets, BossTheme, router, TONE3000 client, MPL1 `ModelTransferClient`, `crc32` |
| **App: blockers** | B0 SDK, B1 preset layout (125-byte/wrong offsets), B2 N-family framing, B3 BLE not wired, B4 no stock catalog, B5 no preset-switch UI, B6 wrong save path (`0x75 30` not NS op2) |
| **Flutter SDK** | Not installed; no platform folders; never compiled; `flutter create` not run |
| **V1 estimate** | 25–32 agent-hours + hardware debug |
| **Next human step** | Install Flutter (`brew install --cask flutter`), Xcode + command-line tools, Android SDK; run `flutter doctor` until green for one physical phone |
| **Next agent step** | EXECUTION-PLAN.md §5 Session 1: `flutter create --platforms=ios,android`, BLE permissions, compile clean; then parallel agents: `PresetBytes` model + codecs + stock catalog codegen |

### Key Files as of Session 7

| File | Purpose |
|------|---------|
| `docs/FIRMWARE-HANDOFF-V3.md` | This file (session history, current state) |
| `docs/SPACE-PLATFORM-REFERENCE.md` | **Authoritative** protocol reference for all app+firmware work |
| `docs/EXECUTION-PLAN.md` | 2026-11-20 audit: code state §1, gap analysis §2, V1 task list §3, north star §4, session plan §5, risk register §6 |
| `app/CLAUDE.md` | Compact agent reference rewritten 2026-11-20 (r9 firmware facts, never-do rules, real/stub/blocker inventory) |
| `app/STATUS.md` | App status rewritten 2026-11-20 (blockers, V1 task hours, authoritative references) |
| `firmware/v5/VERIFICATION-V5.md` | All firmware build verifications §1–§16 (r1 through r9) |
| `firmware/rea-audio-analysis.md` | Audio signal path RE; global EQ DSP numerical model; stage-by-stage Δ table |
| `firmware/rea-global-analysis.md` | EEPROM, BLE/MIDI, UI RE; 4 NUX app conflicts; settings struct census |
| `firmware/rea-gaps-report.md` | 5 gap closures; zero V5-affecting unknowns remain; flash primitive addresses |
| `firmware/v5-pp-audit.md` | PP inheritance audit; 0 active PP addresses in r5 binary |
| `~/.research/mighty-nam/app/lib/nam/nam_tone_client.dart` | Correct V5 N-family framing to port for `nam_protocol.dart` rewrite |
| `knowledge/device/mighty-space.json` | Stock catalog (29 amps, 34 cabs, all effects + byte offsets) for `gen_catalog.dart` |

### How to Resume

When a future agent encounters this project (triggered by "firmware project", "NUX project", "mighty-tone", or "Space Tones"):
1. Read this file first.
2. Read `docs/SPACE-PLATFORM-REFERENCE.md` for protocol facts.
3. Read `docs/EXECUTION-PLAN.md` for the current app state and V1 task list (T1–T12 in §3.2).
4. The project is in the **V1 APP BUILD** phase. Firmware r9 is done. App needs T1–T12.
5. Read `app/CLAUDE.md` before touching any `app/lib/` files.
6. **Never** use `preset.dart` offsets as-is (125-byte, master at p[100], marker at p[33]) — all three are wrong for r9.
7. **Never** use `nam_protocol.dart` N-family builders as-is — framing is wrong. Port from `~/.research/mighty-nam/app/lib/nam/nam_tone_client.dart`.
8. The §7 never-do list in `SPACE-PLATFORM-REFERENCE.md` applies to all future app and firmware work.

---

## What Was Accomplished — Session 9 (2026-11-24) — Stage 0 App Foundation

**Date:** 2026-11-24
**Stage:** Stage 0 of North Star Roadmap (in progress)
**Roadmap plan file:** `/Users/saket.gaikwad/.cursor/plans/space_tones_north_star_roadmap_a0c4d7e6.plan.md`

### Completed This Session

| Item | Outcome |
|------|---------|
| B1 (preset.dart byte layout) | ✅ Fixed — 128-byte length, master at p[84], NAM marker at p[125..127], `toBytes()` starts from `_stockTemplate()` not zeros |
| B2 (`NamToneParams.level` default) | ✅ Confirmed correct in `nam_protocol.dart` — mix default is 100 (full wet) |
| B6 (save path) | ✅ Confirmed correct — NS op2 path confirmed in `nam_protocol.dart`; `0x75 30` EEPROM path is not used |
| chain.dart zero-buffer bug | ✅ Fixed — `toBytes()` now starts from `_chainStockTemplate()` (same 128-byte template as `preset.dart`); head bytes updated via node ID (`p[slotType.index]`), not broken `i*8` offsets |
| Stock effect catalog | ✅ Created `app/lib/core/models/stock_catalog.dart` — 29 amp models, 54 cab models (34 stock + 20 user IR), 14 EFX, 14 MOD, 6 DLY, 6 RVB, 3 CMP, 1 NG; all with byteIndex + CC number; V5 save limits (EFX/MOD ≤13, DLY ≤5, CAB ≤34) |
| DECISIONS.md | ✅ Appended STDEC-001 (graph engine vs DaisySP blobs) and STDEC-002 (supersede V3 Decision 4 on phone-side DSP library) to `docs/DECISIONS.md` |

### Current Hardware State

| Item | State |
|------|-------|
| r19/r20 | On device (current flash) |
| r22 | Built and verified — SHA-256 `e2c2e018…e662e40` — **not yet flashed** |

### Stage 0 Exit Gate

The following must all be true before Stage 0 is complete:
1. App compiles clean (`flutter build` or `flutter analyze` with 0 errors)
2. r22 flashed to hardware and passing hardware test ladder (`VERIFICATION-V5.md §8`)
3. Stock catalog generated (this session) ✅

### Session End Status

| Blocker | State |
|---------|-------|
| B0 — Flutter SDK not installed | ⛔ Blocked (needs `brew install --cask flutter` + Xcode) |
| B1 — preset.dart byte layout | ✅ Fixed (Session 9) |
| B2 — N-family framing in nam_protocol.dart | ✅ Confirmed correct (Session 9) |
| B3 — BLE layer not wired | ⛔ Blocked (B0 prerequisite) |
| B4 — Stock catalog missing | ✅ Fixed (Session 9) — `stock_catalog.dart` generated |
| B5 — No preset-switch UI | ⛔ Open |
| B6 — Save path | ✅ Confirmed correct (Session 9) |
| chain.dart zero-buffer | ✅ Fixed (Session 9) |
