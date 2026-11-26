# Space Tones — Design Specification V1

**Status:** Authoritative UI/UX spec for V1 implementation.  
**Source:** Compiled from user design feedback comparing the old and new app designs.  
**Audience:** Implementation agents building the Flutter app at `mighty-tone/app/`.  
**Last updated:** 2026-11-21

---

## How to Read This Document

- **[V1]** = Must ship in first build.
- **[V2]** = Planned but needs firmware or BLE work before it can ship.
- **[V3]** = Long-term vision; don't block on it.
- **[FW]** = Requires a custom firmware change; flag and skip for now.
- **Widget references** point to files in `lib/widgets/` and `lib/features/`.
- Color references use `BossColors.*` from `lib/core/theme/boss_theme.dart`.

---

## 1. Design Language Principles

The old design has the right visual personality. The new design simplified it too much. **Follow the old design's color tokens, spacing, and UI element treatments throughout.**

### 1.1 Color System — Use Only `BossColors`

All colors must come from `BossColors` in `lib/core/theme/boss_theme.dart`. No hardcoded hex values anywhere in the codebase. Key tokens:

| Role | Token | Hex |
|---|---|---|
| Scaffold background | — (ThemeData) | `#242A2F` |
| Card/module surface | `BossColors.surface` | `#3A3D42` |
| Recess/inset | `BossColors.recess` | `#1A1C1F` |
| LED on (teal) | `BossColors.led` | `#04FDBF` |
| LED off | `BossColors.ledOff` | `#2C2D33` |
| LED red (warning) | `BossColors.ledRed` | `#E74C3C` |
| Primary text | `BossColors.textPrimary` | `#FFFFFF` |
| Dim text / labels | `BossColors.textDim` | `#5A5D62` |
| Selection ring | `BossColors.glowBlue` | `#3388FF` |

Block type colors are pre-defined in `BossColors.blockColors` (gate/comp/nam/cab/eq/mod/delay/reverb). Always use those; do not redefine them.

### 1.2 Typography

| Style | Font | Size | Weight | Letter Spacing |
|---|---|---|---|---|
| Screen label (kicker) | Archivo | 7–8 px | — | 1.6, UPPERCASE |
| Module label | Archivo | 9 px | 600 | 1.4, UPPERCASE |
| Body text | Archivo | 12 px | 400 | — |
| Section title | Archivo | 17 px | 500 | 1.0 |
| App wordmark | Archivo | 19 px | 600 | 2.4 |
| Seven-segment / readouts | ShareTechMono | 12–18 px | — | 0.5 |
| Block name inside chain card | Archivo | 6.5 px | — | 0.5–0.8 |

Rule: **labels are always UPPERCASE with letterSpacing ≥ 1.4**. Use `TextStyle(fontSize: 9, fontWeight: FontWeight.w600, letterSpacing: 1.4)` as the baseline for module labels.

### 1.3 Module / Card Surfaces

Every grouping of controls is a `BossModule` widget — a rounded card with:
- Enclosure gradient: top `BossColors.enclosureTop` → bottom `BossColors.enclosureBottom`
- Border: `BossColors.enclosureBorder`
- Inset shadow (the "drilled into metal" look)
- `borderRadius: 22.0` (outer module), `14.0` (chain block recess)

Do not build raw `Container` wrappers that mimic these; always use `BossModule`.

### 1.4 Interactive Controls

| Control | Widget |
|---|---|
| Fader | `BossFader` — horizontal slider, tick marks, numeric box on right |
| Toggle (on/off) | `BossFootswitch` — chrome knob with LED dot |
| Segmented selector | `BossSwitcher` — pill or box style |
| Button | `BossActionButton` — boss-grey button with label + optional icon |
| LED indicator | `BossLed` — 9 px default, `isBig` for 13 px, `isRed`, `pulse` animation |
| LCD panel | `BossLcdPanel` — dark recessed panel for readouts |
| Seven-segment display | `BossSevenSegment` — ShareTechMono digits |
| Stomp pad | `BossStompPad` — large pressable rubber pad area |
| Switcher (box style) | `BossSwitcher(isBoxStyle: true)` for tab-style navigation |

### 1.5 Dark-only

The app is **dark mode only**. `BossTheme.dark` is the only theme. No light mode variant.

---

## 2. Navigation Structure

```
Bottom Tab Bar: [ AMP ]  [ LIBRARY ]  [ DRUMS ]  [ SETTINGS ]
```

Four tabs. The current router has 5 tabs (includes a separate Patches tab). **Patches moves inside Library as a tab segment** — see §4.4. The fifth route slot can be reused or removed.

Tab bar uses `BossColors.recess` background with teal highlight on active tab icon. Active icon uses `BossColors.led`; inactive uses `BossColors.textDim`.

**Tab order:** AMP (index 0) → LIBRARY (index 1) → DRUMS (index 2) → SETTINGS (index 3).

---

## 3. AMP Screen

File: `lib/features/amp/amp_screen.dart`

The AMP screen is a scrollable `ListView` with three stacked modules:
1. Patch Header (collapsible `BossModule`)
2. Signal Chain (`BossModule` containing `ChainStrip`)
3. Block Editor (`EffectEditor` — always visible below chain)

There is also a **persistent tuner quick-access button** in the app bar — see §7.1.

---

### 3.1 App Bar

