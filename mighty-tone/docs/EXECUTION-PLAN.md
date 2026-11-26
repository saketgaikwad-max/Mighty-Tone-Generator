# Space Tones — Project State Audit & Execution Plan

**Date:** 2026-11-20
**Scope:** Flutter app (`app/`), design (`mockups/`), firmware (`firmware/v5`, r9), TS/Vite project (repo root), protocol layer.
**Method:** Every Dart file under `app/lib/` was read (41 files, ~12.1k lines, not 37). Claims were checked against `docs/SPACE-PLATFORM-REFERENCE.md` (authoritative, written against r6) and `firmware/v5/VERIFICATION-V5.md` §16 (the r9 delta).

---

## TL;DR

- **The UI is real; the device layer is not.** The 11 Boss widgets and 5 screens are finished, good-quality Flutter UI that matches the mockup. **Not one byte is ever sent to the amp.** `BleMidiService` is never instantiated, and every send path is a `// TODO`.
- **Two BLOCKERS sit in the foundation.**
  - `preset.dart` and `chain.dart` use a made-up 125-byte layout: master volume lands on the first name byte (p[100]), and slot headers are written at `i*8` offsets.
  - `nam_protocol.dart` frames every V5 "N" command wrongly: no `04 02` command id, no pack7, no nonce, no CRC.
  - Firmware detection, slot names, NAM knobs and saving all depend on these two layers.
- **The domain model contradicts the firmware.** The app models every chain slot as a TONE3000 NAM capture, and the stock NUX effect catalog was deleted from `effect.dart`. SPCNAM01 has **one** NAM node. Comp, drive, mod, delay, reverb, cab and EQ are stock NUX blocks with model indices and P1..Pn bytes. Today the app cannot pick a stock reverb or set its decay.
- **It has never compiled.**
  - There is no Flutter SDK on the machine and no `android/`, `ios/` or `macos/` folders.
  - `app/test/` is empty.
  - There is at least one known compile error: `slot.loadedEffect` in the patches screens.
- **The firmware is done (r9).** One app-facing change since the platform reference: **the NAM marker moved from p[33..34] to p[125..127]**. The app must preserve the tail bytes and treat p[33..34] as plain stock AMP P7/P8 (50/50).
- **V1 is about 25–32 agent-hours away**, not the 4.5 hours in `PROJECT-PLAN.md`. Most of that is protocol and model work, and much of it can be ported from `~/Guitar/.research/mighty-nam/app`, which already has correct V5 framing (`nam_tone_client.dart`) and a strict `.nam` → MAP2 converter (`packages/nam_link/lib/src/model.dart`).

---

## Section 1 — What actually exists today

Legend: **REAL** = working logic, matches the firmware. **PARTIAL** = real code with material gaps. **WRONG** = code exists but contradicts the platform reference. **STUB** = shape only, TODOs, fakes success. **MISSING** = no code.

### 1.1 Flutter app — build and platform

| Item | State | Evidence |
|---|---|---|
| Flutter SDK | **MISSING** | `which flutter` → nothing; `~/flutter`, `/opt/homebrew/bin/flutter` absent |
| Platform folders (`android/`, `ios/`, `macos/`) | **MISSING** | `app/` contains only `lib/ assets/ test/ pubspec.yaml CLAUDE.md STATUS.md` |
| BLE permissions (Info.plist, AndroidManifest) | **MISSING** | No platform folders |
| `pubspec.yaml` | REAL | SDK `>=3.2.0 <4.0.0`, Flutter `>=3.16`; riverpod 2.4, go_router 13, flutter_reactive_ble 5.3, hive 2.2, webview_flutter, qr_flutter, mobile_scanner, http, crypto. `riverpod_generator` and `hive_generator` are declared but unused. No `flutter_secure_storage`. |
| Compiles? | **Never compiled** | Known error: `ChainSlot` has no `loadedEffect` (`patches_screen.dart:140-141`, `patches_sheets.dart:24-26`). Expect more on the first `flutter analyze`. |
| Tests | **MISSING** | `app/test/` is empty |
| Assets | PARTIAL | `ShareTechMono-Regular.ttf` is present; `assets/images/` is empty. The theme references `fontFamily: 'Archivo'`, which is not bundled (falls back silently). |

### 1.2 Flutter app — models (`lib/core/models/`)

| File | Lines | State | Notes |
|---|---|---|---|
| `preset.dart` | 242 | **WRONG — BLOCKER** | 125 bytes instead of 128. `_masterVolumeOffset = 100` is the first name byte; MASTER is p[84] (CC 73). `toBytes()` builds a zeroed buffer instead of preserving the bytes it read, which breaks rule §2.4-1 and drops count bytes, name, tail and LINK bytes. It always writes the marker at p[33..34] = 78/2: wrong for r9 (marker now p[125..127]), and version 2 implies a record level. NAM tone values are clamped to 127, not 96/24/100. |
| `chain.dart` | 313 | **WRONG — BLOCKER** | `toBytes()` writes `slotType.index` at `i*8`, puts SHA-256 bytes into parameter bytes, and fills LINK bytes 89..99 with Dart enum indices, not node ids. `fromBytes()` mirrors the same fiction. The whole model is "each slot holds a `NamCapture`". |
| `effect.dart` | 139 | **WRONG model** | The `EffectSlotType` order (gate, comp, fxa, fxb, drive, nam, cab, eq, mod, delay, reverb) does not map to firmware nodes 0..10 (WAH, CMP, EFX, AMP/NAM, EQ, NG, MOD, DLY, RVB, CAB, SR). FX A/B are NF blocks, not nodes. The stock effect catalog was explicitly deleted ("all-NAM architecture"). `namToneParameters` ranges are right (96/24/24/24/100/96), but labels 4–5 should be **Mix** and **Output**, not Level and Master. |
| `nam_capture.dart` | 213 | REAL | Fine as TONE3000 metadata. `effectParams` defaults to one Level fader, which is harmless. |
| `peq_model.dart` | 135 | PARTIAL (V3) | A 16-byte placeholder layout with 0..127 and ±18 dB. The §6 PEQ spec is EQ type 5: 12 bytes at p[36..47], values 0..100, log frequency, ±12 dB. Not V1. |

