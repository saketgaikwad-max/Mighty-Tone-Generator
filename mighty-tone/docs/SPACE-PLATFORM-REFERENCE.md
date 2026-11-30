# Space Platform Reference — NUX Mighty Space (NGA-30W) + SPCNAM01 V5

Status: authoritative. It replaces the partial specs in `MIGHTIER-APP-ANALYSIS.md`, `FEASIBILITY-ANALYSIS.md`, `PROJECT-PLAN.md` §1.7/§4.3, `TONE3000-API.md` §slot, `firmware/rea-global-analysis.md`, `firmware/rea-audio-analysis.md`, `firmware/v5-pp-audit.md` and the protocol comments in `app/lib/core/protocol/*.dart`. If one of those disagrees with this file, this file wins. Fix the code, not this document.

Target: stock firmware V3.0.4, plus SPCNAM01 V5 **r24** (binary `firmware/NGA30W_SPCNAM01_v5_seeded_r24.bin`, sha256 `d47237fc1c18d2013ea5e42f3f3c986bd26d557825989b506cc958fda3a1eb2a`; seeded with r25-calibrated volume levels; source `firmware/v5/src/`). Flash this file, not r23 or earlier.

**Acoustic build (Session 12 — NOT YET FLASHED):** `firmware/v5/out/r24-build/NGA30W_SPCNAM01_v5_seeded_r24_acoustic.bin`, sha256 `c5f8fa6ab9391dd41f5e310f34540da201edca44fe8bb0bc6df258331996b363`; slots 4 and 5 replaced with acoustic piezo-to-mic NAM captures (slot 4 = Hotone OMNI AC, slot 5 = Harley Benton CLP5 Parlor); slots 0–3 and 6 byte-identical to the electric r24. Flash only after volume calibration with `probe_r5_levels.py` (level/out at slots 4+5 are uncalibrated placeholders in this build).

## 0. Conventions

| Item | Meaning |
|---|---|
| **C** column | Confidence. **H** = firmware RE and the Mightier/NUX-app analysis agree, or the firmware source/disassembly was verified by emulation. **M** = one source only, or inferred. **L** = guess, or the sources conflict and nothing resolves it. |
| `p[n]` | Byte *n* (decimal) of the 128-byte live preset. `p[0x54]` is hex. |
| Addresses | Stock payload offsets (ITCM base 0). Odd values are Thumb entry points. `0x30xxxxxx` is the XIP flash alias, `0x20xxxxxx` is RAM. |
| `live` | `*(uint8_t**)0x2000687c`, the active preset. Mirrors are at `0x200068b4`, `0x20006934` and `0x20015d98`. |
| `settings` | `*(uint8_t**)0x20006884` (= `0x200069b4`). |
| `state` | `*(uint8_t**)0x2000688c` (pointer block +0x10). |
| "stock" / "V5" | Behaviour of the unmodified V3.0.4 firmware, versus behaviour once SPCNAM01 r6 is flashed. |
| Source precedence | Preset layout: **firmware RE wins**. BLE framing and the app-level handshake: **Mightier analysis wins**. V5 behaviour: **V5 source (`firmware/v5/src/target/link/*.cpp`) wins** over every doc. |

### 0.1 Resolved conflicts (read first)

| Topic | Source A | Source B | Resolution | C |
|---|---|---|---|---|
| Preset size | Mightier: 125 bytes | FW RE: 128-byte EEPROM page / record | **128.** Mightier's 125 is the meaningful prefix. Bytes 125–127 exist and must round-trip. | H |
| Bytes 11, 14, 19, 26, 35, 48, 53, 60, 69, 74, 81 | Mightier: per-block "Count" bytes | FW RE: block header / constant bytes, never CC-addressable | Same bytes, two names. Preserve them as read. In V5 (r9+) **p[127] is used** as the USB record level (§2.4); p[35] is now just a count byte (preserve). | H |
| Preset level byte | `app/.../preset.dart` `_masterVolumeOffset = 100` | FW RE + Mightier: `MASTER` = p[84] = 0x54, CC 73 | **p[84].** Offset 100 is the first character of the name. The app code is wrong. | H |
| Name | Mightier: 100–115 | FW RE: 0x64–0x73 | Same location: p[100..115], 16 bytes, NUL padded. | H |
| Chain order | Mightier: LINK1–11 = 89–99 | FW RE: 0x59–0x63; SysEx 0x0d writes 0x5A–0x62 only | Same. Only the 9 middle bytes are writable over SysEx. | H |
| SysEx 0x0d payload | `midi_protocol.dart` `[len, ...order]` | FW: handler `0x146fb` copies msg[7..15] | Agree when `len == 9` (msg[6] = len). Sending 11 entries shifts the order. **Always send exactly 9.** | H |
| Mightier "SPK EQ 1–11" (CC 113–123), Mightier "Vol" CC 112 | — | FW: global EQ, 12 bytes: level A, RC pot, 8 biquads, RC pot, level B | Same 12 CCs. Mightier's "31 Hz" and "16 kHz" bands are the two RC-network pots. CC 123 is level B. | M |
| CC 79 / CC 80 | Mightier: 79 drum level, 80 loop level | FW RE labelled 80 as "drum level" | FW SysEx 0x18 returns U[0xb] as loop level, so **Mightier is right**: 79 = drum level (U[3]), 80 = loop level (U[0xb]). | H |
| CC 90 / 91 | Mightier: aux mute / aux phase invert | FW RE: auxEQ[0xd] / auxEQ[0xc] "enable/level?" | The storage is FW; the semantics are Mightier's. | M |
| EFX / MOD / DLY type counts | Mightier: 14 / 14 / 6 | V5 `valid_effects`: max 13 / 13 / 5 | Stock accepts the Mightier set. **V5 refuses to save** EFX 14 (Touch Wah), MOD 14 (Mono Octave) and DLY 6 (Phi Delay). Whether the Space DSP implements them needs a BLE capture (§8). | L |
| NAM upload time over BLE | FEASIBILITY: ~55 s | FW RE: UART at 31,250 baud ≈ 3.1 kB/s | Raw ≈ 330 B × 35 frames / 3.1 kB/s ≈ **3.7 s + 35 round trips**. The 55 s figure assumed 20-byte MTU writes with response. Expect 5–15 s. | M |
| Seeded "stage 4" | `VERIFICATION-V5.md` §12 calls it "cab/IR" | FW: node 4 = EQ (callback 4 = `0xe847`, parameters at p[36]) | **Node 4 is the EQ.** `seed_v5_bank.py` wrote a non-Space layout (§4.2). | H |
| NAM tone "level" | Mightier/app: p[31] "Level", neutral 50 (`NamToneParams`) | V5 `nam_controls.cpp`: p[31] = **dry/wet mix %**, neutral 100 | **Mix, default 100.** At 50 the signal is half dry DI. | H |
| `slot = 127` means "active" in NG/NF | Earlier docs | V5: 127 becomes 255, and the write requires `slot == active` | **Send the real active slot** (from NP page 25). 127 only works for reads. | H |
| App N-protocol framing | `nam_protocol.dart`: `F0 43 58 70 'N' dir 'L' …` | V5: `F0 43 58 70 04 02 'N' <letter> 01 …` plus pack7 | **V5 is right.** Rewrite `nam_protocol.dart` (§1.6). `NO` (looper) does not exist. | H |
| Firmware detection | PROJECT-PLAN: "SPCNAM01 identity" | **r24+**: version hook (`0x1502c`) restored to stock — returns the original build date `20241014` at bytes [4..11] (NUX app parses this as a date; `SPCNAM01` caused degraded mode + acoustic-guitar silence). NP page 1 bit 1 cleared (`0x7FD`). **r23**: version hook injected `SPCNAM01`; NP page 1 = `0x7FF`. **r6–r22**: hook was disabled, reply was stock identity. | Primary V5 test is `NP 00` → `0x4E4C4B31` (§1.3). Use NP 1 for feature capability checks. Bit 1 = 0 means version reply is stock. | H |

---

## 1. BLE / MIDI protocol

### 1.1 GATT

| Item | Value | C |
|---|---|---|
| Advertised names | `MIGHTY SPACE` (set by the MCU via BLE-module cmd 4, string at `0x20000898`) and legacy `NUX NGA-30W` | H |
| Service | `03B80E5A-EDE8-4B33-A751-6CE34EC4C700` (standard BLE-MIDI) | H |
| Characteristic | `7772E5DB-3868-4112-A1A9-F2669D106BF3` (read / write-without-response / notify) | H |
| CCCD | `00002902-0000-1000-8000-00805F9B34FB`. Write `01 00` to enable notifications. | H |
| Write type | Write **without** response. Mightier uses with-response only for SysEx 0x0d on Android, after a 100 ms pause. | H |
| MTU | Unknown. Mightier assumes 23 (20-byte payload). Request 247 or more and fall back to 20. | L |
| Physical path | Phone ⇄ separate BLE-module chip ⇄ LPUART1 `0x4007c000` at **31,250 baud** ⇄ MCU. The MCU sees raw MIDI bytes; BLE-MIDI headers never reach it. | H |
| MCU channel id | USB MIDI = 0, BLE/UART = 1. Replies go back on the channel they arrived on. | H |
| TX gating | The MCU transmits on UART only while `settings[0x0e]` (BLE connected) is 1. | H |
| Module control (MCU ⇄ module only) | `F0 4E 55 58 <cmd> 00 <val…> F7`, sent by `0x142cc`, replies parsed by `0x14376`. cmd 9 = probe (sets `settings[0x71]`), cmd 4 = name, cmd 0 = reset/pairing (button 0 held 8 s sets `settings[0x74]`), cmd 1/2/3/5 = values. | M |

### 1.2 BLE-MIDI framing (app side)

```c
// TX (app -> amp). Timestamp 0 is accepted (Mightier always sends 0x80 0x80).
// CC:      80 80 B0 cc vv                    channel 1 (0xB0); amp channel state[0x15], 0x10 = omni
// PC:      80 80 C0 pp
// SysEx:   80 80 F0 <body...> 80 F7          timestamp byte (0x80) before F7
// SysEx > MTU-3: continuation packets = [header 0x80] + raw body bytes (no timestamp);
//                the final packet carries "80 F7".  (Multi-packet acceptance by the module: UNKNOWN, §8)
// RX (amp -> app): parse per BLE-MIDI 1.0. Header byte (bit7=1), then
//   repeated { [timestamp byte bit7=1] status|running-status data... }.
//   A notification may contain several CCs (running status) — Mightier only reads data[2..4]; do NOT copy that.
//   Reassemble SysEx across notifications until F7.
```

| Rule | Value | C |
|---|---|---|
| Write pacing | ≤ 1 write in flight. Android: ≥ 10 ms gap between writes (Mightier). UART drain is about 3.1 kB/s, so keep ≤ ~300 B/100 ms. | H |
| CC coalescing | Drop queued CCs with the same number before sending (Mightier `sendData`). | H |
| RX ring | MCU BLE ring `0x20014c80`, 0x800 bytes (eDMA ch3 → `0x2001a000`), drained once per 1 ms main-loop pass. Shared SysEx assembler `0x20016e28`, about 0x200 bytes. Max V5 frame: 330 bytes. | H |
| Max reply without paging | V5 pages any BLE reply over 64 bytes through `NR` (§1.6.9). Stock replies are ≤ 58 bytes (preset dumps are split in 3). | H |

### 1.3 Connection and Space detection handshake

