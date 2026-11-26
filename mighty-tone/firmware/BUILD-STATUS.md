# Mighty Space Firmware Build Status

**Date:** 2024-11-07
**Source:** mighty-nam V1.5.6 -> NUX Mighty Space V3.0.4
**Tool:** space_prepare.py with space-relocations-composed.json (167 entries)

---

## 1. Source Translation

**Status: COMPLETE (with one bug fix applied)**

### Translation Summary

| Metric | Count |
|--------|-------|
| Files processed | 282 |
| Files changed | 143 |
| Files unchanged | 139 |
| Target source files changed | 38 |
| Research scripts changed | 85 |
| Build tools changed | 20 |

### Bug Fix Applied to space_prepare.py

The char-array identity replacement had a sequencing bug: the partial suffix
replacement (`'K','2','2'` -> `'C','N','A','M','0','1'`) consumed the `K` before
the prefix replacement (`'N','A','M','L','N','K'` -> `'S','P','C','N','A','M'`)
could match, producing an 11-element array in an 8-element declaration.

**Fix:** Replaced the two partial replacements with a single full 8-element
char-array replacement:
```python
# Before (broken):
text.replace("'K','2','2'", "'C','N','A','M','0','1'")
text.replace("'N','A','M','L','N','K'", "'S','P','C','N','A','M'")

# After (fixed):
text.replace("'N','A','M','L','N','K','2','2'", "'S','P','C','N','A','M','0','1'")
text.replace("'N','A','M','L','N','K'", "'S','P','C','N','A','M'")  # for other NAMLNK variants
```

### Verified Translations

#### Linker Script (target/link/usb_nam.ld)
```
CODE (rx):       ORIGIN = 0x1f35c, LENGTH = 0x13d4   (end: 0x20730)
AUDIO_BODY (rx): ORIGIN = 0x1e8fc, LENGTH = 0x188    (end: 0x1ea84)
STATE (rw):      ORIGIN = 0x202e4020, LENGTH = 0x2afe0
BANKCODE (rx):   ORIGIN = 0x2030f000, LENGTH = 0x5000
```

Both injection regions match Space firmware boundaries exactly:
- retired_audio: 0x1e8fc - 0x1ea84 (392 bytes)
- nam_engine: 0x1f35c - 0x20730 (5076 bytes)

#### Identity Strings
- Version: `V1.5.6` -> `V3.0.4 Space` (0 residual V1.5.6 references in source)
- Firmware identity: `NAMLNK22` -> `SPCNAM01` (0 residual NAMLNK22 references)
- Char array: `{'N','A','M','L','N','K','2','2'}` -> `{'S','P','C','N','A','M','0','1'}` (8 elements)
- Build flag: `-DMPP_STOCK_SPACE`
- SHA-256: Updated to Space payload hash `29f0fa18...`

#### Key Hook Addresses (V1.5.6 -> Space)
| Hook | V1.5.6 | Space | Verified |
|------|--------|-------|----------|
| amp_process | 0x5578 | 0x5460 | Yes |
| amp_init | 0x5778 | 0x5672 | Yes |
| CODE origin (nam_engine) | 0x1a0a4 | 0x1f35c | Yes |
| CODE end | 0x1b488 | 0x20730 | Yes |
| descriptor table | 0x18428 | 0x1da60 | Yes |

All V1.5.6 addresses verified absent from generated target/ and tools/ directories.

---

## 2. Cross-Compilation

**Status: COMPILATION COMPLETE, LINKING BLOCKED**

### Compilation Results

All 20 source files compiled successfully to ARM Cortex-M7 ELF objects using
Apple clang (21.0.0):

