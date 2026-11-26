# Task 6: mighty-nam Build System Analysis for Space Adaptation

## 1. prepare.py Analysis

**File:** `~/Guitar/.research/mighty-nam/firmware/ports/v3/prepare.py`

### Overview

prepare.py is the source-level adapter that transforms V1.5.6 mighty-nam source code
so it compiles against a different stock firmware version. The V3 adapter translates
V1.5.6 addresses to V3.0.5 Plug Pro addresses. The Space adapter (space_prepare.py)
will translate V1.5.6 addresses directly to Space addresses using composed relocations.

### Address Translation Mechanism

The core translation is a regex pass over all hex literals in source files:

```python
mapping = {int(k,16): int(v,16) for k,v in json.loads(relocations.json).items()}

def translate(text):
    return re.sub(
        r'0x[0-9a-fA-F]+',
        lambda m: hex(mapping[int(m[0],16)]) if int(m[0],16) in mapping else m[0],
        text
    )
```

This replaces EVERY hex literal in every source file whose integer value appears as a
key in the relocation map. Values not in the map (peripheral registers, sizes, storage
extents) pass through unchanged. This is applied indiscriminately to all text content
including comments, strings, and code.

### Files Processed

prepare.py walks three directories under the firmware root:
- `target/` - All ARM target source code and linker scripts
- `research/` - Emulation, testing, and validation scripts
- `tools/` - Build scripts

File extensions processed: `.py`, `.cpp`, `.hpp`, `.h`, `.ld`, `.c`

Two directories are symlinked (not copied): `artifacts/`, `models/`

### SHA Identity Replacement

Two SHA-256 hashes are embedded in the source code:
- `OLD_SHA` = V1.5.6 stock payload hash (`a8a064a5...`)
- `SHA` = Target stock payload hash (V3.0.5 PP: `e971240a...`)

The replacement `text.replace(OLD_SHA, SHA)` updates stock firmware identity checks.

### Version and Identity String Replacements

After the regex pass, these literal replacements run on every file:

1. **Version:** `'V1.5.6'` -> `'V3.0.5 Original'`
2. **Firmware probe identity:** `'NAMLNK22'` -> `'NAMLNK23'`
3. **Char-array identity:** `"'K','2','2'"` -> `"'K','2','3'"`

The probe identity is an 8-byte string embedded in the firmware:
```cpp
extern const uint8_t mpp_probe_identity[8]={'N','A','M','L','N','K','2','2'};
```

### Hardcoded File-Specific Replacements

Beyond the JSON-driven regex, prepare.py applies targeted string replacements to
specific files. These handle structural differences between firmware versions that
cannot be expressed as simple address mappings.

#### target/link/usb_nam.ld (Linker Script)

```python
text=text.replace('LENGTH = 0x13e4', 'LENGTH = 0x13d4')
text=text.replace('ORIGIN = 0xe1a4, LENGTH = 0x304', 'ORIGIN = 0x1c0e8, LENGTH = 0x188')
```

After regex translates the V1.5.6 addresses:
- CODE ORIGIN 0x1a0a4 -> PP 0x1c45c (auto-translated)
- AUDIO_BODY ORIGIN 0x14c04 -> PP 0xe1a4 (auto-translated)
- LENGTH values 0x13e4, 0x304 are NOT in the map (pass through)

The hardcoded replacements then:
1. Shrink CODE LENGTH: 0x13e4 -> 0x13d4 (CODE: 0x1c45c to 0x1d830)
2. Redirect AUDIO_BODY to retired audio region: 0x1c0e8, length 0x188 (0x1c0e8 to 0x1c270)

#### tools/build_link_firmware.py

```python
text=text.replace("'-DMPP_COMPACT_INIT'", "'-DMPP_COMPACT_INIT','-DMPP_STOCK_V3'")
```

Adds a compile-time define to indicate V3 stock firmware target.

#### research/candidate_vm.py (Unicorn Emulator)

```python
text=text.replace('0x2356c if reclaimed', '0x30000 if reclaimed')
text=text.replace('0xafb4,', '')
text=text.replace("['0x5778',hex(", "['0x581a',hex(")       # no-op (already regex'd)
text=text.replace(",'0x11984']", ",'0x9194']")               # no-op (already regex'd)
text=text.replace('u.mem_protect(0x24000,0x1c000,...)', ...)  # memory region adjustment
```

Note: Some replacements are redundant with the regex pass (the addresses are in the
relocation map) but serve as documentation or safety nets.

#### research/audit_reclaimed_code.py

