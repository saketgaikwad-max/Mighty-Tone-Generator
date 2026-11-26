# Space V3.0.4: closing the last five firmware gaps (REA + Ghidra + Capstone)

**Target:** stock `research/firmware/space-firmware-pure.bin`, wrapped as `rea-cortexm/space-firmware-pure-cortexm7.elf` (sha256 `4a9bcdde…`, Thumb, base 0x0).
**Tooling:**
- REA 6.7.0 CLI `decompile` with the Ghidra 12.1.4 provider, run unsandboxed with a fresh snapshot at `/tmp/rea-gaps.snapshot`. About 40 functions were decompiled, taking about 22 s each.
- Capstone 5.0.7 was used for code Ghidra has no function entry for (the `0x50`–`0x55` SysEx handlers, `tbb` tables, delay loops, LPSPI and FlexSPI setup) and for literal-pool and offset scans across the whole image.
- RAM constants come from the CRT image `v5/out/crt_SP.bin` (base 0x20000000).

**Scope:** analysis only. No firmware source was modified and nothing was built. This report builds on `rea-audio-analysis.md` and `rea-global-analysis.md`.

**Confidence levels:**
- **HIGH:** decompiled or disassembled, with constants read from the image.
- **MEDIUM:** the logic is proven but the hardware meaning is inferred.
- **LOW:** inference.

| Gap | Status | Confidence | One-line answer |
|---|---|---|---|
| 1. BLE/phone audio buffer | **CLOSED** | HIGH | PP `0x200006f8` lands inside Space's aux scratch (a sample, not a gain). The Space headphone-master gain is **`0x2000af28`** (float32; target `0x2000af2c`). It is **never updated under V5**, so V5 must use its own `route_gain[]` or run stock `aux_gain_stage`. |
| 2. NAM upload protocol | **CLOSED** | HIGH | The stock analog is the IR block protocol (`0x50`/`0x53`/`0x52`, deferred flash commit in `0x7786`). V5 already implements a complete `'N' 'L'` / `'N' 'S'` protocol on id 4 that fits every stock transport limit. The full spec is in §2. |
| 3. Preset tail `0x64..0x7F` | **CLOSED** for firmware | HIGH (firmware), MEDIUM (app labels) | Stock firmware never reads or writes any tail byte by offset. Labels: name[16], swsel×3, pdsel×2, version, scene×3, plus 3 unlabeled bytes. |
| 4. Auto-off timer | **CLOSED** | HIGH | 14 400 000 samples at 48 kHz = **300 s (5 min)**. It then turns off the LEDs, waits 100 ms and drops the power-hold GPIO. It also runs unchanged under V5. |
| 5. RGB LED | **CLOSED** | HIGH (wire order), HIGH (colours, by triangulation) | 24-bit word sent MSB-first; the LED is GRB, so the table words are **`0xGGRRBB`**. Colour table in §5. |

---

## 1. GAP 1: Space BLE / phone-audio gain address (CLOSED, HIGH)

### 1.1 What the PP address was

`v5/src/target/link/bluetooth_audio.cpp:16` reads `*(float*)0x200006f8`, which its comment describes as "stock headphone master at 653c has just advanced its smoother." On PP that address is the headphone-master smoother output. The Space firmware has no such object at that address.

### 1.2 What `0x200006f8` is on Space (HIGH)

`aux_gain_stage` `0x16718` (decompiled) processes the stereo phone-audio pair, TDM RX slots 0/1 (`0x2000af40` / `0x2000af60`):

```c
// 0x16718 aux_gain_stage(inL=af40, inR=af60, outL=b080, outR=b0a0)
target_0x200006ec = tbl_248c0[min(settings[0x10],99)] * 2.0;   // phone-audio level knob (knob 7, see 1.4)
if (auxEQ[0xd] == 1) target_0x200006ec = 0;                    // auxEQ live = *0x20006898 (0x20006a58), CC 90
copy(inL -> 0x200006f0[8]);                                     // L scratch
if (auxEQ[0xc]) { 0x200006f0 += -1 * inR; R = 0x200006f0; }     // centre cancel (L-R) mode, CC 91
copy(R -> 0x20000710[8]);                                       // R scratch
ramp_380c(0.99, 0x200006f0 -> outL, 0x20000710 -> outR, state=&0x200006e8);  // {gain, target}
```

- **`0x200006f8` is element [2] of the L-channel sample scratch `0x200006f0..0x2000070f`.** Reading it as a gain returns an audio sample (0.0 in the CRT image).
- The aux smoother state is `0x200006e8` (current gain) and `0x200006ec` (target).

