# Space V3.0.4 global analysis: storage, UI, BLE/MIDI and V5 cross-check (REA + Ghidra)

**Target:** stock `research/firmware/space-firmware-pure.bin` (sha256 `29f0fa18…`), wrapped as `rea-cortexm/space-firmware-pure-cortexm7.elf` (sha256 `4a9bcdde…`, Thumb, base 0x0).
**Tooling:** REA 6.7.0 CLI `decompile` with the Ghidra 12.1.4 provider, unsandboxed, using a fresh `/tmp` snapshot. About 130 functions were decompiled.
- Capstone 5.0.7 was used for functions that Ghidra has no entry for (`0x144e8`, `0x146ca`, `0x146fa`, `0x14376`, `0x14290`), for the SysEx predicates, and for a whole-image BL-caller scan.
- RAM tables were read from the CRT image `v5/out/crt_SP.bin` (base 0x20000000).

**Scope:** analysis only. No source was modified and nothing was built. This report complements `rea-audio-analysis.md`, which covers the audio path and the global EQ DSP; that material is not repeated here.

**Confidence levels:**
- **HIGH:** decompiled or disassembled, with constants read from the image.
- **MEDIUM:** the logic is decompiled but the hardware meaning is inferred.
- **LOW:** inference.

---

## 0. Bottom line for V5

1. **The NUX app cannot overwrite V5's NAM bank (HIGH).**
   - Every stock preset and EQ write goes to the **I²C EEPROM** (device 0xA0, 128-byte pages) through `0xf2ea`.
   - The only stock FlexSPI flash writers are the IR store `0x7786` (`0x30d30000..0x30dd2000`) and the firmware-update flag `0x19304` (`0x3003d000..0x3003efff`).
   - V5's bank at `0x30384000..0x303a0000` and its globals at `0x303a4000` are never addressed by stock code. That was already shown by the word scan in `space-re-full-address-table.json` and is confirmed here by the save path.
2. **The NUX app does conflict with V5 functionally, in four ways (HIGH, static):**
   - **a. The app's amp-knob CCs land on V5's NAM controls.** The stock CC map sends CC 23–30 to preset bytes 27–34 (`0xefa2` writes them into the live preset). V5 keeps its six NAM controls in `p[27..32]` and its validity marker in `p[33] == 78`, `p[34] ∈ {1, 2}`.
     - **Any CC 29 or CC 30 from the app destroys the marker.** `mpp::tone::decode()` then silently falls back to the defaults (48/12/12/12/100/48).
     - CC 23–28 change the NAM controls directly, with the stock 0..127 range. Values above V5's limits (`>96` or `>24`) also fail `valid()` and fall back to the defaults.
   - **b. Saves made in the app do not survive V5.** SysEx `75/30` (save) and `0b`-B (USB preset upload) write EEPROM page slot+7 and `0x2000a5c4`. V5's `recall()` copies `record+128` from its own flash into the live preset and never reads the EEPROM image, so app edits disappear on the next V5 recall or reboot.
   - **c. V5's occupancy mask is persisted into the EEPROM header.** V5's `mask()` writes `state+0x13`. Stock `0x758c` runs on every main-loop pass, copies `state+0x13` into header byte 0x0A and writes EEPROM page 0 one second after any change. After a downgrade to stock, the preset button only cycles the slots V5 had occupied.
     - In the other direction, CC 83 (from the app) writes `state+0x13` and can enable empty V5 slots for the button. `recall()` on an empty slot then calls `mpp_bank_clear()`, which drops NAM.
   - **d. A USB preset upload (`0b`-B) replaces the whole live preset**, including `p[27..35]`, with stock data. That clears V5's marker, so the NAM controls revert to defaults.
3. **The global EQ `0x1692e` can be called from V5 (HIGH).**
   - Its RAM is all DTCM: parameters `0x20000828..35`, state `0x200052d4..0x20005adb`, taper `0x200061c4..0x20006357`, and the shared scratch `0x20036080..0x200361ff`. All of it is disjoint from V5's `.bss` (`0x202e4020..0x2030f000`).
   - The scratch is shared with the aux EQ and the other engine slots, but they all run sequentially inside the same audio IRQ, so sharing is safe.
   - Coefficients are rebuilt only when parameters change, and at most one band is rebuilt per block. Bands therefore output zero for up to 9 blocks (about 1.5 ms) after the very first call.
4. **The stock amp frame (×0.2 in, ×8 out) should not be copied literally into NAM (MEDIUM).**
   - The ×0.2 is part of the NUX model calibration and would underdrive NAM captures by 14 dB.
   - Use per-model output makeup instead, normalised from `.nam` loudness metadata. The fixed fallback is the stock frame's net +4.08 dB (×1.6), and it should be measured with the bypass A/B test in `rea-audio-analysis.md` §7.
5. **Never forward these SysEx families from V5 code:**
   - **`F0 43 58 40`** (`0x15124`) erases the boot flag region through `0x19304`; it is an enter-updater command.
   - **`F0 43 58 50`** is the firmware-update query.
   - **`F0 4E 55 58`** frames are addressed to and from the BLE module.

---

## 1. EEPROM preset storage (HIGH)

### 1.1 Bus and driver

The I²C bus is bit-banged:

| Routine | Role |
|---|---|
| `0x9cc0` | START |
| `0x9daa` | write a byte |
| `0x9d1c` | ACK check |
| `0x9df6` | read a byte |
| `0x9bb8`, `0x9bec`, `0x9c20` | ACK clocking, with `0xd2d4(10)` delays between phases |
| `0x9cdc` / `0x9cf8` | STOP / NACK |

Errors are latched in `0x20014934`.

The EEPROM is at device address **0xA0** (7-bit 0x50) and uses **two address bytes**, so it is a 24Cxx part of at least 32 Kbit. `0xf2d0` masks the page number to 9 bits, which allows up to 64 KB.

```c
// 0xf2d0  eeprom_read(page, dst, len)
DAT_2001991c = 0;                               // busy/abort flag
i2c_read(0xa0, (page & 0x1ff) << 7, dst, len);  // 0x9fb8: W addr16, Sr, R len

// 0xf280  eeprom_write(page, src, len)
addr = page << 7;
for (; len > 0x80; len -= 0x80) { i2c_write(0xa0, addr, src+off, 0x80); off += 0x80; addr += 0x80; delay(20000); }
i2c_write(0xa0, addr, src+off, len); delay(20000);     // 0x9eaa; ~20 ms tWR

// 0xf2ea  eeprom_write_verify(page, src, len)   -- the only write entry used by callers
eeprom_write(page, src, len);
i2c_read(0xa0, page<<7, 0x2000e9c0, len);
if (memcmp(src, 0x2000e9c0, len)) { eeprom_write(...); read; if (memcmp(...)) { eeprom_write(...); read; } }  // 3 tries
```