The existing `_AmpAppBar` is largely correct. Add:
- **Tuner icon button** (small, right of the BLE indicator) — see §7.1
- Keep: `SPACE TONES` wordmark, BLE indicator dot, battery percentage

---

### 3.2 Patch Header Module

**Widget:** `_PatchHeaderModule` (ConsumerStatefulWidget, existing)  
**Collapsible:** Yes — `AnimatedCrossFade` between collapsed and expanded states.

#### 3.2.1 Collapsed State (default)

```
┌──────────────────────────────────────────────────────────────┐
│ [OUT meter]  ← BANK A · SLOT 1  Patch Name  →  [CPU meter]  │
│              [color tile]  [name + meta]                     │
└──────────────────────────────────────────────────────────────┘
```

Exactly as implemented: vertical OUT meter on left, preset carousel in center (color tile + name + left/right arrows + bank/slot meta), CPU meter on right. The expand/collapse button is a small circle in the top-right corner.

**Remove the SINGLE/WHOLE BANK toggle** (`BossSwitcher` with `['Single', 'Whole Bank']`). Always use whole-bank mode. Delete `_bankModeIndex` state and the `BossSwitcher` widget from `_buildCollapsibleBody`.

#### 3.2.2 Expanded State

The expanded body adds these elements in order:

1. **Patch state indicator** (§3.2.3)
2. **Patch Volume fader** — `BossFader(label: 'Patch Vol', ...)` (already exists, keep)
3. **Actions row** (§3.2.4)
4. **Bank strip with level comparison** (§3.2.5)

#### 3.2.3 Patch State Indicator [V1]

A small status row displayed directly below the patch name in the carousel, and also as a labeled pill below the carousel in expanded view.

States and colors:

| State | Label | Color |
|---|---|---|
| Firmware default, unedited | `STOCK` | `BossColors.textDim` (grey) |
| In-flight edits not saved to amp | `MODIFIED · UNSAVED` | `BossColors.bankOrange` |
| Saved to amp firmware slot | `SAVED TO AMP` | `BossColors.led` (teal) |
| Saved to phone local library | `SAVED TO PHONE` | `BossColors.glowBlue` |

The state indicator tells the user whether switching away will lose changes. When state is `MODIFIED · UNSAVED`, switching patches should trigger a confirmation dialog: *"You have unsaved changes. Switch anyway?"*

Implementation: add a `PatchState` enum to `amp_state.dart`; compute it from `canUndo` and local save status. Render as a `Container` pill with the appropriate border and text color.

#### 3.2.4 Patch Name Editing [V1]

The patch name displayed in the center carousel should be **tappable to rename**. On tap, show an inline `TextField` (or `AlertDialog` with a `TextField`) in the same position. Confirm with the return key or a checkmark button. The new name is written to `preset.name` via `notifier.renamePatch(String name)`.

Display: `TextStyle(fontSize: 17, fontWeight: FontWeight.w500)` — same as the existing style.

#### 3.2.5 Actions Row [V1]

Eight `BossActionButton` widgets in a `Wrap` with 4-column layout (same spacing logic as existing `_buildActionGrid`):

| Button | Icon | Action | Status |
|---|---|---|---|
| Save to Amp | `Icons.save_alt` | Write preset to firmware bank slot via NS op2 | Implement |
| Save to Phone | `Icons.smartphone` | Save current preset state to phone Hive library | Implement |
| Share QR | `Icons.qr_code` | Generate QR code for current preset | V1 / stub |
| Load QR | `Icons.qr_code_scanner` | Scan QR code to load preset | V1 / stub |
| Undo | `Icons.undo` | `notifier.undo()` | Exists |
| Redo | `Icons.redo` | `notifier.redo()` | Exists |
| More | `Icons.more_horiz` | Show bottom sheet with extra actions | V1 / stub |
| Optimize | `Icons.auto_fix_high` | Rearrange chain blocks to canonical order | Exists |

**Save to Amp vs. Save to Phone distinction:**
- *Save to Amp*: writes the preset byte record to the amp's firmware bank slot (NS op2 protocol). The amp stores it. This is the durable write.
- *Save to Phone*: saves the current in-memory preset state to the Hive local store. When the user switches presets or quits the app, their last-edited state is preserved and can be reloaded from Library → Patches tab. This is non-destructive and phone-side only.

#### 3.2.6 Bank Strip with Level Comparison [V1 — HIGH PRIORITY]

The bank strip shows all 7 preset slots as colored tiles with names. Keep the existing `_BankStrip` layout (7 tiles with index labels). Extend it with:

**Per-slot peak level bar:**
- Each tile gets a small vertical bar along its bottom or side showing the last measured peak output level for that preset.
- Bar height proportional to measured peak (normalized across all 7 slots).
- Color: teal (`BossColors.led`) when measured, grey (`BossColors.textDim`) when unmeasured.
- The measurement is read from NP page 8 (output meter tick count) while the user plays a note with that preset active. The app stores one `double peakLevel` per slot index.

**MATCH LEVELS button:**
- `BossActionButton(label: 'MATCH LEVELS', icon: Icons.equalizer)`
- Appears below the bank strip when at least 2 slots have measured levels.
- On tap: computes the median peak level across all measured slots, then calculates adjustment deltas for each slot's `p[84]` (master volume, CC 73). The app writes the adjusted values via BLE CC 73 for each slot sequentially (switch to slot → write CC 73 → store).
- Shows a progress indicator while adjusting.
- After completion, all 7 patch volumes are normalized so perceived output is roughly equal.