```python
text=text.replace('LOW,HIGH=0x1c45c,0x1d830', 'LOW,HIGH=0x1c0e8,0x1d830')
text=text.replace('MODELS={', 'MODELS={16:(0x1c271,0x1c0e9),')
text=text.replace('0x1c270', '0x1befc')
text=text.replace('len(raw_refs)==12', 'len(raw_refs)==14')
```

Extends the audit LOW boundary down to include the retired audio region and adds
model 16 initializer bounds.

#### research/preset_image.py (Complete Replacement)

```python
text = (Path(__file__).with_name('image.py')).read_text()
```

Replaces the entire file with `ports/v3/image.py`, which contains V3-specific
image building logic.

#### research/test_*.py (Test Acceptance)

Several test files are updated to accept the new firmware identity (NAMLNK23, NAMLNK24).

### Injection Region Boundary Constants

**PP V3.0.5 injection regions (after translation):**
- `retired_audio`: 0x1c0e8 to 0x1c270 (0x188 bytes = 392 bytes)
- `nam_engine`: 0x1c45c to 0x1d830 (0x13d4 bytes = 5076 bytes)

These are areas in the stock firmware containing retired amp model code that can be
safely overwritten with custom NAM processing code.

---

## 2. Composed Relocations

### Input Files

1. **V1.5.6 -> V3.0.5 PP** (`~/Guitar/.research/mighty-nam/firmware/ports/v3/relocations.json`)
   - 167 entries mapping V1.5.6 firmware addresses to their V3.0.5 Plug Pro equivalents.

2. **V3.0.5 PP -> Space** (`~/Guitar/mighty-tone/research/firmware/space-relocations.json`)
   - 169 entries mapping V3.0.5 Plug Pro addresses to Mighty Space equivalents.
   - Includes 2 Space-specific entries (0x60ec color_cycling, 0xa05e button_handler) not
     in the V1.5.6 relocation map.

### Composition Method

For each of the 167 V1.5.6 keys:
1. Look up its value (PP address) in V1->PP map
2. Use that PP address as a key in PP->SP map
3. Record: V1.5.6 key -> Space value

### Result

**Output:** `~/Guitar/mighty-tone/research/firmware/space-relocations-composed.json`

- **167 entries composed successfully** (0 missing)
- All V1.5.6 addresses have valid Space counterparts

### Key Composed Mappings

| Purpose | V1.5.6 | V3.0.5 PP | Space |
|---------|--------|-----------|-------|
| CODE origin (nam_engine start) | 0x1a0a4 | 0x1c45c | 0x1f35c |
| CODE end (nam_engine end) | 0x1b488 | 0x1d830 | 0x20730 |
| AUDIO_BODY origin (callback) | 0x14c04 | 0xe1a4 | 0x1144c |
| amp_process hook | 0x5578 | 0x55b4 | 0x5460 |
| amp_init hook | 0x5778 | 0x581a | 0x5672 |
| bank_service hook | 0x57c0 | 0x5868 | 0x568a |
| preset_select hook | 0xb38a | 0x6a38 | 0x73d0 |
| dwt_reset hook | 0xbe48 | 0x6498 | 0xd2e8 |
| codec_startup hook | 0x116fa | 0x8c96 | 0xa114 |
| active_dispatch hook | 0x122d0 | 0xb23c | 0xda00 |
| audio_callback hook | 0x14bfc | 0xe19c | 0x11444 |
| version_resp hook | 0xac8a | 0x1088c | 0x1502c |
| cmd_dispatch hook | 0x1f397 | 0x21243 | 0x24407 |
| IRQ trampoline | 0x205a8 | 0x229b0 | 0x25fe0 |
| descriptor table | 0x18428 | 0x1ab60 | 0x1da60 |
| retired_audio end | 0x19eb8 | 0x1c270 | 0x1ea84 |

---

## 3. Full Build Pipeline

### Repository Structure

