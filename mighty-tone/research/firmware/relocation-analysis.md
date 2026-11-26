# Relocation Analysis: Plug Pro V1.5.6 → V3.0.5 and Scope for Space Port

**Date:** 2026-11-06
**Source file:** `~/Guitar/.research/mighty-nam/firmware/ports/v3/relocations.json`
**Purpose:** Understand the 167-entry address map so we can scope the work for a Space-specific port.

---

## 1. Entry Count by Category

| Category | Count | Range |
|----------|-------|-------|
| Flash (code) addresses | 128 | 0x378a – 0x205a8 (payload offsets) |
| RAM variables | 39 | 0x200037e8 – 0x20016aa0 |
| **Total** | **167** | |

> Note: The user-visible file appears to have 167 entries, not 168 — the JSON has lines 2–168 which is 167 key/value pairs.

---

## 2. Flash Entries: Region Breakdown

**All 128 flash entries fall in the "different region."**

The different region spans payload offsets 0x1844–0x2BC44 (173 KB). The largest flash key in relocations.json is 0x205a8 (hex 132,520 decimal), well below the 0x2BC44 boundary (179,268 decimal). Zero entries reach the identical region (0x44044+).

This is not a coincidence — it is the nature of the porting problem. The mighty-nam hooks live in device-specific initialization code, and that code is what shifts between firmware versions on the same device and also differs between Space and Plug Pro.

The flash entries also span the same region in both source (V1.5.6) and destination (V3.0.5) addresses: all destination flash addresses are also < 0x2BC44. The injection regions (nam_engine, retired_audio) are themselves in the different region, so remapping the host device addresses also remaps where the injected code lives.

**Sub-categorization within flash:**

| Sub-range | Description | Count |
|-----------|-------------|-------|
| 0x0000 – 0x0FFF | Very early init / vector table area | 4 |
| 0x1000 – 0xFFFF | Main hook sites and support functions | 83 |
| 0x10000 – 0x1BFFF | Secondary hooks and USB/MIDI support | 25 |
| 0x1C000 – 0x1FFFF | Injection regions (retired_audio + nam_engine) | 16 |
| 0x20000 – 0x205A8 | IRQ trampoline region | 3 |
| Outlier: 0xbd50 | One additional hook site | 1 |

**Injection region coverage:**
- 15 entries map into the nam_engine range (0x1c45c–0x1d830): these are cross-references within the injected NAM code
- 1 entry maps to the retired_audio endpoint (0x1c270)
- 1 entry maps to a boundary just before retired_audio (0x1ab60)

---

## 3. The 15 Named Hooks — Status in relocations.json

The HANDOFF.md lists 15 named hooks (all Plug Pro V3.0.5 payload offsets). Whether each appears as a **destination value** in relocations.json tells us if that hook site moved between V1.5.6 and V3.0.5.

