# Space Tones / Mighty-Tone — Project Context

**Invoke this skill at the start of any new conversation** that touches firmware,
the Flutter app, BLE protocol, AI tone generation, or DSP design.

---

## Quick Start for New Session

1. **Read `mighty-tone/docs/FIRMWARE-HANDOFF-V3.md`** — always. It is the living
   session log and the single source of current state.
2. **Read `mighty-tone/docs/SPACE-PLATFORM-REFERENCE.md`** — before touching any
   firmware, BLE protocol, or preset byte layout. It wins over all other docs.
3. Check the current-state table in the handoff (top of that file).
4. For app work: read `mighty-tone/app/CLAUDE.md` before editing any `app/lib/` file.
5. For AI tone-gen work: read `mighty-tone/docs/AI-TONE-GENERATION.md`.
6. **Never guess firmware internals.** Cite one of the three REA docs or run REA. See §8.

> **Current state (Session 8, 2026-11-23):**  
> Firmware r22 built + verified, ready to flash (r21 still on hardware).  
> App code-complete Sprint 2 + DSP Library; never compiled on a real device.  
> Phase: flash r22 → install app on phone → hardware test ladder.

---

## 1. Project Identity

| Item | Value |
|------|-------|
| Hardware | NUX Mighty Space NGA-30W |
| CPU | NXP MIMXRT1176 Cortex-M7 @ 1 GHz + M4 co-processor |
| SRAM | 2 MB total (DTCM/ITCM/OCRAM) |
| SDRAM | 16 MB confirmed at `0x80000000` (boot clears all 16 MB) |
| Firmware identity | SPCNAM01 V5 r22 (ready to flash); r21 currently on hardware |
| r22 SHA-256 | `e2c2e0182fac1986a897e9ec3b8b43637ee577b7946b145e0aee8af17e662e40` |
| r22 path | `mighty-tone/firmware/NGA30W_SPCNAM01_v5_seeded_r22.bin` |
| r21 revert | `mighty-tone/firmware/NGA30W_SPCNAM01_v5.bin` (SHA `0b983f09…`) |
| App | Space Tones, Flutter/Riverpod, BossTheme (dark/industrial) |
| Seeded slots 0–6 | Fender Twin / Dumble SSS / Dumble ODS / JTM45 / Mesa IIC+ / Fishman Loudbox / Vox AC30 |
| NAM library | TONE3000 — 100K+ community A2-Lite captures |

---

## 2. ⛔ NEVER-DO RULES (read before writing a single byte to the amp)

### Forbidden CCs

| CC | Reason |
|----|--------|
| CC 29 | Corrupts NAM marker `p[33]` (stock AMP P7) — no effect on r9+ but never send |
| CC 30 | Corrupts NAM marker `p[34]` (stock AMP P8) — same as above |
| CC 83 | Enabled-slot mask — sending it can enable empty V5 slots → `mpp_bank_clear` → amp goes silent |
| CC 90 | Aux mute — already taken; also reserved for future Plan A |
| CC 91 | Aux phase invert — already taken |
| CC 92 | Aux EQ — already taken |

### Forbidden SysEx

| Command | Reason |
|---------|--------|
| `F0 43 58 40 …` | Enters DFU updater (`0x15124`) — bricks session |
| SysEx `0x0B B` | Overwrites live preset including `p[27..35]` — clears NAM marker |
| `0x75 30 <slot>` | EEPROM-only save; V5 `recall()` reads flash, not EEPROM — edits vanish on next recall |
| SysEx `0x0D` with ≠ 9 node IDs | Shifts chain order; amp falls back to stock behavior |

### NAM CC range limits (silent revert to defaults if violated)

| CC | Parameter | Max |
|----|-----------|-----|
| 23 | Gain      | 96  |
| 24 | Bass      | 24  |
| 25 | Mid       | 24  |
| 26 | Treble    | 24  |
| 27 | Mix       | 100 |
| 28 | Out       | 96  |

Values outside these ranges cause all 6 NAM controls to silently revert to defaults. `ToneCompiler` must hard-assert these before emitting.

---

## 3. BLE / MIDI Protocol