```
firmware/
  CMakeLists.txt          # Host-side builds (tests, lab, offline tools)
  src/                    # Host-side DSP engine (engine.cpp, lab.cpp, program.cpp)
  include/                # Public headers
  target/                 # ARM target code
    link/                 # Main firmware: link_firmware.cpp, stock_chain_firmware.cpp
      usb_nam.ld          # Final linker script (USB NAM controls build)
      link_firmware.ld    # Basic linker script
      listening.ld        # Listening build linker script
      presets.ld          # Preset bank linker script
      fx_blocks.ld        # FX blocks linker script
      driver_timing.ld    # Driver timing linker script
    a2/                   # A2 Lite inference engine
    board/                # Board-level drivers (codec, transport, startup)
    hardware/             # RT1176 backend, handoff, startup clock
    standalone/           # Standalone prototype
    hybrid/               # Hybrid stock-wrapper builds
    ...
  tools/                  # Build and staging scripts
    build_link_firmware.py    # Main ARM cross-compilation script
    build_public_v3.py        # V3 public build orchestrator
    stage_public_v3.py        # Staging gatekeeper with evidence checks
    nux_container_lab.py      # NUX DFU container parser/builder
    ...
  ports/v3/               # V3 port adapter
    prepare.py            # Source-level address translation
    relocations.json      # V1.5.6 -> V3.0.5 PP address map (167 entries)
    image.py              # V3-specific image builder
    test_staging.py       # Staging rejection tests
    test_runtime.py       # Runtime validation
  research/               # Emulation and testing scripts
  models/                 # NAM model files
  artifacts/              # Build artifacts
  third_party/            # NAM, Eigen, JSON libraries
  tests/                  # Host-side unit tests
```

### Build Pipeline Steps

#### Step 1: Source Preparation (prepare.py)

```
V1.5.6 sources  -->  prepare.py (with relocations.json)  -->  Generated sources
                     |
                     +-- Regex address translation
                     +-- SHA/version/identity replacement
                     +-- Linker script modifications
                     +-- File-specific overrides
```

Output: `<build_dir>/generated/` tree mirroring target/, research/, tools/

#### Step 2: ARM Cross-Compilation (build_link_firmware.py)

Called via the generated sources tree. Key settings:

**Compiler:** Clang (via Zig cc)
**Target:** `arm-none-eabi` / `thumb-freestanding-eabihf`
**CPU:** `cortex-m7` with VFPv3-D16 FPU
**Standard:** C++17
**Optimization:** `-O2` for a2_lite/fx_blocks/cut_eq, `-Oz` for everything else

**Compiler flags (full NAMLNK23 build):**
```
--target=arm-none-eabi -mcpu=cortex-m7 -mthumb
-mfpu=vfpv3-d16 -mfloat-abi=hard -std=c++17
-Wall -Wextra -Werror -ffreestanding -fno-builtin
-ffp-contract=off -fno-exceptions -fno-rtti
-fno-unwind-tables -fno-asynchronous-unwind-tables
-ffunction-sections -fdata-sections
-DMPP_COMPACT_INIT -DMPP_STOCK_V3
-DMPP_REFERENCE_ORDER -DMPP_M7_CONV -DMPP_FAST_BYPASS
-DMPP_M7_DENSE -DMPP_PRIME_STATE -DMPP_IRQ_TIMING
-fomit-frame-pointer -DMPP_LISTENING -DMPP_EARLY_OUTPUT
-DMPP_OUTPUT_BUFFER -DMPP_PRESET_BANK -DMPP_EFFECT_PROFILER
-DMPP_CACHE_LINE_PRIME -DMPP_TUNER -DMPP_FX_BLOCKS
-DMPP_CUT_EQ -DMPP_RESPONSIVE_CONTROLS -DMPP_M7_POINTER_TAPS
-DMPP_ADC_SHORT_DELAY -DMPP_GLOBAL_BUFFER -DMPP_DRIVER_TIMING
-DMPP_ACTIVE_CHAIN_PROTOTYPE -DMPP_ACTIVE_CHAIN_RELEASE
-DMPP_USB_NAM_CONTROLS -DMPP_PITCH_QUALITY_PROTOTYPE
-DMPP_PITCH_QUALITY_RELEASE
```

**Feature dependency chain:** Each feature flag requires its predecessors. The full
chain from basic to complete is:
```
stock-chain -> m7-conv -> fast-bypass -> m7-dense -> prime-state ->
irq-timing -> listening -> early-output -> output-buffer ->
preset-bank -> performance -> tuner -> fx-blocks -> cut-eq ->
responsive-controls -> nam-pointer -> adc-short-delay ->
global-buffer -> driver-timing -> active-chain ->
usb-nam-controls -> pitch-quality
```

Optional additions on top: `--bluetooth-audio` (NAMLNK23-r2), `--daisy-wah` (NAMLNK24)

#### Step 3: Linking (Zig cc)

```
zig cc -target thumb-freestanding-eabihf -mcpu=cortex_m7
  -nostdlib -Wl,--gc-sections -Wl,--build-id=none
  -Wl,-e,mpp_stock_amp_init
  -Wl,-T,<linker_script>
  -Wl,-u,mpp_active_dispatch
  -Wl,-u,mpp_link_irq -Wl,-u,mpp_track_dwt_reset
  -Wl,-u,mpp_codec_startup_write
  <object_files> -o nam-link-offline.elf
```

