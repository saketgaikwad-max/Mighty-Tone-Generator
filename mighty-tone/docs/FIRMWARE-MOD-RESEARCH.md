# NUX Mighty Space Firmware Modification — Research & Trust Assessment

Last updated: 2026-11-04

---

## 1. THE DISCOVERY: Someone Already Did This for NUX

**Project:** [santismo/mighty-nam](https://github.com/santismo/mighty-nam)
**Target:** NUX Mighty Plug Pro (same product family as Mighty Space)
**Status:** Active, experimental (NAMLNK29 r2, v0.6.2 builder)
**License:** MIT (original contributions)

### What mighty-nam does
- Replaces ALL stock NUX amp models with Neural Amp Modeler (NAM) A2 Lite inference
- Keeps all stock effects (gate, comp, drive, cab, EQ, mod, delay, reverb)
- Adds new effects NUX never had (pitch shifter, auto wah from Daisy DSP)
- Adds a 30/60-second looper with overdub and undo/redo
- Provides a Mac editor app (Flutter) and phone controller (Web Bluetooth)

### How it works
1. User downloads the official NUX V3.0.5 firmware binary from NUX's website
2. Opens a browser-based builder (runs entirely client-side, no upload)
3. Builder patches the stock binary — injects compiled ARM code + NAM captures into reclaimed flash regions
4. User flashes the patched firmware using NUX's own Device Updater 2.2.1
5. The builder distributes ONLY the patch code, not NUX's proprietary firmware

---

## 2. WHAT CHIP DOES THE NUX USE?

### CONFIRMED: Both devices use NXP MIMXRT1176 (Cortex-M7)

**Direct proof from firmware binaries** — NUX left their build paths in the compiled binaries:

```
Mighty Space:    Y:\Studio\MIGHTY\SPACE\SPACE\master\devices\MIMXRT1176\drivers\fsl_*.c
Mighty Plug Pro: Y:\Studio\MIGHTY\MP-3\MP-3\masterV2\devices\MIMXRT1176\drivers\fsl_*.c
```

Both use the **NXP MIMXRT1176** — an ARM Cortex-M7 running at up to 1 GHz, with:
- ~2 MB on-chip SRAM (DTCM + ITCM + OCRAM1 + OCRAM2)
- External flash via FlexSPI
- Audio via SAI (Synchronous Audio Interface) peripheral with eDMA
- Audio codec: AKM AK4619 (inferred)

### CONFIRMED: The firmware binaries are 98.95% identical

Binary comparison of `NGA30W_V3.0.4.bin` (Space) vs `MP3_OR_V3.0.5.bin` (Plug Pro):

| Metric | Value |
|--------|-------|
| Space firmware size | 15,009,675 bytes |
| Plug Pro firmware size | 15,009,655 bytes |
| Size difference | **20 bytes** |
| 64KB blocks identical | **225 / 230** (97.8%) |
| Byte-level match | **14,852,051 / 15,009,655** (98.95%) |

Where they differ:
- **Blocks 0-2** (0x00000–0x2FFFF): Device header, identifier string ("MIGHTY SPACE DFU" vs "MIGHTY PLUG PRO DFU"), and initialization code. This is device-specific startup for speakers/wireless/footswitch.
- **Block 4** (0x40000): 20 bytes different — minor configuration.
- **Blocks 3, 5-228**: **ALL IDENTICAL** — the entire DSP engine, amp models, effects, audio pipeline.
- **Block 229** (tail): Container footer/checksums differ.

**The DSP engine, all amp models, and all effects are byte-identical between the two devices.** The Space firmware is the Plug Pro firmware with a different device header and ~1% of device-specific initialization code for the speaker amp, wireless system, and footswitch I/O.

### Shared NXP SDK drivers (confirmed from firmware strings)
Both firmwares use the same NXP MCUXpresso SDK drivers:
- `fsl_clock.c/h`, `fsl_common.c`, `fsl_dmamux.c`, `fsl_edma.c`
- `fsl_flexspi.c`, `fsl_gpio.c`, `fsl_lpadc.c`, `fsl_lpuart.c`, `fsl_sai.c`

Space additionally includes: `fsl_lpspi.c` (SPI for wireless?), `fsl_semc.c` (external memory controller)

### Container format — identical structure
Both use: `NUX DFU` magic (version 2), TEXT/BINA/EXTR sections, same offset layout (TEXT at 548, BINA at 560, EXTR at 572). No encryption, no digital signatures — checksums only.

---

## 3. WHY THIS IS HACKABLE (NO ENCRYPTION)

The single most important technical fact: **NUX firmware containers use checksums only — no encryption, no digital signatures.**

This means:
- You can read and understand the firmware binary
- You can modify specific bytes
- You can recompute the checksums
- The device accepts the modified binary as valid

If NUX used cryptographic signing (like some manufacturers do), the device would reject any modified firmware. They don't. This is the same vulnerability that enabled the HX Stomp hack.

---

## 4. DETAILED TECHNICAL ARCHITECTURE

### Firmware container
- Format 2, with `PLUGXDFU20240812` setup header
- TEXT/BINA/EXTR sections
- Container size: ~15 MB, decoded payload: ~14.2 MB
- Checksums: container MD5, archive Fletcher-32 and CRC-32, image CRCs

### Memory map (from mighty-nam RE work)
| Region | Address Range | Purpose |
|--------|--------------|---------|
| M4 RAM / DSP | `0x20200000..0x20240000` | Stock DSP processing |
| OCRAM1 | `0x20240000..0x202c0000` | General state |
| Preset bank flash | `0x30384000..0x303a0000` | 7 presets × 2 copies × 8,192 bytes |
| Settings flash | `0x303a4000..0x303a6000` | Global settings (2 × 4 KB sectors) |
| Foreground code | `0x20308000` | Copied from flash at runtime |
| NAM engine + hooks | `0x2030f000..0x20314000` | Injected custom code |

### Audio pipeline
- 48,000 Hz sample rate (fixed)
- 8-sample block size (0.167 ms)
- Output staging: 8/16/32 samples (selectable)
- Audio IRQ interval: ~166,025 CPU cycles
- Previous-block handoff strategy (process current while outputting previous)

### NAM processing budget
| Configuration | CPU Usage |
|--------------|-----------|
| NAM only | ~44.5% |
| NAM + Spring reverb | ~51.0% |
| NAM + Delay + Spring | ~53.9% |
| Peak observed | ~55.2% |

Timing-fault mute guard is active — if processing exceeds deadline, output is silenced (safe failure).

### NAM model format
- Only 48 kHz A2 Lite captures supported
- 1,871 float32 weights per model
- 7,516 bytes per preset (header + weights + padding)
- Model runs from RAM, not streamed from flash
- NAM state occupies 84,024 bytes of RAM

### Effects (what's available in modified firmware)
Stock NUX effects retained:
- Gate, Compressor, Drive (including Touch Wah), Cabinet, EQ, Modulation, Delay (5 types), Reverb (6 types including Spring)

New custom effects added:
- Pitch shifter (−12 to +12 semitones)
- Auto Wah (Daisy-derived, MIT licensed)
- Chorus, Flanger, Phaser, Tremolo, Vibrato (in FX A/B slots)
- High/Low Cut EQ (12 dB/oct Butterworth)

---

## 5. PATCHING APPROACH — WHAT GETS MODIFIED

The mighty-nam project modifies exactly these parts of the stock firmware:

1. **Reclaims 7 retired AMP model regions** in flash — these held amp model data, now hold custom executable code
2. **Hooks the stock audio callback** — preserves the original callback body but routes through NAM processing
3. **Patches the SAI TX FIFO watermark** — changes from 16 to 8 words for tighter DMA timing
4. **Changes the ADC filter mode** — short-delay sharp filter (8 sample group delay vs stock 22)
5. **Redirects the V1.5.6 initialization call** to a patch routine
6. **Injects NAM inference kernel** — compiled ARM Cortex-M7 code for neural network inference

What is NEVER modified:
- **Bootloader** — never touched, always available for recovery
- Stock Bluetooth stack
- Stock USB audio stack
- Stock effects DSP code
- Stock initialization and driver code

---

## 6. FLASHING AND RECOVERY

### How to flash
1. Download NUX V3.0.5 firmware from NUX website
2. Run browser-based builder → generates patched binary
3. Put device into DFU mode (hold buttons → blinking blue LED)
4. Flash using NUX Device Updater 2.2.1 (NUX's own tool)
5. Restart with POWER only

### Recovery to stock
1. Power off the device
2. Enter DFU/bootloader mode (blinking blue)
3. Flash the original unmodified NUX firmware using NUX Device Updater
4. Device returns to factory state

This works because the bootloader is never modified. As long as the bootloader is intact, the device can always be reflashed.

---

## 7. THE HX STOMP PRECEDENT

For comparison, the HX Stomp NAM hack (by nocaseguy) followed a very similar pattern:

| Aspect | HX Stomp | NUX Mighty Plug Pro |
|--------|----------|-------------------|
| DSP chip | Analog Devices SHARC ADSP-21469 | NXP i.MX RT1170 (Cortex-M7) |
| Firmware protection | Checksums only, no signing | Checksums only, no signing |
| Patching approach | Binary patch of stock firmware | Binary patch of stock firmware |
| NAM model loading | Hijacks User IR slots | Direct flash storage in reclaimed regions |
| Recovery | Hardware DFU button, bootloader untouched | DFU mode (blinking blue), bootloader untouched |
| RAM testing | Yes — WebUSB RAM loader, try before flash | No RAM-run option documented |
| Builder | Browser-based | Browser-based |
| Stock effects | All preserved alongside NAM | All preserved alongside NAM |
| Simulator | Custom SHARC assembler + simulator | Unicorn CPU emulator for ARM |

---

## 8. MIGHTY SPACE vs MIGHTY PLUG PRO — KEY DIFFERENCES

### What the Space adds (hardware)
- Class-D power amplifier (30W)
- 2× 4" coaxial speakers with bass reflex
- B-5RC 2.4 GHz wireless guitar system
- 2× TRS footswitch jacks
- 3.5mm aux input
- Larger battery (11.1V / 5000 mAh vs 3.7V / 1450 mAh)
- Physical size: 363×171×171mm vs 81×41×30mm

### What the Space adds (software — from Mightier Amp code)
- Speaker EQ (10-band)
- Looper support (also present in mighty-nam's modified Plug Pro firmware)
- Different BLE advertisement names ("MIGHTY SPACE" / "NUX NGA-30W")

### What's identical
- Protocol handler (PlugProCommunication)
- Preset format (PlugProPreset)
- QR ID (15)
- 9-slot reorderable effects chain
- SysEx protocol (0x43 0x58 manufacturer bytes)
- Firmware version format (8-char ASCII date string)
- 29 amp models (same set)
- Effects catalog (same)

---

## 9. TRUST ASSESSMENT — CAN WE DO THIS FOR MIGHTY SPACE?

### What we know (HIGH confidence)
- The Mighty Space and Mighty Plug Pro share the same DSP platform
- The protocol and preset format are identical
- NUX firmware uses no cryptographic signing
- The bootloader is separate and enables recovery
- Binary patching has been proven to work on the Plug Pro
- The mighty-nam project provides a complete roadmap

### What we don't know (needs investigation)
- Does the Mighty Space firmware binary have the same internal layout?
- Are the AMP model regions at the same flash addresses?
- Does the Space's firmware have additional code for speakers/wireless/footswitch that changes the memory map?
- Is the DFU mode identical on the Space?
- Does the Space firmware have the same container format?

### Risk levels

| Risk | Level | Mitigation |
|------|-------|-----------|
| Brick the amp permanently | LOW | Bootloader is separate; DFU recovery should work |
| Lose all presets/settings | CERTAIN | Installation replaces everything; back up via QR first |
| Lose stock amp models | CERTAIN | NAM replaces all stock models; reflash stock to get them back |
| Firmware differences break patch | MEDIUM | Need to analyze Space firmware binary before attempting |
| Speaker amp / wireless breaks | LOW-MEDIUM | These are hardware subsystems with separate drivers |
| Audio glitches / instability | MEDIUM | mighty-nam still has unresolved timing issues |

### Recommended approach (zero-risk investigation first)

**Phase 1 — Analysis only (no risk to amp)**
1. Download the Mighty Space firmware from NUX website
2. Compare container format and structure to Mighty Plug Pro
3. Identify if the same memory regions and code patterns exist
4. Check if mighty-nam's builder/tools can parse the Space firmware
5. Study the FCC filing internal photos (search FCC ID grantee 2ASRR)

**Phase 2 — Engage with mighty-nam developer**
1. Open an issue on the mighty-nam repo asking about Space compatibility
2. The developer (santismo) has deep knowledge of the NUX platform
3. They may already have insights on whether Space support is feasible

**Phase 3 — Adapt mighty-nam for Mighty Space**
1. Create a Space-specific firmware recipe
2. Adjust memory addresses and patch points if needed
3. Account for Space-specific hardware (speaker amp, wireless)
4. Test extensively before flashing

**Phase 4 — Integration with Mighty Tone**
1. Modify Mighty Tone to generate patches that reference NAM captures
2. Add custom effect blocks to the signal chain model
3. QR codes that work with the modified firmware

---

## 10. REFERENCES

- mighty-nam: https://github.com/santismo/mighty-nam
- Mightier Amp: https://github.com/tuntorius/mightier_amp (already at ~/Guitar/.research/mightier_amp)
- HX Stomp NAM (lite): https://github.com/nocaseguy/hx-stomp-nam-lite
- HX Stomp NAM (full): https://github.com/nocaseguy/hx-stomp-nam
- REA (Reverse Engineer Anything): https://github.com/morluto/rea
- NUX Support/Downloads: https://www.nuxefx.com/support
- NXP i.MX RT1170 Reference Manual: https://www.nxp.com/docs/en/reference-manual/IMXRT1170RM.pdf
- FCC Grantee search (NUX/Cherub): Search grantee code 2ASRR at apps.fcc.gov
