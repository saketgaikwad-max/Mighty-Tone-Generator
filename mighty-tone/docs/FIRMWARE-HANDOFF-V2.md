# Firmware Mod Handoff V2 — Updated 2026-11-07 (Session 3)

## CURRENT STATE: FIRMWARE BUILT AND VERIFIED ✅

**Patched firmware:** `~/Guitar/mighty-tone/firmware/NGA30W_SPCNAM01.bin` (15,009,675 bytes)
**SHA-256:** e2ea1061438fd3fb916b931e34934520a0688c1b4dc053bf0811f82b00c15db7
**Verification:** 34 PASS, 0 FAIL, 97% confidence — **SAFE TO FLASH**
**Verification report:** `~/Guitar/mighty-tone/firmware/VERIFICATION-REPORT.md`

---

## What Was Accomplished — Session 3 (2026-11-07)

### Task #5: Space Relocations ✅
Built complete `space-relocations.json` mapping all 169 V3.0.5 PP addresses to Space equivalents.
- **169/169 resolved** (92 VERIFIED, 76 HIGH, 1 LOW)
- Multi-round approach: masked byte matching → context patterns → literal pool analysis → neighbor deltas → callgraph tracing → Ghidra headless cross-referencing → structural function matching
- Key scripts: `build_space_relocations.py`, `resolve_remaining.py`, `GhidraResolveRelocations.java`
- Composed relocations (V1.5.6 → Space direct): `space-relocations-composed.json` (167 entries)

### Task #6: Adapt mighty-nam ARM Code ✅
- `space_prepare.py` created — translates all V1.5.6 hex literals to Space addresses
- Bug found and fixed: identity string replacement had a sequencing issue
- 282 files processed, 143 files changed
- Linker script updated: CODE at 0x1f35c (5,076 bytes), AUDIO_BODY at 0x1e8fc (392 bytes)
- Build flag: `-DMPP_STOCK_SPACE`, identity: `SPCNAM01`

### Task #7: Generate Patched Firmware ✅
- **Zig 0.13.0** installed at `~/tools/zig-macos-aarch64-0.13.0/` (standalone binary, no brew)
- 20 source files compiled to ARM Cortex-M7 Thumb-2 objects
- Linked to ELF: `/tmp/space-build/nam-link-offline.elf` (228 KB)
- Image builder: `firmware/space_image_builder.py` — places ELF sections, encodes hooks, packages container
- 11 static hook patches applied, 2 runtime hooks (button_handler, color_cycling)
- Container packaged with NUX DFU format, all verification checks passed

### Task #8: Verification Report ✅
- 34 checks passed, 0 failures
- Vector table 100% identical to stock (device WILL boot)
- Zero unexpected changes in identical region (98.96% of firmware)
- All changes accounted for: hooks (70 B), injection (5,030 B), bank clear (114 KB), banktext (20 KB)
- Full risk analysis: no brick risk (DFU bootloader in protected ROM), no speaker damage risk
- Recovery procedure documented

### REA MCP Setup ✅
- REA 6.7.0 registered as MCP server for Claude Code (207 tools)
- Ghidra provider partially available (headless analysis works, native decompiler needs ARM64 build)

### Mightier Amp Fork Research ✅
- Full plan at `~/Guitar/mighty-tone/docs/MIGHTIER-APP-FORK-PLAN.md` (468 lines)
- Architecture comparison between Mightier Amp and mighty-nam app
- Integration plan: graft NamToneClient into Mightier Amp fork
- Effort estimate: ~30-40 hours for scoped v1 (NAM model selection + parameter control)
- Key finding: NAM runtime switching already works — 7 baked-in captures switch instantly, new captures can be uploaded over BLE (~55s) or USB (~3s)

---

## What Was Accomplished — Sessions 1-2 (2026-11-06)

### Session 2 (afternoon)
- Patcher fixed and verified against stock firmware
- 7 NAM A2-Lite captures extracted to `research/nam-captures/extracted/`

### Session 1 (morning)
- Critical discovery: NUX DFU container is paginated (540-byte USB HID records)
- Pure firmware extracted: `space-firmware-pure.bin` and `plugpro-firmware-pure.bin`
- All 13 hooks matched on pure firmware offsets (9 VERIFIED, 4 HIGH)
- Two injection regions identified (retired_audio: 392B, nam_engine: 5,076B)

---

## Complete File Inventory

### Firmware Output
| File | What | Status |
|------|------|--------|
| `firmware/NGA30W_SPCNAM01.bin` | **Patched firmware — ready to flash** | ✅ VERIFIED |
| `firmware/spcnam01-payload.bin` | Patched pure payload (14.2 MB) | ✅ |
| `firmware/space_image_builder.py` | Image builder script (reproducible) | ✅ |
| `firmware/VERIFICATION-REPORT.md` | Full verification + risk analysis | ✅ |
| `firmware/BUILD-STATUS.md` | Compilation status | ✅ |
| `firmware/mighty-nam-space/` | Working copy of mighty-nam source | ✅ |
| `firmware/mighty-nam-space-generated/` | Address-translated source | ✅ |

