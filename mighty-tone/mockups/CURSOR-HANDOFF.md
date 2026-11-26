# CURSOR-HANDOFF.md
# Space Tones — Design-Pass Handoff to Claude Code

> **Addressed to:** Claude Code running in a terminal  
> **Generated:** 2026-11-10  
> **Purpose:** Complete state handoff so the Flutter build can continue from where the design pass left off — no clarifying questions needed.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [What Was Done in This Design Pass](#2-what-was-done-in-this-design-pass)
3. [Design System Reference](#3-design-system-reference)
4. [Screen-by-Screen Inventory](#4-screen-by-screen-inventory)
5. [Desktop Responsive Pass Instructions (Next Task)](#5-desktop-responsive-pass-instructions-next-task)
6. [Flutter Build Handoff Notes](#6-flutter-build-handoff-notes)
7. [How to Run / Preview](#7-how-to-run--preview)
8. [Immediate Next Steps](#8-immediate-next-steps)

---

## 1. Project Overview

**App name:** Space Tones  
**Tagline:** NAM Amp Controller  
**Hardware target:** NUX Mighty Space guitar amplifier running custom firmware **SPCNAM01** (Neural Amp Modeler support, forked from NAMLNK29/mighty-nam)  
**Transport:** BLE MIDI  
**Flutter package (reference source):** `mighty_plug_manager` (Mightier Amp by Dian Iliev — open source, MIT, now unmaintained)  
**NAM captures:** hosted/discovered via TONE3000 service  

### Firmware Signal Chain (actual hardware reality)
```
Gate → Comp → FX_A → FX_B → Drive → [NAM MODEL] → Cab/IR → EQ → Mod → Delay → Reverb
                                         ↑ only this slot is a NAM capture
```
FX_A and FX_B are built-in DSP (Pitch, AutoWah, Chorus, Flanger, Phaser, Tremolo, Vibrato). All other effects are stock NUX DSP — **not** NAM captures. The mockup's 7-block chain (GATE → COMP → NAM → CAB → EQ → DLY → RVB) is a simplified view but accurate enough for the UI.

### BLE MIDI Protocol
- **Service UUID:** `03B80E5A-EDE8-4B33-A751-6CE34EC4C700`  
- **Characteristic UUID:** `7772E5DB-3868-4112-A1A9-F2669D106BF3`  
- Flutter package: `flutter_midi_command`  
- Protocol details: See [`docs/FIRMWARE-HANDOFF-V3.md`](../docs/FIRMWARE-HANDOFF-V3.md) and [`docs/MIGHTIER-APP-ANALYSIS.md`](../docs/MIGHTIER-APP-ANALYSIS.md) §6 (BLE Protocol) and §10 (Preset Byte Format).

### Figma References
- **Boss AE Component Library (source of all design tokens and assets):** https://www.figma.com/design/MhwDrjW6eFT61omf1OZNH1/Boss-AE---Guitar-Effects--Community---Copy-?node-id=1-889
- **FigJam IA / Information Architecture board:** https://www.figma.com/board/cxKl727sPUdqOulAwZ6A69/Untitled?node-id=25-2792

---

## 2. What Was Done in This Design Pass

### Who Did It
Cursor AI design agent, working entirely in a single-file HTML/CSS/JS mockup. No Flutter code was written in this pass.

### What Was Built
A single-file interactive mockup at **`mockups/index.html`** covering all 5 app screens as a **390 × 844 px phone canvas** (iPhone 14 form factor). The mockup is fully interactive: faders drag, nav tabs switch screens, the patch header collapses, signal chain blocks are selectable, and the drum machine responds to control input.

### Design Language
- **Clone source:** Boss AE Guitar Effects Figma community file, rebranded as "Space Tones."
- **Visual metaphor:** Physical guitar pedal enclosures — gradient metal housing, noise texture overlay, beveled borders, chrome footswitches, horizontal faders with tick marks, seven-segment LED displays, channel-switcher pills, illuminated stomp pads, LCD panels.
- **All Boss Figma assets** (PNGs + SVGs) downloaded into `mockups/assets/boss/`.

### 14 Design Feedback Items Applied (from DESIGN-CHANGELOG.md)

| ID | Area | What Was Done |
|----|------|---------------|
| F001 | Appbar — BLE indicator | Wrapped Bluetooth icon in `.ble-btn.connected` with teal glow ring + pulse animation; disconnected = greyscale + 30% opacity |
| F002 | Amp — Patch meta text | Changed slot display to uppercase `BANK A · SLOT N`; default is slot 3 (Mesa High Gain) |
| F003 | Amp — Action buttons | Replaced pill-btn grid with `.action-btn` icon-left pills (8 actions: Save, Mobile, Share QR, Load QR, Undo, Redo, More, Optimize); each has inline SVG icon |
| F004 | All modules — Enclosure depth | Module background gradient `#565d66 → #2e3035`, directional borders (light top/left, dark bottom/right), outer drop-shadow + inset shadow overlay via `::before` |
| F005 | All switchers | `.switcher` / `.sw-opt` recast as dark recessed Boss CHANNEL-style panels; active state = `#454850` background + teal LED glow |
| F006 | Amp — First module | Added `.mod-top-strip` with 5 `.mod-cap` chrome decorative rectangles at top of patch header module |
| F007 | Amp — Meters | Removed old separate LCD meter module; added narrow vertical bar meter columns (`.meter-col`) flanking the patch head — OUTPUT left, CPU right; color-coded green→yellow→red |
| F008 | Amp — Signal chain | Block size increased to 64 × 72 px; each block has LED, mini SVG face icon, and label; layout changed to zig-zag snake (row 1 L→R, row 2 R→L) with turn connectors; added `⇌ STEREO` toggle pill |
| F009 | Amp — FX Controls | Added `.fx-extra-params` section below faders: BOOST chrome footswitch (default ON) + MODE 3-state switcher (Clean / Crunch / Lead, default Crunch); both re-inject on each block selection |
| F010 | All screens — Bottom nav | Each nav item gets inline SVG icon (18 px) above label; active tab has `#454850` background, 1 px border, white icon/label, teal LED |
| F011 | Amp — Patch header | Added `.mod-collapse-btn` (22 px circle, chevron SVG, top-right absolute); `.mod-collapsible` wraps Vol fader + actions + switcher + bank strip with `max-height` CSS transition; default expanded |
| F012 | Patches — Switcher | `.sw-box` redesigned as dark inline column-flex cards (Active in Amp / Mobile Library); active = `#454850` + teal LED; pattern also applied to Drums mode switcher |
| F013 | All screens — Shadows | Modules: `0 6px 24px rgba(0,0,0,0.6), 0 2px 8px rgba(0,0,0,0.4)` + inset overlay; LCD panels: `inset 0 2px 8px rgba(0,0,0,0.8), 0 2px 6px rgba(0,0,0,0.5)`; fader tracks: `inset 0 2px 4px rgba(0,0,0,0.7)`; bank slot tiles and action buttons also updated |
| F014 | NAM screen — Categories | Replaced flat switcher with horizontally-scrollable `.seg-ctrl` (Amps / Cabs / Acoustic / Pedals); Amps shows sub-category accordion (American / British / High-Gain / Boutique); others show flat lists; accordion uses event delegation and survives innerHTML rebuilds |

### What Was NOT Done / Deferred

| Deferred Item | Notes |
|---------------|-------|
| Desktop responsive layout | **This is the next task — see Section 5** |
| Stereo A/B parallel chain layout | STEREO button toggles `.on` for visual feedback only; restructuring into two parallel rows requires full layout refactor |
| Patch detail view | Tapping a patch row in Patches screen does nothing beyond chevron display |
| TONE3000 download flow | NAM Library screen shows the TONE3000 button but it has no interaction |
| Firmware-not-compatible state | No warning screen for stock firmware detected |
| Tuner sub-page | Settings shows "440 Hz" label + chevron but no sub-page |
| Speaker EQ sub-page | Settings row present, no sub-page |
| USB Routing sub-page | Settings row present, no sub-page |
| Draggable EQ points on curve | EQ curve is a static SVG with 3 non-interactive circles |
| Beat animation (drum machine) | Drum pads illuminate on tap but there is no sequenced beat playback animation |
| Tone Generator tab (AI) | Not present in this mockup; planned as a 6th tab in the full Flutter app |
| Top-strip on all modules | F006 strip added only to the first module; smaller modules omitted to avoid clutter |

---

## 3. Design System Reference

### CSS Custom Properties (Tokens) — full `:root` inventory

| Token | Value | Semantic Role |
|-------|-------|---------------|
| `--page-bg` | `linear-gradient(130deg, rgb(114,124,133) 0%, rgb(46,50,55) 77.3%, rgb(43,47,52) 100%)` | Page / outside-phone background |
| `--screen-bg` | `linear-gradient(180deg, #2e3137 0%, #242a2f 100%)` | Phone canvas background |
| `--enc-top` | `#565d66` | Module enclosure gradient top |
| `--enc-bot` | `#2e3035` | Module enclosure gradient bottom |
| `--enc-border` | `#a2aab3` | Module default border color |
| `--outline` | `#5f656e` | General outline / rule color |
| `--chip` | `#3e4245` | Chip/tag base background |
| `--lcd` | `#292d30` | LCD panel background |
| `--lcd-dim` | `#484e53` | LCD inactive bar color |
| `--lcd-lit` | `#ffffff` | LCD active bar / text color |
| `--seg-bg` | `#373b40` | Seven-segment panel background |
| `--seg-lit` | `#eef2f5` | Seven-segment lit digit |
| `--seg-ghost` | `#6a747c` | Seven-segment unlit segment ghost |
| `--track` | `#373b40` | Fader track rail background |
| `--track-groove` | `#111622` | Fader center groove line |
| `--tick` | `#fbffff` | Fader tick mark color |
| `--pill-top` | `#616972` | Pill button gradient top |
| `--pill-bot` | `#565d66` | Pill button gradient bottom |
| `--pill-border` | `#a2a7b1` | Pill inner border |
| `--pill-ring` | `#dfdfdf` | Pill outer ring |
| `--pad-top` | `#5a6269` | Stomp pad gradient top |
| `--pad-bot` | `#4c5158` | Stomp pad gradient bottom |
| `--pad-border` | `#8c8f97` | Stomp pad border |
| `--recess` | `#2c2c2c` | Pad recess background |
| `--recess-border` | `#363a3f` | Pad recess border |
| `--recess-shadow` | `#191c22` | Pad recess inset shadow color |
| `--led` | `#04fdbf` | LED on — teal accent |
| `--led-off` | `#2c2d33` | LED off |
| `--led-row` | `#1af2c0` | Row LED on (lighter teal) |
| `--led-row-off` | `#687079` | Row LED off |
| `--line` | `#727a80` | Divider / rule line |
| `--text` | `#ffffff` | Primary text |
| `--text-dim` | `#9b9fa4` | Secondary / dim text |
| `--glow` | `#3388ff` | Stomp pad active glow (blue) |
| `--boss-dark` | `#1a1c1f` | Boss-style dark panel (switchers, nav) |
| `--boss-btn` | `#454850` | Boss-style active button background |
| `--boss-btn-border` | `#666a73` | Boss-style active button border |
| `--bank-1` | `#2ecc71` | Patch bank color 1 (green) |
| `--bank-2` | `#e67e22` | Patch bank color 2 (orange) |
| `--bank-3` | `#e74c3c` | Patch bank color 3 (red) |
| `--bank-4` | `#3498db` | Patch bank color 4 (blue) |
| `--bank-5` | `#1abc9c` | Patch bank color 5 (teal) |
| `--bank-6` | `#e91e8a` | Patch bank color 6 (pink) |
| `--bank-7` | `#9b59b6` | Patch bank color 7 (purple) |
| `--font` | `'Archivo', 'Helvetica Neue', Arial, sans-serif` | UI font stack |
| `--mono` | `'Share Tech Mono', ui-monospace, monospace` | Display/readout font stack |
| `--gutter` | `12px` | Screen horizontal padding |
| `--mod-pad` | `14px` | Module internal padding |
| `--mod-radius` | `22px` | Module border-radius |
| `--gap` | `12px` | Gap between modules |
| `--fsw-zoom` | `.52` | Chrome footswitch scale factor (`.fsw.sm` overrides to `.36`) |

### Major Component Classes

| Class | Visual Description |
|-------|--------------------|
| `.phone` | 390 × 844 px rounded-corner phone canvas; dark gradient bg; phone-frame box-shadow |
| `.module` | Pedal enclosure: gradient metal bg, directional borders, inset shadow `::before`, noise texture `::after` |
| `.mod-head` | Module header row: title left, kicker text right |
| `.mod-top-strip` / `.mod-cap` | Decorative chrome fader-cap strip (5 small chrome rectangles) |
| `.patch-module-core` | Flex row: left VU meter + center patch head + right CPU meter |
| `.meter-col` / `.meter-col-bars` | Vertical bar meter (16 segments); color-coded green→yellow→red |
| `.mod-collapsible` | `max-height` CSS transition wrapper for collapsible patch header content |
| `.mod-collapse-btn` | 22 px circular icon button; chevron rotates on collapse |
| `.appbar` | App header: wordmark left, BLE indicator + battery right |
| `.ble-btn.connected` | BLE icon with teal pulse-glow ring |
| `.fader` | 3-col grid: label (62 px) + draggable track + readout (46 px) |
| `.track` / `.rail` / `.handle` | Fader track: tick marks + inset rail + Boss rotated-handle image |
| `.readout` | Monospace LCD-style readout box |
| `.pill-btn` / `.pill` | Physical pill button: outer ring, gradient face |
| `.action-btn` | Icon-left pill button for patch actions (gradient, beveled border) |
| `.switcher` / `.sw-opt` | Dark recessed Boss CHANNEL switcher; options with LED indicators |
| `.sw-box` / `.sw-boxes` | Taller Boss-style toggle boxes (Patches lib mode, Drums mode) |
| `.seg-ctrl` / `.seg-btn` | Horizontally-scrollable segmented control (NAM categories, Drums mode) |
| `.cat-sub` / `.cat-sub-head` / `.cat-sub-body` | Accordion sub-category row (NAM Amps screen) |
| `.blk` / `.blk-face` / `.blk-label` | Signal chain block: 64 × 72 px stomp pad + mini SVG face + label |
| `.chain-grid` / `.chain-row.rtl` | Zig-zag chain layout: row 1 LTR, row 2 RTL |
| `.chain-turn` | SVG curved turn connector between zig-zag rows |
| `.stereo-btn` | Small pill toggle for stereo chain view |
| `.fsw` / `.fsw.sm` | Chrome footswitch (3-layer PNG/SVG stack + LED + label); `.sm` = 36% scale |
| `.knob` / `.knob.big` / `.knob.mini` | Rotary knob image with `.ind` rotation indicator |
| `.seg-panel` | Seven-segment display panel (dark rounded rect; JS-rendered SVG digits) |
| `.lcd` / `.lcd-bars` | LCD panel with bar-graph meter or text |
| `.lcd-big` / `.lcd-text` | Large and small monospace LCD text |
| `.pad-recess` / `.pad` | Stomp pad: recessed surround + gradient top pad; blue glow when `.on` |
| `.transport` | 3-col looper transport grid (Rec / Play+Dub / Undo) |
| `.list` / `.list-row` | Vertically-stacked list with hairline dividers |
| `.tag` | Small bordered LED+text tag (Device / Mobile) |
| `.appmenu` | Bottom nav bar: dark recessed Boss panel with 5 `.sw-opt` tabs |
| `.nav-icon` | 18 × 18 px inline SVG tab icon |
| `.led` / `.led.big` / `.led.on` | 9 px (13 px for `.big`) circular LED indicator |
| `.badge` | Small bordered text label (FX block name) |
| `.fx-extra-params` | BOOST + MODE controls section below FX faders |
| `.param-toggle` / `.param-3state` | BOOST footswitch column / MODE switcher column |
| `.scr` / `.scr.on` | Screen panel (`display:none` → `display:flex` when active) |
| `.screens` | Scrollable screen container (hides scrollbar) |

### Fonts

| Variable | Family | Loaded From |
|----------|--------|-------------|
| `--font` | Archivo (variable: wdth 62–125, wght 300–800) | Google Fonts CDN — `fonts.googleapis.com` |
| `--mono` | Share Tech Mono | Google Fonts CDN — `fonts.googleapis.com` |

The `<link>` tags use `preconnect` to both `fonts.googleapis.com` and `fonts.gstatic.com`.

### Boss Figma Assets Actually Used in index.html

| File | Type | Used For |
|------|------|----------|
| `imgBluetooth.svg` | SVG | BLE indicator icon in appbar |
| `imgEllipse18.png` | PNG | Chrome footswitch — **top cap** layer (angled, with lighting) |
| `imgEllipse19.svg` | SVG | Chrome footswitch — **base / ring** layer |
| `imgEllipse20.png` | PNG | Chrome footswitch — **shadow** layer (oversized, behind) |
| `imgEllipse47.png` | PNG | Tempo/Value **knob** image (big knob on Drums screen) |
| `imgGroup3.svg` | SVG | **Fader handle** (rotated 90° as horizontal slider thumb) |
| `imgGroup4.svg` | SVG | Looper **Rec / Undo** icon (zig-zag arrow symbol) |
| `imgGroup5.svg` | SVG | Looper transport line **left bracket** icon |
| `imgGroup6.svg` | SVG | Looper transport line **right bracket** icon (used mirrored via `scaleX(-1)`) |
| `imgPolygon3.svg` | SVG | Looper **Play** triangle icon (rotated 90° upright) |
| `imgVector36.svg` | SVG | Looper **Dub** overlay icon (used twice side-by-side) |
| `imgNoiseTexture.png` | PNG | Module enclosure **noise texture** overlay (`::after` pseudo-element, `soft-light` blend, 15% opacity) |

> All other files in `assets/boss/` (60+ additional SVGs) are present on disk from the Figma export but are **not referenced** in the current `index.html`. They are available for use in the desktop pass or Flutter build.

### Reference Screenshots

Annotated screen references are in `mockups/reference/`:
- `boss-ae-main.png` — Boss AE full main screen reference
- `boss-ae-components.png` — Boss AE component palette reference
- `boss-full-ui.png` — Full Boss AE UI reference
- `boss-ui-usage.png` — Boss AE UI usage reference

---

## 4. Screen-by-Screen Inventory

### Screen 1 — AMP (`#s-amp`)

**Sections:**

| Module / Section | Key Classes / IDs | Description |
|-----------------|-------------------|-------------|
| Patch Header Module | `#mod-patch-header`, `.mod-patch-header` | Collapsible; always-visible core + collapsible body |
| Always-visible core | `.patch-module-core`, `#meter-output-col`, `#meter-cpu-col` | Left VU (OUTPUT) + center patch nav (‹ tile name ›) + right VU (CPU) |
| Decorative strip | `.mod-top-strip`, `.mod-cap` × 5 | Chrome fader-cap rectangles at top of module |
| Collapse button | `#patch-collapse-btn`, `.mod-collapse-btn` | Chevron toggle; adds `.collapsed` to `#mod-patch-header` |
| Collapsible body | `#patch-collapsible`, `.mod-collapsible` | Patch Vol fader, 8 action buttons, bankmode switcher, bank strip |
| Patch Vol fader | `.fader[data-min=0][data-max=100]` | Draggable horizontal fader |
| Action buttons | `.actions`, `.action-btn` × 8 | Save, Mobile, Share QR, Load QR, Undo, Redo, More, Optimize |
| Bank mode switcher | `.switcher[data-switch=bankmode]` | Single / Whole Bank; Bank hides `#bank` when Single |
| Bank strip | `#bank` | 7 `.slot` tiles; slot 3 default active |
| Signal Chain Module | `#chain`, `.chain-grid` | Zig-zag GATE→COMP→NAM→CAB (row 1) + EQ→DLY→RVB→+ (row 2 RTL) |
| Stereo toggle | `#stereo-toggle`, `.stereo-btn` | Visual only; toggles `.on` class |
| FX Controls Module | `#fx` | Active block's faders + badge + ON/OFF footswitch + extra params |
| FX badge + name | `#fx-badge`, `#fx-name` | Updates on block tap |
| ON/OFF footswitch | `.fsw[data-toggle]` in `#fx` | Toggles `.on` |
| FX faders | `#fx-faders` | Injected by `showFx(k)` per selected block |
| EQ curve | `.eq-curve svg` | Only shown for EQ block; static SVG |
| EQ band switcher | `.switcher[data-switch=band]` | Low / Mid / High; only shown for EQ block |
| BOOST + MODE | `#fx-params-extra`, `.fx-extra-params` | Re-injected each block selection; BOOST footswitch + 3-state MODE |

**Interactive elements:**
- `‹ ›` arrows on patch head (no-op — cosmetic only)
- `.slot` tiles: click to change active patch + update cur-tile, cur-name, cur-meta
- `.mod-collapse-btn`: toggles patch header collapse
- Fader `.track`: pointer-drag to adjust value
- `.action-btn`: active press feedback only (no routing yet)
- `.sw-opt` in bankmode switcher: toggles bank strip visibility
- `.blk[data-k]`: selects block → calls `showFx(k)` to repopulate FX module
- `#stereo-toggle`: toggles `.on` (visual only)
- `.fsw[data-toggle]` in FX: toggles `.on`
- `#fx-params-extra` mode opts: mutual-exclusive `.on`

**Known gaps / deferred:**
- Patch navigation arrows (`‹ ›`) are non-functional
- Action buttons have no backend routing
- Stereo does not restructure chain into A/B parallel rows
- EQ curve circles are non-draggable
- CPU and OUTPUT meters are static (no live BLE data)
- BOOST/MODE inject-on-select works but state is lost between block switches

---

### Screen 2 — PATCHES (`#s-patches`)

**Sections:**

| Module / Section | Key Classes / IDs | Description |
|-----------------|-------------------|-------------|
| Library header | `.module` (first) | Patch Library title + "7 slots / bank A" kicker |
| Active/Mobile switcher | `.sw-boxes[data-switch=lib]`, `.sw-box` × 2 | Active in Amp / Mobile Library toggle |
| Patch list | `#patch-list` | 7 `.list-row` items (number + color tile + QR icon + name/meta + chevron) |

**Interactive elements:**
- `.sw-box` Active / Mobile: mutual-exclusive toggle
- Patch list rows: tap does nothing (chevron present, no routing)

**Known gaps / deferred:**
- Patch detail view on row tap
- Mobile Library content (would need different data source)
- Search / filter

---

### Screen 3 — NAM LIBRARY (`#s-nam`)

**Sections:**

| Module / Section | Key Classes / IDs | Description |
|-----------------|-------------------|-------------|
| Storage header | `.module` (first), `.lcd` | TONE3000 button + LCD showing 7/14 slots, 364/728 KB, mobile count |
| LCD bar graph | `.lcd-bars[data-level=0.5]` | 44-segment storage fill bar |
| Category module | `#nam-cat-module` | Segmented control + dynamic content area |
| Segmented control | `#cat-seg`, `.seg-ctrl`, `.seg-btn` × 4 | Amps / Cabs / Acoustic / Pedals (horizontal scrollable) |
| Dynamic content | `#cat-content` | Accordion for Amps; flat `.list` for others |
| Amps accordion | `.cat-accordion`, `.cat-sub` × 4 | American / British / High-Gain / Boutique with expand/collapse |
| Flat list (others) | `.list`, `.list-row` | Rows with LED+tag (Device/Mobile) + chevron |

**Interactive elements:**
- `.seg-btn`: selects category → rebuilds `#cat-content` via `buildNamContent(cat)`
- `.cat-sub-head`: taps to expand/collapse accordion; uses event delegation on `#cat-content`
- TONE3000 `.pill-btn`: no interaction (deferred)
- Flat list rows: no interaction (chevron present)

**Known gaps / deferred:**
- TONE3000 download flow (button present, no action)
- Delete / offload effects interaction
- Download progress states

---

### Screen 4 — DRUMS & LOOP (`#s-drums`)

**Sections:**

| Module / Section | Key Classes / IDs | Description |
|-----------------|-------------------|-------------|
| Mode switcher | `.sw-boxes[data-switch=dmode]` | Drums / Metronome / Looper Only |
| BPM display | `#bpm-seg`, `.seg-panel` | Seven-segment digit display, default 120 |
| Tempo knob | `#tempo-knob`, `.knob.big` | Boss knob image with rotation indicator |
| BPM control row | `[data-bpm]` buttons | −5, −1, TAP, +1, +5 pill buttons |
| Drum Machine module | `#drum-mod` | Style picker LCD + Volume/Bass/Mid/Treble faders |
| Style picker | `#style-name`, `[data-style]` arrows | Cycles through 6 drum styles |
| Drum faders | `.faders` in `#drum-mod` | Volume 75, Bass 60, Mid 50, Treble 55 |
| Metronome module | `#metro-mod` (hidden by default) | Click footswitch + beat switcher (1/2/3/4) + Click Vol fader |
| Looper module | `.module` (last) | Waveform LCD + transport + tr-line + Loop Vol fader |
| Waveform | `#wave`, `.lcd-bars` | 56-bar waveform display (23 lit = playhead position) |
| Transport | `.transport` | Rec / Play+Dub / Undo stomp pads |

**Interactive elements:**
- `.sw-box` mode buttons: show/hide `#drum-mod` / `#metro-mod`
- `[data-bpm]` buttons: adjust `bpm` var, update seg display + knob rotation (TAP is no-op)
- `[data-style]` arrows: cycle drum styles, update `#style-name`
- `[data-pad]` stomp pads: toggle `.on` (illuminate pad)
- `.sw-opt` in `#beats`: mutual-exclusive beat selection
- `.fsw[data-toggle]` (Metronome Click): toggles `.on`
- Faders: all draggable

**Known gaps / deferred:**
- TAP tempo: button present, no tempo detection logic
- Beat animation: no sequencer playback
- Smart Drummer: not feasible without firmware support
- Looper transport: BLE latency would be a real concern for Rec timing

---

### Screen 5 — SETTINGS (`#s-settings`)

**Sections:**

| Module / Section | Key Classes / IDs | Description |
|-----------------|-------------------|-------------|
| Firmware banner | `.module > .lcd` (first) | Green LED + `SPCNAM01` large text + "NAM FIRMWARE ACTIVE · 7 CAPTURES" |
| Device module | `.module` (Device) | Connection status + firmware version + battery bar |
| Battery bar | `.lcd-bars[data-level=0.65]` | 14-segment bar at 65% |
| Audio module | `.module` (Audio) | Tuner / Speaker EQ / USB Routing / Delay Unit switcher |
| Delay Unit switcher | `.switcher[data-switch=du]` | MS / BPM toggle |
| App module | `.module` (App) | Appearance Dark/Light + Keep Screen On + MIDI Controllers + Version |
| Appearance switcher | `.switcher[data-switch=ap]` | Dark / Light toggle (visual only) |
| Keep Screen On | `.fsw.sm[data-toggle]` | Small footswitch toggle (default on) |

**Interactive elements:**
- Delay Unit switcher: MS / BPM mutual-exclusive
- Appearance switcher: Dark / Light mutual-exclusive (no actual theme change)
- Keep Screen On footswitch: toggles `.on`
- Tuner / Speaker EQ / USB Routing / MIDI Controllers: chevron rows with no routing

**Known gaps / deferred:**
- Tuner sub-page
- Speaker EQ sub-page
- USB Routing sub-page
- Firmware-not-compatible warning state
- Light mode theme implementation
- Actual BLE disconnect/reconnect UI

---

## 5. Desktop Responsive Pass Instructions (Next Task)

### Goal
Add a desktop/tablet layout at `≥768px` (tablet) and `≥1024px` (full desktop density) that feels like a **native desktop app**, not a scaled-up phone. The Boss design language, all tokens, and all component styles stay exactly the same — only layout and density change.

### How to Run During This Pass
```bash
cd /Users/saket.gaikwad/Guitar/mighty-tone/mockups
python3 -m http.server 8765
# Open: http://localhost:8765/index.html
```

### Layout Strategy

#### Current mobile layout
- `.phone` is a fixed 390 × 844 px centered canvas.
- Body centers it on the page background.

#### Desktop layout approach (do NOT scale the phone canvas)
At `≥768px`, break out of the phone canvas model:

1. **Replace `.phone` constraints** — at `≥768px`, `.phone` should become `width:100%; height:100vh; border-radius:0; box-shadow:none; display:grid`.
2. **Sidebar navigation** — move `.appmenu` from bottom to a left sidebar (`width:220px`; vertical tab list instead of horizontal icon-row).
3. **Main content area** — becomes a flex/grid region to the right of the sidebar.
4. **Multi-column layouts per screen:**
   - **Amp screen:** Patch header + Signal Chain = left column (`~380px`); FX Controls = right column (remaining width). The two columns are side-by-side.
   - **Patches screen:** Patch list fills right panel; header/switcher stays top of the panel.
   - **NAM screen:** Category segmented control + accordion stays full-width but items get more breathing room.
   - **Drums screen:** BPM + Drum Machine side-by-side; Looper below spanning full width.
   - **Settings screen:** Two-column settings rows at `≥1024px` (Audio left, App right); Device and Firmware banner span full width.
5. **Statusbar + island** — hide `.statusbar` and `.island` at desktop (they are phone-only chrome).
6. **Click targets** — increase module padding from `--mod-pad: 14px` to `18–20px`; fader height can grow from 40px to 56px for mouse use.
7. **Information density** — the sidebar can show patch name + firmware status below the nav links.

#### CSS approach
Add at the bottom of `<style>` (do not change mobile styles):
```css
@media (min-width: 768px) { ... }
@media (min-width: 1024px) { ... }
```

#### Do NOT change
- Any CSS custom property value in `:root`
- Any component class visual style (`.module`, `.fsw`, `.fader`, etc.)
- Any JavaScript logic
- The `assets/boss/` asset paths

### Desktop Sidebar Nav Sketch
```
┌────────────────────────────────────────────────────┐
│  Space Tones              [BLE ●] [65%]            │  ← appbar (top bar on desktop)
├──────────┬─────────────────────────────────────────┤
│ AMP   ●  │  [Patch Header Module]  [FX Controls]   │
│ PATCHES  │                                         │
│ NAM      │  [Signal Chain Module]                  │
│ DRUMS    │                                         │
│ SETUP    │                                         │
└──────────┴─────────────────────────────────────────┘
```

---

## 6. Flutter Build Handoff Notes

### Visual Source of Truth
`mockups/index.html` is the definitive visual reference for the Flutter build. The Flutter UI should match it pixel-for-pixel on mobile, then apply the desktop layout described in Section 5.

### HTML Component → Flutter Widget Mapping

| HTML Class / Element | Flutter Widget | Notes |
|---------------------|----------------|-------|
| `.module` | `PedalModule` (custom) | `Container` with gradient `BoxDecoration`, directional borders, inner shadow overlay, noise texture `ShaderMask` or `ImageFiltered` |
| `.fader` / `.track` / `.handle` | `FaderWidget` (custom) | `GestureDetector` on `Stack`; handle is `imgGroup3.svg` rotated 90° |
| `.readout` | `ReadoutBox` (custom) | Monospace `Text` in dark `Container` with `BoxDecoration` inset shadow |
| `.switcher` / `.sw-opt` | `BossSwitcher` (custom) | `Row` of `BossOption` tiles; uses `ChangeNotifier` or `ValueNotifier` |
| `.sw-box` | `BossToggleBox` (custom) | Column-flex tile, same theming as `BossOption` |
| `.seg-ctrl` / `.seg-btn` | `SegmentedPillControl` (custom) | Horizontal `ListView` of pill buttons |
| `.fsw` / `.fsw.sm` | `ChromeFootswitchWidget` (custom) | `Stack` of 3 `Image` layers (`imgEllipse20.png`, `imgEllipse19.svg`, `imgEllipse18.png`) + `GestureDetector` |
| `.knob` / `.knob.big` | `KnobWidget` (custom) | `Image` + `Transform.rotate` for indicator |
| `.seg-panel` + JS `seg()` | `SevenSegmentDisplay` (custom) | Canvas draw or SVG-based digit renderer |
| `.lcd` | `LcdPanel` (custom) | `Container` with inset `BoxShadow` + `BoxDecoration` |
| `.lcd-bars` | `LcdBarGraph` (custom) | `Row` of thin `Container` bars; lit/dim per level |
| `.meter-col` / `.meter-col-bars` | `VuMeterColumn` (custom) | `Column` with `Flexible` segments; color-coded green→yellow→red |
| `.blk` / `.blk-face` | `ChainBlock` (custom) | Stomp pad (`PedalModule` variant) + `SvgPicture` face + label |
| `.chain-grid` | `SignalChainGrid` (custom) | `Column` of LTR/RTL `Row`s with turn connectors |
| `.pad-recess` / `.pad` | `StompPadButton` (custom) | Recessed `Container` + gradient inner pad + `GestureDetector`; blue glow when active |
| `.list` / `.list-row` | `PedalListTile` (custom) | `ListView` with `Divider`; tile has optional LED, value, chevron |
| `.appmenu` | Sidebar nav (desktop) / Bottom nav (mobile) | `NavigationRail` or `NavigationBar`; use Boss dark theme |
| `.nav-icon` SVG | `SvgPicture` from `flutter_svg` | Inline SVG icons; active/inactive color via `ColorFilter` |
| `.led` | `LedIndicator` (custom) | `Container` circle with `BoxShadow` glow when on |
| `.action-btn` | `ActionPillButton` (custom) | Gradient `ElevatedButton` with leading `SvgPicture` icon |
| `.pill-btn` / `.pill` | `PillButton` (custom) | `Container` with ring border + gradient inner face |
| `.badge` | `FxBadge` (custom) | Small `Container` with border-radius and border |
| `.ble-btn.connected` | `BleStatusIndicator` (custom) | Icon + animated `Container` glow ring |

### Key Protocol / Architecture References

| Topic | File |
|-------|------|
| BLE MIDI protocol (CC, PC, SysEx) | `docs/FIRMWARE-HANDOFF-V3.md` |
| Preset byte format, signal chain byte map | `docs/MIGHTIER-APP-ANALYSIS.md` §6, §9, §10 |
| MIDI CC map | `docs/MIGHTIER-APP-ANALYSIS.md` §11 |
| NAM firmware extensions (SPCNAM01) | `docs/MIGHTIER-APP-ANALYSIS.md` §13 |
| Feature feasibility notes | `docs/FEASIBILITY-ANALYSIS.md` |
| Flutter widget catalog from Mightier Amp source | `docs/MIGHTIER-APP-ANALYSIS.md` §14 |
| State management pattern | `docs/MIGHTIER-APP-ANALYSIS.md` §3 (singletons + ChangeNotifier) |

### Flutter Package Recommendations
```yaml
dependencies:
  flutter_midi_command: ^0.5.0   # BLE MIDI transport
  flutter_svg: ^2.0.0            # Boss SVG assets
  provider: ^6.0.0               # State management (upgrade from Mightier's singletons)
  shared_preferences: ^2.0.0    # Persist user prefs
  path_provider: ^2.0.0         # Patch JSON storage
```

---

## 7. How to Run / Preview

### Local preview server
```bash
# Start server (if not already running)
cd /Users/saket.gaikwad/Guitar/mighty-tone/mockups
python3 -m http.server 8765

# Open in browser
open http://localhost:8765/index.html
```

The server binds to `localhost:8765`. It **must be run from the `mockups/` directory** so that `assets/boss/` relative paths resolve correctly.

### Screen navigation
- Use the bottom tab bar to switch between the 5 screens.
- Append `#amp`, `#patches`, `#nam`, `#drums`, or `#settings` to the URL to deep-link on load.
- Append `?tall` to the URL to disable the fixed phone canvas height (useful for inspecting full scroll height).

### Files
| Path | Description |
|------|-------------|
| `mockups/index.html` | **Current canonical mockup** (1193 lines) |
| `mockups/index.v1.html` | Backup of pre-design-pass version |
| `mockups/assets/boss/` | 72 Boss Figma assets (PNGs + SVGs) |
| `mockups/reference/` | 4 reference screenshots from Boss AE Figma |
| `mockups/screens/` | Screenshots of all 5 screens |
| `mockups/DESIGN-CHANGELOG.md` | All 14 feedback items with implementation notes |
| `mockups/DESIGN-FEEDBACK.md` | Live feedback file (currently empty — session 2026-11-10) |
| `docs/FIRMWARE-HANDOFF-V3.md` | BLE protocol + firmware command reference |
| `docs/MIGHTIER-APP-ANALYSIS.md` | Full reverse-engineering of Mightier Amp Flutter app |
| `docs/FEASIBILITY-ANALYSIS.md` | Feature feasibility table (39 features, effort + risk) |

---

## 8. Immediate Next Steps for Claude Code

1. **Read this document** (you're doing that now).

2. **Preview the mockup** — open `http://localhost:8765/index.html` and click through all 5 screens. Use `?tall` to see full scroll height per screen. Use `#nam`, `#drums`, etc. in the URL hash to deep-link.

3. **Apply the desktop responsive pass** (Section 5):
   - Add `@media (min-width: 768px)` and `@media (min-width: 1024px)` blocks at the bottom of the `<style>` tag in `index.html`.
   - Convert the fixed phone canvas to a full-viewport grid layout.
   - Move the bottom `.appmenu` into a left sidebar at `≥768px`.
   - Implement multi-column layouts per screen as described in Section 5.
   - Do not change any CSS custom property values or component styles.
   - After implementing, check each screen at 768, 1024, and 1440 px viewport widths.

4. **Check `DESIGN-FEEDBACK.md`** after the desktop pass for any additional user feedback to apply.

5. **When the user says "apply design to Flutter":**
   - Use `index.html` as the visual source of truth.
   - Start with the custom widget layer (Section 6 widget mapping table).
   - Implement mobile layout first (390 × 844 px), then desktop (`NavigationRail` + multi-column).
   - Refer to `docs/FIRMWARE-HANDOFF-V3.md` for all BLE MIDI protocol details.
   - Refer to `docs/MIGHTIER-APP-ANALYSIS.md` for state management patterns, preset format, and CC map.

---

*End of handoff document. All information above was extracted directly from the current source files as of 2026-11-10.*
