# Mightier Amp Fork Plan — NAM Integration for Mighty Space

Last updated: 2026-11-07

---

## 1. Architecture Comparison

### Mightier Amp (stock)
A full-featured Flutter app supporting multiple NUX devices (Mighty Lite, Mighty 8BT, Mighty Plug Air, Mighty Plug Pro, Mighty Space). Communicates via BLE MIDI using the NUX SysEx protocol (manufacturer bytes `0x43 0x58`).

**Key architecture:**
- `lib/bluetooth/devices/NuxDevice.dart` — abstract base class for all NUX devices
- `lib/bluetooth/devices/NuxReorderableDevice.dart` — adds reorderable effect chain (used by Plug Pro/Space)
- `lib/bluetooth/devices/NuxMightyPlugPro.dart` — Plug Pro device (7 presets, 9-slot reorderable chain, 29 amp models)
- `lib/bluetooth/devices/NuxMightySpace.dart` — extends NuxMightyPlugPro, adds speaker EQ and looper; BLE names `["MIGHTY SPACE", "NUX NGA-30W"]`
- `lib/bluetooth/devices/communication/plugProCommunication.dart` — protocol handler (SysEx encode/decode, preset read/write, drum machine, tuner, BT EQ)
- `lib/bluetooth/devices/effects/plug_pro/Amps.dart` — 29 amp model definitions (nuxIndex 1-29)
- `lib/bluetooth/devices/presets/PlugProPreset.dart` — 113+ byte preset data format
- `lib/bluetooth/ble_controllers/` — multiple BLE backends (FlutterBluePlus, MightyBle, WebBle, etc.)
- `lib/bluetooth/NuxDeviceControl.dart` — device discovery, connection management
- `lib/UI/` — full UI with preset editor, effect chain, drums, jam tracks, settings, toneshare

**BLE protocol (stock NUX):**
- Uses standard BLE MIDI service (service UUID for MIDI over BLE)
- Messages: MIDI CC (control change `0xb0`), Program Change (`0xc0`), SysEx (`0xf0...0xf7`)
- Manufacturer SysEx header: `0xf0 0x43 0x58` (Cherub/NUX)
- Amp model selection: CC#3 (`Head_iAMP`) with nuxIndex value (1-29)
- Effect enable/disable: CC to the head index with bit 6 toggling bypass (`value | 0x40` = bypassed)
- Effect chain order: SysEx `kSYX_MODULELINK` with 9-element slot order
- Preset save/recall: SysEx `kSYX_PRESET` / `kSYX_CURPRESET`

**Dependencies (pubspec.yaml):**
- SDK: `>=3.0.0 <=4.0.0`
- 20+ dependencies: flutter_blue_plus, mighty_ble, just_audio, permission_handler, pocketbase, qr_utils, etc.
- Many are local plugins in `./plugins/`

### mighty-nam app
A **completely separate** Flutter app — NOT a diff/patch of Mightier Amp. It shares the same `package name` (`mighty_plug_manager`) but has an entirely different codebase in `lib/`. The mighty-nam app was built from scratch as a NAM-specific controller; it only borrows some effect/processor definitions from Mightier Amp (vendored in `lib/nam/stock/vendor/`).

**Key architecture:**
- `lib/main.dart` — minimal entry point
- `lib/nam/nam_app.dart` — **the entire app** (~2300 lines, single StatefulWidget `NamLabApp`)
- `lib/nam/nam_tone_client.dart` — NAM tone control protocol (SysEx-based, input gain/bass/mid/treble/mix/output gain)
- `lib/nam/stock/rig.dart` — `HybridRig` class: signal chain model with 11 slots (gate, comp, fxa, fxb, drive, nam, cab, eq, mod, delay, reverb)
- `lib/nam/stock/catalog.dart` — stock NUX effect definitions (vendored from Mightier Amp)
- `lib/nam/stock/control_plan.dart` — translates HybridRig to stock NUX MIDI CC controls
- `lib/nam/stock/extra_fx.dart` — FX A/B (custom effects added by mighty-nam firmware: pitch shifter, auto wah, chorus, etc.)
- `lib/nam/stock/nam_tone.dart` — NAM tone parameter validation
- `lib/nam/rig_editor.dart` — drag-and-drop effect chain editor UI
- `lib/nam/tone_browser.dart` — TONE3000 capture browser
- `lib/nam/model_library.dart` — local capture storage
- `lib/nam/plug_model_transport.dart` — model transfer adapter
- `lib/nam/onboard_presets.dart` — 7-color preset management
- `lib/nam/firmware_setup.dart` — firmware installation links/help
- `lib/nam/tuner.dart`, `looper.dart` — tuner and looper clients
- `packages/nam_link/` — pure Dart protocol library (model transfer, chain serialization, TONE3000 API)
- `plugins/nam_device/` — native macOS/iOS plugin using CoreMIDI for USB communication

