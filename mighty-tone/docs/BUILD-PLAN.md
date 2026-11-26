# Space Tones — Build Plan V1 → V3

**Date:** 2026-11-20 · **Status:** execution-ready
**Sources:** `EXECUTION-PLAN.md` (audit, T1–T12), `NORTH-STAR-VISION.md`, `PROJECT-PLAN.md`, `SPACE-PLATFORM-REFERENCE.md` (protocol truth, r6 + r9 delta), `firmware/v5/VERIFICATION-V5.md` §8/§16, `app/CLAUDE.md`, `app/STATUS.md`, `app/pubspec.yaml`.

## Totals

| Version | Fresh tokens (in + out) | Billed-equivalent* | Agent sessions | Human hours | Calendar @ 1 h/day |
|---|---|---|---|---|---|
| V1 | **≈ 0.89 M** (opus 0.55 M / sonnet 0.34 M) | ≈ 2.0 M | 19 (+2 reserve) | ≈ 7 h | 2–3 weeks |
| V2 | **≈ 1.66 M** (+0.14 M contingency) | ≈ 3.8 M | 24 (+3 reserve) | ≈ 9 h | 6 weeks (V2.0 week 6, V2.1 overlays week 8) |
| V3 | **≈ 2.5–3.5 M** (rough) | ≈ 6–8 M | 30–45 | ≈ 12 h+ | 8–12 weeks |

\* "Fresh" = prompt + files actually read + output. Agent loops re-send context every turn. With prompt caching those re-sends cost about 0.1×, but they show up as roughly 2–2.5× input volume. The daily budgets in §6 use the billed-equivalent figure.

**Unknowns that gate work. Each is a prerequisite test, not an assumption:**

| ID | Unknown | Gates | Test |
|---|---|---|---|
| U1 | BLE module forwards multi-packet SysEx app→amp | V1 save if MTU < ~170; all V2 NL upload | HW-1 ladder (§2.6) |
| U2 | 65-byte un-paged notification amp→app | V2 NL upload over BLE | HW-1 ladder (NL HELLO) |
| U3 | Negotiated MTU (Android / iOS) | Packet sizing | HW-1, log `requestMtu` result |
| U12 | Real NP 8 headroom with NAM + GEQ | V2 overlays and drums budget | HW-1, read NP 8 / NP 4 while playing |
| D1 | Which RAM a DaisySP overlay can use (≈644 B free) | V2 overlays | F2-04a spike |
| D2 | Stock drum renderer call contract (`0x13da0` / `0x140ee`) | V2 drums | F2-02a RE spike |
| D3 | Model-16 data region proven unreferenced | V2 slots + overlays | F2-00 audit |

---

## 1. Pre-work (human only, before any agent session)

| # | Task | Exact steps | Time |
|---|---|---|---|
| PRE-1 | Flutter + toolchains | `brew install --cask flutter` (or FVM). Xcode from App Store, then `sudo xcodebuild -runFirstLaunch` and `brew install cocoapods`. Android Studio → SDK Platform 34, platform-tools, cmdline-tools, then `flutter doctor --android-licenses`. Run `flutter doctor` until Android plus at least one other target are green. | 45 min active (+1–2 h unattended Xcode download) |
| PRE-2 | **Primary test device: Android** | Developer options, USB debugging, **Bluetooth HCI snoop log ON**, install nRF Connect. Why Android first: no signing friction, HCI logs for BLE debugging, and explicit `requestMtu(247)`. | 10 min |
| PRE-3 | Secondary device: iPhone (week 2) | Xcode → Accounts → free personal team. Enable Developer Mode on the phone and trust the Mac. Free-team builds expire after 7 days; the $99 program is optional until TestFlight. | 15 min |
| PRE-4 | Commit baseline | `git add mighty-tone/app mighty-tone/docs && git commit -m "space tones baseline"`, then `git checkout -b space-tones/v1`. Parallel agents need a clean diff base. | 5 min |
| PRE-5 | DFU restore drill (ladder prerequisite) | DFU = USB + CHANNEL held at power-on. Flash the **stock V3.0.4** container with NUX Device Updater 2.2.1 and confirm normal behaviour. Keep the stock container and updater offline. | 30 min |
| PRE-6 | **Flash r9** (not yet on hardware, per `STATUS.md`) | `shasum -a 256 firmware/v5/out/NGA30W_SPCNAM01_v5_seeded_r9.bin` must match the `.sha256` file. Flash via DFU, then run `VERIFICATION-V5.md` §8 rungs 1, 2, 3 and 7 (shortened soak, 10 min). Pass: all 7 slots play guitar audio. | 45 min |
| PRE-7 | First compile verification (after agent task V1-01) | `cd app && flutter run -d <android>`. The app launches and all 5 tabs render. | 15 min |
| PRE-8 | TONE3000 public client id | Register a public OAuth client with redirect `spacetones://oauth`. **Apply in week 1**; needed by week 5 (approval lead time unknown). Store as `--dart-define=T3K_CLIENT_ID=t3k_pub_…`, never in the repo. | 15 min + wait |
| PRE-9 | Gemini API key (V3 only) | aistudio.google.com → API key → `--dart-define=GEMINI_API_KEY` for dev. Users bring their own key in-app. | 5 min |

**Total ≈ 3 h active.** PRE-1/2/4/5/6 must finish before day 1 of V1. Agent task V1-00a/b needs no SDK and can run in parallel with PRE-1.

---

## 2. V1 Build Plan — ≈ 0.89 M fresh tokens · 19 sessions + 2 fix-up reserves · ≈ 7 human h

### 2.1 V1 definition (acceptance scope)

| # | Requirement | Mechanism (r9) |
|---|---|---|
| 1 | Compiles and runs on iOS and Android | `flutter create` + BLE permissions |
| 2 | Discovers and connects over BLE | Service UUID `03B80E5A…` + name prefix `MIGHTY` / `NUX NGA` |
| 3 | Detects SPCNAM01 | `NP 00` → `0x4E4C4B31` within 500 ms; otherwise stock mode with a warning |
| 4 | Displays and switches the 7 NAM slots | `NS op1` ×7 for names; PC 0..6, blocked on empty slots; then re-read `0C`/NG/NF |
| 5 | Controls amp parameters | Node CCs (bypass = `model\|0x40`), CC 73 master, NAM knobs via NG write (fallback CC 23–28, clamped), FX A/B via NF |
| 6 | Saves and loads presets | Amp: `NS op2` (crc of the re-read `0C`, NP 5, NP 24). Phone: raw 128 B + 32 B FX in Hive. "Apply" = diff → CC/NG/NF → optional save. |
| 7 | Signal chain, **view only** | Order from p[89..99] plus FX A/B by NF position. No reorder (V2). |
| 8 | **Graphic** EQ | Node 4: type 1 (6-band), type 3 (10-band), type 4 (cut); CC 4 + CC 31–42 |

**Out of V1:** NAM upload, TONE3000 to amp, chain reorder, meters, drums/looper, tuner, PEQ, QR share, macOS.

### 2.2 Parallelism analysis (T1–T12 → V1 tasks)

| EXEC task | V1 tasks | Hard dependency | Can run in parallel with | Notes |
|---|---|---|---|---|
| T1 | V1-01 | PRE-1 | V1-00a/b | Only serial gate for all code with tests |
| T2 | V1-02 | V1-01 | T3, T4, T5-codec | Pure Dart plus fixtures |
| T3 | V1-03 | V1-01 | T2, T4, T5 | Generator; sonnet |
| T4 | V1-04 | V1-01 | T2, T3, T5-codec | Pure codec |
| T5 | V1-05 (codec), V1-06 (client) | V1-05 needs V1-01 only; V1-06 needs V1-05 | T2, T3, T4 | **Split from EXEC (T5 no longer waits on T4).** The client targets an abstract `V5Transport`. |
| T6 | V1-07 | V1-04, V1-06 interface | V1-08, V1-09, V1-10 | |
| — | V1-08 contracts, V1-09 fake amp | V1-02, V1-03, V1-05 | V1-07 | **New.** Unlocks UI lanes before the state wiring exists. |
| T7 | V1-11 | V1-07, V1-08, V1-09 | V1-12…15 | |
| T11 | V1-12 | V1-08 | V1-11, V1-13…15 | Built against contract fakes |
| T9 | V1-13, V1-14 | V1-03, V1-08 | V1-11, 12, 15, 16, 17 | Two sonnet lanes; disjoint files |
| T10 | V1-15 (UI), V1-17 (state) | UI: V1-08. State: V1-11 + V1-16 send API | | |
| T8 | V1-16 | V1-02, 03, 11 | V1-17 if the V1-08 contract is frozen | |
| T12 | HW-1, HW-2, V1-20 | V1-11/12 (HW-1); all (HW-2) | — | Physical amp required |

