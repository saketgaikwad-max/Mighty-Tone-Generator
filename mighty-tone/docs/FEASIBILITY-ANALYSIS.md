# Mighty Tone — Feature Feasibility Analysis

**Generated:** 2026-11-09
**Context:** Solo Flutter developer building controller app for NUX Mighty Space with SPCNAM01 (NAM) firmware
**Firmware base:** NAMLNK29 feature set, 7 NAM capture slots, 11-slot signal chain
**Reference codebases:** Mightier Amp (87+ files, full protocol), mighty-nam (clean NAM implementation)

---

## Summary Table

| # | Feature | Feasibility | Effort | Risk |
|---|---------|-------------|--------|------|
| **Main Amp Screen** | | | | |
| 1 | Reorderable NAM signal chain | Medium | 5-7d | HIGH — see critical note |
| 2 | Output volume clipping meter | Research Needed | 2-3d+ | Firmware may not expose data |
| 3 | CPU usage meter | Research Needed | 2-3d+ | Firmware does not expose this |
| 4 | Stereo chain splitting in UI | Medium | 2-3d | Visual only; mono path is fixed |
| 5 | Parametric EQ block | Hard | 4-6d | Firmware has graphic EQ only |
| 6 | Patch color selector / bank view | Easy | 2-3d | Low |
| 7 | Undo/redo for params | Easy | 2-3d | Low |
| 8 | Share patch via QR code | Medium | 2-3d | NAM weights too large for QR |
| 9 | Single patch vs whole bank mode | Easy | 1-2d | Low |
| 10 | Power on/off per effect block | Easy | 1d | Low |
| 11 | Help icons per section | Easy | 1-2d | Low |
| 12 | Suggest optimal chain order | Easy | 1-2d | Low |
| **Patch Library** | | | | |
| 13 | Categorized patch list | Medium | 3-4d | Low |
| 14 | Patch detail view | Medium | 2-3d | Low |
| 15 | Import/export patches | Medium | 3-4d | NAM format portability |
| 16 | QR scan to load patches | Hard | 3-4d | NAM preset exceeds QR capacity |
| **Stored NAM Effects** | | | | |
| 17 | Browse stored NAM models | Medium | 3-4d | Low |
| 18 | Storage info display | Easy | 1-2d | Low |
| 19 | TONE3000 integration | Hard | 7-10d | Undocumented API |
| 20 | Delete/offload effects | Medium | 3-4d | Read-back protocol needed |
| 21 | Download NAM captures | Hard | 5-7d | Transfer protocol complexity |
| **Drum & Loop** | | | | |
| 22 | Combined drum + looper UI | Medium | 4-5d | Low |
| 23 | Simple metronome mode | Easy | 1d | Low |
| 24 | Drum style/kit selection | Easy | 1-2d | Low |
| 25 | Tempo controls with tap tempo | Easy | 1-2d | Low |
| 26 | Looper transport | Medium | 3-4d | BLE latency for transport |
| 27 | Smart Drummer features | Very Hard | 10-15d+ | No firmware support |
| 28 | Drum MIDI kit captures | Research Needed | ?d | Not a firmware concept |
| **Settings & System** | | | | |
| 29 | Firmware detection | Easy | 0.5d | Low |
| 30 | Stock firmware warning | Easy | 0.5d | Low |
| 31 | Responsive mobile + MacBook | Medium | 5-7d | Layout complexity |
| 32 | Firmware flashing via app | Very Hard | 10-15d | Bricking risk |
| 33 | BLE connection management | Medium | 4-5d | Platform-specific BLE issues |
| 34 | Tuner integration | Medium | 3-4d | Low |
| **AI Tone Generator** | | | | |
| 35 | Gemini conversational tone gen | Hard | 7-10d | Prompt eng + API cost |
| 36 | Profile section (instruments) | Easy | 2-3d | Low |
| 37 | Dynamic NAM tone awareness | Medium | 2-3d | Low |
| 38 | TONE3000 search in AI chat | Hard | 5-7d | Depends on #19 |
| 39 | Saved tones to patch library | Easy | 1-2d | Low |

**Total estimated effort: 110-160 developer-days (5-8 months solo)**

---

## Critical Misconception Alert

### Feature #1: "All effects from NAM captures, no stock"

**This is not how the firmware works.** NAM captures replace the **amp model only** (one slot in the chain). All other effects in the signal chain — compressor, drive, modulation, delay, reverb, noise gate, EQ, cabinet/IR — are **stock NUX DSP effects** running on the Cortex-M7 processor. They are not NAM captures.

The SPCNAM01 firmware signal chain is:

```
Gate → Comp → FX_A → FX_B → Drive → [NAM MODEL] → Cab/IR → EQ → Mod → Delay → Reverb
                                        ↑ only this is a NAM capture
```

FX A and FX B are special NAM-firmware-only effects (Pitch, AutoWah, Chorus, Flanger, Phaser, Tremolo, Vibrato) — but these are still built-in DSP algorithms, not NAM captures.

