# Space V3.0.4 audio signal path: REA + Ghidra decompilation vs V5

**Target:** stock `research/firmware/space-firmware-pure.bin`, wrapped as `rea-cortexm/space-firmware-pure-cortexm7.elf` (Thumb, base 0x0).
**Tooling:** REA 6.7.0 with Ghidra 12.1.4. The analysis used the CLI `decompile` for `0x11444`, then a persistent REA MCP session with `batch_decompile` and `xrefs` for every callee.
**RAM constants:** values were read from the CRT RAM image `v5/out/crt_SP.bin` (base 0x20000000) and checked against known values: `0x2000af0c` = −1.0, `af10` = 0.1, `af14` = 1.8076, `af38` = 2.0, `af3c` = 0.3359. Flash tables were read from the stock bin.
**Reproduction:** `firmware/rea-audio-geq-model.py` runs offline and evaluates the global EQ response from the decompiled coefficient builders.
**Scope:** no V5 source was modified and nothing was built.

Confidence levels:

- **HIGH:** decompiled, with the constants read from the image.
- **MEDIUM:** the logic was decompiled but one input is runtime-only.
- **LOW:** inference.

## 1. Bottom line

1. **The stages V5 skips in the callback do not explain a 25 dB deficit.**
   - At the factory global settings, the only skipped stage with real steady-state gain is the **main-route global EQ `0x1692e`**.
   - It adds about **+3 dB broadband**: +6.9 dB at 82 Hz, +1.1 dB at 1 kHz and +4.6 dB at 8 kHz. Confidence: HIGH (numerical model of the decompiled filters).
   - Every other skipped stage is unity in steady state. Most of them are features rather than level stages: USB, looper, drums, aux in and the preset-change fade.
2. **The global EQ can account for up to about +24 dB, but only if the user's stored global-EQ bank has its two level knobs raised.**
   - Each level knob is ±12 dB, and 50 is 0 dB.
   - Bytes 0 and 11 of the active 14-byte bank at `0x2000ad5c + 14*settings[0x1b]` (EEPROM page 4) are the two levels.
   - **Read these bytes on the user's device.** If they are well above 50, the global EQ is the culprit.
3. **The most likely source of the remaining ~20 dB is the amp node, which is not a missing callback stage.**
   - Stock `0x5460` runs `x·0.2` → amp model (table `0x2000e618[model]`) → `·8.0`, which is a fixed +4.1 dB frame around a saturating amp-plus-makeup model.
   - V5 replaces the whole node with NAM. Its input and output controls default to 0 dB.
   - Capture loudness therefore sets the level directly, and a near-unity clean capture can easily be 15–25 dB quieter than a stock amp model.
   - Confidence: the stock frame constants are HIGH; attributing the rest of the deficit to the amp node is MEDIUM. Confirm with the A/B test in §7.
4. **There is no runtime analog-gain path.**
   - The codec is written only once, at boot, by `0xa0e8`. It writes 21 registers from `0x20000274` to I²C device 0x20 through `0x9e6c`, then reads them back to verify.
   - `0x9e6c` has exactly one caller, so nothing changes codec volume when the master knob moves.
   - V5's only codec deviation is reg 0x0A changing from 0x00 to 0x22 (`codec_startup.cpp`). Confidence: HIGH.
5. The master volume, route gains, front end and DAC packer in V5 are bit-exact equivalents of stock (HIGH).

## 2. Stock `audio_callback` 0x11444 (Ghidra pseudo-C, annotated)