### 1.3 Space master-gain smoothers (HIGH)

`0x380c` (decompiled) is `ramp(c, inL, outL, inR, outR, state, n)`. Its state is `{state[0] = current gain, state[1] = target}`: each sample computes `y = x * g` and then `g = t * (1 - c) + g * c`, and the final `g` is written back to `state[0]`.

The callback tail `0x11444` (decompiled):

| Address | Type | Meaning |
|---|---|---|
| **`0x2000af28`** | float32 | **headphone-master smoothed gain (current)**. This is the true Space equivalent of PP `0x200006f8`. |
| `0x2000af2c` | float32 | headphone target = `af3c (0.3359) * tbl_248c0[settings[0x17]]` when `settings[6] == 1`, else 0 |
| `0x2000af30` | float32 | main/speaker smoothed gain (current) |
| `0x2000af34` | float32 | main target = `af38 (2.0) * tbl_248c0[...]` when `settings[6] == 0`, else 0 |
| `0x200006e8` / `0x200006ec` | float32 | phone-audio level smoother (current / target), see 1.2 |

In stock, the phone pair goes through these stages:
1. `aux_gain_stage` (level knob);
2. the aux gate ramp (`&0x2000aef4`);
3. the 25 Hz HPF;
4. the aux 12-band EQ `0x167d6` → `b0c0` / `b0e0`.

It is then added to the guitar bus **after** the global EQ and **before** the master smoothers (`b160 += b0c0`). It therefore receives the route-correct master gain: `af30` on the speaker, `af28` on headphones. It is also part of the USB record bus (`b1e0 = b160 + b0c0`).

### 1.4 Who writes `settings[0x10]` (HIGH writer, MEDIUM label)

The knob scanner `0xa578` (Capstone):
- knob[6] → `settings[0x17]` (master volume);
- knob[7] → `settings[0x10]`.

Both are scaled as `(raw + 1) * 100 / 255`. `settings[0x10]` is therefore a physical knob, the phone/Bluetooth-audio level, and it is not CC-mapped (checked against all 34 CC descriptors). This is the "aux input related" byte flagged LOW in the global report.

### 1.5 The V5 consequence (HIGH)

- V5 retires the stock callback body. `mpp_probe_audio` does not call `aux_gain_stage` or the stock master smoothers.
- **`0x2000af28`, `0x2000af30` and `0x200006e8` therefore stay at their CRT value 0.0 forever.** Replacing `0x200006f8` with `0x2000af28` would make phone audio permanently silent.
- V5's own smoother lives in `listening.cpp`: `static float route_gain[2]`, where `[0]` = main and `[1]` = headphone. It is bit-exact with stock (`0x1.ffbe76p-1f` = 0.9995).
- `bluetooth_audio.cpp` also applies **one** gain to all four TX slots. On Space the speaker and headphone gains are mutually exclusive: when headphones are out, the headphone target is 0. A single headphone gain would therefore mute phone audio on the speaker.

**Correct fix (choose one):**
1. **Stock parity (recommended):** in `mpp_probe_audio`, after deinterleave, call `0x16719(0x2000af40, 0x2000af60, 0x2000b080, 0x2000b0a0)`. Optionally follow it with the HPF `0x363d` using state `0x2000b264` / `0x2000b274` and the aux EQ `0x167d7(b080, b0a0, b0c0, b0e0)`.
   - Then add `b0c0` / `b0e0` into `l` / `r` **before** `mpp_output_volume()`, so the existing route-correct smoother applies.
   - All RAM involved (`0x200006e8..0x2000072f`, `0x20006a58`, `0x2000b0..`) is stock DTCM and disjoint from V5 `.bss`.
2. **Minimal:** in `mpp_bluetooth_capture`, scale the phone samples by `tbl_248c0[min(s[0x10],99)] * 2.0` (the stock level). Then mix them into the main slots with `route_gain[0]` and into the headphone slots with `route_gain[1]`. Either export `route_gain`, or move the mix ahead of `mpp_output_volume`.

`0x200006f8` must not be used in either case.

---

## 2. GAP 2: NAM upload protocol (CLOSED, HIGH)

### 2.1 The stock transport limits that any upload must respect (HIGH)

