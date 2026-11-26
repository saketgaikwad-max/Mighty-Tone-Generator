# Design Changelog — Space Tones Mockup

All 14 feedback items applied in a single pass to `index.html` on 2026-11-10.

---

## F001 · Bluetooth BLE Indicator [Amp – Appbar]
- Wrapped `imgBluetooth.svg` in `.ble-btn.connected` container.
- Connected state: circular glow ring via `::before` with `border: 1.5px solid rgba(4,253,191,0.75)` and `box-shadow` halo in `#04FDBF`. Subtle pulse animation.
- Disconnected state: `opacity:0.3; filter:grayscale(1)`.
- Default: **connected**.

## F002 · Patch Meta Text [Amp – Patch Header]
- Changed initial meta to uppercase: `BANK A · SLOT 3` matching the design reference (slot 3 Mesa High Gain selected by default).
- Bank slot `onclick` now writes `BANK A · SLOT ${i+1}` (uppercase, no "Edited" suffix).

## F003 · Action Buttons with Icons [Amp – Actions Grid]
- Replaced `.pill-btn` layout with `.action-btn` horizontal pill (icon-left).
- Inline SVG icons for all 8 actions: Save (download arrow), Mobile (phone+arrow), Share QR (QR grid), Load QR (QR + scan line in `#04FDBF`), Undo (curved arrow), Redo (curved arrow), More (3 dots), Optimize (wand+sparkle).
- Buttons use gradient `#616972 → #565d66`, top-highlight border, `box-shadow: 0 2px 4px rgba(0,0,0,0.5)`.

## F004 · Module Enclosure Depth [All Modules]
- Module background gradient: `#565d66 → #2e3035` (was flat).
- Border: highlight on top/left (`rgba(255,255,255,0.22/0.14)`), dark on bottom/right.
- Outer drop-shadow: `0 6px 24px rgba(0,0,0,0.6), 0 2px 8px rgba(0,0,0,0.4)`.
- `::before` inset shadow: `inset 0 4px 16px rgba(0,0,0,0.5)` on all sides.

## F005 · Single/Whole Bank Switcher — Boss CHANNEL Style [All Switchers]
- `.switcher` recast as dark recessed panel: `background:#1a1c1f; border:1px solid #50535a; inset shadow`.
- `.sw-opt`: dark pill with 1px border, `border-radius:8px`. Active: `background:#454850`, white text, green LED glow.
- Inactive: `color:#5a5d62`, dark LED.
- Applied uniformly to **all** `.switcher` and `.sw-opt` elements throughout the file (bankmode, band, beats, du, ap).

## F006 · Top Detail Strip [Amp – First Module]
- Added `.mod-top-strip` with 5 `.mod-cap` elements at the top of the first module.
- Each cap: `width:5px; height:14px; border-radius:2px`, gradient `#f0f4f8 → #c2c8d0`, drop + inner highlight shadow.

## F007 · Output + CPU Meters → Side VU Strips [Amp – First Module]
- Removed the separate second module (old Patch Vol + meters module).
- Patch Vol fader moved into the first module's collapsible body.
- Both LCD meters replaced by narrow vertical bar meter columns (`.meter-col`) flanking the patch head: OUTPUT on left, CPU on right.
- Bars use `flex-direction:column-reverse` (grow from bottom). Color-coded: green → yellow (>66%) → red (>82%).
- In collapsed state these side meters remain the only live-feedback elements visible.

## F008 · Signal Chain — Bigger Blocks, Zig-Zag, Stereo Button [Amp – Chain]
- Block size increased to `64×72px` (from ~52×56px).
- Each block now shows: LED top-right, block face SVG (40×30px dark rect with mini icon), block name label.
- Block face SVGs per unit: GATE (gate waveform), COMP (curve), NAM (teal waveform), CAB (speaker cone), EQ (bar chart), DLY (clock circles), RVB (reverb waves).
- Layout changed to zig-zag snake: row 1 L→R (GATE COMP NAM CAB), row 2 R→L (EQ DLY RVB +), connected by turn arrows.
- Added `⇌ STEREO` toggle pill in the module header (toggles `.on` class).