| Step | App sends | Amp replies | Notes | C |
|---|---|---|---|---|
| 0 | Scan: service UUID filter **plus** name prefix `MIGHTY` / `NUX NGA` | Advertisement | Name-only whitelists fail silently on new hardware revisions. Android allows 5 scans per 30 s, so back off. | H |
| 1 | Connect (autoConnect=false, 5 s timeout), discover, enable CCCD | — | | H |
| 2 | Wait **1 s**, then version query `80 80 F0 43 58 00 80 F7` | `F0 43 58 10 <40 bytes> F7` (45 B, `0x1502c`): **r24+** bytes [4..11] = `20241014` (stock build date); [36..43] = product string `M.SPACE`. **r23**: bytes [4..11] = `SPCNAM01` (caused NUX app degraded mode — fixed in r24). **r6–r22**: bytes [4..11] = `20241014` (build date). | Optional correlation only — **do NOT gate connection on this.** The NUX app reads bytes [4..11] as a build date; non-date strings cause degraded mode. | M |
| 3 | V5 probe `80 80 F0 43 58 70 04 02 4E 50 00 80 F7` (NP page 0) | V5: `F0 43 58 70 04 02 01 00 00 31 16 31 72 04 F7` → value 0x4E4C4B31 `NLK1`. Stock: unsupported (`7f 02`, stub `0x14457`) or no reply | Wait 500 ms. **This is the only reliable V5 test.** | H |
| 3b (r23+) | NP page 1 | Feature bitmask (uint32): bit 0 = base protocol, bit 1 = version hook (0 = stock date, 1 = custom identity), bit 2 = clip meter, bit 3 = Plan A DSP, bit 4 = NAM controls, bit 5 = FX-A/B, bit 6 = preset bank, bit 7 = tuner, bit 8 = cut EQ, bit 9 = global buffer, bit 10 = chain reorder. **r24+ returns `0x7FD`** (bit 1 cleared — version hook removed). r23 returned `0x7FF` (all 11 bits set). r6–r22 return 1 (bit 0 only). | Read after step 3. Gate Stage 1+ features on the relevant bit. | H |
| 4 (V5) | NP pages 2, 5, 9, 23, 24, 25 | ready, model_crc, running, listen, buffer, bank page | §1.6.8 | H |
| 5 | Preset dump `F0 43 58 70 0B 02 <slot> F7` for slots 0..6, sequentially | 3 frames per slot: `F0 43 58 70 0B 02 <slot> <0x30\|i> <≤50 B> F7` | Stock = EEPROM copy. On **V5 these are not the active presets.** Use NS op1 (§1.6.5). | H |
| 6 | Current preset `F0 43 58 70 0C 02 F7` | 3 frames `… 0C 02 <slot> <0x30\|i> …`; done when tag == 0x32 | Gives the live 128 bytes and the current slot. Valid on V5. | H |
| 7 | IR names `F0 43 58 70 09 02 <34..53> F7` (20 requests) | `… 09 02 <idx> … name …` (3-byte → 2-char packing; see Mightier `_handleIRName`) | User IR slots 35–54 | M |
| 8 | System settings `… 14 02 F7` | 23-byte state block `0x20006a40`: [1] mic mute, [16] rec, [17] play, [18] route, [19] dry/wet, [20] preset-enable mask, [21] mic vol | | H |
| 9 | Drum `… 19 02 F7` | `19 02 en type vol B M T tempoH tempoL` | | H |
| 10 | Current state `… 15 02 F7` | `15 02 slot auxBank nrEn nrSens nrDecay geqBank` | | H |

**V5 model status from the probe**

| Field | Meaning | C |
|---|---|---|
| `ready` | NAM link initialised | H |
| `running` | Model loaded and running | H |
| `faults` | Fault counter | H |
| `listen` bit0 | Audible | H |

Show the "firmware status" banner from these fields.

### 1.4 Reconnection

| Behaviour | Spec | C |
|---|---|---|
| Amp state across disconnect | V5 RAM state survives: model, listen flag, live preset and FX. Nothing is reset when BLE drops. | H |
| Stock UI events while disconnected | Button preset changes still happen. UART TX is suppressed (`settings[0x0e]=0`), so the app **must re-sync** from the amp on reconnect. | H |
| App policy | Auto-reconnect to the last device id. Exponential backoff 1, 2, 4 … 30 s. Respect the Android scan quota. Re-run steps 2–10. **The amp is the source of truth; never push cached app state after reconnecting.** | M |
| Mightier behaviour to avoid | After a channel change Mightier may call `sendFullPresetSettings`. On V5 that overwrites the recalled preset; CC 29/30 corrupt p[33]/p[34] (inert stock bytes since r9, but must be preserved for round-trip). | H |
| BLE pairing reset | Hold button 0 for 8 s. The module resets/unpairs. | M |

### 1.5 Program Change

| Direction | Behaviour | Address | C |
|---|---|---|---|
| App → amp | `C0 pp`, pp = 0..6. `settings[2] = pp & 0x7f`, then `preset_select 0x73d0` (guard `< 7`), then echo to the other transport. | `0xccce` | H |
| V5 | `0x73d0` is hooked to `mpp_preset_select` (`0x2023d`) → `mpp_bank_request(slot)`. Recall is **deferred** to `mpp_bank_service` (hook at `0x568a`, main loop). A PC to the slot already playing is ignored. | — | H |
| V5 recall | Copies record bytes 128..255 to all live copies, sets `settings[2]`, restores FX A/B and the global buffer, then resumes listening with its previous state. | `preset_runtime.cpp recall()` | H |
| V5 empty slot | `mpp_bank_clear()` sets running=0, so **the output is silent**. | | H |
| Amp → app | The preset button cycles through the slots enabled in `state[0x13]` and sends `C0 pp` on USB and BLE (`0xee6e`). | `0xc718` | H |
| App on receiving a PC | Update the UI slot, then re-read: `0C` (live preset); on V5 also NP 25, NG read and NF read. | — | M |

### 1.6 SysEx

#### 1.6.1 Router (`0x151ac`)

| Prefix | Handler | Purpose | C |
|---|---|---|---|
| `F0 43 58 70` | `0x14ec8` / `0x15004` | Command table (below) | H |
| `F0 43 58 00 F7` | `0x1502c` | Version query → `F0 43 58 10 …` | H |
| `F0 43 58 20` | `0x10ee8` | Device info | M |
| `F0 43 58 50` | `0x19354` | FW-update query | M |
| `F0 43 58 40` | `0x15124` → `0x19304` | **Erases boot flag `0x3003d000` and enters the updater. NEVER SEND.** | H |
| `F0 4E 55 58` | `0x14376` | BLE-module control | H |
| other | `0x15238` | Generic / ignore | M |

#### 1.6.2 Command frame

```c
// F0 43 58 70 <id> <rw> <payload...> F7
// rw == 1  -> handler B (write/set)        anything else (0 get, 2 req) -> handler A (read)
// replies:  F0 43 58 70 <id> 02 ...        data
//           F0 43 58 70 <id> 03 ...        write ack
//           F0 43 58 70 7F 02 ...          unsupported (stub 0x14457)
// notify:   F0 43 58 70 7E 02 <id> 02 00.. F7   (0x14e88) — "re-read <id>", sent to the other transport
// table:    flash 0x243f4 (packed 9-byte records, 0x7f terminator) -> RAM 0x20017e68 + id*9
```

#### 1.6.3 Stock command table (Mightier names in brackets)

| id | Name | Dir / payload | Handler A (read) | Handler B (write) | V5 override | C |
|---|---|---|---|---|---|---|
| 0x03 | [bpm] preset fields | B: 3 bytes → p[0x55..0x57] (delay-time flag, BPM H/L) | `0x144e9` | `0x14471` | — | M |
| 0x04 | (unused) | — | stub | stub | **A → `mpp_probe_query`** (flash word `0x24407` = `0x2030f105`): the whole N family | H |
| 0x06 | [swapPreset] | ? | ? | ? | — | L |
| 0x09 | [irName/CRCNAME] IR directory | A: `<idx>`; reply holds the name | `0x148a7` | `0x14863` | — | M |
| 0x0B | [preset] stored preset | A: `<slot>` → USB: 1 frame `0B 02 slot +128`; BLE: 3 frames ≤ 50 B tagged `0x30\|i`. B (USB only): msg[7..134] → live, save, blink, CC 127 echo, reply `0B 03 slot` | `0x145f3` | `0x1466f` | B **clears the NAM marker**; do not use on V5 | H |
| 0x0C | [currentPreset] live preset | A → 3 frames, as 0x0B | `0x1457f` | stub | — | H |
| 0x0D | [moduleLink] chain order | A → `0D 02 09 <p[90..98]>`. B: `0D 01 09 <9 ids>` → p[0x5A..0x62], then notify 7E | `0x146cb` | `0x146fb` | V5 recompiles the chain on the next block | H |
| 0x0F | [midiCC] | ? | ? | ? | — | L |
| 0x10 | [cabData] IR data | IR block | `0x147d5` | `0x14759` | — | M |
| 0x12 | [presetName] | ? (name is p[100..115]) | ? | ? | — | L |
| 0x14 | [systemSet] state block | A → 23 B `0x20006a40`; B writes it | `0x14941` | `0x14961` | — | H |
| 0x15 | [currentState] | A → slot, aux bank, NR en/sens/decay, GEQ bank | `0x149d9` | stub | — | H |
| 0x16 | IR select/commit | B | stub | `0x14533` | — | M |
| 0x18 | [loop] | A → level U[0xb], state U[9], AR/NR U[0x13] | `0x14a2b` | `0x14a79` | Looper audio not processed in V5 (§3.6) | H |
| 0x19 | [drum] | `en type vol B M T tempoH tempoL` | `0x14ab7` | `0x14b1d` | Drum audio not processed in V5 | H |
| 0x1A | IR directory 2 | | `0x14905` | `0x148d9` | — | M |
| 0x1B | [btSet] aux EQ bank | A: `<bank>` → 14 B. B: `<bank 0..3 or ≥4 = live> <14 B>` | `0x14c51` | `0x14c8d` | Aux EQ not processed in V5 | H |
| 0x1C | [spkSet] **global (speaker) EQ** | A: `1C 00 <bank>` → `1C 02 <bank> <14 B>`. B: `1C 01 <bank> <14 B>` | `0x14cdd` | `0x14d15` | Restored in r6, main route only | H |
| 0x50–0x55 | IR / user-data block transfer | | | | — | M |
| 0x6F | [tunerSettings] | B: `en mode ref mute 0 0 0` | `0x14b97` | `0x14bf1` | Stock tuner DSP not called in V5 | M |
| 0x70 | Factory/test | B: msg[7]=2 → `settings[0x80]` test mode; msg[7]=1 → blob/flags (X[0x39] factory reset, X[0x3a] power off) | `0x10fc1` | `0x1101b` | **NEVER SEND** | H |
| 0x75 | [specCmd] system commands | B: `0x30 <slot>` save live → EEPROM slot; `0x32` factory reset; `0x44 <bank>` save aux EQ; `0x45 <bank>` save GEQ | stub | `0x14d71` | `0x30` writes **EEPROM only; V5 recall ignores it** | H |
| 0x7E | [sendCmd] notify | amp → app: `7E 02 <id>` "re-read id" | — | — | — | H |

#### 1.6.4 V5 "N" family — common framing