**Options:**
- **Accept reality:** Present the chain honestly — NAM amp model + stock NUX effects. This is what both Mightier Amp and mighty-nam do.
- **Future firmware work:** Hypothetically, NAM pedal captures could replace the Drive slot in a future firmware revision, but this is non-trivial (each NAM model needs ~7KB of weights and significant CPU time).
- **Branding approach:** Call them "NAM-enhanced effects" even though only the amp model is NAM. The stock effects are perfectly good; NUX's drive, modulation, and time-based effects are well-regarded.

**Recommendation:** Redesign the IA to show a hybrid chain. The NAM model is the star; stock effects support it. This is still a huge upgrade over the stock NUX app since the amp modeling is the most impactful part of the tone.

---

## Detailed Feature Analysis

### Main Amp Screen

#### 1. Signal Chain with Reorderable Effect Blocks
- **Feasibility:** Medium (assuming hybrid chain, not "all NAM")
- **Effort:** 5-7 days
- **Dependencies:** BLE protocol layer, preset model, effect definitions
- **What exists:** Mightier Amp has `EffectChainBar` + `EffectChainButton` with drag reordering. Preset bytes 89-97 (LINK1-9) + 98-99 (LINK10-11 for FX A/B) store order. The mighty-nam `HybridRig` class models the 11-slot NAM chain.
- **Risk:** HIGH — the "all NAM" misconception needs resolution before building this. If built as hybrid chain (NAM amp + stock effects), risk drops to LOW. The reordering protocol is well-understood.
- **Implementation:** Port `EffectChainBar` concept with mighty-nam's colored block visual style. Use the LINK byte protocol for persistence. Each slot type has fixed effect options (e.g., MOD slot can be CE-1, CE-2, ST Chorus, etc.).

#### 2. Output Volume Clipping Meter
- **Feasibility:** Research Needed
- **Effort:** 2-3 days (if firmware supports it), unknown (if firmware changes needed)
- **Dependencies:** Firmware must send output level data over BLE
- **What exists:** No existing metering protocol in either stock NUX or mighty-nam SysEx. The firmware does not currently report output levels.
- **Risk:** The Cortex-M7 could compute peak levels, but adding a new SysEx message for real-time metering over BLE has bandwidth implications (BLE MIDI is already constrained). BLE latency (~20-50ms) makes real-time metering imprecise.
- **Alternative:** A simple clipping indicator (binary: clipping / not clipping) would be more feasible than a continuous meter. Could be added as a status flag in an existing SysEx response.

#### 3. CPU Usage Meter
- **Feasibility:** Research Needed
- **Effort:** 2-3 days (if firmware supports it), unknown otherwise
- **Dependencies:** Firmware must expose CPU utilization
- **What exists:** Nothing. The firmware has no CPU reporting mechanism. The buffer size setting (NB SysEx: 8/16/32 samples) is the closest proxy — smaller buffers = more CPU demand = higher chance of audio dropouts.
- **Risk:** Real-time CPU metering over BLE is challenging due to latency. A NAM model that causes silence does so because the DSP can't keep up with the sample rate, but this is model-dependent and buffer-size-dependent.
- **Alternative:** Instead of real-time metering, provide a **static complexity estimate** per NAM model. A2 Lite models (1871 floats) all have similar CPU cost. Show a warning when buffer size is set too low (8 samples) with a particular model. The buffer size itself (8/16/32) is already a good proxy for CPU headroom.

#### 4. Stereo Chain Splitting in UI
- **Feasibility:** Medium
- **Effort:** 2-3 days
- **Dependencies:** None (purely visual)
- **What exists:** The signal chain is mono from input through the amp model. Stereo begins at certain effects (stereo chorus, pan delay, stereo reverb). The firmware does not expose the mono/stereo transition point.
- **Risk:** The mono-to-stereo split point depends on which specific effects are enabled and what type they are. Showing this accurately requires knowing each effect type's stereo behavior. Some effects (Pan Delay) are inherently stereo; others (basic reverb) may or may not be.
- **Implementation:** Show a visual divider in the chain UI where mono becomes stereo. Can be determined from the effect type definitions — each effect type is either mono or stereo, which is knowable from the Mightier Amp effect catalog.

#### 5. Parametric EQ Block with Adjustable Freq/dB/Q
- **Feasibility:** Hard
- **Effort:** 4-6 days for UI, unknown for firmware
- **Dependencies:** Firmware support for parametric EQ parameters
- **What exists:** The stock firmware has **graphic EQ** (6-band and 10-band with fixed frequency centers). The NAM firmware adds **High/Low Cut** filter (since NAMLNK14+). Neither is parametric.
- **Risk:** A true parametric EQ (adjustable center frequency, gain, and Q per band) would require firmware modifications. The current EQ parameters (CC 31-42) control fixed-band gains only.
- **Alternative:** Build the UI to control the existing graphic EQ (6-band or 10-band) with vertical sliders — this is what Mightier Amp does with `EqualizerEditor`. Add the High/Low Cut from the NAM firmware. Present this as "EQ" rather than "Parametric EQ." This drops to **Easy** (2-3 days).