**BLE feasibility:** The app reads output from NP page 8 while the user plays. It then writes adjusted `p[84]` values (range 0–100 per SPACE-PLATFORM-REFERENCE §1.7). This is fully achievable with the existing BLE protocol.

---

### 3.3 Signal Chain Module

**Widget:** `_SignalChainModule` and `ChainStrip` (existing)

#### 3.3.1 Layout — Grid, NOT Scroll

The chain MUST use the existing **grid/wrap layout**: blocks flow left-to-right, wrap to the next row. The existing `ChainStrip` already does this correctly with `_blocksPerRow = 4`. Keep this.

Do **not** replace with horizontal scroll. The grid layout is the correct design.

Default: 4 columns × 2 rows = 8 visible slots + 1 ADD tile at the end of the last row.

#### 3.3.2 Auto-select NAM Block [V1]

When the AMP screen loads, the NAM slot (index 3, `EffectSlotType.nam`) should be auto-selected by default. `notifier.selectSlot(3)` on first build if `selectedSlotIndex` is null or -1.

#### 3.3.3 Signal Chain Header

Replace the current header with:

```
Signal Chain                    [Optimize ⟳]
Tap unit to edit
```

- Keep the `'Tap unit to edit'` hint text on the right.
- Add an **Optimize Chain** `BossActionButton` or icon button on the right of the header.
  - On first tap: rearranges chain blocks to canonical audio order: `Gate → Comp → EFX → Drive → NAM → Cab → EQ → Mod → Delay → Reverb`. This follows standard signal-flow sound design.
  - On second tap: presents an alternate valid configuration (e.g., comp before gate for a different character).
  - Implementation: rule-based sort in `ampNotifier.optimizeChain()` — already exists; just add the visual button.
- **Remove** the stereo toggle — there is no stereo toggle in the existing code, confirm it doesn't exist elsewhere and ensure it doesn't appear.

#### 3.3.4 CPU Budget Warning [V1]

When the total CPU usage (from NP page 8 tick count / 166.7 × 100%) exceeds **~85%**:
- The block card(s) added most recently show a red `BossColors.ledRed` border instead of the normal grey border.
- A small warning badge (red `BossLed(isRed: true)` + text `CPU HIGH`) appears in the signal chain header.
- Adding more blocks is visually discouraged (the ADD tile shows a warning icon instead of `+`).
- Above ~95%, adding any more blocks is blocked with a toast.

The CPU meter widget (`_VerticalMeter`) already renders the visual bar. Connect it to live NP page 8 data when BLE is wired.

#### 3.3.5 Chain Block Active/Inactive Model

The chain is **conceptually empty** but firmware has fixed node slots. The UI represents this correctly with `ChainBlockCard.empty()` for inactive nodes. Users "add" blocks (which activates firmware nodes) and "remove" blocks (which bypasses them). This model is already implemented — do not change it.

---

### 3.4 Block Cards (Chain Strip Grid)

**Widget:** `ChainBlockCard` in `lib/widgets/chain_block_card.dart`

The design is a **hybrid** of old and new, implemented as follows:

#### 3.4.1 Anatomy of a Block Card (64 × 72 px)

```
┌────────────────────┐
│ [type badge] [LED] │  ← top row
│                    │
│   [icon face]      │  ← center (40 × 22 px dark inset)
│                    │
│   BLOCK NAME       │  ← bottom label
└────────────────────┘
```

**Type badge (top-left):**
- For slots with a loaded NAM capture: gear-type badge — `NAM`, `DSP`, or `STOCK`.
  - `NAM` = downloaded TONE3000 capture
  - `DSP` = DaisySP overlay effect [V2]
  - `STOCK` = built-in NUX effect (no install needed)
- For empty slots: slot type badge (e.g. `GATE`, `COMP`, `DLY`)
- Badge style: `_GearTypeBadge` / `_SlotTypeBadge` — existing, keep.
- Badge colors defined in `BossColors.blockColors` by slot type name.

**LED dot (top-right):**
- `BossLed(isOn: slot.enabled, size: 6)`
- Green (`BossColors.led`) = on/active
- Dim (`BossColors.ledOff`) = off (bypassed)
- Red (`BossColors.ledRed`, `isRed: true`) = error state (e.g., CPU overload)

**Icon face (center — 40 × 22 px dark inset):**
Currently uses `_ThumbnailFace` with TONE3000 capture image or `_DefaultBlockIconPainter` (3 vertical bars). **Extend** `_DefaultBlockIconPainter` with per-category icons:

| Slot type | Icon shape | Color source |
|---|---|---|
| `nam` (amp) | Waveform shape (sine curve) | `BossColors.blockColors['nam']` |
| `cab` | Speaker circle (concentric arcs) | `BossColors.blockColors['cab']` |
| `reverb` | Concentric arcs (decay fan) | `BossColors.blockColors['reverb']` |
| `delay` | Clock face / echo dots | `BossColors.blockColors['delay']` |
| `comp` | Bar chart (compression shape) | `BossColors.blockColors['comp']` |
| `gate` | Gate chevron (noise gate symbol) | `BossColors.blockColors['gate']` |
| `mod` | Wave spiral | `BossColors.blockColors['mod']` |
| `eq` | EQ curve (existing PEQ painter) | `BossColors.blockColors['eq']` |