```c
// Request:  F0 43 58 70 04 02 'N'(4E) <letter> [args...] F7
//           (cmd id 4, msg[5]=2 -> handler A).  n = length WITHOUT the F7, 9 <= n <= 329.
// Ignored silently if: called in IRQ context, malformed, CRC bad, booting, or a recall is pending.
// Nonce: two 7-bit bytes nL nH, (nL|nH) != 0, echoed back. CRC32 = IEEE 802.3 (poly 0xEDB88320, init/xorout 0xFFFFFFFF).
// 32-bit value on the wire as 5x7 bits LE: b[i] = (v >> 7*i) & 0x7f, b[4] <= 15.

// pack7 (sysex_codec.cpp): for each group of up to 7 input bytes:
//   out: mask (bit i = in[i] >> 7), then in[0]&0x7f ... in[k-1]&0x7f
size_t pack7(const uint8_t* in, size_t n, uint8_t* out) {
  size_t o = 0;
  for (size_t g = 0; g < n; g += 7) {
    size_t k = n - g < 7 ? n - g : 7; uint8_t m = 0;
    for (size_t i = 0; i < k; ++i) m |= (in[g + i] >> 7) << i;
    out[o++] = m;
    for (size_t i = 0; i < k; ++i) out[o++] = in[g + i] & 0x7f;
  }
  return o;   // = n + ceil(n/7)
}
```

| Letter | Purpose | Request (after `F0 43 58 70 04 02 4E`) | Reply | Transport | Source | C |
|---|---|---|---|---|---|---|
| `P` | Status page | `50 <page 0..127>` (n=9) | `F0 43 58 70 04 02 01 <page> <err> v0..v4 F7` (15 B, stock builder `0x1440f`) | both | `stock_chain_firmware.cpp` | H |
| `A` | Arm listening | `41 <0\|1>` | none; check NP 23 | both | | H |
| `B` | Global buffer | `42 <8\|16\|32>` | none; check NP 24; persisted to `0x303a4000` | both | `global_buffer.cpp` | H |
| `L` | Model transfer (MPL1) | `4C 01 pack7(MPL1 packet)` | `F0 43 58 70 04 02 4E 4C 01 pack7(48 B) F7` = 65 B, **not paged** | both | `model_receiver.cpp` | H |
| `S` | Preset bank | `53 01 pack7(NP01 request)` | `… 4E 53 01 pack7(276 B) F7` (paged on BLE) | both | `preset_runtime.cpp` | H |
| `G` | NAM tone controls | `47 01 op slot nL nH [00 crc5 c0..c5]` | 22 B | both | `nam_controls_runtime.cpp` | H |
| `V` | USB record level | `56 01 op slot nL nH [00 crc5 lvl]` | 17 B | both | same | H |
| `F` | FX A/B | `46 01 op slot nL nH [00 crc5 cfg32]` | 48 B | both | `fx_runtime.cpp` | H |
| `U` | Tuner | `55 01 op page nL nH` | 330 B `MNU1` / compact `NV 02` | both | `tuner.cpp` | H |
| `R` | Reply page fetch | `52 01 genL genH idx` (n=12) | Page frame | BLE only | `reply_transport.cpp` | H |
| `D` / `T` | Driver timing / profiler | — | — | not compiled in r6 | | H |
| `O` | (looper, app-only idea) | **does not exist** | — | — | | H |

#### 1.6.5 NS — preset bank (persistent V5 slots)

```c
// Unpacked request (size = 20 + len):
struct NP01Req { u32 magic='NP01'(0x3031504e); u8 ver=1; u8 op /*1 read hdr, 2 save, 3 recall*/;
                 u8 slot /*<7*/; u8 zero; u32 nonce /*!=0*/; u16 len; u16 zero; u8 body[len]; u32 crc32 /*of all preceding*/; };
// op 1, op 3: len = 0 (size 20).   op 2: len = 112 (size 132):
struct SaveBody { u32 model_crc;   // crc32 of the ACTIVE 8192-B model slot (incl. FF padding) == NP page 5
                  u32 preset_crc;  // crc32 of the LIVE 128-B preset (read it with 0x0C first)
                  u32 flags;       // 0|1 = listen-at-boot flag (header word 20)
                  u32 buffer;      // must equal current global buffer (NP 24 & 0xff): 8|16|32
                  u8  sha256[32];  // not validated; app stores SHA-256 of the source .nam file
                  u8  name[64]; }; // UTF-8, non-empty, NUL-terminated, no control chars
// Reply (276 B, packed): 'NP01',1,op|0x80,slot,error, nonce[4], 0,1, current, occupied_mask,
//                         record_header[256] (= record bytes 0..255, i.e. includes the 128-B effects block),
//                         crc32 @272.   Error: 0 ok, 1 empty, 2 invalid, 3 io_error, 4 exhausted.
```

| Op | Effect | Side effects | C |
|---|---|---|---|
| 1 | Read slot header, name and effects (no model bytes) | none | H |
| 2 | Save the **RAM active model + live preset + live FX A/B** into a slot (alternating A/B copy, then verify, then commit marker) | Audio paused for 2 × 4 KB erase + 32 page programs (an audible gap). Afterwards current = slot and `settings[2]` = slot. | H |
| 3 | Recall a slot (same as a PC, but synchronous) | Empty slot → silence | H |
| — | No delete, no model read-back, no rename-only | "Offload/delete from amp" (PROJECT-PLAN 4.4) is **not possible on r6** | H |

#### 1.6.6 NG / NV — NAM controls in the live preset

| Byte | Read (n=13) | Write G (n=25) | Write V (n=20) |
|---|---|---|---|
| p[8] | 1 | 1 | 1 |
| p[9] | 0 | 1 | 1 |
| p[10] | slot (ignored) | **active slot** | active slot |
| p[11..12] | nonce | nonce | nonce |
| p[13] | — | 0 | 0 |
| p[14..18] | — | model CRC as 5×7 bits (== NP page 5) | same |
| p[19..24] | — | r23: gain ≤96, bass ≤24, mid ≤24, treble ≤24, mix ≤100, out ≤96. **r24+:** all ≤100 (gain/out clamped to 96; bass/mid/treble remapped 0–100→0–24, 50=flat) | p[19] = record level ≤96 |

**Reply.** Bytes 0–12 echo the request, with [9] = op | 0x40. [13] is the error (2 = bad slot, CRC or range). [14] is the active slot (127 if none). G replies add the 6 decoded controls and F7, 22 bytes in total. V replies add the record level and F7, 17 bytes.

**What a write does.** It writes all four live copies with IRQs masked. G sets the marker p[125]=78 and p[126]=1, or keeps 2 if it was already 2. V (r24+): if no existing marker (`p[0x7D]!=78`), initializes bytes 27–32 to NAM defaults (48/50/50/50/100/48 in r24 scale) before stamping the marker; then sets p[127] and marker version 2. Writes are **not persisted**; send NS op2 afterwards.

#### 1.6.7 NF — FX A / FX B (V5 extra blocks)

**Requests**

| Byte | Content |
|---|---|
| p[8] | 1 |
| p[9] | Op: 0 = get live, 1 = set live, 2 = get saved for a slot (p[10] ≤ 6) |
| p[11..12] | Nonce |
| Set only | n=51: p[13]=0, p[14..18] = model CRC, p[19..50] = 32-byte config, p[10] = active slot |

**Reply** (48 B): echo bytes 0–12 with [9] = op | 0x40, [13] = error, [14] = active slot, [15..46] = config, then F7.

**Config.** A occupies bytes 0–15 and B occupies 16–31:

| Byte | Field | Range | Default A / B |
|---|---|---|---|
| c0 | mode: 1 Pitch, 2 AutoWah, 3 Chorus, 4 Flanger, 5 Phaser, 6 Tremolo, 7 Vibrato | 1..7 | 1 / 2 |
| c1 | enabled | 0/1 | — |
| c2 | absolute position in the 11-node chain (A ≠ B) | 0..10 | 2 / 3 |
| c3 | pitch semitones + 12 | 0..24 | 12 |
| c4–c9 | mix, rate, depth, feedback, sensitivity, resonance | 0..100 | 100, 30, 50, –, 50, 50 |
| c10–c15 | reserved | 0 | 0 |

Persisted by NS op2 into record extension `FX13` at offset 7808.

#### 1.6.8 NP status pages

| Page | Value | C |
|---|---|---|
| 0 | magic `0x4E4C4B31` 'NLK1' (V5 present) | H |
| 1 | schema = 1 | H |
| 2 | ready | H |
| 3 | audio callbacks | H |
| 4 | faults (NaN/Inf, GPT ≥ 150 µs, clock mismatch) | H |
| 5 | model_crc (CRC32 of the active 8192-byte slot) | H |
| 6 | generation (++ each successful load) | H |
| 7 | runs (blocks processed) | H |
| 8 | timer_max: worst GPT1 ticks per 8-sample block (1 tick = 1 µs; budget 166.7, fault ≥ 150) | H |
| 9 | running | H |
| 10 | context_rejections | H |
| 11 | last_output_bits (float bits of the last sample) | H |
| 12 | Latch IRQ snapshot → `0x54494D31` 'TIM1' (err 2 = retry) | H |
| 13–22 | Snapshot: seq, accepted, rejected, flags, last DWT cycles, max DWT cycles, entry CTRL, exit CTRL, entry epoch, exit epoch | H |
| 23 | Listen: bit0 enabled, bit1 warming, bit2 ramp complete | H |
| 24 | Buffer: `(48000<<16) \| ((2 \| err<<4)<<8) \| samples` | H |
| 25 | Bank: `(1<<24) \| (occupied_mask<<8) \| current` (current 255 = none) | H |
| 117 | Codec filter register | M |
| 26–116, 118–127 | err = 1 (not compiled in r6) | H |

#### 1.6.9 NR — BLE reply paging

```c
// Any V5 reply > 64 B on channel 1 is cached (inner bytes, without F0/F7) and page 0 is pushed:
//   F0 43 58 70 04 02 4E 52 01 genL genH idx pages sizeL sizeH <≤40 data> F7
// Host fetches page k:  F0 43 58 70 04 02 4E 52 01 genL genH k F7      (n == 12)
// Reassemble: F0 + concat(data[0..pages-1])[0..size) + F7, then parse as the original reply.
// One cache: a new >64 B reply replaces it (generation++ mod 16383, from 1).
```

Paged: NS (276 → about 326 bytes, 9 pages), NU (330), NF (48 → no, 48 ≤ 64). **Not paged: NL (65 bytes).** A 65-byte BLE notification must be accepted (§8).

#### 1.6.10 NU — tuner

| Op | Request (n=13) | Reply |
|---|---|---|
| 0, 1, 2 | `55 01 <op> <page> nL nH` | Stop, start (2048 samples at 12 kHz), or read page 0..15 (128 × int16). Reply is `MNU1`, 280 B packed into 330. |
| 3, 4, 5 | `55 01 <op> 00 nL nH` | Compact tuner: start, read, stop. Reply is `NV 02` + pack7(28 B): 'MNU2', 2, op\|0x80, –, err, nonce, generation, milli_hz, confidence, crc |
| — | error 3 | Returned while listening is enabled. **The tuner only works while the amp is muted.** |

The stock tuner CCs (11, 12, 71, 72) are not driven in V5, because the stock callback body is replaced. C: M.

### 1.7 CC map (all 125: CC 0–123, 125, 127)

CC writes are latched by `0xcc78` and applied by `0xf216` → `0xefa2`. The apply step walks the descriptor table `0x20009408`. The number map `0x200182e8` is the identity for CC < 0x7C. Every accepted CC is echoed to the other transport.

**Post-hooks**

| Descriptor | Hook | Effect |
|---|---|---|
| CC 7 | `0xf236` | Delay-type rule; may clear p[0x55] |
| CC 78 | `0x1419c` | Drum pattern |
| CC 81 | `0xeeb2` | Looper |
| CC 82 | `0x7450` | Aux EQ select |
| CC 111 | `0x746c` | GEQ select |

