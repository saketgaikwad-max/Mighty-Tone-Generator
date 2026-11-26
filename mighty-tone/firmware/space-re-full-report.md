# Space V3.0.4: full reverse-engineering address report

**Firmware analysed:** `research/firmware/space-firmware-pure.bin` (true stock Space V3.0.4, sha256 29f0fa18…).
**Reference:** Plug Pro V3.0.5 stock, `plugpro-firmware-pure.bin` (sha256 e971240a…).
**V5 source:** `firmware/v5/src`. The audit covers the 20 sources in `out/build-v5/build.json` and the linker script `usb_nam.ld`.
**Machine-readable table:** `firmware/space-re-full-address-table.json`. It has 66 verified entries, 0 needs-fix entries and 6 unknowns.

Confidence levels:

- **HIGH:** disassembled and checked on the Space binary.
- **MEDIUM:** pattern or structure match only.
- **LOW:** inference.

## Bottom line

- **No Space-incorrect (Plug Pro-translated) address is reachable in the V5 build.** Every stock code address, RAM address, struct offset and preset-byte index that V5 compiles in was traced to Space disassembly.
- **No changes were made to `v5/src`, and nothing was rebuilt or flashed.**
- The remaining risks are functional gaps and dead code, not wrong addresses. They are listed under "Prioritised remaining work" at the end.

## Group A: preset and bank system

All entries in this group are HIGH confidence.

| Item | Space address | Notes |
|---|---|---|
| preset_select | `0x73d0` | Checks `slot<7`. Copies from `0x2000a5c4+slot*128` to three live copies: `0x200068b4`, `0x20006934` and `0x20015d98`. Callers are the footswitch handler, MIDI Program Change, and the boot loader. V5 hooks it. |
| "Bank request" | none in stock | A preset change is always: write `[*0x20006884]+2 = slot`, then call `0x73d0`. The footswitch handler (`0xc7e8..0xc818`) walks the enabled mask at `*0x2000688c+0x13` and wraps after slot 6. MIDI Program Change (`0xccce`) does the same. The function the brief calls `mpp_bank_request` is V5's own code. |
| bank_service / amp_init | `0x568a` / `0x5672` | Already verified. Both are only wrappers around the amp-model arena loaders. |
| Stock preset save | `0x740c(slot)` | Copies `0x200068b4` to the RAM image, then writes **EEPROM** page `slot+7` (128 bytes) with read-back verification and retry (`0xf2ea`). Callers are SysEx command `0x0b` handler B and command `0x75`. |
| Preset storage | I²C EEPROM, address 0xA0 | Page 0 is a header plus signature; a bad signature triggers factory reset (`0x74d2`). Pages 4 and 6 hold globals. Pages 7–13 hold presets 0–6. The page read/write functions are `0xf280`, `0xf2d0` and `0xf2ea`. **Stock never stores presets in flash.** |
| RAM preset image | `0x2000a598` | 0x2c-byte header, then 7×0x80 presets at `0x2000a5c4`, then globals at +0x740 and above. |
| Defaults / globals / factory reset | `0x714c` / `0x71fc`, `0x722e` / `0x74d2` | Factory defaults are in flash at `0x259f8`; `0x78c2` copies the factory IRs. |
| Flash primitives | erase `0x98d4`, program `0x9964`, read `0x99b0`, multi-page program `0x99e0` | All drive FlexSPI1. V5 calls the first three, at the correct addresses. |
| V5 preset bank / globals / BANKCODE | `0x30384000–0x303a0000` / `0x303a4000–0x303a6000` / `0x303a6000` | A scan of every word in the payload finds **zero** stock references into `0x30384000–0x303a8000`. |
| User IR store | `0x30d30000–0x30dd2000` | 54 slots × 0x3000 bytes. Factory IRs are at `0x30c80000`. Does not overlap V5. |
| **Danger zone** | `0x3003d000–0x3003efff` | `0x19304` erases these sectors and writes the firmware-update flag at `0x3003df00`. It is reached through the SysEx router (predicate `0x19334`). V5 must never write here. |

## Group B: effects chain and active dispatch

All entries in this group are HIGH confidence.

- **active_dispatch, `0xda00`:** instruction-identical to Plug Pro `0xb23c`. It reads the chain order from preset bytes 0x59–0x63, the route bits from preset byte 0x58 (`&3`), and the callbacks from `0x20000520+12*type`. V5 hooks it.
- **Route manager, `0xd908`:** identical to Plug Pro `0xb144`.
- **Callback table, `0x20000520`:** amp is index 3 (`0x5461`) and EQ is index 4 (`0xe847`).
  - The node index equals the preset byte index.
  - The node records are at `0x200005c0/c4`, and the stage buffers are at `0x20010280/a0/c0`.
- **Bypass:** each node's bypass is bit 0x40 of `preset[node]`. The amp's bypass is checked at `0x55ae` (`preset[3]&0x40`).
- **Stock amp process, `0x5460`:** amp parameters are mapped from preset bytes 27–34. V5 hooks this function.
- **Parameter-write handlers:** parameters are written by the SysEx command-table handlers:
  - command `0x0d`, handler B (`0x146fb`), writes the chain order (preset+0x5a, 9 bytes);
  - command 3, handler B, writes preset bytes 0x55–0x57;
  - command `0x0c`, handler A, dumps the current preset.
