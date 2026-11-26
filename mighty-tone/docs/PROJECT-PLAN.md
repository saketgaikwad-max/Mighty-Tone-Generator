# Space Tones — Complete Project Plan

**Date:** 2026-11-10
**Author:** Saket + Claude
**Status:** PLANNING — nothing is being built yet

---

## 1. What Already Exists

### Firmware ✅ DONE
- `NGA30W_SPCNAM01.bin` — patched firmware, 34/34 checks, 97% confidence
- 7 NAM A2-Lite captures baked in (Fender Twin, Dumble SSS/ODS, Marshall JTM45, Mesa IIC+, Fishman Loudbox, Vox AC30)
- All 13 hooks resolved, 169 relocations mapped
- Zig cross-compilation pipeline working

### Reverse Engineering ✅ DONE
- Complete Mightier Amp analysis (87+ Dart files, 22 sections)
- Complete mighty-nam analysis (protocol specs, NAM transfer)
- Full BLE MIDI protocol documented (125-byte preset format, 125+ MIDI CCs, 9 NAM SysEx prefixes)
- All 29 stock amp models, 43+ effects cataloged with parameters
- Signal chain architecture confirmed (hybrid: NAM amp + stock NUX effects)

### Design ✅ DONE (mockup level)
- HTML mockup v2 (`mockups/index.html`, 1195 lines) — all 5 screens
- Boss AE design language applied, branded "Space Tones"
- Real Figma boss assets integrated
- 12 screen screenshots captured (`mockups/screens/`)
- Component mapping documented (CURSOR-HANDOFF.md)
- Color palette, typography, component system defined

### Documentation ✅ DONE
- `FEASIBILITY-ANALYSIS.md` — 39 features rated
- `MIGHTIER-APP-ANALYSIS.md` — complete reverse engineering
- `FIRMWARE-HANDOFF-V3.md` — firmware state
- `CURSOR-HANDOFF.md` — design language reference
- `DESIGN-CHANGELOG.md` — mockup iteration log

### NOT Started
- No Flutter project exists (no `pubspec.yaml`, no `.dart` files)
- No BLE protocol layer implemented
- No TONE3000 integration
- No firmware flashing from app
- Design feedback not yet collected on mockup v2

---

## 2. Build Phases — Realistic Breakdown

### Notation
- **Tokens**: estimated Claude Code output tokens per task (input context adds ~30-50% on top)
- **Time**: wall-clock time including agent thinking, tool calls, and compilation
- **Agent**: recommended agent strategy

---

### PHASE 0: Design Lock (before any code)
> Review mockup v2, collect feedback, iterate until satisfied

| Task | Tokens | Time | Agent |
|------|--------|------|-------|
| Review mockup screenshots, note feedback | — | 30 min (you) | Human |
| Apply design feedback to HTML mockup | 15K | 8 min | 1 agent |
| Iterate 2-3 rounds | 30K | 20 min | 1 agent |
| **Phase total** | **~45K** | **~1 hr** | |

---

### PHASE 1: Flutter Scaffold + BLE Foundation
> Empty Flutter app, folder structure, BLE connection, device handshake

| # | Task | Tokens | Time | Agent | Dependencies |
|---|------|--------|------|-------|-------------|
| 1.1 | Create Flutter project, folder structure, pubspec with deps | 8K | 4 min | 1 | — |
| 1.2 | State management setup (Riverpod) + app routing (GoRouter) | 12K | 6 min | 1 | 1.1 |
| 1.3 | Theme system — Boss palette, typography, design tokens | 10K | 5 min | 1 | 1.1 |
| 1.4 | BLE scanner + connection manager (reactive_ble) | 18K | 10 min | 1 | 1.2 |
| 1.5 | MIDI CC + SysEx protocol layer (send/receive/parse) | 20K | 10 min | 1 | 1.4 |
| 1.6 | Firmware detection (SPCNAM01 vs stock) | 5K | 3 min | 1 | 1.5 |
| 1.7 | Preset model (125-byte parse/serialize) | 12K | 6 min | 1 | 1.5 |
| | **Phase total** | **~85K** | **~45 min** | | |

**Token optimization:** Tasks 1.3 can run parallel with 1.4-1.5. Feed the protocol layer the existing `MIGHTIER-APP-ANALYSIS.md` section 6+10+11 as compressed context (paste the CC map and preset format tables directly into the prompt — saves the agent from reading the full 750-line doc).

---

### PHASE 2: Main Amp Screen
> The core screen — signal chain, effect controls, patch management