Callers of `0xf2ea`, from the BL scan plus decompilation:

| Caller | What it writes |
|---|---|
| `0x740c` | save a preset |
| `0x7488` | save the aux-EQ banks |
| `0x74aa` | save the global-EQ banks |
| `0x74d2` | factory reset (writes everything) |
| `0x758c` | lazy header save, via a tail call |

### 1.2 Page layout

| Page | Byte address | Size | RAM image | Contents |
|---|---|---|---|---|
| 0 | `0x0000` | 0x14 | `0x2000a598` | header (below) |
| 1–3 | `0x0080..0x01ff` | – | – | not referenced by this firmware |
| 4 | `0x0200` | 0x38 | `0x2000ad5c` | **global EQ**: 4 banks × 14 bytes. Live copy `0x20006a68`, selected by `settings[0x1b]` (`0x746c`). |
| 5 | `0x0280` | – | – | not referenced |
| 6 | `0x0300` | 0x38 | `0x2000acec` | **aux EQ**: 4 banks × 14 bytes. Live copy `0x20006a58`, selected by `settings[0x18]` (`0x7450`). |
| 7–13 | `0x0380..0x06ff` | 7 × 0x80 | `0x2000a5c4 + slot*0x80` | **presets 0–6** (page = slot + 7) |

Shadows used for change detection are at `0x2000acd8` (header), `0x2000ad24` (aux EQ) and `0x2000ad94` (global EQ).

### 1.3 Header (page 0, 20 bytes)

The defaults are at `0x2000a5ac`: `4d 54 53 50 41 43 45 00 4e 00 7f 32 00 01 00 00 0a 00 00 01`.

| Off | Default | Field | Unpacked to |
|---|---|---|---|
| 0–7 | `"MTSPACE\0"` | signature, compared by `0xf370` | – |
| 8 | `0x4e` | layout version; must equal the default | – |
| 9 | 0 | current preset slot | `settings[2]` |
| 0x0A | `0x7f` | enabled-preset mask, used by the button | `state[0x13]` |
| 0x0B | `0x32` | ? | `state[0x14]` |
| 0x0C | 0 | aux-EQ bank | `settings[0x18]` |
| 0x0D | 1 | ? | `state[0]` |
| 0x0E | 0 | global-EQ bank | `settings[0x1b]` |
| 0x0F, 0x10, 0x11 | 0, 10, 0 | ? | `0x20006aa0[0]`, `[1]`, `[7]` |
| 0x12 | 0 | unused | – |
| 0x13 | 1 | auto-power-off enable | `state[0x16]` |

### 1.4 Boot load `0x7284` (called from main init `0x5c30` after the codec init)

Ghidra resolves `0x7280` and `0x722e` into `0x71fc`, which is the unpack tail. The real entry is `0x7284`.

```c
eeprom_read(0, 0x2000a598, 0x14);
if (memcmp(hdr, "MTSPACE\0", 8) == 0 && hdr[8] == 0x4e) {
    eeprom_read(6, aux_eq_banks, 0x38);  eeprom_read(4, geq_banks, 0x38);
    for (s = 0; s < 7; ++s) eeprom_read(7+s, 0x2000a5c4 + s*0x80, 0x80);
} else factory_reset();                               // 0x74d2
copy shadows; unpack header (table above);
aux_eq_select(settings[0x18]); geq_select(settings[0x1b]);
preset_select(settings[2]);                           // 0x73d0 -> V5 hook mpp_stock_preset_select
eeprom_read(0, 0x2000acc4, 0x14);                     // second read; signature mismatch -> X[0x31] = 1 (EEPROM fault flag)
```

### 1.5 Writers

```c
// 0x740c preset_save(slot)                 callers: 0x1468c (SysEx 0b-B), 0x14da2 (SysEx 75/30)
if (slot < 7) { memcpy(0x2000a5c4+slot*128, live 0x200068b4, 128); eeprom_write_verify(slot+7, ..., 128); ++save_count_0x20019922; }
eeprom_read(slot+7, 0x2000a5c4+slot*128, 128);   // read-back refresh

// 0x7488 aux_eq_save(bank<4):  bank image <- live 0x20006a58; write page 6 (all 4 banks)
// 0x74aa geq_save(bank<4):     bank image <- live 0x20006a68; write page 4 (all 4 banks)

// 0x758c header_autosave()  -- called every main-loop pass from 0x7608
hdr[9..0x13] = {settings[2], state[0x13], state[0x14], settings[0x18], state[0], settings[0x1b], X0[0], X0[1], X0[7], -, state[0x16]};
if (memcmp(shadow 0x2000acd8, hdr, 0x14)) { dirty(0x2000a5c0) = 1; timer 0x20018424 = 48000; shadow = hdr; }
else if (dirty && timer == 0) { dirty = 0; eeprom_write_verify(0, hdr, 0x14); }   // ~1 s debounce

// 0x74d2 factory_reset(): aux banks = all 50 (page 6); GEQ banks = flash 0x25a30 (page 4);
//   presets 0..6 <- factory image 0x2000a944 (pages 7..13); 0x78c2 factory IRs; header <- defaults (page 0).
//   Triggers: SysEx 75/32, test-mode flag X[0x39] (0x7608), bad signature at boot.
```

`0x714c` (boot, before the EEPROM load) does the following:
- seeds the CC map `0x200182e8[i] = i` for `i < 0x7c`;
- initialises all 7 RAM presets from the template `0x2000ae48`, setting `template[3]` to slot+1;
- fills the 128-entry SysEx table with the stub `0x14457`, then copies the flash table (`0x14e9a`).

### 1.6 Preset record format (128 bytes, HIGH for layout, MEDIUM for names)

The record is **0x80 bytes**; the "125-byte" figure in earlier notes is not supported by the code. Every consumer copies 0x80 bytes:
- `0x73d0` and `0x740c`;
- the EEPROM pages;
- the SysEx dump/restore `0x14fa8(…, 0x80)`;
- V5 `record+128`.

