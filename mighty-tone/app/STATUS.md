# Space Tones App — Status

_Last updated: 2026-11-20_

---

## Firmware

| Item | Status |
|---|---|
| Binary | `firmware/v5/out/NGA30W_SPCNAM01_v5_seeded_r9.bin` |
| SHA-256 | `be54352c…db860` |
| Verification | ✅ 93/93 preset checks + 5/5 code checks. Emulation: guitar reaches TX with 0 faults; slot levels within 0.21 dB. |
| Flash status | Built and verified, **ready to flash** — not yet flashed to hardware |
| r9 delta | NAM marker moved from p[33..34] to **p[125..127]**. CC 29/30 no longer corrupt it, but whole-record writes that zero p[125..127] still reset NAM controls. |

---

## App Build State

| Item | State |
|---|---|
| Flutter SDK | **NOT installed** (`which flutter` → nothing) — **hard blocker for first compile** |
| Platform folders (`android/`, `ios/`) | **MISSING** — `flutter create` has never been run in `app/` |
| Compile result | **Never compiled** — known error: `loadedEffect` in `patches_screen.dart` / `patches_sheets.dart`; expect more on `flutter analyze` |
| Tests | **MISSING** — `app/test/` is empty |

---

## Protocol / Model Layer

| Component | State |
|---|---|
| `preset.dart` / `chain.dart` byte layout | **WRONG — BLOCKER.** 125-byte size (must be 128), master at p[100] (must be p[84]), marker at p[33] (must be p[125] for r9). `toBytes()` zeroes the buffer instead of preserving bytes read. |
| `nam_protocol.dart` N-family framing | **WRONG — BLOCKER.** Wrong SysEx prefix; no pack7, nonce, or 5×7-bit CRC; `NO` looper doesn't exist; mix neutral is 100 not 50. |
| BLE layer (`ble_midi_service.dart`) | PARTIAL. `ReactiveBleAdapter` builds correctly but is **never instantiated**. No RX parser, no SysEx reassembly, no NR paging, no write queue. |
| `crc32` / `TransferPacket` / `ModelTransferClient` | ✅ REAL — matches MPL1 §4.3; keep these. |
| `tone3000_client.dart` | ✅ REAL — PKCE, catalog, download work. OAuth UI and keychain store are still TODO. |

---

## UI / Screens

| Component | State |
|---|---|
| 11 Boss widgets | ✅ REAL — finished, reusable as-is |
| 5 screens (Amp, Patches, NAM Library, Drums, Settings) | ✅ UI scaffolded — real layouts, hardcoded/mock data, no live BLE I/O |
| `BossTheme.dark` / `BossColors` / `router.dart` | ✅ REAL |
| Bank strip / preset arrows | Not tappable — no PC ever sent |
| Signal-chain meters | Hardcoded (0.72 / "47%") |
| Drums screen | Mock-only; drum audio **not processed** on V5 r9 — must be hidden when SPCNAM01 is detected |
| Tuner screen | Directory `features/tuner/` exists, **empty** |

---

## Key Blockers

| # | Blocker |
|---|---|
| B0 | No Flutter SDK, no platform folders, code never compiled, no tests |
| B1 | `preset.dart` / `chain.dart` — wrong 125-byte layout (master at p[100], marker at p[33]) |
| B2 | `nam_protocol.dart` — N-family framing wrong (wrong prefix, no pack7 / nonce / CRC) |
| B3 | BLE not wired — no RX parser, no SysEx reassembly, no NR paging, no correlator |
| B4 | No stock effect catalog — can't control EFX / MOD / DLY / RVB / CAB models or params |
| B5 | No preset-switch UI — bank strip not tappable, no PC sent |
| B6 | Save path uses `0x75 30 slot` (EEPROM-only) instead of NS op2 |

---

## V1 Effort Estimate

V1 scope: BLE connect; show/switch 7 NAM presets; volume, EQ, effects on/off + params; save/load; SPCNAM01 detection.

| Task | Description | Agent-hours |
|---|---|---|
| T1 | SDK + `flutter create` + compile clean | 1.5 |
| T2 | Raw 128-byte `PresetBytes` model + golden tests from r9 bank | 2 |
| T3 | Stock catalog from `knowledge/device/mighty-space.json` | 1.5 |
| T4 | BLE-MIDI codec (TX packetize, RX parse, SysEx reassembly) | 1.5 |
| T5 | V5 N codec (pack7, nonce, CRC, NP/NS/NG/NF/NA/NB) | 3 |
| T6 | Transport (write queue, 10 ms pacing, coalescing, correlator, MTU) | 2 |
| T7 | Device session + SPCNAM01 detection via NP 00 | 2.5 |
| T8 | `AmpNotifier` wired to device (CC, NG, NS op2, 0D) | 3 |
| T9 | UI adaptation (node chain, graphic EQ, NAM knobs, bank strip) | 3 |
| T10 | Patches (NS op1, save via NS op2, Hive byte store) | 3 |
| T11 | Settings banner from NP pages; hide Drums tab on V5 | 1 |
| T12 | Hardware integration + debug | 3–5 |
| **Total** | | **25–32 agent-hours** |

T2 / T3 / T4 can run in parallel after T1; wall-clock ≈ 18–22 hours.

---

## Authoritative References

- `docs/EXECUTION-PLAN.md` — full code audit (2026-11-20), complete task list, risk register
- `docs/SPACE-PLATFORM-REFERENCE.md` — firmware-verified protocol *(note: §2.1/§2.4 describes r6 marker at p[33..34]; r9 moved it to p[125..127] per EXECUTION-PLAN §1.8)*
- `app/CLAUDE.md` — compact agent reference derived from both of the above