```c
gpt1_start();                 // 0x9762
FUN_158ac();                  // housekeeping tick
FUN_11138();                  // USB record gain/limiter   (state+0xf)
FUN_ad60();                   // USB audio I/O (ring 0x2000f9c0), not the speaker path
FUN_111c0();                  // USB playback gain/limiter (state+0x10)
audio_deinterleave_tdm(rx, 0x2000af40);          // 0x11938 -> slots af40/af60/af80/afa0
FUN_11988(tx, 0x2000afc0);                       // PACKER: previous block's afc0..b03f * 2^31 -> tx
audio_dc_block_2ch(afa0, af80, b040, b060);      // 0x118c8
aux_gain_stage(af40, af60, b080, b0a0);          // aux / line in, slots 0/1
scale(-1.0,  b040);  scale(0.1, b060);           // af0c / af10
audio_dual_adc_crossfade(b040, b060, b100);      // 0x11b60
scale(1.8076, b100);                             // af14
aef0 = (settings[5]||settings[9]) ? 1.0 : 0.0;   // INPUT GATE target
aef8 = 1.0;  if (DAT_2001844c) aef0 = aef8 = 0;
FUN_37ce(0.9995, b100, b100, &aeec);             // smoothed input gate (guitar)
FUN_380c(0.9995, b080.., b0a0.., &aef4);         // smoothed aux gate
FUN_363c(b100, b100, b240, b254);                // biquad: 2nd-order HPF ~25 Hz (unity passband)
FUN_363c(b080 ..), FUN_363c(b0a0 ..);            // same HPF on aux
if (settings[0x80] == 1) { ... alternate pass-through mode ... }
else {
  FUN_1121c();                                   // USB mode decode (state+0x11/0x12); mode 2 = re-amp replaces b100
  if      (settings[0x26]==1) zero(b160,b180);   // mute
  else if (DAT_2001991d==1)  FUN_169a0(...);    // special (tap/detect) mode
  else fx_chain_wrapper(b100, b160, b180);       // 0x6f98: dispatcher 0xda00 + preset level
  FUN_119f0();                                   // PRESET-CHANGE CROSSFADE (0x38f8, table @b3e8)
  FUN_112e8();                                   // USB playback mix (b120*1.6) + guitar/USB balance
  FUN_167d6(b080,b0a0 -> b0c0,b0e0);             // AUX 12-band EQ (engine slots 1/2, params 0x20006a58)
  if (settings[0x26]==0) {
     if (settings[0x1f]==1) { FUN_13da0(b220); FUN_140ee(b220,b220); }  // drum machine
     FUN_13f48(b160,b180,b160,b180);             // looper: out = in + loop playback
  }
  b160 += b220;  b180 += b220;                   // drums
  b1e0 = b160 + b0c0;  b200 = b180 + b0e0;       // USB record bus
  FUN_11400();
  if (settings[6] == 0)                          // MAIN (speaker) route only
     FUN_1692e(b160,b180,b160,b180);             // GLOBAL EQ (engine slots 3/4, params 0x20006a68)
  b160 += b0c0;  b180 += b0e0;                   // aux mix into output
  af2c = (settings[6]==1 ? af3c : 0) * master[min(settings[0x17],99)];  // headphone target
  af34 = (settings[6]==1 ? 0 : af38) * master[...];                     // main target
  FUN_3798(1.0, b160->b1a0, b180->b1c0);         // copy main -> headphone bus
  FUN_380c(0.9995, b160,b180, &af30);            // smoothed main gain
  FUN_380c(0.9995, b1a0,b1c0, &af28);            // smoothed headphone gain
  FUN_398a(...);                                 // peak meters
  if (settings[7]) b180 = 0;                     // main R mute
}
FUN_11b9c(b160 -> afc0, b2a4);  FUN_11b9c(b180 -> afe0, b2a4);   // OUTPUT SOFT-KNEE LIMITER
FUN_11b9c(b1a0 -> b000, b2a4);  FUN_11b9c(b1c0 -> b020, b2a4);
gpt1_stop_read(); load meter -> aec8/aecc/aed0/af1c
```

DSP primitives, all decompiled (HIGH):

