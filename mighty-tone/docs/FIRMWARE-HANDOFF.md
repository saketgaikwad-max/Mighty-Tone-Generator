# Handoff: NUX Mighty Space Firmware Modification Project

**Date:** 2026-11-05
**Project:** Mighty Tone (tone generator app for NUX Mighty Space)
**Goal:** Modify NUX Mighty Space firmware to add custom amp models (NAM captures) and effects beyond stock, so Mighty Tone can generate patches using any amp model, not just NUX's 29 built-in ones.

---

## Context for New Session

Saket has a working PWA called "Mighty Tone" at `~/Guitar/mighty-tone` that generates NUX Mighty Space amp patches from natural language and outputs QR codes. The app works with the stock NUX preset format (113-byte codec, 29 amps, 34 cabs, effects). The limitation: patches can only use NUX's built-in models.

This research explored whether the NUX Mighty Space firmware can be modified to add Neural Amp Modeler (NAM) captures — AI-trained models of real amplifiers — expanding the tone palette beyond what NUX provides.

---

## What Was Discovered

### 1. An existing project already did this for a sibling device

**[santismo/mighty-nam](https://github.com/santismo/mighty-nam)** — a GitHub project that successfully modifies the NUX Mighty Plug Pro firmware to replace stock amp models with NAM A2 Lite inference. Cloned at `~/Guitar/.research/mighty-nam`.

### 2. Both devices use the same chip

Both the Mighty Space and Mighty Plug Pro use the **NXP MIMXRT1176** (ARM Cortex-M7). This was confirmed by NUX's own build paths left in the firmware binaries:
```
Space:    Y:\Studio\MIGHTY\SPACE\SPACE\master\devices\MIMXRT1176\drivers\fsl_*.c
Plug Pro: Y:\Studio\MIGHTY\MP-3\MP-3\masterV2\devices\MIMXRT1176\drivers\fsl_*.c
```

### 3. The firmware is 98.95% identical

Binary comparison of both firmware payloads:
- **Size difference:** 20 bytes (Space is 15,009,675 bytes, Plug Pro is 15,009,655 bytes)
- **Byte-level match:** 98.95% identical
- **Structure:** 7 regions. The entire DSP engine (14.7 MB) is byte-identical. Only 173 KB of device-specific initialization code differs.

### 4. No encryption or signing

NUX firmware containers use the `NUX DFU` format with checksums only — no cryptographic signatures. This is what makes binary patching possible.

### 5. The complication: hook points are in the different region

The mighty-nam project patches 15 specific instruction addresses ("hooks") to redirect stock functions to custom NAM code. **All 15 hooks fall in the 173 KB device-specific region** that differs between Space and Plug Pro. The Space firmware has the same functions but at different addresses due to extra hardware initialization code (speakers, wireless, footswitch).

The storage regions (preset bank at payload 0x344000, global settings at 0x364000, copied code at 0x366000) are **identical** between both devices.

### 6. Ghidra analysis done

Both firmware payloads are imported into Ghidra 12.1.4 projects:
- `~/Guitar/mighty-tone/research/firmware/ghidra-projects/NUX_Space_v2/` — 429 functions found
- `~/Guitar/mighty-tone/research/firmware/ghidra-projects/NUX_PlugPro_v2/` — 470 functions found
- Function lists exported to `ghidra-functions-space.txt` and `ghidra-functions-plugpro.txt`

---

## File Locations

| What | Path |
|------|------|
| Mighty Tone app | `~/Guitar/mighty-tone/` |
| Full research report | `~/Guitar/mighty-tone/docs/FIRMWARE-MOD-RESEARCH.md` |
| PDF report | `~/Guitar/mighty-tone/docs/NUX-Firmware-Mod-Report.pdf` |
| This handoff | `~/Guitar/mighty-tone/docs/FIRMWARE-HANDOFF.md` |
| mighty-nam clone | `~/Guitar/.research/mighty-nam/` |
| Mightier Amp reference | `~/Guitar/.research/mightier_amp/` |
| Space firmware (container) | `~/Guitar/mighty-tone/research/firmware/mighty-space/.../NGA30W_V3.0.4.bin` |
| Plug Pro firmware (container) | `~/Guitar/mighty-tone/research/firmware/mighty-plug-pro/.../MP3_OR_V3.0.5.bin` |
| Space payload (extracted) | `~/Guitar/mighty-tone/research/firmware/space-payload.bin` |
| Plug Pro payload (extracted) | `~/Guitar/mighty-tone/research/firmware/plugpro-payload.bin` |
| Ghidra projects | `~/Guitar/mighty-tone/research/firmware/ghidra-projects/` |
| Space function list | `~/Guitar/mighty-tone/research/firmware/ghidra-functions-space.txt` |
| Plug Pro function list | `~/Guitar/mighty-tone/research/firmware/ghidra-functions-plugpro.txt` |
| Ghidra 12.1.4 | `~/tools/ghidra_12.1.4_PUBLIC/` |
| JDK 21 | `~/tools/jdk-21.0.5+11/` |
| REA | globally installed via npm (`rea-agents` v6.7.0) |

---

## Tools Installed

- **Ghidra 12.1.4** at `~/tools/ghidra_12.1.4_PUBLIC/` (needs JDK 21)
- **JDK 21.0.5** at `~/tools/jdk-21.0.5+11/` (also JDK 25 at `~/tools/jdk-25.0.5+8/`)
- **REA 6.7.0** installed globally via npm. Works with Ghidra for headless analysis. Native decompiler binary for macOS ARM64 is NOT available in standard Ghidra distribution — needs building from source or using Ghidra GUI instead.
- Environment vars set in `~/.zshrc`: `JAVA_HOME`, `GHIDRA_INSTALL_DIR`

---

## Can We Proceed? YES — with caveats

### What IS feasible
1. **The NAM engine code is portable** — it's generic ARM Cortex-M7 code that runs on any MIMXRT1176
2. **The preset format is identical** — same bank layout, same storage addresses
3. **The container format is identical** — same `NUX DFU` wrapper, same sections
4. **Recovery is possible** — bootloader is never touched, DFU mode allows reflashing stock firmware
5. **An existing project provides a complete roadmap** — mighty-nam has proven the approach works on the same chip

### What needs work
1. **Finding 15 Space-specific hook addresses** — the same functions exist in the Space firmware but at different offsets. This requires binary diffing (matching functions between the two Ghidra projects).
2. **Identifying retired AMP model regions** in the Space firmware for code injection — the Space may have the same retired models but at shifted addresses.
3. **Validating Space-specific hardware** — the Class-D speaker amp, B-5RC wireless, and footswitch I/O must not be broken by the patches.
4. **Building a Space-specific firmware builder** — adapting the mighty-nam browser-based builder with Space addresses and checksums.

### Risk assessment
| Risk | Level | Mitigation |
|------|-------|-----------|
| Permanently brick the amp | VERY LOW | Bootloader is separate; DFU recovery works |
| Lose all presets | CERTAIN | Back up as QR codes first (Mighty Tone does this) |
| Lose stock amp models | CERTAIN while modded | Reflash stock firmware to restore |
| Speaker/wireless breaks | LOW | These are separate hardware subsystems with own drivers |
| Firmware patch doesn't work | MEDIUM | Test everything in Ghidra/Unicorn emulator before flashing |

---

## Recommended Next Steps (in priority order)

### Step 1: Binary diffing (immediate, zero risk)
Use Ghidra's **Version Tracking** feature to automatically match functions between the Space and Plug Pro Ghidra projects. This will find the Space-equivalent addresses for all 15 hook points.

How to do it:
1. Open Ghidra GUI: `~/tools/ghidra_12.1.4_PUBLIC/ghidraRun` (set JAVA_HOME to jdk-21 first)
2. Open both projects (NUX_Space_v2 and NUX_PlugPro_v2)
3. Use Tools > Version Tracking to create a session
4. Run all correlators (Exact Function Bytes, Exact Function Instructions, Combined Function and Data Reference, etc.)
5. Export the matched function pairs — these give you the Space addresses for every Plug Pro hook

### Step 2: Contact santismo (zero risk)
Open a GitHub issue on `santismo/mighty-nam` sharing these findings:
- Same MIMXRT1176 chip confirmed from firmware strings
- 98.95% identical firmware binary
- All hook points in the 173 KB different region
- Ghidra projects ready with function lists
- Ask if Space support is planned or if they'd collaborate

### Step 3: Create Space relocations.json
Once Step 1 identifies the matched addresses, create a Space-specific address mapping file (equivalent to mighty-nam's `firmware/ports/v3/relocations.json`).

### Step 4: Validate with Unicorn emulator
Before touching the amp, run the mighty-nam Unicorn-based test suite against the Space firmware with the new addresses. This verifies the patches are correct without hardware risk.

### Step 5: Build and flash
Create a Space-specific browser builder and generate a patched firmware image. Flash via NUX Device Updater 2.2.1 in DFU mode (USB+CHANNEL on Space).

---

## Key Technical Facts (quick reference)

| Fact | Value |
|------|-------|
| Chip | NXP MIMXRT1176 (ARM Cortex-M7) |
| Audio | 48 kHz / 32-bit, 8-sample blocks, 1.2 ms latency |
| Flash base address | 0x30040000 |
| Payload offset in container | 0x3bc (BINA section) |
| Preset bank (payload offset) | 0x344000-0x360000 (114,688 bytes) |
| Global settings (payload offset) | 0x364000-0x366000 |
| Copied code source (payload offset) | 0x366000 |
| Different region (payload offset) | 0x1844-0x2BC44 (173 KB) |
| Identical region | 0x44044-0xE50044 (14.7 MB) |
| Container format | `NUX DFU` v2, TEXT/BINA/EXTR, checksums only |
| DFU entry (Space) | USB + CHANNEL buttons |
| DFU entry (Plug Pro) | USB + BIGKEY + POWERKEY |
| NAM model size | 1,871 float32 weights = 7,516 bytes per preset |
| NAM CPU usage | ~44-55% of audio IRQ interval |
| Space firmware version | V3.0.4 (build 20241014) |
| Plug Pro firmware version | V3.0.5 (build 20240812) |
| Space BLE names | "MIGHTY SPACE" / "NUX NGA-30W" |
| USB VID/PID (both) | 0x9527 / 0xC157 |
| Space-only hardware | Class-D 30W amp, 2x4" speakers, B-5RC wireless, 2x TRS footswitch, SDRAM, aux in |
| Space-only SDK drivers | fsl_lpspi.c (SPI for wireless/amp), fsl_semc.c (SDRAM controller) |

---

## Plug Pro Hook Points (for reference when finding Space equivalents)

All offsets are payload offsets (add 0x30040000 for flash address):

| Hook | Payload Offset | Bytes | Purpose |
|------|---------------|-------|---------|
| amp_process | 0x55b4 | 8 | Replace AMP DSP process with NAM |
| amp_init | 0x581a | 10 | Replace AMP init with NAM + bank copy |
| bank_service | 0x5868 | 8 | Replace retired AMP service with preset recall |
| color_cycling | 0x60ec | 8 | Hook preset color for NAM bank |
| dwt_reset | 0x6498 | 4 | BL to cycle counter reset |
| preset_select | 0x6a38 | 8 | Hook preset button for NAM recall |
| codec_startup | 0x8c96 | 4 | BL to ADC short-delay register write |
| button_handler | 0xa05e | 10 | Hook button handler for looper |
| active_dispatch | 0xb23c | 8 | Replace effect dispatcher with active graph |
| audio_callback | 0xe19c | 8 | Replace SAI audio IRQ with NAM processing |
| version_resp | 0x1088c | 8 | Replace SysEx version with NAM identity |
| cmd_dispatch | 0x21243 | 4 | Patch dispatch table for NAM protocol |
| irq_trampoline | 0x229b0 | 4 | Replace audio IRQ pointer with timing wrapper |
| retired_audio | 0x1c0e8-0x1c270 | 392 | Code injection: DWT, output protect, listen |
| nam_engine | 0x1c45c-0x1d830 | 5076 | Code injection: NAM core, bridges |
