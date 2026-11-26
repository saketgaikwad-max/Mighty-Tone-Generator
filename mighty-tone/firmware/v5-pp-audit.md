# V5 Firmware PP-Inheritance Audit
## NUX Mighty Space SPCNAM01 — `firmware/v5/src/`

**Date:** 2026-11-19  
**Build audited:** `v5/out/NGA30W_SPCNAM01_v5_seeded_r5.bin` (identity `SPCNAM01`, pitch-quality release)  
**Reference table:** `firmware/space-re-full-address-table.json`  
**Reference analysis:** `firmware/rea-audio-analysis.md`  
**Base address convention:** firmware binary at 0x0 (ITCM flash alias = `0x30000000 + offset`).

---

## Executive Summary

**Zero active PP-inherited addresses exist in the r5 binary** as shipped.  
The `space-re-full-address-table.json` conclusion ("needs_fix is empty") holds for all code that is compiled and linked into the r5 SPCNAM01 build.

However, the audit uncovered:
- **1 latent PP address** in the source (`0x200006f8` in `bluetooth_audio.cpp`) — not compiled in r5
- **1 missing Space function** that causes a real audio deficit (`0x1692e` global EQ, skipped by design — not a PP inheritance, but the most important audio-quality gap)
- **1 disabled hook** that blocks all NAM/app communication (`0x24407` flash word, V5 hook not installed)
- **4 Space addresses needed** that are not yet formally tabulated in the JSON (all HIGH confidence from REA)

---

## Part 1 — Complete Address Inventory

Every hardcoded address found in `v5/src/target/link/*.cpp`, `v5/src/target/link/*.hpp`, and directly referenced source files, cross-referenced against `space-re-full-address-table.json`.

Legend:
- ✅ **Space-verified**: address is explicitly in the JSON table (HIGH confidence)
- ✅* **Space-verified (meta note)**: address confirmed in table's `_meta.previously_verified_not_reinvestigated` list
- ⚠️ **REA-HIGH, not in JSON table**: confirmed in `rea-audio-analysis.md` as HIGH confidence but not formally tabulated
- ⚠️⚠️ **PP-inherited / unknown**: address does not appear in either the JSON table or the REA analysis
- 💀 **Dead code**: address exists in V5 source but is never compiled into r5

### 1.1 Audio Callback — `stock_chain_firmware.cpp`

| Address | Usage in V5 | Table entry | Status |
|---------|-------------|-------------|--------|
| `0x2001a800`, `0x2001a880` | RX DMA buffer addresses | meta note | ✅* |
| `0x2001a900`, `0x2001a980` | TX DMA buffer addresses | meta note | ✅* |
| `0x158ad` → `0x158ac` | Block tick / housekeeping | E.block_tick | ✅ HIGH |
| `0x11139` | USB record gain/limiter | E.usb_audio | ✅ HIGH |
| `0xad61` → `0xad60` | USB audio I/O ring | E.usb_audio | ✅ HIGH |
| `0x111c1` → `0x111c0` | USB playback gain/limiter | E.usb_audio | ✅ HIGH |
| `0x11939` → `0x11938` | TDM deinterleave (ADC → `0x2000af40`) | meta note | ✅* |
| `0x118c9` → `0x118c8` | DC block 2-ch (`afa0,af80→b040,b060`) | meta note | ✅* |
| `0x377f` → `0x377e` | Scale by gain constant | meta note | ✅* |
| `0x11b61` → `0x11b60` | Dual-ADC crossfade | meta note | ✅* |
| `0x2000aec8` | Front-end state base (`fe`) | E.front_end_state | ✅ HIGH |
| `0x2000aec8+0x78` = `0x2000af40` | TDM deinterleave destination | E.front_end_state | ✅ HIGH |
| `fe+0x2e` = `0x2000af80` | Slot 2 buffer (+20 dB ADC) | E.front_end_state | ✅ HIGH |
| `fe+0x36` = `0x2000afa0` | Slot 3 buffer (guitar low-gain ADC) | E.front_end_state | ✅ HIGH |
| `fe+0x5e` → `0x2000b040` | ADC1 output buffer | E.front_end_state | ✅ HIGH |
| `fe+0x66` → `0x2000b060` | ADC2 output buffer | E.front_end_state | ✅ HIGH |
| `fe+0x78` → `0x2000af40` | Deinterleave destination | E.front_end_state | ✅ HIGH |
| `fe[0x11]` = `0x2000af0c` | ADC gain −1.0 | E.front_end_state | ✅ HIGH |
| `fe[0x12]` = `0x2000af10` | ADC gain +0.1 | E.front_end_state | ✅ HIGH |
| `fe[0x13]` = `0x2000af14` | ADC gain ×1.8076 | E.front_end_state | ✅ HIGH |
| `0x2000aec8+0x238` | V5 mono guitar buffer `x` | E.front_end_state | ✅ HIGH |
| `0x6f99` → `0x6f98` | Master wrapper + dispatcher | E.master_wrapper | ✅ HIGH |
| `0x9763` → `0x9762` | GPT1 start | E.gpt1_timer | ✅ HIGH |
| `0x9771` → `0x9770` | GPT1 stop | E.gpt1_timer | ✅ HIGH |
| `0x400ec000..0x400ec010` | GPT1 registers | E.gpt1_timer | ✅ HIGH |
| `0x20014928` | Clock Hz word (= 24 000 000) | E.clock_hz_word | ✅ HIGH |
| `0x2001492c` | GPT1 CNT latch word | E.tick_word | ✅ HIGH |
| `0xac4d` → `0xac4c` | V3 audio IRQ handler (IRQ wrapper) | meta note | ✅* |
| `0x2000687c` | Preset pointer (D.ptr_block) | D.ptr_block | ✅ HIGH |
| `0x20006884` | Settings pointer (D.ptr_block+8) | D.ptr_block / D.settings_byte_* | ✅ HIGH |
| `0xe000ed04` | ARM ICSR (system) | — | ✅ SYSTEM |
| `0xe000ef50` | ARM I-cache invalidate (system) | — | ✅ SYSTEM |
| `0xe000ef68` | ARM D-cache clean by MVA (system) | — | ✅ SYSTEM |