**Range semantics.** Header CCs take `model | 0x40 if bypassed`. Parameter CCs take 0..100 unless noted.

| CC | Name | Target (byte dec / hex) | Range | C |
|---|---|---|---|---|
| 0 | WAH head (node 0) | p[0] / 0x00 | model\|0x40. Space has no wah; dummy | M |
| 1 | CMP head | p[1] / 0x01 | 1 Rose, 2 K Comp, 3 Studio | H |
| 2 | EFX head | p[2] / 0x02 | 1..14 (V5 save ≤ 13) | M |
| 3 | AMP head | p[3] / 0x03 | stock 1..29. V5: only bit 6 matters (NAM bypass); low bits must be ≠ 0 | H |
| 4 | EQ head | p[4] / 0x04 | 1 6-band, 3 10-band, 4 High/Low Cut (V5) | M |
| 5 | NG head | p[5] / 0x05 | 1 | H |
| 6 | MOD head | p[6] / 0x06 | 1..14 (V5 save ≤ 13) | M |
| 7 | DLY head | p[7] / 0x07 | 1..6 (V5 save ≤ 5); post-hook `0xf236` | M |
| 8 | RVB head | p[8] / 0x08 | 1..6 | H |
| 9 | CAB head | p[9] / 0x09 | 1..34 factory, 35..54 user IR (V5 save ≤ 34) | H |
| 10 | SR head (node 10) | p[10] / 0x0A | model\|0x40 | M |
| 11 | Tuner state | X0[5] `0x20006aa5` | 0/1 | M |
| 12 | Tuner note | X0[3] `0x20006aa3` | 0..11 (amp → app) | M |
| 13 | CMP P1 | p[15] / 0x0F | 0..100 | H |
| 14 | CMP P2 | p[16] / 0x10 | 0..100 | H |
| 15 | CMP P3 | p[17] / 0x11 | 0..100 | H |
| 16 | CMP P4 | p[18] / 0x12 | 0..100 | H |
| 17 | EFX P1 | p[20] / 0x14 | 0..100 | H |
| 18 | EFX P2 | p[21] / 0x15 | 0..100 | H |
| 19 | EFX P3 | p[22] / 0x16 | 0..100 | H |
| 20 | EFX P4 | p[23] / 0x17 | 0..100 | H |
| 21 | EFX P5 | p[24] / 0x18 | 0..100 | H |
| 22 | EFX P6 | p[25] / 0x19 | 0..100 | H |
| 23 | AMP P1 Gain · **V5: NAM input gain** | p[27] / 0x1B | stock 0..100 · V5 0..96, 48 = 0 dB, 0.5 dB/step (r24+: 97–100 clamped to 96; r23: revert-all on out-of-range) | H |
| 24 | AMP P2 Master · **V5: NAM bass** | p[28] / 0x1C | V5 r24+: 0..100, 50 = 0 dB; linear remap to 0..24 internal; r23: 0..24 only (CC > 24 reverts all six) | H |
| 25 | AMP P3 Bass · **V5: NAM mid** | p[29] / 0x1D | V5 r24+: 0..100, 50 = 0 dB; linear remap to 0..24 internal; r23: 0..24 only (CC > 24 reverts all six) | H |
| 26 | AMP P4 Middle · **V5: NAM treble** | p[30] / 0x1E | V5 r24+: 0..100, 50 = 0 dB; linear remap to 0..24 internal; r23: 0..24 only (CC > 24 reverts all six) | H |
| 27 | AMP P5 Treble · **V5: NAM mix %** | p[31] / 0x1F | V5 0..100, 100 = full wet | H |
| 28 | AMP P6 Bright/Presence/Cut/Tone/MidFreq · **V5: NAM output** | p[32] / 0x20 | V5 0..96, 48 = 0 dB (r24+: 97–100 clamped to 96; r23: revert-all on out-of-range) | H |
| 29 | AMP P7 | p[33] / 0x21 | V5: inert since r9 (stock value 50); **NEVER SEND on V5** (corrupts preset round-trip) | H |
| 30 | AMP P8 | p[34] / 0x22 | V5: inert since r9 (stock value 50); **NEVER SEND on V5** | H |
| 31–42 | EQ P1–P12 | p[36..47] / 0x24–0x2F (CC n → p[n+5]) | 0..100, 50 = 0 dB | H |
| 43–46 | NG P1–P4 | p[49..52] / 0x31–0x34 (CC n → p[n+6]) | 0..100 | H |
| 47–52 | MOD P1–P6 | p[54..59] / 0x36–0x3B (CC n → p[n+7]) | 0..100 | H |
| 53–60 | DLY P1–P8 | p[61..68] / 0x3D–0x44 (CC n → p[n+8]) | 0..100 | H |
| 61–64 | RVB P1–P4 | p[70..73] / 0x46–0x49 (CC n → p[n+9]) | 0..100 | H |
| 65–70 | CAB P1–P6 | p[75..80] / 0x4B–0x50 (CC n → p[n+10]) | 0..100 | H |
| 71 | Tuner string number | X0[6] | amp → app | M |
| 72 | Tuner cents | X0[2] | amp → app, 50 = 0 | M |
| 73 | Preset level (MASTER) | p[84] / 0x54 | 0..100, 50 = 0 dB, (v−50) × 0.24 dB (table `0x2472c`, stage `0x6f5c`) | H |
| 74 | MSELECT | not in the FW descriptor table, ignored | — | M |
| 75 | PEDAL | not in the FW descriptor table, ignored | — | M |
| 76 | SCENE | settings[0x12] | ? | L |
| 77 | Drum enable | U[6] | 0/1 | H |
| 78 | Drum pattern | U[0x15] (11 genre ranges, table `0x25c99`) | 0..~66 | H |
| 79 | Drum level | U[3] | 0..100 | H |
| 80 | Loop level | U[0xb] | 0..100 | H |
| 81 | Loop state / remote | U[9] → `0xeeb2` | 1 rec/play, 2 stop, 4 clear, 8 undo/redo | H |
| 82 | Aux (BT) EQ bank | settings[0x18] → `0x7450` | 0..3 | H |
| 83 | Preset range (enabled-slot mask) | state[0x13] → EEPROM header 0x0A | 7-bit mask | H |
| 84 | Mic volume | state[0x14] | 0..100 | H |
| 85 | Mic mute | state[0] | 0/1 | M |
| 86 | USB record level | state[0x0F] | 0..100 | H |
| 87 | USB playback level | state[0x10] | 0..100 | H |
| 88 | USB audio mode | state[0x11] | 0..2 | H |
| 89 | USB dry/wet | state[0x12] | 0..100 | H |
| 90 | Aux mute | auxEQ[0x0d] (live `0x20006a58`) | 0/1 | M |
| 91 | Aux phase invert | auxEQ[0x0c] | 0/1 | M |
| 92–103 | Aux EQ 1–12 (Vol + 10 bands; 103 unused by NUX) | auxEQ[0..11] | 0..100 | H |
| 104 | Drum bass | U[0x16] | 0..100 | H |
| 105 | Drum mid | U[0x17] | 0..100 | H |
| 106 | Drum treble | U[0x18] | 0..100 | H |
| 107 | Loop auto-record (AR/NR) | U[0x13] | 0/1 | H |
| 108 | Mic NR enable | settings[0x76] | 0/1 | H |
| 109 | Mic NR sensitivity | settings[0x77] | 0..100 | H |
| 110 | Mic NR decay | settings[0x78] | 0..100 | H |
| 111 | Global (speaker) EQ bank | settings[0x1b] → `0x746c` | 0..3 | H |
| 112 | GEQ level A | GEQ[0] (live `0x20006a68`) | 0..100, 50 = 0 dB, ±12 dB | H |
| 113 | GEQ RC pot 1 (NUX "31 Hz") | GEQ[1] | 0..100 | M |
| 114–121 | GEQ biquads 1–8 (NUX 62 Hz … 8 kHz) | GEQ[2..9] | 0..100, 50 = 0 dB | M |
| 122 | GEQ RC pot 2 (NUX "16 kHz") | GEQ[10] | 0..100 | M |
| 123 | GEQ level B | GEQ[11] | 0..100, 50 = 0 dB | M |
| 125 | AUX_SAVE (Mightier constant) | not in the FW map | — | L |
| 127 | Save echo (amp → app after a 0x0B-B save) | — | — | H |

> **V5 CC 24/25/26 (NAM bass/mid/treble) range note (r23 vs r24+).** The NG write range for bass/mid/treble is 0–24 and is unchanged in all revisions. **r23:** stored range is 0–24 (12 = 0 dB); any CC value > 24 on CC 24, 25, or 26 makes `valid()` fail and V5 silently reverts **all six NAM controls** to defaults (48/12/12/12/100/48). **r24+:** stored range is the full 0–100 with **50 = flat (0 dB)**; `decode()` applies the linear `remap_eq(v) = v*24/100` to reach the 0–24 internal band index, so there is no revert and no discontinuity. A stored 12 on r24+ decodes to 2 (≈ −10 dB cut), not flat. NV (record-level) writes leave p[27..32] untouched. Use NG SysEx (`'G'` letter, §1.6.6) for bass/mid/treble adjustments from the custom app.

---

## 2. Preset format (128 bytes)

### 2.1 Byte map