Implement as `CustomPainter` extensions to `_DefaultBlockIconPainter`, selected by `slot.slotType`.

**Block name label (bottom):**
Short abbreviation. Use `EffectSlotType.shortName` for empty slots, or the capture name truncated to fit. 6.5 px, `letterSpacing: 0.6`.

**Selection state:**
Blue highlight ring when selected: `border: Border.all(color: BossColors.glowBlue, width: 2)` + `BoxShadow(color: BossColors.glowBlue.withOpacity(0.55), blurRadius: 12)`. Already implemented — keep.

**Bypass / grayscale:**
When `slot.enabled == false` and not empty, apply the existing `ColorFilter.matrix` greyscale + opacity 0.4. Keep.

---

### 3.5 Block Editor Panel

**Widget:** `EffectEditor` in `lib/features/amp/effect_editor.dart`

The block editor opens below the chain when a block is selected. It is always visible (not a bottom sheet). Keep this architecture.

#### 3.5.1 Editor Header

```
[TYPE BADGE]   Block Name (e.g. "Fishman Loudbox")          [ON/OFF]
               creator name (dim, 9px)
```

- **Type badge**: outlined pill — `NAM`, `DSP`, or `STOCK`. Same `_GearTypeBadge` style as block card.
- **Block name**: 17 px, `FontWeight.w500`. Shows `NamCapture.name` or `EffectSlotType.displayName`.
- **ON/OFF footswitch**: `BossFootswitch(isSmall: true)` in top-right — already exists, keep.
- The chrome knob with LED dot is `BossFootswitch` — keep its existing visual appearance.

#### 3.5.2 Parameter Sliders

`BossFader` widgets for all continuous parameters. Existing implementation is correct. **Enhancements:**

**Numeric value box (tappable to type):**
- Each `BossFader` already has a numeric value display area on the right.
- On tap of the value box, show a small text input overlay (or `showDialog` with a `TextField` pre-filled with current value) so the user can type an exact number.
- Validate against `param.minValue` / `param.maxValue` before applying.
- Wire via `BossFader`'s existing `onChanged` callback — just add `onValueTap` to `BossFader`'s constructor.

**Parameter help button:**
- Small `?` icon button at the right end of each fader label row.
- `BossFader` gains an optional `showHelp: bool` and `onHelpTap: VoidCallback?` parameter (already in the constructor signature — `showHelp: false`; now make it visible).
- On tap: show a `BottomSheet` or `Tooltip` overlay with the parameter description.

**Baked-in descriptions for NAM tone params:**

| Parameter | Description |
|---|---|
| Gain | Input saturation. Higher values push the amp model harder, adding harmonic complexity. Interacts with the amp model's character — a Fender twin breaks up differently than a Marshall at the same gain. |
| Bass | Low-frequency EQ curve applied before the NAM model. Boosts/cuts in the sub-200 Hz range. |
| Mid | Mid-frequency EQ applied pre-model. Affects the body and presence of the tone. |
| Treble | High-frequency EQ applied pre-model. Controls brightness and attack transients. |
| Mix | Wet/dry blend. At 100 (default), the signal is fully processed through the NAM model. Lowering adds the dry signal back for a parallel blend (useful for bass). |
| Output | Post-model output level. Use to level-match between presets or compensate for gain staging. Range 0–96. |

#### 3.5.3 Extra Parameters Section

Below the faders, for boolean/selector params:

- **Mode selectors** (e.g. CLEAN / CRUNCH / LEAD): `BossSwitcher` segmented control. Existing `_buildSelector` handles this.
- **Boolean toggles**: `BossFootswitch(isSmall: true)`. Existing `_buildToggle` handles this.
- **Section divider**: `Container(height: 1, color: BossColors.outline.withOpacity(0.3))` with label `EXTRA PARAMETERS` above it. Existing code already does this — keep.

---

## 4. Library Screen

The Library screen replaces the current separate NAM Library screen and absorbs Patches.

**Widget:** Rename `NamLibraryScreen` → `LibraryScreen`.  
**File:** `lib/features/library/library_screen.dart` (rename from `nam_library/nam_library_screen.dart`)

### 4.1 Top Navigation — Segmented Tabs

```
┌──────────────────────────────────────────┐
│   NAM  │  DSP  │  STOCK  │  PATCHES     │
└──────────────────────────────────────────┘
```

Use `BossSwitcher(isBoxStyle: true, options: ['NAM', 'DSP', 'STOCK', 'PATCHES'])` as the top tab switcher. This sits above the scrollable content.

---

### 4.2 NAM Tab

The current `NamLibraryScreen` is the basis. Restructure as follows:

#### 4.2.1 Browse TONE3000 — Top Placement

The **Browse TONE3000 button must be at the TOP**, not buried at the bottom. Place it as the first action in the NAM tab header, inside the `BossModule` above the storage LCD.

```dart
BossActionButton(
  label: 'BROWSE TONE3000',
  icon: Icon(Icons.open_in_new, size: 14),
  onTap: _onBrowseTone3000,
)
```

The existing code puts this button in the `BossModule` trailing — move it to a prominent position above the `BossLcdPanel` storage meter.

#### 4.2.2 Device Storage Display

Keep the existing `BossLcdPanel` storage meter:
- `X / 7 SLOTS` (count of NAM captures on amp)
- `X.X MB USED / Y.Y MB TOTAL`
- `LinearProgressIndicator` bar