### 1.3 Flutter app — protocol (`lib/core/protocol/`)

| File | Lines | State | Notes |
|---|---|---|---|
| `midi_protocol.dart` | 817 | PARTIAL | **Correct:** CC numbers 0–123, `PresetIndex` byte offsets 0..124, CC and PC builders, the stock SysEx envelope. **Wrong or dangerous:** amp-CC comments are stale. `ParsedPreset.toBytes()` zeroes bytes it doesn't model. `savePreset()` = `0x75 30 slot` writes EEPROM only, which V5 ignores (§7-5). `resetAll()` is exposed (§7-8). `setSlotOrder` sends whatever length it is given; it must be exactly 9. There is no RX parser, and the `isSysEx` / `parseCC` helpers assume one complete message per notification. |
| `nam_protocol.dart` | 655 | **SPLIT** | **REAL:** `crc32`, `TransferPacket` (MPL1 header and CRCs), `ModelTransferClient` (HELLO/BEGIN/DATA/COMMIT/ABORT with capability check), `SimulatedTransport`. All of these match §4.3. **WRONG — BLOCKER:** every `NamProtocol` builder emits `F0 43 58 70 4E <dir> 'X' …` where V5 needs `F0 43 58 70 04 02 4E <letter> 01 …`. There is no pack7, no 5×7 CRC, no nonce, no active-slot field and no NR paging. It invents `NO` (looper), which does not exist. `NamToneParams.level` defaults to 50, but that byte is mix and its neutral value is 100. |
| `ble_midi_service.dart` | 423 | PARTIAL | `ReactiveBleAdapter` does real work: service-UUID scan, connect with timeout, write-without-response, notify subscribe. **Missing:** BLE-MIDI RX parsing (header and timestamp bytes, running status), SysEx reassembly across notifications, TX packetization above MTU, the write queue, 10 ms pacing and CC coalescing, the MTU request, propagating remote disconnects into state, the device name (it uses the id), and adapter status. **Never instantiated anywhere in the app.** |
| `tone3000_client.dart` | 499 | REAL | PKCE, refresh with epoch guard, catalog/detail/models, streaming download with ≤4 redirects, https:443 only and cross-origin `Authorization` stripping. **Gaps:** the client id `t3k_pub_space_tones_v1` is a placeholder; `isCompatible` only checks `architecture_version == 2` (it needs the strict §4.1 A2-Lite check); there is no session store implementation. |
| `tone3000_auth.dart` | 92 | REAL | Types only |
| `tone3000_catalog.dart` | 124 | REAL | Mapping and redirect validation. Duplicate `crc32`. |

### 1.4 Flutter app — state (`lib/core/state/`)

| File | Lines | State | Notes |
|---|---|---|---|
| `connection_state.dart` | 167 | **STUB** | State class only. `startScan()`, `connect()` and `disconnect()` set fields and do nothing else. `isNamFirmware` is never computed. |
| `amp_state.dart` | 357 | PARTIAL | Selection, undo/redo (depth 50), optimize and amp+cab auto-bypass are real **local** logic. There are 9 TODOs and zero device I/O. It sits on the broken `chain.dart` and `preset.dart`. |
| `patches_state.dart` | 157 | STUB | Hive code exists, but **the `presets` box is never opened** (`main.dart` only calls `Hive.initFlutter()`). `_box()` returns null, so saving and loading silently do nothing. `sendToAmp()` fakes success. `devicePresets` is never populated. |
| `nam_library_state.dart` | 339 | PARTIAL | `browseTone3000` and `downloadCapture` call the real client, but **the downloaded bytes are discarded**, because `toneToCapture` keeps only hash and size. `loadFromDevice`, `transferToDevice` and `offloadFromDevice` are stubs that fake success; offload is impossible on V5. `totalStorageBytes = 7*52*1024` (`app/STATUS.md` says this was fixed; it was not). Tokens sit in plain provider state. |
| `tone3000_session.dart` | 65 | REAL | UI session enum |

### 1.5 Flutter app — screens (`lib/features/`)