**Missing from V5 audio path (Space addresses skipped by design):**

| Space address | Function | Impact | REA confidence |
|---------------|----------|--------|----------------|
| `0x1692f` → `0x1692e` | **Global EQ** (12-band graphic, main route) | **−3 dB avg, −7 dB at 82 Hz factory; up to −27 dB if user levels raised** | HIGH |
| `0x37cf` → `0x37ce` | Input gate | Unity except when settings[5]/[9] ≠ 0 | HIGH |
| `0x363d` → `0x363c` | 25 Hz input HPF | DC/sub-sonic into NAM | HIGH |
| `0x167d7` → `0x167d6` | Aux 12-band EQ + aux mix | Aux-in silent | HIGH |

### 1.2 Output Volume — `listening.cpp`

| Address | Usage | Table entry | Status |
|---------|-------|-------------|--------|
| `0x2000687c` | Preset pointer | D.ptr_block | ✅ HIGH |
| `0x20006884` | Settings pointer | D.ptr_block | ✅ HIGH |
| `0x2000af38` | Route gain table (main=2.0, hp=0.3359) | meta note | ✅* |
| `0x248c0` | Master volume table (100 entries) | meta note | ✅* |

**Settings bytes used in `mpp_output_volume`:**

| Offset | Meaning | Table entry | Status |
|--------|---------|-------------|--------|
| `+6` | Route (0=main, 1=headphone) | D.settings_byte_6_route | ✅ HIGH |
| `+7` | Main-R mute | D.settings_byte_7_mute | ✅ HIGH |
| `+0x17` | Master knob | D.settings_byte_0x17_master | ✅ HIGH |

### 1.3 Active Chain — `active_chain.cpp`

| Address | Usage | Table entry | Status |
|---------|-------|-------------|--------|
| `0x2000687c` | Preset pointer | D.ptr_block | ✅ HIGH |
| `0x20010280`, `0x200102a0` | Chain output L/R buffers | B.chain_buffers | ✅ HIGH |
| `0x200102c0` | Per-node fade gains | B.chain_buffers | ✅ HIGH |
| `0x200005c0`, `0x200005c4` | Node input buffer pointers | B.node_records | ✅ HIGH |
| `0x20000520+id*12` | Callback table lookup | B.callback_table | ✅ HIGH |
| `0xd909` → `0xd908` | Route manager | B.route_manager | ✅ HIGH |

### 1.4 Fast Dispatch — `stock_chain_firmware.cpp` (`mpp_fast_dispatch`)

| Address | Usage | Table entry | Status |
|---------|-------|-------------|--------|
| `0x2000687c` | Preset pointer in ASM | D.ptr_block | ✅ HIGH |
| `0xda3d` | Dispatcher skip-stage return | B.active_dispatch | ✅ HIGH |
| `0xda3f` | Dispatcher next-stage return | B.active_dispatch | ✅ HIGH |

> **Note:** `mpp_fast_dispatch` is **dead code** in r5. The `0xda32` patch site is never installed by `space_image_builder_v5.py`. This entire function is listed as `dead_or_cosmetic_in_source` in the JSON table.

### 1.5 Tail Resume — `stock_chain_firmware.cpp` (`mpp_tail_resume`)

| Address | Usage | Table entry | Status |
|---------|-------|-------------|--------|
| `0x2000687c` | Preset pointer | D.ptr_block | ✅ HIGH |
| `0x20003ba0` | Stage-7 (delay) state base | E.misc_stock_ram | ✅ HIGH |
| `0x200043c4` | Stage 1-6 state base | E.misc_stock_ram | ✅ HIGH |
| Offsets +0, +1, +12, +40/44 | Struct field writes into effect state | *implicit from E.misc_stock_ram* | ✅ HIGH (prior verification) |

### 1.6 Codec Startup — `codec_startup.cpp`