This LCD panel is correct — keep it as-is.

#### 4.2.3 Block List Layout

Blocks grouped by category headers:

```
AMP HEADS
  ─────────────────────────
  [LED] Fender Twin Reverb 1973     7.4 KB   [NAM]   [INSTALLED ●]
  [LED] Marshall JTM 45             7.1 KB   [NAM]   [ON PHONE ○]

CABS
  ─────────────────────────
  [LED] Dread 35 SR25              12.0 KB   [NAM]   [ON AMP ●]

AMP+CAB COMBOS
  ─────────────────────────
  ...
```

Each row:
- **LED dot**: `BossLed(isOn: capture.isLoadedOnAmp, size: 7)` — teal = on amp, dim = on phone only
- **Block name**: 12 px
- **Size**: `ShareTechMono`, 10 px, dim
- **Format badge**: `NAM` pill (teal-outlined)
- **Status control** (right side):
  - `INSTALLED` (on amp) → filled teal pill, tappable to view slot details
  - `ON PHONE` → outlined grey pill
  - `OFFLOAD` (destructive) → outlined `BossColors.ledRed` button, shown when on-amp to free slot

The existing `NamCaptureRow` is the basis — extend it with the category grouping and improved status affordance.

#### 4.2.4 Filter Bar

Replace the category chip scroll bar with a **segmented toggle**:

```
[ ON AMP ]  [ ON PHONE ]  [ ALL ]
```

`BossSwitcher(options: ['ON AMP', 'ON PHONE', 'ALL'], ...)` — filters the visible list. Not separate sections.

#### 4.2.5 Batch Offload

Long press any row → enter multi-select mode (checkbox appears on each row). Select multiple captures → batch **OFFLOAD** action button appears at the bottom. Removes selected captures from amp storage to free slots.

---

### 4.3 DSP Tab

Same structure as NAM tab, but for DaisySP overlay effects [V2].

For V1: show a placeholder state:  
`Text('DaisySP effects — coming in V2', style: TextStyle(color: BossColors.textDim))`

Grouped by: **REVERB / DELAY / MODULATION / DYNAMICS / FILTER**

---

### 4.4 STOCK Tab

List of stock NUX DSP effects built into firmware (always available, no install needed).

Grouped by block type. Each row shows:
- Block name (e.g. "NUX Studio Reverb")
- Sub-type (e.g. "ROOM · HALL · PLATE")
- Status: `BUILT-IN` (non-removable grey pill)
- Tap row → opens the effect details / parameter list

For V1: this list can be static (read from `knowledge/device/mighty-space.json` — 29 amps, 34 cabs, all effects).

---

### 4.5 PATCHES Tab

Absorbs the existing `PatchesScreen`.

**Two views** via `BossSwitcher`:

```
[ ACTIVE IN AMP ]  [ MOBILE LIBRARY ]
```

**ACTIVE IN AMP** view (7 slots from firmware):
Each row:
- Slot number (`ShareTechMono`, 22 px)
- Color swatch (20 × 28 px rounded rect, `BossColors.bank[i]`)
- Patch name + signal chain summary (e.g. `NAM · TWIN + HALL`)
- Chevron `›`
- **QR icon** (`Icons.qr_code`) in trailing — taps to show share/load QR sheet

**MOBILE LIBRARY** view (Hive-persisted patches from "Save to Phone"):
- Same row format as above
- Action button: `SEND TO AMP` (loads to a chosen slot)
- Long press → delete

The existing `_PatchRow` widget is the right foundation — keep it. Add QR icon column.

---

## 5. Drums Screen

**Widget:** `DrumsScreen` in `lib/features/drums/drums_screen.dart`

### 5.1 Layout Order — LOOPER at Top

Reverse the current order. The looper is the most important section and goes **at the top**:

```
1. Mode selector (DRUMS | METRONOME | LOOPER ONLY)
2. LOOPER section         ← moves to top
3. Tempo module (BPM display + VALUE knob + tap buttons)
4. Drum Machine section   ← shown when mode = DRUMS
5. Metronome section      ← shown when mode = METRONOME
```

The existing drum screen puts looper at the bottom — swap this.

### 5.2 Mode Selector

`BossSwitcher(options: ['DRUMS', 'METRONOME', 'LOOPER ONLY'], isBoxStyle: true)` — existing, keep. All three modes are independently controllable (you can run drums AND the looper simultaneously).

### 5.3 Tempo Module

`BossModule` containing:
- **BPM display**: `BossSevenSegment(text: _bpm.toString().padLeft(3))` — existing, keep
- **VALUE knob**: The chrome knob `Container` (96 × 96 px, radial gradient) — existing, keep
- **Tap buttons row**: `[-5]  [-1]  [TAP]  [+1]  [+5]` using `BossActionButton` — existing, keep
- Label: `TEMPO · BPM` underneath the display

### 5.4 Drum Machine Section (mode = DRUMS)

`BossModule(title: 'Drum Machine')`:

**Pattern carousel:**
```
◀  ROCK BEAT 1  4/4 · STANDARD KIT  ▶
```
Implemented as `BossLcdPanel` with `ShareTechMono` text. Tapping the pattern name label opens a **genre-categorized pattern picker list** (bottom sheet or modal) with genres: Rock, Pop, Blues, Funk, Metal, Jazz, Latin, Shuffle, Ballad.