| Address | Operation |
|---|---|
| `0x377e` | `y = g·x` |
| `0x3798` | `y = g·x` on 2 channels |
| `0x3744` | `y = a + b` |
| `0x37ce` | gain ramp `y = x·g`, with `g ← t(1−c) + g·c` and state `{g, t}` |
| `0x380c` | stereo gain ramp |
| `0x363c` | DF1 biquad: coefficients `{b0, b1, b2, a1, a2}`, `y = b0x + b1x1 + b2x2 − a1y1 − a2y2` |
| `0x36a0` | 3rd-order IIR |
| `0x3862` | clamp to `[lo, hi]` |
| `0x38f8` / `0x389c` | table crossfade, with state `{tbl, len, pos}` and `pos` clamped to `len/2 − 1` |
| `0x398a` | peak hold |
| `0x11988` | packer: `int(x·2³¹)`, slots afc0 / afe0 / b000 / b020 → 0 / 1 / 2 / 3 |

## 3. Key stages: what they do and their steady-state gain

### 3.1 Global EQ: `0x1692e` → `0x16004(slot 3/4)` → `0x15e74` / `0x198bc` / `0x19fca` (HIGH)

```c
void FUN_1692e(L,R,oL,oR){              // only when settings[6]==0 (main/speaker route)
  geq[0] = 1;                            // 0x20000828: ENABLE FORCED ON
  for i<12: geq[1+i] = min(*(0x20006894)[i], 99);   // 0x20006894 -> 0x20006a68
  FUN_16004(L, oL, geq, 3);  FUN_16004(R, oR, geq, 4);  // states 0x200052d4 / 0x200056d8
}
void FUN_16004(in,out,p,slot){
  FUN_15e74(p, st);                                  // coeffs (recomputed only on change)
  ramp(0.99, in, tmp, st+0xcc);                      // level B: tbl_1618c[p[12]]   (+-12 dB)
  iir3(tmp, st+0x00, st+0x344);                      // 3-pole RC tone net, pots p[2], p[11]
  8x biquad(tmp, st+0x1c+i*0x14, ...);               // 8 analog-modelled bands, pots p[3..10]
  ramp(0.99, tmp, tmp, st+0xc4);                     // level A: tbl_1618c[p[1]]    (+-12 dB)
  clamp(tmp, st+0xbc);                               // [-4.5, +4.5]
  ramp(0.9984, tmp, wet, st+0xd4);                   // wet = 1 (enable)
  ramp(0.9984, in,  dry, st+0xdc);                   // dry = 0
  out = wet + dry;                                   // enable/bypass CROSSFADER
}
```

- **Level table `0x1618c`:** {0.2512, 0.5012, **1.0**, 1.9953, 3.9811}, so ±12 dB in 6 dB steps, linearly interpolated over 0–100, with **50 = 0 dB**.
- **Pot taper `0x200061c4[0..100]`:** T[50] = 0.52. The bands use T[100−p].
- **Component values:** the CRT `.data` blocks contain, for example, R = 2.4 k / 470 / 50 k / 27 k–120 k and C = 1.5 n–2.2 µ. This is a modelled passive or gyrator graphic EQ. The coefficients come from a bilinear transform with fs = 48000 (`0x473b8000`).
- **Storage:** 4 banks × 14 bytes at `0x2000ad5c` (EEPROM page 4). The live copy is at `0x20006a68`. It is selected by `settings[0x1b]` (`0x746c`), and SysEx `0x1c` (`0x14cdc`) reads and writes it.
- **Factory defaults:** flash `0x25a30`, copied by factory reset `0x74d2`.
  - Bank 0 is `[50,73,75,64,50,67,36,50,50,34,81,50]`; banks 1–3 are all 50.

Modelled response (`rea-audio-geq-model.py`):