| Address | Usage | Table entry | Status |
|---------|-------|-------------|--------|
| `0x9e6d` → `0x9e6c` | Codec I²C write (21 regs) | E.codec | ✅ HIGH |
| `0x200002a8`, `0x200002b2` | ADC/DAC readback bytes | E.codec | ✅ HIGH |
| `0x2000027e` | Codec reg 0x0A shadow | E.codec | ✅ HIGH |

### 1.7 Preset Runtime — `preset_runtime.cpp`

| Address | Usage | Table entry | Status |
|---------|-------|-------------|--------|
| `0x200068b4`, `0x20006934`, `0x20015d98` | Live preset copies | A.live_preset_copies | ✅ HIGH |
| `0x20006884` | Settings pointer | D.ptr_block | ✅ HIGH |
| `0x2000688c` | State pointer | D.ptr_block | ✅ HIGH |
| `0x99b1` | Flash read primitive | A.flash_primitives | ✅ HIGH |
| `0x98d5` | Flash erase primitive | A.flash_primitives | ✅ HIGH |
| `0x9965` | Flash program primitive | A.flash_primitives | ✅ HIGH |

### 1.8 USB Audio — `usb_audio.cpp`

| Address | Usage | Table entry | Status |
|---------|-------|-------------|--------|
| `0x2000c81c` | USB class ring state guard pointer | E.usb_audio | ✅ HIGH |
| `0x20013df0` | Expected ring sentinel value | E.usb_audio | ✅ HIGH |
| `0x20019658` | USB record PCM buffer | E.usb_audio | ✅ HIGH |
| `0x20019758` | USB playback PCM buffer | E.usb_audio | ✅ HIGH |
| `0x11139` | USB record gain/limiter | E.usb_audio | ✅ HIGH |
| `0xad61` | USB audio I/O | E.usb_audio | ✅ HIGH |
| `0x111c1` | USB playback gain/limiter | E.usb_audio | ✅ HIGH |
| `0x2000687c` | Preset pointer (NAM gain decode) | D.ptr_block | ✅ HIGH |

### 1.9 SysEx / Reply transport — `stock_chain_firmware.cpp`, `tuner.cpp`, `reply_transport.cpp`

| Address | Usage | Table entry | Status |
|---------|-------|-------------|--------|
| `0x15239` → `0x15238` | SysEx send | C.sysex_send | ✅ HIGH |
| `0x1440f` → `0x1440e` | Reply builder (cmd, sub, data, len, ch) | C.reply_builder | ✅ HIGH |

### 1.10 Bluetooth Audio — `bluetooth_audio.cpp`

| Address | Usage | Table entry | Status |
|---------|-------|-------------|--------|
| `0x200006f8` | Headphone master gain smoother output | **ABSENT from table** | ⚠️⚠️ **PP-INHERITED** |

> **Critical context:** `MPP_BLUETOOTH_AUDIO` is **NOT** in the r5 build defines. `bluetooth_audio.cpp` is **not compiled or linked** into the r5 binary. This PP address is currently **unreachable**, but it activates immediately if `--bluetooth-audio` is added to the build.
>
> Space V3.0.4 uses `0x2000af2c`/`0x2000af34` for the main/headphone gain output registers (from `rea-audio-analysis.md` Section 2 and 3.4). The correct Space address for the completed headphone smoother gain is **not yet determined**; it needs REA confirmation before `--bluetooth-audio` can be safely enabled.

### 1.11 IRQ Timing — `irq_timing.cpp`

| Address | Usage | Table entry | Status |
|---------|-------|-------------|--------|
| `0xe0001000` | DWT CTRL | ARM DWT (system) | ✅ SYSTEM |
| `0xe0001004` | DWT CYCCNT | ARM DWT (system) | ✅ SYSTEM |
| `0xac4d` → `0xac4c` | IRQ handler (called inside mpp_link_irq) | meta note | ✅* |

---

## Part 2 — Verification of the 4 Audio Input Functions

The front-end in `mpp_probe_audio` calls four Space stock functions to convert raw TDM DMA → mono guitar float:

| # | V5 call | Stock address | Function | Space-verified |
|---|---------|---------------|----------|---------------|
| 1 | `0x11939` | `0x11938` | TDM deinterleave (rx → 4 slots at `0x2000af40`) | ✅ HIGH (meta note) |
| 2 | `0x118c9` | `0x118c8` | DC block 2-ch (`afa0+af80 → b040+b060`) | ✅ HIGH (meta note) |
| 3 | `0x377f` × 2 | `0x377e` | Scale by gain (`−1.0` and `+0.1`) | ✅ HIGH (meta note) |
| 4 | `0x11b61` | `0x11b60` | Dual-ADC envelope crossfade (`b040+b060 → x`) | ✅ HIGH (meta note) |

All four are Space-verified. The final `0x377f` after the crossfade applies gain `fe[0x13]` = 1.8076 (confirmed at `0x2000af14` from CRT). No PP addresses appear in the input chain.

---

## Part 3 — Tuner ADC Slot Analysis