### Research
| File | What | Status |
|------|------|--------|
| `research/firmware/space-firmware-pure.bin` | Extracted Space firmware | ✅ |
| `research/firmware/plugpro-firmware-pure.bin` | Extracted PP firmware | ✅ |
| `research/firmware/space-hooks-pure.json` | 13/13 hooks resolved | ✅ |
| `research/firmware/space-relocations.json` | 169 V3.0.5 PP → Space mappings | ✅ |
| `research/firmware/space-relocations-composed.json` | 167 V1.5.6 → Space direct mappings | ✅ |
| `research/firmware/space-relocations-detail.json` | Per-entry confidence/method | ✅ |
| `research/firmware/resolved_remaining.json` | Last 4 entries resolution analysis | ✅ |
| `research/firmware/space_prepare.py` | Address translation script | ✅ |
| `research/firmware/space_patcher.py` | Container parser/patcher | ✅ |
| `research/firmware/build_space_relocations.py` | Bulk relocation matcher | ✅ |
| `research/firmware/resolve_remaining.py` | Round 2 resolver | ✅ |
| `research/firmware/GhidraResolveRelocations.java` | Ghidra headless analysis | ✅ |
| `research/firmware/GhidraResolveRemaining.java` | Ghidra remaining entry analysis | ✅ |
| `research/firmware/TASK6-ANALYSIS.md` | mighty-nam build pipeline analysis | ✅ |
| `research/nam-captures/extracted/slot[1-7]_*.bin` | 7 NAM A2-Lite captures | ✅ |

### Documentation
| File | What |
|------|------|
| `docs/FIRMWARE-HANDOFF-V2.md` | This file |
| `docs/FIRMWARE-MOD-RESEARCH.md` | Original research doc |
| `docs/MIGHTIER-APP-FORK-PLAN.md` | App fork plan (468 lines) |

---

## What Remains

### Ready Now
- **Flash SPCNAM01** — firmware is built and verified, ready for hardware test
- Follow pre-flash checklist in `firmware/VERIFICATION-REPORT.md`

### Next Phase: App (Mightier Amp Fork)
- Fork Mightier Amp → add NAM model selection + parameter control
- Estimated effort: ~30-40 hours
- Plan documented in `docs/MIGHTIER-APP-FORK-PLAN.md`
- No firmware changes needed — current firmware already supports BLE control

### Future Upgrades
- **More NAM capture slots** (14-20 amps): find more retired flash regions
- **NAM pedal captures**: second DSP slot in signal chain (~1 week firmware work)
- **Replace stock amps entirely**: free up massive flash space for NAM-only firmware
- **Runtime capture upload**: already supported by NAM engine (BLE ~55s, USB ~3s per capture)

---

## NAM Capture Slots (Current Build)

| Preset | Color | Capture | Character | Cab Setting |
|--------|-------|---------|-----------|-------------|
| 1 | Green | Fender Twin Reverb 1973 | Pristine clean, Mayer | Cab ON |
| 2 | Orange | Dumble Steel String Singer | Sparkly clean | Cab ON |
| 3 | Red | Dumble ODS #102 | Touch-sensitive clean-to-drive | Cab ON |
| 4 | Blue | Marshall JTM 45 | Bluesy edge-of-breakup | Cab ON |
| 5 | Cyan | Mesa Boogie Mark IIC+ | Smooth lead, Santana | Cab ON |
| 6 | Purple | Fishman Loudbox Mini | Acoustic/mandolin | **Cab OFF** |
| 7 | Pink | Vox AC30 | Chimey British clean | Cab ON |

---

## Key Technical Facts

| Fact | Value |
|------|-------|
| Firmware file | `NGA30W_SPCNAM01.bin` |
| Firmware SHA-256 | e2ea1061438fd3fb... |
| Stock SHA-256 | 6694103e6d8dd5c9... |
| Pure payload size | 14,229,504 bytes |
| Container size | 15,009,675 bytes |
| Identity | SPACEDFU20241014 / SPCNAM01 |
| Flash base | 0x30040000 |
| Stack pointer | 0x20036000 |
| NAM engine region | 0x1f35c - 0x20730 (5,076 bytes) |
| Retired audio region | 0x1e8fc - 0x1ea84 (392 bytes) |
| Each A2-Lite capture | 7,484 bytes (1,871 float32 weights) |
| Cross-compiler | Zig 0.13.0 at ~/tools/zig-macos-aarch64-0.13.0/ |
| Verification score | 97% confidence, 34/34 checks passed |

## Tools
- Ghidra 12.1.4: `~/tools/ghidra_12.1.4_PUBLIC/`
- JDK 21: `~/tools/jdk-21.0.5+11/Contents/Home/`
- Zig 0.13.0: `~/tools/zig-macos-aarch64-0.13.0/zig`
- REA 6.7.0: globally installed, MCP registered
- mighty-nam: `~/Guitar/.research/mighty-nam/`
- Mightier Amp: `~/Guitar/.research/mightier_amp/`

## How to Resume
When Saket asks to continue this project, IMMEDIATELY:
1. Read this file: `~/Guitar/mighty-tone/docs/FIRMWARE-HANDOFF-V2.md`
2. Read the memory: `~/.claude/projects/-Users-saket-gaikwad/memory/project_nux-firmware-mod.md`
3. Check current state — firmware is built, next step is flashing or app work
4. For app work: read `~/Guitar/mighty-tone/docs/MIGHTIER-APP-FORK-PLAN.md`