**Linker script selection** depends on feature level:
- Basic: `link_firmware.ld`
- Listening: `listening.ld`
- Presets: `presets.ld`
- FX blocks: `fx_blocks.ld`
- Driver timing: `driver_timing.ld`
- USB NAM controls: `usb_nam.ld` (final)

**Post-link validation:**
- No undefined symbols
- ELF section analysis for region bounds

#### Step 4: Image Building (image.py / preset_image.py)

Merges the compiled ELF into a copy of the stock firmware payload:
- Verifies stock firmware SHA-256
- Audits descriptor table ownership
- Checks for unclassified storage references
- Validates compressed initializer data via Unicorn emulation
- Writes ELF sections into retired code regions
- Patches hook entry points (jump trampolines)
- Blanks preset bank storage
- Validates all changes are within allowlisted spans

**Hook patching methods:**
1. **PC-relative load jump:** `DFF800F0` + 4-byte Thumb target address (with optional NOP alignment)
2. **BL branch:** Encoded Thumb BL instruction for in-range targets
3. **Pointer replacement:** Direct 4-byte address replacement for dispatch tables

#### Step 5: Container Packaging (stage_public_v3.py)

Wraps the modified payload back into a NUX DFU container:
- Requires all evidence reports (arm, storage, runtime, chain) to pass
- Verifies build provenance (source hashes, linker hashes, compiler flags)
- Uses `nux_container_lab.py` Container class for same-length rebuild
- Validates container round-trip, header preservation, vector table integrity
- Outputs: `NAMLNK23-public-v3-test.bin` + `NAMLNK23-review.json`

### Linker Script Memory Layout (usb_nam.ld, V1.5.6 addresses)

```
CODE (rx):       ORIGIN = 0x1a0a4, LENGTH = 0x13e4   -> Retired amp model code
AUDIO_BODY (rx): ORIGIN = 0x14c04, LENGTH = 0x304    -> Retired audio callback body
STATE (rw):      ORIGIN = 0x202e4020, LENGTH = 0x2afe0 -> RAM state/BSS
BANKCODE (rx):   ORIGIN = 0x2030f000, LENGTH = 0x5000  -> Copied code in RAM
```

The BANKCODE section is loaded from flash (`AT(0x303a6000)`) into RAM at startup.
This is where most of the feature code lives (FX, presets, effects, tuner, etc.).

### Source Files Compiled (Full NAMLNK23 Build)

```
target/a2/a2_lite.cpp                    (-O2)
target/link/model_receiver.cpp           (-Oz)
target/link/sysex_codec.cpp              (-Oz)
target/link/stock_chain_firmware.cpp      (-Oz)
target/link/irq_timing.cpp              (-Oz)
target/link/listening.cpp                (-Oz)
target/link/preset_bank.cpp             (-Oz)
target/link/preset_runtime.cpp          (-Oz)
target/link/tuner.cpp                   (-Oz)
target/link/fx_blocks.cpp               (-O2)
target/link/fx_runtime.cpp              (-Oz)
target/link/reply_transport.cpp         (-Oz)
target/link/cut_eq.cpp                  (-O2)
target/link/cut_eq_runtime.cpp          (-Oz)
target/link/codec_startup.cpp           (-Oz)
target/link/global_buffer.cpp           (-Oz)
target/link/active_chain.cpp            (-Oz)
target/link/nam_controls.cpp            (-Oz)
target/link/nam_controls_runtime.cpp    (-Oz)
target/link/usb_audio.cpp               (-Oz)
target/link/bluetooth_audio.cpp         (-Oz, if --bluetooth-audio)
```

### NUX DFU Container Format

Parsed by `nux_container_lab.py`:

```
Header: "NUX DFU" + format_byte(0 or 2) + container_length(LE32)
Product string at offset 20 (256 bytes, null-terminated)
Section directory at offset 0x224:
  TEXT section: release notes/metadata
  BINA section: firmware payload records
  EXTR section: (format 2 only) extra data

BINA section: stream of 540-byte records
  Record 0 (setup): opcode 0x0001, identity[8] XOR 0xFF, version[8] XOR 0xFF
  Records 1..N (pages): opcode 0x0004, 512-byte payload chunk

HID upload: each 540-byte record -> nine 60-byte HID reports
```

**PP container:** Product="MIGHTY PLUG PRO DFU", Identity=PLUGXDFU, Version=20240812
**Space container:** Product="MIGHTY SPACE DFU", Identity=SPACEDFU, Version=20241014

---