The parameter ranges come from the CC map (§3.4), which addresses each block's parameters directly.

| Offset | Size | Field | Notes / CC |
|---|---|---|---|
| 0x00–0x0A | 11 | per-node byte for nodes 0–10: bit 6 (0x40) = **bypassed**, bits 0–5 = model/type | CC 0–10. `0xda00` tests each byte; amp = `p[3]` |
| 0x0B–0x0E | 4 | constants (`02 32 00 02` in every factory preset) | 0x0E = block header for node 1 |
| 0x0F–0x12 | 4 | node 1 parameters | CC 13–16 |
| 0x13 | 1 | block header (2) | |
| 0x14–0x19 | 6 | node 2 parameters | CC 17–22 |
| 0x1A | 1 | block header (7) | |
| **0x1B–0x22** | **8** | **amp (node 3) parameters, 27..34** | **CC 23–30.** V5: `p[27..32]` = NAM controls, `p[33] = 78`, `p[34] = 1/2` |
| 0x23 | 1 | block header (7) | V5: `p[35]` = NAM buffer setting (not CC-addressable) |
| 0x24–0x2F | 12 | node 4 (EQ) parameters | CC 31–42 |
| 0x30 | 1 | header (2) | |
| 0x31–0x34 | 4 | node 5 parameters | CC 43–46 |
| 0x35 | 1 | header (4) | |
| 0x36–0x3B | 6 | node 6 parameters | CC 47–52 |
| 0x3C | 1 | header (4) | |
| 0x3D–0x44 | 8 | node 7 parameters | CC 53–60 |
| 0x45 | 1 | header (3) | |
| 0x46–0x49 | 4 | node 8 parameters | CC 61–64 |
| 0x4A | 1 | header (6) | |
| 0x4B–0x50 | 6 | node 9 parameters (IR: `p[9] & 0x3f` = IR index + 1) | CC 65–70 |
| 0x51–0x53 | 3 | ? (`02 32 32`) | |
| **0x54** | 1 | **preset level**: 0..100, 50 = 0 dB, ±12 dB (`0x6f98`) | CC 73 |
| 0x55–0x57 | 3 | SysEx id 3 fields | |
| 0x58 | 1 | route bits (`& 3`) | |
| 0x59–0x63 | 11 | **chain order** (a permutation of 0..10). SysEx `0d` writes 0x5A..0x62 | |
| 0x64–0x73 | 16 | preset name, NUL-padded (`"NULL"`) | |
| 0x74–0x7F | 12 | `01 00 00 01 02 4d 00 00 00 00 00 07` in every factory preset; unknown | |

**Wire encoding:** `0x14fa8` does no 7-bit packing. It copies each byte as `b & 0x7f`, or `b & 0x0f` if bit 7 is set, so every stored byte must be ≤ 0x7F.

---

## 2. UI subsystem

### 2.1 Main loop `0x5c30` (HIGH)

```c
init: 0x59d4 settings/pointers -> 0xa05c/0xa0e8 codec -> 0x7284 EEPROM -> 0xa198 LPUART1 (BLE) -> ...
for (;;) {
  wait until DAT_20018410 >= 49;  DAT_20015e98 = n/48;   // ms elapsed (48 samples per ms)
  knob_scanner(); ui_task 0xc928; power 0x5cde; midi 0xcd56; 0x7012 (FX timers);
  bank_service 0x568a (V5 hook); ir_flash 0x7786; 0xad4c; header/factory 0x7608; leds 0xcfba;
}
```

`0xc928` (UI task) calls the following:
- `0xc360` debounce;
- `0xc718` button actions;
- `0xc5ec` switches and jack-detects;
- `0xca96` tempo notify;
- `0xca4a`, which mirrors preset bytes 1–9 to `0x20006a78`.

It also runs the BLE-module handshake (§3.2).

### 2.2 Inputs

**Debounce `0xc360` (HIGH logic, MEDIUM pin roles).** About 20 GPIO bits, from `0x40c64000`, `0x40c68000`, `0x40c6c000` and `0x40c70000`, are shifted into 32-bit history words:
- `0x200063a4..c0`: 8 momentary buttons;
- `0x200063c4..f0`: 12 switches and detects.

A word of 0 or 0xFFFFFFFF counts as a stable level.

**Button edges `0xc4fa`.**
- A press sets the event byte `0x20006370[i] = 1` and starts a hold counter.
- Hold actions:
  - button 0 held for more than 8000 ms sets `settings[0x74] = 1` (BLE module reset/pairing request, sent as BLE cmd 0);
  - button 2 held for 2000 ms sets event `0x20006372 = 2`;
  - button 4 held for 1000 ms sets event `0x20006374 = 2`.

**Switch mapping `0xc5ec`.** `0xc5b6(index, &dst)` maps a debounced level to a settings byte.

| Input index | Settings byte | Meaning | Confidence |
|---|---|---|---|
| `0x200063c4` | `+0x0a` | footswitch jack 1 detect (2 s debounce) | MEDIUM |
| `0x200063c8` | `+0x0b` | footswitch jack 2 detect | MEDIUM |
| 2 | `+0x05` | guitar input detect; drives the audio input gate and auto-off | MEDIUM |
| 3 | `+0x06` | headphone detect; drives the route (main vs headphone) | HIGH for the route effect |
| 4 | `+0x07` | mutes main R | MEDIUM |
| 6 (inverted) | `+0x09` | second input detect (gate) | MEDIUM |
| 8 | `+0x0e` | **BLE connected** | MEDIUM |
| 7 | `+0x0f` | power/USB status | LOW |
| 9, 10 | `+0x04`, `+0x0d` | charge status | MEDIUM |
| 5 | `+0x25` | ? | – |
| 11 | `+0x0c` | ? | – |

These values are mirrored into `X[0x25..0x2a]`, the test-mode report block at `0x20006ab4`.

### 2.3 Button actions `0xc718` (HIGH)