**Communication layer:**
- Uses **USB MIDI** (CoreMIDI), NOT BLE — the NamDevice plugin talks to the NUX Plug Pro over a USB cable
- Also supports MIDI via BLE (paired through macOS Audio MIDI Setup)
- Firmware identification: sends `0xf0 0x43 0x58 0x00 0xf7`, expects 45-byte reply containing 8-char identity string (e.g., "NAMLNK29")
- Custom protocol prefix: `0xf0 0x43 0x58 0x70 4 2` followed by command-specific bytes
- Model transfer: `NamLinkWire` with `0x4e 0x4c` (NL = NAM Link) — chunked binary transfer of 8192-byte NAM model slot
- Stock effect controls: `NamStockWire` — reads/writes the full 128-byte volatile effect preset via `0xf0 0x43 0x58 0x70 12 2` 
- NAM tone control: `NamToneWire` with `0x4e 0x47` (NG) — 6 parameters (input gain, bass, mid, treble, mix, output gain)
- FX A/B: `NamFxWire` with `0x4e 0x46` (NF) — two custom effect blocks with 16 bytes each
- Preset save: `NamPresetWire` with `0x4e 0x53` (NS) — save/recall/read colored presets
- Listening (output enable): `NamListening` — `0x4e 0x41` (NA) to arm/disarm audio output
- Tuner: `NamTunerWire` with `0x4e 0x55` (NU) — chromatic tuner from input signal
- Looper: `NamLoopWire` with `0x4e 0x4f` (NO) — record/play/stop/undo looper

**Dependencies (pubspec.yaml):**
- SDK: `>=3.6.0 <4.0.0`
- Minimal: nam_device (local plugin), nam_link (local package), flutter_web_auth_2, file_selector, url_launcher

### What mighty-nam ADDED vs Mightier Amp

| Feature | Mightier Amp | mighty-nam |
|---------|-------------|------------|
| NAM model loading | No | Yes — uploads 8192-byte A2 Lite models via USB MIDI |
| NAM tone EQ | No | Yes — 6-band (input gain, bass, mid, treble, mix, output gain) |
| Custom FX A/B | No | Yes — pitch shifter, auto wah, chorus, flanger, phaser, tremolo, vibrato |
| USB recording gain | No | Yes — adjustable USB record level |
| TONE3000 integration | No | Yes — browse/download/favorite captures from tone3000.com |
| Onboard preset bank | No | Yes — 7 color-coded presets saved to firmware flash |
| Looper (30/60sec) | Partial (basic) | Yes — full looper with overdub, undo/redo, level, timing |
| Tuner | SysEx-based | Custom wire protocol (higher precision chromatic) |
| Output buffer control | No | Yes — 8/16/32 sample output staging |
| Listening (audio enable) | Always on | Explicit arm/disarm with safety checks |
| Stock amp models (1-29) | Full UI control | Effects only — NAM replaces the amp block |
| Multi-device support | 7+ NUX devices | Plug Pro only (with mighty-nam firmware) |
| BLE connection | flutter_blue_plus | CoreMIDI (USB primary, BLE via Audio MIDI Setup) |
| Jam tracks | Yes | No |
| Drums | Yes | No |
| Cloud presets | Yes (Pocketbase) | TONE3000 only |
| QR sharing | Yes | No (uses JSON chain export) |
| Platform support | Android, iOS, macOS, Windows, Web | macOS, iOS, Web |

### Critical architectural difference

The two apps are **not incrementally different**. mighty-nam was built as a ground-up NAM controller that happens to reuse some stock effect definitions. It does NOT contain Mightier Amp's device abstraction, multi-device support, BLE stack, UI framework, or preset system. Merging them requires understanding that they are two separate apps that happen to control the same hardware.

---

## 2. Integration Plan