| Byte (dec) | Hex | Field | Stock meaning | V5 meaning | C |
|---|---|---|---|---|---|
| 0 | 00 | Node 0 head (WAH) | bit 6 = bypass, bits 0–5 = model | same | H |
| 1 | 01 | Node 1 head (CMP) | " | " | H |
| 2 | 02 | Node 2 head (EFX) | " | " | H |
| 3 | 03 | Node 3 head (AMP) | amp 1..29 | **NAM block**: bit 6 = bypass, low bits ≠ 0 | H |
| 4 | 04 | Node 4 head (EQ) | 1 / 3 | + 4 = High/Low Cut | H |
| 5 | 05 | Node 5 head (NG) | " | " | H |
| 6 | 06 | Node 6 head (MOD) | " | " | H |
| 7 | 07 | Node 7 head (DLY) | " | " | H |
| 8 | 08 | Node 8 head (RVB) | " | " | H |
| 9 | 09 | Node 9 head (CAB) | IR index + 1 (1..54) | V5 save ≤ 34 | H |
| 10 | 0A | Node 10 head (SR) | " | " | M |
| 11 | 0B | WAH count / const | default 0x02 | preserve | H |
| 12–13 | 0C–0D | WAH P1–P2 | defaults 0x32, 0x00 | preserve | M |
| 14 | 0E | CMP count | default 0x02 | preserve | H |
| 15–18 | 0F–12 | CMP P1–P4 | CC 13–16 | same | H |
| 19 | 13 | EFX count | default 2 | preserve | H |
| 20–25 | 14–19 | EFX P1–P6 | CC 17–22 | same | H |
| 26 | 1A | AMP count | default 7 | preserve | H |
| 27–32 | 1B–20 | AMP P1–P6 | CC 23–28 | **NAM controls**: gain, bass, mid, treble, mix, out | H |
| 33–34 | 21–22 | AMP P7–P8 | CC 29–30 | preserve (stock template value 50); V5 never reads or writes these as a marker since r9 | H |
| 35 | 23 | EQ count | default 7 | preserve | H |
| 36–47 | 24–2F | EQ P1–P12 | CC 31–42 | Type 4: p[36] low cut (0 off, 1..100 → 20 Hz–1 kHz), p[37] high cut (1..100 → 1–20 kHz) | H |
| 48 | 30 | NG count | default 2 | preserve | H |
| 49–52 | 31–34 | NG P1–P4 (Sensitivity, Decay, –, –) | CC 43–46 | same | H |
| 53 | 35 | MOD count | default 4 | preserve | H |
| 54–59 | 36–3B | MOD P1–P6 | CC 47–52 | same | H |
| 60 | 3C | DLY count | default 4 | preserve | H |
| 61–68 | 3D–44 | DLY P1–P8 | CC 53–60 | same | H |
| 69 | 45 | RVB count | default 3 | preserve | H |
| 70–73 | 46–49 | RVB P1–P4 | CC 61–64 | same | H |
| 74 | 4A | CAB count | default 6 | preserve | H |
| 75–80 | 4B–50 | CAB P1–P6 (P4 Level, P5 Low Cut, P6 High Cut) | CC 65–70 | same | H |
| 81 | 51 | SR count | 0x02 | preserve | H |
| 82–83 | 52–53 | SR P1–P2 | 0x32 0x32 | preserve | M |
| 84 | 54 | MASTER / preset level | 50 = 0 dB, ±12 dB | same; the seeded slots use it for loudness matching | H |
| 85 | 55 | delay_time_flag | SysEx 0x03 | same | M |
| 86–87 | 56–57 | BPM H / L | SysEx 0x03 | same | M |
| 88 | 58 | BITCTRL / route bits | `& 3` used | same | M |
| 89 | 59 | LINK1 | 0 (node 0) | **must be 0** | H |
| 90–98 | 5A–62 | LINK2–10 | permutation of 1..9 | **must be a permutation of 1..9** | H |
| 99 | 63 | LINK11 | 10 (node 10) | **must be 10** | H |
| 100–115 | 64–73 | Name | 16 ASCII, NUL padded, ≤ 0x7F | same (the V5 slot also has a 64-byte UTF-8 name) | H |
| 116–118 | 74–76 | SW select 1–3 | `01 00 00` | preserve | M |
| 119–120 | 77–78 | PD (pedal) select 1–2 | `01 02` | preserve | M |
| 121 | 79 | Preset format version | `0x4D` | preserve | M |
| 122–124 | 7A–7C | Scene 1–3 | `00 00 00` | preserve | M |
| 125–127 | 7D–7F | Unknown tail | `00 00 07` | **NAM marker (r9+)**: p[125]=78 'N', p[126]=1 (controls only) or 2 (controls + record level p[127]); safe from CC 29/30 | H |

Wire rule: every byte must be ≤ 0x7F. There is no 7-bit packing for stock preset frames. C: H.

### 2.2 Stock EEPROM (I²C `0xA0`, 128-byte pages)

| Page | Content | RAM mirror | Write caller | C |
|---|---|---|---|---|
| 0 | Header (20 B): `"MTSPACE\0"`; [8] layout 0x4E; [9] current slot; [0x0A] enabled-slot mask (0x7F); [0x0B] mic volume (0x32); [0x0C] aux bank; [0x0D] ? (1); [0x0E] GEQ bank; [0x0F–0x11] tuner (0, 10, 0); [0x13] auto-off | — | `0x758c` (autosave ~1 s debounce, every loop) | H |
| 4 | Global EQ: 4 banks × 14 B | `0x2000ad5c`, live `0x20006a68` | `0x74aa` | H |
| 6 | Aux EQ: 4 × 14 B | `0x2000acec`, live `0x20006a58` | `0x7488` | H |
| 7–13 | Presets 0–6 (page = slot + 7) | `0x2000a5c4 + slot × 0x80` | `0x740c` save, `0x74d2` factory reset | H |

**Driver**

| Routine | Address |
|---|---|
| Read | `0xf2d0` |
| Write | `0xf280` (tWR ~20 ms) |
| Write + verify | `0xf2ea` (3 tries) |

A bad header signature at boot (`0x7284`) triggers a factory reset. C: H.

### 2.3 V5 flash bank (record = 8192 B; 7 slots × 2 copies)

| Region | Address | Content | C |
|---|---|---|---|
| Bank | `0x30384000`–`0x303A0000` | slot *s* copy *c* at `0x30384000 + (2s + c) × 0x2000` | H |
| Free (in the reclaimed model-12 region) | `0x303A0000`–`0x303A4000` | 16 KB unused | M |
| Globals | `0x303A4000` / `0x303A5000` | 'NGB1' `0x3142474E` buffer record A/B: version, generation, samples @12, CRC @248, commit @252 | H |
| BANKCODE | load `0x303A6000` (~0x5800 B cap), run `0x2030F000`–`0x20314800` (linker-audited limit; r22 ends at `0x20314608`, 504 B headroom) | V5 code copied at amp_init | H |

```c
struct V5Record {                // little-endian, 8192 bytes
  u32 magic;        // @0    'NPBI' 0x3142504e
  u32 version;      // @4    1
  u32 slot;         // @8
  u32 generation;   // @12   !=0, newest valid copy wins; 0xffffffff => exhausted
  u32 model_crc;    // @16   crc32 of model expanded to 8192 B (FF pad)
  u32 listen;       // @20   0|1 : listen at boot/recall
  u32 buffer;       // @24   8|16|32 (overridden by global buffer)
  u32 zero;         // @28
  u8  sha256[32];   // @32
  u8  name[64];     // @64   UTF-8, NUL-terminated
  u8  effects[128]; // @128  == the 128-byte preset (§2.1), copied into live on recall
  u8  model[7516];  // @256  MAP2 slot header + 1871 f32 weights (slot bytes 0..7515)
  u8  pad[36];      // @7772 FF
  u32 fx_magic;     // @7808 'FX13' 0x33315846 or FFFFFFFF
  u8  fx[32];       // @7812 NF config (§1.6.7)
  u8  pad2[308];    //       FF
  u32 crc;          // @8184 crc32 of bytes 0..8183
  u32 commit;       // @8188 'DONE' 0x454e4f44 — programmed last
};
```

**`valid_effects` (save/recall gate)**

- Every byte is ≤ 127.
- p[3] & 63 ≠ 0.
- p[90..98] is a permutation of 1..9.
- For node *k* in {1, 2, 4, 5, 6, 7, 8, 9}, model (p[k] & 63) ∈ 1..max, where max = {3, 13, 4, 1, 13, 5, 6, 34}.
- Every parameter byte in {15–18, 20–25, 36–47, 49–52, 54–59, 61–68, 70–73, 75–80} is ≤ 100.

C: H.

### 2.4 Serialisation rules for the app

```c
// 1. Always hold 128 bytes. Parse = copy; never synthesize from a model and re-emit.
// 2. Edit = read live (0x0C) -> modify specific bytes -> send the matching CC (or NG/NF on V5).
// 3. Header byte encode:  p[node] = (model & 0x3f) | (bypassed ? 0x40 : 0)
// 4. Chain: send 0x0D with exactly 9 node ids (p[90..98]); p[89]=0, p[99]=10 untouched.
// 5. V5 NAM controls: prefer NG write (validated; r24+ ranges: gain≤100, bass/mid/treble≤100, mix≤100, out≤100).
//    CC 23..28 also work. r23 behavior: any out-of-range value makes decode() fall back to 48/12/12/12/100/48
//    for ALL six. r24+ behavior: gain/out 97–100 are clamped to 96 by clamp96(); bass/mid/treble stored 0–100,
//    remap_eq(v)=v*24/100; 50=flat; NV write preserves stored bytes (only p[127] + marker updated).
// 6. Marker (r9+): write p[125]=78,p[126]=1 unless the app deliberately manages p[127] (then 2 via NV).
//    p[126]=2 with the stock EQ-count value 7 in p[127] => USB record level -20.5 dB.
// 7. Persist on V5 with NS op2 (crc32(live128) computed over bytes read back via 0x0C, not app cache).
// 8. Persist on stock with 0x75 B [0x30, slot]  (EEPROM). Then re-read 0x0B slot.
// 9. Name: 16 bytes, printable ASCII 0x20..0x7E, NUL padded; V5 64-byte name: UTF-8, no control chars.
```

**Bytes the app must not set**

| Bytes | Rule | C |
|---|---|---|
| 11, 14, 19, 26, 35, 48, 53, 60, 69, 74, 81 | Count bytes: preserve | H |
| 125, 126 | V5 marker (r9+). Set only through NG/NV; p[33]/p[34] are now inert stock bytes since r9 | H |
| 89, 99 | Chain endpoints, fixed | H |
| 0x74–0x7C (116–124) | Unknown semantics: preserve | M |
| 85–88 | Only through SysEx 0x03 / a tempo UI, never raw | M |
| Any byte > 0x7F | Never | H |

---

## 3. Effects chain (11 nodes)

### 3.1 Nodes

The dispatcher is `0xda00` (V5: `mpp_active_dispatch`, BANKCODE `0x2030f57d`). The callback table is at `0x20000520`, with 12-byte entries; node *k* entry = `0x20000520 + 12k`. **Node id = header byte index = value used in LINK bytes.**

| Node | Block | Head | Enable/type CC | Param bytes | Param CCs | Handler | V5 | C |
|---|---|---|---|---|---|---|---|---|
| 0 | WAH (dummy on Space) | p[0] | 0 | 12–13 | — | `0xda75` | Fixed first | M |
| 1 | Compressor | p[1] | 1 | 15–18 | 13–16 | `0xdaf3` | — | H |
| 2 | EFX (drive/boost) | p[2] | 2 | 20–25 | 17–22 | `0xdd69` | — | H |
| 3 | Amp | p[3] | 3 | 27–34 | 23–30 | `0x5461` | **NAM** (`mpp_amp_process` `0x2000d`) | H |
| 4 | EQ | p[4] | 4 | 36–47 | 31–42 | `0xe847` (process `0xe846`, base p+36) | Type 4 = cut EQ | H |
| 5 | Noise gate | p[5] | 5 | 49–52 | 43–46 | `0x24cd5` | — | H |
| 6 | Modulation | p[6] | 6 | 54–59 | 47–52 | `0xe017` | — | H |
| 7 | Delay | p[7] | 7 | 61–68 | 53–60 | `0xe3d7` | — | H |
| 8 | Reverb | p[8] | 8 | 70–73 | 61–64 | `0xe63f` | — | H |
| 9 | Cabinet / IR | p[9] | 9 | 75–80 | 65–70 | `0xeb51` | — | H |
| 10 | SR (tail) | p[10] | 10 | 82–83 | — | `0xda9b` | Fixed last | M |
| 11 | FX A (V5) | NF c1 | NF | NF c0–c9 | — | `fx_blocks.cpp` | position NF c2 | H |
| 12 | FX B (V5) | NF c17 | NF | NF c16–c25 | — | `fx_blocks.cpp` | position NF c18 | H |

Mightier and the UI also call nodes 1–9 by these names: CMP, EFX, AMP, EQ, NG, MOD, DLY, RVB, CAB. Mightier's default order is [5,1,6,2,3,9,4,8,7] (Gate, Comp, Mod, EFX, Amp, Cab, EQ, Reverb, Delay). The seeded V5 slots use [1..9] in numeric order. C: H.

### 3.2 Per-effect parameter mapping (P*n* = block parameter *n*; byte = block base + n − 1)

**Compressor**

| Index | Model | Parameters |
|---|---|---|
| 1 | Rose Comp | Sustain P1, Level P2 |
| 2 | K Comp | Sustain P1, Level P2, Clipping P3 |
| 3 | Studio Comp | Threshold P1, Ratio P2, Gain P3, Release P4 |

**EFX** (P1..P6 = bytes 20..25)