```c
if (settings[0x80] == 1) { /* factory test mode: each event toggles X[0x14], X[0x1c..0x1f] */ }
else {
  if (ev[0]) {                                   // main PRESET button
    if (settings[1] == 1) { settings[0x18] = (settings[0x18]+1) & 3; aux_eq_select(); }   // alt mode: cycle aux-EQ bank
    else if (state[0x13]) {
      s = settings[2]; do s = (s+1) % 7; while (!(state[0x13] & 1<<s) && --tries);
      settings[2] = s; preset_select(s);          // 0x73d0  (V5 hook)
      send_PC(s, USB); send_PC(s, BLE);           // 0xee6e both transports
    }
    0xa46a();  ev[0] = 0;
  }
  if (settings[0x0a]) {                          // external footswitch present
    ev[3] -> next enabled preset;  ev[4] -> previous enabled preset   (same select + PC echo)
  }
  if (settings[0x0b] || midi_looper_cc_0x2001991e) { 0x13978(); 0x139ac(); }  // tap-tempo / drum toggle, looper
  else reset looper/tap event state;
}
// tail: looper overdub/undo list maintenance (0x20014978 records, 12 bytes each)
```

- **Channel switching** writes `settings[2]`, calls `0x73d0` and echoes a Program Change on both transports. MIDI PC (`0xccce`) follows the same path.
- **The preset button wraps within `state[0x13]`.** With V5, that mask is V5's occupied mask, so the button cycles only the NAM slots.
- `0x13978` handles footswitch-2 events: it toggles the drum enable `U[6]` (`0x20006890 + 6`), or calls tap-tempo `0xcafc` (BPM clamped to 40–240 through a 250–1500 ms interval, stored as a 14-bit value in `U[7]` / `U[8]`).
- `0x139ac` is the looper state machine (state word `0x20006464`). CC 81 also drives it remotely, by writing `0x2001991e` through `0xeeb2`.

### 2.4 LEDs `0xcfba` (HIGH logic, MEDIUM colour order)

There is **no LCD**. No display driver exists. The only SPI-DMA consumer is the RGB LED.

**RGB preset LED: one WS2812-class LED driven by SPI and DMA.**

```c
// 0x9588 encode(rgb24): 12 x u16, each = 2 LED bits, 1 -> nibble 0xF, 0 -> 0xC (4 SPI bits per LED bit), MSB first
// 0x9622 led_set(rgb): encode -> 0x20006678; if changed, eDMA ch1: 0x20006478 -> LPSPI TDR 0x40114064, 0x3e words (0x7c bytes incl. reset tail)
```

`0xcfba` picks the colour as follows:
- normally `led_set(table_0x20003520[settings[2]])`;
- it blinks while `settings[0x6e]` is set (preset saved; timer `0x20018444` = 64000) through `0xd11e`;
- in test mode it shows `0xff0000` or off, according to `X[0xc]`.

The colour table at `0x20003520`, slots 0–6, is `0xff0000, 0x1f1f00, 0x00ff00, 0x0000ff, 0x0f001f, 0x000c0c, 0x1f0f7f`. The wire order (GRB vs RGB) is not proven statically.

**Discrete GPIO LEDs.** Registers `+0x84` and `+0x88` are the GPIO DR_SET and DR_CLEAR registers.

| Pin | Function |
|---|---|
| `0x40c64000` bit 17 | BLE-connected indicator (`settings[0x0e]`, while `settings[0x71]` is set) |
| `0x40c64000` bit 18 | lit for the first 43200 ticks after the BLE module is detected, or when `settings[0x0f]` is set. Blinks while `settings[0x6f]` is set (EQ bank saved; `0xd16c`, timer `0x20018448`). |
| `0x40c6c000` bit 11 | charge/battery LED (`0xcf26`). On while charging (`settings[4]`, `[0xd]`); blinks when the battery level `settings[0x6c]` is in 0x82..0x8f. |
| `0x40c68000` bits 7 and 5 | looper/drum status: recording, playing, overdub and blink modes from `0x20006464` / `0x20019912` |

`0xcea4` / `0xced4` turn all LEDs off or set them all on (used before auto power-off).

### 2.5 Auto power-off `0x5cde` (HIGH logic, LOW timing)

- `settings[0x6d]` collects six idle bits:
  - USB not attached;
  - `[0xf]` not 1;
  - BLE not connected;
  - guitar not inserted;
  - `[9]` not 1;
  - `state[0x16]` (auto-off enabled).
- If all six stay set until timer `0x2001843c` (reload 14 400 000) expires, `settings[0x23] = 1`. The firmware then turns the LEDs off and spins.
- The same spin happens in test mode when `X[0x3a] == 1`.

### 2.6 V5 impact (UI)

- Button, footswitch and MIDI PC all go through `0x73d0`, so V5's hook sees every channel change. **V5 needs nothing new here.**
- The `state[0x13]` mask has two side effects: it is persisted to EEPROM (§0.2c), and app CC 83 can rewrite it.
  - **Recommendation:** in `mask()`, only write `state[0x13]` when it differs.
  - Or treat a CC 83 write as advisory and re-assert the occupied mask after `mpp_bank_service`.
  - Consider restoring the stock mask (`0x7f`) when V5 is uninstalled.
- V5 does not drive the LED, so save confirmation (blink) happens only for stock saves. V5 saves could set `settings[0x6e] = 1` and `0x20018444 = 64000` to reuse the stock blink.

---

## 3. BLE / MIDI stack

### 3.1 Transport (HIGH)

**USB MIDI.**
- RX: `0xae96` → ring `0x20018640` (write `+0`, read `+4`, data `+0xc`, size 0x800). Parsed by `0xcd1c` (channel 0).
- TX: `0xcc10` → ring `0x20018e58`, sending 4-byte USB-MIDI packets (`CIN | status | d1 | d2`).

**BLE.** The BLE module is a separate chip on **LPUART1 (`0x4007c000`) at 31 250 baud**: `0xa198` sets baud `0x7a12`.
- RX: eDMA ch3, circular into `0x2001a000` (0x800 bytes). `0xa304` follows CITER (`0x40071076`) into ring `0x20014c80`, and `0xcd2c` parses it (channel 1).
- TX:
  - `0xcc44` → ring `0x20015498`;
  - `0xcd56` drains up to 256 bytes per pass into `0x20015c98` and starts eDMA ch2 → `LPUART1 DATA 0x4007c01c`;
  - TX only runs while `settings[0x0e] == 1`;
  - RX is discarded while the module is present (`settings[0x71]`) but not connected (`settings[0x0e] == 0`).

The MCU never sees BLE-MIDI GATT framing; the module converts it to raw MIDI bytes.