| Item | Value |
|------|-------|
| BLE service UUID | `03B80E5A-EDE8-4B33-A751-6CE34EC4C700` |
| Characteristic UUID | `7772E5DB-3868-4112-A1A9-F2669D106BF3` (write-without-response / notify) |
| BLE-MIDI header | `[0x80, 0x80]` before each message; `0x80` timestamp byte before final `F7` |
| Write pacing | ≤ 1 write in flight; ≥ 10 ms gap on Android |
| CC coalescing | Drop queued CCs with the same CC number before sending |
| V5 detection | `NP 00` → reply value `0x4E4C4B31` (`NLK1`). Stock returns error stub. |
| SysEx prefix | `F0 43 58 70` (NUX manufacturer `0x43 0x58`, then page `0x70`) |
| N-family framing | `F0 43 58 70 04 02 <'N'> <letter> <pack7-data> … F7` — **not** `F0 43 58 70 'N' dir letter` (that is wrong; rewrite `nam_protocol.dart`) |
| Correct framing source | Port from `~/.research/mighty-nam/app/lib/nam/nam_tone_client.dart` |
| Paging | V5 pages any BLE reply > 64 bytes through `NR` |
| Max BLE frame | 330 bytes |

### Key N-family Commands

| Op | Frame | Purpose |
|----|-------|---------|
| NS op NC | `F0 43 58 70 04 02 4E 43 <pack7([slot, algo])> F7` | Assign DSP algo to slot 0–8. ACK: `F0 43 58 70 FF 4E 43 <slot> <algo> F7` |
| NS op NW | `F0 43 58 70 04 02 4E 57 <pack7([slot, p0, p1])> F7` | Set DSP params 0–127 |
| NS op2 save | `F0 43 58 70 04 02 4E 53 <pack7([0x02, slot])> F7` | **Only correct save command on V5** |
| NP page 0 | `F0 43 58 70 04 02 4E 50 00 F7` | V5 probe — returns `NLK1` |
| NP page 8 | `F0 43 58 70 04 02 4E 50 08 F7` | CPU meter (`timer_max` ticks) |
| SDRAM probe | `F0 43 58 70 FF 01/00 F7` (page 119) | SDRAM present check; included in r22 |

### Preset bytes (critical offsets — `app/preset.dart` has WRONG values)

| Field | Byte(s) | Note |
|-------|---------|------|
| Master level | `p[84]` = CC 73 | **NOT p[100]** — that is the first char of the name |
| Preset name | `p[100..115]` | 16 bytes, NUL-padded |
| NAM marker (r9+) | `p[125..127]` = `[78, 1, 7]` | **NOT p[33..34]**; CC 29/30 no longer reach it |
| NAM mix default | `p[31]` = 100 (full wet) | NOT 50; at 50 signal is half dry DI |
| Preset size | 128 bytes | NOT 125; bytes 125–127 must round-trip |
| Chain order | `p[0x59..0x63]` (9 middle bytes) | Only writable via SysEx `0x0D` with exactly 9 IDs |

---

## 4. Memory Map (Key Regions)

| Region | Address | Size | Notes |
|--------|---------|------|-------|
| DTCM callback table | `0x20000520` | 11 × 12 B | Writable RAM; Plan A dispatch hook here |
| STATE region | `0x202E4020` | 176 KB | ~360 B free after r22 |
| BANKCODE | `0x2030F000–0x20314800` | 22,528 B cap | ~504 B free after r22 |
| `g_slot_algo[9]` | `0x2030edf8` | 9 B | Per-slot algo IDs (Plan A) |
| `g_light_state[9]` | `0x2030ecbc` | 20 B × 9 | LightState structs |
| Delay arena | `0x2025C000` | 256 KB | Borrowable when slot overridden |
| Reverb arena | `0x2021C000` | 256 KB | Borrowable when slot overridden |
| Unused region | `0x20314400–0x2031B000` | 27.6 KB | Safe to claim for new code/data |
| SDRAM | `0x80000000` | 16 MB | Confirmed present; stock ring at `0x80100000` |
| Flash base | `0x30040000` | — | XIP alias |
| Flash bank region | `0x30384000–0x303a0000` | — | V5's preset bank; never written by stock |

---

## 5. Plan A DSP (r22) — Firmware Overlay System

| Item | Value |
|------|-------|
| Dispatch hook | Inside `mpp_active_dispatch`; fires instead of stock callback when `g_slot_algo[slot] != kStock` |
| Available slots | 0–8 (9 middle chain nodes); slots 0 (WAH) and 10 (SR) immovable |
| algo_id values | 0 = Stock, 1 = Tremolo, 2 = Phaser (2-stage allpass), 3 = AutoWah |
| LightState | 20 B: (phase, param0, param1, state1, algo) |
| Audio frame | 8 samples at 48 kHz = **166.7 µs**. Fault latch fires at ≥ 150 ticks/frame |
| CPU meter | App warns at ~135 ticks; faults start at 150; shown via NP page 8 |
| Delay-line memory | Borrowed from idle stock arenas (Delay 256 KB, Reverb 256 KB) — no SDRAM needed for Tremolo/Phaser/AutoWah |
| SDRAM needed for | Chorus / Flanger / Vibrato (need ~4 KB ring buffers) |
| DSP quality bugs fixed | Phaser: leaky integrator → true allpass; AutoWah: drops right channel at sensitivity=0 |
| BANKCODE cap | Raised to `0x6000` to fit Plan A code |