- **MIDI CC:** `0xcc78` only stores incoming values in a table at `0x20016ba8`. The code that applies those values to parameters is still unknown (see below).
- **MIDI Program Change:** `0xccce` calls `0x73d0`, so it goes through V5's hook.
- **Amp-model arena, `0x202e4000–0x2031b000`:** V5's STATE and BANKCODE RAM sit inside the stock amp-model working area.
  - Every stock function that writes the arena (`0x51e8`, `0x5220`, `0x52c0` and `0x5780`) is reachable only from `0x5460`, `0x5672`, `0x568a` or `0x55ce`. All of those are hooked by V5. No pointer to them exists in the image, and V5 never calls them.
  - The reuse is therefore safe and deliberate: the linker script `reclaimed_v1.ld` names this region `RETIRED_AMP_STATE`.
  - The MPU configuration at `0x83d0` makes `0x20300000` and above executable and write-back cacheable. V5 cleans and invalidates the caches after copying BANKCODE there.

## Group C: BLE/MIDI protocol

```
USB-MIDI 0xae96 ──► ring 0x20018640 ─┐
LPUART1 eDMA ch3 0x2001a000 ─► 0xa304 ─► ring 0x20014c80 ─┤
                                          poll 0xcd56 ─► parser 0xcdaa (SysEx buf 0x20016e28+1, len +0x204)
                                          ├─ CC 0xB0 ─► 0xcc78 (latch 0x20016ba8)
                                          ├─ PC 0xC0 ─► 0xccce ─► 0x73d0
                                          └─ F7 ─► router 0x151ac(frame,len,ch)
router: F0 43 58 70 ─► cmd dispatcher 0x15004 ─► RAM table 0x20017e68 (from flash 0x243f4)
        0x10ec8 ─► 0x10ee8 | F0 43 58 00 ─► version 0x1502c | 0x19334 ─► 0x19354 (FW update)
        F0 43 58 40 ─► 0x15124 | 0x142aa ─► 0x14376 | else ─► 0x15238
```

All HIGH except the BLE row:

| Item | Address |
|---|---|
| SysEx receive / assembly | `0xcdaa`. `p[n]==0xF7` holds, which matches V5's checks. |
| Command table | Flash `0x243f4` holds 9-byte records `{id, handler A, handler B}`. They are copied at boot into RAM at `0x20017e68`. Handler B is used when `msg[5]==1`. Unused slots point to the stub `0x14457`, which replies with an error. Space adds a command `0x1c` that Plug Pro lacks. |
| Preset dump | Command `0x0b` handler A (`0x145f3`, stored presets) and command `0x0c` handler A (`0x1457f`, current preset). |
| Preset restore | Command `0x0b` handler B (`0x1466f`): writes the live preset, then saves through `0x740c`. |
| NAM transfer entry | Flash word **`0x24407`**, which is command 4's handler-A slot (stock value `0x14457`). This is the Space equivalent of Plug Pro's `0x21243`. **V5 has this hook disabled**, and the builder asserts the stock bytes are present. |
| Version response | `0x1502c`. V5 has this hook disabled too. |
| Send / reply builder | `0x15238` (USB channel 0 / UART channel 1) and `0x1440e`. V5 calls `0x15239` and `0x1440f`, which are correct. |
| BLE MIDI characteristic write | Not handled on the MCU. The BLE module forwards raw MIDI bytes over LPUART1 (TX `0xa2ea`). **MEDIUM**: the UART path is verified, but that the UART peer is the BLE module is inferred. |

## Group D: runtime state

The pointer block at `0x2000687c` holds pointers to the three structures used here:

| Word | Points to |
|---|---|
| `+0` | Active preset (`0x200068b4`) |
| `+8` | Settings struct. The pointer is the word at `0x20006884`. |
| `+0x10` | State struct. The pointer is the word at `0x2000688c`. |

- **Preset record:** byte-for-byte identical in layout to Plug Pro. Every preset byte V5 uses is correct: `p[1..9]`, `p[27..35]`, `p[36]`, `p[37]`, `p[84]`, `p[89..99]`.
- **Settings struct (Space layout differs from Plug Pro).** V5 uses only four bytes, and all four were verified on Space:

  | Byte | Meaning | Stock reference |
  |---|---|---|
  | `+2` | Current slot | `0x722e` / `0xccce` |
  | `+6` | Route; value 1 means headphone | `0x1177c` |
  | `+7` | Main-right mute | `0x1182e` |
  | `+0x17` | Master knob, 0–99 | `0x117a4` |

  Field map from Plug Pro to Space:

  | Plug Pro offset | Space offset |
  |---|---|
  | +2 | +2 |
  | +0x0d | +0x0e |
  | +0x17 | +0x18 |
  | +0x21 | +0x26 |
  | +0x4f | +0x6e |
  | +0x50 | +0x6f |
  | +0x51 | +0x71 |
  | +0x55 | +0x75 |
  | +0x56..+0x58 | +0x76..+0x78 |
  | +0x5f | +0x80 |

  Trap for future work: Plug Pro's +0x17 is a 0–3 cycle counter, which sits at **+0x18** on Space. Space's +0x17 is the master knob. V5 already uses Space's +0x17 correctly.