The two MIDI parsers (`0xcd1c`, `0xcd2c`, identical apart from the channel) handle these message types:
- `0xB0` CC → `0xcc78`;
- `0xC0` PC → `0xccce`;
- `F0 … F7` → SysEx router `0x151ac(frame, len, channel)`.

Note on sharing: both parsers use the single assembler buffer `0x20016e28`. They run sequentially in the main loop, so this is safe, but a SysEx split across loop passes on both transports at once would interleave.

### 3.2 BLE module control: `F0 4E 55 58` ("NUX") family (HIGH)

```c
// 0x142cc ble_cmd(cmd): blocking polled UART TX (STAT 0x4007c014 bit 23)
frame = {F0, 4E, 55, 58, cmd, 0x00, val, ..., F7};   // header built by 0x14290 at 0x20010308
cmd 9: val 0                      -> probe (sent every timer period until the module answers)
cmd 4: val strlen+1, "MIGHTY SPACE\0", F7   -> set advertised name (0x20000898)
cmd 0/5: val 1;  cmd 1/2/3: val = 0x200008ab/0x200008a9/0x200008ad (CRT 00/0a/00)
// 0xc928: if (!timer && !settings[0x71]) ble_cmd(9);
//         if (!settings[0x16] && settings[0x71]) { ble_cmd(4); settings[0x16]=1; }
//         if (settings[0x71] && settings[0x74]) { ble_cmd(0); settings[0x74]=0; }  // 8 s hold of button 0
// 0x14376 (router, F0 4E 55 58): reply cmd 9 -> copy <=0x18 bytes to 0x200008bc, settings[0x71]=1, 0x200008b4 = (len>8 ? 0xb : 0xa)
```

### 3.3 MIDI channel, PC and CC (HIGH)

- **Channel:** `state[0x15]` (`*0x2000688c + 0x15`); `0x10` = omni.
- **PC in** (`0xccce`): `settings[2] = prog & 0x7f`, then `0x73d0`, then the PC is echoed on the other transport.
- **PC out:** `0xee6e(slot, transport)`.
- **CC in** (`0xcc78`) only latches the value:
  - `flags[cc] |= 1` (USB) or `2` (BLE) in `0x20016ba8`;
  - the value goes to `0x20016c28` (USB) or `0x20016ca8` (BLE).
- **The CC apply step is `0xf216`**, which resolves the earlier "B.cc_to_parameter_apply" unknown. `0xcd56` calls it once per main-loop pass, right after both parsers.

```c
// 0x20009408: 64 x 24-byte descriptors {u8 id; u8 *cc_numbers; u8 *live; u8 *shadow_usb; u8 *shadow_ble; u8 count}, id 0xff = end
0xf1f8(): for each desc: for k<count: if (live[k] != shadow_usb[k]) mark tx_usb[cc]; if (live[k] != shadow_ble[k]) mark tx_ble[cc];
0xf216(): for each desc: r = 0xefa2(desc, count);      // returns bit0 = USB-changed, bit1 = BLE-changed
   0xefa2: for k: cc = cc_numbers[k];
       if (tx_usb[cc]) send CC(cc, live[k]) on USB;  if (tx_ble[cc]) send on BLE;     // echo device-side changes
       if (rx_usb[cc]) { live[k] = val_usb[cc]; shadow_usb[k] = live[k]; }          // APPLY incoming CC
       if (rx_ble[cc]) { live[k] = val_ble[cc]; shadow_ble[k] = live[k]; }
   post-hooks by id: 0x07 -> 0xf236 (node-7 type rule may clear preset[0x55]);  0x16 -> 0x1419c (drum pattern -> genre/index);
                     0x19 -> 0xeeb2 (single CC -> 0x2001991e looper remote);  0x1a -> aux_eq_select;  0x25 -> geq_select
```

Because the shadows are per transport, a CC from the app is applied to the live byte. The next `0xf1f8` pass sees `live != shadow` on the other transport and **echoes the change to USB**, so both transports stay in sync.

### 3.4 Complete CC map

The CC number array is `0x200182e8`, an identity map written by `0x714c`, so CC n is entry n.

| CC | Target | Meaning |
|---|---|---|
| 0–10 | preset[0x00..0x0A] | node enable/type bytes (bit 6 = bypass) |
| 11 | `0x20006aa5` | X0[5] |
| 12 | `0x20006aa3` | X0[3] |
| 13–16 | preset[0x0F..0x12] | node 1 parameters |
| 17–22 | preset[0x14..0x19] | node 2 parameters |
| **23–30** | **preset[0x1B..0x22]** | **amp parameters: V5 NAM controls (23–28) and the V5 marker (29–30)** |
| 31–42 | preset[0x24..0x2F] | EQ parameters |
| 43–46 | preset[0x31..0x34] | node 5 |
| 47–52 | preset[0x36..0x3B] | node 6 |
| 53–60 | preset[0x3D..0x44] | node 7 |
| 61–64 | preset[0x46..0x49] | node 8 |
| 65–70 | preset[0x4B..0x50] | node 9 (IR) |
| 71 | `0x20006aa6` | X0[6] |
| 72 | `0x20006aa2` | X0[2] |
| 73 | preset[0x54] | preset level |
| 76 | settings[0x12] | ? |
| 77 | U[6] | drum on/off |
| 78 | U[0x15] | drum pattern (→ `0x1419c`, 11 genre ranges in flash `0x25c99`) |
| 79 | U[3] | drum ? (default 50) |
| 80 | U[0xb] | drum level (default 50) |
| 81 | U[9] | looper remote (bits → `0x2001991e`) |
| 82 | settings[0x18] | aux-EQ bank |
| 83 | state[0x13] | **enabled-preset mask** |
| 84 | state[0x14] | ? |
| 85 | state[0] | ? |
| 86–89 | state[0x0F..0x12] | USB record/playback gain, USB mode, balance |
| 90, 91 | auxEQ[0xd], auxEQ[0xc] | aux-EQ enable/level |
| 92–103 | auxEQ[0..11] | aux 12-band EQ |
| 104–106 | U[0x16..0x18] | drum/looper levels |
| 107 | U[0x13] | looper ? |
| 108–110 | settings[0x76..0x78] | ? (reported by SysEx `0x15`) |
| 111 | settings[0x1b] | global-EQ bank |
| **112–123** | **GEQ[0..11]** (`0x20006a68`) | **global 12-band EQ: the two levels are 112 and 123** |