## F009 · FX Controls — Boolean Toggle + 3-State Mode [Amp – FX Panel]
- Added `.fx-extra-params` section below faders in `showFx()`.
- **BOOST**: chrome footswitch (`imgEllipse*.png/svg`) with LED, default ON.
- **MODE**: 3-option Boss switcher row (Clean / Crunch / Lead), default Crunch.
- Both are interactive and re-wired each time a chain block is selected.

## F010 · Bottom App Nav — Icons + Active Highlight [All Screens]
- Each nav item now has an inline SVG icon (18px) above the label.
  - AMP: amp enclosure with speaker circle and input jacks
  - PATCHES: 2×2 grid of squares
  - NAM: neural waveform polyline
  - DRUMS: drum shell with sticks
  - SETUP: gear/cog with spokes
- Active tab: `background:#454850; border:1px solid #666a73`, white icon + label, green LED glow.
- Inactive: transparent background, dim grey icon + label.
- Nav container styled as a Boss hardware selector panel.

## F011 · Collapsible Patch Header [Amp – First Module]
- Added `.mod-collapse-btn` (absolute top-right, `z-index:4`): 22px circular button with chevron SVG.
- `.mod-collapsible` wraps: Patch Vol fader + actions + switcher + bank strip. Uses `max-height` transition (`0.35s ease-in-out`).
- When `.collapsed` class applied: `max-height:0; overflow:hidden`. Chevron rotates -90°.
- Collapsed state shows: decorative strip + side meters + patch head row (~100px tall).
- Default: **expanded**.

## F012 · Patches Switcher — Boss Button Style [Patches Screen]
- `.sw-box` redesigned: `background:var(--boss-dark); border:1px solid #50535a; border-radius:10px; flex-column`.
- Removed the old absolute-positioned floating chip label; chip is now inline.
- Active: `background:#454850`, white chip text, green LED glow `0 0 8px rgba(4,253,191,0.75)`.
- Same pattern applied to all `.sw-boxes` instances (Patches lib, Drums dmode).

## F013 · Global Shadows [All Screens]
- **Modules**: `box-shadow: 0 6px 24px rgba(0,0,0,0.6), 0 2px 8px rgba(0,0,0,0.4)` + inset shadow overlay.
- **LCD panels**: `box-shadow: inset 0 2px 8px rgba(0,0,0,0.8), 0 2px 6px rgba(0,0,0,0.5)`.
- **Fader track rail**: `box-shadow: inset 0 2px 4px rgba(0,0,0,0.7)`.
- **Readout LCD boxes**: `box-shadow: inset 0 2px 8px rgba(0,0,0,0.8), 0 2px 6px rgba(0,0,0,0.5)`.
- **Action buttons**: `box-shadow: 0 2px 4px rgba(0,0,0,0.5)`.
- **Bank slot tiles**: `box-shadow: inset highlight + 0 3px 10px rgba(0,0,0,0.5)`.
- **Vertical meters**: `box-shadow: inset 0 2px 8px rgba(0,0,0,0.8)`.

## F014 · NAM Category — Segmented Control + Sub-Category Accordions [NAM Screen]
- Replaced `div.switcher[data-switch=cat]` with horizontally-scrollable `.seg-ctrl`.
- Each `.seg-btn`: dark pill, hover/active uses `background:#454850; border-color:#fff`.
- Dynamic `#cat-content` area:
  - **AMPS**: sub-category accordion (American / British / High-Gain / Boutique), each row tap-to-expand.
  - **CABS / ACOUSTIC / PEDALS**: flat list view.
- Accordion toggle via event delegation (survives innerHTML rebuilds).
- Same segmented pill style applied to Drums mode switcher.

---

## Partial / Notes
- **F008 stereo split**: toggling the STEREO button adds `.on` to the button for visual feedback but does not restructure the chain into A/B parallel rows — that would require a full layout refactor; placeholder is in place.
- **F006 optional "all modules"**: decorative top strip added to first module only; adding to every module would clutter the smaller utility modules.