**Faders** (unchanged):
- `BossFader(label: 'Volume', ...)`
- `BossFader(label: 'Bass', ...)`
- `BossFader(label: 'Mid', ...)`
- `BossFader(label: 'Treble', ...)`

### 5.5 Metronome Section (mode = METRONOME)

`BossModule(title: 'Metronome')`:

Expanded settings (more than current implementation):

- **Click on/off**: `BossFootswitch` — existing, keep
- **Time signature**: `BossSwitcher(options: ['2/4', '3/4', '4/4', '5/4', '6/8'])` (extend from `['1','2','3','4']`)
- **Accent beat**: `BossSwitcher` for which beat gets the accent (beat 1 is default)
- **Visual pulse**: An animated `BossLed(pulse: true)` that blinks in time with the tempo [V1 — software metronome only]
- **Click volume**: `BossFader(label: 'Click Vol', ...)`

**Feasibility note [V1]:** Software metronome running through the phone speaker is fully independent and achievable immediately. Metronome output through the amp simultaneously with looper audio requires V2 BLE investigation (NP audio routing — not implemented in SPCNAM01 r9).

### 5.6 Looper Section (always visible)

`BossModule(title: 'Looper')`:

**Waveform visualization**: `BossLcdPanel` with `SizedBox(height: 70)` and bar graph visualization — existing, keep.

**Transport stomp pads** (3 large pads, row):
- `REC` (smaller, left) — `BossStompPad(height: 118)` with red LED
- `PLAY / DUB` (wider, center, `flex: 2`) — `BossStompPad` with teal LED when playing
- `UNDO` (smaller, right)

**Loop vol fader**: `BossFader(label: 'Loop Vol', ...)`

**Feasibility note [V2]:** NUX Mighty Space looper on SPCNAM01 — drums/looper not in audio path on NAM firmware. The looper UI is shown for future V2 readiness but the BLE audio commands are not yet mapped. Add a `[V2]` badge or tooltip on the looper module when SPCNAM01 is detected.

---

## 6. Settings Screen

**Widget:** `SettingsScreen` in `lib/features/settings/settings_screen.dart`

### 6.1 Firmware Module

Replace the existing `_FirmwareBanner` + Device module's firmware row with a dedicated **Firmware module**:

```
BossModule(title: 'Firmware'):
```

**When SPCNAM01 (custom firmware) is detected:**
```
[LED: teal]  SPCNAM01   r17                    (ShareTechMono)
             NAM CAPTURES ACTIVE · 7 SLOTS     (dim text)
             SOFTWARE EQ · BIQUAD FILTERS       (dim text)
```

Fields:
- Firmware name: `SPCNAM01` (read from SysEx identity)
- Version: `r17` (or current version from identity reply)
- Capabilities line 1: `NAM CAPTURES ACTIVE · 7 SLOTS`
- Capabilities line 2: `SOFTWARE EQ · BIQUAD FILTERS` [V2 when EQ updates land]

**When stock firmware is detected:**
Show the existing `StockFirmwareWarningCard` — a yellow/orange warning `BossModule` explaining that NAM captures are not available and linking to instructions.

### 6.2 Device Module

`BossModule(title: 'Device', kicker: 'Mighty\\nSpace')` — extend existing `_DeviceModule`:

**Connection row:**
- Label: `CONNECTION`
- Value: `BLE · MIGHTY SPACE` with `BossLed` teal dot when connected

**Guitar input row [V1 / BLE-dependent]:**
- Label: `GUITAR INPUT`
- Value: `1/4" CABLE` or `WIRELESS RECEIVER` — read from device if the NP page reports it; otherwise `UNKNOWN`
- If not readable from firmware: show `—`

**Battery row:**
- Keep existing `_BatteryBar` widget (14-segment bar)
- Add percentage: `XX%`
- Color: green when > 50%, yellow 20–50%, red < 20%

**Connect/Disconnect button:**
- Keep existing `BossActionButton(label: 'SCAN FOR AMP')` / `'DISCONNECT'` behavior

### 6.3 Audio Module (from new design — keep)

`BossModule(title: 'Audio')` from `settings_modules.dart`. Keep all existing items:
- Tuner
- Speaker EQ
- USB Routing
- Delay Unit toggle

### 6.4 Global EQ Module [V2 — FW]

`BossModule(title: 'Global EQ', kicker: 'Biquad\\nFilters')`:

A simple 10-band graphic EQ showing the firmware-baked biquad EQ curves. Each band is a `BossFader` (vertical or horizontal) for gain adjustment.

**Firmware requirement:** The firmware must accept EQ coefficient updates over BLE. SPCNAM01 r9 has 10-section EQ (CC 31–42, type=3 for 10-band per SPACE-PLATFORM-REFERENCE §1.7) but writing curve coefficients dynamically is a **V2 firmware + app feature**. Flag this module with a `[V2]` label and show it as disabled/greyed when firmware doesn't support it.

For V1: show the 10-band EQ UI but make all sliders read-only with a tooltip: *"Dynamic EQ updates require firmware V2."*

### 6.5 TONE3000 Module (from new design — keep)

`BossModule(title: 'TONE3000')`:
- User avatar + email address
- Status: `CONNECTED` (teal LED) or `NOT SIGNED IN`
- My Library count: `XX captures`
- Auto-sync toggle: `BossFootswitch(label: 'Auto-sync', isSmall: true)`