Abbreviations: `U` = `*0x20006890` (`0x20006a84`, drum/tempo/looper), `X0` = `*0x200068a0` (`0x20006aa0`), `X` = `*0x200068a4` (`0x20006ab4`, test/report).

### 3.5 SysEx (HIGH)

**Router `0x151ac`.** The predicates were disassembled with Capstone; the decompiler mangles the 4th-byte constants.

| Prefix | Handler | Purpose |
|---|---|---|
| `F0 43 58 70` | `0x14ec8` → command table | parameter/preset protocol; logged to ring `0x20017438` |
| `F0 43 58 20` | `0x10ee8` | device info: reply `F0 43 58 20` + 24 + 12 + … bytes from `0x20006b1c` |
| `F0 43 58 00` | inline | version: reply `F0 43 58 10` + 24 bytes (`+0x20`) + `+0x68` + 8 bytes (`+0`), 0x2d long |
| `F0 43 58 50` | `0x19354` | firmware-update capability query (sizes 0x36/0x24/0x1c/0x24, `00 01 03 07`, 0x200) |
| `F0 43 58 40` | `0x15124` | **calls `0x19304`, which erases the boot flag at `0x3003d000` (enter updater)**, then replies with the version |
| `F0 4E 55 58` | `0x14376` | BLE module replies (§3.2) |
| otherwise | `0x15238` | – |

**Command frame:** `F0 43 58 70 <id> <rw> <payload…> F7`.
- `rw == 1` selects handler B (write); anything else selects handler A (read).
- Replies have the form `F0 43 58 70 <id> <sub> …`:
  - sub 2 = data;
  - sub 3 = write acknowledged;
  - id `0x7f` / sub 2 = unsupported (stub `0x14457`).
- `0x1440e` sends fixed 15-byte replies; `0x143bc` sends variable-length ones (up to 0x107 bytes).
- **Cross-transport notify:** writes send `F0 43 58 70 7e 02 <id> 02 00… F7` (`0x14e88`) on the *other* transport.

The command table at flash `0x243f4` holds 9-byte entries `{id, A, B}`, terminated by 0x7f, and is copied to RAM at `0x20017e68 + id*9`.

| id | A (read) | B (write) | Function |
|---|---|---|---|
| 0x03 | `0x144e9`: preset[0x56], [0x57], [0x55] | `0x14471`: writes them (and copy 2) | preset bytes 0x55–0x57 |
| **0x04** | `0x14457` stub | `0x14457` stub | **flash word `0x24407` = A**. This is the disabled V5 NAM entry. |
| 0x09 / 0x1a | `0x148a7` / `0x14905` | `0x14863` / `0x148d9` | IR directory / data (see the address table) |
| **0x0b** | `0x145f3`: dump stored preset `msg[6]` from `0x2000a5c4`. USB: one frame (`0b 02 slot` + 128). BLE: **3 frames of ≤50 bytes, tagged `0x30 \| i`**. | `0x1466f`: **USB only** (`channel == 0`): live preset ← `msg[7..]` (128), then `preset_save(slot)`, `settings[0x6e] = 1` (blink), CC 127 echo. Replies `0b 03 slot`. | preset upload / download |
| 0x0c | `0x1457f`: dump the live preset (same chunking) | stub | current preset |
| 0x0d | `0x146cb`: preset[0x5a..0x62] | `0x146fb`: writes chain order; replies, then notifies `7e` | chain order |
| 0x10 | `0x147d5` | `0x14759` | IR |
| 0x14 | `0x14941`: state block `0x20006a40` (23 bytes) | `0x14961`: state[0] & 1, [0xf..0x12], [0x13], [0x14], [0x16] | global state |
| 0x15 | `0x149d9`: settings[2], [0x18], [0x76], [0x77], [0x78], [0x1b] | stub | status |
| 0x16 | stub | `0x14533`: `0x7700(msg[6])`, `0x789a(2, …)` | IR select / commit |
| 0x18 | `0x14a2b`: U[0xb], U[9], U[0x13], `0x20006420` | `0x14a79` | drum/looper |
| 0x19 | `0x14ab7`: U[6], U[0x15], U[3], U[0x16..0x17], U[7..8] | `0x14b1d` | drum + tempo |
| 0x1b | `0x14c51` | `0x14c8d`: aux-EQ bank `msg[6] < 4` (or live if ≥ 4), 14 bytes | aux EQ |
| 0x1c | `0x14cdd` | `0x14d15`: global-EQ bank, likewise | **global EQ** |
| 0x50–0x55 | `0x1951f` … | … | IR / user-data block transfer |
| 0x6f | `0x14b97` | `0x14bf1` | – |
| 0x70 | `0x10fc1`: 30-entry blob table `0x20009a10` (20 bytes per entry) | `0x1101b`: `msg[7] == 2` → `settings[0x80] = msg[6]` (**factory test mode**). `msg[7] == 1` → write the blob and latch test flags `X[0xc..0x10]`, `X[0x24]`, `X[0x39]` (factory reset), `X[0x3a]` (power-off). | factory test / diagnostics (MEDIUM for purpose) |
| 0x75 | `0x14e69` stub reply | `0x14d71`, by `msg[6]`: **0x30** = save the live preset to slot `msg[7]` (`0x740c`), blink, CC 127 echo. **0x32** = factory reset (mute → `0x74d2` → `0x71fc` → unmute). **0x44** = save aux-EQ bank `msg[7]` (`0x7488`). **0x45** = save global-EQ bank `msg[7]` (`0x74aa`). | system |

### 3.6 How the NUX app changes presets (HIGH for the mechanism, MEDIUM for the app's exact sequence)

| Action | Messages |
|---|---|
| Select a preset | Program Change n, or a preset-button press |
| Edit live | CCs per the §3.4 table (knobs and switches), `0d` for chain order, `03` for preset bytes 0x55–0x57, `1b`/`1c` for EQ banks, `14`/`18`/`19` for globals, drums and tempo |
| Read | `0c` (current preset), `0b <slot>` (stored preset, chunked over BLE) |
| Save | `75 01 30 <slot>`, which works over BLE. `0b 01 <slot> <128 bytes>` is accepted only over USB (the desktop editor). |
| Factory reset | `75 01 32` |

Every write is echoed to the other transport, as a CC or a `7e` notify.

### 3.7 V5 impact (BLE/MIDI)