V5 `tuner_capture.hpp` reads: `rx[(j*4+i)*4+3]` — this is TDM **slot 3** (the 4th interleaved channel), decimated 4× to 12 kHz.

Space V3.0.4 TDM layout (from `rea-audio-analysis.md` and `bluetooth_audio.cpp` comment):
- Slot 0 / Slot 1: stereo Bluetooth / line-in
- **Slot 2: +20 dB (high-gain) ADC** (headset-mic)
- **Slot 3: low-gain ADC (guitar)** ← tuner reads this ✅

The tuner correctly reads the guitar slot (slot 3), **before** the front-end crossfade. This is acoustically correct for pitch detection (raw signal, pre-gain). ✅

The comment in `stock_chain_firmware.cpp:542-544` explicitly says "Slot 3 alone is the Plug Pro layout", confirming slot 3 is the universal guitar input and the Space dual-ADC enhancement is a parallel channel that the crossfade adds.

---

## Part 4 — Global EQ Analysis (`0x1692e`)

### Why it's missing
The global EQ was never integrated into V5. The `mpp_probe_audio` function calls `0x6f99` (master wrapper) and then `mpp_output_volume`, skipping the EQ stage that stock runs between them.

### What it does (from `rea-audio-analysis.md` §3.1, HIGH confidence)
- Address: `0x1692e` → call as Thumb `0x1692f`
- Calls: `0x16004` (slot engine) on each channel; states at `0x200052d4` (slot 3) and `0x200056d8` (slot 4)
- Effect: 12-band graphic EQ, 3rd-order IIR tone net + 8 biquads per channel per 8-sample block
- Level knobs at bytes 0 and 11 of `0x20006a68` (live 14-byte param block)
- **Factory bank 0 response: +6.9 dB at 82 Hz, +1.1 dB at 1 kHz, +4.6 dB at 8 kHz, +3.0 dB mean**
- If user's saved EQ levels are raised: up to **+24 dB additional gain**

### GEQ region overlap check with V5
GEQ working state required by REA §6 preconditions:

| Required clear region | V5 `.bss` range | Overlap? |
|----------------------|-----------------|----------|
| `0x20000828..0x20000835` | `0x202e4020..0x2030ee00` | None ✅ |
| `0x200052d4..0x20005adb` (slot 3/4 state) | same | None ✅ |
| `0x200061c4..0x20006357` (pot taper table) | same | None ✅ |
| `0x20036080..0x200361ff` (scratch) | same | None ✅ |
| `.banktext` `0x2030f000..0x20313fd0` | — | None ✅ |

**All GEQ preconditions are met. The global EQ can be safely called from V5.**

### Exact code change to call global EQ

In `stock_chain_firmware.cpp`, find this block (approximately line 557–562):
```cpp
 ((void(*)(const float*,float*,float*))0x6f99)(x,mpp_link_output,chain_right);
#ifdef MPP_USB_NAM_CONTROLS
 mpp_usb_finish(mpp_link_output,chain_right);
#endif
#ifdef MPP_LISTENING
 // 0x6f99 already ends by tail-calling the preset-level stage 0x6f5d.
 mpp_output_volume(mpp_link_output,chain_right);
```

Insert the GEQ call **after** `mpp_usb_finish` and **before** `mpp_output_volume`:

```cpp
 ((void(*)(const float*,float*,float*))0x6f99)(x,mpp_link_output,chain_right);
#ifdef MPP_USB_NAM_CONTROLS
 mpp_usb_finish(mpp_link_output,chain_right);
#endif
#ifdef MPP_GLOBAL_EQ
 // Stock global EQ: 12-band graphic, slot 3/4, params at *0x20006884+0x1a->0x20006a68.
 // Only on the main (speaker) route. Preconditions verified: V5 bss 0x202e4020-0x2030ee00
 // does not overlap GEQ working regions 0x200052d4-0x20005adb, 0x20036080-0x200361ff.
 // Cost: 1× 3rd-order IIR + 8× biquad + 4× ramp, per channel per 8-sample block.
 {
  const uint8_t* s=*(const uint8_t* const*)0x20006884;
  if((uintptr_t)s>=0x20000000u&&(uintptr_t)s<=0x2003ff80u&&s[6]==0)
   ((void(*)(float*,float*,float*,float*))0x1692f)(
    mpp_link_output,chain_right,mpp_link_output,chain_right);
 }
#endif
#ifdef MPP_LISTENING
 mpp_output_volume(mpp_link_output,chain_right);
```

Then add `-DMPP_GLOBAL_EQ` to the build flags in `build_link_firmware.py` and add it to the r5 `space_image_builder_v5.py` command line.

**New flag in `build_link_firmware.py`** (after the `--pitch-quality` block):
```python
p.add_argument('--global-eq', action='store_true',
    help='NAMLNK22 stock 12-band global EQ restored in main route; requires --pitch-quality')
if a.global_eq:
    if not a.pitch_quality:
        p.error('--global-eq requires --pitch-quality')
    flags += ['-DMPP_GLOBAL_EQ']
    report.update(identity='SPCNAM01-geq', global_eq=True,
        global_eq_address='0x1692f', geq_bands=12, geq_route='main only (settings[6]==0)',
        geq_state_slots=[3,4], geq_params_ram='0x20006a68',
        physical_geq_verified=False)
```