**Caution:** NAM slot (chain node 3) and Cab slot (node 9) are interceptable but exercise extra care if assigning a Plan A algo to those nodes.

---

## 6. Architecture Decisions (Immutable Unless Re-litigated)

| Decision | What Was Decided |
|----------|-----------------|
| DSP system | **Primitive-graph engine** (not bytecode VM). Core primitives compiled into firmware once; effects = small data graphs. No untrusted code at sample rate. |
| AI tone generation | Cloud LLM (Gemini Flash + Search grounding) → `GearBrief` → `ToneSpec` → Dart `ToneCompiler` → amp. Two-step pipeline. `ToneCompiler` is the only code that emits CC/SysEx. Never auto-flash firmware. |
| Signal path | Classify FIRST (`electricAmp` / `acousticMic` / `acousticDi`) before NAM search. Acoustic → no NAM capture; use acoustic body IR. |
| TONE3000 | Real server-side search: `GET /api/v1/tones/search?architecture=2&…`. Rate limit 100 req/min. Weight count must == 1871 exactly (strict A2-Lite check). |
| NAM pedal slot | Option A (trampoline, V3+) or Option B (SDRAM, V3+). Not in V1 or V2 scope. |
| Drums/looper tab | Hide when SPCNAM01 detected (V1). Re-enable in V2/V3 by calling stock drum mixer from NAM callback. |
| PEQ | Type 5, 4 bands × freq/gain/Q = `p[36..47]`. ~1–2 agent-hours. V3 scope. |
| App on device | Never installed on a physical device yet. Needs `flutter create --platforms=ios,android`, Xcode, `flutter doctor` green. |

---

## 7. App State & Key Files

### What is real and reusable
- 11 Boss custom widgets (`boss_fader`, `chain_block_card`, etc.) — finished
- `BossTheme.dark` / `BossColors` — correct (no `BossTextStyles` class despite `app/CLAUDE.md` once claiming otherwise)
- `router.dart` + `main.dart` — GoRouter `ShellRoute`, 5 tabs, Riverpod `ProviderScope`
- `crc32` / `TransferPacket` / `ModelTransferClient` in `nam_protocol.dart` — matches MPL1 §4.3
- `ReactiveBleAdapter` in `ble_midi_service.dart` — real BLE logic, but **never instantiated**
- `tone3000_client.dart` — PKCE, catalog, download, redirect guard all real

### Hard blockers (must fix before V1 works)

| Blocker | Problem |
|---------|---------|
| B0 | Flutter SDK not installed; no platform folders; never compiled |
| B1 | `preset.dart` byte layout: 125-byte size (must be 128); master at `p[100]` (must be `p[84]`); marker at `p[33..34]` (r9+ uses `p[125..127]`); `toBytes()` zeroes buffer |
| B2 | `nam_protocol.dart` N-family framing wrong — missing `04 02`, no pack7, no nonce, no CRC; `NO` looper doesn't exist; mix neutral defaults to 50 (must be 100) |
| B3 | BLE layer not wired — no RX parser, no SysEx reassembly, no NR paging, no write queue |
| B4 | Stock effect catalog deleted — can't pick or parameterize a reverb/delay/etc. |
| B5 | No preset-switch UI |
| B6 | Wrong save path (`0x75 30` EEPROM-only, not NS op2) |

### Key state classes
- `AmpState` — `activeBankSlot`, `slotAlgoIds[9]`, `assignSlotAlgo()`, `setSlotParam()`
- `ConnectionState` — BLE scan / connect / V5 detection
- `NamLibraryState` — compatible capture IDs, TONE3000 search results

### DSP Library feature (Sprint 2)
Long-press any chain block → `DspLibrarySheet` → pick Tremolo / Phaser / AutoWah → adjust params with faders → Assign → sends NC + NW SysEx.

---

## 8. Process Rules — Always Follow

### Model selection

| Use Opus 5.5 for… | Use Sonnet for… |
|-------------------|-----------------|
| Any firmware source `.cpp` / `.hpp` changes | UI-only Flutter/Dart widget tweaks |
| BLE/MIDI/CC/SysEx protocol design | Catalog data entries (`kDspCatalog`) |
| Feasibility analysis or RE research | Doc comments or string literal updates |
| Anything that could brick the amp or corrupt data | Small fixes with a fully-defined spec |
| Multi-file refactors touching core state or protocol | Documentation updates |