1. **Protect the NAM bytes from stock CCs.** Choose one:
   - **a.** Move the marker out of CC range. Bytes 0x0B–0x0E, 0x13, 0x1A, 0x23 and 0x30 are not CC targets, but the stock dispatcher may read them as block headers, so the best candidates are the unknown tail bytes 0x74–0x7E.
   - **b.** Make `decode()` tolerant: keep the last valid controls when the marker is broken, rather than falling back to the defaults.
   - **c.** Intercept CC 23–30 in V5 by wrapping `0xefa2` / `0xf216` and rescaling 0..127 to V5's ranges. That would make the app's amp knobs genuine NAM controls, but the mapping must be clamped to `valid()`.
2. **Bridge app saves into V5.** Hook `0x740c` (two callers: `0x1468c` and `0x14da2`). When the slot is NAM-occupied, also update V5's flash `record+128`, the 128-byte effects block, except `p[27..35]` unless they are valid. Otherwise app edits silently revert.
3. **Do not install the V5 NAM transport on id 4** (`0x24407`) without preserving stub semantics for the NUX app. The app may probe ids; the stub replies `7f 02`.
4. **BLE has a ≤50-byte chunking convention** (tag `0x30 | i`). V5's NAM upload over BLE should either chunk the same way or accept that LPUART1 at 31 250 baud carries about 3.1 kB/s, so an 8 KB model takes about 3 s with no flow control. The UART RX ring is 0x800 bytes and `0xa304` drains it only once per 1 ms loop pass.

---

## 4. Cross-examination of V5

### 4.1 Global EQ `0x1692e`: RAM use and safety (HIGH)

```c
void geq_main(L, R, oL, oR) {                 // 0x1692e, stock call site 0x1175e only when settings[6]==0
  p = 0x20000828; p[0] = 1;                  // enable
  for (i < 12) p[1+i] = min((*0x20006894)[i], 99);   // live bank 0x20006a68
  eq_engine(L, oL, p, 3);  eq_engine(R, oR, p, 4);   // 0x16004
}
// 0x16004 state: slot0 0x200046c8, 1 0x20004acc, 2 0x20004ed0, 3 0x200052d4, 4 0x200056d8 (0x404 bytes each)
//   0x15e74 coeffs: level tables 0x1618c; taper 0x200061c4 / reversed 0x20006354-4p;
//   rebuilds the 3-pole net (0x198bc) if its 0x30-byte key changed, ELSE the first changed band (0x19fca) -> <=1 band/block
//   DSP: ramp(0.99) -> iir3 -> 8x biquad -> ramp(0.99) -> clamp -> wet/dry ramps(0.9984) -> sum, all through scratch 0x20036080/0x20036100/0x20036180
```

| Resource | Range | Other users | Safe for V5? |
|---|---|---|---|
| parameters | `0x20000828..35` | none | yes |
| state, slots 3/4 | `0x200052d4..0x20005adb` | only `0x1692e`; `0x161a0` starts at `0x20005adc` | yes; V5 `.bss` is in OCRAM `0x202e4020+` |
| taper | `0x200061c4..0x20006357` | aux EQ | read-only |
| scratch | `0x20036080..0x200361ff` (above SP-top `0x20036000`) | aux EQ `0x167d6`, `0x161a0`, other EQ slots | yes, if called from the audio IRQ like stock. Do not hold V5 data there across the call. |
| live bank | `0x20006a68` | CC 112–123, SysEx `1c`, `0x746c` | read-only for the EQ |

- The first call after boot rebuilds the 3-pole network, then one band per block, so the output is attenuated or zero for at most 9 blocks (about 1.5 ms). That is harmless at boot, and V5 should simply call it from the start.
- The DSP cost is unchanged from stock, and the stock callback already budgets for it.
- **Verdict:** V5 can call `0x1692f` exactly as recommended in `rea-audio-analysis.md` §6.1. The user's GEQ settings then start working (CC 112–123 from the app, SysEx `1c`, the bank selection). Today, in V5, they are dead.

### 4.2 Stock amp wrapper `0x5460`: should V5 add makeup? (HIGH for the facts, MEDIUM for the advice)

```c
if (!xfade_busy) 0x4ff4(...);                // param refresh from preset bytes 27..34 via map 0x2000a180+0x6a
if (amp_ready_0x20019916 != 2) return;       // V5 amp_init hook sets this
scale(0.2, in -> 0x20003920);                // 0x3e4ccccd
(*0x2000e618[model*0x20])(0x20003920, 0x20003940, arena 0x202e4000, 0x2031b000);
scale(*0x2000391c /* 8.0 */, 0x20003940);
model change: old/new crossfade 0x389c over 127 blocks, reload via 0x5780 when done
copy L->R;  if (preset[3] & 0x40) out = in;  // bypass
```

- ×0.2 and ×8 form a **fixed calibration frame for NUX's own model kernels**, with a net gain of ×1.6 (+4.08 dB) for a unity-gain kernel.
- NAM captures are trained against the interface's real input level. Applying ×0.2 at the input would underdrive high-gain captures by 14 dB and change the tone, so V5 should not copy it.
- What V5 is missing is the **output** makeup that stock amp models get by construction. Recommended order:
  1. normalise each model from its `.nam` loudness metadata to a measured stock-amp output target;
  2. otherwise apply a per-slot output default of about +4 dB, then adjust it after the bypass A/B measurement;
  3. keep the user's `p[32]` output control (±24 dB) on top.
- Stock bypass (`preset[3] & 0x40`) is a pure pass-through of the input to both outputs. V5 should match that when bypassed.

### 4.3 Settings struct `*0x20006884` → `0x200069b4`: every accessed byte

Sources: all decompiled functions plus the register-tracking census over the image. "A" marks the audio callback, which is covered in `rea-audio-analysis.md`.

