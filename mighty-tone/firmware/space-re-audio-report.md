# Space V3.0.4 audio input and master volume: PP-port address audit

Stock reference: `research/firmware/space-firmware-pure.bin` (sha256 `29f0fa18…`). PP reference: `plugpro-firmware-pure.bin` (`e971240a…`).
Method: Capstone disassembly of both images, plus the C-runtime RAM images `v5/out/crt_SP.bin` / `crt_PP.bin`, cross-read against `v5/src`.

> **Warning:** `firmware/spcnam01-payload.bin` is **not stock**. Its sha256 is `5ba57fda…`, which is the V1 candidate (`candidate_sha256` in `spcnam01-plan.json`), and it is already patched at 0x5460, 0x5672 and other sites.
> `rea-spcnam01-stock.snapshot` was built from that file, so I did not use REA/Ghidra output from it. Rebuild the snapshot from `space-firmware-pure.bin` before relying on it.

## Bottom line

No Plug Pro address leaked into the compiled audio-input or master-volume paths. The input bug was semantic:
r3 read the guitar the PP way (TDM slot 3 only), but Space uses a dual-ADC front end in which normal-level guitar comes from slot 2.
r4 (`v5/src/target/link/stock_chain_firmware.cpp` lines 546–553, VERIFICATION-V5.md §11) now calls the stock Space front end.
I verified that mapping independently, argument by argument.

| item | Space stock | V5 uses | match | confidence |
|---|---|---|---|---|
| ADC RX buffer (two halves) | `0x2001a800` / `0x2001a880` | same | yes | HIGH |
| DAC TX buffer (two halves) | `0x2001a900` / `0x2001a980` | same | yes | HIGH |
| Audio IRQ handler | `0xac4c` (IRQ0 veneer 0x25fdc, literal 0x25fe0) | hooks 0x25fe0 → `mpp_link_irq` → 0xac4d | yes | HIGH |
| Guitar slot / front end | slot 2 ×0.1 ⨯-fade slot 3 ×−1, then ×1.8076 → `0x2000b100` | r3: `rx[i*4+3]` (PP). r4: stock routines | r3 **no**, r4 yes | HIGH (code). Physical roles inferred |
| GPT1 gate | CR 0x46, PR 23, IR 1, OCR1 100000 | same | yes | HIGH |
| Master gain table | flash/ITCM `0x248c0`, 101 floats | `0x248c0` | yes | HIGH |
| Master knob byte | `[[0x2000687c+8]]+0x17` (ptr at `0x20006884`) | same | yes | HIGH |
| Route gains | `0x2000af38` = 2.0 main, `0x2000af3c` = 0.3359 headphone | same | yes | HIGH |

## Priority 1: audio input path

1. **Where the DMA writes ADC samples.** RX TCD setup is at `0xaab6` (called from `0xa98c`). It reads from SAI1 RDR0 `0x404040a0`, 32-bit, 64 bytes per minor loop, 2 major iterations.
   It writes to `0x2001a800`, and scatter-gathers to a second TCD that writes to `0x2001a880`.
   Each half holds 8 frames × 4 TDM slots of int32. TX (TCD at `0xab18`) moves `0x2001a900` / `0x2001a980` to SAI1 TDR0 `0x40404020`.
2. **IRQ handler.** In the boot vector table at 0x0, IRQ0 (DMA0/DMA16) points to `0x25fdd`, a veneer whose literal at `0x25fe0` is `0xac4d`.
   `0xac4c` clears the eDMA ch0/ch16 interrupts and selects the half by comparing TCD0 DLAST_SGA `0x40071018` with `0x2001aaa0`. It then calls `0x11444(rx, tx)` and adds 8 to `0x20018410`.
   - A second, FIFO-polled SAI1 handler exists at `0xaa06` (literal `0x26158`), passing rx `0x20018390` / tx `0x200183d0`. It is not the DMA path.
   - V5 would count that pair as a fault. Whether that handler is ever enabled is unverified; the risk is LOW.