---

## Part 5 — NAM SysEx Hook (`0x24407`)

### Status
`space-re-full-address-table.json` entry `C.nam_transfer_entry`:
> *"flash 0x24407 = command-table id 4 handler A (stock value 0x14457) … V5 hook DISABLED, so `mpp_probe_query` (the 'N' family: model/G/V/R/F/U/T/S/A/B/D/P/L) is unreachable from SysEx in the current build."*

The r5 patch list (`spcnam01-v5-plan.json`) confirms **no patch is installed at flash word `0x24407`**.

### Impact
Every command from the app that uses SysEx prefix `F0 43 58 70 04 02 N*` is silently dropped. This includes:
- NAM model load/transfer (`NL`)
- NAM controls read/write (`NG`, `NV`)
- FX block commands (`NF`)
- Preset bank commands (`NS`)
- Tuner commands (`NU`)
- Output buffer commands (`NA`, `NB`)
- Status page query (`NP`)

**All app functionality beyond basic NUX preset switching is broken** without this patch.

### Fix required in `space_image_builder_v5.py`

The stock command table is copied from flash `0x243f4` to RAM `0x20017e68` during boot (`0x14e9a`). The id-4 handler-A slot is at byte offset `4*9+1 = 37` within that table, stored at flash word `0x24407`.

V5 must overwrite that flash word so the boot copy puts V5's `mpp_probe_query` address into the RAM table. The patch is a 4-byte overwrite at flash offset `0x24407` (not Thumb-bit adjusted, as this is a data table word):

```python
# In space_image_builder_v5.py, after the existing patches:
# Redirect SysEx id-4 handler A from stub 0x14457 to V5 mpp_probe_query.
# This write targets the flash command-table at 0x243f4 + 4*9 + 1 = 0x24407.
# The boot loader copies this word to RAM 0x20017e68 + 4*9 + 1 = 0x20017e9d (unaligned 32-bit).
# C.nam_transfer_entry in space-re-full-address-table.json confirms this address.
probe_query_sym = elf_symbols['mpp_probe_query']  # Thumb pointer, odd
patch_at(payload, 0x24407, struct.pack('<I', probe_query_sym))
```

The ELF symbol `mpp_probe_query` is defined (confirmed by `.text` region) and exported via `EXTERN(mpp_probe_query)` in `usb_nam.ld`.

---

## Part 6 — Prioritized Remediation Plan

### Section A — Critical Gaps (affect audio quality or correctness RIGHT NOW)

---

#### A-1. **Global EQ missing** — `0x1692e`/`0x1692f`
- **Used address in V5:** none (function not called)
- **Correct Space address:** `0x1692e` → call as Thumb `0x1692f` (HIGH from REA)
- **In JSON table?** No — REA HIGH confidence but not formally tabulated
- **Code change:** Insert call to `0x1692f` in `stock_chain_firmware.cpp` after `mpp_usb_finish`, guarded by `#ifdef MPP_GLOBAL_EQ` (see Part 4 above)
- **Build system change:** Add `--global-eq` flag to `build_link_firmware.py`; add `-DMPP_GLOBAL_EQ` to r6 build in `space_image_builder_v5.py`
- **Audio impact:** +3 dB average broadband, +7 dB at 82 Hz at factory settings; restores full user global EQ (up to ±12 dB per level knob)
- **Confidence:** HIGH — decompiled, tested numerically in `rea-audio-geq-model.py`, overlap regions verified clear

#### A-2. **NAM SysEx hook disabled** — flash word `0x24407`
- **Used address in V5:** `0x24407` is known (C.nam_transfer_entry HIGH) but the patch is never installed
- **Correct Space address:** `0x24407` = flash cmd-table id-4 handler-A; boot copies it to RAM `0x20017e68+37`
- **In JSON table?** Yes — C.nam_transfer_entry, HIGH
- **Code change:** Add a 4-byte flash patch to `space_image_builder_v5.py` writing `mpp_probe_query` address into offset `0x24407` of the firmware payload
- **Impact:** Without this, the app cannot transfer NAM models, query status, use the tuner, save presets, or change FX from hardware
- **Confidence:** HIGH — the JSON table explicitly names this as disabled

---

### Section B — Functional Gaps (affect features, not baseline audio)

---

