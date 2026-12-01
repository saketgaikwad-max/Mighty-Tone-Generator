# PARAM EQ (PEQ) — Touch Interaction Model

Status: design spec, v1 (2026-12-01). Prototype: `mighty-tone/mockups/peq-mockup.html`.
Scope: the EQ editor shown in the AMP screen's lower panel when the EQ chain block (block 5, firmware node 4) is selected. No Flutter code yet.

Firmware basis: `docs/SPACE-PLATFORM-REFERENCE.md` (PEQ row, "EQ type 5") describes a **planned** firmware mod: 4 bands × (freq, gain, Q) = 12 bytes at `p[36..47]`, each 0..100. Frequency is log 20 Hz–20 kHz, gain is ±12 dB (50 = 0 dB), and Q is log 0.3–10. Values are sent live with CC 4 = 5 and CC 31–42, and saved with NS op2. This spec follows the product brief, which adds filter types and Q 0.1–10. Section G lists where the two disagree.

---

## 0. Terms

| Term | Meaning |
|---|---|
| Band | One of exactly 4 firmware filter slots (B1–B4). Always exists in the preset. |
| Node | The on-screen handle for an *enabled* band. |
| Enabled / removed | A removed band stays in its slot. It is flat (0 dB, contributes nothing) and remembers its last settings for restore. |
| Selected band | At most one. Its controls show below the spectrum. |
| Spectrum | The 393 × 220 pt plot area (full-bleed, `#111622`). |

Band colours are fixed per slot: B1 `#3498DB` blue, B2 `#E67E22` orange, B3 `#2ECC71` green, B4 `#9B59B6` purple (all from `BossColors`).

---

## A. Node lifecycle

| Action | Trigger | Result | Feedback |
|---|---|---|---|
| **Add** | Tap an empty part of the spectrum while **no band is selected** | The first removed slot is enabled at the tapped frequency and gain, as Bell with Q 1.0, and becomes selected. | Light haptic. The node animates in at 1.0×. |
| Add (alt) | Tap `+` in the selector row, or tap a removed band's dashed tab | Restores that slot with its remembered settings (or the default for that slot) and selects it. | Light haptic |
| Add when full | Tap empty spectrum with nothing selected and 4 bands enabled | Nothing is added. | Toast: "All 4 bands in use — long-press a node to remove one". Warning haptic. `+` is grey with the label "MAX 4". |
| **Select** | Tap a node (hit radius 24 pt), or tap its tab | Selects the band. Its controls appear below. | Selection haptic. White 2 pt ring on the node and tab. |
| **Deselect** | Tap empty spectrum while a band is selected | Clears the selection. The controls stay in place but dim to 38% and become inert, so the layout doesn't jump. | Hint changes to "tap a node or tab" |
| **Delete** | Long-press a node for 520 ms without moving more than 6 pt | Removes the band (it goes flat). If the band was selected, the selection clears. | A red progress ring draws around the node from 160 ms to 520 ms, then a success haptic. Toast: "Band N removed · UNDO" (4 s). |
| Delete (alt) | Tap the `×` badge on the selected band's tab | Same as long-press | Same toast with UNDO |
| Reset gain | Double-tap a node (two taps within 320 ms) | Gain goes to 0 dB. Frequency, Q and type are kept. | Medium haptic |
| Reset all | `RESET` button | All 4 bands are enabled, set to 0 dB, type Bell. Frequency and Q are kept. | Toast with UNDO |

Rules:
- Tap on empty spectrum is state-dependent. If a band is selected, the tap deselects it. If not, the tap adds a band. So "tap, tap" on empty space always adds, and a stray tap never creates a node while you are editing.
- Every destructive action (delete, reset) is undoable from the toast. Toast actions also go onto the global AMP undo stack (depth 50, `amp_state.dart`).
- Removing a band never reorders slots. B3 stays green whether or not B2 exists.

---

## B. Per-node gestures on the spectrum

All gestures start on pointer-down inside the spectrum rectangle (see C).