#### 6. Patch Color Selector with Bank View (7 Slots)
- **Feasibility:** Easy
- **Effort:** 2-3 days
- **Dependencies:** BLE protocol layer
- **What exists:** mighty-nam defines 7 color-coded slots (Green, Orange, Red, Blue, Cyan, Pink, Lilac). The NS SysEx handles save/recall/read for these colored presets. The preset record includes a slot index.
- **Risk:** Low. The protocol is well-defined.
- **Implementation:** Grid or horizontal row of 7 colored circles/buttons. Tap to load, long-press to save. Each slot shows preset name. Bank view shows all 7 at once with current selection highlighted.

#### 7. Undo/Redo for Parameter Changes
- **Feasibility:** Easy
- **Effort:** 2-3 days
- **Dependencies:** State management layer
- **What exists:** Mightier Amp's `NuxDeviceControl` has an undo stack. The PresetEditor has undo/redo and before/after compare buttons.
- **Risk:** Low. This is purely app-side state tracking.
- **Implementation:** Command pattern — each parameter change pushes to an undo stack with the previous value. Undo sends the previous value back via MIDI CC. Redo replays the change. Cap stack depth to ~50 operations.

#### 8. Share Patch via QR Code
- **Feasibility:** Medium
- **Effort:** 2-3 days
- **Dependencies:** Patch serialization format
- **What exists:** Mightier Amp has QR export/import using the `qr_utils` plugin. The stock preset format is 113 data bytes (fits in QR). BUT the NAM preset is **8,192 bytes** (includes model weights — 7,484 bytes of float32 data).
- **Risk:** **QR codes max out at ~4,296 bytes** (binary mode, version 40). A NAM preset with model weights will NOT fit. This is a fundamental limitation.
- **Workaround options:**
  - **QR for effect chain only** (no NAM weights): Share the effect settings + a NAM model identifier (SHA-256 hash). Recipient must already have the same NAM model loaded. ~200 bytes, fits easily.
  - **QR as reference link**: Generate a URL/deep-link that points to a cloud-hosted preset. Recipient downloads via the link.
  - **Multi-QR**: Split across 2-3 QR codes (poor UX).
- **Recommendation:** QR for effect chain + NAM model hash. If recipient lacks the model, prompt to download from TONE3000.

