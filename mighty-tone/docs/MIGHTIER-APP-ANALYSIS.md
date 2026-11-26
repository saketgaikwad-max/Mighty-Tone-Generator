# Mightier Amp — Complete Reverse Engineering Analysis

**Generated:** 2026-11-08
**Purpose:** Full understanding of the Mightier Amp and mighty-nam codebases to inform the redesigned Mighty Tone app.
**Sources:** 6 parallel analysis agents covering architecture, BLE protocol, effects/amps, UI patterns, native plugins, and online research.

---

## Table of Contents

1. [Project Identity](#1-project-identity)
2. [Architecture Overview](#2-architecture-overview)
3. [State Management](#3-state-management)
4. [Navigation Structure](#4-navigation-structure)
5. [Screen Inventory](#5-screen-inventory)
6. [BLE Protocol & Device Communication](#6-ble-protocol--device-communication)
7. [Amp Models (29 Stock)](#7-amp-models-29-stock)
8. [Effects Catalog](#8-effects-catalog)
9. [Signal Chain Architecture](#9-signal-chain-architecture)
10. [Preset Byte Format](#10-preset-byte-format)
11. [MIDI CC Map](#11-midi-cc-map)
12. [Cabinets / IRs](#12-cabinets--irs)
13. [NAM Firmware Extensions](#13-nam-firmware-extensions)
14. [Widget Catalog](#14-widget-catalog)
15. [Theming](#15-theming)
16. [Assets](#16-assets)
17. [Native Plugins](#17-native-plugins)
18. [Platform Permissions & Build Config](#18-platform-permissions--build-config)
19. [Persistence & Cloud](#19-persistence--cloud)
20. [mighty-nam UI Comparison](#20-mighty-nam-ui-comparison)
21. [External Research & Community Intel](#21-external-research--community-intel)
22. [Key Findings for Redesign](#22-key-findings-for-redesign)

---

## 1. Project Identity

| Field | Value |
|-------|-------|
| Package name | `mighty_plug_manager` |
| Version | 1.0.18+68 |
| SDK | Dart >=3.0.0 <=4.0.0 |
| Author | Dian Iliev (Tuntorius), MIT licensed |
| GitHub | https://github.com/tuntorius/mightier_amp (236 stars, 31 forks, 556 commits) |
| Status | **Developer inactive since May 2026**, app removed from App Store |
| Purpose | Third-party management app for NUX guitar amplifiers over BLE MIDI |

**mighty-nam** (separate project by santismo):
| Field | Value |
|-------|-------|
| GitHub | https://github.com/santismo/mighty-nam |
| Purpose | NAM (Neural Amp Modeler) firmware + Mac editor + iPhone web controller for NUX Mighty Plug Pro |
| Current firmware | NAMLNK29 r2 |
| Mac app | Flutter + CoreMIDI (USB, not BLE) |
| Phone controller | Web Bluetooth via Bluefy browser |

---

## 2. Architecture Overview

### Mightier Amp Layer Diagram

```
+================================================================+
|                        PRESENTATION LAYER                       |
|  MaterialApp → MainTabs (5 tabs)                                |
|    Tab 0: PresetEditor (channel selector + effect chain + params)|
|    Tab 1: PresetList (categorized, reorderable, search, QR)     |
|    Tab 2: DrumsPage (drum machine + tempo trainer + looper)     |
|    Tab 3: JamTracks (nested Navigator, setlists, audio player)  |
|    Tab 4: Settings (device, BLE, tuner, MIDI controllers)       |
+================================================================+
|                     STATE MANAGEMENT LAYER                      |
|  Pattern: SINGLETONS + ChangeNotifier + setState()              |
|           (NO Provider/Bloc/Riverpod/GetX)                      |
|  NuxDeviceControl, SetlistPlayerState, MidiControllerManager,   |
|  TrackData, PresetsStorage, SharedPrefs, CloudManager           |
+================================================================+
|                     DEVICE / DOMAIN LAYER                       |
|  NuxDevice (abstract) → 8 concrete devices                     |
|  Each has: Preset subclass, Communication subclass,             |
|            Effect Processor definitions, NuxFXID type           |
+================================================================+
|                    COMMUNICATION LAYER                          |
|  BLEMidiHandler → BLEController (9 implementations!)           |
|  Protocol: BLE MIDI (CC, PC, SysEx)                            |
|  Service: 03B80E5A-EDE8-4B33-A751-6CE34EC4C700                |
|  Char:    7772E5DB-3868-4112-A1A9-F2669D106BF3                |
+================================================================+
|                     PERSISTENCE LAYER                           |
|  JSON files: presets.json, prefs.json, tracks.json,             |
|              setlists.json, midicontrollers.json                |
|  Cloud: PocketBase (mightier-amp.pockethost.io) — WIP          |
+================================================================+
```

### Supported NUX Devices (8 total)

| Device | Class | Extends | Slots | Reorderable | Special |
|--------|-------|---------|-------|-------------|---------|
| Mighty Space | `NuxMightySpace` | NuxMightyPlugPro | 9 | Yes | Tuner, Looper, Speaker EQ |
| Mighty Plug Pro | `NuxMightyPlugPro` | NuxReorderableDevice | 9 | Yes | USB settings, Mic |
| Mighty Plug Air | `NuxMightyPlugAir` | NuxDevice | 7 | No | BT EQ presets |
| Mighty 8BT | `NuxMighty8BT` | NuxDevice | 5 | No | — |
| Mighty 8BT Mk2 | `NuxMighty8BTMk2` | NuxDevice | 7 | No | — |
| Mighty 20/40BT | `NuxMighty2040BT` | NuxDevice | 5 | No | — |
| Mighty Lite | `NuxMightyLite` | NuxDevice | 4 | No | — |
| Mighty Lite Mk2 | `NuxMightyLiteMk2` | NuxDevice | 7 | No | — |

### File Count
- `lib/` contains 87+ Dart files across UI/, bluetooth/, midi/, audio/, modules/, platform/, utilities/
- 6 locally forked plugins in `plugins/`

---

## 3. State Management

**No framework** — hand-rolled singletons + ChangeNotifier + setState + Streams.

| Singleton | Pattern | Responsibility |
|-----------|---------|---------------|
| `NuxDeviceControl` | ChangeNotifier | Central hub: device selection, BLE data routing, parameter sending, preset naming, master volume, undo stack |
| `BLEMidiHandler` | Singleton | BLE permissions, scanning, connection, raw data I/O |
| `SetlistPlayerState` | ChangeNotifier | Audio playback state machine, track sequencing, position |
| `MidiControllerManager` | ChangeNotifier | External MIDI/HID controllers, hotkey dispatch |
| `TrackData` | Singleton | Jam tracks & setlists CRUD, file persistence |
| `PresetsStorage` | ChangeNotifier | Preset CRUD, categories, import/export, UUID tracking |
| `SharedPrefs` | Singleton | App preferences (custom JSON, not SharedPreferences plugin) |
| `CloudManager` | ChangeNotifier | PocketBase auth, preset cloud sync |
| `TempoTrainer` | Singleton | Tempo trainer config and timer |

---

## 4. Navigation Structure

**Imperative** — `Navigator.push(MaterialPageRoute(...))`. No named routes, no router package.

### Layout Modes
- **`LayoutMode.navBar`** (height > 650 OR width < 500): Bottom nav + app bar
- **`LayoutMode.drawer`** (width >= 500 AND height <= 650): Collapsible sidebar (56px/230px), no bottom nav

### Complete Screen Map

```
MainTabs
  ├── [Tab 0] PresetEditor
  │     └── SavePresetDialog, QR scan/import/share
  ├── [Tab 1] PresetList
  │     └── SavePreset, ChangeCategory, QRExport, AlertDialogs
  ├── [Tab 2] DrumsPage → DrumEditor
  │     └── DrumStyleBottomSheet, DrumEQBottomSheet, TempoTrainerSheet, LooperControl
  ├── [Tab 3] JamTracks (nested Navigator)
  │     ├── "/" → Setlists + Tracks tabs
  │     └── "/setlist" → SetlistPage
  ├── [Tab 4] Settings
  │     ├── TunerPage
  │     ├── MidiControllers → HotkeysMainPage → HotkeysSetup
  │     ├── AdvancedSettings → Calibration
  │     ├── DebugConsolePage (dev mode)
  │     ├── DeveloperPage (dev mode)
  │     └── Device-specific: PlugProSettings, PlugAirSettings, LiteMk2Settings
  │           ├── USB Settings, EQ Settings
  │           ├── Speaker EQ (Space only)
  │           └── Mic Settings (Pro only)
  └── ToneShare (cloud, WIP)
        ├── CloudAuthentication (login/signup)
        └── ToneShareHome (browse/sync)
```

---

## 5. Screen Inventory

### PresetEditor (Tab 0)
Primary editing screen. Shows undo/redo, before/after compare, save buttons, channel selector (colored buttons), effect chain bar (reorderable horizontal icons), effect model dropdown, enable/disable switch, and parameter controls (ThickSliders for continuous, ModeControl for switches, tap-tempo for delays). When jam track automation is active, UI is blurred with "Bypass" overlay.

### PresetList (Tab 1)
Saved presets browser. Expandable category sections with drag-and-drop reordering. Context menu: delete, rename, duplicate, change channel/category, export (.nuxpreset JSON), export QR. Search by name. Import .nuxpreset files.

### DrumsPage (Tab 2)
Drum machine with 3 modes: Regular (style/volume/tempo + bass/mid/treble EQ), Trainer (progressive BPM changes), Looper (record/play/overdub/undo transport). ScrollPicker for drum style selection, tap tempo buttons (-5, -1, Tap, +1, +5).

### JamTracks (Tab 3)
Audio player with setlist management. Own nested Navigator. Supports local files, Apple Music library, YouTube, and online backing track sources. Automation events trigger preset changes during playback. A-B repeat, speed/pitch control, waveform visualization.

### Settings (Tab 4)
Device model/version selector, keep-screen-on, delay time unit. BLE scanning section (scan/stop/disconnect, device list). Links to Tuner, MIDI Controllers, device-specific settings. 7x tap on version for dev mode.

### TunerPage
Chromatic/guitar/bass tuner. 21-segment colored pitch indicator (red/yellow/green), note display, mode and reference pitch dropdowns, mute button.

---

## 6. BLE Protocol & Device Communication

### BLE Connection
- Service UUID: `03B80E5A-EDE8-4B33-A751-6CE34EC4C700`
- Characteristic UUID: `7772E5DB-3868-4112-A1A9-F2669D106BF3`
- CCCD Descriptor: `00002902-0000-1000-8000-00805F9B34FB`
- Write type: `WRITE_TYPE_NO_RESPONSE`
- Uses standard BLE MIDI packet format with timestamps

### Message Types
- **MIDI CC** (`0xB0`): Parameter changes (element_id, value)
- **Program Change** (`0xC0`): Preset selection
- **SysEx** (`0xF0 ... 0xF7`): Complex operations
- **NUX SysEx prefix**: `0xF0 0x43 0x58` (manufacturer bytes — uses Yamaha's ID)

### Connection Flow
1. Scan for BLE devices advertising MIDI service UUID
2. Filter by known device names (e.g., "MIGHTY SPACE", "NUX NGA-30W")
3. Connect via GATT
4. Discover MIDI characteristic
5. Enable notifications (subscribe)
6. Send connection handshake SysEx
7. Read device presets and state

### Reverse Engineering Origin
No official NUX SDK exists. Protocol was reverse-engineered by extracting the official NUX app's React Native JS bundle from the APK (`assets/index.android.bundle`) and deobfuscating with `react-native-decompiler`.

---

## 7. Amp Models (29 Stock)

All amps use AMP_Para1-6 (preset offsets 27-32, MIDI CC 23-28). Parameter values 0-100.

| # | nuxIndex | Name | Category | Default Cab | Param6 |
|---|----------|------|----------|-------------|--------|
| 1 | 1 | Jazz Clean | Guitar | JZ120 (1) | Bright switch |
| 2 | 2 | Deluxe Rvb | Guitar | DR112 (2) | — |
| 3 | 3 | Bass Mate | Bass | BS410 (17) | Presence |
| 4 | 4 | Tweedy | Guitar | DR112 (2) | Tone only |
| 5 | 5 | Twin Reverb | Guitar | TR212 (3) | Bright switch |
| 6 | 6 | Hiwire | Guitar | HIWIRE412 (4) | Presence |
| 7 | 7 | Cali Crunch | Guitar | CALI112 (5) | Presence |
| 8 | 8 | Class A15 | Guitar | A112 (6) | Cut |
| 9 | 9 | Class A30 | Guitar | A212 (18) | Cut |
| 10 | 10 | Plexi 100 | Guitar | GB412 (7) | Presence |
| 11 | 11 | Plexi 45 | Guitar | GB412 (7) | Presence |
| 12 | 12 | Brit 800 | Guitar | M1960AV (9) | Presence |
| 13 | 13 | 1987x50 | Guitar | M1960TV (10) | Presence |
| 14 | 14 | Slo 100 | Guitar | SLO412 (11) | Presence |
| 15 | 15 | Fireman HBE | Guitar | FIREMAN412 (12) | Presence |
| 16 | 16 | Dual Rect | Guitar | RECT412 (13) | Presence |
| 17 | 17 | DIE VH4 | Guitar | DIE412 (14) | Presence |
| 18 | 18 | Vibro King | Guitar | VIBROKING310 (24) | Bright switch |
| 19 | 19 | Budda | Guitar | BUDDA112 (21) | Cut |
| 20 | 20 | Mr. Z38 | Guitar | Z212 (22) | Cut |
| 21 | 21 | Super Rvb | Guitar | SUPERVERB410 (23) | Bright switch |
| 22 | 22 | Brit Blues | Guitar | GB412 (7) | Presence |
| 23 | 23 | Match D30 | Guitar | MATCH212 (15) | Cut (no Mid) |
| 24 | 24 | Brit 2000 | Guitar | M1960AV (9) | Presence |
| 25 | 25 | Uber HiGain | Guitar | UBER412 (16) | Presence |
| 26 | 26 | AGL | Bass | AGLDB810 (25) | MidFreq |
| 27 | 27 | MLD | Bass | MKB410 (31) | MidFreq |
| 28 | 28 | Optima Air | Acoustic | GJ15 (33) | — |
| 29 | 29 | Stageman | Acoustic | MD45 (34) | — |

---

## 8. Effects Catalog

### Drive / EFX (14 types)

| nuxIndex | Name | Params |
|----------|------|--------|
| 1 | Distortion+ | Output, Sensitivity |
| 2 | RC Boost | Volume, Gain, Bass, Treble |
| 3 | AC Boost | Volume, Gain, Bass, Treble |
| 4 | Dist One | Level, Drive, Tone |
| 5 | T Screamer | Level, Drive, Tone |
| 6 | Blues Drive | Level, Gain, Tone |
| 7 | Morning Drive | Volume, Drive, Tone |
| 8 | Eat Dist | Volume, Distortion, Filter |
| 9 | Red Dirt | Level, Drive, Tone |
| 10 | Crunch | Volume, Gain, Tone |
| 11 | Muff Fuzz | Volume, Sustain, Tone |
| 12 | Katana | Volume, Boost (switch) |
| 13 | ST Singer | Volume, Gain, Filter |
| 14 | Touch Wah | Type, Wow, Sense, Level, Up/Down |

### Compressor (3 types)

| nuxIndex | Name | Params |
|----------|------|--------|
| 1 | Rose Comp | Level, Sustain |
| 2 | K Comp | Level, Sustain, Clipping |
| 3 | Studio Comp | Gain, Threshold, Ratio, Release |

### Modulation (14 types)

| nuxIndex | Name | Params |
|----------|------|--------|
| 1 | CE-1 | Rate, Depth, Intensity |
| 2 | CE-2 | Rate, Depth |
| 3 | ST Chorus | Rate, Width, Intensity |
| 4 | Vibrato | Rate, Depth |
| 5 | Detune | Shift-L, Shift-R, Mix |
| 6 | Flanger | Rate, Width, Level, Feedback |
| 7 | Phase 90 | Speed |
| 8 | Phase 100 | Speed, Intensity |
| 9 | S.C.F. | Speed, Width, Intensity, Mode |
| 10 | U-Vibe | Speed, Volume, Intensity, Mode |
| 11 | Tremolo | Rate, Depth |
| 12 | Rotary | Speed, Balance |
| 13 | SCH-1 | Rate, Depth, Tone |
| 14 | Mono Octave | Sub, Dry, Up |

### Delay (6 types)

| nuxIndex | Name | Params |
|----------|------|--------|
| 1 | Analog | Intensity, Rate (tempo), Echo |
| 2 | Digital Delay | E.Level, Time (tempo), Feedback |
| 3 | Modulation | Level, Time (tempo), Repeat, Mod |
| 4 | Tape Echo | Level, Time (tempo), Repeat |
| 5 | Pan Delay | Level, Time (tempo), Repeat |
| 6 | Phi Delay | Time (tempo), Repeat, Mix |

### Reverb (6 types)

| nuxIndex | Name | Params |
|----------|------|--------|
| 1 | Room | Level, Decay, Tone |
| 2 | Hall | Level, Decay, Pre Delay, Liveliness |
| 3 | Plate | Level, Decay |
| 4 | Spring | Level, Decay |
| 5 | Shimmer | Mix, Decay, Shimmer |
| 6 | Damp | Mix, Depth |

### Noise Gate — 1 type: Sensitivity + Decay

### EQ — 3 types: 6-Band, 10-Band, High/Low Cut (NAM only)

---

## 9. Signal Chain Architecture

### Stock Firmware (Plug Pro / Mighty Space): 9 Reorderable Slots

| keyName | shortName | Color | Icon |
|---------|-----------|-------|------|
| comp | COMP | lime | compressor |
| efx | EFX | orange | pedal |
| amp | AMP | red | amp |
| eq | EQ | grey | sliders |
| gate | GATE | green | gate |
| mod | MOD | deep purple | waves |
| delay | DLY | cyan | blur_linear |
| reverb | RVB | purple | blur_on |
| cabinet | IR | light blue | cabinet |

**Default order:** Gate, Comp, Mod, EFX, Amp, Cab, EQ, Reverb, Delay

Any slot can be moved to any position. Order stored in preset bytes 89-97 (LINK1-9).

### NAM Firmware: 11 Slots
Adds FX A and FX B slots, replaces Amp with NAM model slot:
gate, comp, **fxa**, **fxb**, drive, **nam**, cab, eq, mod, delay, reverb

---

## 10. Preset Byte Format

**Total: 125 bytes** (`qrDataLength = 113` data + 2 QR header bytes)

### Effect Type Header (bytes 0-10)
Each stores: `nuxIndex | (enabled ? 0x00 : 0x40)` — bit 6 = BYPASSED

| Offset | Slot |
|--------|------|
| 0 | WAH |
| 1 | CMP |
| 2 | EFX |
| 3 | AMP |
| 4 | EQ |
| 5 | NG |
| 6 | MOD |
| 7 | DLY |
| 8 | RVB |
| 9 | CAB |
| 10 | SR |

### Parameter Data (bytes 11-83)

| Offset | Slot | Param count byte | Param range |
|--------|------|------------------|-------------|
| 11-13 | WAH | 11 | 12-13 |
| 14-18 | CMP | 14 | 15-18 |
| 19-25 | EFX | 19 | 20-25 |
| 26-34 | AMP | 26 | 27-34 |
| 35-47 | EQ | 35 | 36-47 |
| 48-52 | NG | 48 | 49-52 |
| 53-59 | MOD | 53 | 54-59 |
| 60-68 | DLY | 60 | 61-68 |
| 69-73 | RVB | 69 | 70-73 |
| 74-80 | CAB | 74 | 75-80 |
| 81-83 | SR | 81 | 82-83 |

### Metadata (bytes 84-124)

| Offset | Field |
|--------|-------|
| 84 | MASTER volume |
| 85 | delay_time_flag |
| 86-87 | BPM (high, low) |
| 88 | BITCTRL |
| 89-97 | LINK1-LINK9 (effect chain order) |
| 98-99 | LINK10-11 (NAM extra FX slots) |
| 100-115 | Preset name (16 chars) |
| 116-118 | SW select 1-3 |
| 119-120 | PD select 1-2 |
| 121 | Version |
| 122-124 | Scene 1-3 |

---

## 11. MIDI CC Map

| CC# | Parameter | CC# | Parameter |
|-----|-----------|-----|-----------|
| 0 | Head_iWAH | 53-60 | DLY_Para1-8 |
| 1 | Head_iCMP | 61-64 | RVB_Para1-4 |
| 2 | Head_iEFX | 65-70 | CAB_Para1-6 |
| 3 | Head_iAMP | 71 | TUNER_Number |
| 4 | Head_iEQ | 72 | TUNER_Cent |
| 5 | Head_iNG | 73 | MASTER |
| 6 | Head_iMOD | 74 | MSELECT |
| 7 | Head_iDLY | 75 | PEDAL |
| 8 | Head_iRVB | 76 | SCENE |
| 9 | Head_iCAB | 77-79 | DRUM enable/type/level |
| 10 | Head_iSR | 80-81 | LOOP level/state |
| 11 | TUNER_State | 82-83 | AUX EQ enable, Preset range |
| 12 | TUNER_Note | 84-85 | Mic volume/mute |
| 13-16 | CMP_Para1-4 | 86-89 | USB routing |
| 17-22 | EFX_Para1-6 | 90-91 | AUX mute/phase |
| 23-30 | AMP_Para1-8 | 92-103 | AUX EQ bands 1-12 |
| 31-42 | EQ_Para1-12 | 104-106 | Drum bass/mid/treble |
| 43-46 | NG_Para1-4 | 107 | Loop AR/NR |
| 47-52 | MOD_Para1-6 | 108-123 | NR + Speaker EQ |

---

## 12. Cabinets / IRs

**34 stock + user IR slots.** All have 3 params: Level (dB), Low Cut (freq), High Cut (freq).

- **Electric (1-24):** JZ120, DR112, TR212, HIWIRE412, CALI112, A112, GB412, M1960AX, M1960AV, M1960TV, SLO412, FIREMAN412, RECT412, DIE412, MATCH212, UBER412, BS410, A212, M1960AHW, M1936, BUDDA112, Z212, SUPERVERB410, VIBROKING310
- **Bass (25-31):** AGL_DB810, AMP_SV212, AMP_SV410, AMP_SV810, BASSGUY410, EDEN410, MKB410
- **Acoustic (32-34):** G-HBIRD, G-J15, M-D45

---

## 13. NAM Firmware Extensions

### NAM Tone Controls (6 params)
| Param | Range | Neutral | Storage |
|-------|-------|---------|---------|
| Gain | 0-96 | 48 | Preset offset 27 |
| Bass | -12 to +12 | 0 | Stored as 0-24, neutral=12 |
| Middle | -12 to +12 | 0 | Stored as 0-24, neutral=12 |
| Treble | -12 to +12 | 0 | Stored as 0-24, neutral=12 |
| Level | 0-100 | 100 | Preset offset 31 |
| Master | 0-96 | 48 | Preset offset 32 |

### FX A / FX B (7 effect types each)

| nuxIndex | Name | Params |
|----------|------|--------|
| 1 | Pitch | Pitch (-12 to +12 semitones), Mix |
| 2 | Auto Wah | Sensitivity, Resonance, Mix |
| 3 | Chorus | Rate, Depth, Mix |
| 4 | Flanger | Rate, Depth, Feedback, Mix |
| 5 | Phaser | Rate, Depth, Feedback, Mix |
| 6 | Tremolo | Rate, Depth, Mix |
| 7 | Vibrato | Rate, Depth, Mix |

Transmitted via custom 32-byte "NF" SysEx message (16 bytes per slot).

### mighty-nam Custom SysEx Protocols

| Prefix | Name | Purpose |
|--------|------|---------|
| `NL` (0x4E 0x4C) | NAM Link | Chunked model transfer (8,192-byte slot) |
| `NG` (0x4E 0x47) | NAM Tone | 6 tone params (gain/bass/mid/treble/mix/output) |
| `NF` (0x4E 0x46) | NAM FX | FX A/B control (32 bytes) |
| `NS` (0x4E 0x53) | NAM Preset | Save/recall/read colored presets |
| `NA` (0x4E 0x41) | NAM Listening | Arm/disarm audio output |
| `NU` (0x4E 0x55) | NAM Tuner | Chromatic tuner from input signal |
| `NO` (0x4E 0x4F) | NAM Loop | Record/play/stop/undo looper |
| `NB` (0x4E 0x42) | NAM Buffer | Set output buffer size (8/16/32 samples) |
| `NP` (0x4E 0x50) | NAM Page | Status query by page number |

### Firmware Version Feature Matrix (selected)
- NAMLNK13+: Two FX blocks, paged replies
- NAMLNK14+: High/Low Cut EQ, BLE capture transfers
- NAMLNK15+: Compact tuner
- NAMLNK18+: Global persistent buffer
- NAMLNK20+: Active chain with add/remove/change
- NAMLNK21+: NAM tone/mix/gain
- NAMLNK25+: Looper (basic transport)
- NAMLNK26+: Full looper with merged overdubs, 30/60 second modes
- NAMLNK29: Independent overdub lanes, undo/redo

### Preset Format (mighty-nam specific)
- 7 color-coded slots (Green, Orange, Red, Blue, Cyan, Pink, Lilac)
- Each record: 8,192 bytes, little-endian
- Structure: magic `0x3142504E`, schema version, slot index, generation counter, CRC32, flags, buffer size, SHA-256 of model, preset name (64 bytes UTF-8), effect chain snapshot (128 bytes), model header+weights (7516 bytes for A2 Lite: 1871 floats), CRC32, commit marker `0x454E4F44`
- Flash storage: `0x30384000..0x303A0000`, dual-copy redundancy

---

## 14. Widget Catalog

### Parameter Controls
| Widget | Purpose |
|--------|---------|
| `ThickSlider` | Primary horizontal slider. Precision scaling (drag vertically to reduce sensitivity 0.5x/0.25x/0.125x/0.0625x), emission throttling, snap-to-center, double-tap for numeric entry |
| `VerticalThickSlider` | Same features, vertical (for EQ bands) |
| `ThickRangeSlider` | Dual-handle range (tempo trainer) |
| `ModeControl` | Discrete toggle button group (amp channel, effect type) |
| `ScrollPicker` | ListWheelScrollView "slot machine" picker |
| `NumberPicker` | iOS-style wheel for integer selection |

### Effect Chain
| Widget | Purpose |
|--------|---------|
| `EffectChainBar` | Horizontal reorderable effect slot row |
| `EffectChainButton` | Single slot icon (color-coded, selected=lifted, vertical swipe=bypass) |
| `EffectSelector` | Chain bar + model dropdown + enable switch + prev/next + EffectEditor |
| `SlidersEditor` | ThickSliders for continuous params, ModeControls for switches |
| `EqualizerEditor` | VerticalThickSliders for EQ bands |

### Navigation & Layout
| Widget | Purpose |
|--------|---------|
| `MAAppBar` | Preset name, battery (rotated icon + %), tuner button, BLE status (blinks during scan) |
| `BottomBar` | 5-tab bottom nav (selected=white 40px, unselected=grey 30px) |
| `AppDrawer` | Collapsible sidebar (56px/230px), horizontal swipe |
| `BottomDrawer` | Pull-up volume slider (0-60px animated) |

---

## 15. Theming

**Dark mode only** — no light mode support.

| Role | Color |
|------|-------|
| Scaffold | `Colors.grey[900]` (#212121) |
| AppBar / surfaces | `Colors.grey[800]` (#424242) |
| Primary (buttons) | `Colors.blue` (#2196F3) |
| On primary | `Colors.white` |
| Hint / unselected | `Colors.blue[300]` |
| Disabled | `Colors.grey[700]` |
| Error | `Colors.red` |
| Dialog bg | `Colors.grey[800]` |
| Popup bg | `Colors.grey[700]` |

Typography: Default Material, no custom text fonts. Custom icon font: `MightierIcons` (13 glyphs: amp, cabinet, gate, pedal, sliders, compressor, sinewave, repeat, tuner, drum, etc.)

---

## 16. Assets

| Category | Files |
|----------|-------|
| Images | 4 USB routing diagrams (`route_normal.png`, `route_reamp.png`, `route_dryout.png`, `route_normal_mp2.png`) |
| Audio | `calibration.wav` (BLE latency calibration click) |
| Icons | `icon_big.png`, `icon_adaptive.png` |
| Custom font | MightierIcons (13 code points) |

---

## 17. Native Plugins

### Plugin Catalog (8 total)

| Plugin | Purpose | Platforms | Native API |
|--------|---------|-----------|------------|
| `mighty_ble` | Custom NUX BLE | Android (Java), iOS (stub) | `android.bluetooth.le.*` |
| `flutter_blue_plus` v1.4.0 (forked) | Primary BLE | Android (Java), iOS (ObjC) | BLE GATT, CoreBluetooth, Protobuf |
| `flutter_midi_command` v0.3.7 (forked) | USB/Native MIDI | Android, iOS, macOS, Linux | CoreMIDI, ALSA, Android MIDI |
| `audio_picker` | Music library picker | Android (Kotlin), iOS (Swift) | MPMediaPicker, UIDocumentPicker |
| `audio_waveform` | Waveform extraction | Android (Java), iOS (Swift) | AVAudioFile, MediaCodec |
| `file_picker` | .nuxpreset files | Android (Kotlin), iOS (Swift) | UIDocumentPicker, SAF |
| `qr_utils` v0.1.5 (forked) | QR scan/generate | Android (Java), iOS (Swift) | Camera |
| `drag_and_drop_list` | Reorderable list | Pure Dart | — |

### BLE Strategy
- **Android**: Custom `mighty_ble` plugin (direct GATT)
- **iOS**: Forked `flutter_blue_plus` (CoreBluetooth via ObjC)
- **iOS `mighty_ble` is a stub** — returns platform version only

### mighty-nam Native Plugin (`nam_device`)
- CoreMIDI for USB communication
- Keychain storage for credentials
- WebKit-based TONE3000 browser (macOS)
- Device detection by name filtering ("MIGHTYPLUGPRO", "NUX NMP-03")

---

## 18. Platform Permissions & Build Config

### iOS
- Bluetooth Always + Peripheral usage descriptions
- Apple Music, Camera, Photo Library permissions
- Background modes: **audio**, **bluetooth-central**
- File sharing enabled, documents-in-place
- Custom UTI: `com.tuntori.nuxpreset`
- Deployment target: **iOS 12.0**
- Microphone disabled via preprocessor macro

### Android
- `bluetooth_le` (required feature)
- `BLUETOOTH_SCAN`, `READ_EXTERNAL_STORAGE`, `READ_MEDIA_AUDIO`, `FINE_LOCATION` (≤30), `WAKE_LOCK`, `INTERNET`
- Package: `com.tuntori.mightieramp`
- compileSdk/targetSdk: 34, multiDex, minify+shrink
- Architectures: armeabi-v7a, x86_64, arm64-v8a

### Desktop
- Linux: GTK runner scaffolded
- Windows: CMake runner scaffolded
- macOS: Not in mightier_amp, but plugins support it
- Web: Basic with Firebase init

---

## 19. Persistence & Cloud

### Local Storage (all JSON files)
| File | Content |
|------|---------|
| `presets.json` | Categorized preset definitions with UUIDs |
| `prefs.json` | App preferences (custom key-value, not SharedPreferences) |
| `tracks.json` | Jam track list with automation events |
| `setlists.json` | Setlist definitions |
| `midicontrollers.json` | Controller hotkey assignments |

### Cloud (PocketBase — WIP)
- Backend: `mightier-amp.pockethost.io`
- Collections: users, presets, categories
- ToneShare UI exists but feature is work-in-progress
- `syncPresets()` method exists but listener registration is commented out

---

## 20. mighty-nam UI Comparison

| Aspect | Mightier Amp | mighty-nam |
|--------|-------------|------------|
| Structure | 87+ files | ~2300 lines in one `nam_app.dart` |
| State mgmt | Singletons + ChangeNotifier | All in `NamHome` StatefulWidget |
| Navigation | Imperative push, TabController | NavigationRail (desktop) / NavigationBar (mobile) |
| Theme | Dark grey (#212121) + blue | Near-black (#050505) + mint (#8ebcef) |
| Tabs | 5: Editor, Presets, Drums, JamTracks, Settings | 4: Signal Chain, Captures, Plug, Settings |
| Effect chain | Icon-only horizontal buttons | Colored block strip with labels |
| Cloud | PocketBase ToneShare (WIP) | TONE3000 integration (browse/download captures) |
| Connectivity | BLE only | USB (CoreMIDI) primary, BLE secondary |
| Platform | iOS, Android, Linux, Windows, Web | macOS, iOS (web controller) |

### mighty-nam Unique Features
- TONE3000 capture browser with master/detail layout (responsive at 820px breakpoint)
- Compact mode (NAMLNK20+): dynamic block add/remove instead of fixed slots
- Cabinet auto-bypass when capture includes cab
- USB device polling (3-second timer)
- Model transfer progress bar
- Looper/tuner from AppBar action buttons

---

## 21. External Research & Community Intel

### Protocol Origin
NUX provides no SDK. Protocol reverse-engineered from the official NUX React Native app by extracting and deobfuscating `assets/index.android.bundle`.

### Hardware Specs
| Device | CPU | RAM |
|--------|-----|-----|
| Mighty Space | Cortex-M7 @ 1000MHz + Cortex-M4 | 2MB SRAM |
| Mighty Lite MK2 | Cortex-M7 @ 600MHz (MIMXRT1061DVL6B) | 1MB SRAM |

### NAM on Embedded (related projects)
- **NeuralPi**: RPi 4b + HiFiBerry DAC, RTNeural inference, LSTM size 20
- **Seed**: Daisy Seed Cortex-M7, runs NAM + reverb + delay + tremolo + looper
- **NAM LV2**: Linux LV2 plugin, NeuralAudio engine, MOD Desktop compatible

### Licensing Warning
**flutter_blue_plus requires a commercial license** for for-profit use. Free only for personal/nonprofit/educational.

### Community Resources
- TONE3000 (formerly ToneHunt): 100K+ NAM captures
- NAM docs: https://neural-amp-modeler.readthedocs.io/
- Facebook groups: Mighty Plug/Air, Mighty Plug Pro/Space
- TutoJam YouTube (Diego Zuccotti)

### Known Issues
- NUX firmware updates break app connectivity (community #1 pain point)
- Device whitelisting by BLE name causes new hardware revisions to fail silently
- Android BLE scan rate limited: 5 scans per 30 seconds
- A2 Lite only (not full A2) on Mighty Plug Pro hardware
- `0x43` in SysEx = Yamaha's registered MIDI manufacturer ID

---

## 22. Key Findings for Redesign

### Architecture Recommendations
1. **Drop multi-device support** — focus on Mighty Space only (with NAM firmware). Eliminates 7 device classes, 4 communication subclasses, and dozens of effect definition files.
2. **Use proper state management** — the current singleton + ChangeNotifier + setState pattern doesn't scale. Consider Riverpod or Bloc.
3. **Use a router** — GoRouter or auto_route instead of imperative Navigator.push.
4. **Evaluate flutter_blue_plus licensing** — commercial license required. Consider `reactive_ble` or a custom CoreBluetooth/Android BLE implementation.
5. **Merge stock + NAM protocols** — the app needs to handle both stock NUX MIDI CC and mighty-nam custom SysEx in a unified communication layer.

### Must-Have Protocol Knowledge
- All 125+ MIDI CC mappings (documented above)
- 125-byte preset format (documented above)
- mighty-nam SysEx extensions: NL, NG, NF, NS, NA, NU, NO, NB, NP
- Firmware version gating (NAMLNK12-29 feature matrix)
- NAM model transfer protocol (chunked 8,192-byte slots)

### UX Improvements Over Current Apps
- Neither app has onboarding — add first-run setup (connect device, install firmware, load first capture)
- Current effect chain is functional but not visually appealing — mighty-nam's colored blocks are better
- No visual feedback for parameter changes (no amp/pedal graphics)
- Preset organization is basic — needs better browsing, tagging, favorites
- TONE3000 integration should be first-class, not hidden in a sub-screen
- Looper and tuner UIs are minimal — room for significant improvement
- No A/B comparison between captures/presets

### Key Source Files Reference

**Mightier Amp (`~/Guitar/.research/mightier_amp/`):**
- `lib/bluetooth/devices/NuxMightySpace.dart` — Space device config
- `lib/bluetooth/devices/NuxMightyPlugPro.dart` — Plug Pro (Space extends this)
- `lib/bluetooth/devices/communication/plugProCommunication.dart` — protocol handler
- `lib/bluetooth/devices/NuxConstants.dart` — MIDI CC values, SysEx IDs, preset indices
- `lib/bluetooth/devices/effects/plug_pro/Amps.dart` — 29 amp models
- `lib/bluetooth/devices/presets/PlugProPreset.dart` — preset byte format
- `lib/bluetooth/NuxDeviceControl.dart` — central controller
- `lib/UI/mainTabs.dart` — root navigation
- `lib/UI/pages/presetEditor.dart` — main editing screen

**mighty-nam (`~/Guitar/.research/mighty-nam/`):**
- `app/lib/nam/nam_app.dart` — entire app (~2300 lines)
- `app/lib/nam/stock/rig.dart` — HybridRig 11-slot chain model
- `app/lib/nam/stock/catalog.dart` — vendored stock effect definitions
- `app/lib/nam/stock/extra_fx.dart` — FX A/B custom effects
- `app/lib/nam/stock/control_plan.dart` — rig → MIDI CC mapping
- `app/lib/nam/stock/nam_tone.dart` — NAM tone parameters
- `app/packages/nam_link/` — pure Dart protocol library
- `app/plugins/nam_device/` — CoreMIDI native plugin
- `spec/` — formal protocol specifications (JSON schemas)