### 6.6 App Module

`BossModule(title: 'App')`:
- **Appearance**: `BossSwitcher(options: ['DARK', 'LIGHT'])` — currently dark only; light mode is V3
- **Keep Screen On**: `BossFootswitch(isSmall: true)`
- **MIDI Controllers**: row that opens MIDI config sheet
- **Version**: `1.0.0 (build X)` in dim ShareTechMono text

---

## 7. Cross-Screen Components

### 7.1 Persistent Tuner Button [V1]

A small tuner icon button is always accessible from the AMP screen's app bar (top-right area, next to the BLE indicator).

```dart
IconButton(
  icon: Icon(Icons.tune, size: 18, color: BossColors.textDim),
  onPressed: () => _showTunerSheet(context),
)
```

On tap, shows a bottom sheet with the tuner UI (existing `SettingsAudioModule` tuner, lifted into a standalone `TunerSheet` widget). The user does not need to navigate to Settings to access the tuner.

This button also exists in the Settings audio module for discoverability.

### 7.2 Output (OUT) Meter

**Widget:** `_VerticalMeter` in `amp_screen.dart`

- 16-segment LED bar, left side of patch header carousel
- Label: `OUT` (rotated vertical)
- Color: teal (segments 0–66%), yellow (66–82%), red (82–100%)
- Data source: NP page 8 output tick count → `level = tickCount / 166.7` (normalized)
- When disconnected: all segments dim, value text `--`

Connect to live BLE data when BLE layer is wired.

### 7.3 CPU Meter

**Widget:** `_VerticalMeter` in `amp_screen.dart`

- 16-segment LED bar, right side of patch header carousel
- Label: `CPU` (rotated vertical)
- Same color thresholds as OUT meter
- Data source: NP page 8 worst-case GPT tick count → `level = tickCount / 166.7`
- When > 85%: pulse the red top segments (the 3 topmost bars pulse slowly)
- When disconnected: `--`

### 7.4 Patch State Indicator Pill

Reusable widget — `PatchStatePill(state: PatchState)`:

```dart
Container(
  padding: EdgeInsets.symmetric(horizontal: 8, vertical: 3),
  decoration: BoxDecoration(
    border: Border.all(color: stateColor.withOpacity(0.6)),
    borderRadius: BorderRadius.circular(6),
  ),
  child: Text(stateLabel, style: TextStyle(fontSize: 8, ...)),
)
```

Used in: patch header carousel (collapsed + expanded), Patches tab rows.

---

## 8. Feature Flags

### V1 — Must Ship

- [x] Collapsible patch header with collapsed/expanded states
- [x] Remove SINGLE/WHOLE BANK toggle (always whole bank)
- [x] Patch state indicator (STOCK / MODIFIED · UNSAVED / SAVED TO AMP / SAVED TO PHONE)
- [x] Patch name editable (tap to rename)
- [x] Save to Amp action button
- [x] Save to Phone action button
- [x] OUT + CPU meters (live when BLE wired; static UI now)
- [x] Signal chain grid layout (4 cols, 2 rows) — already implemented
- [x] NAM block auto-selected on load
- [x] Block editor always visible below chain
- [x] Block editor numeric value box tappable to type
- [x] Parameter help `?` button with baked-in NAM param descriptions
- [x] Library screen with NAM | DSP | STOCK | PATCHES segmented nav
- [x] BROWSE TONE3000 button at top of NAM tab
- [x] Library filter: ON AMP / ON PHONE / ALL toggle
- [x] Patches tab absorbed into Library screen
- [x] QR icon in patch rows (share/load)
- [x] Drums screen: Looper section at top
- [x] Drums: mode selector (DRUMS | METRONOME | LOOPER ONLY)
- [x] Metronome: expanded settings (time signature, accent, visual pulse LED)
- [x] Settings: Firmware module (SPCNAM01 details vs stock warning)
- [x] Settings: Device module with connection, guitar input, battery bar
- [x] Persistent tuner button in AMP screen app bar
- [x] Per-slot peak level bar in bank strip (measured while playing)
- [x] MATCH LEVELS button in expanded patch header

### V2 — Needs BLE or Firmware Work

- [ ] Level matching: live NP page 8 read + write p[84] via CC 73 per slot
- [ ] Looper: fully functional (audio path in SPCNAM01 audio callback)
- [ ] Drums + looper simultaneous (BLE audio routing investigation)
- [ ] Metronome through amp speaker (BLE audio path)
- [ ] Guitar input detection (read from device NP page)
- [ ] Global EQ live adjustment (firmware must accept biquad coefficient writes)
- [ ] DaisySP effects tab (overlay flash + BLE transfer protocol)

### V3 — Long-term Vision

- [ ] Light mode / appearance toggle
- [ ] AI tone generator (Gemini + tone engine)
- [ ] Dual NAM via SDRAM probe
- [ ] NAM as pedal (trampoline mode)
- [ ] DaisySP plugin marketplace
- [ ] Smart practice companion (auto-suggest drum patterns by key/genre)

---

## 9. Technical Constraints

### 9.1 NO Stereo

The NUX Mighty Space (NGA-30W) hardware is **mono only**. Any stereo toggle, stereo output option, or ping-pong stereo delay requiring dual-channel output is **not feasible** on this hardware. Do not add, enable, or hint at stereo features in the UI.