| # | Task | Tokens | Time | Agent | Dependencies |
|---|------|--------|------|-------|-------------|
| 2.1 | Bottom nav bar (5 tabs) + screen scaffolds | 8K | 4 min | 1 | Phase 1 |
| 2.2 | Patch header (color dot, name, bank/slot, undo/redo) | 10K | 5 min | 1 | 2.1 |
| 2.3 | Bank strip (7 color-coded slots, active glow) | 8K | 4 min | 1 | 2.1 |
| 2.4 | Signal chain bar (11 blocks, LED indicators, horizontal scroll) | 18K | 10 min | 1 | 2.1 |
| 2.5 | Effect editor panel (faders, chrome toggles, model selector) | 18K | 10 min | 1 | 2.4 |
| 2.6 | Boss-style horizontal fader widget (reusable) | 12K | 6 min | 1 | 2.1 |
| 2.7 | Chrome stomp knob widget (on/off toggle) | 8K | 4 min | 1 | 2.1 |
| 2.8 | Seven-segment LCD display widget | 8K | 4 min | 1 | 2.1 |
| 2.9 | Output/CPU meters (LCD panels) | 6K | 3 min | 1 | 2.8 |
| 2.10 | Wire it all up — BLE ↔ UI state (parameter send/receive) | 15K | 8 min | 1 | 2.5, Phase 1 |
| | **Phase total** | **~111K** | **~58 min** | | |

**Token optimization:** Build widgets 2.6-2.8 in parallel (3 agents, independent). Feed each agent ONLY the relevant component spec from CURSOR-HANDOFF.md (the specific section, not the whole doc). Tasks 2.2+2.3 can also parallelize.

**Parallel batch A (saves ~15 min):**
- Agent 1: 2.6 (fader) + 2.7 (knob) + 2.8 (LCD) — all independent widgets
- Agent 2: 2.2 (header) + 2.3 (bank strip)
- Then sequential: 2.4 → 2.5 → 2.9 → 2.10

---

### PHASE 3: Patches Screen
> Browse, search, manage saved patches

| # | Task | Tokens | Time | Agent | Dependencies |
|---|------|--------|------|-------|-------------|
| 3.1 | Patch list with categories, search, color dots | 15K | 8 min | 1 | Phase 2 |
| 3.2 | Patch detail view (read-only signal chain) | 10K | 5 min | 1 | 3.1, 2.4 |
| 3.3 | Save/rename/delete patch dialogs | 8K | 4 min | 1 | 3.1 |
| 3.4 | Import/export (.mightytone JSON format) | 10K | 5 min | 1 | 3.1 |
| 3.5 | QR share (chain config + NAM model hash only) | 10K | 5 min | 1 | 3.4 |
| | **Phase total** | **~53K** | **~27 min** | | |

---

### PHASE 4: NAM Library Screen
> Manage NAM captures on amp and phone

| # | Task | Tokens | Time | Agent | Dependencies |
|---|------|--------|------|-------|-------------|
| 4.1 | Storage info display (7/7 amp slots, phone models) | 8K | 4 min | 1 | Phase 1 |
| 4.2 | NAM model list (on-amp + local library sections) | 12K | 6 min | 1 | 4.1 |
| 4.3 | NAM model transfer protocol (NL SysEx, chunked 8KB) | 18K | 10 min | 1 | Phase 1 |
| 4.4 | Delete/offload from amp to phone | 8K | 4 min | 1 | 4.2, 4.3 |
| 4.5 | TONE3000 WebView embed (browse + download intercept) | 15K | 8 min | 1 | 4.3 |
| | **Phase total** | **~61K** | **~32 min** | | |

---

### PHASE 5: Drums & Looper Screen
> Drum machine, metronome, looper transport

| # | Task | Tokens | Time | Agent | Dependencies |
|---|------|--------|------|-------|-------------|
| 5.1 | Drums/Looper/Metronome tab switcher | 6K | 3 min | 1 | Phase 1 |
| 5.2 | BPM display + tempo controls (tap tempo) | 8K | 4 min | 1 | 5.1, 2.8 |
| 5.3 | Drum style selector + volume/EQ faders | 10K | 5 min | 1 | 5.1, 2.6 |
| 5.4 | Looper transport (record/play/overdub/undo stomp pads) | 12K | 6 min | 1 | 5.1 |
| 5.5 | Looper waveform LCD panel | 8K | 4 min | 1 | 5.4 |
| | **Phase total** | **~44K** | **~22 min** | | |

---

### PHASE 6: Settings Screen
> Device info, tuner, config

| # | Task | Tokens | Time | Agent | Dependencies |
|---|------|--------|------|-------|-------------|
| 6.1 | Firmware banner (SPCNAM01 status, stock warning) | 6K | 3 min | 1 | Phase 1 |
| 6.2 | Device info section (connection LED, battery, firmware ver) | 8K | 4 min | 1 | 6.1 |
| 6.3 | Tuner overlay (note display, cent bar, reference pitch) | 15K | 8 min | 1 | Phase 1 |
| 6.4 | Audio settings (Speaker EQ, delay time unit) | 8K | 4 min | 1 | 6.1 |
| 6.5 | App settings (appearance, keep screen on) | 5K | 3 min | 1 | 6.1 |
| | **Phase total** | **~42K** | **~22 min** | | |