- **State struct:** `+0x13` is the enabled-preset mask (V5's `mask()` is correct), and `+0x15` is the MIDI channel (0x10 means omni). Bytes `+0x0f..0x12` are used by the USB gain path.

## Group E: hard-coded addresses in V5 source

Every compiled hex literal was classified. All are HIGH confidence.

| Category | Values | Status |
|---|---|---|
| Stock code | `0x377f 0x6f99 0x9763 0x9771 0x98d5 0x9965 0x99b1 0x9e6d 0xac4d 0xad61 0xd909 0xe847 0x11139 0x111c1 0x118c9 0x11939 0x11b61 0x1440f 0x15239 0x158ad` | Space-correct |
| Stock RAM | `0x20000274/27e/2a8/2b2 0x20000520 0x200005c0/c4 0x20003ba0 0x200043c4 0x2000687c/84/8c 0x200068b4 0x20006934 0x2000a5c4 0x2000aec8(+0x44/48/4c/78/238) 0x2000af38/3c 0x2000c81c 0x20010280/a0/c0 0x20013df0 0x20014928 0x2001492c 0x20015d98 0x20019658 0x20019758 0x2001a800/880/900/980` | Space-correct |
| Flash / data | `0x248c0` (stock); `0x30384000 0x30385ffc 0x303a0000 0x303a4000 0x303a6000` (V5-owned) | Space-correct |
| MMIO | GPT1 `0x400ec000/04/0c/10`, DWT `0xe0001000/04`, ICSR `0xe000ed04`, cache maintenance `0xe000ef50/ef68` | Correct |
| Constants | `0x129d8 0x14714 0x147d4 0x14830 0x14834` (A2Lite object offsets), `0x74f`, `0x186a0`, `0x1d5b`, `0x1fff`, `0x3fff`, magic words, float bit patterns | Not addresses |

Two items that were previously doubtful are now settled:

- **GPT1 timing guard:** stock `0x96fa`/`0x9732` program exactly CR=0x46, PR=23, OCR1=100000 and IR=1. `0x9770` stores CNT in `0x2001492c`. `0x20014928` is the clock frequency word, 24 MHz.
- **`0x158ad`:** this is the per-block housekeeping tick, the same role as Plug Pro's `0x11448`. It uses the same 48000 and 480000 constants and sits in the same position in the callback. Plug Pro's version also drives an LED. The earlier low body-similarity score came from that LED code.

## Prioritised remaining work

None of these items is an address fix.

1. **NAM upload over SysEx is unreachable (functional gap, high priority).**
   - The cmd_dispatch hook is disabled. To enable it, point flash word `0x24407` (command 4, handler A) at `mpp_probe_query`, and update the builder assert at `space_image_builder_v5.py:218`.
   - The patch takes effect because boot (`0xf222`, then `0x14fce`/`0x14e9a`) copies the table into RAM at `0x20017e68`.
   - Do **not** touch the router's firmware-update path (`0x19334`/`0x19354`, sectors `0x3003d000–0x3003efff`).
2. **The version-response hook (`0x1502c`) is also disabled.** If the app requires the V5 identity in that response, re-enable it together with item 1.
3. **Stock global EQ and crossfader are not run.**
   - V5's callback replacement calls the input chain, `0x6f99` and the dispatcher, but not every stage the stock callback runs after `0x11988`.
   - This is a behaviour difference, not an address error. Confirm it on hardware.
4. **The tuner reads TDM slot 3 only** (the low-gain ADC). Possibly intentional; worth confirming the tuner's input level on Space's dual-ADC front end.
5. **Dead code and comments:** `mpp_fast_dispatch` (0xda3d/0xda3f, patch site 0xda32) is never installed. Delete it, or keep it documented as dead.
6. **Unknowns that don't affect V5:**
   - the code that applies stored MIDI CC values to parameters;
   - the SysEx families behind `0x10ec8` and `0x142aa`;
   - the BLE module's identity (needs hardware confirmation);
   - the content table at `0x30190000` (likely drum patterns);
   - the unlabelled settings and state bytes.
7. **Hardware confirmation still pending** for the items VERIFICATION-V5 marks as such: BANKCODE boot on the device, and the EEPROM and flash bank behaviour.

## Evidence tooling

The tools are in `firmware/v5/space_re/`:

| Tool | Purpose |
|---|---|
| `tdis_sp.py` | Disassembly with literal-pool values resolved |
| `field_xref.py` | Struct-field votes at code sites matched between Plug Pro and Space |
| `indexed_census.py` | Finds parameter-block base offsets in indexed accesses |
| `xref_brute.py` | Finds every BL/B.W/Bcc.W reference to an address |

They build on `verify_relocs.py`, which provides the loaders and the matched-site alignment. The data underlying the struct-field votes is in `preset_ptr0.txt`, `settings_p8.txt` and `state_p16.txt`.