#### B-1. **Bluetooth audio PP RAM address** — `0x200006f8`
- **File:** `bluetooth_audio.cpp:16`
- **Used address:** `0x200006f8` (PP headphone gain smoother output)
- **In JSON table?** No — not present
- **In r5 binary?** **NO** — `MPP_BLUETOOTH_AUDIO` is not in r5 build defines. `bluetooth_audio.cpp` is not compiled.
- **Space equivalent:** Likely near `0x2000af28` or `0x2000af34` (Space headphone gain state; see REA analysis §2 "smoothed headphone gain"). The exact Space address needs REA session confirmation.
- **Code change needed:** Before adding `--bluetooth-audio` to any future build, run `tdis_sp.py` or REA on `0x653c` ("Stock headphone master" per comment) to confirm where the smoothed gain value is written in Space V3.0.4. Replace `0x200006f8` with the confirmed Space address. Minimum viable: replace with `0x2000af2c` (candidate, needs confirmation).
- **Confidence:** HIGH that it's wrong; MEDIUM on the specific Space replacement address

#### B-2. **Input gate and HPF missing** — `0x37ce`, `0x363c`
- **Space addresses:** `0x37cf`/`0x37ce` (gate), `0x363d`/`0x363c` (HPF)
- **In JSON table?** `0x37ce` REA HIGH (§3.3); `0x363c` REA HIGH (§3.3)
- **Impact:** Settings[5] or [9] ≠ 0 (noise gate on) will not mute NAM input. 25 Hz DC leaks into NAM.
- **Code change:** Insert calls in `mpp_probe_audio` before the crossfade (between the `0x377f` scale calls and `0x11b61`). Gate state at `0x2000aeec`, target register at `0x2000aef0`; HPF coefficients at `0x2000b240`, state at `0x2000b254`.

#### B-3. **Aux EQ / aux mix missing** — `0x167d6`
- **Space address:** `0x167d7`/`0x167d6`
- **In JSON table?** No — REA HIGH (§3.3)
- **Impact:** Aux/line-in is silent in V5. Headphone monitoring of phone audio is broken.
- **Code change:** Add call in `mpp_probe_audio` after `mpp_usb_finish` / global EQ, before `mpp_output_volume`. Input buffers at `0x2000b080`/`0x2000b0a0`, output at `0x2000b0c0`/`0x2000b0e0`, params at `0x20006a58`. Then add `l[i] += b0c0[i]; r[i] += b0e0[i]` to the output mix.

---

### Section C — Latent Risks (do not affect r5 behavior, but could cause issues later)

---

#### C-1. **Global EQ addresses not formally tabulated**
- Addresses `0x1692e`, `0x20006894`, `0x20006a68`, `0x200052d4`, `0x200056d8`, `0x20036080` are referenced in `rea-audio-analysis.md` with HIGH confidence but absent from `space-re-full-address-table.json`
- **Risk:** Future audit tools will not recognize these as verified
- **Fix:** Add a new `F.global_eq` block to the JSON table with all addresses and REA-sourced notes

#### C-2. **`mpp_fast_dispatch` dead code with Space addresses**
- `stock_chain_firmware.cpp` contains `mpp_fast_dispatch` with addresses `0xda3d`/`0xda3f` (both Space-verified), but the patch at `0xda32` is never installed
- **Risk:** None for r5. If a future build re-installs the dispatcher patch, the code is correct (Space addresses ✅). The dead-code entry in the JSON table is accurate.
- **Action:** No change required. Keep the JSON `dead_or_cosmetic_in_source` entry.

#### C-3. **Codec register 0x0A deviation (0x00 → 0x22)**
- V5 `codec_startup.cpp:46-47` forces ADC short-delay mode (reg 0x0A = 0x22) when `MPP_ADC_SHORT_DELAY` is defined (it is in r5)
- **Risk:** LOW per `rea-audio-analysis.md` §6 item 5. Run the A/B revert test (0x22→0x00) to quantify latency change before shipping.
- **Status:** This is a deliberate V5 modification, not a PP inheritance. No address is wrong.

#### C-4. **`mpp_bypass_hold` struct offsets for `mpp_tail_resume`**
- `0x20003ba0` and `0x200043c4` are Space-verified base addresses
- Offsets +0, +1, +12, +40/44 written into these state structs are **not formally listed** in the JSON table
- **Risk:** LOW — these were validated empirically during V5 extended emulation (10/10 checks pass). But if the Space struct layout changes in a future firmware, the offsets would silently break.
- **Action:** Add struct layout notes to the JSON table as a new `B.effect_state_layout` entry.

#### C-5. **GEQ boot-time initialization** — `0x20006894` / `0x59d4`
- The REA analysis notes "`0x20006894` must be valid; it is set by stock `0x59d4`"
- V5 does not call `0x59d4`. The global EQ will work only if stock runs `0x59d4` before V5's audio callback first fires
- **Risk:** MEDIUM — `0x59d4` is called by the stock boot path (`amp_init` → `0x5726` → `0x51e8/0x5220`). Since V5 hooks `amp_init` at `0x5672` via `mpp_stock_amp_init`, and that hook calls `mpp_bank_init` / `mpp_bank_service`, the stock path at `0x5726` is NOT executed
- **Fix:** Add an explicit V5 call to `0x59d4` ("settings and state init") inside `mpp_stock_amp_init` before `mpp_link.ready=1`, OR verify empirically via emulation that `0x59d4` runs earlier in the boot path (via the MIDI/button init chain at `0xf222`)

---