| File | Optimization | Size (bytes) | Status |
|------|-------------|------|--------|
| stock_chain_firmware.cpp | -Oz | 9472 | OK |
| a2_lite.cpp | -O2 | 4240 | OK |
| model_receiver.cpp | -Oz | 5376 | OK |
| sysex_codec.cpp | -Oz | 1344 | OK |
| irq_timing.cpp | -Oz | 2108 | OK |
| listening.cpp | -Oz | 2376 | OK |
| preset_bank.cpp | -Oz | 6428 | OK |
| preset_runtime.cpp | -Oz | 10124 | OK |
| tuner.cpp | -Oz | 6512 | OK |
| fx_blocks.cpp | -O2 | 7876 | OK |
| fx_runtime.cpp | -Oz | 4656 | OK |
| reply_transport.cpp | -Oz | 2700 | OK |
| cut_eq.cpp | -O2 | 4624 | OK |
| cut_eq_runtime.cpp | -Oz | 1736 | OK |
| codec_startup.cpp | -Oz | 1504 | OK |
| global_buffer.cpp | -Oz | 3744 | OK |
| active_chain.cpp | -Oz | 3624 | OK |
| nam_controls.cpp | -Oz | 4020 | OK |
| nam_controls_runtime.cpp | -Oz | 3124 | OK |
| usb_audio.cpp | -Oz | 1992 | OK |

**Target:** ARM Cortex-M7, Thumb-2, VFPv3-D16, hard float, little-endian
**Compiler flags:** Full SPCNAM01 configuration (all 30+ feature defines)

### Linking Blocked

The linker step requires one of:
- `zig cc` (preferred by the build system, wraps lld internally)
- `lld` / `ld.lld` (LLVM linker, handles ARM bare-metal)
- `arm-none-eabi-ld` (GNU ARM toolchain linker)

None are currently installed. Apple's system linker (`ld`) cannot handle
ARM bare-metal ELF linking (rejects `--target2=rel` and bare-metal sections).

---

## 3. What's Needed to Complete the Build

### Immediate (Linking)

Install one of these toolchains:

```bash
# Option A: Zig (includes lld, matches build system expectations)
brew install zig
pip3 install ziglang pyelftools

# Option B: LLVM lld standalone
brew install llvm
# Then use /opt/homebrew/opt/llvm/bin/ld.lld

# Option C: GNU ARM Embedded Toolchain
brew install --cask gcc-arm-embedded
```

Then run the build script:
```bash
cd ~/Guitar/mighty-tone/firmware/mighty-nam-space-generated
python3 tools/build_link_firmware.py /tmp/space-build \
  --stock-chain --m7-conv --fast-bypass --m7-dense --prime-state \
  --irq-timing --listening --early-output --output-buffer \
  --preset-bank --performance --tuner --fx-blocks --cut-eq \
  --responsive-controls --nam-pointer --adc-short-delay \
  --global-buffer --driver-timing --active-chain \
  --usb-nam-controls --pitch-quality
```

### Post-Link (Image Building)

1. **space_image.py** - Not yet written. Needs to:
   - Verify Space stock firmware SHA-256
   - Audit descriptor table at offset 0x1da60
   - Place ELF sections into injection regions (0x1e8fc..0x1ea84, 0x1f35c..0x20730)
   - Patch hook entry points from space-hooks-pure.json
   - Validate all changes within allowlisted spans

2. **Container packaging** - nux_container_lab.py needs Space support:
   - Product string: "MIGHTY SPACE DFU"
   - Identity: SPACEDFU
   - Version: 20241014

3. **Offline validation** - All evidence reports must be re-collected for Space:
   - ARM emulation tests via Unicorn
   - Storage contract validation
   - Runtime regression tests
   - Pitch chain validation

---

## 4. File Locations

| Artifact | Path |
|----------|------|
| Working copy (untranslated) | `~/Guitar/mighty-tone/firmware/mighty-nam-space/` |
| Generated (translated) sources | `~/Guitar/mighty-tone/firmware/mighty-nam-space-generated/` |
| Space prepare script | `~/Guitar/mighty-tone/research/firmware/space_prepare.py` |
| Composed relocations | `~/Guitar/mighty-tone/research/firmware/space-relocations-composed.json` |
| Provenance record | `~/Guitar/mighty-tone/firmware/mighty-nam-space-generated/port-provenance.json` |
| Compiled objects (temporary) | `/tmp/space-build/*.o` |
| Original source (DO NOT MODIFY) | `~/Guitar/.research/mighty-nam/firmware/` |