| Gesture | Effect | Mapping | Live readout |
|---|---|---|---|
| **One-finger drag on a node**, horizontal component | Frequency | Log: `f = 20 · 1000^(x_norm)` | Floating chip 26 pt above the finger: `3.50 kHz · +4.0 dB` |
| **One-finger drag on a node**, vertical component | Gain (up = boost) | Linear: ±15 dB display range, clamped to ±12 dB | Same chip |
| **Two-finger pinch** (anywhere in the spectrum while a band is selected) | Q of the selected band | `Q = Q₀ · d₀ / d`. Spreading the fingers widens the bell and lowers Q. Pinching them together narrows the bell and raises Q. | Chip: `Q 2.0` |
| Tap the filter-type pill (below) | Filter type | — | The curve updates in the same frame |

Detail rules:
- **Free 2D drag.** Frequency and gain move together; there is no axis lock. Axis lock was rejected because guitarists sweep "up and to the right" constantly (see F).
- **Relative drag.** On pointer-down, store the offset between the finger and the node centre, and apply movement relative to it. The node never jumps to sit under the finger.
- **Drag slop: 6 pt.** Moving less than 6 pt counts as a tap or long-press. Moving more cancels the long-press timer.
- **Bands without gain (LP, HP, Notch).** The node sits on the 0 dB line and vertical drag is ignored; only frequency moves. The gain fader is disabled and shows `—`.
- **Pinch target.** Pinch adjusts the *selected* band. It doesn't need both fingers on a 24 pt node, which is impossible on a phone. If nothing is selected, pinch does nothing. When a second finger lands it cancels any one-finger drag in progress, and the node does not snap back.
- **Clamping.** Frequency 20–20 000 Hz, gain −12…+12 dB, Q 0.1–10. At a limit the node stops and a light rigid haptic fires once per contact.
- **Gain detent at 0 dB.** The gain fader snaps to 0 within ±0.15 dB, and a selection haptic fires when the value crosses 0. Spectrum drags have no detent, so smooth sweeps stay smooth.
- **Firmware rate.** During a drag, coalesce outgoing CC writes to at most about 30 Hz per band and always send the final value on lift. The curve redraws every frame regardless of transmit rate.

---

## C. Scroll conflict prevention

The AMP screen scrolls vertically, and the spectrum sits in the middle of that scroll view.

**Decision rule (unchanged from the brief):**
- If a pointer goes down **inside** the spectrum rectangle, the spectrum owns the whole gesture (drag, pinch, tap, long-press). The page does not scroll, even if the finger later leaves the rectangle.
- If a pointer goes down **outside**, scrolling works as normal. Dragging *into* the spectrum mid-scroll keeps scrolling.

**Recommended implementation (differs from the brief; needs confirmation):**

The brief proposes `GestureDetector(behavior: HitTestBehavior.opaque)` plus `ScrollController.jumpTo(current)` to freeze scrolling. I recommend against making that the mechanism:
- It doesn't stop the gesture arena. The parent `Scrollable`'s vertical-drag recognizer accepts after `kTouchSlop` (18 px). A pan recognizer needs `kPanSlop` (36 px). So on any mostly-vertical gain drag the scroll view wins and the spectrum gets nothing.
- `jumpTo` called during a fling or overscroll animation produces visible jitter.

Instead:
1. Wrap the spectrum in a `RawGestureDetector` with a single **eager `ScaleGestureRecognizer` subclass** that calls `resolve(GestureDisposition.accepted)` in `addAllowedPointer`. It wins the arena on pointer-down, so the `Scrollable` never starts. Scale is a superset of pan: `pointerCount == 1` is a drag and `2` is a pinch. Flutter asserts if Pan and Scale recognizers are both put on one detector.
2. Handle tap, double-tap and long-press inside that recognizer's callbacks (timers plus slop), not with separate recognizers. Separate recognizers would re-enter the arena.
3. As a belt-and-braces fallback, on pointer-down in the spectrum set a `ValueNotifier<bool>` that switches the page to `NeverScrollableScrollPhysics`, and restore it on the last pointer-up or cancel. Use `jumpTo` only if a fling is already in progress at pointer-down, to stop it.
4. The horizontal faders below the spectrum use horizontal-drag recognizers only, so a vertical swipe that starts on a fader still scrolls the page. The prototype does the same with `touch-action: pan-y`.