**Minimum viable parallel groups ("waves"):**

| Wave | Concurrent sessions | Gate to start |
|---|---|---|
| W0 | V1-00a ∥ V1-00b ∥ PRE-1…6 | none |
| W1 | V1-01 (alone) | PRE-1, PRE-4 |
| W2 | **S-A** (V1-04+05+06) ∥ **S-B** (V1-02) ∥ **S-C** (V1-03) | V1-01 green |
| W3 | **S-D** (V1-07) ∥ **S-E** (V1-08+09) ∥ **S-F** (V1-10) | W2 merged |
| W4 | **S-G** (V1-11) ∥ **S-H** (V1-12) ∥ **S-I** (V1-13) | W3 merged (S-F not needed for S-G) |
| W5 | HW-1 ∥ **S-J** (V1-14) ∥ **S-K** (V1-15) | S-G, S-H, S-F merged |
| W6 | **S-L** (V1-16), then **S-M** (V1-17) | S-G merged |
| W7 | HW-2 → V1-20 fix-ups → V1-21 docs → V1-22 DoD | all |

Critical path: V1-01 → S-A → S-D → S-G → S-L → S-M → HW-2 → fix-up, i.e. **7 sequential agent sessions plus 2 hardware sessions.** Everything else runs alongside.

### 2.3 V1 task table

Token column = fresh input / output.