| Screen | Files / lines | UI | Data | Notes |
|---|---|---|---|---|
| Amp | `amp_screen` 770, `chain_strip` 309, `effect_editor` 492 | REAL | Local only | **Meters are hardcoded** (0.72 / "47%"). Patch arrows and the bank strip are **not tappable**, so there is no way to switch preset. Mobile, Share QR, Load QR and More do nothing. The STEREO toggle is cosmetic and infeasible on the firmware. The EQ slot opens the **parametric** editor (V1 firmware has graphic, 10-band and cut EQ only). Empty slots say "load a NAM capture", and there is no stock model picker. |
| Patches | `patches_screen` 375, `patches_sheets` 146 | REAL | Empty or fake | **Compile error** (`loadedEffect`). The amp tab always shows 7 × "Empty". "SEND TO AMP" fakes success. |
| NAM Library | `nam_library_screen` 307, `nam_browse_section` 149, `nam_capture_row` 355 | REAL | Wired to provider | OAuth is a TODO. It offers "REMOVE from amp", which V5 has no op for. The storage meter is wrong (52 KB per slot). |
| Drums | `drums_screen` 513 | REAL | **Mock** (`setState`) | Waveform and "0:12 / 0:30" are fake. **On V5, drum and looper audio are not processed** (§3.6). Hide this tab on SPCNAM01; don't wire it. |
| Settings | `settings_screen` 391, `settings_modules` 288 | REAL | Hardcoded | Firmware shows a const `'SPCNAM01 v1.0'` and `'NAMLNK29'`. The scan sheet never lists devices. Tuner, Speaker EQ, USB, MIDI and About rows do nothing. Buffer size is local only, though `NB` exists. |
| Tuner | `features/tuner/` | — | — | **MISSING** (empty directory) |

### 1.6 Flutter app — widgets and infrastructure