| Limit | Value | Evidence |
|---|---|---|
| SysEx assembler | `0x20016e28`: status byte at +0, data at +1, count at **+0x204**. **No bounds check.** | `0xcdaa` (Capstone). A frame longer than **515 bytes (F0…F7)** overwrites the count word and the RAM after it. |
| Router | `0x151ac(frame, len_excluding_F7, channel)`; channel 0 = USB, 1 = BLE. Runs in **thread mode** (main loop `0xcd56`). | global §3 |
| Command dispatch | `0x14ec8`: `rw == 1` selects handler B, anything else selects A. The table is at flash `0x243f4` (9-byte records); id 4 is the record at `0x24406`, A = `0x24407`. | decompiled |
| 15-byte reply | `0x1440e(id, sub, buf, n, ch)` → `F0 43 58 70 id sub d[0..7] F7`. The payload is at most 8 bytes; more overflows `0x2001791c`. | decompiled |
| Variable reply | `0x15238(frame, len, ch)`. USB: `0x1526a` packs into 4-byte USB-MIDI packets in `0x200174bc`, which holds 0x460 bytes (about 840 SysEx bytes). BLE: raw bytes into TX ring `0x20015498` (0x800 bytes). | decompiled |
| USB RX | ring `0x20018640`, 0x800 bytes, filled from the USB IRQ | global §3 |
| BLE RX | eDMA circular buffer `0x2001a000` (0x800 bytes); LPUART1 at 31 250 baud, about 3.1 kB/s; only while `settings[0x0e] == 1` | global §3 |
| 7-in-3 codec (stock IR family) | Decode `0x14f7c`: each 3 wire bytes become 2 bytes (`hi = (b0&3)<<6 \| b1>>1`, `lo = (b1&1)<<7 \| b2`). Encode `0x14f44` is the inverse. | decompiled |
| Plain codec (presets) | `0x14fa8` copies `b & 0x7f` (or `b & 0x0f` if bit 7 is set). There is no packing, so stored bytes must be ≤ 0x7F. | global §1.6 |

**Flash primitives (Space addresses, HIGH).** All target FlexSPI1 at `0x400cc000`, with flash mapped at `0x30000000`.

| Routine | Operation | Details |
|---|---|---|
| `0x98d4(addr)` | 4 KiB sector erase | write-enable through `ops+0x28`, IP command, then busy-poll through `ops+0x24` |
| `0x9964(src, addr)` | page program | programs from `addr` **to the end of its 256-byte page** |
| `0x99e0(src, addr, len)` | multi-page program | loops over pages |
| `0x99b0(dst, addr, len)` | IP read | |

- The ops table `0x2000b484` is filled at boot by `0x982a` from a JEDEC-ID match. The defaults are 16 MiB at 60 MHz.
- Stock **does not mask IRQs** around flash operations; the audio code runs from ITCM. V5's `preset_runtime.cpp` masks them (`cpsid i`), which is the safe choice whenever any IRQ path might touch XIP flash.
- All three watchdogs are disabled at reset (`0x24a54`: WDOG1/2 WDE cleared, RTWDOG unlocked and disabled), so long erases cannot trigger a reset.

### 2.2 Stock preset upload/download, id `0x0b` (HIGH, decompiled `0x1466e`, `0x145f2`)

| Direction | Frame | Notes |
|---|---|---|
| Upload (B) | `F0 43 58 70 0B 01 <slot> <128 raw bytes, each ≤ 0x7F> F7` (136 bytes) | **USB only** (`channel == 0`). Live preset `0x200068b4` ← `0x14fa8(msg+7, 128)`, then `0x740c(slot)` (EEPROM page slot+7, write-verify ×3), then `settings[0x6e] = 1` with blink timer `0x20018444 = 64000` (1.33 s), then CC 127 = slot sent on BLE (`0xee28(0x7f, slot, 1)`). The reply is always `0B 03 <slot>`, even over BLE, where nothing is written. |
| Download (A) | Request `F0 43 58 70 0B 00 <slot> F7` | USB reply: `0B 02 <slot> <128> F7`. BLE reply: three frames `0B 02 <slot> <0x30\|i> <50, 50, 28 bytes>`. |

The `0x0b` upload has **no chunking, sequence number, checksum or length field**. It is a single fixed 128-byte frame.

### 2.3 The real chunked-write machinery in stock: the IR store (HIGH)

This is the closest analog to a NAM upload. It uses ids `0x50`–`0x55` plus `0x10` (Capstone `0x193d6..0x19760`, `0x14758`; decompiled `0x782c`, `0x789a`, `0x7786`, `0x76ac`).