### 9.2 Fixed Firmware Nodes

The signal chain is **not truly flexible**. The firmware has 13 fixed nodes (`WAH(0) · CMP(1) · EFX(2) · AMP/NAM(3) · EQ(4) · NG(5) · MOD(6) · DLY(7) · RVB(8) · CAB(9) · SR(10) · FX-A(11) · FX-B(12)`). The UI shows "add/remove blocks" but the underlying operation is **activate/bypass** a firmware node. The order of nodes in the chain is fixed by firmware — the "Optimize" button rearranges the user's view/understanding, but does not change firmware execution order.

Do **NOT** use `0x0D` with ≠ 9 IDs (shifts chain order → amp goes silent on V5).

### 9.3 Level Matching — Feasible [V1]

The MATCH LEVELS feature is achievable in V1:
1. App reads output level from NP page 8 while user plays each preset.
2. App stores `peakLevel[0..6]` per slot.
3. On MATCH LEVELS tap, app computes target level (median), calculates delta for each slot's `p[84]` (master volume, CC 73, range 0–100).
4. App iterates: PC to slot → write CC 73 → read back confirmation → store adjusted value.
5. Total time: ~7 BLE round trips (~2–3 seconds total at 20ms MTU).

Constraint: `p[84]` range is 0–100. If the normalization math would require > 100, clamp to 100 and warn: *"Some patches may still be louder; consider reducing those patches manually."*

### 9.4 NAM Protocol — Use Correct Framing

Before any BLE writes, the N-family framing bugs in `nam_protocol.dart` **must** be fixed (blockers B2–B4 in `EXECUTION-PLAN.md`). The existing builders emit wrong framing. Port the correct V5 N-family framing from:
`~/Guitar/.research/mighty-nam/app/lib/nam/nam_tone_client.dart`

### 9.5 Preset Byte Layout — Use Correct Offsets

`preset.dart` has wrong byte offsets (blocker B0 in EXECUTION-PLAN.md):
- Length: must be **128**, not 125
- Master volume: **p[84]**, not p[100]
- NAM marker: **p[125..127]**, not p[33]

Fix before any preset read/write operations.

### 9.6 Never-Do Rules (Protocol Safety)

From `SPACE-PLATFORM-REFERENCE.md §7`:
- **Never CC 29 or CC 30** — corrupts NAM marker
- **Never CC 23–28 out of range** (96/24/24/24/100/96) — all 6 revert to defaults
- **Never push cached preset after connect/reconnect** — re-read from amp
- **Never SysEx 0x0B B on V5** — clears NAM marker
- **Never `0x75 30 slot` as save on V5** — EEPROM-only, V5 recall ignores it
- **Never PC to empty slot** — `mpp_bank_clear` → amp goes silent
- **Never `NA 01` skipped after upload** — NL disarms listening; tuner also fails
- **Never bytes > 0x7F in SysEx payload** — MIDI data must be 7-bit; use pack7

---

## Appendix A — Firmware Node → EffectSlotType Mapping

| Firmware Node | Index | `EffectSlotType` |
|---|---|---|
| WAH | 0 | `wah` |
| CMP (Compressor) | 1 | `comp` |
| EFX (Drive/Modulation) | 2 | `efx` |
| AMP / NAM | 3 | `nam` |
| EQ | 4 | `eq` |
| NG (Noise Gate) | 5 | `gate` |
| MOD | 6 | `mod` |
| DLY | 7 | `delay` |
| RVB | 8 | `reverb` |
| CAB | 9 | `cab` |
| SR (Send/Return) | 10 | `sr` |
| FX-A | 11 | `fxa` |
| FX-B | 12 | `fxb` |

---

## Appendix B — Block Badge Type Mapping

| Loaded content type | Badge label | Badge color |
|---|---|---|
| TONE3000 NAM capture | `NAM` | `BossColors.blockColors['nam']` = sky blue |
| DaisySP overlay effect | `DSP` | `BossColors.glowBlue` |
| Stock NUX effect (firmware) | `STOCK` | `BossColors.textSecondary` |
| Empty / no capture | slot short name (e.g. `GATE`) | Per `BossColors.blockColors[slotType.name]` |

---

## Appendix C — Decisions Confirmed by User (2026-11-21)

All open questions have been resolved. No further clarification needed.

| # | Question | Decision |
|---|---|---|
| 1 | Bank strip slot names | ✅ Show short preset name under number, max ~6 chars |
| 2 | Looper visibility on SPCNAM01 | ✅ Hide Looper section entirely; metronome + drum patterns visible |
| 3 | Drums tab on SPCNAM01 | ✅ Show Drums tab; hide only the Looper section (not the whole tab) |
| 4 | Save to Phone — trigger | ✅ Explicit button tap only — never auto-save without user action |
| 5 | Patch Volume in collapsed state | ✅ Show compact inline patch volume fader in collapsed view |
| 6 | Category icons in block cards | ✅ `CustomPainter` — vector, in-code, no asset files needed |
| 7 | Global EQ V1 behavior | ✅ Show read-only sliders with a tooltip explaining V2 requirement |
| 8 | Drum pattern picker | ✅ `showModalBottomSheet` with scrollable `ListView` |
| 9 | Tuner placement | ✅ Small icon in the patch header bar (top of AMP screen), not in any chain block |