3. **Input processing before the chain** (stock `0x11444`, base `r4 = 0x2000aec8`):
   - `0x11938(rx, 0x2000af40)` de-interleaves the slots to `af40` (0), `af60` (1), `af80` (2) and `afa0` (3).
   - `0x118c8(slot3, slot2, 0x2000b040, 0x2000b060)` is a 2-channel DC blocker with state `0x2000b378`.
   - `0x377e` applies the gains `0x2000af0c` = **−1.0** (slot 3) and `0x2000af10` = **0.1** (slot 2). These come from CRT `.data`, and no stock code writes them.
   - `0x11b60` crossfades the two. An envelope on slot 3 (attack 0.0204, release 0.99996, ×1.2, hysteresis thresholds 0.0664/0.0941 at `0x2000b43c`) gives `w`, and `out = s2 + (s3 − s2)·min(w,1)`.
   - `0x377e` then applies `0x2000af14` = 1.8076 and writes to **`0x2000b100`**.
   - An input gate follows (bytes 5/9 of `[0x20006884]`, and `[0x20018414+0x38]`).
   - Finally `0x6f98(0x2000b100, …)` copies the input to node-0 buffers `0x2000ffc0/0x2000ffe0`, which match `0x200005c0/c4`. It runs dispatcher `0xda00` and then the preset level `0x6f5c`.
   - Interpretation: slot 2 is a high-gain (≈+20 dB, inverted) guitar ADC used at normal levels, and slot 3 is a low-gain ADC that is crossfaded in on loud peaks.
     The codec table supports this. PP and Space differ only in reg05 (ADC2 gain, `0x82` vs `0x22`) and reg0B (ADC input select, `0x55` vs `0x06`).
     On PP, slot 2 is the headset mic and slot 3 is the guitar.
4. **V5 cross-reference.**
   - r3 used `x[i] = rx[i*4+3]·2⁻³¹`, which is PP's layout. It is wrong for Space: with a normal-level guitar, the chain input is the near-silent low-gain ADC.
   - r4 calls `0x11939`, `0x118c9`, `0x377f`×2, `0x11b61` and `0x377f` with float-index offsets 0x36/0x2e/0x5e/0x66/0x11/0x12/0x13. These equal byte offsets 0xd8/0xb8/0x178/0x198/0x44/0x48/0x4c, so the mapping is exact.
   - r4's hard-float ABI puts the gain in s0 as stock expects. Its output `0x2000b100` is passed to `0x6f99`. **Correct.**

## Priority 2: master volume

1. **Gain table:** `0x248c0` (absolute XIP `0x300248c0`). It holds 101 monotonic floats from −100 dB (index 0) through −0.26 dB (index 99) to 0 dB (index 100), and stock clamps a byte ≥100 to 99.
   Only `0x11794` (master, byte 0x17) and `0x16724` (aux, byte 0x10) load it. The table does **not** exist in the PP image, so V5's value must have come from Space.
2. **Runtime state:**
   - Struct pointer `[0x20006884]` (= `0x2000687c+8`): byte `+0x17` is master, `+6` selects the route (1 = headphone), and `+7` mutes main R.
   - The writer is the stock knob scanner `0xa578` at `0xa7a0`, which computes `(0x2000e338[6]+1)·100/255`.
   - The reader is `0x1177a..0x1183c`. Route gains are `0x2000af38` = 2.0 and `0x2000af3c` = 0.3359; smoother coefficient `0x3f7fdf3b`.
   - Two independent sources (writer and reader) agree.
3. **V5:** `listening.cpp` `mpp_output_volume` uses `0x20006884`, `0x248c0`, `0x2000af38/3c` and the same clamp, smoother and mute. **All Space-correct.**
   If the master knob still seems wrong on hardware, the cause is not the address. Likely candidates are the fault latch (digital silence; any hiss is analog and does not follow the knob) or the route byte +6 selecting headphone.

## Residual PP artifacts (not address bugs in the compiled path)

- `tuner_capture.hpp:28` reads raw slot 3, the low-gain ADC, so the tuner is about 20 dB less sensitive. Consider feeding it `0x2000b100`.
- `bluetooth_audio.cpp` uses PP `0x200006f8`, which on Space falls inside the 0x16718 aux scratch block. It is not compiled; fix it before enabling `--bluetooth-audio`.
- `link_firmware.cpp:51` is the PP slot-3 reader. It is not compiled in the `--stock-chain` build.
- Codec reg 0x0A is changed 0x00→0x22 (PP "short delay"). The codec is the same part and both stock values are 0x00. LOW risk, but it is a deviation from stock.

## Not verifiable offline

- The physical slot roles (inferred from code and codec registers, not measured).
- The fault latch when GPT ticks are ≥150.
- The RX slot used by the wireless guitar receiver.
- Whether the SAI FIFO path `0xaa06` is ever enabled.