| Task ID | Description | Files to create/edit | Agent model | Est. tokens | Depends on | Parallelizable with |
|---|---|---|---|---|---|---|
| V1-00a | Protocol context pack. Patch the r9 rows in the platform reference. Rewrite agent docs. | **new** `docs/ref/PROTOCOL-CORE.md` (≤100 lines: GATT, BLE-MIDI framing, N framing, pack7, 5×7, nonce, NR, NP pages, NS/NG/NF layouts, handshake), `docs/ref/PRESET-128.md` (≤80: byte map, r9 marker, `valid_effects`, never-set bytes, serialization rules), `docs/ref/NEVER-RULES.md` (≤35); **edit** `docs/SPACE-PLATFORM-REFERENCE.md` §2.1/§2.4/§4.2/§5 (r9 marker rows), `app/CLAUDE.md` (≤120 lines, points at the ref pack, adds an empty `## Phase log`), `app/STATUS.md` | opus-5.5 | 50K / 15K | — | V1-00b, PRE-* |
| V1-00b | Design context pack | **new** `docs/ref/DESIGN-TOKENS.md` (≤60: `BossColors` names, type rules, constructor signatures of the 11 widgets) | sonnet | 35K / 5K | — | V1-00a |
| V1-01 | Scaffold and first compile | `flutter create --platforms=ios,android --project-name space_tones --org <rdns> .` inside `app/`. Keep `lib/`. `ios/Runner/Info.plist` (`NSBluetoothAlwaysUsageDescription`), `android/app/src/main/AndroidManifest.xml` (`BLUETOOTH_SCAN` neverForLocation, `BLUETOOTH_CONNECT`, `ACCESS_FINE_LOCATION` maxSdk 30), `android/app/build.gradle` (minSdk 23). `pubspec.yaml`: drop `riverpod_annotation`, `riverpod_generator`, `hive_generator`, `build_runner`; bundle `assets/fonts/Archivo-*.ttf` (OFL) or remove `fontFamily: 'Archivo'`. `analysis_options.yaml`. Remove `loadedEffect` in `patches_screen.dart` / `patches_sheets.dart`. Get `flutter analyze` clean and `flutter build apk --debug` passing. | sonnet | 60K / 10K | PRE-1, PRE-4 | V1-00a/b |
| V1-02 | Raw 128-byte preset model with golden tests | **new** `lib/core/models/preset_bytes.dart` (hold 128 B, typed getters/setters per §2.1, r9 marker p[125..127], NAM knob clamps 96/24/24/24/100/96, never synthesize), `lib/core/models/valid_effects.dart` (replica of the §2.3 gate), `tool/extract_r9_fixtures.py` (reads the seeded r9 payload using the offsets in `seed_v5_bank.py` / `probe_r9_marker.py`), `test/fixtures/r9_slot{0..6}.bin`, `test/models/preset_bytes_test.dart`. Mark the byte methods in `preset.dart` / `chain.dart` `@Deprecated`; **don't delete** them (that happens in V1-16, so parallel lanes still compile). | opus-5.5 | 30K / 15K | V1-01, V1-00a | S-A, S-C |
| V1-03 | Stock catalog and node enum | **new** `tool/gen_catalog.dart` (reads `../knowledge/device/mighty-space.json` with sampling, not a full read), generated `lib/core/models/stock_catalog.g.dart` (node → models → params {byte, CC, label}, V5 save limits EFX/MOD ≤13, DLY ≤5, cab ≤34), `lib/core/models/fw_node.dart` (enum nodes 0..12 with head byte, enable CC, param bytes/CCs, labels), `test/models/stock_catalog_test.dart` (counts 29/34/3/14/14/6/6). Add an `EffectSlotType → FwNode` adapter in `effect.dart` (no deletes). | sonnet | 25K / 10K | V1-01 | S-A, S-B |
| V1-04 | BLE-MIDI codec | **new** `lib/core/protocol/ble_midi_codec.dart` (TX `80 80 …` packetizer for any MTU; RX parser with timestamps, running status, multiple messages per notification, SysEx reassembly to F7), `test/protocol/ble_midi_codec_test.dart` | opus-5.5 | **S-A** | V1-01, V1-00a | S-B, S-C |
| V1-05 | V5 codec | **new** `lib/core/protocol/v5_codec.dart` (pack7/unpack7, u32↔5×7, nonce, N-frame build/parse, NR page assembler), `lib/core/protocol/crc32.dart` (single implementation; dedupe `tone3000_catalog.dart` and `nam_protocol.dart`), `test/protocol/v5_codec_test.dart` (NP 0 reply bytes from §1.3 decode to `0x4E4C4B31`; pack7 round-trip for 0..300 B; NG write frame byte-exact against upstream `nam_tone_client.dart`; NR 9-page reassembly) | opus-5.5 | **S-A** | V1-01 | S-B, S-C |
| V1-06 | V5 and stock typed clients over an abstract transport | **new** `lib/core/protocol/v5_transport.dart` (`send`, `request(frame, matcher, timeout)`), `lib/core/protocol/v5_client.dart` (np, nsRead / nsSave / nsRecall, ngRead / ngWrite, nfRead / nfWrite, na, nb), `lib/core/protocol/stock_client.dart` (version query, `0C` 3-frame assembly, `0D` exactly 9 ids, PC, CC). **Trim** `nam_protocol.dart` to `TransferPacket` / `ModelTransferClient` / `SimulatedTransport`; delete the `NamProtocol` builders and `NO`. Tests: `test/protocol/v5_client_test.dart` (fake transport). Port from `~/Guitar/.research/mighty-nam/app/lib/nam/{nam_tone_client,fx_client,onboard_presets}.dart`. | opus-5.5 | **S-A total: 45K / 30K** | V1-05 | S-B, S-C |
| V1-07 | BLE transport and TX guard | **rewrite** `lib/core/protocol/ble_midi_service.dart` (implements `V5Transport`; 1 write in flight, ≥10 ms gap, CC coalescing, `requestMtu(247)` with fallback to 20, notify → codec → frame stream, correlator keyed on cmd id + nonce with 1 s timeout and 1 retry for reads only, remote-disconnect propagation, device name). **New** `lib/core/protocol/tx_guard.dart`: blocks CC 29/30, out-of-range CC 23–28, `0x0B` write, `0x75 30/32`, `F0 43 58 40/50`, `0x70`, `F0 4E 55 58`, `0D` len ≠ 9 and bytes > 0x7F; throws in debug, drops and logs in release. Tests: `test/protocol/ble_transport_test.dart` (fake `ReactiveBleAdapter`), `test/protocol/tx_guard_test.dart` | opus-5.5 | 30K / 12K | V1-04, V1-06 | S-E, S-F |
| V1-08 | State contracts (frozen view models and command interfaces) | **new** `lib/core/state/contracts/device_view.dart` (connection, isV5, NP fields, scan results), `amp_view.dart` (nodes, models, params, NAM knobs, FX A/B, chain order, active slot; `AmpCommands` interface), `patches_view.dart` (7 headers, occupied mask, phone library; `PatchCommands`), `fakes.dart` (fake providers seeded from r9 fixtures for UI lanes) | opus-5.5 | **S-E** | V1-02, V1-03, V1-06 | S-D, S-F |
| V1-09 | Fake amp simulator (shared by all integration tests) | **new** `test/support/fake_amp.dart`: 7 slots from fixtures, live preset, handles PC/CC/`0C`/`0D`/NP/NS op1–3/NG/NF/NA/NB, NR paging, switches `mtu` and `dropMultiPacket` (to simulate a U1 failure) and `stockFirmware` (no NP reply) | opus-5.5 | **S-E total: 30K / 15K** | V1-05, V1-02 | S-D, S-F |
| V1-10 | Debug frame console and BLE size probe | **new** `lib/core/state/frame_log.dart` (500-entry ring), `lib/features/settings/debug_console_screen.dart` (TX/RX hex, filter, share log), `lib/features/settings/ble_probe_panel.dart` (U1/U2 ladder buttons, §2.6). **Edit** `router.dart` (hidden route via 5 taps on the firmware banner). | sonnet | 15K / 8K | V1-07 | S-D, S-E |
| V1-11 | Device session and handshake | **new** `lib/core/state/device_session.dart` (§1.3 steps 0–6: scan by service UUID + name prefix, connect, wait 1 s, version, NP 0 with 500 ms timeout, NP 2/5/9/23/24/25, `NS op1` ×7 sequential, `0C`; stock-mode fallback; re-sync on PC / `7E` / reconnect; backoff 1→30 s; Android scan quota). **Rewire** `connection_state.dart`, and the scan sheet in `settings_screen.dart`. Tests: `test/state/device_session_test.dart`, `test/integration/handshake_test.dart` (V5 and stock), `test/integration/reconnect_resync_test.dart` | opus-5.5 | 35K / 14K | V1-07, V1-08, V1-09 | S-H, S-I |
| V1-12 | Settings banner and V5 shell gating | **Edit** `settings_screen.dart`, `settings_modules.dart` (banner from NP 0/2/5/9/23/24/25; stock-firmware warning card; remove the const `'SPCNAM01 v1.0'` / `'NAMLNK29'`; hide the tuner row), `app_shell.dart` + `router.dart` (hide the Drums tab when `isV5`) | sonnet | 18K / 7K | V1-08 | S-G, S-I |
| V1-13 | UI-1: chain view and amp screen | **Edit** `chain_strip.dart` (blocks from p[89..99] with FX A/B inserted by NF c2/c18; view only; tap opens the editor), `chain_block_card.dart` (node label, catalog model name, bypass LED; "NAM: <slot name>" for node 3), `amp_screen.dart` (bank strip and arrows call `AmpCommands.selectSlot`, disabled for empty slots; remove STEREO, hardcoded meters and the Mobile / Share / Load QR / More no-ops) | sonnet | 35K / 14K | V1-03, V1-08 | S-G, S-H |
| V1-14 | UI-2: effect editor and graphic EQ | **Edit** `effect_editor.dart` (stock model picker per node from the catalog, hiding EFX 14 / MOD 14 / DLY 6 on V5; per-model faders 0..100; NAM card with 6 knobs Gain/Bass/Mid/Treble/**Mix/Output** and maxima 96/24/24/24/100/96; FX A/B card for mode/enable/params). **New** `lib/features/amp/graphic_eq_panel.dart` (type selector 1/3/4: 6-band 100/220/500/1.2k/2.6k/6.4k, 10-band with Vol + 31…16k, cut low/high). Remove the PEQ editor entry point (leave `peq_model.dart` for V3). | sonnet | 30K / 14K | V1-03, V1-08 | HW-1, S-K |
| V1-15 | Patches UI | **Edit** `patches_screen.dart` (7 amp slots from the NS headers, active marker, empty slots shown and non-selectable, phone library tab), `patches_sheets.dart` (save-to-slot with a 63-byte UTF-8 name, rename, "apply to current slot", a "saving…" overlay during op2) | sonnet | 20K / 9K | V1-08 | HW-1, S-J |
| V1-16 | `AmpNotifier` wired to the device | **Rewrite** `amp_state.dart` on `PresetBytes` + clients: enable (CC k), setModel (CC k then all param CCs), setParam, master CC 73, EQ CC 4 / 31–42, NAM knobs via **NG write debounced 30 ms** (active slot from NP 25, model CRC from NP 5; fallback CC 23–28 clamped), FX via NF set, undo/redo replays the inverse command, re-read on PC. **Delete** the byte code in `preset.dart` / `chain.dart` and migrate imports. Tests: `test/state/amp_state_test.dart` (CC emission, guard never trips, clamps), `test/integration/cc_roundtrip_test.dart` | opus-5.5 | 35K / 16K | V1-02, V1-03, V1-11 | S-M (contract frozen) |
| V1-17 | Patches state: amp bank and phone library | **Rewrite** `patches_state.dart`: headers via `NS op1` ×7 plus NP 25; `selectSlot` = PC + re-sync (never to an empty slot); `save(slot, name)` = re-read `0C` → crc32 → `NS op2` with NP 5 / NP 24 → re-read the header; rename = save with a new name; Hive box `presets` storing `{name, bytes128, fx32, createdAt}`; `applyToCurrent` = diff → commands, then optional save. **Edit** `main.dart` (open the box). **New** `lib/core/state/preset_diff.dart`. Tests: `test/state/preset_diff_test.dart`, `test/state/patches_state_test.dart`, `test/integration/preset_roundtrip_test.dart` | opus-5.5 | 35K / 16K | V1-11, V1-16 API | S-L (contract frozen) |
| HW-1 | Hardware session 1: connect, detect, read, BLE size ladder | — (checklist §2.6) | human | — | V1-10, 11, 12 | S-J, S-K |
| HW-2 | Hardware session 2: switch, control, save; also iOS | — (checklist §2.6) | human | — | V1-13…17 | — |
| V1-20 | Fix-up reserve (T12), 2 sessions | Whatever HW-1/HW-2 break. Every fix must add a regression case to `fake_amp.dart`. | opus-5.5 | 2 × (50K / 15K) | HW-1 / HW-2 | — |
| V1-21 | Docs close-out | `app/CLAUDE.md` phase log, `app/STATUS.md`, `docs/ref/*` corrections found on hardware | sonnet | 20K / 6K | HW-2 | V1-22 |
| V1-22 | V1 Definition-of-Done run | §2.6 DoD checklist | human | — | all | — |

### 2.4 Session batching and lane ownership (prevents merge conflicts)

| Session | Tasks | Model | Owns (only this session edits) | Reads (context) | Fresh tokens |
|---|---|---|---|---|---|
| S-0a | V1-00a | opus | `docs/ref/PROTOCOL-CORE.md`, `PRESET-128.md`, `NEVER-RULES.md`, platform ref r9 rows, `app/CLAUDE.md`, `app/STATUS.md` | full platform ref, `EXECUTION-PLAN.md`, `VERIFICATION-V5.md` §16 | 65K |
| S-0b | V1-00b | sonnet | `docs/ref/DESIGN-TOKENS.md` | `boss_theme.dart`, the 11 widget files | 40K |
| S-1 | V1-01 | sonnet | platform folders, `pubspec.yaml`, compile fixes | `app/CLAUDE.md` | 70K |
| S-A | V1-04 + V1-05 + V1-06 | opus | `lib/core/protocol/*` except `ble_midi_service.dart` and `tone3000_*` | PROTOCOL-CORE, NEVER-RULES, upstream `lib/nam/*.dart`, `nam_protocol.dart` | 75K |
| S-B | V1-02 | opus | `lib/core/models/preset_bytes.dart`, `valid_effects.dart`, `tool/extract_r9_fixtures.py`, `test/fixtures/` | PRESET-128, `preset.dart`, `chain.dart`, `seed_v5_bank.py`, `probe_r9_marker.py` | 45K |
| S-C | V1-03 | sonnet | `tool/gen_catalog.dart`, `stock_catalog.g.dart`, `fw_node.dart`, `effect.dart` adapter | PRESET-128 (node table only), jq samples of `mighty-space.json` | 35K |
| S-D | V1-07 | opus | `ble_midi_service.dart`, `tx_guard.dart` | PROTOCOL-CORE, NEVER-RULES, S-A public API (from phase log) | 42K |
| S-E | V1-08 + V1-09 | opus | `lib/core/state/contracts/*`, `test/support/fake_amp.dart` | PROTOCOL-CORE, PRESET-128, phase log | 45K |
| S-F | V1-10 | sonnet | `frame_log.dart`, `debug_console_screen.dart`, `ble_probe_panel.dart` | DESIGN-TOKENS, phase log | 23K |
| S-G | V1-11 | opus | `device_session.dart`, `connection_state.dart`, scan sheet section of `settings_screen.dart` | PROTOCOL-CORE §handshake, contracts | 49K |
| S-H | V1-12 | sonnet | rest of `settings_screen.dart`, `settings_modules.dart`, `app_shell.dart`, `router.dart` | DESIGN-TOKENS, `device_view.dart` | 25K |
| S-I | V1-13 | sonnet | `chain_strip.dart`, `chain_block_card.dart`, `amp_screen.dart` | DESIGN-TOKENS, `amp_view.dart`, `fw_node.dart` | 49K |
| S-J | V1-14 | sonnet | `effect_editor.dart`, `graphic_eq_panel.dart` | DESIGN-TOKENS, `amp_view.dart`, catalog API | 44K |
| S-K | V1-15 | sonnet | `patches_screen.dart`, `patches_sheets.dart` | DESIGN-TOKENS, `patches_view.dart` | 29K |
| S-L | V1-16 | opus | `amp_state.dart`, deletes in `preset.dart` / `chain.dart` | PRESET-128, NEVER-RULES, contracts, client API | 51K |
| S-M | V1-17 | opus | `patches_state.dart`, `preset_diff.dart`, `main.dart` | PRESET-128, contracts, client API | 51K |
| S-X1/X2 | V1-20 | opus | as needed | HW logs from the debug console export | 130K |
| S-Z | V1-21 | sonnet | docs | phase log, HW notes | 26K |

Run every parallel session on its own branch or worktree (`v1/s-a-codec`, …). The owner merges into `space-tones/v1` at each wave boundary and runs `flutter analyze && flutter test` before starting the next wave.

### 2.5 Token optimization rules for V1

| Rule | Application | Saving |
|---|---|---|
| Compressed refs replace full docs | Agents read `docs/ref/*` (3–6K tokens) instead of the platform reference (~25K) + `EXECUTION-PLAN.md` (~9K) + the old `CLAUDE.md` (~3K). Only S-0a reads the full platform reference. | ≈ 30K × 17 sessions ≈ **510K** |
| Widget lanes share a single design file | S-F/H/I/J/K read `DESIGN-TOKENS.md` (~2K), not 11 widget sources (~25K) | ≈ 115K |
| Batch tiny tasks | V1-04+05+06 → S-A; V1-08+09 → S-E (fewer cold starts) | ≈ 3 cold starts ≈ 120K |
| Tests in the implementing session | Every task table row names its tests; no separate "write tests" sessions | ≈ 6 sessions ≈ 250K |
| Contract-first | UI lanes code against `contracts/*.dart` + `fakes.dart`; they never read state internals | ≈ 15K per UI session |
| Sonnet for UI, docs and the generator | 9 of 19 sessions | ≈ 5× cheaper per token on 0.34 M |
| Phase log instead of exploration | Each session appends ≤15 lines to `app/CLAUDE.md` `## Phase log` (files, public API signatures, gotchas). Later sessions read that instead of grepping. | ≈ 10K per session |
| Don't read generated or huge files | `mighty-space.json` (~45K tokens) is sampled with `jq`; `stock_catalog.g.dart` is never read back, only its public API from the phase log | ≈ 60K |

| Estimate | Fresh tokens | Sessions |
|---|---|---|
| Without optimization (each task in its own session, full docs, separate test sessions, opus everywhere) | ≈ 2.25 M | 29 |
| **With optimization (this plan)** | **≈ 0.89 M** | 19 + 2 reserve |

### 2.6 V1 test cycle

**Unit tests** (all written in the implementing session):

| Component | Test file |
|---|---|
| `PresetBytes`, r9 marker, clamps, preserve-all round-trip of 7 fixtures | `test/models/preset_bytes_test.dart` |
| `valid_effects` replica | `test/models/preset_bytes_test.dart` (group `valid_effects`) |
| Stock catalog counts, byte/CC mapping | `test/models/stock_catalog_test.dart` |
| BLE-MIDI TX/RX | `test/protocol/ble_midi_codec_test.dart` |
| pack7, 5×7, CRC, N frames, NR | `test/protocol/v5_codec_test.dart` |
| V5 / stock clients | `test/protocol/v5_client_test.dart` |
| Queue, pacing, coalescing, correlator, timeout | `test/protocol/ble_transport_test.dart` |
| Never-rules guard (one case per rule) | `test/protocol/tx_guard_test.dart` |
| Session state machine | `test/state/device_session_test.dart` |
| Amp commands | `test/state/amp_state_test.dart` |
| Preset diff | `test/state/preset_diff_test.dart` |
| Patches state | `test/state/patches_state_test.dart` |

**Integration tests** (`test/support/fake_amp.dart`):

| Test | File | Asserts |
|---|---|---|
| Handshake (V5 and stock) | `test/integration/handshake_test.dart` | NP 0 → `isV5`; NP timeout → stock mode in under 600 ms; 7 names loaded via NR paging |
| Preset round-trip | `test/integration/preset_roundtrip_test.dart` | NS op1 read → edit reverb decay → NS op2 → recall → bytes equal except the edited byte; p[125..127] preserved; `preset_crc` computed over the re-read `0C` |
| CC send/receive | `test/integration/cc_roundtrip_test.dart` | Each UI command → expected CC/NG/NF bytes → fake live preset updated → `0C` re-read matches app state; guard never trips |
| Reconnect re-sync | `test/integration/reconnect_resync_test.dart` | Fake changes slot while disconnected → app re-reads and **never pushes cache** |
| U1 failure mode | `handshake_test.dart` with `dropMultiPacket` | Save surfaces "needs MTU ≥ 170 or USB" instead of hanging |

**HW-1 — connect, detect, read (Android, ~1 h)**

| # | Check | Pass |
|---|---|---|
| 1 | Scan lists `MIGHTY SPACE` | Device appears in under 5 s |
| 2 | MTU logged (U3) | Record the value |
| 3 | NP 0 | `NLK1`; banner says SPCNAM01 |
| 4 | NP 25 | Occupied mask `0x7F`, current = panel slot |
| 5 | 7 names | Twin … AC30; each NS reply reassembled from its NR pages |
| 6 | **BLE size ladder (U1/U2)** in `ble_probe_panel` | NG read 13 B ✓ → NF read 14 B ✓ → NG write 26 B (same values) ✓ → NS op1 33 B ✓ → NF set 52 B (same config) ✓ → NL HELLO 38 B + check the 65 B reply (U2), then `NA 01` ✓ → NS op2 161 B re-saving the current slot unchanged ✓. Record the first failing rung. |
| 7 | NP 8 / NP 4 while playing (U12) | Record ticks; faults unchanged |
| 8 | Stop rule | If NS paging or rung 3 fails, export the frame log and stop. Fix-up session X1. |

**HW-2 — switch, control, save (~1 h, then repeat a short version on iPhone)**

| # | Check | Pass |
|---|---|---|
| 1 | Switch all 7 slots from the app and from the panel button | Audio on each; app follows panel changes |
| 2 | NAM gain change | Audible; survives PC away and back after save |
| 3 | Reverb on/off, model change, decay | Audible; correct model name shown |
| 4 | Master CC 73 | Level changes |
| 5 | Graphic EQ 6-band, 10-band, cut | Audible per band |
| 6 | FX A chorus on/off | Audible |
| 7 | Save → power-cycle | Edit persists |
| 8 | AMP P7/P8 untouched / NAM controls never reset | Knob values stable after every operation |
| 9 | PC to the current slot | Ignored, no error |
| 10 | Empty slot | Never offered |
| 11 | Phone library: save a preset to phone → apply to another slot → save | Matches the original sound |
| 12 | Disconnect (amp off and on) | Auto-reconnect, re-sync, no pushed state |

**V1 Definition of Done (owner runs on Android, then iPhone):**

- [ ] `flutter analyze` 0 issues; `flutter test` all green
- [ ] `flutter build apk --release` and `flutter build ios --no-codesign` succeed
- [ ] HW-1 rows 1–7 pass (rung 6 may stop at NL; NS op2 must pass)
- [ ] HW-2 rows 1–12 pass on Android; rows 1, 2, 7, 12 pass on iPhone
- [ ] Stock-firmware fallback shows a warning (test against the fake amp; on hardware only if you want to flash stock)
- [ ] The TX guard has never fired in any HW frame log
- [ ] `app/CLAUDE.md` phase log and `app/STATUS.md` reflect reality
- [ ] Tag `space-tones-v1.0`

---

## 3. V2 Build Plan — ≈ 1.66 M fresh tokens (+0.14 M contingency) · ≈ 9 human h

### 3.0 V2 scope and release train

| Firmware release | Content | App features unlocked |
|---|---|---|
| r9 (shipped) | — | CPU meter from NP 8 (**ship in V2 week 1**), chain reorder, NAM upload, TONE3000, NAM library |
| **r10** | Version identity, NP 1 feature bits, clip pages 112–115, CPU page 116 | Feature gating, OUT/clip meter |
| **r11** | Drums re-enabled | Drums tab on V5 |
| **r12** | 14 slots (bank × 7), NS v2, `NS op5` clear slot | Bank selector, clear slot |
| **r13** | DaisySP overlay host + 3–4 baked overlays | DSP badge entries in the block picker, CPU guard |

**V2.0 = r10 + r11 + r12 + app (week 6). V2.1 = r13 overlays (week 8).** Overlays carry the most risk, so they ship last and can't block the rest.

### 3.1 Firmware loop (every release, every agent)

`edit firmware/v5/src/target/link/*.cpp` → `build_elf.sh src out/rNN-build` → `space_image_builder_v5.py` (deterministic hash) → `verify_rNN_presets.py` (copy of `verify_r9_presets.py`; the 93 r9 checks must still pass + new checks) → emulation (`emulate_v5_extended.py`, `probe_r5_levels.py`, new `probe_rNN_*.py`; 0 faults, slot levels within 0.01 dB of r9) → hardware ladder `VERIFICATION-V5.md` §8, rungs 0–7, with the stock container and the **r9 container** kept for revert.

**Anti-brick rules for all V2 firmware:** never touch the boot path, updater entry or `0x3003d000`; never put a hook on the boot path; every release must re-pass `audit_reclaimed_space.py` + `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS` + `crt_identical`; DFU drill (PRE-5) re-run once before r12 and r13.

### 3.2 V2 firmware tasks

| Task | Change | Exact source files | Addresses / hooks | Risk | Model | Fresh tokens | Verify without bricking |
|---|---|---|---|---|---|---|---|
| F2-00 | Firmware context pack + **flash/RAM/code allocation audit** | **new** `docs/ref/FIRMWARE-LOOP.md` (≤100: commands, budgets, hooks, ladder), `firmware/v5/V2-ALLOCATION.md`; **edit** `firmware/v5/audit_reclaimed_space.py` (prove model 16/12/18 data unreferenced) → `out/r10-work/region-audit.json` | Model-16 data `0x303ad428` (~217 KB); free `0x303A0000–0x303A4000`; BANKCODE load `0x303A6000` (~0x4F10 B) / run `0x2030F000–0x20314000`; growth to `0x303ac000` | LOW (read-only) | opus-5.5 | 90K / 20K | No flash. Output: allocation table. **Decision: bank 1 = 1 pair in free 16 KB + 6 pairs (96 KB) in model-16; overlays get the remaining ~121 KB (≈30 × 4 KB).** BANKCODE byte budget per release. |
| F2-01 | r10: identity + feature bits + meters | `firmware/v5/space_image_builder_v5.py` (enable the version-hook patch entry, product string `SPCNAM01`, revision), `src/target/link/stock_chain_firmware.cpp` (`mpp_probe_query`: NP 1 → feature bitmask {0 NG, 1 NF, 2 clip, 3 cpu116, 4 drums, 5 bank v2, 6 overlays, 7 PEQ}; NP 112 out-clip, 113 in-clip, 114 peak bits, 115 clear, 116 EMA load ‰; `timer_max` reset on read of 116), counters in `mpp_output_protect` (`stock_chain_firmware.cpp:403`, \|y\| ≥ 0.875) and `mpp_probe_audio` (`:488`, \|x\| ≥ 0.99, NAM out > 1.0); **new** `firmware/v5/verify_r10_presets.py`, `probe_r10_meters.py` | Version handler `0x1502c`; SysEx id 4 word `0x24407` → BANKCODE `mpp_probe_query` | LOW | opus-5.5 | 70K / 18K + verify 45K / 8K | Emulation: version reply = SPCNAM01; NP 1 bits; clipped sine sets 112/113; NP 8 within +2 ticks of r9; RAM +24 B ≤ 644 B. HW: rungs 0–3, 6, 7; app reads NP 1. |
| F2-02a | r11 spike: drum renderer call contract (D2) | **new** `firmware/v5/DRUMS-REENABLE.md`. Use REA on the stock payload (`user-rea`: callers, pseudo-code, xrefs) and `out/crt_SP.bin` | Drums `0x13da0`, `0x140ee`; stock audio callback (replaced by `mpp_probe_audio`); drum state in `0x20006a40` block (SysEx `0x19`) | — (research) | opus-5.5 | 90K / 15K | No flash. Output: args, buffers, state addresses, per-block CPU estimate, re-entrancy notes. **Go/no-go gate for F2-02b.** |
| F2-02b | r11: call the stock drum mixer from the V5 callback | `src/target/link/stock_chain_firmware.cpp` (after the chain, before `mpp_output_protect`, main + headphone routes, only when the drum enable flag is set), `src/target/link/link_firmware.ld` / `presets.ld` (absolute symbols for stock functions); **new** `verify_r11_presets.py`, `probe_r11_drums.py` | as F2-02a | MEDIUM (calling into stock code outside its original context; CPU) | opus-5.5 | 60K / 15K | Emulation: drum enabled via `0x19` with silent input → TX shows the drum signal; guitar path within 0.01 dB of r10 when drums are off; NP 8 + drums < 120 ticks. HW: rungs 0–3, 7 + drum on/off ×20 + preset switches while drums play. |
| F2-03 | r12: 14 slots (bank × 7) + `NS op5` clear | `src/target/link/preset_bank.hpp` (`count = 7` per bank, `banks = 2`, `record_addr(bank, slot, copy)`), `preset_bank.cpp` (scan/valid per bank, headers on demand rather than 14 × 256 B resident), `preset_runtime.cpp` (NS v2: `op4 <bank>` select, `op5 <slot>` erase both copies, reply occupied as 3 × 7-bit), `global_buffer.cpp/.hpp` (NGB1 v2 persists bank), `stock_chain_firmware.cpp` (NP 25 = current bank's mask; NP 26 = bank + high mask bits), `space_image_builder_v5.py` (bank-1 region), `seed_v5_bank.py` (bank 1 = FF); **new** `verify_r12_presets.py`, `probe_r12_bank.py` | Bank `0x30384000`; free `0x303A0000`; model-16 data per F2-00; `preset_select 0x73d0` (guard < 7 untouched); `mpp_bank_service` hook `0x568a`; LED table `0x20003520` untouched | MEDIUM | opus-5.5 | 2 × (75K / 22K) | Emulation: NS v1 requests still work and bank 0 is byte-identical to r9 (all 93 checks); save to bank 1 slot 3 → `reset_probe.py` power cycle → recall → NP 5 matches; op5 clear → slot reports empty and PC to it is refused by the app; interrupted save (emulated mid-program) → old copy survives. HW: rungs 0–7 + install/clear cycle ×5. |
| F2-04a | r13 spike: overlay RAM and execution model (D1) | **new** `firmware/v5/DAISY-OVERLAY-DESIGN.md`; use `audit_stock_overlays.py`, `audit_retired_audio.py`, REA | Node handlers: MOD `0xe017`, DLY `0xe3d7`, RVB `0xe63f`, EFX `0xdd69`; callback table `0x20000520` (12-B entries); dispatcher `mpp_active_dispatch` `0x2030f57d`; precedent `daisy_wah.hpp`, `fx_blocks.cpp` | — (research, HIGH uncertainty) | opus-5.5 | 100K / 20K | No flash. Must answer: (1) each stock node's state buffer address and size, borrowable when that node is overridden; (2) XIP-flash execution vs copying into ITCM/BANKCODE; (3) ABI. **Go/no-go:** if no node buffer can be borrowed, overlays are limited to stateless or tiny-state effects (overdrive, tremolo, autowah, SVF), with **no DaisySP reverb/long delay.** |
| F2-04b | r13: overlay ABI + host | **new** `src/target/link/overlay_abi.hpp` (`'DSO1'` header: abi, node class, param count ≤ node's param bytes, state bytes, CPU est ticks, init/process/set entry offsets, crc), `src/target/link/overlay_host.cpp` (registry scans the overlay region at init; binds on chain compile); **edit** `active_chain.cpp` (node k dispatches to an overlay when `p[k]&63` > stock max), `preset_bank.cpp` `valid()` (per-node max = stock max + installed overlays of that class), `stock_chain_firmware.cpp` (NP 30–61 overlay inventory pages: id, class, model index, CPU est) | Selection = **new model indices above the stock max** (e.g. RVB 7+, MOD 14+, EFX 14+). Parameters ride the existing CC → byte path, so there are no new preset bytes and no new CC handling. | HIGH | opus-5.5 | 85K / 25K | Emulation with a null overlay (copy-through): output identical to bypass, NP 8 +≤1 tick; invalid header → ignored, chain falls back to stock; fuzz bad CRC. |
| F2-04c | r13: first overlays + build tool | **new** `src/target/link/overlays/overlay.ld` (PIC, `-mthumb -mcpu=cortex-m7 -mfpu=fpv5-d16 -fPIC -fno-exceptions`), `overlays/ds_overdrive.cpp` (EFX), `ds_autowah.cpp` (from `daisy_wah.hpp`), `ds_tremolo.cpp` (MOD), `ds_chorus.cpp` (MOD, only if F2-04a allows a borrowed buffer), `src/tools/build_overlays.py`; **edit** `space_image_builder_v5.py` (place blobs); **new** `src/research/test_overlays_host.py` (host vs upstream DaisySP) | Overlay region per F2-00 | HIGH | opus-5.5 | 80K / 25K | Host: SNR vs upstream float > 90 dB per overlay. Emulation: each overlay in a chain with NAM, 0 faults. |
| F2-04d | r13 verify + CPU table | **new** `verify_r13_presets.py`, `probe_r13_overlays.py` → `out/r13-work/cpu-table.json` | — | — | opus-5.5 | 60K / 12K | All 93 r9 checks + r10–r12 checks; NAM + heaviest overlay < 140 ticks in emulation; HW: rungs 0–7, NP 8 per overlay recorded into the manifest. |
| F2-04e | Fix-up reserve | as needed | — | — | opus-5.5 | 2 × (60K / 15K) | — |
| F2-05 | **Conditional (only if U2 fails):** route NL replies through `mpp_reply_send` | `src/target/link/model_receiver.cpp`, `reply_transport.cpp` | NR paging | LOW | opus-5.5 | 40K / 8K | Emulation: NL reply paged; HW: HELLO over BLE succeeds. Bundle into the next scheduled release. |

### 3.3 V2 app tasks

| Task ID | Description | Files to create/edit | Agent model | Est. tokens | Depends on | Parallelizable with |
|---|---|---|---|---|---|---|
| A2-01 | Feature gate + CPU/OUT meters | **new** `lib/core/state/firmware_features.dart` (NP 1 bits; r9 → bits = 0, derived), `lib/core/state/meters_state.dart` (500 ms poll of NP 8 / 116 / 112–115, paused during NS/NL, clear via 115); **edit** `amp_screen.dart` (LCD meters back; CPU = `np8/166.7`, warn ≥ 90 %), `test/support/fake_amp.dart` (pages); **new** `test/state/meters_state_test.dart` | sonnet | 30K / 10K | V1 | F2-00, F2-01 |
| A2-02 | Chain edit state (reorder / add / remove) | **new** `lib/core/state/chain_editor.dart` (UI "empty slot" = bypassed node, because the firmware always has 9 nodes; reorder → `0D` 9 ids; FX A/B position via NF c2/c18 with A ≠ B; add = enable + model; remove = bypass); **edit** `amp_state.dart`; **new** `test/state/chain_editor_test.dart` | opus-5.5 | 30K / 12K | V1 | A2-01, A2-04 |
| A2-03 | Empty-chain UI with drag/reorder | **edit** `chain_strip.dart` (long-press drag; WAH/SR hidden; placeholders), `chain_block_card.dart`; **new** `lib/features/amp/block_picker_sheet.dart` (unified library: STOCK / NAM, later DSP badges) | sonnet | 35K / 14K | A2-02 (contract), V1 | A2-04, A2-05 |
| A2-04 | NAM upload pipeline | **new** `lib/core/nam/a2lite_converter.dart` (port `~/Guitar/.research/mighty-nam/app/packages/nam_link/lib/src/model.dart`, strict §4.1), `lib/core/protocol/nl_client.dart` (MPL1 → NL frames via pack7, reusing `TransferPacket` / `ModelTransferClient`), `lib/core/nam/upload_job.dart` (HELLO → BEGIN → 32 × DATA → COMMIT → poll NP 5/9/4 → **NA 01** → NS op2; retry/resume on status 4); **edit** `fake_amp.dart` (NL); **new** `test/nam/a2lite_converter_test.dart` (fixtures: `firmware/mighty-nam-space-generated/models/riffsmith/*.nam`, `wavenet_a1_standard.nam` must be **rejected**), `test/integration/nam_upload_test.dart` | opus-5.5 | 50K / 20K | V1, HW-1 U1/U2 result | A2-02, A2-05, firmware lane |
| A2-05 | TONE3000 OAuth + local model store | **pubspec:** + `flutter_web_auth_2`, `flutter_secure_storage`, − `webview_flutter`; **new** `lib/core/protocol/tone3000_session_store.dart` (keychain), `lib/core/nam/local_model_store.dart` (`<docs>/nam/<sha>.nam` + `.slot`); **edit** `tone3000_client.dart` (client id from `--dart-define`, strict A2-Lite compat not just `architecture_version == 2`), `nam_library_state.dart` (persist downloaded bytes; remove offload / fake device ops; amp+cab → CC 9 \| 0x40 before save), `ios/Runner/Info.plist` (`CFBundleURLTypes` `spacetones`), `android/app/src/main/AndroidManifest.xml` (callback activity); **new** `test/state/nam_library_state_test.dart` | opus-5.5 | 45K / 16K | PRE-8, A2-04 converter API | A2-03, firmware lane |
| A2-06 | NAM library screen | **edit** `nam_library_screen.dart`, `nam_browse_section.dart`, `nam_capture_row.dart` (on-amp slots from NS, on-phone, browse; install-to-slot with a progress queue; storage = used / 7 or 14; "Clear slot" only if `NS op5` feature bit; remove REMOVE/offload) | sonnet | 35K / 14K | A2-04, A2-05 | A2-07 |
| A2-07 | Bank v2 (14 slots) | **edit** `patches_state.dart` (NS v1/v2 negotiation by feature bit, op4 bank, op5 clear, NP 26), `patches_screen.dart` (bank A/B toggle), `amp_screen.dart` (bank indicator); update `test/state/patches_state_test.dart`, `fake_amp.dart` (NS v2) | opus-5.5 | 35K / 14K | F2-03 (r12) in emulation-verified state | A2-06, A2-08 |
| A2-08 | Drums re-enable | **new** `lib/core/state/drums_state.dart` (`0x19` read/write, re-read on `7E`, tap tempo); **edit** `drums_screen.dart` (style, BPM, volume, B/M/T; remove looper section and fake waveform), `app_shell.dart` (show the tab when the drums bit is set); **new** `test/state/drums_state_test.dart` | sonnet | 30K / 12K | F2-02b (r11) | A2-07 |
| A2-09 | DaisySP overlay support + CPU guard | **new** `lib/core/models/overlay_catalog.dart` (from NP 30–61), `lib/core/state/cpu_guard.dart` (predicted = live NP 8 + manifest delta; block > 140 ticks, warn > 125); **edit** `block_picker_sheet.dart` (DSP badge), `effect_editor.dart` (params from the overlay manifest), `fake_amp.dart`; **new** `test/state/cpu_guard_test.dart` | opus-5.5 | 35K / 14K | F2-04b protocol frozen | F2-04c/d |
| A2-10 | **Contingency (only if U1 fails at the available MTU):** USB transport | **new** `app/plugins/nam_device/` (port `~/Guitar/.research/mighty-nam/app/plugins/nam_device`, iOS CoreMIDI), Android USB-MIDI path, `lib/core/protocol/usb_transport.dart` implementing `V5Transport` | opus-5.5 | 70K / 25K | HW-1 result | everything |
| A2-11 | Docs / phase log | `app/CLAUDE.md`, `app/STATUS.md`, `docs/ref/PROTOCOL-CORE.md` (NS v2, NP 1/26/30–61/112–116) | sonnet | 20K / 6K | each release | — |

**V2 token roll-up:** firmware ≈ 1.18 M (F2-00 110K, r10 141K, r11 180K, r12 194K, r13 557K incl. reserve); app ≈ 0.48 M; contingency (F2-05 + A2-10) ≈ 0.14 M.

### 3.4 V2 parallelism

| Lane | Rule | Why |
|---|---|---|
| Firmware | **One firmware agent at a time, releases strictly serial** (r10 → r11 → r12 → r13) | All touch `stock_chain_firmware.cpp`, the builder and the BANKCODE budget; deterministic-hash discipline |
| App | Up to 2 concurrent agents (1 opus + 1 sonnet) | Disjoint file ownership as in §2.4 |
| Firmware ∥ App | Always safe | App codes against `fake_amp.dart` extended with the new pages/ops **as specified in the firmware task**, before the firmware exists |

| Week | Firmware lane | App lane A (opus) | App lane B (sonnet) | Hardware |
|---|---|---|---|---|
| 3 | F2-00 → F2-01 | A2-02 | A2-01 (CPU meter on r9) | — |
| 4 | F2-01 verify, F2-02a | A2-04 | A2-03 | HW-3: NAM upload on r9 (U1/U2 at 330 B); flash r10 |
| 5 | F2-02b | A2-05 | A2-06 | flash r11; drums check |
| 6 | F2-03 (2 sessions) | A2-07 | A2-08 | flash r12; **V2.0 regression** |
| 7 | F2-04a → F2-04b | — | A2-11 | — |
| 8 | F2-04c → F2-04d | A2-09 | — | flash r13; **V2.1 regression** |

### 3.5 V2 test cycle

**Firmware regression (every release):**

| Check | Tool | Pass |
|---|---|---|
| r9 preset behaviour | `verify_rNN_presets.py` (includes all 93 r9 checks) | 93/93 + new checks |
| Code identity outside the change | builder plan `jump_decode` and symbols diff vs previous release | Only the intended functions moved |
| Audio levels | `probe_r5_levels.py peak=0.3 master=50` per slot | Within 0.01 dB of r9 with new features off |
| Fault-free | `emulate_v5_extended.py` | 0 faults |
| CPU | NP 8 in emulation and on hardware | Δ ≤ +2 ticks (r10/r12); drums < 120; overlays < 140 total |
| Hardware ladder | `VERIFICATION-V5.md` §8 rungs 0–7 | All rungs |
| App on old firmware | `flutter test` with `fake_amp` in r9 mode (bits = 0) | All green; V1 features unchanged |

**DaisySP validation (r13):**

| Check | Method | Pass |
|---|---|---|
| Algorithm fidelity | `test_overlays_host.py`: overlay build vs upstream DaisySP float | SNR > 90 dB |
| CPU cost | NP 12 → 17/18 and NP 8 per overlay, with NAM running, on hardware | Recorded in `cpu-table.json` and the manifest; worst case < 140 ticks |
| Audio quality | Owner A/B listen: overlay vs nearest stock effect, same settings, 3 sources (clean, crunch, lead) | No zipper noise, clicks or denormal hiss; level within ±1 dB |
| Robustness | Corrupt header / wrong ABI / CRC fail | Overlay ignored, stock fallback, no fault |
| Persistence | Save a preset using an overlay → power cycle → recall | Same overlay and params |

**NAM slot expansion (r12).** Offload/download from the amp does not exist on any firmware. The cycle is install / overwrite / clear, and the phone keeps the `.nam`.

| Check | Pass |
|---|---|
| Install TONE3000 model → bank 1 slot 0 → power cycle → recall | NP 5 = CRC of the installed slot; audio |
| Overwrite an occupied slot | New model plays; alternate copy written (A/B) |
| `NS op5` clear → PC attempt | App blocks; firmware refuses or silence never reached |
| ×5 install/clear cycles on one slot | No `exhausted` (error 4); generation increments |
| Bank switch while playing | Deferred recall, no hang, panel slot index stays 0..6 |
| r9-era app (NS v1) against r12 | Reads bank 0 correctly |

---

## 4. V3 Build Plan (high-level) — ≈ 2.5–3.5 M fresh tokens

| Item | Feasibility | Effort (sessions) | Main unknowns | Prototype first |
|---|---|---|---|---|
| **Parametric EQ** (EQ type 5, p[36..47]: 4 × freq/gain/Q, 0..100 → 20 Hz–20 kHz log, ±12 dB with 50 = 0, Q 0.3–10 log; biquads with coefficient smoothing; `valid_effects` EQ max → 5; CC 4 = 5, CC 31–42 live) | **HIGH** (spec rated low/low, 1–2 ticks) | FW 2–3 (`cut_eq.cpp`-style `peq.cpp` + `active_chain.cpp` NODE_PEQ + `preset_bank.cpp`), app 2 (rewrite `peq_model.dart` to 12 B 0..100; draggable curve widget) | Coefficient recompute cost on CC bursts; BANKCODE bytes | Host biquad test vs scipy; emulation tick count. **Can be pulled into V2 (week 7) if overlays slip.** |
| **Plugin marketplace** (BLE-installable overlays) | **MEDIUM-LOW** | FW 6–10 (flash-write op `N`+new letter, chunked like MPL1, into the overlay region; signature check; MPU region per overlay), app 4–6 (store, download, install queue), backend/hosting 3–5 | Code signing on the MCU (ed25519 verify size and CPU); sandboxing: Cortex-M7 MPU can fence memory but not CPU time (the NP 8 fault latch is the only CPU guard); flash wear; who builds the blobs (reproducible toolchain); legal (DaisySP MIT is fine, user plugins unknown) | Install one r13 baked overlay via a debug-only flash-write command on a spare unit; measure verify time |
| **AI tone generator** (Gemini + rule engine) | **HIGH** (app-only) | App 4–6: port `src/engine/*` + `knowledge/engine/*` → `lib/core/ai/` (or ship a JSON knowledge pack), `gemini_adapter.dart` (structured intent JSON), intent → `PresetBytes` + NF + TONE3000 search, apply via existing commands | "On-device" Gemini = cloud API with the user's key (Gemini Nano only on some Android); latency 1–4 s; malformed JSON; cost per request | Run the existing TS engine eval suite (125 tests) as the Dart port's acceptance tests; spike: 20 prompts through Gemini → validate JSON → apply on the fake amp |
| **NAM pedal slot** (Option A trampoline: node 3 calls the stock amp body through the displaced `0x5460` prologue, NAM moves to node 2; record ext `'NM01'` @7844; new `N M` message) | **MEDIUM** (Option B dual NAM: LOW, needs SDRAM) | FW 6–10 (+2 SEMC/SDRAM probe), app 2–3 | Trampoline correctness (prologue relocation, literal pools); NAM (30–40 %) + stock amp CPU combined; only the 22 non-retired amps; SDRAM present? (~30 %) | (1) Emulation: trampoline call of stock amp 1 with NAM off, output equal to stock r-baseline; (2) CPU measure; (3) SEMC probe image (`build_stock_probe.py` style) on hardware |
| **Looper re-enable** | **LOW–MEDIUM** | Spike 1–2; if feasible FW 3–4, app 2 | Looper audio needs a large buffer (30 s mono 16-bit ≈ 2.9 MB). Unknown where the stock looper buffer lives and whether V5 reclaimed it; `0x13f48` call contract; looper SysEx `0x18` state | RE spike of `0x13f48` and its buffer address (REA) **before** committing; if the buffer is in SDRAM, it is tied to the NAM-pedal SDRAM probe |

---

## 5. Risk register

| # | Risk | Prob. | Impact | Mitigation (specific) | Unblocks |
|---|---|---|---|---|---|
| R1 | **BLE module can't carry large SysEx** (U1: multi-packet app→amp; U2: 65 B un-paged reply). Sizes: NG write 26 B, NF set 52 B, NS op1 33 B, **NS op2 161 B**, NL DATA 330 B (+3 BLE-MIDI bytes) | Medium | **High** | (1) `requestMtu(247)`; iOS auto-negotiates ~185, so NS op2 fits one packet. (2) HW-1 rung ladder finds the first failure. (3) Knobs fall back to CC 23–28 (clamped; r9-safe). (4) If NS op2 fails at the negotiated MTU: firmware inbound chunking (new small task in r10) or USB (A2-10). (5) NL always needs 2 packets, so if multi-packet fails, NAM upload is USB-only until a firmware chunking patch. (6) U2 fail → F2-05 (LOW). | V1 save, V2 upload |
| R2 | **DaisySP overlay CPU/RAM budget unknown** (≈644 B RAM free; NAM ≈ 30–40 % of 166.7 ticks) | High | High (V2.1 scope) | F2-04a go/no-go spike before any overlay code; null-overlay tick cost first; borrow the overridden node's stock state RAM; start with stateless/tiny overlays; manifest carries measured ticks; app CPU guard blocks > 140 | V2.1, V3 marketplace |
| R3 | **Flutter BLE platform quirks** (Android scan quota 5/30 s, location permission ≤ API 30, MTU must be requested; iOS no MTU control, background disconnects, 7-day free provisioning) | High | Medium | Android first; scan backoff in `device_session.dart`; permission matrix in V1-01; no reliance on a specific MTU (packetizer handles any); iOS run in HW-2 week 2, not last; `flutter_reactive_ble` only (no macOS in V1–V2) | V1 |
| R4 | **Parametric EQ firmware correctness** (coefficients, smoothing, denormals, `valid_effects` change rejecting old saves) | Low | Medium | Host biquad reference vs scipy (< 0.1 dB); emulation sweep per band; `valid_effects` max raised only for node 4; regression shows types 1/3/4 unchanged; feature bit 7 gates the app | V3 (or V2 pull-in) |
| R5 | **AI tone gen latency/cost** | Medium | Low–Medium | Rule engine runs offline first (instant, deterministic); Gemini only for intent parsing (one call, ~1–4 s, streaming UI); user's own key; cache intents; offline mode = engine only | V3 |
| R6 | Bricking during V2 firmware | Low | **High** | PRE-5 DFU drill (repeat before r12/r13); never touch the boot path; deterministic hashes; ladder rungs in order; keep stock + r9 containers offline | V2 |
| R7 | **Code/flash space exhaustion** (reclaimed `.text` full; BANKCODE ~4 KB growth; overlays and bank 1 compete for the model-16 region) | High | Medium | F2-00 allocation table with a byte budget per release; overlay blobs execute from their own region, not BANKCODE; choose single-copy bank-1 slots only as a last resort | V2 |
| R8 | Agents build on stale or wrong specs (125-byte layout, r6 marker) | Medium | High | V1-00a ref pack is the only spec; `tx_guard.dart` enforces the never-rules at runtime; fixtures from the real r9 bank; every HW bug becomes a `fake_amp` regression | All |
| R9 | Parallel lanes conflict | Medium | Low | File ownership table §2.4; one branch per session; merge at wave boundaries | V1/V2 velocity |

---

## 6. Recommended session schedule (~1 h active per day)

The owner kicks off agents (up to 3 in parallel), reviews and merges within the hour. Agents keep running in the background. "Fresh" = fresh tokens; billed ≈ 2.3× that.

| Wk | Day | Build (sessions) | Hardware | Fresh tokens | Ships |
|---|---|---|---|---|---|
| 0 | eve 1–3 | PRE-1…6; S-0a ∥ S-0b | PRE-5 DFU drill, PRE-6 flash r9 | 105K | — |
| 1 | D1 | S-1 scaffold + compile; PRE-7 | — | 70K | — |
| 1 | D2 | S-A ∥ S-B ∥ S-C | — | 155K | — |
| 1 | D3 | merge W2; S-D ∥ S-E ∥ S-F | — | 110K | — |
| 1 | D4 | S-G ∥ S-H ∥ S-I | — | 123K | — |
| 1 | D5 | S-J ∥ S-K | **HW-1** | 73K | — |
| 1 | D6 | S-X1 (only if HW-1 found issues) | — | 0–65K | — |
| 2 | D8 | S-L | — | 51K | — |
| 2 | D9 | S-M | — | 51K | — |
| 2 | D10 | — | **HW-2** (Android) | 0 | — |
| 2 | D11 | S-X2 | iPhone short HW-2 | 65K | — |
| 2 | D12 | S-Z docs | **V1 DoD** | 26K | **V1.0 (best case)** |
| 3 | D15–19 | buffer for V1 slips; then A2-01 (CPU meter on r9), F2-00, A2-02 | re-run DoD if fixes | 100–200K/day | **V1.0 expected** / V1.1 CPU meter |
| 3 | — | F2-01 r10 | — | 88K | — |
| 4 | — | F2-01 verify, F2-02a; A2-04; A2-03 | **HW-3:** NAM upload on r9 + flash r10 | ≈ 150K/day | — |
| 5 | — | F2-02b; A2-05; A2-06 | flash r11, drums | ≈ 150K/day | — |
| 6 | — | F2-03 ×2; A2-07; A2-08 | flash r12; V2.0 regression | ≈ 170K/day | **V2.0** (meters, reorder, upload, TONE3000, library, drums, 14 slots) |
| 7 | — | F2-04a, F2-04b; A2-11 (or pull PEQ forward if F2-04a = no-go) | — | ≈ 150K/day | — |
| 8 | — | F2-04c, F2-04d, A2-09, F2-04e | flash r13; V2.1 regression | ≈ 170K/day | **V2.1** (DaisySP overlays) |
| 9 | — | V3: PEQ firmware + app | flash r14 | ≈ 150K/day | V3-a (PEQ) |
| 10–11 | — | V3: AI tone generator (app-only), in parallel with NAM-pedal emulation spike + SDRAM probe | SDRAM probe image | ≈ 150K/day | V3-b (AI tone gen) |
| 12–15 | — | V3: NAM pedal Option A (if spike passes); looper RE spike | flash r15+ | ≈ 150K/day | V3-c (NAM pedal) |
| 16+ | — | V3: marketplace (signing + install path) | spare unit recommended | ≈ 150K/day | V3-d |

**Daily budget guideline:** ≤ 200K fresh (≈ 0.45 M billed) on build days, 0–70K on hardware days. If a day exceeds 250K fresh, the next day is review/hardware only.

**Hardware days are fixed:** HW-1 (wk 1 D5), HW-2 (wk 2 D10–11), then one per firmware release (r10 wk 4, r11 wk 5, r12 wk 6, r13 wk 8). Each needs the amp, guitar, headphones and the DFU kit on the desk.

---

## Global rules for every agent session

1. **Context:** read `app/CLAUDE.md` (≤120 lines incl. the phase log) plus the `docs/ref/*.md` files listed for the session in §2.4. Read the full platform reference only if the ref pack is insufficient, and then patch the ref pack.
2. **Batch:** tasks under 3K output tokens are batched 3–4 per session (already applied: S-A, S-E, A2-01).
3. **Model:** opus-5.5 for protocol, state, firmware and research. Sonnet for UI, generators and docs. Human for compile/run, hardware and taste.
4. **Incremental context:** the last step of every session appends ≤15 lines to the `app/CLAUDE.md` `## Phase log` (files, public API signatures, gotchas). Firmware sessions append to `docs/ref/FIRMWARE-LOOP.md` `## Release log`.
5. **Tests with code:** no session ends without its listed tests green (`flutter test <files>`, or the firmware verify + emulation scripts).
6. **Never-rules:** every brief includes `docs/ref/NEVER-RULES.md`; `tx_guard.dart` enforces it at runtime.

**Agent brief skeleton:**

```text
Role: <session id> (<model>). Repo: /Users/saket.gaikwad/Guitar/mighty-tone, branch v1/<session>.
Read only: app/CLAUDE.md, docs/ref/<files>. Own only: <files>. Do not edit other files.
Do: <task ids + file list from BUILD-PLAN §2.3>. Tests: <test files>. Done when: flutter analyze clean + listed tests green.
Finish: append ≤15 lines to app/CLAUDE.md "## Phase log". Report files changed, tests, open risks.
```