Web prototype equivalent: the spectrum has `touch-action: none` and uses pointer capture.

---

## D. Visual feedback

| Element | Spec |
|---|---|
| Node handle | 24 pt circle filled with the band colour, band number (1–4) in `#111622`, 6 pt drop shadow. Hit target 48 pt (24 pt radius). |
| Selected node | White 2 pt ring. Drawn last, so it is always on top. |
| Active (dragging or pinching) | Scales to 1.3× with an ease of about 120 ms, plus a 9 pt halo at 18% of the band colour. |
| Long-press progress | Red `#E74C3C` 3 pt arc around the node, filling from 160 ms to 520 ms. |
| Combined response | Teal `#04FDBF`, 2 pt stroke, glow (8 pt blur at 65%). Redrawn every frame during interaction. |
| Response fill | Between the curve and 0 dB: `rgba(4,253,191,0.10)` above 0 dB, `rgba(231,76,60,0.08)` below. |
| Per-band curve (type cue) | Each band's own response in its colour: dashed at 40% for unselected bands, solid at 90% with a 14% fill for the selected band. Drawn only where the band deviates more than 0.1 dB, so it never stacks on the 0 dB line. This is how LP/HP show as slopes, shelves as steps, and notch as a dip. |
| Grid | Horizontal at −12, −6, 0, +6, +12 dB. Vertical at 50, 100, 500, 1k, 5k, 10k, 20k Hz. All 1 pt at 8% white. |
| Axis labels | Share Tech Mono 9 pt in `#9B9FA4` at 85%. dB on the left gutter (30 pt), Hz along the bottom (20 pt). |
| Display range | ±15 dB vertical (gridlines at ±12), so a node at ±12 dB is never half-clipped. |
| Static RTA | 84 log-spaced green bars with a gradient from 15% to 2% opacity and a 20% envelope line. Energy hump at 100–600 Hz, harmonic bumps at the open-string fundamentals and partials, ±3 dB deterministic jitter. Labelled "RTA PREVIEW · STATIC". Replaced by real FFT later. |
| Drag readout | LCD chip (`#292D30`, mono 11 pt), centred 26 pt above the node. It flips below the node within 34 pt of the top edge and is clamped to the canvas horizontally. Frequency is shown in the band colour. |
| Bypass (`ON` off) | Combined curve becomes flat grey, nodes go to 50% alpha, the EQ chain-block LED goes off. Bands stay editable. |
| Curve maths | RBJ Audio EQ Cookbook biquads at fs = 48 kHz. `|H(e^jω)|` is evaluated exactly at 200 log-spaced points plus each enabled band's f₀, so narrow peaks and notch centres are never missed. Bands are summed in dB. Rendered as a quadratic-midpoint smooth path. |

---

## E. Node selector row

- Four circular 28 pt tabs plus `+`, evenly spaced, 56 pt minimum hit width each.
- **Selected tab**: filled with the band colour, band number in dark text, white 2 pt ring and a colour glow. An `×` badge (18 pt visual, 34 pt hit area) sits top-right.
- **Enabled, unselected**: 2 pt outline in the band colour, number in the band colour.
- **Removed**: dashed grey outline, `+` glyph, label "OFF". Tap restores the band.
- **Caption** under each tab: mono 9.5 pt showing frequency in short form (`80 Hz`, `500 Hz`, `3.5 kHz`, `10 kHz`). It updates live during a drag.
- **`+` button**: dashed teal outline with the caption "ADD" when a slot is free. Grey with "MAX 4" when all 4 are enabled; tapping it then explains why instead of doing nothing.
- The tab is the reliable selection path when nodes overlap (for example two bands at the same frequency).

### Controls below the selector