**Storage, 55 slots (`idx < 0x37`).** Each slot is 12 KiB at `0x30d30000 + idx*0x3000`:
- `+0x0000`: 4 KiB header sector. It holds 0x224 bytes from `0x20010ac8`: the 0x24-byte directory entry `0x20010330 + idx*0x24` (`[0]` flag, `[4..11]` name, `"--------"` when empty), followed by 0x200 bytes.
- `+0x1000`, `+0x2000`: 8 KiB of samples (2048 × float32), staged in the single RAM buffer `0x20010d38`.

Buffer kinds, from `0x782c(kind, idx)` (decoded from its `tbb` table):

| Kind | Buffer | Size |
|---|---|---|
| 0 | directory entry `0x20010330 + idx*0x24` | 0x24 |
| 1 | **NULL** | 0 |
| 2 | samples `0x20010d38` | 0x2000 |
| 3 | entry + 4 | 0x20 |
| 4 | IR parameters `0x20012d38 + idx*3` | 3 |
| 5, 6 | `0x20010cec` | 0x27 |

| id / dir | Wire payload (after `F0 43 58 70 id 01`) | Action | Reply |
|---|---|---|---|
| `50` B | `idxL7 idxH7` + 54 bytes (7-in-3 → 0x24) | directory entry ← data, then `0x789a(1, idx)` (header commit) | `50 03 idxL idxH` (15 B) |
| `50` A | `idxL7 idxH7` | – | `50 02 idxL idxH <0x24 → 54 B packed>` |
| `53` B | 198 bytes (7-in-3 → 132): **LE `u16 idx`, `u16 word_off`, 32 × u32** | `0x20010d38[word_off + k] = w[k]`. When `word_off + k + 1 == 0x800`, it calls `0x789a(0, idx)` (data commit). | `53 03 <2 = accepted \| 3 = final>` |
| `53` A | 6 bytes → `{idx, word_off}` | reads 32 words at `word_off` | `53 02 <198 B>` |
| `10` B | same as `53`, but `idx` is clamped to 0x7F (not 0x37) | same; also sets `settings[0x75] = 1` (IR engine `0xeb50` reloads) | `10 03 <status>` |
| `52` B | `idxL7 idxH7` | `0x76ac` clears the slot (name `"--------"`, samples 0, `0x20012d34 = 1.0`), then `0x789a(2, idx)` (header and data) | `52 02 idxL idxH` |
| `51` B / A | `idx, enable, p0, p1, p2` | select IR: `preset[9] = (idx + 1) \| (enable ? 0 : 0x40)`, parameters → `0x20012d38[idx]` and `preset[0x4e..0x50]` | `51 03` / `51 02 …` |
| `54` B | `{idx, word_off}` + 32 words | **writes through the NULL kind-1 pointer, i.e. ITCM `0x0 + off*4` (the vector table)**. Latent stock bug. | – |
| `55` | `msg[6] & 1` → `0x20019917` | flag | – |

**Commit is deferred.** `0x789a` only sets flags (`0x20012de0 = 3` for the header, `0x20012de4 = 1` for the data, and `0x20012de8 = idx`). The main-loop task `0x795c` → `0x7786` then does the work:
- header: erase 4 KiB and program 0x224 bytes;
- data: erase 2 × 4 KiB and program 0x2000 bytes.

If `idx` is the active IR (`(preset[9] & 0x3f) - 1`), it sets `0x20012ddc = 1` so the IR engine reloads. The stock design is therefore: **stage in RAM from the SysEx handler, write flash later from the main loop, then signal a reload by flag.**