| File | Lines | State |
|---|---|---|
| `boss_fader`, `boss_module`, `boss_switcher`, `boss_seven_segment`, `boss_led`, `boss_lcd_panel`, `boss_action_button`, `boss_footswitch`, `boss_stomp_pad`, `app_shell`, `chain_block_card` | 45–729 each | **REAL.** Finished presentational widgets with custom painters, press states, pulse animation and precision drag. Reusable as-is. |
| `boss_theme.dart` | 136 | REAL. `BossColors` and `BossTheme.dark`. (`app/STATUS.md` mentions a `BossTextStyles` class that doesn't exist.) |
| `router.dart`, `main.dart` | 30, 26 | REAL. GoRouter `ShellRoute` with 5 tabs and a Riverpod `ProviderScope`. No Hive box open. |

**Status docs are unreliable.** `app/STATUS.md` and `app/CLAUDE.md` claim:

- "Full 125-byte binary serialization is implemented and ready."
- "moduleLink … implemented in app."
- "totalStorageBytes fixed."
- "BossTextStyles."

All four are false. Treat both files as stale until they are rewritten.

### 1.7 Design

| Item | State | Notes |
|---|---|---|
| `mockups/index.html` (1195 lines) | **REAL, good quality** | Space Tones in the Boss AE language. All 5 screens at 390×844, interactive, with 10 screenshots in `mockups/screens/`. 14 feedback items applied (F001–F014). Figma assets are in `mockups/assets/boss/`. |
| Design tokens | REAL | CSS `:root` tokens (CURSOR-HANDOFF §3), already ported into `BossColors` |
| Design lock | **Not done** | `DESIGN-FEEDBACK.md` is empty. Phase 0 never closed, but Flutter was built anyway. |
| IA vs firmware | **Needs revision** | The mockup implies: a capture-per-block chain, a PEQ curve, a STEREO split, live OUT/CPU meters, a drums/looper screen and "Whole Bank" mode. On r9: only the NAM node is a capture; EQ is graphic (6-band at 100/220/500/1.2k/2.6k/6.4k, 10-band, or cut); stereo is infeasible; meters need NP pages; drums and looper are not processed. Bank colours differ from the hardware LED table (U13). |
| Not covered by the mockup | MISSING | Stock-effect model picker, stock-firmware warning screen, tuner, speaker EQ, USB routing, patch detail, TONE3000 sign-in and download flow, desktop layout |
| `design/mockups/index.html` (243 lines) | **Not Space Tones** | Low-fi mocks for the Mighty Tone Generator PWA ("Midnight Studio"). Ignore for this app. |

### 1.8 Firmware

| Item | State | Notes |
|---|---|---|
| Release build | **DONE** | `firmware/v5/out/NGA30W_SPCNAM01_v5_seeded_r9.bin`, sha256 `be54352c…dfb860` |
| Verification | DONE | 93/93 preset checks + 5/5 code checks. Emulation: guitar reaches TX with 0 faults, and slot levels are within 0.21 dB of each other. |
| r9 delta the app must honour | **App follow-up open** | NAM marker = `p[125]=78`, `p[126]` = 1 or 2, `p[127]` = record level (mode 2). `p[33..34]` = 50/50 are plain AMP P7/P8. CC 29/30 no longer break the marker, but **whole-record writes that zero p[125..127] still reset the NAM controls.** `SPACE-PLATFORM-REFERENCE.md` §2.1/§2.4 still describes r6 for bytes 33–35 and 125–127. |
| Seed defects in §4.2 | Fixed in r7/r8 | "Repair slot" is no longer needed for the shipped bank. |
| Stale artifacts | Ignore | `firmware/NGA30W_SPCNAM01*.bin` (v1–v4) and `firmware/BUILD-STATUS.md` (says "linking blocked") predate v5 |
| RE coverage | DONE | §1–§5 of the platform reference: 63% HIGH, 34% MEDIUM, 3% LOW. 15 hardware unknowns remain (§8); only U1 and U2 gate any phase (BLE NAM upload). |

### 1.9 TypeScript/Vite project (repo root: `package.json`, `src/`, `tests/`, `dist/`)

- **What it is:** "Mighty Tone Generator", a separate installable PWA that turns a natural-language request into a **stock-firmware** NUX QR patch. It's live on GitHub Pages and has 125 tests. It includes a tone engine, IR prep DSP, Gemini adapter and Dexie store, and all its docs (`docs/PLAN.md`, `ARCHITECTURE.md`, `ESTIMATES.md`, `HANDOFF.md`, `STATUS.md`, `AGENTS.md`) belong to it.
- **Needed for Space Tones V1?** No. Don't merge it, don't delete it.
- **Reusable assets:**
  - `knowledge/device/mighty-space.json` (171 KB): 29 amps, 34 cabs + 20 user IRs, every effect model with parameter `byteIndex`, with provenance. This is the source to generate the Dart stock catalog.
  - `src/codec/preset.ts`: byte-exact against 3 real QR fixtures. It's the reference for header encoding, chain parsing and the tempo tables.
  - `src/engine/*` and `knowledge/engine/*`: the starting point for the V3 AI tone generator.

### 1.10 Protocol layer summary

| Capability | State | Where it should come from |
|---|---|---|
| BLE scan/connect/write/notify | PARTIAL (not wired) | Keep `ReactiveBleAdapter` and finish it |
| BLE-MIDI framing (TX packetize, RX parse, SysEx reassembly) | **MISSING** | §1.2. Mightier `bleMidiHandler.dart`, but do **not** copy its `data[2..4]` RX shortcut. |
| Stock commands (PC, CC, `0C` live preset in 3 frames, `0D` chain, `14/15/19` state) | PARTIAL | §1.3, §1.6.3 |
| V5 N-family (NP/NS/NG/NV/NF/NA/NB/NU/NR, pack7, nonce, CRC) | **WRONG** | §1.6.4–1.6.10. Port `.research/mighty-nam/app/lib/nam/nam_tone_client.dart`, `fx_client.dart`, `onboard_presets.dart` |
| NR reply paging (NS replies arrive in about 9 pages on BLE) | **MISSING** | §1.6.9 |
| NAM upload (MPL1 over NL) | PARTIAL | Packet layer is REAL; NL framing and pack7 are MISSING |
| `.nam` → 8192-byte MAP2 slot (strict A2-Lite) | **MISSING** | Port `.research/mighty-nam/app/packages/nam_link/lib/src/model.dart` |
| TONE3000 | PARTIAL | Client REAL. OAuth UI, keychain store, local model persistence and real client id are MISSING. Upstream uses `flutter_web_auth_2` instead of a WebView. |
| USB transport (fallback if BLE can't carry big SysEx) | MISSING | Upstream `plugins/nam_device` (iOS/macOS) |

---

## Section 2 — Gaps vs `PROJECT-PLAN.md`

The original plan estimates ~4.5 hours for 52 tasks, and assumes "No Flutter project exists" and a 125-byte format. Both assumptions are now wrong. The estimates below are agent-hours of focused work (an agent session with tool calls and tests, not chat time).

| Phase | Already done | Genuinely missing | Revised effort |
|---|---|---|---|
| **0. Design lock** | Mockup v2 with 14 feedback items; tokens in Dart | Formal review (`DESIGN-FEEDBACK.md` is empty). IA changes forced by r9: stock model picker, graphic EQ, hide drums/looper/stereo/fake meters, 7-slot bank without "Whole Bank", stock-firmware warning screen. | 0.5 h human + 1 h agent (apply directly in Flutter; skip HTML iterations) |
| **1. Scaffold + BLE** | 1.2 Riverpod + GoRouter, 1.3 theme. 1.1 partially (lib + pubspec only). 1.4 adapter half-built. | 1.1 SDK + `flutter create` + permissions + first compile. 1.4 wiring and scan list. 1.5 **rewrite**: BLE-MIDI codec, N-family, NR paging, correlator. 1.6 detection via `NP 00` → `NLK1` (the version string won't say SPCNAM01). 1.7 **rewrite** as raw 128-byte model plus r9 marker. | **12–15 h** (was 45 min) |
| **2. Amp screen** | 2.1–2.8 widgets and layout all REAL. 2.4 chain strip and 2.5 editor exist. | 2.4 and 2.5 rebuilt on firmware nodes and the stock catalog. Graphic EQ widget. 2.9 meters (CPU possible now from NP 8; clipping needs V2 firmware). 2.10 every BLE send. Bank strip and arrows → PC. | **7–9 h** |
| **3. Patches** | 3.1 list UI, 3.2 detail sheet (shallow), slot picker sheet | Fix compile error. Populate from `NS op1` × 7. Save = `NS op2`. Rename (64-byte name via NS save). Phone library storing raw 128 bytes (open the Hive box). 3.4 `.mightytone` import/export. 3.5 QR (chain + sha256). | **3 h** for V1 (3.1–3.3); **+3 h** for 3.4–3.5 (V1.1) |
| **4. NAM library** | 4.1 and 4.2 UI. TONE3000 client. MPL1 client. | 4.3 NL framing over pack7 plus the NA re-arm after upload. A2-Lite converter. OAuth (`flutter_web_auth_2`) and keychain store. Persist downloaded bytes. Real client id. **4.4 offload/delete is impossible on r9; remove it from the plan and UI.** BLE path gated on U1/U2; USB fallback. | **10–14 h** (V2) |
| **5. Drums & looper** | Full UI mock | **Drums, looper and the stock tuner are not processed on V5.** Hide the tab when V5 is detected; keep it for stock firmware only. | **0.5 h** to hide. Real feature = firmware work (not planned). |
| **6. Settings** | UI rows, firmware banner shell | Banner and device info from NP pages 0/2/5/9/23/24/25. Stock-firmware warning. Tuner via `NU` (works only while listening is off). Speaker (global) EQ page (`1C`, CC 111–123; restored in r6). Buffer size via `NB` + NP 24. | **1 h** for V1 (banner + device); **+4–5 h** for tuner and speaker EQ (V1.1) |
| **7. Polish** | 7.1 undo/redo (local), 7.3 optimize (local) | Undo/redo must replay CCs or NG to the amp. Optimize must emit 9 node ids via `0D`. 7.5 battery (no battery source is specified for the Space; verify or drop). 7.6 reconnect with re-sync from the amp. 7.7 loading/empty/error states. 7.8 onboarding. | **6–8 h** |
| **8. Responsive + platform** | Nothing | Breakpoints; macOS (`flutter_reactive_ble` is **iOS/Android only**, so macOS needs another BLE plugin); icons; store metadata | **6–10 h** |

**Totals:** V1 critical path ≈ 25–32 agent-hours (Section 3). Phases 0–8 complete ≈ 50–70 agent-hours, plus hardware debug time.

---

## Section 3 — Critical path to V1

V1 = connects over BLE; shows and switches the 7 NAM presets; controls volume, EQ and effects on/off (plus parameters); saves and loads presets; detects SPCNAM01.

### 3.1 What is blocking V1 right now

| # | Blocker | Why it blocks |
|---|---|---|
| B0 | No Flutter SDK, no platform folders, code never compiled, no tests | Nothing can run on a phone |
| B1 | **`preset.dart` and `chain.dart` byte layout is wrong (BLOCKER)** | Master writes the name byte. Chain and LINK bytes are garbage. Any save would corrupt the record or fail `valid_effects`. The r9 marker (p[125..127]) isn't preserved, so NAM controls reset. |
| B2 | **`nam_protocol.dart` N-family framing is wrong (BLOCKER)** | `NP 00` (the only reliable SPCNAM01 test), `NS` (slot names and save), `NG` (NAM knobs) and `NF` (FX A/B) are all unreachable |
| B3 | BLE is not wired: no RX parser, no SysEx reassembly, no NR paging, no request/reply correlation | Even correct frames can't be read back. Live-preset (`0C`) and NS replies arrive split across notifications. |
| B4 | The all-NAM domain model has no stock effect catalog | "Control effects" is impossible: no model picker, no P1..Pn mapping, wrong EQ (PEQ instead of graphic) |
| B5 | No preset-switch UI | Bank strip and arrows aren't tappable; no PC is ever sent |
| B6 | The save path targets EEPROM | `0x75 30 slot` is ignored by V5 recall. It must be `NS op2` with model CRC (NP 5), CRC of the live preset re-read through `0C`, and buffer (NP 24). |

### 3.2 Minimum task set

| ID | Task | Files (new / rewritten) | Depends on | Agent-h |
|---|---|---|---|---|
| T1 | Install SDK; `flutter create --platforms=ios,android .` inside `app/`; BLE permissions; `flutter analyze` clean; delete `loadedEffect` uses | `app/ios/**`, `app/android/**`, patches screens | — | 1.5 (+0.5–1 h human for Xcode / Android SDK) |
| T2 | Raw 128-byte `PresetBytes` model: getters/setters per §2.1, r9 marker at 125..127, preserve-everything rule, `valid_effects` replica; golden tests from the r9 seeded records | `core/models/preset_bytes.dart` (replaces the byte code in `preset.dart` and `chain.dart`) | T1 | 2 |
| T3 | Generate the stock catalog from `knowledge/device/mighty-space.json`: node → models → params (byte index, CC). V5 save limits: EFX/MOD ≤ 13, DLY ≤ 5, cab ≤ 34. | `tool/gen_catalog.dart` → `core/models/stock_catalog.g.dart` | T1 | 1.5 |
| T4 | BLE-MIDI codec: TX `80 80 …` with packetization, RX parser with running status, SysEx reassembly | `core/protocol/ble_midi_codec.dart` + tests | T1 | 1.5 |
| T5 | V5 N codec: pack7, 5×7 words, nonce, CRC32, NR page fetch/reassembly. NP / NS(op1–3) / NG / NF / NA / NB clients ported from upstream `lib/nam/*`. Keep the MPL1 classes, delete the `NamProtocol` builders. | `core/protocol/v5_codec.dart`, `v5_client.dart`; trim `nam_protocol.dart` | T4 | 3 |
| T6 | Transport: single in-flight write queue, ≥10 ms gap, CC coalescing, MTU request 247 with fallback to 20, request/reply correlator with timeouts, remote-disconnect handling | `ble_midi_service.dart` | T4 | 2 |
| T7 | Device session: handshake steps 0–6 of §1.3, SPCNAM01 detection (`NP 00` within 500 ms), stock fallback mode, re-sync on PC/`7E`/reconnect (the amp is the source of truth). Wire `ConnectionNotifier` and the real scan list. | `core/state/device_session.dart`, `connection_state.dart`, `settings_screen.dart` | T5, T6 | 2.5 |
| T8 | `AmpNotifier` on `PresetBytes`: CC edits (bypass = `model\|0x40`, model change sends all params), NG for the 6 NAM knobs (debounced, real active slot + model CRC), CC 73 master, graphic EQ CC 31–42, `0D` with exactly 9 ids, NF for FX A/B. Never CC 29/30, never `0B`. | `amp_state.dart` | T2, T3, T7 | 3 |
| T9 | UI adaptation: node-based chain strip; editor with stock model picker and per-model params; graphic EQ (6-band/10-band/cut); NAM card with 6 knobs (Gain, Bass, Mid, Treble, Mix, Output); remove STEREO, fake meters and the PEQ editor; bank strip and arrows send PC | `amp_screen`, `chain_strip`, `effect_editor`, `chain_block_card` | T8 | 3 |
| T10 | Presets: 7 slots from `NS op1` (name, 128-byte effects, occupied mask from NP 25); switch via PC then re-read `0C`/NG/NF; save/rename via `NS op2`; phone library stores raw 128 bytes (open the Hive box) and "apply to current slot" = CC/`0D`/NG/NF diff, then save. Block PC to empty slots. | `patches_state.dart`, `patches_screen.dart`, `main.dart` | T5, T8 | 3 |
| T11 | Settings banner from NP 0/2/5/9/23/24/25; hide Drums tab and tuner on V5; stock-firmware warning | `settings_screen.dart`, `app_shell.dart`, `router.dart` | T7 | 1 |
| T12 | Hardware integration: flash r9 if not already on the unit; resolve U1/U2 for small frames; fix whatever breaks | — | T7–T11 | 3–5 |

**Total: ≈ 27–30 agent-hours of tasks plus hardware debug, so 25–32 agent-hours** depending on how much ports cleanly from upstream. T2, T3 and T4 can run in parallel, so wall-clock is closer to 18–22 hours.

### 3.3 V1 explicitly excludes

NAM upload, TONE3000 download-to-amp, more slots, meters fed by new firmware pages, PEQ, QR share, tuner, drums/looper, desktop layout.

---

## Section 4 — North star path (V1 → V2 → V3)

An "agent-session" is about 1 hour of focused Cursor time. Firmware changes follow the established loop: edit `firmware/v5/src`, rebuild r10+, run the verifier and emulation, then the hardware ladder (§8 of VERIFICATION-V5).

### 4.0 Cross-version prerequisite

**Version identity and feature bits (platform reference §6, last row).** Re-enable the `0x1502c` version hook so it reports `SPCNAM01`, and expose a feature bitmask via NP page 1. Without it, the app can't tell r9 from r10+ and has to probe page by page. Effort: firmware low (1 session) + app 0.5 session. **Do this first in V2.**

### 4.1 V2 — NAM library, upload, more slots, meters

| Area | Firmware change (§6 / §4.5) | App change | Sessions |
|---|---|---|---|
| NAM upload to amp | **None.** NL/MPL1 already exists. If U1/U2 fail on BLE (multi-packet 330-byte frames app → amp, or the unpaged 65-byte NL reply), route NL replies through `mpp_reply_send` (small patch). | NL framing over pack7; HELLO→BEGIN→32×DATA→COMMIT; poll NP 5/9/4; **`NA 01` re-arm**; then `NS op2` with sha256 + name. USB fallback via upstream `nam_device` plugin. | App 2–3 (+1 firmware if U2 fails) |
| A2-Lite converter | None | Port `nam_link/model.dart`. Strict check: WaveNet 0.7.0, 48 kHz, 1871 weights, Slimmable submodel. Show "not A2-Lite" on mismatch. | 1 |
| TONE3000 | None | `flutter_web_auth_2` PKCE, `flutter_secure_storage` session store, real `t3k_pub_` id, persist `.nam` + slot bytes + sha256 locally, filter to `architecture_version == 2`, amp+cab → bypass node 9 before save | 2–3 |
| More preset slots (14+) | §4.5: keep **bank × 7** (hardware still sees slots 0..6). Bank index in NGB1 globals. `NS op 4 <bank>`, NS v2 (occupied mask → 3 × 7 bits), NP 26 for high mask bits, headers loaded on demand (RAM ~644 B free). Flash: +1 pair in `0x303A0000`; more needs a proven-unreferenced retired-model region (model 16 data ~217 KB ≈ 13 pairs) or single-copy slots. | Bank selector UI; NS v1/v2 negotiation; bank-aware slot list | Firmware 4–6, app 1–2 |
| Output clipping meter | §6: count `|y| ≥ 0.875` in `mpp_output_protect` and ADC `|x| ≥ 0.99` plus NAM out > 1.0 in `mpp_probe_audio`; NP 112–115 (115 = clear). RAM 16 B. Low / low. | Poll every 500 ms; OUT meter = peak bits + clip LEDs | Firmware 1, app 0.5 |
| CPU meter | **Already possible on r9**: NP 8 (worst GPT ticks out of a 166.7 tick budget; fault at ≥150). Optional NP 116 smoothed load. Very low. | Replace the hardcoded "47%" with `np8 / 166.7`. **Move this into V1.1.** | Firmware 0–0.5, app 0.5 |

**V2 total: ≈ 14–20 sessions** (firmware ~6–9, app ~8–11).

### 4.2 V3 — NAM pedal slot, PEQ, AI tone generator

| Area | Firmware change (§6) | App change | Sessions |
|---|---|---|---|
| Parametric EQ | **EQ type 5** in node 4: 4 bands × (freq, gain, Q) = p[36..47]; freq log 20 Hz–20 kHz, gain ±12 dB (50 = 0), Q 0.3–10 log; biquads with smoothing; raise `valid_effects` EQ max to 5. CC 4 = 5, CC 31–42 live. **Rated low/low, about 1–2 GPT ticks**, which contradicts `app/CLAUDE.md`'s "medium-hard". | Rewrite `peq_model.dart` to the 12-byte 0..100 mapping; draggable curve widget | Firmware 2–3, app 2 |
| NAM pedal (capture as drive) | **Option A (single NAM):** a per-preset flag (record extension `'NM01'` @7844) makes node 3 call the original stock amp body through a trampoline at the displaced `0x5460` prologue and runs NAM at node 2 (EFX). Only the 22 non-retired amps. New `N M` message plus NP page for mode. Medium risk: trampoline correctness, combined CPU unknown. **Option B (dual NAM):** needs SEMC SDRAM. Run the probe image first; ~30% chance it's present and fast enough. | Chain UI must again offer the stock amp list (node 3) when in pedal mode. Drive slot browses TONE3000 pedal captures. CPU guard from NP 8. | Firmware 6–10 (A), +2 SDRAM probe before B; app 2–3 |
| AI tone generator | None | On-device Gemini key (the user's), structured intent JSON → `PresetBytes` + TONE3000 search. Reuse the Mighty Tone Generator engine/knowledge (port the rule data to Dart, or call a shared JSON knowledge pack). | App 4–6 |

**V3 total: ≈ 16–26 sessions.**

### 4.3 Dependencies between versions

```text
V1 protocol core (T2, T4–T7) ──► everything else
V1 stock catalog (T3) ────────► V3 AI tone generator, V3 NAM-pedal chain UI
V2 identity / feature bits ───► every later app feature gate
V2 NAM upload + TONE3000 ─────► V3 NAM pedal (needs pedal captures on the amp), V3 AI (TONE3000 search)
V2 more slots (NS v2) ────────► app must support NS v1 and v2 forever (old r9 units)
V3 PEQ ───────────────────────► independent; low risk, so it can be pulled into V2
V3 NAM pedal Option B ────────► gated on the SDRAM probe result
```

**Recommendation:** pull PEQ and the NP-8 CPU meter forward. They are the cheapest visible wins in the whole roadmap.

---

## Section 5 — Recommended next 3 sessions

**Homework before session 1 (human, about 30–45 min):** install Flutter (`brew install --cask flutter`, or FVM), Xcode with command-line tools, and the Android SDK. Run `flutter doctor` until it's green for at least one physical phone. Confirm the unit runs r9 and that stock DFU restore has been exercised once (ladder prerequisite).

### Session 1 — Compile, then fix the foundation (no hardware)

**Goal:** the app builds; the byte model and codecs are correct and unit-tested.

1. **Main agent (sequential, about 20 min):**
   - In `app/`, run `flutter create --platforms=ios,android --project-name space_tones .`. Keep `lib/` untouched.
   - Add BLE permissions:
     - iOS `Info.plist`: `NSBluetoothAlwaysUsageDescription`.
     - Android manifest: `BLUETOOTH_SCAN` with `neverForLocation`, `BLUETOOTH_CONNECT`, and legacy `ACCESS_FINE_LOCATION` for API ≤ 30.
   - Remove both `loadedEffect` references.
   - Run `flutter pub get && flutter analyze` and fix errors until clean.
2. **Agent A (high effort; parallel after step 1):** create the codec files and their tests.
   - New files: `lib/core/models/preset_bytes.dart`, `lib/core/protocol/ble_midi_codec.dart`, `lib/core/protocol/v5_codec.dart`.
   - Port from `~/Guitar/.research/mighty-nam/app/lib/nam/{nam_tone_client,fx_client,onboard_presets}.dart`, but use the r9 marker (125..127).
   - Tests in `app/test/`:
     - Decode the NP 0 reply from platform reference §1.3 step 3 to `0x4E4C4B31`.
     - pack7 round-trip.
     - NG write frame byte-for-byte against upstream.
     - NR page reassembly.
     - Round-trip of all 7 r9 seeded records. Extract `record+128` for each slot from `firmware/v5/out/spcnam01-v5-payload-seeded_r9.bin`, using the offsets in `firmware/v5/seed_v5_bank.py` / `probe_r9_marker.py`; commit them as `test/fixtures/r9_slot{0..6}.bin`. Check `p[84]` = 87/40/78/89/46/56/70 and slot 0 `p[33..35]` = 50/50/7, `p[125..127]` = 78/1/7.
     - `valid_effects` replica.
3. **Agent B (lightweight; parallel):** write `app/tool/gen_catalog.dart`, which reads `knowledge/device/mighty-space.json` and emits `lib/core/models/stock_catalog.g.dart` (node id, models, params with `byteIndex` and CC, V5 save limits). Add a test that the counts are 29/34/3/14/14/6/6.
4. **Test:** `flutter analyze` clean, `flutter test` green, `flutter build apk --debug` (or an iOS simulator build) succeeds.
5. **Don't touch** screens beyond the compile fixes.

### Session 2 — Connect, detect, read the bank (hardware)

**Goal:** the phone connects to the Space, says "SPCNAM01 detected", and lists the 7 real slot names.

1. **Agent A:** rewrite `ble_midi_service.dart`.
   - Write queue, ≥10 ms gap, CC coalescing, MTU 247 request, correlator keyed on command id and nonce with a 1 s timeout, remote-disconnect handling.
   - Add `lib/core/state/device_session.dart`, which runs handshake §1.3 steps 0–6: scan with service UUID **and** `MIGHTY` / `NUX NGA` name prefix; connect; wait 1 s; version query; `NP 0`; NP 2/5/9/23/24/25; `NS op1` × 7 sequentially; `0C`.
   - Wire `ConnectionNotifier` and make the scan sheet list real devices.
2. **Main agent:** feed the Settings firmware banner and device module from the session (`NLK1`, ready, running, model CRC, listen, buffer, occupied mask). Remove the hardcoded `'SPCNAM01 v1.0'` and `'NAMLNK29'`. Hide the Drums tab when V5 is detected.
3. **Hardware test (on a phone):**
   - Log every TX/RX frame to a debug console screen. This is cheap and pays for itself immediately.
   - Pass criteria: NP 0 returns `NLK1`; NP 25 shows the occupied mask `0x7F`; 7 names appear (slot 0 Twin … slot 6 AC30); each NS reply is reassembled from its NR pages.
   - Also send one `NG read` (13 B) and one `NF read` (14 B) and confirm replies. This is the first evidence on U1.
4. **Stop rule:** if NS paging fails, capture the raw notifications and stop. Don't guess.

### Session 3 — Switch, control, save (hardware)

**Goal:** V1 alpha. Switch presets, turn the knobs, toggle blocks, save.

1. **Agent A:** rebuild `amp_state.dart` on `PresetBytes` + session.
   - PC 0..6, then re-read `0C`/NG/NF.
   - NG write for the 6 NAM knobs (debounced, about 30 ms, with the real active slot and model CRC).
   - CC 73 master, CC *k* bypass, model change followed by full parameter CCs, graphic EQ CC 31–42.
   - `NS op2` save: re-read `0C`, compute CRC, use NP 5 model CRC and NP 24 buffer.
   - Undo/redo replays the inverse CC or NG.
2. **Agent B (parallel, UI only):** update `chain_strip.dart`, `chain_block_card.dart`, `effect_editor.dart` and `amp_screen.dart`.
   - Node-based blocks.
   - Stock model picker plus per-model faders from the catalog.
   - Graphic EQ sliders.
   - NAM card labelled Gain/Bass/Mid/Treble/Mix/Output.
   - Tappable bank strip and arrows.
   - Remove the STEREO toggle, the hardcoded meters and the PEQ editor.
   - `patches_screen.dart` reads the 7 NS headers.
3. **Hardware test checklist:**
   - Every slot switches with audio.
   - NAM gain change is audible and survives a PC away and back once saved.
   - Reverb on/off works and its decay changes.
   - Master CC 73 works.
   - Save, power-cycle, and the edit persists.
   - Moving AMP P7/P8 does **not** reset NAM controls (r9 CC 29/30 immunity).
   - A PC to the current slot is ignored without error.
   - The app never offers an empty slot.

**After these 3 sessions:** V1 alpha covers all 5 V1 requirements on one phone. Still left for V1 proper (about 2 sessions): the phone preset library (raw bytes in Hive, then apply-and-save), chain reorder via `0D`, FX A/B via NF, reconnect polish, the NP-8 CPU meter, and rewriting `app/CLAUDE.md` and `app/STATUS.md` to match reality.

---

## Section 6 — Risk register (V1)

| # | Risk | Likelihood / impact | Mitigation |
|---|---|---|---|
| R1 | **The BLE module doesn't forward multi-packet SysEx (app → amp) or drops notifications over 64 B (U1/U2).** NG write is 26 B and NS op2 save is about 160 B packed, both above a 20-byte MTU payload. | Medium / **High**. Without it there is no knob control via NG and no save. | Request MTU 247 on connect. Test escalating sizes in session 2 (NF read 14 B → NG write 26 B → NS read ~33 B → NS op2). For the knobs, fall back to CC 23–28 clamped to 96/24/24/24/100/96, which is valid on r9 because the marker is no longer on CC 29/30. If saving fails, use USB (upstream `nam_device`) or a small firmware inbound-chunking patch. |
| R2 | **Wrong byte model or protocol corrupts presets or silently resets NAM controls.** The current code is wrong (B1/B2), the platform reference is r6 for bytes 33–35/125–127, and any whole-record write with p[125..127] = 0 drops the marker. | High if unaddressed / **High** | One raw 128-byte model that preserves every byte read; golden tests from the r9 seeded bank; a `valid_effects` replica before every `NS op2`; ban `0B`-B, `0x75 30`, CC 29/30 on V5 and full-preset pushes (§7 rules 1–8) in code with asserts. |
| R3 | **The toolchain has never been exercised.** No SDK, no platform folders, the code has never compiled, there are zero tests, and `flutter_reactive_ble` runs only on iOS/Android (no fast macOS loop). iOS needs signing to run on a device. | **High** / Medium (time sink) | Homework install; session 1 is compile-first; a debug frame console screen; an Android phone as the primary test device (no signing friction); an iPhone as secondary. Choose a macOS-capable BLE plugin only when Phase 8 starts. |
| R4 | **App ↔ amp state desync and silent-amp traps.** Panel button changes while disconnected; PC or CC 83 enabling an empty slot (`mpp_bank_clear` silences the amp); listening disarmed; a 200 ms mute on chain edits; an audible gap during `NS op2`; the NUX app used in parallel. | Medium / High (user hears silence and blames the app) | The amp is the source of truth: re-read `0C`/NP 25/NG/NF on connect, PC and `7E` notifies. Never push cached state. Block empty slots in the UI; never send CC 83. Show "saving…" during op2. Debounce NG and CC streams. Warn that the stock NUX app must not be used on V5 units. |
| R5 | **Agents build on stale specs.** `app/CLAUDE.md` and `app/STATUS.md` overstate completeness and repeat wrong facts (125-byte format, "moduleLink implemented", PEQ in V1, all-NAM chain, NAMLNK29). `PROJECT-PLAN.md` estimates are 5–7× low. The platform reference lacks the r9 marker rows. | High / Medium (rework, wasted sessions) | Make this document plus `SPACE-PLATFORM-REFERENCE.md` + `VERIFICATION-V5.md` §16 the only specs agents get. In session 1, rewrite `app/CLAUDE.md` and `app/STATUS.md` (and patch platform reference §2.1/§2.4 for r9). Every agent brief lists the "never" rules (§7) verbatim. |
