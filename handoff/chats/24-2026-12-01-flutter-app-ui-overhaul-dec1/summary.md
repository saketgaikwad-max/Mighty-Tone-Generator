# 24 — Flutter App AMP Screen UI Overhaul (Dec 1)

**Date:** 2026-11-30 → 2026-12-01 (main work 2026-12-01)
**Sub-project:** flutter-app
**UUID:** b2ef8d11-49ad-4eec-b8ec-0dcc8cca1fcd (parent orchestrator chat; work done by subagents listed below)
**Test status at close:** `flutter test` **269/269** passing, `flutter analyze` 0 errors

## Goal

Get the Space Tones AMP screen rendering correctly on iPhone and bring it in line with the agreed Boss-design mocks + every piece of design-mode feedback, then fix the protocol bugs uncovered along the way. Also research the parametric EQ (PEQ) redesign and the signal-chain architecture (empty chain, 11-block limit, reorder, bypass-all) before building them.

Mock naming agreed this session (use these names from now on):
- **V1** = `mighty-tone/mockups/index.html` ("Space Tones — Mobile Mockups", first Boss-design facelift)
- **V2** = `mighty-tone/mockups/index-v3.html` ("Space Tones v3 — Full Vision Mockup")
- `index.v1.html` is the older pre-Boss "Mighty Tone" LCD-green UI — **not** V1. Earlier versions get numbers later if needed.
- The user's design-mode annotations on V2 are compiled in `mighty-tone/docs/DESIGN-SPEC-V1.md`; the Nov 10 V1 pass is in `mighty-tone/mockups/DESIGN-CHANGELOG.md` (F001–F014).

## UI changes shipped

1. **Top panel rebuilt to the agreed mock** — one big collapsible `BossModule`: `‹ [colour tile] PRESET NAME ›`, `BANK A · SLOT N · EDITED` meta, action buttons, 7 coloured bank tiles, PATCH VOL. The old bottom `_BankStripModule` was removed.
2. **"Blank grey boxes" root cause fixed** — `BossModule` used a rounded border with different colours per side, which Flutter can't paint (assertion mid-paint, children never drawn). New `lib/widgets/bevel_border.dart` painter replaces it in `BossModule`, `BossActionButton` and `nam_segment.dart`.
3. **Render-correctness fixes** — chain blocks no longer show "TAP TO ADD" just because no TONE3000 capture is loaded; `BossModule` inner shadow moved behind content; loading a patch selects the NAM slot (was WAH). Render tests + golden screenshots (`test/features/goldens/amp_screen*.png`) added as evidence. The user confirmed the device build rendered correctly.
4. **New `BossVerticalMeter`** (`lib/widgets/boss_vertical_meter.dart`) — 16-segment LED column (teal → amber → red, `BossColors.meterYellow/meterRed` added), visually distinct from the PATCH VOL fader. New `core/state/meter_state.dart` (mock values until BLE).
5. **Collapsed panel** — vertical OUT and CPU meters flank the preset name + compact volume.
6. **Chevron** — points down when collapsed, up when expanded; bright white in a 22 dp translucent circle so it reads as an active control.
7. **SINGLE / WHOLE BANK toggle removed** (user answer Q1).
8. **Expanded panel reordered** — state pill → PATCH VOL (now a `BossFader`, not a Material Slider) → action buttons (Save split into Save to Amp + Save to Phone) → bank strip; decorative fader-cap strip added (F006).
9. **Restored dropped features** — patch state pill (`lib/widgets/patch_state_pill.dart`: STOCK / MODIFIED / UNSAVED / SAVED TO AMP), tap preset name to rename (`lib/widgets/text_entry_dialog.dart`), tuner icon in header.
10. **Bank tiles** — short name under the tile, white ring on selected, per-slot peak bar + MATCH LEVELS button.
11. **Signal chain redesign** — 2 rows × 6 (all 11 blocks + ADD), L-shaped connector with rounded bends, block cards show effect-type badge + source tag, names always visible, green border = active, blue border = selected (active+selected = blue), new icon set, OPTIMIZE + CPU HIGH badge (red border > 95%) in chain header.
12. **Effect editor** — range params = slider + tap-to-type value box; fixed-choice params = segmented picker; binary params = toggle; footswitch always visible (also on empty NAM slot); `?` help per parameter.
13. **Gestures + DRY button** — swipe toggle changed to long-press-to-arm (white pulse ring + haptic), then drag up = bypass / drag down = enable, so it no longer steals page scroll. Latching **DRY** (bypass-all, "Route A") button in chain header: saves on/off states, bypasses all nodes, red "DRY — CHAIN BYPASSED" banner, cards dim to 35%, auto-exits on preset load / bank switch. The "TAP TO EDIT" hint was removed from the chain header (it was wrapping the title to 4 lines).

## Bug fixes