| Index | Model | Parameters |
|---|---|---|
| 1 | Distortion+ | Output P1, Sensitivity P2 |
| 2 | RC Boost | Gain P1, Volume P2, Bass P3, Treble P4 |
| 3 | AC Boost | Gain P1, Volume P2, Bass P3, Treble P4 |
| 4 | Dist One | Level P1, Tone P2, Drive P3 |
| 5 | T Screamer | Drive P1, Tone P2, Level P3 |
| 6 | Blues Drive | Level P1, Tone P2, Gain P3 |
| 7 | Morning Drive | Volume P1, Drive P2, Tone P3 |
| 8 | Eat Dist | Distortion P1, Filter P2, Volume P3 |
| 9 | Red Dirt | Drive P1, Tone P2, Level P3 |
| 10 | Crunch | Volume P1, Tone P2, Gain P3 |
| 11 | Muff Fuzz | Volume P1, Tone P2, Sustain P3 |
| 12 | Katana | Boost P1, Volume P2 |
| 13 | ST Singer | Volume P1, Gain P2, Filter P3 |
| 14 | Touch Wah | Type P1, Wow P2, Sense P3, Up/Down P4, Level P5 (not V5-savable) |

**Modulation** (bytes 54..59)

| Index | Model | Parameters |
|---|---|---|
| 1 | CE-1 | Intensity P1, Depth P2, Rate P3 |
| 2 | CE-2 | Rate P1, Depth P2 |
| 3 | ST Chorus | Intensity P1, Width P2, Rate P3 |
| 4 | Vibrato | Rate P1, Depth P2 |
| 5 | Detune | Shift-L P1, Mix P2, Shift-R P3 |
| 6 | Flanger | Level P1, Rate P2, Width P3, Feedback P4 |
| 7 | Phase 90 | Speed P1 |
| 8 | Phase 100 | Intensity P1, Speed P2 |
| 9 | S.C.F. | Speed P1, Width P2, Mode P3, Intensity P4 |
| 10 | U-Vibe | Speed P1, Volume P2, Intensity P3, Mode P4 |
| 11 | Tremolo | Rate P1, Depth P2 |
| 12 | Rotary | Balance P1, Speed P2 |
| 13 | SCH-1 | Rate P1, Depth P2, Tone P3 |
| 14 | Mono Octave | Sub P1, Dry P2, Up P3 (not V5-savable) |

**Delay** (bytes 61..68)

| Index | Model | Parameters |
|---|---|---|
| 1 | Analog | Rate P1, Echo P2, Intensity P3 |
| 2 | Digital | E.Level P1, Feedback P2, Time P3 |
| 3 | Modulation | Time P1, Level P2, Mod P3, Repeat P4 |
| 4 | Tape Echo | Time P1, Level P2, Repeat P3 |
| 5 | Pan Delay | Time P1, Repeat P2, Level P3 |
| 6 | Phi Delay | Time P1, Repeat P2, Mix P3 (not V5-savable) |

**Reverb** (bytes 70..73)

| Index | Model | Parameters |
|---|---|---|
| 1 | Room | Decay P1, Tone P2, Level P3 |
| 2 | Hall | Decay P1, Pre-Delay P2, Liveliness P3, Level P4 |
| 3 | Plate | Decay P1, Level P2 |
| 4 | Spring | Decay P1, Level P2 |
| 5 | Shimmer | Mix P1, Decay P2, Shimmer P3 |
| 6 | Damp | Mix P1, Depth P2 |

**Other blocks**

| Block | Parameters |
|---|---|
| EQ (bytes 36..47) | 1 = 6-Band: 100, 220, 500, 1.2k, 2.6k, 6.4k on P1..P6. 3 = 10-Band: Vol P1, then 31 … 16k on P2..P11. 4 (V5) = Low cut P1, High cut P2 |
| Noise gate (49..52) | Sensitivity P1, Decay P2 |
| Cabinet (75..80) | Level P4, Low Cut P5, High Cut P6. P1–P3 unknown, preserve |
| Amp | See §5 |

C for the whole mapping: M (Mightier only; firmware consistent at block level).

### 3.3 Chain-order semantics

```c
// Stock dispatcher (0xda00): for i in 0..10: node = p[0x59+i]; table[node].fn(...)  (each node checks its own bypass)
// V5 compile (active_chain.cpp), re-run when p[89..99] / heads / FX change:
bool compile(const u8* p, const u8* fx, Graph* g) {
  if (p[89] != 0 || p[99] != 10 || !is_perm_1_9(p + 90)) return false;   // -> stock order fallback
  for (int pos = 0; pos <= 10; ++pos) {
    for (int s = 0; s < 2; ++s) if (fx[16*s+1] && fx[16*s+2] == pos) g->push(11 + s); // FX A/B BEFORE node at pos
    int node = p[89 + pos];
    if (p[node] & 0x40) continue;                                           // bypassed nodes skipped
    g->push(node == 4 && (p[4] & 63) == 4 ? NODE_CUT_EQ : node);
  }
  return true;
}
```

| Rule | C |
|---|---|
| Positions 0 and 10 are fixed (WAH and SR). Nine nodes are reorderable. | H |
| The amp/NAM node (3) is movable like any other node | H |
| FX A/B are inserted by absolute position 0..10 (A ≠ B) | H |
| Any change to bytes 1..98, except 27–35 and 84, mutes for 1200 blocks (200 ms) while listening (`listening.cpp`). Reorders and type changes click-protect. | H |

### 3.4 Enable / bypass

| Action | Message | C |
|---|---|---|
| Toggle node *k* (1..10) | CC *k* = `model \| (enabled ? 0 : 0x40)` | H |
| Change model of node *k* | CC *k* = `new_model \| current_bypass_bit`, then send all its parameter CCs (Mightier `sendFullEffectSettings`) | H |
| NAM bypass (V5) | CC 3 with bit 6. NAM is also bypassed while listening is warming up. | H |
| FX A/B | NF set with c1 = 0/1 | H |
| Read-back | CC echo on the other transport, or re-read `0C` | H |

### 3.5 Adding a new DSP block (V5 pattern)

| Step | Spec | C |
|---|---|---|
| 1. Storage | Use record bytes 7844–8183 (FF today) behind a new 4-byte magic, mirroring `FX13` @7808. Or reuse dormant preset bytes: WAH 12–13 and SR 82–83. | M |
| 2. Validator | Extend `valid_effects` / `fx::valid`. Saves reject anything unknown. | H |
| 3. Engine | A C++ `process(float* l, float* r, unsigned 8)` in `.text` (reclaimed span `0x1f360`–`0x206e2` is full) or BANKCODE (≤ `0x20314000`). No heap. State goes in `.bss` (only ~644 B of RAM free; see §6). | M |
| 4. Chain | Give it a node id ≥ 13 in `active_chain.cpp`, with an absolute position byte like FX A/B. Or retarget the callback-table entry of node 0 (WAH, unused on Space): `*(u32*)(0x20000520 + 0) = fn \| 1`. | M |
| 5. Protocol | New letter under `F0 43 58 70 04 02 'N'`. Validate n, nonce, active slot and model CRC like NF. Reply through `mpp_reply_send` (auto NR paging). | H |
| 6. Budget | Measure with NP 12 → 17/18 and NP 8. Keep the worst case < 150 GPT ticks per block **including NAM** (≈ 50–60 ticks today), or the fault latch silences the amp. | H |
| 7. Mute rules | Add its bytes to the `listening.cpp` change mask if parameter changes must not mute. | H |

### 3.6 Global EQ (speaker EQ) and V5 audio-path gaps

| Item | Spec | C |
|---|---|---|
| Engine | `0x1692e` (Thumb `0x1692f`); state `0x200052d4` / `0x200056d8`; scratch `0x20036080..0x200361ff`; params via `0x20006894` → live `0x20006a68` | H |
| Route | Main/speaker only. Skipped when `settings[6] == 1` (headphones; GPIO debounce `0xc5ec`). | H |
| Bank format (14 B) | [0] level A, [1] RC-net pot 1, [2..9] 8 biquad bands, [10] RC-net pot 2, [11] level B, [12..13] unknown (preserve). Levels use table `0x1618c` {0.2512, 0.5012, 1, 1.9953, 3.9811}, so 50 = 0 dB and the range is ±12 dB. | M |
| Factory bank 0 | `[50,73,75,64,50,67,36,50,50,34,81,50]` (≈ +3 dB average, +6.9 dB at 82 Hz). Banks 1–3 are all 50. Flash defaults at `0x25a30`. | H |
| Select | CC 111 = bank 0..3 (copies EEPROM bank to live) | H |
| Edit live | CC 112..123 = bytes [0..11] | H |
| Read bank | `F0 43 58 70 1C 00 <bank> F7` → `F0 43 58 70 1C 02 <bank> <14 B> F7` | H |
| Write bank | `F0 43 58 70 1C 01 <bank> <14 B> F7` | M |
| Persist live → bank | `F0 43 58 70 75 01 45 <bank> F7` | H |
| V5 status | Restored in r6 | H |
| Aux (BT/line) EQ | Same 14-byte format: CC 82 / 90–103, SysEx 0x1B, save `75 01 44 <bank>`. **Not called by V5 r6, so aux-in is silent** | H |
| Not called by V5 r6 | Input gate `0x37ce`, 25 Hz HPF `0x363c`, aux EQ/mix `0x167d6`, drums `0x13da0`/`0x140ee`, looper `0x13f48`, stock tuner. The app must hide or flag these controls on V5. | H |

---

## 4. NAM

### 4.1 Slot model format (8192 B, "MAP2")

```c
struct Map2Slot {          // what NL transfers and what record@256 stores (first 7516 B)
  u32 magic;   // 'MAP2' 0x3241504d
  u32 version; // 1
  u32 rate;    // 48000
  u32 count;   // 1871
  u32 bytes;   // 7484
  u32 crc;     // crc32(bytes 32..7515)
  u32 flag1;   // 1
  u32 flag0;   // 0
  f32 w[1871]; // @32, finite (no NaN/Inf exponent 0xFF)
  u8  ff[676]; // @7516..8191 all 0xFF
};
```

**`.nam` → slot** (`firmware/v5/src/tools/a2_model.py`, strict)

- The JSON must be `version "0.7.0"`, `architecture "WaveNet"` and `sample_rate 48000`.
- The config must exactly equal the A2-Lite signature:
  - 1 layer array, 3 channels
  - kernel sizes `[6×14, 15, 15, 6×7]`
  - dilations `[1,3,7,17,41,101,239]×2 + [1,13] + [1,3,7,17,41,101,239]`
  - 23 × LeakyReLU(0.01)
  - bottleneck 3
  - head kernel 16
  - layer1x1 active
  - all FiLM inactive
- There must be exactly **1871 finite weights**.
- `SlimmableContainer` 0.7.0: exactly one submodel must match.
- Anything else is rejected. Standard/feather/nano NAM files will not load.

C: H.

### 4.2 The 7 seeded captures (r5/r6 bank)

| Slot | Capture | Emulates | Character | p[84] level | gain | out | Notes | C |
|---|---|---|---|---|---|---|---|---|
| 0 | Fender Twin Reverb 1973 | Fender Twin Reverb (blackface/silverface 2×12) | Clean | 95 (+10.8 dB) | 30 | 48 | Boot slot; quietest capture | H |
| 1 | Dumble Steel String Singer | Dumble SSS | Clean | 70 (+4.8) | 35 | 48 | | H |
| 2 | Dumble ODS #102 | Dumble Overdrive Special | Crunch | 54 (+1.0) | 50 | 48 | | H |
| 3 | Marshall JTM 45 | Marshall JTM45 | Crunch | 30 (−4.8) | 60 | 48 | | H |
| 4 | Mesa Boogie Mark IIC+ | Mesa Mark IIC+ | Lead | 20 (−7.2) | 62 | 48 | | H |
| 5 | AER Compact XL | AER acoustic amp | Acoustic | 50 (0 dB) | 35 | 75 | amp+cab, cab bypassed | H |
| 6 | Vox AC30 | Vox AC30 | Clean | 44 (−1.4) | 55 | 48 | | H |