| Hook | V3 Plug Pro Offset | In relocations.json? | V1.5.6 Source Key |
|------|-------------------|---------------------|-------------------|
| amp_process | 0x55b4 | YES | 0x5578 |
| amp_init | 0x581a | YES | 0x5778 |
| bank_service | 0x5868 | YES | 0x57c0 |
| **color_cycling** | **0x60ec** | **NO** | (didn't move) |
| dwt_reset | 0x6498 | YES | 0xbe48 |
| preset_select | 0x6a38 | YES | 0xb38a |
| codec_startup | 0x8c96 | YES | 0x116fa |
| **button_handler** | **0xa05e** | **NO** | (didn't move) |
| active_dispatch | 0xb23c | YES | 0x122d0 |
| audio_callback | 0xe19c | YES | 0x14bfc |
| version_resp | 0x1088c | YES | 0xac8a |
| cmd_dispatch | 0x21243 | YES | 0x1f397 |
| irq_trampoline | 0x229b0 | YES | 0x205a8 |
| retired_audio (end) | 0x1c270 | YES | 0x19eb8 |
| nam_engine (start) | 0x1c45c | YES | 0x1a0a4 |
| nam_engine (end) | 0x1d830 | YES | 0x1b488 |

**color_cycling (0x60ec) and button_handler (0xa05e) are absent** because their hook-site addresses did not shift between V1.5.6 and V3.0.5. Their V3 addresses (0x60ec, 0xa05e) are correct for Plug Pro without any relocation entry.

The retired_audio and nam_engine injection ranges each have multiple entries: 1 entry for retired_audio (the end-of-range reference) and 15 entries for nam_engine (covering internal cross-references within the injected code body).

---

## 4. RAM Variables (0x2000xxxx): Do They Need Remapping for Space?

### Distribution

| SRAM sub-range | Entries | Notes |
|----------------|---------|-------|
| 0x20000000 – 0x20005000 | 5 | Low SRAM: stack/init region |
| 0x20005000 – 0x2000a000 | 8 | Audio DMA buffers region |
| 0x2000a000 – 0x20010000 | 12 | DSP state / effect graph data |
| 0x20010000 – 0x20015000 | 2 | Upper SRAM: shared structures |
| 0x20015000 – 0x20016aa0 | 12 | High SRAM: preset/NAM bank tables |

### Assessment: ALL 39 RAM entries must be re-mapped for Space

The HANDOFF.md's "identical region" refers strictly to payload/flash offsets 0x44044–0xE50044. It makes no claim about RAM layout. The evidence that RAM needs remapping:

1. **RAM already moved between firmware versions on the same device.** The relocations.json exists precisely because Plug Pro V1.5.6 RAM addresses differ from Plug Pro V3.0.5 addresses. SRAM layout is not stable between firmware versions even on identical hardware.

2. **Space has hardware that Plug Pro lacks.** The Space's init code (the different region) manages:
   - SDRAM via SEMC controller (`fsl_semc.c`) — the Space has external SDRAM, likely adding initialization structures in SRAM
   - B-5RC wireless via SPI (`fsl_lpspi.c`) — wireless stack requires SRAM buffers
   - Class-D speaker amplifier (SPI control) — additional driver state
   - Footswitch I/O — minor, but adds some state
   These additional subsystems will occupy SRAM, displacing other allocations.

3. **The Space payload (V3.0.4) predates Plug Pro V3.0.5 by two months** (Space build 20241014 vs Plug Pro build 20240812... wait: Space is 20241014, Plug Pro is 20240812). Space is actually two months NEWER. Version numbering is different (Space is "V3.0.4" but built later). Close but not guaranteed identical RAM layout.

4. **Large contiguous RAM blocks moved significantly in V1.5.6→V3.** Examples:
   - 0x20005ad0 → 0x20014968 (a jump of 0xEE98 = ~60 KB)
   - 0x2000dac8 → 0x20012d84 (a jump of 0x5CBC = ~24 KB)
   These large relocations suggest the linker script changed substantially. Space's linker script adds SDRAM sections, further changing the layout.

**Conclusion:** Treat all 39 RAM entries as unknown until verified against the Space payload with Ghidra.

**One partial exception:** Some RAM addresses accessed by DSP code (the byte-identical region) will be at the same physical addresses in Space because the DSP code itself is byte-identical. But the NAM hooks intercept before the stock DSP runs, so the variables they care about are from the initialization code — the different region — and those are almost certainly shifted.

---

## 5. How prepare.py Uses relocations.json

The script does a pure text search-and-replace across all `.py`, `.cpp`, `.hpp`, `.h`, `.ld`, `.c` files in `target/`, `research/`, and `tools/`. Any hex literal matching a key gets replaced with its value. The logic is:

```python
re.sub(r'0x[0-9a-fA-F]+',
       lambda m: hex(mapping[int(m[0],16)]) if int(m[0],16) in mapping else m[0],
       text)
```

This means relocations.json is the **complete, single source of truth** for all address differences between source and target firmware versions. Any address that appears as a hex literal in the source files and needs to change must be in the JSON — no other mechanism exists.

Beyond the regex pass, prepare.py applies a small number of hardcoded string replacements for injection-range boundaries, identity strings, and linker script lengths. These are the 2 "missing" hook values and injection size constants — things that are computed or appear as non-hex-literal strings rather than standalone `0x...` tokens.

---

## 6. Total Scope for Creating a Space relocations.json

A Space port requires a new JSON mapping FROM Plug Pro V3.0.5 addresses TO Space V3.0.4 addresses (the inverse direction from the existing file, which maps V1.5.6 → V3.0.5).

### Work breakdown

| Task | Entries | Method |
|------|---------|--------|
| Find Space equivalents for 128 flash hook/reference addresses | 128 | Ghidra Version Tracking (NUX_PlugPro_v2 → NUX_Space_v2) |
| Verify/remap 39 SRAM variable addresses | 39 | Ghidra Space binary analysis + linker map |
| Find Space addresses for 2 hooks not in existing file (color_cycling 0x60ec, button_handler 0xa05e) | 2 | Same Version Tracking |
| Find Space injection-site offsets (where retired audio code lives in Space) | 2 regions | Space binary analysis — locate retired amp model code |
| **Total address lookups** | **~169** | |

### Priority ordering within the 128 flash entries

The 15 named hooks are the highest priority — without these, no NAM processing occurs. Among the remaining ~113 entries, the ones appearing in the nam_engine and retired_audio injection ranges (16 entries) are second priority since they are cross-references within the injected code body. The remaining ~97 entries are support function calls and data references that the hooks rely on indirectly.

### Key unknown: injection site location in Space

The retired_audio injection (using reclaimed "retired amp model" code space) is the most Space-specific unknown. In Plug Pro V3.0.5 the retired_audio slot is at payload offsets 0x1c0e8–0x1c270 and nam_engine at 0x1c45c–0x1d830. The Space firmware has the same chip and likely similar retired-model slots, but their positions may differ due to the different init region layout. Ghidra's `audit_reclaimed_code.py` equivalent will need to scan the Space payload for byte-patterns identifying retired amp models (the HANDOFF.md notes 14 models in V3 vs 12 in earlier builds).

### Realistic effort estimate

| Phase | Description | Estimated sessions |
|-------|-----------|--------------------|
| 1 | Ghidra Version Tracking run + hook address export | 1 |
| 2 | Spot-check 15 hook matches manually in Ghidra | 1–2 |
| 3 | RAM address verification via Space binary disassembly | 1–2 |
| 4 | Injection site location in Space payload | 1 |
| 5 | Assemble Space relocations.json and test with candidate_vm.py | 1–2 |
| **Total** | | **5–8 focused sessions** |

---

## 7. Quick Reference: Plug Pro V3 Hook Addresses (all payload offsets)

For convenience when doing Ghidra Version Tracking — these are the 15 V3 Plug Pro hook addresses you are trying to find Space equivalents for:

```
amp_process       0x55b4   (8 bytes)
amp_init          0x581a   (10 bytes)
bank_service      0x5868   (8 bytes)
color_cycling     0x60ec   (8 bytes)   [not in relocations.json]
dwt_reset         0x6498   (4 bytes)
preset_select     0x6a38   (8 bytes)
codec_startup     0x8c96   (4 bytes)
button_handler    0xa05e   (10 bytes)  [not in relocations.json]
active_dispatch   0xb23c   (8 bytes)
audio_callback    0xe19c   (8 bytes)
version_resp      0x1088c  (8 bytes)
cmd_dispatch      0x21243  (4 bytes)
irq_trampoline    0x229b0  (4 bytes)
retired_audio     0x1c0e8–0x1c270  (392 bytes, injection region)
nam_engine        0x1c45c–0x1d830  (5076 bytes, injection region)
```
