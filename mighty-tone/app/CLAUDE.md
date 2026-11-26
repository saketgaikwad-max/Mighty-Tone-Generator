# Space Tones — Flutter App (agent reference)

**App:** Space Tones — Flutter BLE controller for NUX Mighty Space (NGA-30W) running **SPCNAM01 firmware r9**. Boss AE dark-only design language.

---

## Architecture

| Layer | Library |
|---|---|
| State | `flutter_riverpod` — `StateNotifierProvider` |
| Navigation | `go_router` — `ShellRoute` with 5 tabs |
| BLE | `flutter_reactive_ble` (**not** `flutter_blue_plus` — commercial licence) |
| Storage | Hive |
| Theme | `BossTheme.dark` / `BossColors` in `lib/core/theme/boss_theme.dart` |

---

## Firmware facts (r9) — read SPACE-PLATFORM-REFERENCE.md §0–§2 before touching protocol

> ⚠️ `SPACE-PLATFORM-REFERENCE.md` §2.1/§2.4 describes **r6** for bytes 33–35 and 125–127. r9 moved the NAM marker; the table below reflects r9 (see EXECUTION-PLAN.md §1.8 for the delta).

| Fact | Correct (r9) | Do NOT use |
|---|---|---|
| Preset record size | **128 bytes** | ~~125~~ (Mightier's meaningful prefix; bytes 125–127 must round-trip) |
| NAM marker location | **p[0x7D..0x7F]** = p[125..127] | ~~p[33..34]~~ — in r9 those are plain AMP P7/P8 (50/50) |
| NAM validity | p[125]=78 `'N'`, p[126]∈{1,2}, p[127]=record level if mode 2 | |
| Master volume byte | **p[84]** (CC 73) | ~~p[100]~~ — that is the first byte of the name field |
| Name field | p[100..115] 16-byte NUL-padded ASCII | |
| CC 29/30 | **NEVER SEND** — corrupts older firmware; keep rule even on r9 | |
| NAM tone ranges (CC 23–28) | gain ≤96, bass ≤24, mid ≤24, treble ≤24, mix ≤100, out ≤96 | Out-of-range → all 6 silently revert to defaults |
| NAM tone mix neutral | **100** (full wet) | ~~50~~ |
| Save on V5 | **NS op2** | ~~`0x75 30 slot`~~ — EEPROM-only, V5 recall ignores it |
| V5 detection | NP 00 → `0x4E4C4B31` 'NLK1' | ~~version string~~ — V5 r9 returns stock identity |

**Full CC map and SysEx table:** `docs/SPACE-PLATFORM-REFERENCE.md` §1.6–§1.7 is authoritative.

**N-family framing (V5):** `F0 43 58 70 04 02 4E <letter> 01 … pack7(payload) nonceL nonceH crc5×7 F7`
See §1.6.4 for pack7, 5×7-bit values, nonce requirements, and the NR paging protocol (§1.6.9).

**Firmware nodes:** WAH(0) · CMP(1) · EFX(2) · AMP/NAM(3) · EQ(4) · NG(5) · MOD(6) · DLY(7) · RVB(8) · CAB(9) · SR(10) · FX-A(11) · FX-B(12)

---

## Current code state (2026-11-20 audit — see EXECUTION-PLAN.md §1 for full details)

### ✅ Real — reuse as-is
| What | Notes |
|---|---|
| 11 Boss widgets (`boss_fader` … `chain_block_card`) | Finished custom painters + interaction; reuse as-is |
| `BossTheme.dark` / `BossColors` in `boss_theme.dart` | All design tokens (note: no `BossTextStyles` class) |
| `router.dart` + `main.dart` | GoRouter `ShellRoute`, 5 tabs, Riverpod `ProviderScope` |
| `tone3000_client.dart` | PKCE, catalog, download, redirect guard — real logic |
| `crc32` / `TransferPacket` / `ModelTransferClient` in `nam_protocol.dart` | Matches MPL1 §4.3; keep |
| `ReactiveBleAdapter` in `ble_midi_service.dart` | Real BLE work (scan/connect/write/notify) but **never instantiated** |
| Undo/redo (depth 50) + amp+cab auto-bypass in `amp_state.dart` | Local logic only; no device I/O |

### ❌ BLOCKERS — rewrite before anything touches the device

**`preset.dart` and `chain.dart` — wrong byte layout:**
- `_presetLength = 125` → must be **128**
- `_masterVolumeOffset = 100` → must be **84**
- `_namMarkerOffset = 33` → must be **125** (r9 moved marker to p[125..127])
- `toBytes()` zeroes the buffer from scratch — must preserve bytes read (rule §2.4-1)
- NAM tone values not range-clamped to 96/24/24/24/100/96
- Replace with a raw `PresetBytes` model: hold 128 bytes, getters/setters per §2.1, never synthesize

**`nam_protocol.dart` N-family builders — wrong framing:**
- Emits `F0 43 58 70 4E <dir> 'X' …` — missing `04 02`, no pack7, no nonce, no CRC
- `NamToneParams.level` defaults to 50 → must default to **100** (mix = 100 = full wet)
- `NO` looper does not exist — delete
- Keep: `crc32`, `TransferPacket`, `ModelTransferClient`, `SimulatedTransport`
- Port correct framing from `~/Guitar/.research/mighty-nam/app/lib/nam/nam_tone_client.dart`

**BLE layer — not wired:**
- `ConnectionNotifier.startScan()` / `connect()` just set fields; never call `BleMidiService`
- No BLE-MIDI RX parser (header + timestamp bytes, running status, SysEx reassembly)
- No NR page fetch / reply correlator; no TX write queue / CC coalescing / MTU request

**Domain model — wrong architecture:**
- `EffectSlotType` order does not map to firmware nodes 0–10
- Stock effect catalog was deleted; app cannot pick a reverb model or set parameters
- `peq_model.dart` placeholder is wrong; V1 EQ is graphic via CC 31–42 (type 1=6-band, type 3=10-band, type 4=cut)

### ⚠️ Stubs (shape only, fakes success)
- `connection_state.dart` — scan / connect / `isNamFirmware` are stubs
- `patches_state.dart` — Hive box never opened; `sendToAmp()` fakes success
- `nam_library_state.dart` — download bytes discarded; device ops fake success; storage meter still wrong
- Screens — bank strip/arrows not tappable, meters hardcoded, patches always empty

**Has never compiled.** No Flutter SDK on this machine; no `android/` or `ios/` platform folders. Known compile error: `loadedEffect` in `patches_screen.dart` and `patches_sheets.dart`.

---

## Key reference files — read before changing protocol or models

| File | What it has |
|---|---|
| `docs/SPACE-PLATFORM-REFERENCE.md` | Authoritative protocol. §0.1 resolved conflicts. §1.6 N-family. §1.7 CC map. §2.1 preset byte map. §2.4 serialisation rules. §7 never-do list. *(§2.1 rows for bytes 33–35 / 125–127 describe r6; see EXECUTION-PLAN §1.8 for r9 delta)* |
| `docs/EXECUTION-PLAN.md` | 2026-11-20 full audit; blockers B0–B6; task list T1–T12; r9 delta; risk register |
| `~/Guitar/.research/mighty-nam/app/lib/nam/nam_tone_client.dart` | Correct V5 N-family framing to port |
| `~/Guitar/.research/mighty-nam/app/packages/nam_link/lib/src/model.dart` | A2-Lite `.nam` → MAP2 converter reference |
| `knowledge/device/mighty-space.json` | Stock effect catalog (29 amps, 34 cabs, all effects + byte offsets) |

---

## Never-do rules (SPACE-PLATFORM-REFERENCE.md §7)

1. **Never CC 29 or CC 30** — corrupts NAM marker on older firmware; keep rule on r9 too
2. **Never CC 23–28 out of range** (96/24/24/24/100/96) — all 6 controls silently revert to defaults
3. **Never push cached preset** after connect / reconnect / PC — amp is source of truth; re-read `0C`/NG/NF
4. **Never SysEx 0x0B B** (preset upload) on V5 — clears the NAM marker
5. **Never `0x75 30 slot`** as save on V5 — EEPROM-only write, V5 recall ignores it
6. **Never PC to an empty slot** / enable via CC 83 — `mpp_bank_clear` → amp goes silent
7. **Never 0x0D with ≠ 9 ids** — shifts the chain order; V5 falls back to stock
8. **Never assume NG/NV/NF/CC edits persist** — live RAM only until NS op2
9. **Never upload a non-A2-Lite `.nam`** — COMMIT returns status 5; validate first
10. **Never forget `NA 01` after upload** — NL disarms listening; tuner also fails while listening
11. **Never bytes > 0x7F** in SysEx payload — MIDI data must be 7-bit; use pack7 for all N-family
12. **Never drums / looper / aux-in on V5 r9** — not processed by the audio path
13. **Never use `preset.dart` offsets as-is** (125-byte, master at 100, marker at p[33]) — all wrong
14. **Never use `nam_protocol.dart` N-family builders as-is** — framing is wrong
15. **Never use Mightier / Plug Pro addresses** — Space has different firmware base addresses

---

## Design rules

- ALL colors from `BossColors` in `boss_theme.dart`. No hardcoded colors.
- Labels: uppercase, 8–9 px, `letterSpacing: 1.4`, `fontWeight: 600`
- Mono font: `ShareTechMono` for seven-segment displays and readouts
- LED on: `0xFF04FDBF` (teal). LED off: `0xFF2C2D33`
- Module widget = rounded card with enclosure gradient + noise texture + inset shadow

---

## Flutter SDK note

Flutter SDK is **not installed** on this machine. Write correct Dart by static analysis.
Do NOT run `flutter`/`dart` commands unless you first verify: `which flutter && flutter --version`