**Stock hazards to never trigger** (none of them involve V5's region):
- `53`/`10` with `word_off > 0x7e0` writes past `0x20010d38`.
- `10` with `idx` 0x37..0x7F commits up to `0x30ea8000`.
- `54` B corrupts ITCM.

### 2.4 The NAM upload spec (already implemented in V5; verified against the stock limits above)

The Space V5 builder (`space_image_builder_v5.py:206`) patches flash word **`0x24407` from `0x14457` to `mpp_probe_query`** (BANKCODE, Thumb), so id 4 handler A is V5's. Only stock replies "unsupported".

**Envelope.** Request and reply share the same envelope:

`F0 43 58 70 04 02 'N' <sub> <ver> <pack7(packet)> F7`

- `rw = 02` routes the frame to handler A. `mpp_probe_query` rejects `rw ≠ 2`, `n > 329` and `channel > 1`, and accepts frames with or without the trailing F7.
- **pack7** is the MIDI-standard "8 to 7" scheme (`sysex_codec.cpp`): one MSB byte per 7 data bytes. **It is not** the stock 7-in-3 scheme.
- The largest V5 frame is 330 bytes, below the 515-byte assembler limit. It works on USB and on BLE (about 106 ms per frame over BLE).

**Stage 1: RAM transfer and live load, `sub = 'L'`, `ver = 1` (ModelReceiver, `model_receiver.cpp`).** The packet has a 24-byte header plus `len` bytes of data, all little-endian:

| Off | Field |
|---|---|
| 0 | magic `'MPL1'` = `0x314c504d` |
| 4 | version = 1 |
| 5 | op |
| 6 | `u16 len` (≤ 256) |
| 8 | `u32 session` |
| 12 | `u32 offset` |
| 16 | `crc32(data)` |
| 20 | `crc32(header[0..19])` |

| op | Request | Rules |
|---|---|---|
| 1 hello | session = offset = len = 0 | – |
| 2 begin | len 8: `u32 total = 8192`, `u32 crc32(full 8192-byte slot)` | new non-zero session |
| 3 data | offset, ≤ 256 bytes | must be in order (`offset == received`). Resending an already-received range is accepted only if the bytes are identical. |
| 4 commit | len 0 | needs `received == 8192`, a matching CRC and `valid_slot`. On success the model goes to active, and the engine is **reloaded live** (`load_active`, `++generation`). This is the "signal V5 to reload" step. |
| 5 abort / 6 status | len 0 | – |

- The slot format is `{0x3241504d 'MPA2', 1, 48000, 1871, 7484}`, then `crc32(weights)` at +20, 1 at +24, 0 at +28, then 1871 finite float32 weights at +32..7515, then FF padding up to 8192.
- The 48-byte reply carries `status` (0 ok, 1 malformed, 2 no session, 3 size, 4 order/session conflict, 5 CRC/validation, 6 incomplete), `received`, `active_crc`, 8192, 256 and 3.
- 8192 bytes take 32 data frames: about 0.1 s over USB, about 3.5 s over BLE.

**Stage 2: persist, recall and select, `sub = 'S'`, `ver = 1` (`mpp_bank_query`, `preset_runtime.cpp`).** The packet layout, little-endian:

| Off | Field |
|---|---|
| 0 | magic `'NP01'` = `0x3031504e` |
| 4 | version = 1 |
| 5 | op |
| 6 | slot (< 7) |
| 7 | 0 |
| 8 | non-zero request id |
| 12 | `u16 payload length` |
| 14 | 0 |
| 16 | payload |
| last 4 | `crc32` |

| op | Request | Action |
|---|---|---|
| 1 query | size 20 | – |
| 3 recall | size 20 | `recall(slot)`: flash → model → engine; preset bytes copied to `0x200068b4`, `0x20006934`, `0x20015d98`; `settings[2] = slot` |
| 2 save | size 132; 112-byte body: `crc32(active model 8192)`, `crc32(live preset 128 at *0x2000687c)`, `flags` (0/1 = listen on recall), `buffer` (8/16/32), `sha256[32]`, `name[64]` (UTF-8, NUL-terminated) | `Bank::save` (below), then `read_slot`, `current = slot`, `settings[2] = slot` |

**Bank layout.** Base `0x30384000`; slot *s*, copy *c* ∈ {0, 1} is at `0x30384000 + (2s + c) * 8192`; the bank ends at `0x303a0000`. The record:

| Off | Field |
|---|---|
| 0 | `'NPB1'` = `0x3142504e` |
| 4 | 1 |
| 8 | slot |
| 12 | generation |
| 16 | `crc32(model + FF padding, 8192)` |
| 20 | flags |
| 24 | buffer |
| 28 | 0 |
| 32 | sha256 |
| 64 | name[64] |
| 128 | preset[128] |
| 256 | model[7516] |
| 7808 | optional FX-blocks block |
| 8184 | `crc32(record[0..8183])` |
| 8188 | commit word `'DONE'` = `0x454e4f44` |

**Save sequence:**
1. Erase two 4 KiB sectors of the **older** copy.
2. Program 32 pages through `0x9965`.
3. Read back and compare.
4. Program the 4-byte commit word at +8188 (`n == 256 - (addr & 255)` holds).
5. Read back and validate.

The reply is a 276-byte NP01 response (status, current, occupied mask, `headers[slot]`, CRC), 326 bytes on the wire.

**Why this is correct on Space (HIGH):**
- Every primitive address V5 uses (`0x98d5`, `0x9965`, `0x99b1`, `0x15239`, `0x1440f`, `0x2000687c`, `0x20006884`) was re-verified on Space in this pass.
- The bank region is disjoint from every stock flash writer:
  - IR `0x30d30000..0x30ea8000` (worst case);
  - the update flag `0x3003d000..0x3003efff`.
- Commands run in thread mode, and V5 checks `ICSR & 511`.
- While IRQs are masked for an erase, USB NAKs and the BLE DMA ring keeps about 650 ms of data, so no input is lost.

**What a NAM handler on id 4 needs and V5 already does:**
1. receive chunks from USB or BLE;
2. validate and stage in RAM, never writing flash from a partial transfer;
3. on commit, load the engine live;
4. on save, write the A/B record at `0x30384000` with a commit marker;
5. on recall, or on the stock preset path `0x73d0` → `mpp_bank_request`, reload.

V5 differs from the stock IR protocol in two ways: it writes flash synchronously in the handler, with IRQs masked and audio paused, rather than from a deferred main-loop task; and it uses CRCs and sessions, which stock has none of.

**Not firmware unknowns, but V5 product limits:**
- The protocol carries only the fixed-size A2-lite model (1871 weights). Larger `.nam` files (standard WaveNet) need a new format version and a larger slot.
- For id-4 frames that are not `'N'`, V5 is silent, whereas stock replies `7f 02`. The NUX app never sends id 4.

---

## 3. GAP 3: preset record tail bytes `0x64..0x7F` (CLOSED for firmware)

### 3.1 Firmware access census (HIGH)

- **Scan 1:** every function that loads `0x2000687c` (live-preset pointer), `0x200068b4` (live record), `0x2000a5c4`/`0x2000a598` (EEPROM images), `0x2000ae48` (template), `0x20006934` or `0x20015d98` was scanned for byte loads and stores at offsets `0x55..0x7F`, and for address arithmetic `add #0x64..#0x7f`.
- **Result:** every hit resolved to a different base:
  - `settings` = `*(0x2000687c + 8)`, for example `settings[0x6e]` (blink) and `settings[0x75]` (IR-reload flag written by `0x14758` and read by `0xeb50`);
  - the amp-map table (`0x2000a180 + 0x6a`);
  - audio buffers.
- **No stock code reads or writes any preset byte in `0x64..0x7F` by offset.** The CC descriptors end at `preset[0x54]`, and SysEx `0d` writes only `0x5A..0x62`.
- The tail moves only in whole-record 128-byte copies:
  - `0x714c` template init (which itself only sets `template[3] = slot + 1`, the default amp per slot);
  - `0x7284` / `0x73d0` / `0x740c` / `0x74d2` (EEPROM load, select, save and factory reset);
  - SysEx `0b` / `0c` through `0x14fa8` (each byte masked to 7 bits);
  - V5 `recall()` (`record+128` copied to three destinations).

### 3.2 Byte map (values from the CRT factory images `0x2000a944 + slot*0x80` and template `0x2000ae48`)

| Off (dec) | Field (app name, mightier_amp `PresetDataIndexPlugPro` via `knowledge/device/mighty-space.json`) | Factory | Template | Firmware use |
|---|---|---|---|---|
| 0x64–0x73 (100–115) | UserName1–16, NUL-padded | `"NULL"` | `"NULL"` | none |
| 0x74 (116) | swsel1 | 01 | 01 | none |
| 0x75 (117) | swsel2 | 00 | 00 | none |
| 0x76 (118) | swsel3 | 00 | 00 | none |
| 0x77 (119) | pdsel1 | 01 | 01 | none |
| 0x78 (120) | pdsel2 | 02 | 02 | none |
| 0x79 (121) | version | 0x4D (77) | 0x4D | none |
| 0x7A–0x7C (122–124) | scene1–3 | 00 00 00 | 00 00 00 | none |
| 0x7D–0x7E (125–126) | unlabeled | 00 00 | 00 00 | none |
| 0x7F (127) | unlabeled | **07** | **00** | none |

- The QR format carries only bytes 0..112 (`qrDataLength = 113`), so the app truncates names to 13 characters (`name.maxLengthInQr = 13`) and **bytes 0x71..0x7F never travel by QR**.
- Firmware-side confidence is HIGH. App-side labels are MEDIUM (taken from the app source, not observed on the wire).

### 3.3 V5 implications (HIGH)

- The whole tail is firmware-transparent. The only write paths are the USB editor's `0b`-B (whole record) and EEPROM load or factory reset. BLE clients cannot rewrite individual tail bytes.
- **The best location for a relocated V5 NAM marker is `0x7D`–`0x7E`.** These bytes are 0 in every stock record, unlabeled by the app, outside the QR, not CC-addressable and never interpreted by firmware.
  - Values must be ≤ 0x7F, because `0x14fa8` masks bytes on dump.
  - This is the concrete target for global-report §3.7 option 1a; the marker currently sits at `p[33..34]`, which CC 29–30 can destroy.

---

## 4. GAP 4: auto-off timer (CLOSED, HIGH)

**Timer mechanics** (decompiled `0x158ac`, `0xac4c`, `0xaa06`, `0x5cde`; Capstone `0xd2d4`, `0x5c30`):
- The audio IRQ (`audio_dma_irq 0xac4c` or `sai1_fifo_irq 0xaa06`) runs the callback once per **8-sample block at 48 kHz**. The callback's first step, `0x158ac`, **decrements every timer by 8** (saturating at 0). That includes `0x2001843c`.
- Timers are therefore in **samples at 48 kHz**. The same rate is confirmed by:
  - `0x20018464`, which wraps at 48000 (1 s);
  - the main loop's ms = samples / 48 conversion;
  - the GEQ's fs = 48000;
  - the manual (48 kHz).
- **Reload value:** `14 400 000` (`0xdbba00`, literal at `0x5dea`). **14 400 000 / 48 000 = 300 s = 5 minutes.**

**What resets it.** It is reloaded on every main-loop pass (about every 1 ms) unless **all six** idle bits in `settings[0x6d]` are set. Any one of these conditions reloads it:

| Bit | Condition |
|---|---|
| 0 | USB host attached (`0x200185d4 == 1`; the same flag gates USB-MIDI service in `0xcd56`) |
| 1 | `settings[0x0f] == 1` (power/USB status) |
| 2 | BLE connected (`settings[0x0e] == 1`) |
| 3 | guitar jack inserted (`settings[5] == 1`) |
| 4 | second input detect (`settings[9] == 1`) |
| 5 | auto-off disabled (`state[0x16] == 0`; header byte 0x13, default 1, writable through SysEx `14`) |

**Playing does not reset the timer;** only connection and jack state does.

**What it triggers.** When the timer reaches 0 with all bits set, `settings[0x23] = 1`, and on the same pass:
1. `0xcea4` turns all LEDs off: RGB `0x9622(0)`, and GPIO DR_CLEAR `0x40c64084 = 0x40000`, `0x40c68084 = 0x80`, `0x40c6c084 = 0x800`.
2. `0xd2d4(100000)` waits **100 ms** (a DWT CYCCNT busy-wait in µs: cycles = µs × clk/1e6).
3. **`0x40c64000` (GPIO data register) bit 28 is cleared.** This is the **power-hold line**, which `0x57e2` asserts at boot and `0x5cde` re-asserts at the end of every normal pass.
4. The firmware spins in `b .` until power drops.

No watchdog can intervene, because all three are disabled at reset (`0x24a54`). Test mode (`settings[0x80] == 1` with `X[0x3a] == 1`) powers off the same way.

**Under V5 (HIGH):**
- `mpp_probe_audio` calls `0x158ad` at the start of every block, before its ready/running gate.
- `mpp_link_irq` calls stock `0xac4d`, which keeps the `0x20018410 += 8` main-loop tick.
- The stock main loop (`0x5cde`) is untouched.

**Auto-off therefore behaves identically under V5: 5 minutes.**

---

## 5. GAP 5: RGB LED byte order and colour table (CLOSED, HIGH)

**Driver chain (Capstone `0x9484`, `0x9552`, `0x9588`, `0x9622`):**
- `0x9484` sets up LPSPI at `0x40114000` with the NXP SDK `LPSPI_MasterInit`: baud `0x65b328` (6.667 MHz, 150 ns per bit), **16 bits per frame**, CPOL 1, CPHA 1, and **direction 0 = MSB first**.
- `0x9552` is the encoder. It tests bit 23 of the colour, then bit 22, then shifts left by 2 per iteration, for 12 iterations. Each LED bit becomes one SPI byte: `0xF0` (600 ns high) for a 1, `0xC0` (300 ns high) for a 0, giving a 1.2 µs bit period. Two LED bits are packed per u16, with the earlier bit in the high byte.
  - These timings are exactly SK6812/WS2812B T1H/T0H.
- eDMA ch1 then moves 0x3e u16 words (24 data bytes plus a 100-byte zero reset tail, 120 µs) to LPSPI TDR `0x40114064`, 16 bits per transfer.
- **No byte reordering anywhere.** The table word is shifted out MSB-first: bits 23..16 first, then 15..8, then 7..0.

**Byte order (HIGH).** The first byte on the wire is the table's top byte. SK6812/WS2812 parts latch **G, R, B** in that order, so the table words are **`0xGGRRBB`**. This is confirmed independently:
- The mightier_amp app's Plug Pro/Space channel colours (`preset_constants.dart` `channelColorsPro`) are green, orange, red, blue, light cyan, pink and lavender.
- The GRB reading matches all seven. The RGB reading would make preset 1 red and preset 3 green, mismatching 4 of 7.

**Colour table `0x20003520[settings[2]]`** (CRT image):

| Preset (slot) | Table word | G R B | True RGB | Colour (app reference) |
|---|---|---|---|---|
| 1 (0) | `0xff0000` | ff 00 00 | **#00FF00** | green (0,255,0) |
| 2 (1) | `0x1f1f00` | 1f 1f 00 | **#1F1F00** | yellow/orange, dim (240,160,10) |
| 3 (2) | `0x00ff00` | 00 ff 00 | **#FF0000** | red (220,0,0) |
| 4 (3) | `0x0000ff` | 00 00 ff | **#0000FF** | blue |
| 5 (4) | `0x0f001f` | 0f 00 1f | **#000F1F** | light cyan / azure, dim (130,225,255) |
| 6 (5) | `0x000c0c` | 00 0c 0c | **#0C000C** | pink / magenta, dim (231,120,215) |
| 7 (6) | `0x1f0f7f` | 1f 0f 7f | **#0F1F7F** | lavender (225,190,231) |

**Other LED behaviour:**
- Test mode lights `0xff0000`, which is **green** on the wire.
- The save blink (`0xd11e`) alternates the slot colour with off every `0x2580` = 9600 samples (200 ms) for 64000 samples (1.33 s).
- A V5 save confirmation can reuse it by setting `settings[0x6e] = 1` and `0x20018444 = 64000`.

---

## 6. Address additions (not yet merged into `space-re-full-address-table.json`)

- **Audio gains:** `0x2000af28`/`af2c` headphone smoother {gain, target}; `0x2000af30`/`af34` main smoother; `0x200006e8`/`ec` phone-audio smoother; `0x200006f0` / `0x20000710` phone L/R scratch; `aux_gain_stage 0x16718`; `settings[0x10]` = phone-audio knob (knob 7).
- **Timers:** block `0x2001841c..0x20018468` (samples, −8 per block, in `0x158ac`); auto-off `0x2001843c` (reload 14 400 000); power-hold GPIO `0x40c64000` bit 28; delay-in-µs `0xd2d4`; watchdog disable `0x24a54`.
- **Flash:** erase-4K `0x98d4`, page program `0x9964`, multi-page program `0x99e0`, read `0x99b0`, ops table `0x2000b484` (init `0x982a`).
- **IR store:** `0x782c` (buffer resolver), `0x789a` (commit request), `0x7786` via `0x795c` (deferred commit), `0x76ac` (clear); directory `0x20010330`; samples `0x20010d38`; parameters `0x20012d38`; flags `0x20012ddc`/`de0`/`de4`/`de8`.
- **SysEx:** handlers `0x50`–`0x55` (`0x193d6..0x19758`) and `0x10` (`0x14758`); 7-in-3 codec `0x14f7c`/`0x14f44`; assembler `0xcdaa` (buffer `0x20016e28`, count at `+0x204`, 515-byte limit); send `0x15238`.
- **LED:** LPSPI init `0x9484`, encoder `0x9552`, SK6812-class timing, GRB order.

## 7. Tooling notes

- When the requested address is not a Ghidra function entry, REA's `decompile` silently falls back to a **file-offset** mapping (file offset `N` maps to address `N - 0x1000`) and decompiles whatever contains that address.
  - Example: `0x1965e` returned `FUN_00018c48`.
  - Always check the returned `FUN_` name, and use Capstone for such entries (`0x194d0`, `0x1965e`, the `tbb` table at `0x7836`).
- Background REA runs died with the parent shell; foreground batches of 5–7 addresses (about 2.5 min) were reliable.

---

**Remaining unknowns that affect V5 behaviour: 0**

Residuals that do not affect V5 behaviour:
1. **App semantics of preset bytes `0x7D..0x7F`.** No app label exists; factory `0x7F = 07`. Firmware never touches them.
2. **Physical labels of idle inputs `settings[0x0f]` and `settings[9]`.** The auto-off logic is fully proven; only the panel names are MEDIUM.
3. **Visual confirmation of the GRB order on the physical LED.** It is HIGH by code plus app-table triangulation, and V5 does not drive the LED.