---

### PHASE 7: Polish & Integration
> Cross-cutting concerns, edge cases, testing

| # | Task | Tokens | Time | Agent | Dependencies |
|---|------|--------|------|-------|-------------|
| 7.1 | Undo/redo system (command pattern) | 8K | 4 min | 1 | Phase 2 |
| 7.2 | Before/after compare mode | 6K | 3 min | 1 | 7.1 |
| 7.3 | Suggest optimal chain order | 4K | 2 min | 1 | 2.4 |
| 7.4 | Help icons / tooltips per section | 6K | 3 min | 1 | All screens |
| 7.5 | Battery status in app bar | 4K | 2 min | 1 | Phase 1 |
| 7.6 | BLE reconnection handling + error states | 10K | 5 min | 1 | Phase 1 |
| 7.7 | Loading states, empty states, error screens | 8K | 4 min | 1 | All screens |
| 7.8 | First-run onboarding flow | 10K | 5 min | 1 | All screens |
| | **Phase total** | **~56K** | **~28 min** | | |

---

### PHASE 8: Responsive + Platform Polish
> Tablet/MacBook layouts, platform-specific behavior

| # | Task | Tokens | Time | Agent | Dependencies |
|---|------|--------|------|-------|-------------|
| 8.1 | Responsive breakpoints (mobile/tablet/desktop) | 15K | 8 min | 1 | All screens |
| 8.2 | macOS menu bar + keyboard shortcuts | 8K | 4 min | 1 | 8.1 |
| 8.3 | Android/iOS platform-specific BLE quirks | 10K | 5 min | 1 | Phase 1 |
| 8.4 | App icons, splash screen, store metadata | 6K | 3 min | 1 | — |
| | **Phase total** | **~39K** | **~20 min** | | |

---

## 3. Firmware Modifications Needed

| Mod | What | Why | Effort | Risk |
|-----|------|-----|--------|------|
| **None for V1** | SPCNAM01 is ready as-is | All 39 features work with existing firmware | 0 | None |
| Output clipping indicator (V2) | Add SysEx status flag for clipping state | Meters show real data instead of estimates | 2-3 days | Low |
| CPU proxy reporting (V2) | Report buffer underrun count via SysEx | Real CPU warning instead of static estimate | 2-3 days | Low |
| More NAM slots (V2) | Expand flash region from 7 to 14-20 slots | Users want more captures loaded | 3-5 days | Medium |
| NAM pedal captures (V3) | Second NAM inference slot for Drive position | Replace stock drive with NAM pedal captures | 5-10 days | High |
| Parametric EQ (V3) | Replace graphic EQ DSP with parametric | Adjustable freq/gain/Q per band | 5-10 days | High |

**Key insight:** The app does NOT need firmware changes. SPCNAM01 supports everything in the V1 feature set. Firmware mods are purely V2/V3 enhancements.

---

## 4. Integrations Needed

| Integration | What | Package/Approach | Phase | Effort |
|-------------|------|-----------------|-------|--------|
| **BLE MIDI** | Core device communication | `reactive_ble` (free, no license issues) | 1 | 10 min |
| **TONE3000** | Browse/download NAM captures | `webview_flutter` (WebView embed) | 4 | 8 min |
| **File system** | Import/export patches | `file_picker` + `path_provider` | 3 | 5 min |
| **QR codes** | Share patch configs | `qr_flutter` + `mobile_scanner` | 3 | 5 min |
| **Local storage** | Patches, NAM library, prefs | `drift` (SQLite) or `hive` | 1 | 5 min |
| **Camera** | QR scanning | via `mobile_scanner` | 3 | 0 (bundled) |

### NOT needed for V1
| Skip | Why |
|------|-----|
| Firebase/cloud | No cloud sync in V1 |
| Google Gemini API | AI tone gen is V2+ |
| USB/CoreMIDI | BLE only for V1 (USB is V2) |
| PocketBase | Mightier's cloud was WIP anyway |
| Audio plugins | No jam tracks in V1 |

---

## 5. Features Explicitly Dropped from V1