| Setting | 50 Hz | 82 Hz | 200 Hz | 400 Hz | 1 kHz | 2 kHz | 3 kHz | 5 kHz | 8 kHz | 12 kHz | mean 100 Hz–5 kHz |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Factory bank 0 | +7.1 | +6.9 | +4.7 | +2.5 | +1.1 | +1.9 | +2.8 | +3.9 | +4.6 | +5.0 | **+3.0 dB** |
| All 50 | −0.2 | −0.2 | −0.3 | −0.3 | −0.3 | −0.3 | −0.3 | −0.2 | −0.2 | −0.2 | −0.3 dB |

Levels at 100/100 add **+24 dB** on top of the band response.

### 3.2 Crossfader candidates

| Stage | Address | What it is | Steady-state gain | V5 | Confidence |
|---|---|---|---|---|---|
| Dual-ADC crossfade | `0x11b60` | slot 2/slot 3 envelope crossfade | 1 (input stage) | **runs it** | HIGH |
| Preset-change fade | `0x119f0` → `0x38f8` | fades b160/b180 against the zero buffer `b3fc` during preset loads; handshake through `0x20018450 = 0x12c0` | 1 once the load completes (`b3f4 = 1`, pos 127) | skipped; V5 uses `mpp_listen_warm` muting instead | MEDIUM: the fade table at `0x20036c14` is copied from overlay `0x30090c28`, which cannot be read reliably offline |
| Global-EQ wet/dry | inside `0x16004` | bypass crossfade, forced to wet | 1 × EQ | skipped together with the EQ | HIGH |
| Amp model switch | `0x5460` → `0x389c` | old/new amp crossfade | 1 | replaced by NAM | HIGH |

**None of these crossfaders carries level.** The "crossfader" Capstone flagged has no bearing on the volume problem.

### 3.3 Other skipped stages (HIGH unless stated)

| Stage | Address | Gain | Notes |
|---|---|---|---|
| Input gate | `0x37ce` on b100 | 1.0 if `settings[5]` or `settings[9]` is nonzero, otherwise 0; forced to 0 when `0x2001844c` is set | Stock can only be quieter or equal here. |
| Input HPF | `0x363c`, coefficients `0x2000b240` | {0.997227, −1.994454, 0.997227, a1 = −1.994446, a2 = 0.994462}: about 25 Hz second-order HPF, 0 dB passband | Removes DC and sub-sonic content before the chain (and before NAM). |
| USB mode / balance | `0x1121c`, `0x112e8`, `0x11400` | Guitar is ×1.0 at the default balance (`state[0x12] = 50`). USB playback is mixed at ×1.6, and USB record taps at ×0.625. | V5 has a partial version in `usb_audio.cpp` (`0x11139`, `0x111c1`). |
| Looper | `0x13f48` | `out = in + loop`; adds 0 when idle | |
| Drum machine | `0x13da0` / `0x140ee` | additive; runs when `settings[0x1f] == 1` | `0x59d4` sets `settings[0x1f] = 1` at boot. |
| Aux EQ + aux mix | `0x167d6`, then `b160 += b0c0` | additive (aux/phone input) | V5 has no aux-in mix (functional gap). |
| Output limiter | `0x11b9c`, parameters `0x2000b2a4` = {thr 0.93, knee 0.1, ratio 100, ceil 1.0} | unity below about 0.88; clamps at 0.999 | V5 uses `mpp_output_protect` with a 0.875 block ceiling (−1.16 dBFS). That is equivalent for level, but the shape differs. |

### 3.4 Effects chain wrapper `0x6f98` (HIGH)

```c
scale(1.0, in, 0x200102e8);  copy(in -> 0x2000ffc0, 0x2000ffe0);   // node-0 buffers
fx_chain_dispatcher();                                             // 0xda00, 11 nodes, gain 0x200102c0 per node
lvl = preset[0x54] <= 100 ? preset[0x54] : 50;
0x200102e4 = tbl_2472c[lvl];            // preset level: 0.2512..1.0(50)..3.981, +-12 dB
ramp(0.99, 0x20010280, outL, 0x200102a0, outR, &0x200102e0);
```