### 2.1 Approach: Fork Mightier Amp + Add NAM Layer

The correct approach is to fork Mightier Amp and add mighty-nam's NAM protocol as an **additional communication layer** that activates when the connected device reports a `NAMLNK*` firmware identity. This preserves all of Mightier Amp's stock NUX functionality while adding NAM features.

### 2.2 Files to copy from mighty-nam into the fork

**New directories to create in the fork:**

```
lib/nam/                           — NAM-specific code
  nam_tone_client.dart             — NAM tone EQ protocol
  fx_client.dart                   — FX A/B custom effects protocol  
  model_library.dart               — local capture storage
  tone_browser.dart                — TONE3000 browser widget
  tone_session_store.dart          — TONE3000 session persistence
  plug_model_transport.dart        — model transfer adapter
  onboard_presets.dart             — 7-color preset management
  starter_captures.dart            — bundled starter captures
  firmware_setup.dart              — firmware setup help card
  tuner.dart                       — custom tuner client
  tuner_dialog.dart                — tuner UI
  looper.dart                      — custom looper client  
  looper_dialog.dart               — looper UI
  stock/
    nam_tone.dart                  — NAM tone validation
    rig.dart                       — HybridRig (adapt to work with NuxDevice)
    control_plan.dart              — stock control plan
    catalog.dart                   — stock effects (already exists in Mightier Amp)
    extra_fx.dart                  — FX A/B definitions
    cut_eq.dart                    — high/low cut EQ
packages/nam_link/                 — pure Dart NAM protocol library (copy entirely)
  lib/src/protocol.dart            — MPL1 packet format, TransferClient, SimulatedPlug
  lib/src/model.dart               — LiteModel (A2 Lite capture format)
  lib/src/chain.dart               — chain serialization
  lib/src/tone3000.dart            — TONE3000 API client
  lib/src/topology.dart            — topology constants
plugins/nam_device/                — native CoreMIDI plugin (copy entirely)
  lib/nam_device.dart              — Flutter method channel
  macos/Classes/NamDevicePlugin.swift
  macos/Classes/NamMidi.swift      — CoreMIDI USB communication
  macos/Classes/NamLinkWire.swift  — all wire protocols (link, stock, FX, tone, preset, tuner, looper, listening, buffer)
  ios/Classes/NamDevicePlugin.swift
  ios/Classes/NamMidi.swift
```

### 2.3 What needs to be modified in Mightier Amp

#### A. Device detection and dual-mode switching

**File: `lib/bluetooth/NuxDeviceControl.dart`**
- After connecting to a device and receiving the firmware version string, check if it matches `NAMLNK*` pattern
- If yes, switch to "NAM mode" — keep the stock NuxMightySpace/PlugPro device object for effects, but also instantiate the NAM communication layer
- Add a `bool isNamFirmware` flag to NuxDeviceControl

**File: `lib/bluetooth/devices/NuxMightyPlugPro.dart`**  
- In `setVersionDate()`, check if the version string is `NAMLNK*` and set a `namFirmware` flag
- When NAM firmware is detected, modify `effectsChainLength` to include FX A/B slots (11 instead of 9)

**File: `lib/bluetooth/devices/NuxMightySpace.dart`**
- Add `get isNamFirmware` based on version string
- Override BLE name matching to also accept mighty-nam firmware advertisement names

#### B. Amp model selector — dual mode (stock + NAM)

**File: `lib/bluetooth/devices/effects/plug_pro/Amps.dart`**
- Add NAM amp entries at indices 30+ (or a separate "NAM" category)
- These are NOT real Processor objects — they represent loaded NAM captures
- When a NAM capture is selected, the amp block switches to NAM mode (bypasses the stock amp DSP)

**File: `lib/UI/pages/presetEditor.dart`**
- When in NAM mode, show the NAM capture selector instead of the stock amp model dropdown
- Show the NAM tone controls (6 sliders: input gain, bass, mid, treble, mix, output gain) instead of stock amp parameters
- The rest of the effect chain (gate, comp, cab, EQ, mod, delay, reverb) remains exactly the same

#### C. Communication layer adaptation

**New file: `lib/bluetooth/devices/communication/namCommunication.dart`**
- Bridge between Mightier Amp's BLE-based communication and mighty-nam's CoreMIDI-based protocol
- For USB connections: use NamDevice plugin directly
- For BLE connections: translate mighty-nam's SysEx wire formats into BLE MIDI packets via Mightier Amp's existing BLE stack
- The SysEx format is IDENTICAL for USB and BLE — just different transport layers