1. **DSP library sheet slot index** — passed the chain *display position*; now passes `nodeId − 1` as firmware expects (`chain_strip.dart`).
2. **NAM tone ranges** — `namToneParameters` used r23 ranges (max 24); updated to r24 0–100, default 50 = flat (`effect.dart`).
3. **Chain order guard** — WAH (node 0) forced to p[89], SR (node 10) to p[99], nodes 1–9 exactly once in p[90..98] (`chain.dart`), so reorder can never write an order that silences the amp.
4. **NAM tone CC wiring (hardware-critical)** — `setNamTone` was off by one (Treble fader wrote CC 27 = Mix). Now CC23 gain, CC24 bass, CC25 mid, CC26 treble, CC28 out; CC27 (mix) is never sent from faders. 4 targeted tests added (`amp_state_cc_test.dart`).
5. **`bypassSlot` model bits** — sent `0x00` on CC 1–9, which discards the model index; now preserves the low 6 bits and toggles bit 6. The same bug in `loadCapture`'s cab CC was also fixed.
6. **Reorder never reached the amp** — `reorderSlots` / `optimizeChain` now call new `sendChainOrder()` (validates exactly 9 IDs, only when connected) using `MidiProtocol.setSlotOrder` per SPACE-PLATFORM-REFERENCE §1.6.3. (The `0x0D` frame written in the orchestrator's prompt had a typo; the agent followed the spec instead.)
7. **`setSlotEnabled` is local-only** — confirmed, intentionally **not** wired yet; a TODO is left for the s2-amp-notifier sprint.

Workspace rule `.cursor/rules/no-silent-regressions.mdc` updated to the r24 NAM CC ranges and CC23–28 mapping.

## Design research done (no code)

- **Design-feedback gap audit** — 12 done / 7 partial / 16 missing / 6 questions. Root cause: the previous rebuild only read `DESIGN-CHANGELOG.md` and never read `DESIGN-SPEC-V1.md`. User answers: Q1 remove SINGLE/WHOLE BANK; Q2 chain 2×6; Q3 add state pill + rename + tuner + match levels; Q4 show type + source badges, consistent music-production icons, green/blue borders, L-connector, swipe up = off / down = on; Q5 slider + value box / picker / toggle by parameter kind. All implemented above except deferred items listed below.
- **PEQ UX feasibility** — recommends a **hybrid**: spectrum shows the curve with tap-to-select nodes, adjustments on controls below. Reason: at 1 kHz on a 393 pt log axis, normal finger uncertainty (±24 pt) ≈ ±420 Hz, and the stored frequency is only 101 steps anyway. Every major iPhone EQ does it this way. Flagged bug: `peq_model.dart` maps frequency to 0–127 but the spec says 0–100.
- **PEQ interaction model + prototype** — `mighty-tone/mockups/peq-interaction-spec.md` and interactive `mighty-tone/mockups/peq-mockup.html` (4 bands, RBJ biquad curves, drag/pinch/long-press, firmware-step snap panel). Decisions: **D2 hold-to-edit** (hold a node to arm, then drag); **D7 always snap** to firmware steps; D1/D3 deferred pending firmware audit.
- **PEQ firmware feasibility (agent report from the firmware docs and V5 source)** — the graph primitive executor (BQ nodes etc.) is **only a planning spec, not built**. Recommended **Path B: native coefficient PEQ at node 4 (type 5)**, medium effort. The phone computes the state-variable coefficients and the amp runs the existing `cut_eq.cpp` kernel, so all 6 filter types cost nothing extra and the 101-step limit stops mattering. About 1.6 ticks for 4 bands. Band data would live in a new `PEQ1` extension block (same pattern as `FX13`). Path B can later become the BQ graph primitive if the coefficient format is aligned now (needs a DECISIONS.md entry). This also lets the future AI tone generator set the EQ curve directly. **7 RE lookups are required before firmware work** (stock EQ handler at 0xe847/0xe846; stage manager at 0xd909; CC descriptor table at 0x20009408/0xefa2; WAH/SR handlers at 0xda75/0xda9b; reusable trig routines called from 0xe846; node-4 working-state location; core clock).
- **Chain architecture (agent report)** — the 11 positions are **typed**: 9 fixed nodes (Gate, Comp, Drive, Amp/NAM, EQ, Mod, Delay, Reverb, Cab) + 2 FX inserts, not generic slots, so there can't be two reverbs. The limit is backed by the NUX preset format; going past 11 is r25+ work (~316 B BANKCODE and ~396 B RAM left). The NAM+CAB lock is **app-only** and any node can be bypassed; an all-bypassed chain passes dry audio. **Caveat:** a valid NAM capture must still be present in the NAM slot even when it's bypassed, otherwise the amp outputs silence (stock amp models were retired in r22).
- **Reorder vs on/off gesture** — 3 alternatives were analysed (Arrange mode / drag handle / lift + drop zones). The recommendation is **Arrange mode**, because each reorder causes about 200 ms of mute plus a NAM reset (`listening.cpp`). The user deferred this to a dedicated session.
- **Bypass-all** — there is no full-chain bypass command in firmware. Route A (app saves states and bypasses all nodes, ~200 ms mute each way) is built. Route B (a new firmware live-bypass flag with crossfade) is future work. Note: DRY still goes through master volume and speaker EQ, so it isn't true DI.
- **Starting chain** — the analysis recommended "Option D" (all 11 typed slots visible, NAM+CAB on, the rest ghosted). **The user chose Option B: start completely empty with one `+`, dry passthrough.** The firmware has only one on/off bit per node, so it can't tell "added but off" apart from "never added". Option B therefore needs a phone-side **added mask** (Hive, keyed by slot + bank + CRC).

## Open decisions / next actions

1. **Added mask for Option B** — full Hive-backed mask vs a simpler "ever enabled" heuristic first. *Awaiting user answer.*
2. **Build Option B empty chain** — `Preset.empty()` → empty; block picker `s6-block-picker-ui` (NAM / DSP Effects / Stock, typed, used types greyed "in chain, tap to jump", CPU budget on trailing `+`); empty-state starters (Classic chain / Ask AI); remove the app-side NAM+CAB lock; update render tests (currently assert 12 cards).
3. **Reorder interaction** — dedicated design session (Arrange mode recommended).
4. **PEQ RE audit** — run the 7 REA lookups before any Path B firmware work; add DECISIONS.md entry for the coefficient format.
5. **PEQ Flutter build** — hybrid spectrum + hold-to-edit + snap, filter-type-specific controls (LP/HP = freq + Q; Bell = freq + gain + Q; shelves TBD), fix `peq_model.dart` 0–127 → 0–100.
6. **BLE wiring + DRY edge cases** — wire `setSlotEnabled` send (s2-amp-notifier); block undo/redo, `togglePeq`, `loadCapture` while DRY is active.
7. **DRY Route B** — firmware live-bypass flag (no mute, no NAM reset). Check against North Star before starting.
8. **Device + hardware verification** — rebuild on iPhone for the overhaul; on the amp, verify the CC 24–26 wiring, `0x0D` reorder, and bypass model bits. Deferred UI items: F009 BOOST footswitch + MODE switcher (needs protocol), confirm the removal of "TAP TO EDIT".
9. **s2-device-session** — BLE connect, NP handshake, real amp state sync (next sprint, together with the block picker and Option B starting chain).
10. **iOS signing certificate** — export it from this Mac (Keychain → .p12) before switching laptops.
11. **rclone Google Drive** — OAuth still not completed (see chat 23); Drive backups are skipped until it is.

## Key files

**New**
- `mighty-tone/app/lib/widgets/bevel_border.dart`, `boss_vertical_meter.dart`, `patch_state_pill.dart`, `text_entry_dialog.dart`
- `mighty-tone/app/lib/core/state/meter_state.dart`
- Tests: `test/features/amp_screen_render_test.dart`, `amp_screenshot_test.dart` (+ `goldens/amp_screen.png`, `amp_screen_tall.png`), `amp_top_panel_test.dart`, `chain_strip_test.dart`, `effect_editor_test.dart`, `test/models/chain_link_order_test.dart`, `test/state/amp_dry_mode_test.dart`, `amp_state_cc_test.dart`, `test/widgets/boss_vertical_meter_test.dart`, fixtures `test/fixtures/r22_slot0..6.bin`
- Mockups: `mighty-tone/mockups/peq-interaction-spec.md`, `peq-mockup.html`

**Modified**
- `lib/features/amp/amp_screen.dart`, `chain_strip.dart`, `effect_editor.dart`
- `lib/widgets/chain_block_card.dart`, `boss_module.dart`, `boss_fader.dart`, `boss_action_button.dart`, `boss_led.dart`
- `lib/core/state/amp_state.dart`, `nam_library_state.dart`; `lib/core/models/chain.dart`, `effect.dart`, `preset.dart`; `lib/core/protocol/midi_protocol.dart`, `a2lite_converter.dart`; `lib/core/theme/boss_theme.dart`
- `lib/features/nam_library/nam_library_screen.dart`, `nam_segment.dart`
- `.cursor/rules/no-silent-regressions.mdc`

## Subagents (for traceability)

AMP top-panel rebuild `20dc3db8` · blank-render root cause `82fea507` · render verification `a8ae11ab` · goldens `2337dfb6` · design audit `8763912c` · UI overhaul `c29f10c4` · PEQ feasibility `e079cc86` · PEQ interaction + HTML `3d91febf` · PEQ firmware feasibility `7c48da37` · swipe long-press fix `d8d0abb5` · chain + graph-primitive analysis `54d4069a` · bug fixes `1a42a2e3` · reorder/DRY analysis `4b86b9ef` · CC wiring fix `45c4c9fa` · protocol + DRY button `7ae2dcee` · this backup `f4cc0327`