V5 calls this function unchanged, so the preset level matches stock.

### 3.5 Stock amp node `0x5460`: the real level difference (HIGH for constants)

```c
scale(0.2, in, 0x20003920);                                        // 0x3e4ccccd  (-13.98 dB)
FUN_5764(model, 0x20003920, 0x20003940, 0x202e4000, 0x2031b000);   // (*0x2000e618[model*8])(...)
scale(*0x2000391c /* = 8.0, CRT .data, read-only */, 0x20003940);  // (+18.06 dB)
crossfade_389c(old,new -> out);  copy out -> R;
if (preset[3] & 0x40) out = in;                                    // bypass = unity
```

- The stock amp node is `0.2 · AmpModel(·) · 8`, which is a fixed **+4.08 dB** frame around a model built to saturate and carry its own makeup.
- V5 replaces this node with `nam.process(nam_input(x))` and then `nam_output`. The gain table in `nam_controls.cpp` spans `gains[0]` = −24 dB to `gains[96]` = +24 dB, and the default index 48 is 0 dB.
- With neither the 0.2 input scale nor the ×8 makeup, the node's output level is simply the NAM capture's loudness.

## 4. Stock vs V5, stage by stage

| # | Stock stage | Address | Stock gain (default) | V5 | V5 gain | Δ (V5 − stock) |
|---|---|---|---|---|---|---|
| 1 | TDM deinterleave | `0x11938` | – | same call (`0x11939`) | – | 0 |
| 2 | DC block 2-ch | `0x118c8` | – | same | – | 0 |
| 3 | ADC gains −1.0 / 0.1 | `0x377e` | – | same | – | 0 |
| 4 | Dual-ADC crossfade | `0x11b60` | – | same | – | 0 |
| 5 | Front-end ×1.8076 | `0x377e` | +5.14 dB | same | +5.14 dB | 0 |
| 6 | Input gate | `0x37ce` | 1.0 | **missing** | 1.0 | 0 |
| 7 | 25 Hz HPF | `0x363c` / `b240` | 0 dB | **missing** | – | 0 (adds sub-sonic/DC into NAM) |
| 8 | USB mode / re-amp | `0x1121c` | – | **missing** | – | feature |
| 9 | FX chain + preset level | `0x6f98` | ±12 dB | same call (`0x6f99`) | same | 0 |
| 9a | ↳ amp node | `0x5460` | 0.2 × model × 8 | NAM, 0 dB wrapper | capture loudness | **≈ −15…−25 dB (to be measured)** |
| 10 | Preset-change fade | `0x119f0` | 1.0 | **missing** (own mute) | 1.0 | 0 |
| 11 | USB play mix / balance | `0x112e8` | guitar ×1.0 | partial (`usb_audio.cpp`) | 1.0 | 0 |
| 12 | Aux 12-band EQ | `0x167d6` | aux only | **missing** | – | aux-in silent |
| 13 | Drums + looper | `0x13da0` / `0x140ee` / `0x13f48` | additive | **missing** | – | feature |
| 14 | **Global EQ (main route)** | **`0x1692e`** | **+3.0 dB average (factory); up to +24 dB more if user levels are raised** | **missing** | 0 dB | **−3 dB (factory); −7 dB at 82 Hz** |
| 15 | Aux mix | `b160 += b0c0` | additive | **missing** | – | feature |
| 16 | Master × route | `0x248c0`, `af38` = 2.0 / `af3c` = 0.3359 | same | `mpp_output_volume` | same, bit-exact smoother | 0 |
| 17 | R mute | `settings[7]` | – | same | – | 0 |
| 18 | Soft-knee limiter | `0x11b9c` | 0 dB below 0.88 | `mpp_output_protect` (0.875) | 0 dB | 0 |
| 19 | Packer ×2³¹, slots 0–3 | `0x11988` | – | `mpp_listen_render` (ramp·2²¹ = 2³¹) | – | 0 (V5 publishes in the same block; stock one block later) |
| 20 | Codec | boot only, `0xa0e8` | table `0x20000274` | same table, reg 0x0A 0x00→0x22 | – | none expected (LOW risk) |