**Seed defects** (`seed_v5_bank.py`; preserved in r6). C: H.

- NAM controls were written to p[21..26] and the marker p[125] was never set, so every slot plays **default** controls (48/12/12/12/100/48).
- p[27..29] = 80/0/100 (100 > 24 is invalid).
- Node 4 = EQ model 1, with odd values.
- Cab p[9] = 0x41 (bypassed).
- Chain is [1..9].
- Listen flag = 1.

The app should offer "repair slot", which does: NG write defaults, CC 4 bypass or flatten EQ, then NS op2.

### 4.3 Upload protocol (NL / MPL1), then save (NS)

```c
struct Mpl1 {            // little-endian, 24-byte header + payload (≤256), packed with pack7 into NL frame
  u32 magic;   // 'MPL1' 0x314c504d
  u8  ver;     // 1
  u8  op;      // 1 HELLO, 2 BEGIN, 3 DATA, 4 COMMIT, 5 ABORT, 6 STATUS
  u16 len;     // payload length
  u32 session; // !=0 except HELLO; new value per transfer (must differ from last committed)
  u32 offset;  // DATA: byte offset, strictly sequential (identical retransmit of earlier range OK)
  u32 pcrc;    // crc32(payload)
  u32 hcrc;    // crc32(bytes 0..19)
  u8  payload[len];
};
// BEGIN payload: u32 8192, u32 crc32(full 8192-byte slot).  HELLO/COMMIT/ABORT/STATUS: len=0, offset=0.
// Reply (48 B): magic, 1, op|0x80, len=24, session, …, words @24: status, received, active_crc, 8192, 256, 3
// status: 0 ok, 1 bad args, 2 session, 3 size, 4 sequence/duplicate, 5 crc/invalid slot, 6 incomplete
// Malformed packet (bad magic/CRC/length) => NO reply. Every NL packet: running=0 during handling, listen reset.

int upload(const Map2Slot* s, uint8_t target_slot, const char* name, const u8 sha[32]) {
  u32 sess = random_nonzero(); u32 crc = crc32(s, 8192);
  send_nl(HELLO, 0, 0, NULL, 0);                     expect(status==0);
  send_nl(BEGIN, sess, 0, (u32[]){8192, crc}, 8);    expect(status==0);
  for (u32 off = 0; off < 8192; off += 256)          // 32 frames, each 330 B on the wire
    { send_nl(DATA, sess, off, (u8*)s + off, 256);   expect(status==0 && received==off+256); }
  send_nl(COMMIT, sess, 0, NULL, 0);                 expect(status==0);  // loads engine now
  poll_np(5) == crc;  poll_np(9) == 1;  poll_np(4) unchanged;            // model_crc, running, faults
  send_na(1); poll_np(23) & 1;                                           // REQUIRED: NL disarms listening
  // optional: NG write controls, CC/0x0D edits, NF FX
  u8 live[128] = read_0C();                                             // exact bytes for preset_crc
  return ns_save(target_slot, crc, crc32(live,128), /*listen*/1, np(24)&0xff, sha, name); // error==0
}
```

| Item | Spec | C |
|---|---|---|
| Wire size | 9 + pack7(280) = 320 + F7 = 330 B per DATA frame (the V5 max) | H |
| Timeout / retry | 1 s per frame. Retransmit the same DATA. On status 4, resume from `received`. On repeated failure, ABORT, then restart with a new session. | M |
| Reload triggers | COMMIT (immediate, RAM only); NS op3 recall; PC; boot (selected slot, or the first occupied one) | H |
| Audio during transfer | Muted (listen reset on each packet). Running pauses during each packet. | H |
| USB vs BLE | Same frames. USB is faster. BLE depends on 330-B writes and 65-B notifications passing the module (§8). | M |
| Concurrency | One transfer at a time. Don't mix USB and BLE N traffic, because there is one receiver and one NR cache. | H |

### 4.4 TONE3000 → amp

| Step | Spec | C |
|---|---|---|
| Auth | OAuth PKCE (public client `t3k_pub_…`, S256, state). Tokens only in the OS keychain. Refresh when less than 60 s remain. | H |
| Browse | `/tones/{trending\|latest…}` with gear filter. `/models?tone_id=&architecture=2`. **Only `architecture_version == 2`** | H |
| Download | `GET /api/v1/models/{id}/download`: ≤ 4 redirects, https:443 only, strip `Authorization` cross-origin, ≤ 4 MB | H |
| Convert | Apply the §4.1 extraction to the JSON. On mismatch, show "not A2-Lite, unsupported" rather than attempting a resize | H |
| Store locally | `{tone_id, model_id, title, gear, sha256(.nam), slot bytes}` | M |
| Upload | §4.3. Name = tone title (≤ 63 UTF-8 bytes); sha = SHA-256 of the downloaded file | H |
| Amp+cab captures | If gear = `amp-cab` / `space`, bypass node 9 (CC 9 \| 0x40) before saving | M |
| QR / share | Chain + model hash (sha256) only; never weights | M |

### 4.5 From 7 to 14–20 slots

| Change | Where | C |
|---|---|---|
| Flash | 16 KB per slot pair. Free: `0x303A0000`–`0x303A4000` (+1 slot). More needs a reclaimed retired-model data region (models 16, 12, 18, 9, 22, 13, 10; model 16 data `0x303ad428`, ~217 KB ≈ 13 pairs) once an audit proves it unreferenced. Or go single-copy (8 KB/slot, at the cost of power-fail safety). | M |
| Bank code | `count = 7` → N in `preset_bank.hpp`; the `occupied` mask becomes 32-bit | H |
| Protocol | NS: `slot < 7` → `< N`. The reply `occupied` byte (7 bits) must become 3 × 7-bit bytes, so bump the version to 2. NP 25: occupied<<8 overflows; add page 26 for mask high bits. | H |
| Hardware selection | Button/PC/LED/EEPROM header use `settings[2] ∈ 0..6` (`0x73d0` guard, LED table of 7 colours at `0x20003520`, header byte 9). Keep the **bank × 7** model: V5 holds `bank` (persist in the NGB1 globals), and the hardware still sees slots 0..6. | M |
| App | Bank selector UI. PC stays 0..6; bank changes via a new `NS op 4 <bank>`. | M |
| RAM | Bank keeps 256-B headers per slot in RAM (7 × 256 = 1.8 KB). At 20 slots: 5 KB, which exceeds the free RAM (~644 B). Load headers on demand instead. | H |

---

## 5. Amp catalog (stock, node 3)

AMP P1..P6 = bytes 27..32 (CC 23..28); P1 = Gain and P2 = Master on every amp. The "Emulates" column is from NUX naming conventions, so its C is M.

| # | Name | Default cab | P3 | P4 | P5 | P6 | Emulates | C |
|---|---|---|---|---|---|---|---|---|
| 1 | Jazz Clean | JZ120 (1) | Bass | Middle | Treble | Bright | Roland JC-120 | M |
| 2 | Deluxe Rvb | DR112 (2) | Bass | Middle | Treble | — | Fender Deluxe Reverb | M |
| 3 | Bass Mate | BS410 (17) | Bass | Middle | Treble | Presence | Fender Bassman | M |
| 4 | Tweedy | DR112 (2) | — | — | — | Tone | Fender Tweed Deluxe | M |
| 5 | Twin Reverb | TR212 (3) | Bass | Middle | Treble | Bright | Fender Twin Reverb | M |
| 6 | Hiwire | HIWIRE412 (4) | Bass | Middle | Treble | Presence | Hiwatt DR103 | M |
| 7 | Cali Crunch | CALI112 (5) | Bass | Middle | Treble | Presence | Mesa Mark | M |
| 8 | Class A15 | A112 (6) | Bass | — | Treble | Cut | Vox AC15 | M |
| 9 | Class A30 | A212 (18) | Bass | — | Treble | Cut | Vox AC30 | M |
| 10 | Plexi 100 | GB412 (7) | Bass | Middle | Treble | Presence | Marshall Super Lead 100 | M |
| 11 | Plexi 45 | GB412 (7) | Bass | Middle | Treble | Presence | Marshall JTM45 | M |
| 12 | Brit 800 | M1960AV (9) | Bass | Middle | Treble | Presence | Marshall JCM800 | M |
| 13 | 1987x50 | M1960TV (10) | Bass | Middle | Treble | Presence | Marshall 1987X | M |
| 14 | Slo 100 | SLO412 (11) | Bass | Middle | Treble | Presence | Soldano SLO-100 | M |
| 15 | Fireman HBE | FIREMAN412 (12) | Bass | Middle | Treble | Presence | Friedman BE-100 | M |
| 16 | Dual Rect | RECT412 (13) | Bass | Middle | Treble | Presence | Mesa Dual Rectifier | M |
| 17 | DIE VH4 | DIE412 (14) | Bass | Middle | Treble | Presence | Diezel VH4 | M |
| 18 | Vibro King | VIBROKING310 (24) | Bass | Middle | Treble | Bright | Fender Vibro-King | M |
| 19 | Budda | BUDDA112 (21) | Bass | Middle | Treble | Cut | Budda Superdrive | M |
| 20 | Mr. Z38 | Z212 (22) | Bass | Middle | Treble | Cut | Dr. Z Maz 38 | M |
| 21 | Super Rvb | SUPERVERB410 (23) | Bass | Middle | Treble | Bright | Fender Super Reverb | M |
| 22 | Brit Blues | GB412 (7) | Bass | Middle | Treble | Presence | Marshall Bluesbreaker | M |
| 23 | Match D30 | MATCH212 (15) | Bass | — | Treble | Cut | Matchless DC-30 | M |
| 24 | Brit 2000 | M1960AV (9) | Bass | Middle | Treble | Presence | Marshall JCM2000 | M |
| 25 | Uber HiGain | UBER412 (16) | Bass | Middle | Treble | Presence | Bogner Überschall | M |
| 26 | AGL | AGLDB810 (25) | Bass | Middle | Treble | Mid Freq | Aguilar DB751 (bass) | M |
| 27 | MLD | MKB410 (31) | Bass | Middle | Treble | Mid Freq | Markbass (bass) | M |
| 28 | Optima Air | GJ15 (33) | Bass | Middle | Treble | — | Acoustic (Gibson J-15 body) | M |
| 29 | Stageman | MD45 (34) | Bass | Middle | Treble | — | Acoustic (Martin D-45 body) | M |

**Cab list (p[9] & 63)**

| Range | Cabs |
|---|---|
| 1–24 | JZ120, DR112, TR212, HIWIRE412, CALI112, A112, GB412, M1960AX, M1960AV, M1960TV, SLO412, FIREMAN412, RECT412, DIE412, MATCH212, UBER412, BS410, A212, M1960AHW, M1936, BUDDA112, Z212, SUPERVERB410, VIBROKING310 |
| 25–31 | AGL_DB810, AMP_SV212, AMP_SV410, AMP_SV810, BASSGUY410, EDEN410, MKB410 |
| 32–34 | G-HBIRD, G-J15, M-D45 |
| 35–54 | User IR 1–20 (flash `0x30d30000`, 0x3000 B each) |