**Key insight:** The NUX Mighty Space uses the SAME SysEx protocol over both USB and BLE. The BLE MIDI service wraps SysEx in BLE MIDI packets (splitting large messages). Mightier Amp already handles BLE MIDI SysEx splitting/reassembly in its BLE controllers. So the mighty-nam SysEx commands can be sent over BLE by wrapping them in Mightier Amp's existing `sendBLEData()` infrastructure.

#### D. UI modifications

**Preset editor changes:**
1. Detect firmware mode (stock NUX vs NAMLNK)
2. If NAMLNK: show a "NAM" block in the signal chain with capture browser
3. Keep all stock effect controls identical
4. Add NAM tone controls when NAM capture is active
5. Add FX A/B slots to the chain editor (if firmware supports it)
6. Add onboard preset strip (7 colors) for save/recall

**New UI screens:**
- NAM capture browser (adapt `tone_browser.dart`)
- NAM capture library (local favorites)
- Firmware setup page (links to mighty-nam builder)
- Enhanced looper page (mighty-nam's looper has more controls)

### 2.4 BLE Protocol Analysis

**Stock NUX and NAM use the SAME BLE service/characteristic.** Both use BLE MIDI, which carries standard MIDI messages including SysEx. The difference is in the SysEx CONTENT:

| Protocol | SysEx prefix | Purpose |
|----------|-------------|---------|
| Stock NUX firmware version | `F0 43 58 00 F7` | Request firmware ID |
| Stock NUX firmware reply | `F0 43 58 10 ...` | 45 bytes with ID + "PLUGPRO\0" |
| Stock preset read | `F0 43 58 70 [SyxMsg] ...` | Read/write presets |
| Stock effect control | `B0 [CC] [value]` | MIDI CC for each parameter |
| NAM model transfer | `F0 43 58 70 04 02 4E 4C 01 ...` | Chunked 8192-byte model upload |
| NAM tone control | `F0 43 58 70 04 02 4E 47 01 ...` | 6-param EQ for NAM capture |
| NAM FX A/B | `F0 43 58 70 04 02 4E 46 01 ...` | Custom effect blocks |
| NAM listening | `F0 43 58 70 04 02 4E 41 ...` | Enable/disable audio output |
| NAM preset save | `F0 43 58 70 04 02 4E 53 01 ...` | Save preset to flash |
| NAM output buffer | `F0 43 58 70 04 02 4E 42 ...` | Set output buffer size |
| NAM tuner | `F0 43 58 70 04 02 4E 55 01 ...` | Chromatic tuner |
| NAM looper | `F0 43 58 70 04 02 4E 4F 01 ...` | Looper controls |
| NAM status read | `F0 43 58 70 04 02 4E 50 [page]` | Read diagnostic status pages |
| Stock effect read | `F0 43 58 70 0C 02 F7` | Read full 128-byte volatile preset |
| Stock effect write | `B0 [CC] [value]` (MIDI CC) | Individual parameter updates |
| Stock chain order | `F0 43 58 70 0D 01 09 ...` | Set 9-element effect order |

**All NAM commands use the same `F0 43 58` manufacturer ID as stock NUX.** The mighty-nam firmware extends the protocol namespace by using `0x70 04 02` + a two-byte command identifier (`4E xx` = "N" + command letter). This means all NAM commands can flow through the existing BLE MIDI channel without any transport-layer changes.

---

## 3. Effort Estimate

### Prerequisites
- macOS with Xcode 15+ installed
- Flutter SDK 3.6+ (matches mighty-nam's requirement)
- Apple Developer account (for iOS/macOS signing)
- NUX Mighty Space with mighty-nam firmware installed
- USB cable for testing

### Breakdown

| Task | Hours | Notes |
|------|-------|-------|
| **Setup** | | |
| Fork Mightier Amp repo, set up Flutter env | 2 | Flutter 3.6, resolve dependency conflicts |
| iOS/macOS signing and provisioning | 3 | Xcode project config, entitlements for BLE/CoreMIDI |
| Build and run stock Mightier Amp on device | 2 | Verify existing app works with stock firmware |
| **NAM Protocol Integration** | | |
| Copy nam_link package and nam_device plugin | 2 | Adapt pubspec.yaml, fix import paths |
| Create NamCommunication bridge class | 8 | Bridge BLE transport to NAM SysEx commands |
| Firmware detection (NAMLNK* version parsing) | 3 | Modify NuxMightyPlugPro/Space version handling |
| NAM model upload over BLE | 6 | Adapt TransferClient for BLE chunking (max ~20 bytes/packet) |
| NAM tone controls integration | 3 | Wire NamToneClient through BLE |
| FX A/B integration | 4 | Add extra effect blocks when firmware supports it |
| Stock effect controls via NamStockWire | 4 | Read/write volatile preset through NAM path |
| Preset save/recall (onboard 7 colors) | 4 | NamPresetWire through BLE |
| Listening (audio enable/disable) | 2 | Safety-critical — verify before enabling |
| Output buffer control | 1 | Simple command |
| Tuner integration | 3 | Adapt tuner to use NAM tuner protocol when available |
| Looper integration | 3 | Adapt existing looper page for NAM looper protocol |
| **UI Modifications** | | |
| Amp model selector: add NAM category | 4 | Show "NAM Capture" option alongside 29 stock models |
| NAM capture browser UI | 6 | Adapt tone_browser.dart for Mightier Amp's UI framework |
| NAM tone controls UI (6 sliders) | 3 | Show when NAM capture is active |
| Onboard preset strip (7 colors) | 4 | Color-coded preset selector |
| FX A/B chain slots in editor | 4 | New effect type for custom FX blocks |
| Capture library management | 4 | Local favorites, import .nam files |
| Firmware setup page | 2 | Links to mighty-nam builder |
| **Testing** | | |
| Stock firmware testing (regression) | 4 | Verify nothing broke for stock NUX users |
| NAM firmware testing (all features) | 6 | Model upload, effect control, preset save, tuner, looper |
| BLE reliability testing | 4 | SysEx splitting, reconnection, timeout handling |
| iOS testing | 3 | iOS-specific BLE behavior, Bluefy compatibility |
| Edge cases (firmware switch, disconnect) | 3 | App handles mixed firmware scenarios gracefully |

### Summary

| Category | Hours |
|----------|-------|
| Setup | 7 |
| NAM Protocol Integration | 43 |
| UI Modifications | 27 |
| Testing | 20 |
| **Total** | **97 hours** |

At 3-4 productive hours per day of hobby work, this is roughly **25-33 days** or **5-7 weeks**.

---

## 4. Dependencies and Blockers

### Flutter SDK
- mighty-nam requires SDK `>=3.6.0` while Mightier Amp requires `>=3.0.0`
- Use 3.6.0+ for the fork (backward compatible with all Mightier Amp code)
- Flutter stable channel recommended

### iOS Development
- Xcode 15+ required
- Apple Developer account ($99/year) for device testing
- Entitlements needed: `com.apple.security.device.bluetooth` (BLE), `com.apple.security.device.usb` (USB)
- Provisioning profile for the specific app bundle ID
- CoreMIDI entitlement for USB MIDI on macOS

### Hardware Requirements
- NUX Mighty Space with mighty-nam firmware flashed (essential for testing)
- USB-C cable for USB MIDI connection (faster iteration than BLE)
- iPhone/iPad for iOS BLE testing
- Mac for development and macOS app testing

### Third-party Packages
- `flutter_web_auth_2` 3.1.2 — for TONE3000 OAuth flow (new dependency)
- `file_selector` ^1.0.3 — for .nam file import (new dependency)
- `nam_link` — local package (copy from mighty-nam)
- `nam_device` — local plugin (copy from mighty-nam)
- All existing Mightier Amp dependencies remain

### Blockers
1. **Firmware must be flashed first** — The app integration is meaningless without mighty-nam firmware on the Mighty Space. This is the firmware work tracked in FIRMWARE-HANDOFF-V2.md.
2. **BLE model transfer speed** — Uploading an 8192-byte NAM model over BLE MIDI is slow (~20 bytes per packet at ~7.5ms interval = ~55 seconds). USB is much faster. This may make BLE-only model upload impractical for real-time switching.
3. **BLE packet size** — Some NAM SysEx messages exceed BLE MIDI's typical 20-byte MTU. Mightier Amp already handles SysEx splitting, but the mighty-nam wire protocols expect atomic request/reply. Need to verify the reassembly works correctly.
4. **TONE3000 API registration** — Browsing captures requires a TONE3000 app registration (publishable client ID). This is a one-time setup but requires an account.

---

## 5. Future Extensibility

### Can the firmware be updated independently of the app?
**Yes.** The firmware is flashed via NUX's Device Updater tool (or mighty-nam's browser-based builder). The app connects afterward and queries the firmware identity. As long as the wire protocol is backward-compatible, the app works with new firmware versions. The mighty-nam firmware already has 29 versions (NAMLNK01 through NAMLNK29), and the app handles all of them via identity-string checking.

### Can new NAM captures be loaded without re-flashing firmware?
**Yes — that is the entire point of the NAMLNK protocol.** Starting from NAMLNK01, NAM captures are uploaded to RAM at runtime via USB/BLE MIDI. Starting from NAMLNK10, captures can also be saved to flash (onboard presets) so they persist across power cycles. The firmware never needs to be re-flashed to change captures. Re-flashing is only needed to update the NAM engine code itself or add new firmware features.

### How would NAM pedal captures (effects, not amps) work?
NAM captures can model any audio processor, not just amplifiers. A pedal capture (e.g., a Tube Screamer model) could be loaded into the NAM slot and used as a drive/boost. The current architecture places the NAM block at a fixed position in the signal chain. To use NAM as an effect pedal, the user would:
1. Load a pedal capture into the NAM slot
2. Disable the NAM slot's cabinet (the pedal capture is full-range)
3. Select a stock amp model if desired (this would mean running NAM + stock amp simultaneously, which the current firmware does NOT support — it's NAM OR stock amp)

**Future firmware change needed:** Allow the NAM engine to be positioned differently in the signal chain, or add a second NAM slot for drive effects. This is a firmware architecture change.

### How would extending the signal chain work?
The current firmware supports a fixed 9-slot (stock) or 11-slot (with FX A/B) reorderable chain. The slot types are fixed: gate, comp, [fxa, fxb], drive, amp/nam, cab, eq, mod, delay, reverb. Adding more slots (e.g., a second NAM slot for drive, or more custom FX slots) requires firmware changes to:
1. Increase the chain buffer size
2. Add routing for the new slots
3. Update the stock control wire protocol

The app side is relatively easy — just add more `RigBlock` entries. The hard part is firmware DSP budget (the CPU is already at ~55% utilization with NAM + effects).

### Firmware update + app update lifecycle
1. User downloads new mighty-nam firmware from the builder website
2. Puts device in DFU mode, flashes via NUX Device Updater
3. Device restarts with new firmware
4. App connects, reads new firmware identity (e.g., NAMLNK30)
5. App checks if identity is in its supported list; if not, shows "update your app"
6. App update adds the new identity to its supported list + any new features

The identity check in the app is the compatibility gate. Both the Swift `NamLinkWire` code and the Dart `nam_app.dart` have explicit string lists of supported identities. New firmware versions must be added to these lists.

---

## 6. Firmware Compatibility — Baked-in vs App-Controlled

### Current state: App-controlled runtime switching IS already implemented

The mighty-nam firmware (NAMLNK01+) already supports runtime NAM model switching via USB/BLE MIDI. This is NOT a baked-in-only system. The protocol works as follows:

1. App sends `Hello` packet to discover firmware capabilities
2. App sends `Begin` packet with model size (8192 bytes) and CRC32 checksum
3. App sends `Data` packets (256 bytes each, 32 packets total) with the A2 Lite weights
4. App sends `Commit` packet — firmware validates CRC32, loads weights into RAM, starts NAM inference
5. Firmware reports via status pages: model checksum, processing state, fault status, block count

**The NAM engine IS capable of runtime switching.** Each `Begin`/`Data`/`Commit` cycle replaces the active NAM model in RAM. There is no firmware re-flash needed. The entire 8192-byte model (1,871 float32 weights + header/padding) is uploaded in ~2-3 seconds over USB MIDI (or ~55 seconds over BLE).

### What "baked-in" means in this context

The term "baked-in" refers to the NAM captures that are stored in the firmware's flash memory (in the "retired amp model regions" that were reclaimed during firmware patching). These baked-in captures:
- Are placed at specific flash addresses during firmware build time
- Cannot be changed without re-flashing the firmware
- Serve as the initial/default captures available after power-on

Starting from NAMLNK10, the firmware also has an **onboard preset bank** (7 slots in flash) that can save app-uploaded captures permanently. This effectively makes "baked-in" captures redundant — the user uploads their preferred captures via the app and saves them onboard.

### Firmware changes needed for our use case

**None for basic NAM functionality.** The existing mighty-nam firmware for Mighty Plug Pro already supports:
- Runtime NAM model upload via USB/BLE ✓
- Onboard preset save (7 color slots) ✓
- Full stock effect chain control ✓
- NAM tone EQ ✓
- Custom FX A/B ✓
- Listening (audio output enable/disable) ✓
- Tuner ✓
- Looper ✓
- Output buffer control ✓

**What IS needed is porting the firmware to Mighty Space** (the work tracked in FIRMWARE-HANDOFF-V2.md). The firmware code is identical between Plug Pro and Space (98.95% binary match), but the hook addresses and injection regions need to be relocated. This work is 99.4% complete (168/169 relocations resolved).

### BLE vs USB for model upload

| Transport | Speed | Latency | User Experience |
|-----------|-------|---------|-----------------|
| USB MIDI | ~35 KB/s (256-byte SysEx, 4ms round-trip) | ~2-3 seconds for 8KB model | Good — fast enough for live switching |
| BLE MIDI | ~2 KB/s (20-byte packets, 7.5ms interval) | ~55 seconds for 8KB model | Poor — too slow for live switching |

**Recommendation:** For the forked app, support both transports but make the UX clear:
- USB: "Load capture" — fast, practical for live use
- BLE: "Queue capture" — upload in background, notify when ready
- Onboard presets: Power-on with saved captures, switch instantly between 7 colors

### The "stock + NAM in one app" model

The user's goal is ONE app that can:
1. Connect to Mighty Space via BLE (or USB)
2. If stock NUX firmware → show all 29 stock amps + all effects (existing Mightier Amp behavior)
3. If mighty-nam firmware → show stock effects + NAM capture selector (replacing the amp block)
4. Eventually: show both stock amps AND NAM captures in the same model selector, but this requires firmware support for switching between stock amp mode and NAM mode at runtime

**Firmware capability check:** The NAMLNK firmware DOES support bypassing the NAM block and falling back to the stock amp. The `namEnabled` flag in `NamStockWire.Plan` controls this. When NAM is bypassed, the stock amp model at index 3 in the volatile preset becomes active. This means the firmware already supports the dual-mode concept.

---

## 7. Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| BLE model upload too slow | HIGH | MEDIUM | Use onboard presets; accept USB for initial upload |
| BLE SysEx reassembly issues | MEDIUM | HIGH | Test extensively; may need custom fragmentation logic |
| Flutter version conflicts | LOW | LOW | Use 3.6.0+; test Mightier Amp's plugins still build |
| Mighty Space firmware port incomplete | LOW | BLOCKING | 99.4% done; 1 unresolved relocation doesn't affect core |
| TONE3000 API changes | LOW | LOW | Captures can be imported from .nam files locally |
| Apple rejects app for DFU/firmware content | MEDIUM | MEDIUM | Remove any firmware-related functionality from App Store build |
| Mightier Amp upstream changes | LOW | LOW | Fork diverges; merge upstream periodically |

---

## 8. Recommended Implementation Order

### Phase 1: Foundation (Week 1-2)
1. Fork Mightier Amp
2. Add nam_link package and nam_device plugin
3. Implement firmware identity detection (NAMLNK* parsing)
4. Build and test against stock firmware (nothing should change)

### Phase 2: NAM Protocol over BLE (Week 2-4)
1. Create NamCommunication bridge for BLE transport
2. Implement NAM status read (diagnostic pages over BLE)
3. Implement stock effect control via NamStockWire over BLE
4. Test with mighty-nam firmware on Mighty Space

### Phase 3: NAM Model Upload (Week 4-5)
1. Implement model transfer over BLE (with chunking)
2. Add capture import (local .nam files)
3. Add NAM capture selector in the amp block UI
4. Test model upload and switching

### Phase 4: Full Feature Parity (Week 5-7)
1. NAM tone controls (6 sliders)
2. FX A/B blocks
3. Onboard preset bank (7 colors)
4. Tuner and looper via NAM protocol
5. TONE3000 integration
6. Comprehensive testing