**Estimated total difference:**

- Callback-level stages: about **−3 dB** (factory global EQ) for V5 relative to stock. That becomes −(3 + up to 24) dB if the device's global-EQ levels were raised.
- Amp node: **−15 to −25 dB** for typical NAM captures, from the missing ×0.2 / model makeup / ×8 frame. This is not provable statically; see §7.

## 5. Missing stages and their addresses (Thumb entries are +1)

1. **Global EQ (main route only):** `0x1692e`, called as `(b160, b180, b160, b180)` with `settings[6] == 0`, after the chain and before master. Engine `0x16004`; state `0x200052d4` / `0x200056d8`; parameters `0x20006a68`; scratch `0x20036080..0x200361ff`. **Level-bearing.**
2. Input gate `0x37ce` (state `0x2000aeec`, target `aef0`) and HPF `0x363c` (coefficients `0x2000b240`, state `0x2000b254`). Not level-bearing.
3. Preset-change fade `0x119f0`. Not level-bearing.
4. Aux EQ `0x167d6` and aux mix. Not level-bearing for guitar; aux-in is silent in V5.
5. Looper `0x13f48`, drums `0x13da0` / `0x140ee`, USB mode `0x1121c` / `0x112e8` / `0x11400`. Features only.
6. Output limiter `0x11b9c`. Replaced by `mpp_output_protect`.

## 6. Recommendations for r5

1. **Run the stock global EQ.** After `0x6f99` (and `mpp_usb_finish`), and before `mpp_output_volume`, add:
   ```c
   const uint8_t* s=*(const uint8_t* const*)0x20006884;
   if(s[6]==0) ((void(*)(float*,float*,float*,float*))0x1692f)(mpp_link_output,chain_right,mpp_link_output,chain_right);
   ```
   Preconditions:
   - V5 must not overlap `0x20000828..0x20000835`, `0x200052d4..0x20005adb` (slot 3/4 state including the `0x344`–`0x3dc` filter memories), `0x200061c4..0x20006357`, or the scratch area `0x20036080..0x200361ff`.
   - `0x20006894` must be valid; it is set by stock `0x59d4`.
   - Cost: one 3rd-order IIR plus 8 biquads plus 4 ramps, per channel per 8-sample block.
   - This restores about 3 dB and the stock tonal voicing, and it makes the user's global EQ work.
2. **Read the device's global-EQ bank before blaming NAM.** Dump `0x2000ad5c..0x2000ad93` and `settings[0x1b]` (settings at `0x200069b4`) through the probe. If bytes 0 or 11 of the active bank are above 50, item 1 recovers 6 dB per 25 steps.
3. **Fix NAM level calibration (main lever).** Choose one:
   - **Stock-equivalent frame:** apply a fixed output makeup on NAM to match the stock amp node.
   - **Loudness normalisation (preferred):** use the `.nam` `metadata.loudness` / `output_level_dbu` to normalise to a target. The target is the stock amp node's typical output, which should be measured; ≈ −12 dBFS RMS at chain output is a reasonable starting point.
   - **Quick user workaround (no rebuild):** raise the NAM output control (`preset[32]`, up to +24 dB).
4. Optional parity items:
   - add the input HPF `0x363d` (keeps DC out of NAM);
   - add the input gate `0x37cf` so that `settings[5]` / `[9]` mute behaves as stock;
   - add the aux EQ and aux mix (`0x167d7`);
   - try stock `0x11b9d` as the final stage instead of block protect.
5. Revert the codec reg 0x0A change (0x22 → 0x00) for one A/B listening test. LOW probability, but it is the only codec deviation.