## Part 7 — Specific Questions Answered

### Q1: Is there any remaining address in the V5 audio path that is NOT in the Space-verified table?

**For the r5 binary (compiled and linked):** **No.** Every hardcoded address reachable in the r5 audio path is either:
- Explicitly in `space-re-full-address-table.json` (HIGH confidence), or
- In the table's `_meta.previously_verified_not_reinvestigated` list, or
- An ARM Cortex-M7 system-control-space address (not firmware-specific).

The one PP-inherited address (`0x200006f8` in `bluetooth_audio.cpp`) is **not compiled** into r5. The build defines confirm `MPP_BLUETOOTH_AUDIO` is absent.

**In the source tree (future builds):** `0x200006f8` is a live PP address in `bluetooth_audio.cpp`. It will become active the moment `--bluetooth-audio` is passed to the builder. This must be fixed before that flag is usable.

### Q2: What is the exact code change needed to call the global EQ at `0x1692e`?

**Step 1 — `stock_chain_firmware.cpp`:** Insert after line ~558 (after `mpp_usb_finish(mpp_link_output,chain_right)`) and before line ~562 (`mpp_output_volume`):

```cpp
#ifdef MPP_GLOBAL_EQ
 // Restore stock global EQ (Space V3.0.4 0x1692e, REA HIGH).
 // Main/speaker route only (settings[6]==0). V5 bss 0x202e4020..0x2030ee00
 // does not overlap GEQ state 0x200052d4..0x20005adb or scratch 0x20036080..0x200361ff.
 {
  const uint8_t* s=*(const uint8_t* const*)0x20006884;
  if((uintptr_t)s>=0x20000000u&&(uintptr_t)s<=0x2003ff80u&&s[6]==0)
   ((void(*)(float*,float*,float*,float*))0x1692f)(
    mpp_link_output,chain_right,mpp_link_output,chain_right);
 }
#endif
```

**Step 2 — `build_link_firmware.py`:** Add argument and flag:

```python
p.add_argument('--global-eq', action='store_true',
    help='SPCNAM01-geq: restore stock 12-band global EQ on main route; requires --pitch-quality')
# ... (validation: if a.global_eq and not a.pitch_quality: error)
if a.global_eq:
    flags += ['-DMPP_GLOBAL_EQ']
```

**Step 3 — `space_image_builder_v5.py`:** No linker-script or image-builder change is needed; the GEQ function is in stock flash and needs no relocation patch.

**Step 4 — verify boot init:** Confirm via emulation that `0x20006894` is non-null before the first audio IRQ (see C-5 above). If not, add `((void(*)(void))0x59d5)()` to `mpp_stock_amp_init` before `mpp_link.ready=1`.

**Step 5 — add to JSON table:** Add entry:
```json
"F.global_eq": {
  "address": "0x1692e (V5 calls 0x1692f)",
  "confidence": "high",
  "notes": "12-band graphic EQ, main route only (settings[6]==0). Calls 0x16004 (slot engine) for each channel. State: 0x200052d4 (slot 3), 0x200056d8 (slot 4). Params: *0x20006884+0x1a->0x20006a68 (live 14-byte block), 4 banks at 0x2000ad5c. Scratch: 0x20036080..0x200361ff. Pot taper: 0x200061c4. Factory bank-0 response: +6.9 dB at 82 Hz, +3.0 dB mean. Level table 0x1618c: 0=−12 dB, 50=0 dB, 100=+12 dB. Must not be called before 0x59d4 (boot settings init) writes 0x20006894."
}
```

### Q3: What additional Space addresses does V5 still need that are not yet in the address table?

The following addresses are confirmed by `rea-audio-analysis.md` (HIGH unless noted) but absent from `space-re-full-address-table.json`:

| Address | Function | Confidence | Needed for |
|---------|----------|-----------|------------|
| `0x1692e` / `0x1692f` | Global EQ entry point | HIGH | A-1 fix |
| `0x16004` / `0x16005` | Per-slot EQ engine | HIGH | documentation |
| `0x20006894` | Pointer to live GEQ params → `0x20006a68` | HIGH | A-1 guard / C-5 fix |
| `0x20006a68` | Live 14-byte GEQ parameter block | HIGH | A-1 fix |
| `0x2000ad5c` | 4 banks × 14 bytes of GEQ EEPROM-sourced settings | HIGH | documentation |
| `0x200052d4` | GEQ slot-3 engine state (0x3dc bytes) | HIGH | A-1 safety check |
| `0x200056d8` | GEQ slot-4 engine state (0x3dc bytes) | HIGH | A-1 safety check |
| `0x200061c4` | Pot taper table (100 entries) | HIGH | documentation |
| `0x20036080..0x200361ff` | GEQ coefficient scratch area | HIGH | A-1 safety check |
| `0x59d4` / `0x59d5` | Settings and state init (sets `0x20006894`) | HIGH (rea-analysis §3.1) | C-5 fix |
| `0x37ce` / `0x37cf` | Input gate | HIGH (rea-analysis §3.3) | B-2 fix |
| `0x363c` / `0x363d` | 25 Hz input HPF | HIGH (rea-analysis §3.3) | B-2 fix |
| `0x2000aeec` | Input gate gain state | HIGH (rea-analysis §3.3) | B-2 fix |
| `0x2000aef0` | Input gate target register | HIGH (rea-analysis §3.3) | B-2 fix |
| `0x2000b240` | HPF biquad coefficients | HIGH (rea-analysis §3.3) | B-2 fix |
| `0x2000b254` | HPF biquad state | HIGH (rea-analysis §3.3) | B-2 fix |
| `0x167d6` / `0x167d7` | Aux 12-band EQ | HIGH (rea-analysis §3.3) | B-3 fix |
| `0x20006a58` | Live aux EQ params | HIGH (rea-analysis §3.3) | B-3 fix |
| Space equivalent of PP `0x200006f8` | Headphone master gain smoother output | UNKNOWN — needs REA | B-1 fix |