#### 9. Single Patch vs Whole Bank Mode
- **Feasibility:** Easy
- **Effort:** 1-2 days
- **Dependencies:** Patch serialization (#15)
- **What exists:** NS SysEx supports individual slot operations. No existing "bulk" protocol, but sending 7 consecutive NS messages achieves it.
- **Risk:** Low.
- **Implementation:** Export/import toggle: "This Patch" or "All 7 Patches." For import, validate that all 7 slots parse correctly before overwriting.

#### 10. Power On/Off per Effect Block
- **Feasibility:** Easy
- **Effort:** 1 day
- **Dependencies:** BLE protocol layer
- **What exists:** Bit 6 of each effect header byte controls bypass (`nuxIndex | 0x40` = bypassed). Mightier Amp's `EffectChainButton` supports vertical swipe to bypass. MIDI CC `Head_iXXX` (CC 0-10) toggles enable/disable.
- **Risk:** Low. Protocol is simple and well-tested.
- **Implementation:** Toggle button or switch on each effect block. Send the appropriate CC with bit 6 set/cleared.

#### 11. Help Icons per Control Section
- **Feasibility:** Easy
- **Effort:** 1-2 days
- **Dependencies:** None
- **Risk:** Low. Pure UI feature with no protocol dependency.
- **Implementation:** Info icons that open tooltips or bottom sheets with explanations. Content can be pre-authored. Consider a first-run tutorial mode that highlights each section.

#### 12. Suggest Optimal Signal Chain Order
- **Feasibility:** Easy
- **Effort:** 1-2 days
- **Dependencies:** Effect chain model
- **What exists:** The firmware supports any ordering (LINK bytes). A conventional guitar signal chain order is well-established knowledge.
- **Risk:** Low. The "optimal" order is subjective but conventional wisdom is well-documented.
- **Implementation:** A "Reset to Recommended Order" button that applies the standard order: Gate → Comp → Drive → FX A → FX B → NAM → Cab → EQ → Mod → Delay → Reverb. Could also offer genre-based suggestions (e.g., for post-rock: put reverb before delay).

---

### Patch Library

#### 13. Categorized Patch List with Color, Name, Details
- **Feasibility:** Medium
- **Effort:** 3-4 days
- **Dependencies:** Local persistence layer
- **What exists:** Mightier Amp's `PresetsStorage` has categories, UUID tracking, search, drag-and-drop reordering. mighty-nam has 7 color-coded slots.
- **Risk:** Low. The data model is straightforward.
- **Implementation:** Categories can be user-defined or preset (Clean, Crunch, High Gain, Bass, Acoustic, etc.). Each entry shows: color dot, name, NAM model name, effect summary. Searchable and filterable.

#### 14. Patch Detail View with Signal Chain Visualization
- **Feasibility:** Medium
- **Effort:** 2-3 days
- **Dependencies:** Feature #1 (signal chain rendering), patch data model
- **What exists:** Mightier Amp shows the chain as interactive icons on the editor page. For a detail/preview view, render a read-only version.
- **Risk:** Low.
- **Implementation:** Reuse the signal chain visualization component in read-only mode. Show NAM model name, all effect types and key parameters, patch metadata (author, date, category).

#### 15. Import/Export Patches
- **Feasibility:** Medium
- **Effort:** 3-4 days
- **Dependencies:** Patch serialization format, file picker plugin
- **What exists:** Mightier Amp exports `.nuxpreset` JSON files using `file_picker`. mighty-nam presets are 8,192-byte binary records.
- **Risk:** Format portability — need to decide whether to support Mightier Amp's `.nuxpreset` format, mighty-nam's binary format, or a new Mighty Tone format. For NAM presets, the export must include the NAM model weights (7,484 bytes) or reference them by hash.
- **Implementation:** Define a `.mightytone` JSON format that includes: effect chain config, NAM model metadata (name, hash, category), optionally base64-encoded NAM weights. Support import from `.nuxpreset` (stock presets) as a migration path.

#### 16. QR Scan to Load Patches
- **Feasibility:** Hard
- **Effort:** 3-4 days
- **Dependencies:** QR scanning plugin, patch format (#8 constraints apply)
- **What exists:** Mightier Amp has QR scan/generate via `qr_utils` plugin (camera-based scanning).
- **Risk:** Same as #8 — NAM preset weights don't fit in a QR code. The scan would only work for effect-chain-only presets or reference links.
- **Implementation:** Scan QR → parse effect chain JSON → if NAM model hash is present, check local library → if model exists, apply preset → if not, prompt to download from TONE3000. The QR becomes a lightweight "recipe" rather than a complete preset.

---

### Stored NAM Effects

#### 17. Browse Stored NAM Models by Category
- **Feasibility:** Medium
- **Effort:** 3-4 days
- **Dependencies:** BLE protocol layer, local NAM library
- **What exists:** The firmware stores 7 NAM captures in flash slots. Each slot has a SHA-256 hash of the model and a 64-byte name field. Categorization (amps, cabs, amp+cabs, pedals) is not stored in the firmware — it's metadata from the TONE3000 source.
- **Risk:** The firmware only stores 7 models. Browsing is limited to those 7 on-device + whatever is in the app's local library (downloaded but not loaded).
- **Implementation:** Two-section UI: "On Amp" (7 slots, read from firmware via NP SysEx) and "My Library" (local storage, unlimited). Each model shows: name, category, source (TONE3000 URL or custom), size. Category tags must be stored app-side since the firmware doesn't track them.

#### 18. Storage Info (CPU Storage vs Mobile Storage)
- **Feasibility:** Easy
- **Effort:** 1-2 days
- **Dependencies:** Feature #17
- **What exists:** Firmware flash region is fixed: `0x30384000..0x303A0000` = 7 slots x 8,192 bytes = 57,344 bytes total. Each A2 Lite capture is 7,484 bytes. Mobile storage is limited only by device capacity.
- **Risk:** Low.
- **Implementation:** Display "Amp: 3/7 slots used (21.5 KB / 57.3 KB)" and "Phone: 42 models (314 KB)." The amp storage is always 7 slots; phone storage grows with downloads.

#### 19. TONE3000 Integration for Browsing/Downloading
- **Feasibility:** Hard
- **Effort:** 7-10 days
- **Dependencies:** TONE3000 API access, NAM model parsing
- **What exists:** mighty-nam has a WebKit-based TONE3000 browser (`nam_device` native plugin, macOS only). TONE3000 (formerly ToneHunt) has 100K+ captures. The API is not publicly documented.
- **Risk:**
  - TONE3000's API may change without notice (no public contract).
  - NAM models come in various sizes; only A2 Lite (1,871 floats) fits on the Mighty Space hardware. Full A2 models are too large. Need to filter or convert.
  - Rate limiting / terms of service considerations.
  - mighty-nam's WebKit approach is macOS-only; Flutter needs a cross-platform solution.
- **Implementation options:**
  - **WebView embed**: Use `webview_flutter` to embed the TONE3000 website. Intercept download links. Cross-platform. Easiest but least integrated.
  - **API client**: Reverse-engineer TONE3000's REST API from mighty-nam's implementation and the website's network requests. Build a native Flutter search/browse UI. More work but better UX.
  - **Hybrid**: WebView for browsing, native download/parsing for captured files.
- **Recommendation:** Start with WebView embed (3-4 days), upgrade to native API client later.

#### 20. Delete/Offload Effects from Amp to Mobile
- **Feasibility:** Medium
- **Effort:** 3-4 days
- **Dependencies:** NL SysEx protocol (read-back), local storage
- **What exists:** The NL (NAM Link) SysEx handles chunked model transfer TO the amp. Reading back FROM the amp is less documented but the protocol is bidirectional (NP SysEx can query pages, NL can read).
- **Risk:** If the read-back protocol isn't fully implemented, offloading (saving amp model to phone before deleting) may not work. Deleting without backup = permanent loss.
- **Implementation:** "Offload" = read model from amp slot (NL read) → save to local library → clear amp slot. "Delete" = clear without saving. Add confirmation dialog with "This will remove [Model Name] from your amp" warning.

#### 21. Download NAM Captures from TONE3000
- **Feasibility:** Hard
- **Effort:** 5-7 days
- **Dependencies:** TONE3000 integration (#19), NAM model parsing, NL SysEx transfer
- **What exists:** mighty-nam handles the full flow: download → parse → transfer via NL SysEx. The transfer protocol sends 8,192-byte chunks. BLE transfer takes ~55 seconds; USB takes ~3 seconds.
- **Risk:**
  - NAM model format parsing — must extract A2 Lite weights from the `.nam` file format (PyTorch-derived).
  - Model compatibility — must verify the downloaded model is A2 Lite (1,871 params). Full A2 (large) won't work.
  - Transfer reliability over BLE — 55 seconds of sustained BLE data transfer is fragile. Need retry/resume logic.
  - First-time experience — user expects instant gratification; 55-second BLE transfer is a surprise.
- **Implementation:** Download flow: Browse TONE3000 → Download `.nam` file → Parse and validate (A2 Lite check) → Select amp slot (1-7) → Transfer via NL SysEx with progress bar → Verify transfer (CRC32) → Activate.

---

### Drum & Loop

#### 22. Combined Drum Machine + Looper Interface
- **Feasibility:** Medium
- **Effort:** 4-5 days
- **Dependencies:** BLE protocol layer
- **What exists:** Mightier Amp has `DrumsPage` with 3 modes (Regular, Trainer, Looper). Drum machine: CC 77 (enable), CC 78 (type), CC 79 (level). Looper: NO SysEx (NAMLNK25+). Drum EQ: CC 104-106 (bass/mid/treble).
- **Risk:** Low. Both features are well-supported in firmware.
- **Implementation:** Tabbed or segmented control: "Drums" / "Looper" / "Both." The combined view shows drum controls on top, looper transport on bottom. This is essentially a reskin of Mightier Amp's DrumsPage.

#### 23. Simple Metronome Mode
- **Feasibility:** Easy
- **Effort:** 1 day
- **Dependencies:** Drum machine protocol
- **What exists:** The drum machine can be used as a metronome by selecting a simple click pattern.
- **Risk:** Low.
- **Implementation:** A "Metronome" toggle that selects a click-only drum pattern and shows only BPM controls. Internally uses the same CC 77-79 commands.

#### 24. Drum Style/Kit Selection
- **Feasibility:** Easy
- **Effort:** 1-2 days
- **Dependencies:** BLE protocol layer
- **What exists:** CC 78 selects drum type. Mightier Amp has `ScrollPicker` for style selection with all available drum patterns listed.
- **Risk:** Low.
- **Implementation:** List or wheel picker showing available drum styles. The number of available styles depends on firmware version. Visual categorization (Rock, Pop, Blues, Metal, Jazz, Latin, etc.) based on the style names.

#### 25. Tempo Controls with Tap Tempo
- **Feasibility:** Easy
- **Effort:** 1-2 days
- **Dependencies:** BLE protocol layer
- **What exists:** BPM stored in preset bytes 86-87 (high/low byte). Mightier Amp has tap tempo buttons (-5, -1, Tap, +1, +5). Delay times sync to BPM.
- **Risk:** Low.
- **Implementation:** Large BPM display, tap tempo button (averages last 4 taps), fine-tune +/- buttons. BPM range typically 40-240.

#### 26. Looper Transport (Record/Play/Overdub/Undo)
- **Feasibility:** Medium
- **Effort:** 3-4 days
- **Dependencies:** BLE protocol layer
- **What exists:** NO SysEx (NAM Loop) since NAMLNK25+. Full looper with merged overdubs, 30/60 second modes (NAMLNK26+). Independent overdub lanes and undo/redo (NAMLNK29).
- **Risk:** BLE latency makes transport control timing imprecise. Hitting "Record" has a ~20-50ms delay from button press to firmware action. Not critical for looping (loop timing is firmware-internal) but feels slightly laggy.
- **Implementation:** Large transport buttons: Record (red), Play (green), Stop (square), Overdub (yellow), Undo (arrow). State machine tracks current mode. Visual feedback for recording state.

#### 27. Smart Drummer-like Features (Logic Pro style)
- **Feasibility:** Very Hard
- **Effort:** 10-15+ days
- **Dependencies:** Either significant firmware work or entirely app-side MIDI sequencing
- **What exists:** The firmware has built-in drum patterns that play autonomously on the hardware. The firmware does NOT accept external MIDI drum triggers or custom patterns.
- **Risk:** Very high. The NUX drum machine is a fixed set of patterns with tempo control — it's not a general-purpose MIDI drum sequencer. To do "Smart Drummer" (pattern variation, fill density, genre morphing, humanization), you would need either:
  - **Firmware mod**: Make the drum engine accept external pattern data (massive firmware project)
  - **App-side audio**: Generate drum audio in the app and route it to the amp's aux input (requires audio routing and defeats the purpose of hardware processing)
- **Recommendation:** Defer to a future version. The existing drum machine patterns are adequate for practice and jamming. Focus on making the existing patterns easy to browse and select.

#### 28. Drum MIDI Kit Captures
- **Feasibility:** Research Needed
- **Effort:** Unknown
- **Dependencies:** Unclear — this is not a standard NUX concept
- **What exists:** Nothing. NUX drum kits are built-in patterns, not user-loadable samples or MIDI files.
- **Risk:** This feature doesn't map to the hardware's capabilities. The Mighty Space's drum machine has fixed kits/patterns in firmware ROM. There is no mechanism to load custom drum samples or MIDI patterns.
- **Recommendation:** Drop this feature unless a specific technical approach is identified. If the intent is "more drum variety," request it as a firmware enhancement with additional built-in patterns.

---

### Settings & System

#### 29. Firmware Detection (Modified vs Stock)
- **Feasibility:** Easy
- **Effort:** 0.5 days
- **Dependencies:** BLE connection
- **What exists:** On connection, the app queries the device identity. Stock firmware returns "NGA30W" + version string. SPCNAM01 returns a different identity string. mighty-nam already does this filtering.
- **Risk:** Low.
- **Implementation:** After BLE connect and handshake, check the firmware identity string. If it contains "SPCNAM" or responds to NAM-specific SysEx (NP page query), it's NAM firmware. Store the detection result in app state.

#### 30. "Firmware Not Compatible" Warning
- **Feasibility:** Easy
- **Effort:** 0.5 days
- **Dependencies:** Feature #29
- **Risk:** Low.
- **Implementation:** If firmware detection returns stock firmware, show a dialog: "This app requires NAM firmware (SPCNAM01). Your Mighty Space is running stock firmware. [Learn More] [Dismiss]." Disable NAM-specific features but optionally allow stock NUX features to work (the stock protocol is well-documented).

#### 31. Responsive Design for Mobile + MacBook
- **Feasibility:** Medium
- **Effort:** 5-7 days (ongoing throughout development)
- **Dependencies:** All UI features
- **What exists:** Mightier Amp has `LayoutMode` switching at 500px width / 650px height breakpoint (bottom nav vs sidebar). mighty-nam has 820px responsive breakpoint with NavigationRail vs NavigationBar.
- **Risk:** Flutter handles responsive layouts well, but every screen needs two layout variants. This multiplies design/test effort by ~1.5x.
- **Implementation:** Use `LayoutBuilder` or `MediaQuery` with breakpoints:
  - Mobile (<600px): Bottom navigation, full-width content, vertical scrolling
  - Tablet/MacBook (600-1200px): Sidebar navigation, split-view (list/detail)
  - Large desktop (>1200px): Three-column layout
  - Platform-aware patterns: macOS gets menu bar, keyboard shortcuts, window resizing

#### 32. Firmware Flashing Through App (MacBook Version)
- **Feasibility:** Very Hard
- **Effort:** 10-15 days
- **Dependencies:** USB HID access, DFU protocol implementation, firmware binary packaging
- **What exists:** NUX uses USB HID for DFU (Device Firmware Update). The DFU container format uses 540-byte records (documented from our reverse engineering). Firmware binary is ~15MB. Currently flashing requires the stock NUX Updater tool on Windows/Mac.
- **Risk:** **CRITICAL — bricking risk.** A failed firmware flash can permanently brick the device. Bugs in the DFU implementation, USB disconnection during flash, power loss, or corrupted firmware data = dead hardware.
  - No recovery mode is documented for the Mighty Space
  - USB HID access from Flutter requires native platform code (macOS: IOKit or HID Manager)
  - Must handle: progress tracking, error recovery, verification, rollback
- **Recommendation:** Do NOT implement in V1. Use the stock NUX updater for flashing, then switch to the Mighty Tone app for ongoing use. If implemented later, add triple verification (checksum before write, read-back after write, boot verification) and extensive testing on a spare unit.

#### 33. BLE Connection Management
- **Feasibility:** Medium
- **Effort:** 4-5 days
- **Dependencies:** BLE plugin selection
- **What exists:** Mightier Amp has 9 BLE controller backends across platforms. mighty-nam uses CoreMIDI (USB) primarily. BLE MIDI service UUID and connection flow are fully documented.
- **Risk:**
  - **flutter_blue_plus requires a commercial license** for for-profit use ($250/year or $1500 perpetual per app). Alternatives: `reactive_ble` (free, maintained), custom platform channels (most work, most control).
  - Android BLE quirks: 5 scans per 30 seconds limit, background scan restrictions, connection parameter negotiation.
  - iOS BLE quirks: CoreBluetooth state restoration, background mode requirements.
- **Implementation:** Use `reactive_ble` (free, well-maintained) or build minimal platform channels for BLE MIDI only. Connection flow: scan → filter by name "MIGHTY SPACE" → connect → discover service → subscribe to characteristic → handshake.

#### 34. Tuner Integration
- **Feasibility:** Medium
- **Effort:** 3-4 days
- **Dependencies:** BLE protocol layer
- **What exists:** NU SysEx (NAM Tuner) since NAMLNK15+. Compact tuner (NAMLNK15+). Mightier Amp has `TunerPage` with 21-segment colored pitch indicator (red/yellow/green), note display, mode and reference pitch dropdowns, mute button. Stock firmware tuner uses CC 71 (note number) and CC 72 (cent offset).
- **Risk:** Low. Two tuner implementations exist to reference.
- **Implementation:** Full-screen tuner overlay. Show note name (large), octave, cent deviation bar (-50 to +50), in-tune indicator (green when |cents| < 3). Reference pitch selector (A4 = 432/440/442 Hz). Tuning mode: Chromatic, Guitar Standard, Drop D, etc.

---

### AI Tone Generator (Future Scope)

#### 35. Gemini-Powered Conversational Tone Generation
- **Feasibility:** Hard
- **Effort:** 7-10 days
- **Dependencies:** Google Gemini API key, prompt engineering, effect chain model
- **What exists:** Nothing directly. This is a novel feature.
- **Risk:**
  - LLM outputs are non-deterministic — "warm blues tone" might produce different results each time
  - Mapping natural language to 50+ parameters (amp type, gain, bass, mid, treble, reverb mix, delay time, etc.) requires careful prompt engineering
  - API cost: Gemini API charges per token; real-time conversational use adds up
  - Latency: API round-trip time may feel slow for real-time tone exploration
- **Implementation:**
  - System prompt with full effect catalog, parameter ranges, and genre/tone knowledge
  - User describes desired tone in natural language
  - Gemini returns structured JSON with effect chain configuration
  - App parses JSON and applies settings via MIDI CC / SysEx
  - Show the generated chain for manual tweaking
  - "Apply" button sends all parameters to the amp
- **Recommendation:** Good future feature. Start with a limited prototype: Gemini generates amp + drive + reverb settings only (3 blocks, ~15 parameters). Expand to full chain later.

#### 36. Profile Section with Instruments and Pickups
- **Feasibility:** Easy
- **Effort:** 2-3 days
- **Dependencies:** Local persistence
- **Risk:** Low. Pure app-side feature.
- **Implementation:** User profile: guitar type (Strat, Tele, LP, SG, etc.), pickup type (single coil, humbucker, P90, active), pickup position preference (neck, bridge, split). This context feeds into the AI tone generator (#35) for better suggestions. Stored in local preferences.

#### 37. Dynamic Understanding of Available NAM Tones
- **Feasibility:** Medium
- **Effort:** 2-3 days
- **Dependencies:** Feature #17 (NAM model inventory), Feature #35 (AI engine)
- **Risk:** Low.
- **Implementation:** When generating tones, the AI context includes: "User has these NAM models loaded: [Fender Twin, Marshall JTM45, Mesa IIC+]. Available but not loaded: [Dumble SSS, Vox AC30, ...]." This constrains suggestions to available models.

#### 38. TONE3000 Search Integration Within AI Conversation
- **Feasibility:** Hard
- **Effort:** 5-7 days
- **Dependencies:** Features #19 (TONE3000 API), #35 (AI engine)
- **Risk:** Depends entirely on TONE3000 API access. If the API supports search-by-description, this becomes Medium. If search is keyword-only, the AI must translate tone descriptions to search keywords.
- **Implementation:** AI says "I'd recommend a Fender Deluxe Reverb-style NAM model for that warm clean tone. Searching TONE3000..." → app queries TONE3000 API → presents results in the chat → user selects → download flow begins.

#### 39. Saved Tones to Patch Library Pipeline
- **Feasibility:** Easy
- **Effort:** 1-2 days
- **Dependencies:** Features #13 (patch library), #35 (AI engine)
- **Risk:** Low.
- **Implementation:** After AI generates a tone, show a "Save to Library" button. Opens the save dialog with pre-filled name (from the conversation context). Saved tone appears in the patch library like any other patch.

---

## Missing Features from Stock NUX / Mightier Amp

The following features exist in Mightier Amp but are **not included** in the user's IA. Each should be evaluated for inclusion:

### Should Strongly Consider

| Feature | What It Does | Why Include | Effort |
|---------|-------------|-------------|--------|
| **Battery status display** | Shows battery % and charging state in app bar | Essential for wireless amp; users need to know charge level. Mightier Amp shows this via a rotated battery icon. Data comes from BLE device info. | 0.5d |
| **Preset name editing** | 16-character name stored in preset bytes 100-115 | Without this, all presets are unnamed. Critical for organization. | 1d |
| **Before/After compare** | Toggle between current edits and saved state | Already in Mightier Amp's PresetEditor. Extremely useful when tweaking tones. | 1-2d |

### Should Consider for V2

| Feature | What It Does | Why Include | Effort |
|---------|-------------|-------------|--------|
| **Jam tracks / backing track player** | Audio player with preset automation, A-B repeat, speed/pitch control | Major feature in Mightier Amp (entire Tab 3). Very useful for practice. But it's a big feature with native audio dependencies (audio_picker, audio_waveform plugins). | 10-15d |
| **Setlist management** | Ordered lists of presets + backing tracks for live performance | Important for gigging musicians. Mightier Amp has full setlist CRUD + nested navigation. | 5-7d |
| **MIDI controller mapping** | Map external MIDI/HID controllers to app functions | Power user feature. Mightier Amp has `MidiControllerManager` + `HotkeysSetup`. Useful for foot controllers. | 5-7d |
| **Scenes** | 3 scene snapshots per preset (bytes 122-124) | Quick A/B/C switching during performance. Already in preset format. | 3-4d |
| **Speaker EQ** | Mighty Space-specific speaker equalization (CC 108-123) | The Space has built-in speakers — EQ matters. Only relevant when not using headphones/PA. | 2-3d |

### Can Skip for Now

| Feature | Why Skip |
|---------|----------|
| **USB routing configuration** | Relevant for recording (normal/reamp/dry-out). Nice to have but not core for a practice amp controller. |
| **Calibration tools** | BLE latency calibration with audio file. Edge case for jam track sync. |
| **Cloud sync** | Mightier Amp's PocketBase integration was WIP and never finished. Not needed for V1. |
| **Multi-device support** | The user explicitly chose Mighty Space only. Drop all 7 other device classes. |
| **Debug console** | Developer tool. Not user-facing. |
| **Tempo trainer** | Progressive BPM changes. Niche feature that can be added later. |

---

## Recommended Build Order

Based on dependencies, risk, and user value, here is a suggested implementation sequence:

### Phase 1: Foundation (2-3 weeks)
- BLE connection management (#33)
- Firmware detection (#29, #30)
- Core state management + preset model
- Signal chain rendering (#1, #10)
- Basic parameter controls
- Battery status display (missing feature)
- Preset name editing (missing feature)

### Phase 2: Core Amp Experience (2-3 weeks)
- Patch color selector / bank view (#6)
- Undo/redo (#7)
- Before/after compare (missing feature)
- Graphic EQ (realistic version of #5)
- Help icons (#11)
- Suggested chain order (#12)
- Tuner (#34)

### Phase 3: NAM Management (2-3 weeks)
- Browse stored NAM models (#17)
- Storage info (#18)
- Delete/offload effects (#20)
- TONE3000 WebView integration (#19)
- NAM capture download + transfer (#21)

### Phase 4: Presets & Sharing (1-2 weeks)
- Categorized patch list (#13)
- Patch detail view (#14)
- Import/export patches (#15)
- QR code sharing (#8, #16)
- Single patch vs bank mode (#9)

### Phase 5: Drums & Looper (1-2 weeks)
- Drum machine (#22, #23, #24, #25)
- Looper transport (#26)

### Phase 6: Polish & Platform (1-2 weeks)
- Responsive design (#31)
- Stereo chain visualization (#4)
- Profile section (#36)

### Phase 7: Future Scope
- AI tone generator (#35, #37, #38, #39)
- Smart Drummer (#27) — defer or drop
- Firmware flashing (#32) — defer; high risk
- Jam tracks, setlists, MIDI controller mapping

---

## Key Risks Summary

| Risk | Impact | Mitigation |
|------|--------|------------|
| **"All NAM" misconception** | Entire signal chain UI is designed wrong | Clarify hybrid chain architecture now, before any UI work |
| **QR code size limit** | NAM presets don't fit in QR | Use QR for chain config + model hash reference only |
| **TONE3000 API stability** | Integration breaks if API changes | Start with WebView embed; add native client later |
| **BLE transfer reliability** | 55-second NAM model transfers fail mid-stream | Implement retry/resume with CRC verification |
| **flutter_blue_plus licensing** | $250/year or legal risk | Use reactive_ble (free) instead |
| **Firmware flashing** | Device bricking | Defer to V2+; use stock NUX updater |
| **Parametric EQ** | Firmware only supports graphic EQ | Use graphic EQ UI; label honestly |
| **CPU/clipping meters** | Firmware doesn't report these | Use static estimates and buffer size proxy |
| **Smart Drummer** | No firmware support for custom patterns | Defer; use existing drum machine patterns |