## 7. Confirmation tests (in order)

1. **Bypass A/B.** On stock, enable amp bypass (`preset[3] |= 0x40`). On V5, bypass NAM the same way.
   - Stock and V5 should then be within about 3 dB of each other, the difference being the global EQ.
   - If that holds, the remaining deficit is in the amp node.
   - Also measure stock with the amp on versus bypassed: that difference is the stock amp model's net gain, which r5 should match.
2. **Telemetry.** Read `mpp_link.last_output_bits`, the float chain output before master, on V5 for a fixed pick level. On stock, read `0x2000b160` with a debugger. This compares levels at the same point.
3. **Global EQ.** Dump `0x2000ad5c` and `settings[0x1b]` (see §6, item 2).

## 8. Cross-reference with the Capstone sprint

| Topic | Capstone (`space-re-full-report.md` / `space-re-audio-report.md`) | REA finding | Status |
|---|---|---|---|
| Front-end addresses and gains | `0x11938`, `0x118c8`, `0x377e`, `0x11b60`; −1.0 / 0.1 / 1.8076 | identical | agrees |
| Master table and route gains | `0x248c0`, `af38` / `af3c`, smoother `0x3f7fdf3b`, byte `+0x17` | identical; V5 smoother `0x1.0628p-11` = 1 − 0.9995 is exact | agrees |
| Preset level | "`0x6f98` … then the preset level `0x6f5c`"; the V5 comment says it tail-calls `0x6f5d` | inline in `0x6f98`: `tbl_2472c[preset[0x54]]` (±12 dB) ramped by `0x380c`. Ghidra has no function at `0x6f5c` (it resolves to `0x6f98`). | minor naming discrepancy, no functional impact |
| "Global EQ and crossfader not run" | stated generically | pinned: global EQ = `0x1692e` / `0x16004` (slots 3/4, params `0x20006a68`, main route only). The "crossfaders" are `0x119f0` (preset fade) and the EQ wet/dry, both unity. | **new detail** |
| Input gate | "bytes 5/9 of `[0x20006884]`" | gate `0x37ce` with target `aef0`, plus the kill flag `0x2001844c` | agrees, extended |
| 25 Hz input HPF (`b240`) | not reported | new | **new** |
| Output soft-knee limiter `0x11b9c` | not reported | new (0.93 / 0.1 / 100 / 1.0) | **new** |
| Aux EQ / aux mix, looper, drums, USB mix | USB gain bytes `+0x0f..0x12` only | full decode of `0x167d6`, `0x13f48`, `0x13da0`, `0x140ee`, `0x1121c`, `0x112e8`, `0x11400`, `0xad60` | **new** |
| Stock amp frame ×0.2 / ×8 | not reported | `0x5460`; `0x2000391c` = 8.0 (read-only `.data`) | **new, key for the deficit** |
| Codec | reg 0x0A deviation flagged, LOW | only boot writes (`0xa0e8`; single caller of `0x9e6c`) plus read-back verify (more than 5 mismatches sets `[0x200068a4+0x32]`) | agrees, extended |
| Tuner slot 3 | flagged | not re-examined | – |

## 9. Tooling notes

- `rea-spcnam01-stock-CORRECT.snapshot` is rejected by the CLI with `evidence_integrity_mismatch / profile_mismatch` against the current ELF.
  - This analysis used a fresh snapshot in `/tmp` and an unsnapshotted MCP session; both reported ELF sha256 `4a9bcdde…`.
  - Regenerate the committed snapshot before reusing it.
- The Ghidra provider fails inside the Cursor sandbox (`spawn EPERM` on `java`), so REA must run unsandboxed.
- The `0x5a000–0xf0000` overlay mapping is still unconfirmed. Tables copied from there by the CRT copy list `0x20007bf0` cannot be read offline (for example, the fade table `0x30090c28` → `0x20036c14`).