| Off | Writers | Readers | Meaning | Conf. |
|---|---|---|---|---|
| 0x01 | – | `0xc718`, `0xa55e`, `0xa578` | preset button cycles the aux-EQ bank instead of the preset | MEDIUM |
| **0x02** | `0x7284` (header), `0xccce` (PC), `0xc718` (buttons), V5 | `0x73d0` path, `0x1457e`, `0x149d8`, `0x758c`, `0xcfba`, `0x119f0` | current preset slot | HIGH |
| 0x04 | `0xc5ec` | `0xcf26` | charge status A | MEDIUM |
| 0x05 | `0xc5ec` | A (gate), `0x5cde` | guitar input detect | MEDIUM |
| 0x06 | `0xc5ec` | A (route, GEQ gate) | headphone detect / route | HIGH |
| 0x07 | `0xc5ec` | A | main R mute | HIGH (effect) |
| 0x09 | `0xc5ec` (inverted) | A (gate), `0x5cde` | second input detect | MEDIUM |
| 0x0a | `0xc5ec` | `0xc718` | footswitch 1 present | MEDIUM |
| 0x0b | `0xc5ec` | `0xc718` | footswitch 2 present | MEDIUM |
| 0x0c | `0xc5ec` | – | input 11 | LOW |
| 0x0d | `0xc5ec` | `0xcf26` | charge status B | MEDIUM |
| **0x0e** | `0xc5ec` | `0xcd2c`, `0xcd56`, `0xcfba`, `0x5cde` | BLE connected (gates UART MIDI RX/TX) | MEDIUM-HIGH |
| 0x0f | `0xc5ec` | `0xcfba`, `0x5cde` | power/USB status | LOW |
| 0x10 | ? | `0x16718` aux gain | aux input related | LOW |
| 0x12 | CC 76 | ? | ? | LOW |
| 0x16 | `0xc928`, `0x59d4` (0) | `0xc928` | BLE name sent | HIGH |
| **0x17** | knob, `0x59d4` (50) | A | master volume | HIGH |
| 0x18 | header, `0xc718`, CC 82 | `0x7450`, `0x758c`, `0x149d8` | aux-EQ bank (0..3) | HIGH |
| **0x1b** | header, CC 111 | `0x746c`, `0x758c`, `0x14cdc`, `0x149d8` | global-EQ bank (0..3) | HIGH |
| 0x1f | `0x59d4` (1) | A | drum machine enable | HIGH |
| 0x20, 0x21 | `0xca96`, `0x59d4` | `0xca96`, `0xc718` | tempo shadow (hi/lo 7 bits); a change sends notify `7e`/`19` | HIGH |
| 0x23 | `0x5cde`, `0x59d4` (0) | `0x5cde` | auto-power-off trigger | HIGH |
| 0x25 | `0xc5ec` | – | input 5 | LOW |
| **0x26** | `0x14d70`, `0x7608` (factory reset), `0x59d4` | A (mute), `0xcfba` | global mute during reset | HIGH |
| 0x6c | battery code (writer outside this set) | `0xcf26` | battery level code (0x82..0x8f low) | MEDIUM |
| 0x6d | `0x5cde` | `0x5cde` | auto-off idle bitmask | HIGH |
| 0x6e | `0x1466e`, `0x14d70`, `0xd11e` | `0xcfba`, `0xd11e` | preset-saved blink | HIGH |
| 0x6f | `0x14d70`, `0xd16c` | `0xcfba`, `0xd16c` | EQ-saved blink | HIGH |
| **0x71** | `0x14376` (BLE reply), `0x59d4` (0) | `0xc928`, `0xcd2c`, `0xcfba` | BLE module present | HIGH |
| 0x72 | `0x59d4` (0) | – | – | LOW |
| 0x74 | `0xc4fa`, `0xc928` | `0xc928` | BLE reset request (button 0, 8 s) | MEDIUM |
| 0x76–0x78 | CC 108–110 | `0x149d8` | ? (reported in status) | LOW |
| **0x80** | `0x1101a` (SysEx `70`, `msg[7] == 2`) | A, `0xc718`, `0xc928`, `0xcd56`, `0xcfba`, `0x5cde` | factory test mode | MEDIUM |

The census found no accesses to 0x03, 0x08, 0x11, 0x13–0x15, 0x19–0x1a, 0x1c–0x1e, 0x22, 0x24 or 0x27–0x6b. Some of these are CC shadow storage for the 1-byte CC descriptors: 0x13/0x14 for settings[0x12], 0x19/0x1a for [0x18], 0x1c/0x1d for [0x1b], and so on.

V5 uses only `+2`, `+6`, `+7` and `+0x17`. **None of V5's writes collides with stock semantics.** The new items that matter to V5 are `+0x1b` (to make the GEQ bank meaningful) and `+0x26` (V5 should honour the global mute during factory reset, as stock does in the callback).

---

## 5. Address additions to `space-re-full-address-table.json`

These are new or corrected entries; the JSON itself has not been modified.

- Boot EEPROM load: **`0x7284`** (not `0x7280..0x73b4`). Header autosave: **`0x758c`**, called from `0x7608`. aux/GEQ select `0x7450` / `0x746c`; aux/GEQ save `0x7488` / `0x74aa`.
- EEPROM: read `0xf2d0`, write `0xf280`, write+verify `0xf2ea`, memcmp `0xf370`, I²C write `0x9eaa`, I²C read `0x9fb8`.
- CC apply: `0xf216`, `0xefa2`, `0xf1f8`, `0xf19c`; descriptors `0x20009408` (34 used); CC number map `0x200182e8`. **This resolves `B.cc_to_parameter_apply`.**
- Router families: `0x10ec8 = F0 43 58 20` (device info); `0x142aa = F0 4E 55 58` (BLE module). **This resolves `C.router_predicates`.** Also `0x15104 = F0 43 58 40` (enter updater) and `0x19334 = F0 43 58 50`.
- BLE module: LPUART1 at 31250 baud (`0xa198`), command TX `0x142cc`, reply handler `0x14376`, name `0x20000898`. `C.ble_module_identity` moves to MEDIUM-HIGH: it is a module speaking raw MIDI at DIN rate, with the NUX vendor control family.
- UI: main loop `0x5c30`, UI task `0xc928`, debounce `0xc360`, edges `0xc4fa`, switches `0xc5ec`, buttons `0xc718`, LEDs `0xcfba`, RGB `0x9622` / `0x9588` (LPSPI TDR `0x40114064`, eDMA ch1), colour table `0x20003520`, auto-off `0x5cde`.

## 6. Open items

- Pin-level meaning of the jack/charge/power inputs (§2.2). Confirm on hardware by toggling the jacks and watching `settings[4..0xf]`.
- The RGB byte order on the wire (GRB vs RGB).
- Preset tail bytes 0x74–0x7F and 0x0B–0x0D.
- The units of timer `0x2001843c` (auto-off delay).
- The exact sequence the NUX iOS/Android app sends. That needs a BLE capture; the protocol it *can* use is fully mapped above.