---

## Part 7b — Additional Addresses Found by Automated Scan

A Python scan over all `v5/src/target/link/*.cpp` and `*.hpp` found 73 unique hex addresses. After removing ARM core-peripheral constants and SRAM bound-check literals, the following 10 addresses were not found literally in `space-re-full-address-table.json`. Here is the complete disposition:

| Address | File(s) | Compiled in r5? | Disposition |
|---------|---------|-----------------|-------------|
| `0x6f5d` | `stock_chain_firmware.cpp:561` | Yes (comment only) | Comment in code; Ghidra resolves `0x6f5c` to `0x6f98`. **Not called.** Safe. |
| `0xac4d` | `irq_timing.cpp:41` | Yes | Thumb pointer for `0xac4c` (meta note: "0xac4c IRQ handler"). Same pattern as `0x9763`/`0x9771`. ✅ Space-verified. |
| `0xd851` | `link_firmware.cpp:41` | **No** (r5 uses `stock_chain_firmware.cpp`) | NAMLNK01-only code. `link_firmware.cpp` is not compiled in r5. Likely a Space housekeeping call in the prototype; unverified but harmless. ⚠️ Not in table, but dead code in r5. |
| `0xc0000` | `dma_deadline.cpp:52` | **No** (`MPP_DMA_DEADLINE_PROTOTYPE` absent) | eDMA TCD register status-bit mask. Not compiled in r5. ✅ Dead code. |
| `0x20000000` | `stock_chain_firmware.cpp`, `active_chain.cpp` | Yes | Lower SRAM bound literal used in pointer validity checks (not an actual target address). ✅ Safe. |
| `0x200006f8` | `bluetooth_audio.cpp:16` | **No** (`MPP_BLUETOOTH_AUDIO` absent) | **PP-inherited headphone gain address** — documented in Section B-1 above. |
| `0x20016ae0` | `dma_deadline.cpp:43,47` | **No** | eDMA descriptor base address (DMA-prototype only). Not compiled in r5. ✅ Dead code. |
| `0x2001aaa0` | `dma_deadline.cpp:49` | **No** | eDMA RX next-descriptor address (DMA-prototype only). Not compiled in r5. ✅ Dead code. |
| `0x2003ff80` | `stock_chain_firmware.cpp`, `active_chain.cpp` | Yes | Upper SRAM bound literal used in pointer validity checks. ✅ Safe. |
| `0x20313f20` | (linker script symbol) | Implicit | `__bank_end` = end of V5's own BANKCODE region. V5-owned, not a stock address. ✅ Safe. |

**Result of scan:** No additional PP-inherited addresses found in r5-compiled code beyond the already-documented `0x200006f8` (not compiled). No surprises.

---

## Part 8 — Recommended Action Order

1. **Immediately (before next flash):**  
   - Fix the NAM SysEx hook in `space_image_builder_v5.py` (A-2). One 4-byte patch; zero audio risk.

2. **r6 build (audio quality):**  
   - Add `--global-eq` to build and call `0x1692f` in `stock_chain_firmware.cpp` (A-1).  
   - Confirm `0x20006894` is initialized before first audio IRQ (C-5).  
   - Add all GEQ addresses to `space-re-full-address-table.json` (C-1).

3. **Before adding `--bluetooth-audio`:**  
   - Run REA on Space `0x653c` to find the correct Space headphone smoother output RAM address.  
   - Replace `0x200006f8` in `bluetooth_audio.cpp` with the confirmed Space address (B-1).

4. **Feature parity (optional):**  
   - Add input gate `0x37cf` and HPF `0x363d` (B-2).  
   - Add aux EQ `0x167d7` and aux mix (B-3).

5. **Documentation:**  
   - Add `F.global_eq` block and `B.effect_state_layout` to `space-re-full-address-table.json` (C-1, C-4).

---

*Generated by audit of `v5/src/target/link/*.cpp`, `v5/src/target/link/*.hpp`, `firmware/space-re-full-address-table.json`, `firmware/rea-audio-analysis.md` and `mighty-tone/docs/FIRMWARE-HANDOFF-V3.md`.*