| Feature | Why Dropped | When to Add |
|---------|------------|-------------|
| Smart Drummer (#27) | No firmware support, 10-15d effort | V3+ or never |
| Drum MIDI captures (#28) | Not a hardware concept | Never |
| Firmware flashing (#32) | Bricking risk, 10-15d effort | V2+ on spare unit |
| AI tone generator (#35-39) | 7-10d, needs API key, costs money | V2 |
| Jam tracks / backing tracks | 10-15d, native audio plugins | V2 |
| Setlist management | 5-7d, depends on jam tracks | V2 |
| MIDI controller mapping | 5-7d, power user feature | V2 |
| Cloud sync | PocketBase was WIP in Mightier | V2+ |
| Parametric EQ | Firmware only has graphic EQ | V2 (firmware mod) |
| Real-time CPU/output meters | Firmware doesn't report this data | V2 (firmware mod) |

---

## 6. Summary Totals

| Phase | Tokens (output) | Time | Tasks |
|-------|-----------------|------|-------|
| 0. Design Lock | 45K | 1 hr | 3 |
| 1. Flutter + BLE | 85K | 45 min | 7 |
| 2. Amp Screen | 111K | 58 min | 10 |
| 3. Patches | 53K | 27 min | 5 |
| 4. NAM Library | 61K | 32 min | 5 |
| 5. Drums & Looper | 44K | 22 min | 5 |
| 6. Settings | 42K | 22 min | 5 |
| 7. Polish | 56K | 28 min | 8 |
| 8. Responsive | 39K | 20 min | 4 |
| **TOTAL** | **~536K** | **~4.5 hrs** | **52 tasks** |

### With context overhead (input tokens)
- Each task needs ~20-50K input context (project files, existing code, handoff docs)
- Total input: ~1.5-2.5M tokens across all tasks
- **Grand total: ~2-3M tokens** (input + output combined)

---

## 7. Token & Time Optimization Strategies

### Strategy 1: Compressed Context Files
Instead of letting each agent read the full 750-line analysis doc, create focused reference files:

| File | Content | Size |
|------|---------|------|
| `ref/PROTOCOL-QUICK.md` | Just CC map + preset format + SysEx prefixes | ~100 lines |
| `ref/EFFECTS-CATALOG.md` | Effect names + params only (no prose) | ~80 lines |
| `ref/DESIGN-TOKENS.md` | Just color hex values + font specs | ~40 lines |
| `ref/CHAIN-SLOTS.md` | 11 slot definitions with types | ~30 lines |

**Savings:** ~30-40% reduction in input tokens per agent (reading 100 lines vs 750).

### Strategy 2: Widget-First Parallel Build
Build all reusable widgets (fader, knob, LCD, stomp pad, switcher) in one parallel batch before screens. Every screen agent inherits tested widgets.

**Savings:** Eliminates widget re-implementation across screens (~15% token reduction).

### Strategy 3: Screen-Parallel Builds
Phases 3-6 (Patches, NAM, Drums, Settings) are independent screens with no cross-dependencies. Run 2-3 in parallel.

**Time savings:** Phases 3-6 collapse from 1h 43min sequential → ~40 min parallel.

### Strategy 4: Incremental Context via CLAUDE.md
Add a per-phase CLAUDE.md at `~/Guitar/mighty-tone/CLAUDE.md` that grows as code is built. Each phase appends:
- What was built
- File paths created
- Key patterns to follow

Agents read this instead of exploring the codebase. Keeps context tight.

### Strategy 5: Batch Small Tasks
Combine tiny tasks (< 5K tokens) into single agent sessions:
- 6.1+6.2+6.4+6.5 → one "Settings screen" agent
- 7.1+7.2+7.3 → one "undo/compare/suggest" agent
- 5.1+5.2+5.3 → one "drums UI" agent

**Savings:** ~20% reduction in agent overhead (fewer cold starts, less repeated context loading).

### Optimized Totals
| Metric | Before | After Optimization |
|--------|--------|-------------------|
| Output tokens | ~536K | ~400K |
| Input tokens | ~2.5M | ~1.5M |
| Grand total | ~3M | ~2M |
| Wall-clock time | ~4.5 hrs | ~3 hrs |
| Sessions needed | ~52 | ~25-30 |

---

## 8. Recommended Execution Order

```
Week 1: Design Lock → Phase 1 (scaffold + BLE)
Week 2: Phase 2 (amp screen — the big one)
Week 3: Phases 3+4+5 in parallel (patches, NAM, drums)
Week 4: Phase 6 + Phase 7 (settings + polish)
Week 5: Phase 8 (responsive) + hardware testing
```

This is "calendar weeks" assuming ~1 hr/day of active Claude sessions. If you do full-day sessions, this compresses to ~5 days.

---

## 9. First Session Checklist

When ready to start building:
1. Review mockup v2 → collect design feedback → iterate (Phase 0)
2. Create compressed reference files (Strategy 1)
3. Create CLAUDE.md at project root
4. Start Phase 1.1 (Flutter scaffold)

---

## 10. What This Plan Does NOT Cover

- App Store / Play Store submission process
- Real hardware testing (need to flash SPCNAM01 first)
- User testing / beta distribution
- Marketing / naming / branding beyond "Space Tones"
- Privacy policy / terms of service
- CI/CD pipeline
- Automated testing (unit/widget/integration)