- Header: band colour swatch, "BAND 2 · BELL", and a contextual hint on the right.
- **FREQ fader**: log 20–20 kHz, readout `500 Hz` / `3.50 kHz`.
- **GAIN fader**: linear ±12 dB with a centre 0 dB tick, readout `-2.0 dB`. Disabled for LP, HP and Notch.
- **Q fader**: log 0.1–10, readout `2.0` (two decimals below 1).
- Fader behaviour: grabbing within 22 pt of the handle drags relatively; tapping elsewhere on the track jumps the value there.
- **Type picker**: a six-segment Boss switcher (Bell / Lo Shelf / Hi Shelf / LP / HP / Notch). Each segment has an LED, a curve glyph and a label. The active segment is raised (`#454850`), with a teal LED and the glyph in the band colour. Changing type keeps frequency and Q.
- **Global**: `ANALYZE` is disabled, with the caption "Live RTA coming soon". `RESET` sets all bands flat, with undo.

---

## F. Mobile adaptations (deliberate differences from desktop EQ conventions)

| Desktop convention (Pro-Q, DAW EQs) | This design | Why |
|---|---|---|
| Hover shows a value tooltip | The readout chip appears only while dragging or pinching, positioned above the finger | There is no hover on touch, and the finger hides whatever is under it |
| Mouse wheel over a node changes Q | Two-finger pinch, plus the Q fader as the primary control | No wheel. Pinch is discoverable only via the `?` sheet, so the fader is the guaranteed path. |
| Double-click empty space adds a band | Single tap adds (when nothing is selected) | Fewer taps, and double-tap latency hurts responsiveness |
| Right-click or Delete key removes a band | Long-press with a progress ring, or the `×` on the tab, always undoable | No right-click. The ring shows a long-press is in progress so it's not a surprise. |
| Alt-click resets a value | Double-tap a node resets its gain | No modifier keys |
| Shift-drag for fine adjustment | Faders give fine control on a full-width track; spectrum drags are coarse sweeps | No modifiers. 101 firmware steps make sub-step precision moot anyway. |
| Dots around 8–10 px | 24 pt visual, 48 pt hit target, selected-node bias in hit testing | Apple HIG minimum is 44 pt; overlapping nodes need a tie-break |
| Unlimited or 24 bands | Fixed 4 colour-coded slots; removed slots keep their colour and settings | Matches firmware, and keeps colour identity stable |
| Controls appear and disappear with selection | Controls stay laid out but dim when nothing is selected | No layout jump under the thumb mid-gesture |
| The plot scrolls or zooms | Fixed 20 Hz–20 kHz × ±15 dB, and touches in the plot never scroll the page | Gesture ownership must be unambiguous (section C) |
| Precise auditioning (solo a band by holding) | Not in v1 | Would need firmware support. Candidate for later. |
| Haptics: none | Selection on select and on the 0 dB crossing, rigid at limits, success on delete | Confirms actions without looking at the plot |

---

## G. Open conflicts with the firmware plan (must be resolved before Flutter work)

1. **Filter type has no storage.** The planned layout is exactly 12 bytes (freq, gain, Q × 4) with no type field. Shelf, LP, HP and Notch either need firmware layout work (extra bytes, or packing the type into the Q byte) or the v1 UI has to be Bell-only. We need to check the RE and the firmware plan before committing to six types.
2. **Q range.** The brief says 0.1–10; the planned firmware range is 0.3–10. The prototype's "Snap to firmware steps" option clamps to 0.3.
3. **Resolution.** At 0..100 per field, frequency steps are about 7% (roughly 1.2 semitones), gain steps are 0.24 dB, and Q steps are about 3.6%. The UI should snap to these steps so the screen never shows a value the amp can't produce.
4. **Byte order within a band** (freq, gain, Q) is an assumption; the firmware is not written.
5. **Sample rate.** The curve assumes 48 kHz per the brief. The amp's actual DSP rate needs RE confirmation; it affects how the curve warps near 20 kHz.
6. **Feature gating.** Only show this editor when the firmware advertises PEQ. The BUILD-PLAN feature bitmask reserves bit 7 for this. On anything else, show the graphic EQ (types 1/3/4).