C: H.

**Stock amps vs NAM slots**

| Question | Answer | C |
|---|---|---|
| Is NAM an amp model number? | No. V5 replaces the **amp node DSP** itself (`0x5460` hook). p[3] & 63 is ignored by the audio path but must be ≠ 0. | H |
| Can stock amps be used on V5? | No (r6). Seven models were also physically retired: 16, 12, 18, 9, 22, 13, 10. | H |
| What does a V5 slot change on recall? | The entire 128-B preset (from record @128), the model, FX A/B, and the listen state. NAM controls are p[27..32]; the marker is p[125..126]; p[127] is the record level. | H |
| What should the app show for node 3 on V5? | "NAM: <slot name>" plus 6 knobs. Hide the stock amp list. P3..P8 labels from §5 apply only to stock. | H |

---

## 6. V2 / V3 firmware mod specs

**Constraints that apply to every mod**

| Constraint | Value | C |
|---|---|---|
| CPU | GPT1 1 µs ticks; 166.7 µs per 8-sample block; fault at ≥ 150 ticks. NAM A2-Lite ≈ 30–40 %. | H |
| RAM | About 644 B free. A second NAM instance needs about 84 KB, i.e. SDRAM via SEMC (`0x80000000`; boot test `0x5956` suggests it is present) or a RAM remap. | M |
| Code | Reclaimed `.text` is full. Grow BANKCODE (to `0x303ac000`, ~4 KB left) or reclaim more retired-model code. | M |

| Mod | Firmware change | Protocol | Storage | Effort / risk | C |
|---|---|---|---|---|---|
| ~~Clipping indicator~~ | ✅ **Done in r23.** `mpp_output_protect` counts output samples with \|y\| ≥ 0.875; `mpp_probe_audio` counts NAM output > 1.0. 16 B in free STATE region at `0x2030ee98`. NP 112 = output clip count, NP 113 = NAM over-1.0 count, NP 114 = peak output level, NP 115 = worst-block count AND clears all four. Branchless hot path, +0.34% CPU per block. | App polls NP 112–114 every 500 ms; reading 115 resets the meter. | RAM only (16 B) | Done | H |
| **CPU proxy** | Already present: NP 8 (worst GPT ticks), NP 12 → 17/18 (DWT cycles). Add page 116 = smoothed load ‰ = EMA(ticks) × 1000 / 167, plus a reset of timer_max on read. | App polls every 500 ms: `load = np8 / 166.7` (peak), `np17 / (core_hz × 166.7e-6)` (last). core_hz is unverified, so prefer ticks. | RAM | Very low | H |
| **Parametric EQ** | New EQ type 5 in node 4: 4 bands × (freq, gain, Q) = 12 bytes = p[36..47] exactly. freq 0..100 → 20 Hz–20 kHz log; gain 0..100 → ±12 dB (50 = 0); Q 0..100 → 0.3–10 log. Biquads with coefficient smoothing; recompute only on change. Raise `valid_effects` EQ max to 5. | None new: CC 4 = 5, CC 31–42 live (stock CC path). Mute mask unchanged. | Preset bytes (saved by NS op2) | Low / low. CPU: 4 biquads × 2 ch × 8 samples ≈ 1–2 ticks | H |
| **NAM pedal slot** (capture used as a drive in front of the stock amp) | Option A (single NAM): per-preset flag (record extension word) makes node 3 call the **original stock amp body** through a trampoline at the displaced `0x5460` prologue, and run NAM at node 2 (EFX) instead. Only the 22 non-retired amps. Option B (dual NAM): needs SDRAM. | NF-style `'N','M'` (mode) message with CRC/nonce; NP page for mode | Record ext. @7844 'NM01' | A: medium (trampoline correctness, stock amp + NAM CPU unknown). B: high | M |
| **More NAM slots** | §4.5 | NS v2 | Flash per §4.5 | Medium | M |
| ~~Version identity~~ | ✅ Done in r23, **reverted in r24.** r23 hook at `0x1502c` injected `SPCNAM01` into version reply bytes [4..11]. This caused NUX app degraded mode (the app parses [4..11] as a build date; non-date strings → silent input + broken drums/loop). r24 returns the stock date `20241014`; NP page 1 bit 1 cleared (`0x7FD`). V5 detection uses NP page 0 (`NLK1`), which is unaffected. | App reads NP 1; bit 1 = 0 means stock version reply | — | Done | H |

---

## 7. Things the app must never do

| # | Never | Why | C |
|---|---|---|---|
| 1 | Send CC 29 or CC 30 on V5 | Corrupts p[33]/p[34] (stock preserve bytes since r9); NAM marker is now at p[125]/p[126], safe from these CCs | H |
| 2 | Send CC 23–28 above 96/24/24/24/100/96 on V5 r23 | **r23 only:** `valid()` fails, so all six NAM controls silently revert to defaults. Does not apply to r24+ (bass/mid/treble take 0–100 with 50 = flat; gain/out 97–100 clamped to 96) | H |
| 3 | Push a full cached preset after connect, reconnect or PC (Mightier `sendFullPresetSettings`) | Overwrites the V5 recall and may break the marker | H |
| 4 | Use SysEx 0x0B B (preset upload) on V5 | Clears the marker. It is also USB-only. | H |
| 5 | Treat 0x75 `30 slot` as a save on V5 | Writes EEPROM, which V5 recall ignores, so the edits are lost. Use NS op2. | H |
| 6 | Enable an empty V5 slot via CC 83, or PC to an empty slot | `mpp_bank_clear`, so the amp goes silent | H |
| 7 | Send 0x0D with anything other than 9 ids, or touch p[89]/p[99] | Shifts the order. V5 rejects it and falls back. | H |
| 8 | Send `F0 43 58 40…`, `F0 43 58 50…`, SysEx 0x70, or 0x75 `32` (factory reset) without explicit typed confirmation | Updater entry erases the boot flag (`0x3003d000`). Test mode, power off, factory reset (EEPROM + IR re-init). | H |
| 9 | Send `F0 4E 55 58…` | Reconfigures the BLE module (name, reset) | H |
| 10 | Assume NG/NV/NF/CC edits persist | Live RAM only until NS op2 | H |
| 11 | NS-save presets containing EFX 14, MOD 14, DLY 6 or cab > 34 | `valid_effects` → error 2. Block in the UI or warn. | H |
| 12 | Upload a non-A2-Lite `.nam` | COMMIT status 5, and the time is wasted. Validate on the phone first. | H |
| 13 | Forget `NA 01` after an upload, or expect sound while the tuner runs | NL disarms listening. NU refuses (err 3) while listening. | H |
| 14 | Fire N commands without waiting for the reply or a timeout, or interleave USB and BLE transfers | One receiver and one NR cache. Malformed frames give no reply. | H |
| 15 | Exceed ~3 kB/s on BLE, or send writes with no inter-write gap on Android | UART at 31,250 baud, 0x800 ring | H |
| 16 | Write bytes > 0x7F in any SysEx payload, or send unpacked binary in N messages | MIDI data must be 7-bit. pack7 is mandatory for NL/NS. | H |
| 17 | Rely on drums, looper, aux-in, input gate or the stock tuner on V5 r6 | Not called by `mpp_probe_audio` | H |
| 18 | Embed a `t3k_cs_` secret, store tokens outside the keychain, follow non-https or non-443 redirects, or forward `Authorization` cross-origin | TONE3000 security rules | H |
| 19 | Whitelist devices by exact BLE name only | New revisions fail silently | H |
| 20 | Use `preset.dart` offsets as they stand (125-B, master at 100), or `nam_protocol.dart` framing | Both are wrong versus the firmware (§0.1) | H |
| 21 | Use `flutter_blue_plus` | Commercial licence required. Use `flutter_reactive_ble`. | M |
| 22 | Offer "download model from amp" / "delete slot" on r6 | No such ops exist | H |

---

## 8. Remaining hardware unknowns

| # | Unknown | Why it matters | How to resolve | Blocks Phase 1–4? | C |
|---|---|---|---|---|---|
| U1 | Does the BLE module forward **multi-packet SysEx** app → amp (330-B NL frames, 51-B NF, 26-B NG)? | BLE NAM upload and every V5 write | Direct test: send NF read (14 B), then NG write (26 B), NS read (~33 B) and an NL HELLO (~38 B) at MTU 23 and 247. Watch NP 10 and the replies. | Phase 4 over BLE only. USB is a fallback. Phases 1–3: no | M |
| U2 | Max notification size amp → app (NL reply = **65 B, not paged**) | NL over BLE | Same test (HELLO reply). If it fails, V5 patch: route NL through `mpp_reply_send` | Phase 4 BLE only | M |
| U3 | Negotiated MTU and connection interval | Throughput (5–15 s estimate) | nRF Connect / Android HCI snoop log on connect | No | L |
| U4 | Exact NUX app connect sequence and unsolicited amp traffic on connect or PC (does the amp push dumps or 7E notifies?) | Re-sync logic, double-loading | **BLE capture** (Android HCI snoop) of the NUX MightyAmp app: connect, PC, edit, save | No (the Mightier sequence works) | M |
| U5 | Space type lists: are EFX 14, MOD 14 and DLY 6 real? | Model pickers; V5 validator | BLE capture of the NUX app selecting Touch Wah, Mono Octave and Phi Delay (CC 2/6/7 values), plus a listening test | No (hide 14/14/6 on V5) | L |
| U6 | CC range clamping in `0xefa2` descriptors | Out-of-range CC behaviour | RE of descriptor min/max at `0x20009408`, or a test (CC 13 = 127, then read 0C) | No | M |
| U7 | Version reply content on Space (date, product string) | Stock version display | Capture, or simply log the reply | No | M |
| U8 | Tail bytes 116–127 and 85–88 semantics | Round-trip only | BLE capture of the NUX app changing scenes, tempo and pedal assignment | No (preserve) | L |
| U9 | GEQ bytes 12–13 and the RC-pot frequency mapping | Speaker EQ labels | Capture of a NUX app speaker-EQ edit, plus a sweep measurement | No | M |
| U10 | Stock tuner CC streaming on Space (11/12/71/72) | Stock tuner UI | BLE capture with the NUX app tuner open | No (V5 uses NU) | M |
| U11 | Pairing/bonding requirement and reconnect without re-pairing | Reconnection UX | Test on iOS and Android | Phase 1 polish only | L |
| U12 | IRQ headroom on hardware with NAM + GEQ (emulation pinned ticks = 50) | Fault latch → silence | Read NP 8 and NP 4 on the amp while playing | Phase 2 meters only | M |
| U13 | RGB byte order and slot-colour mapping (FW table: red, dim yellow, green, blue, purple, teal, lavender ≠ app `BankColor`) | Bank colours in the UI | Look at the LED per slot | No | L |
| U14 | Whether the NUX app ever sends id 4 with msg[5] ≠ 1 (which would hit V5 handler A) | Coexistence | BLE capture (U4) | No | M |
| U15 | Absolute output level / ADC full-scale on hardware | Loudness of seeded slots | SPL / interface measurement | No | M |

**Verdict.** Phases 1–3 (scaffold, BLE, amp screen, patches) can proceed now over the stock-compatible protocol plus the V5 NP/NG/NF/NS commands, which are small frames. Phase 4 (NAM library and upload) can proceed **over USB** at once. Its BLE path is gated on U1/U2, which one hardware test session resolves without any capture. U4/U5 need one NUX-app BLE capture and refine the UI only.

---

Overall confidence: 63% of fields HIGH, 34% MEDIUM, 3% LOW