**Default: when in doubt, use Opus 5.5.**

### No-guessing rule

Every firmware claim must cite one of:
1. `mighty-tone/docs/SPACE-PLATFORM-REFERENCE.md` — always wins
2. `mighty-tone/docs/FIRMWARE-HANDOFF-V3.md` — session history
3. `mighty-tone/docs/FIRMWARE-MOD-RESEARCH.md` — chip details, hooks, REA findings
4. `mighty-tone/firmware/v5/src/target/link/*.cpp` — V5 source (wins over docs for V5 behaviour)
5. Direct REA output (Ghidra / REA MCP disassembly)

If not in these sources: say "we need to check the RE" and use REA MCP (`user-rea`). Never say "I think" or "probably" about firmware internals.

### Mandatory context for any firmware agent
Every agent that touches firmware MUST read these three docs **before** any analysis or code changes:
1. `mighty-tone/docs/SPACE-PLATFORM-REFERENCE.md`
2. `mighty-tone/docs/FIRMWARE-HANDOFF-V3.md`
3. `mighty-tone/docs/FIRMWARE-MOD-RESEARCH.md`

### North Star check
Evaluate every firmware decision against `mighty-tone/docs/NORTH-STAR-VISION.md`. If a proposed change conflicts, flag it explicitly before implementing.

---

## 9. Document Pointers

| Topic | Read this |
|-------|-----------|
| Current firmware state, session history | `mighty-tone/docs/FIRMWARE-HANDOFF-V3.md` |
| Authoritative protocol (BLE, CC map, preset bytes, SysEx table) | `mighty-tone/docs/SPACE-PLATFORM-REFERENCE.md` |
| App V1 task list (T1–T12), gap analysis, session plan | `mighty-tone/docs/EXECUTION-PLAN.md` |
| Chip details, REA hooks, reverse-engineering findings | `mighty-tone/docs/FIRMWARE-MOD-RESEARCH.md` |
| Project vision (V1 → V2 → V3) | `mighty-tone/docs/NORTH-STAR-VISION.md` |
| AI tone generation architecture | `mighty-tone/docs/AI-TONE-GENERATION.md` |
| TONE3000 API client reference | `mighty-tone/docs/TONE3000-API.md` |
| DSP effects library spec (78 effects, CPU/mem/primitives) | `mighty-tone/docs/DSP-EFFECTS-LIBRARY-SPEC.md` |
| All firmware build verifications r1–r22 | `mighty-tone/firmware/v5/VERIFICATION-V5.md` |
| Audio signal path RE; global EQ DSP model | `mighty-tone/firmware/rea-audio-analysis.md` |
| EEPROM, BLE/MIDI, UI RE; 4 NUX app conflicts | `mighty-tone/firmware/rea-global-analysis.md` |
| Compact agent reference for `app/lib/` | `mighty-tone/app/CLAUDE.md` |
| Correct N-family framing to port | `~/.research/mighty-nam/app/lib/nam/nam_tone_client.dart` |
| Stock catalog (29 amps, 34 cabs, all effects + byte offsets) | `knowledge/device/mighty-space.json` |
| Agent model selection rules | `.cursor/rules/agent-model-selection.mdc` |
| No-guessing rule | `.cursor/rules/firmware-re-truth.mdc` |

---

## 10. V1 → V2 → V3 Scope Summary

| Version | Scope |
|---------|-------|
| **V1** | BLE connect; show/switch 7 NAM presets; volume/EQ/effects on/off + params; save/load; SPCNAM01 detection via `NP 00` → `0x4E4C4B31`. **Excludes:** NAM upload, TONE3000 download, more slots, meters, PEQ, QR, tuner, drums/looper, desktop. |
| **V2** | NAM library + TONE3000 download + BLE upload (NL/MPL1 + `NA 01`); more preset slots; CPU + output clipping meters (NP pages 8, 112–115); version identity hook |
| **V3** | NAM pedal slot (Option A trampoline or Option B SDRAM first); PEQ (type 5, `p[36..47]`); AI tone generator (Gemini + Dart `ToneCompiler`); primitive-graph effects engine |

---

*Reference card — distilled from FIRMWARE-HANDOFF-V3.md (Session 8), SPACE-PLATFORM-REFERENCE.md, NORTH-STAR-VISION.md, AI-TONE-GENERATION.md, and the two cursor rules. When in doubt, go to the source docs listed in §9.*