## 4. Space-Adapted prepare.py

### File Location

`~/Guitar/mighty-tone/research/firmware/space_prepare.py`

### Key Differences from PP prepare.py

| Aspect | PP (ports/v3/prepare.py) | Space (space_prepare.py) |
|--------|--------------------------|--------------------------|
| Relocation source | relocations.json (167) | space-relocations-composed.json (167) |
| Mapping direction | V1.5.6 -> PP | V1.5.6 -> Space (composed) |
| Target SHA | e971240a... (PP payload) | 29f0fa18... (Space payload) |
| Version string | 'V3.0.5 Original' | 'V3.0.4 Space' |
| Firmware identity | NAMLNK23 | SPCNAM01 |
| Build flag | -DMPP_STOCK_V3 | -DMPP_STOCK_SPACE |
| retired_audio | 0x1c0e8 - 0x1c270 | 0x1e8fc - 0x1ea84 |
| nam_engine | 0x1c45c - 0x1d830 | 0x1f35c - 0x20730 |
| AUDIO_BODY redirect | 0xe1a4 -> 0x1c0e8 | 0x1144c -> 0x1e8fc |

### Linker Script Translation (usb_nam.ld)

After regex translates V1.5.6 addresses to Space addresses:
```
CODE (rx):       ORIGIN = 0x1f35c, LENGTH = 0x13e4  (auto-translated)
AUDIO_BODY (rx): ORIGIN = 0x1144c, LENGTH = 0x304   (auto-translated)
```

After hardcoded replacements:
```
CODE (rx):       ORIGIN = 0x1f35c, LENGTH = 0x13d4  (0x1f35c + 0x13d4 = 0x20730)
AUDIO_BODY (rx): ORIGIN = 0x1e8fc, LENGTH = 0x188   (0x1e8fc + 0x188 = 0x1ea84)
```

Both regions match the Space injection boundaries exactly.

### Space Injection Regions

```
retired_audio: 0x1e8fc - 0x1ea84 (392 bytes, 0x188)
  Purpose: Retired audio callback body; holds listening/interrupt code

nam_engine:    0x1f35c - 0x20730 (5076 bytes, 0x13d4)
  Purpose: Retired amp model initializer; holds main NAM processing code
```

These correspond to the PP regions with identical sizes:
- PP retired_audio: 0x1c0e8 - 0x1c270 (392 bytes) -> Space: 0x1e8fc - 0x1ea84 (392 bytes)
- PP nam_engine: 0x1c45c - 0x1d830 (5076 bytes) -> Space: 0x1f35c - 0x20730 (5076 bytes)

### Remaining Work (Not in space_prepare.py)

1. **space_image.py** - Space-specific image builder (equivalent to ports/v3/image.py)
   - Must use Space stock SHA, descriptor table offset (0x1da60), and hook entry points
   - Must validate Space-specific storage layout and compressed initializer data
   - Must use Space injection bounds for ELF section placement validation
   - Must check for "SPACEDFU" identity in container setup record

2. **Container handling** - nux_container_lab.py needs Space product string support
   - Current code checks for "MIGHTY PLUG PRO DFU"; Space uses "MIGHTY SPACE DFU"
   - Container format is identical (format byte 2, same record structure)

3. **Hook entry point patching** - Space-specific addresses from space-hooks-pure.json
   - 11 hook points verified for Space
   - color_cycling and button_handler are Space-specific hooks (not in V1.5.6 map)

4. **Physical validation** - All offline evidence must be re-collected for Space
   - ARM emulation tests
   - Storage contract validation
   - Runtime regression tests
   - Pitch chain validation

5. **Descriptor table analysis** - Space descriptors at offset 0x1da60
   - Storage ownership audit needed (which descriptor owns the bank area)
   - Compressed initializer data verification via Unicorn

### Space DFU Container Details

```
File: NGA30W_V3.0.4.bin
Size: 15,009,675 bytes
SHA-256: 6694103e6d8dd5c98bc2cfae39a7132ed5d6e80a4f9a924da2082fd416d4e2c7

Payload size: 14,229,504 bytes
Payload SHA-256: 29f0fa18c68ceadc75deff77b9203744869b7352dfec1dd3235cd96eabb9e930

Container format: NUX DFU, format byte 2
Product: "MIGHTY SPACE DFU"
Identity: SPACEDFU (bytes XOR 0xFF in setup record)
Version: 20241014 (bytes XOR 0xFF in setup record)

Sections:
  TEXT: offset 15009176, size 243
  BINA: offset 956, size 15008220
  EXTR: offset 15009419, size 256
```
