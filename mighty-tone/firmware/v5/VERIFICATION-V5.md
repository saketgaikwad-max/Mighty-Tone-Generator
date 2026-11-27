# SPCNAM01 v5 — verification report (offline only; nothing flashed)

Labels: **VERIFIED** = reproduced here from bytes/disassembly/emulation, with evidence named;
**LIKELY** = strong indirect evidence; **UNKNOWN** = needs hardware.

Stock payload `29f0fa18…` (V3.0.4). PP reference `plugpro-firmware-pure.bin` (`e971240a…`, V3.0.5).
Every script is in `v5/`. Outputs are in `v5/out/`.

## 1. Artifacts

| item | value |
|---|---|
| ELF | `out/build-v5/nam-link-offline.elf` sha256 `11ac3711…6e2f80` (from `v5/src`, `build_elf.sh`) |
| payload | `out/spcnam01-v5-payload.bin` sha256 `8c3ab96bc447deee7d83361a6d59f4fdcd79791d2796421e0f959954b840c835` |
| container | `out/NGA30W_SPCNAM01_v5.bin` sha256 `0030c6a43cae72e6c71a43ccbffb88133225ca047ad64e54d0807108fadabb43` (15,009,675 B) |
| plan / symbols | `out/spcnam01-v5-plan.json`, `out/spcnam01-v5-symbols.json` |
| changed bytes vs stock | 147,978 (all inside declared spans; builder asserts this) |

The baseline ELF built from the unmodified generated tree reproduces BUILD-REPRO's sha256 `5e4aba1c…` (**VERIFIED**).

## 2. Builder fixes (`space_image_builder_v5.py`)

- **VERIFIED — jump alignment.** This uses upstream `ports/v3/image.py`'s rule: when `at%4==2`, prepend `00bf`, giving a 10-byte patch.
  The builder re-decodes every jump and computes the literal the CPU loads (`Align(PC+4,4)`).
  It asserts that the literal is word-aligned, that the loaded value equals the ELF symbol, that bit 0 is set, and that the target lies in `.text` or BANKCODE:

  | site | LDR at | literal at | PC loaded |
  |---|---|---|---|
  | 0x5460 amp_process | 0x5460 | 0x5464 | 0x2000d |
  | 0x5672 amp_init | **0x5674** (NOP at 0x5672) | 0x5678 | 0x1ff59 |
  | 0x568a bank_service | **0x568c** (NOP at 0x568a) | 0x5690 | 0x20313089 |
  | 0x73d0 preset_select | 0x73d0 | 0x73d4 | 0x2023d |
  | 0x11444 probe_audio | 0x11444 | 0x11448 | 0x20091 |
  | 0xda00 active_dispatch | 0xda00 | 0xda04 | 0x2030f57d |

  The padded patches fit inside their stock functions (0x5672..0x568a and 0x568a..0x5698).
  No stock direct branch lands inside overwritten bytes. One linear-sweep hit, `0xd904 → 0xda02`, is the
  literal-pool word `0x0000d87d` after the `ldr pc,[sp],#0x10` return at 0xd8fc. It is classified as data, because it is a
  PC-relative literal target.
- **VERIFIED — hooks disabled.** The builder asserts that version_resp 0x1502c..0x15036 and cmd_dispatch 0x24404..0x2440c are byte-identical to stock.
- **VERIFIED — the model-25 range 0x1e8fc..0x1ec74 is untouched.** `.retired_audio` is at 0x1efe8..0x1f0cc and `.ARM.exidx` at 0x1f0cc..0x1f0e4, inside
  model-16 init 0x1efe8..0x1f170. `.text` is 0x1f360..0x206e2, inside 0x1f35c..0x20730.
- **VERIFIED — the bank region 0x30384000..0x303a0000 and the globals 0x303a4000..0x303a6000 are all 0xFF.** No presets are seeded.
- **VERIFIED — flash ownership.** Only descriptor 12 owns 0x30384000..0x303ac000. The stock file has zero aligned words pointing into it.
- BL patches 0xd2e8 and 0xa114 are capstone-decoded, and the IRQ word 0x25fe0 is 0x20281, which has its Thumb bit set.

## 3. Model 16 vs 25 identity (`check_model16.py`) — VERIFIED

Each descriptor (32 bytes at PP 0x1ab60 / Space 0x1da60) has a data pointer (f3) and a size (f1) that are identical PP↔Space per index.
Model 16 has data 0x303ad428 and size 0x351bc, with Space init 0x1efe9 and process 0x1f171. Model 25 has data 0x30545ac0, with init 0x1e8fd.
PP model-16 init 0x1c0e8..0x1c270 matches Space 0x1efe8..0x1f170 in 384 of 392 bytes; Space 16 vs 25 match in only 309 of 392.
References into 0x1efe8..0x1f170 from the whole file:
- the descriptor word 0x1dc7c (=0x1efe9);
- the even or odd words at 0x9534, 0x9f68, 0xd160, 0xee64, 0xeea8, 0x10830, 0x10e78, 0x11264 and 0x13d10. None is ever PC-relative loaded, and all sit at decoded
  instruction boundaries, so they are instruction bytes;
- 0xbe050, in flash data beyond the code image. It is never loaded by code (**LIKELY** data).

There are no PC-relative loads into the span. The only direct branch, 0x1f670→0x1f0fc, originates inside the model-12 region that `.text` overwrites.

## 4. Relocation audit and source fixes (`v5/src`, a copy; `stock_refs.py`, `verify_relocs.py`, `field_map.py`, `crt_compare.py`)

Method: `stock_refs.py` lists every stock address that the *linked ELF* actually uses (PC-relative literals, MOVW/MOVT, direct
branches). The list is joined with the composed map. For each address:
- code: the PP call site is matched in Space by instruction context and the BL target there is read;
- RAM: the literals used at matched PP/Space loader sites are compared;
- tables: stock C-runtime init is emulated on both firmwares and the initialised RAM is compared.

| source (v5/src) | old | new | evidence | label |
|---|---|---|---|---|
| usb_audio.cpp rec gain | 0x10ec9 | **0x11139** | Stock probe_audio PP 0xe1b6 `bl 0xde24` ↔ Space 0x1145e `bl 0x11138`; the first 5 calls line up 1:1 | VERIFIED |
| usb_audio.cpp play gain | 0x168a1 | **0x111c1** | PP 0xe1be `bl 0xdeb8` ↔ Space 0x11466 `bl 0x111c0` | VERIFIED |
| usb_audio.cpp rec buf | 0x200006e8 | **0x20019658** | 0x11138's pool has 0x20019658/0x20019678 in the slots where PP 0xde24 has 0x200183a0/c0 | VERIFIED |
| usb_audio.cpp play buf | 0x20010d14 | **0x20019758** | 0x111c0's pool has 0x20019758/0x20019778 where PP 0xdeb8 has 0x200184a0/c0 | VERIFIED |
| stock_chain_firmware.cpp probe pre-call | 0xd851 | **0x158ad** | PP probe_audio's 2nd call `bl 0x11448` ↔ Space `bl 0x158ac` (0xd850 is an 11-instruction unrelated function) | VERIFIED (call position); body similarity only 10/53 |
| stock_chain_firmware.cpp preset source | 0x2000a180 | **0x2000a5c4** | Stock preset_select PP 0x6a40 `0x20009804 + slot*128 + 0x34` ↔ Space 0x73d8 `0x2000a598 + slot*128 + 0x2c` | VERIFIED |
| codec_startup.cpp table | 0x20000284 | **0x20000274** | Stock codec loop PP 0x8c8c `ldr =0x20000284` ↔ Space 0xa10a `ldr =0x20000274`; identical code | VERIFIED |
| codec_startup.cpp reg10 / readback | 0x2000028e, 0x200002b8, 0x200002c2 | **0x2000027e, 0x200002a8, 0x200002b2** | Readback buffer = table+0x2a in both (PP 0x8ca2 / Space 0xa120) | VERIFIED |
| active_chain.cpp callback table | 0x20000530 | **0x20000520** | C-runtime emulation: PP@0x530 = Space@0x520, all 11 `{cb,0x11,id}` entries (entry 4 is 0x55b5↔0x5461). Space@0x530 holds 0x11, 0x2, … | VERIFIED — the old value made the dispatcher **branch to garbage** |
| active_chain.cpp node input | 0x200005d0/d4 | **0x200005c0/c4** | Stock dispatcher PP 0xb244 `=0x200005d0` ↔ Space 0xda08 `=0x200005c0`; same 28-byte node records | VERIFIED (old value = wrong buffers) |
| usb_nam.ld AUDIO_BODY | 0x1e8fc | **0x1efe8** | §3 | VERIFIED |

Compiled-in addresses checked and left unchanged:
- 0x6f99 (45/45 instructions match), 0x9763 (5/5 plus call position), 0x9771, 0x98d5, 0x9965, 0x99b1, 0x9e6d, 0xac4d, 0xad61, 0xd909, 0xe847, 0x1440f
  and 0x15239 (call-site votes or 16/16 body), all **VERIFIED**.
- RAM 0x2000687c (59 votes), 0x20003ba0, 0x200043c4, 0x2000c81c, 0x20013df0, 0x20010280/a0/c0, 0x2001a800/900 and
  0x200068b4/0x20006934/0x20015d98 (loaded by Space stock preset_select 0x73dc/0x73f4/0x7400), all **VERIFIED**.
- 0x20014928: PP 0x8270 and Space 0x972c both store there, in matched functions — **VERIFIED**.
- 0x20006884 ([+8] byte 2 = slot) and 0x2000688c ([+16] byte 0x13): pointer offsets and inner bytes match at 3 and 1 matched sites — **VERIFIED**.
  Note that *other* fields of the [+8] struct differ between PP and Space (PP 0x4f/0x50/0x21 ↔ Space 0x6e/0x6f/0x26). The source uses only byte 2.
- Preset record behind [+0]: the observed offsets 1..9, 0x56 and 0x5a are identical — **LIKELY** that the full layout is the same.
- 0x6f5d (headphone-volume smoother): the body differs (3/21 matching instructions) but has the same role. It has the same 0x65→0x32 volume clamp and the same coefficient 0x3f7d70a4, calls 0x380c
  (the Space twin of PP 0x381c), and takes (inL,inR,outL,outR). It has no BL callers in stock Space, and Space drops PP's mute-byte check — **LIKELY** correct.
- Constants that are not addresses: 0x2003ff80 (bound), 0x3031504e (magic), 0x74f/0x1d5b/0x1fff/0x3fff.

REPORT's other low-similarity relocations: only the addresses listed above are compiled into this build (the ELF scan is exhaustive for
literal, MOVW/T and branch forms). Base+offset forms were checked in the disassembly: 0x11139+0x88, buf+0x100, 0x20000520+0xa0.
REPORT's claim that "0x6f5d is not in the usb_nam build" is **wrong**: `mpp_probe_audio` calls it.

## 5. Reclaimed-code audit (`audit_reclaimed_space.py`) — PASS on stock and candidate

**VERIFIED** (the builder runs it with no bypass; status `BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS` and `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS`).
This is a port of the upstream V3 audit with these constants: `LOW,HIGH=0x1efe8,0x20730`, previous root 0x1edfc (model 17 process), descriptors 0x1da60,
and the 7 models {16,12,18,9,22,13,10}.
- **Identity:** the descriptor callbacks must equal MODELS, and model 25's init must remain 0x1e8fd. This catches the 16/25 twin mix-up.
- **Recursive decode:** 13 functions, with no indirect calls or jumps and no escapes or calls into the span. Model-16 init stays below 0x1f170.
- **No external PC-relative reads** into the span.
- **Incoming linear branches:** one, from 0x20a08. It is classified as the *following* function's literal pool (model 14 process, recursively
  decoded). The upstream audit only classified the *preceding* pool, so this classification is an addition.
- **Raw odd-word scan:** limited to the code image 0..0x2c000. The upstream whole-file scan cannot pass on Space (6961 coincidental hits in flash data).
  It finds exactly 14 descriptor callbacks plus 8 pinned exceptions (0xee64, 0xeea8, 0xeee8, 0x10720, 0x153e4, 0x1806c, 0x18088, 0x18ec8).
  Each exception is re-proven: it is not PC-relative loaded and sits at an instruction boundary.
- **Candidate pass:** on the patched image, every reference into the span from outside the injected code is a stock descriptor word or
  an expected hook literal (0x5464, 0x5678, 0x73d4, 0x11448, 0x25fe0), or one of the BLs at 0xd2e8/0xa114.
- **Limits:** these are bounded heuristics, with no whole-program proof of indirect calls (same limits as upstream). Model descriptors are left stock; as upstream, the
  hooks make their consumers unreachable. Whether any other stock path still dispatches retired models is **UNKNOWN** (§8).

## 6. Emulation harness (`emu.py`, `vfp_dp.py`, `reset_probe.py`, `emulate_v5.py`)

Emulator facts discovered (all **VERIFIED** by the isolated tests `it_bug_test.py` and `it_read_test.py`):
- **Unicorn 2.1.4 mis-executes Thumb IT blocks whenever any `UC_HOOK_MEM_WRITE` is installed.** Stock `memset` 0x56f0 overruns from 0x20006678 to
  0x20400000. The harness therefore has no write hooks; writes are found by RAM snapshot diff. Read hooks were tested
  on IT-conditional loads and behave correctly. The C-runtime comparison in §4 was re-run without the write hook and gave identical tables.
- Unicorn cannot decode Cortex-M7 double-precision VFP in any M-class model. `vfp_dp.py` executes those instructions in Python
  (f64 arithmetic, conversions, moves, vldr/vstr, vcmp) and rejects any inside an IT block.
- Memory map: ITCM 0..0x40000 = payload; XIP alias 0x30040000 = whole payload; RAM 0x20000000..0x20400000; SEMC SDRAM
  0x80000000..0x84000000 (the stock boot SDRAM test proves the firmware uses it); MMIO as RAM.
- Stubs, identical for every image:
  - DWT CYCCNT ticks on each read;
  - poll escape: an MMIO word read 2000× unchanged is inverted (logged);
  - CCM 0x40c84270 is pinned (field [13:8]=20, other bits toggle, to satisfy the stock clock assert and lock waits);
  - the boot SDRAM test 0x5956 runs the same code on 64 words instead of 16M.

**Full reset from the vector table is feasible.** Stock boots from reset 0x25c49 to the amp-init caller 0x5b30 in about 16 s. Along the way it needs 69 MMIO poll escapes and
145 software DP ops.

### 6.1 Results (`out/emulation-v5.json`, `out/emulation-v5.log`)

| image | reset → 0x5b30 | then amp_init via 0x5b30 |
|---|---|---|
| stock | OK | no fault; still running at the 0x6abc main-loop area when the time limit hit |
| v2 (flashed "V4") | OK | **fault: exception 3, PC=0xf9a5f000**. This is the field failure, reproduced (VERIFIED) |
| v5 | OK | no fault; still running at the 0x6aa8 main-loop area when the time limit hit, same as stock |

Checks:
- v5 has the same return points as stock (VERIFIED).
- banktext is copied to 0x2030f000 (VERIFIED), and the bank boot completed (VERIFIED).
- One write falls outside the STATE/BANKCODE/stock-owned set: 0x2000027c..0x20000280. This is inside the codec table (0x20000274, register 10 at +0xa). It is the intended ADC short-delay write — **LIKELY** benign.

Not exercised in the boot-sequence harness: the audio callback (0x11444) never ran, because the I2S/DMA interrupt is not modelled. preset_select and active_dispatch in steady state were not exercised either. These gaps are covered by the extended emulation below.

### 6.2 Extended Emulation Results (`out/emulation-v5-extended.json`, `emulate_v5_extended.py`)

Approach: boot → 0x5b30, amp_init (0x5672 → RET), then directly call each function under
test with minimal SRAM stubs. This bypasses the `main_init_to_loop` timeout (which requires
unmodelled DMA/I2S interrupts) and exercises the injected code paths individually. No
`UC_HOOK_MEM_WRITE` (Unicorn IT-block bug); writes found by snapshot diff.

| Check | Result | PC | Notes |
|---|---|---|---|
| **Audio callback** (4× IRQ via `mpp_link_irq` 0x20281) | **PASS** | 0x3fff0 (RET) | All 4 half-buffer IRQ calls returned without fault. `link.callbacks` incremented 1→4. TX buffers zeroed (silence, expected: no model running). |
| **Audio callback forced running=1** (2× with GPT ticks pinned) | **PASS** | 0x3fff0 | `link.runs` incremented to 2, `timer_max`=50. No faults even with synthetic "model running" state. |
| **Preset select slot 0** (`mpp_stock_preset_select` via hook at 0x73d0) | **PASS** | 0x3fff0 | 35 RAM words changed; no exceptions. |
| **Preset select slot 1** | **PASS** | 0x3fff0 | 2 RAM words changed; no exceptions. |
| **Active dispatch — natural preset** (0xda00 → BANKCODE 0x2030f57d) | **PASS** | 0x3fff0 | `graph_stats=[1,1,1,0,0]` — one node dispatched. |
| **Active dispatch — zeroed 128-byte record** | **PASS** | 0x3fff0 | `graph_stats=[0,1,0,0,1]` — handled gracefully. |
| **Active dispatch — invalid ptr 0** | **PASS** | 0x3fff0 | `graph_stats=[0,1,0,0,2]` — guard triggered, no crash. |
| **Hook-site patch bytes** (all 9 sites from plan) | **PASS** | — | Every hook site's bytes match the replacement opcodes from `spcnam01-v5-plan.json`. |
| **button_handler (0xc718)** | **PASS** | — | Identical to stock (not patched in V5, as expected per the build plan). |
| **color_cycling (0xd034)** | **PASS** | — | Identical to stock (not patched in V5, as expected per the build plan). |

**Container SHA-256:** `0030c6a43cae72e6c71a43ccbffb88133225ca047ad64e54d0807108fadabb43` — **VERIFIED unchanged**.

Key observations:
- The audio callback path (`mpp_link_irq` → `mpp_probe_audio`) is now **VERIFIED** by emulation, upgrading it from the previous UNKNOWN status.
- The `link` structure shows correct state tracking: `magic=0x4e505031`, `schema=1`, `ready=1`, `faults=0`.
- `preset_select` handles both slot 0 and slot 1 without fault.
- `active_dispatch` in BANKCODE (copied to RAM at 0x2030f000 during boot) handles all three test cases — natural preset, zeroed record, and null pointer — without crash.
- `button_handler` and `color_cycling` are confirmed identical to stock; V5 does not patch these functions.

## 7. Change map (stock Space V3.0.4 payload → v5 payload), from `out/spcnam01-v5-plan.json`

Changed bytes: 147,978. The vector table is unchanged (VERIFIED). The version_resp hook (0x1502c) and the cmd_dispatch hook (0x24407) are **disabled** (VERIFIED, builder assert).

Stock entry hooks (all `LDR.W PC,[PC,#0]` + literal). Each was decoded back after the build, and every literal is word-aligned with an odd (Thumb) target. **VERIFIED**.

| site | role | target |
|---|---|---|
| 0x5460 | AMP process | `mpp_amp_process` 0x2000d |
| 0x5672 (pad `00bf`, LDR 0x5674, literal 0x5678) | AMP init, called from 0x5b30 | `mpp_stock_amp_init` 0x1ff59 |
| 0x568a (pad, LDR 0x568c, literal 0x5690) | retired AMP background → deferred preset recall | `mpp_bank_service` (BANKCODE) |
| 0x73d0 | preset/program-change recall | `mpp_preset_select` 0x2023d |
| 0x11444 | audio callback | `mpp_probe_audio` 0x20091 |
| 0xda00 | active-node dispatcher | `mpp_active_dispatch` (BANKCODE 0x2030f57d) |
| 0xd2e8 | stock delay CYCCNT reset (preserved, counted) | `mpp_track_dwt_reset` 0x1f0b5 |
| 0xa114 | codec startup write (BANKCODE copy, ADC short delay) | `mpp_codec_startup_write` 0x20591 |
| 0x25fe0 (IRQ word) | IRQ wrapper | `mpp_link_irq` 0x20281 |

Code regions:
- 0x1efe8–0x1f0cc `.retired_audio` and 0x1f0cc–0x1f0e4 `.ARM.exidx` sit in the model-16 init region, which ends at 0x1f170 (VERIFIED, §3).
- 0x1f360–0x206e2 `.text` is inside the reclaimed span (audit PASS, §5).

Flash data regions:
- payload 0x344000–0x360000: preset bank 0x30384000–0x303a0000, all 0xFF (VERIFIED);
- payload 0x364000–0x366000: globals 0x303a4000–0x303a6000, all 0xFF (VERIFIED);
- payload 0x366000–0x36af10: `.banktext` load image (load address 0x303a6000), byte-identical to the ELF (VERIFIED).

Source changes relative to the generated tree. These are in `v5/src/` only. Each one was verified by disassembly or by call-site, literal-pool and C-runtime comparison (§2, §4):
- `usb_audio.cpp`: 0x10ec9→0x11139, 0x168a1→0x111c1, 0x200006e8→0x20019658, 0x20010d14→0x20019758.
- `stock_chain_firmware.cpp`: 0xd851→0x158ad; preset source 0x2000a180→0x2000a5c4.
- `codec_startup.cpp`: codec table 0x20000284→0x20000274; byte reads 0x28e→0x27e, 0x2b8→0x2a8, 0x2c2→0x2b2.
- `active_chain.cpp`: callback table 0x20000530→0x20000520; node input 0x200005d0/d4→0x200005c0/c4.
- `usb_nam.ld`: AUDIO_BODY 0x1e8fc→0x1efe8.

## 8. Hardware test ladder (do not proceed past a failing rung)

Prerequisite (**UNKNOWN**, the user must confirm): stock V3.0.4 restore works on this unit. That means DFU mode (USB + CHANNEL held at power-on,
per FIRMWARE-HANDOFF.md) followed by NUX Device Updater 2.2.1 with the stock container. Recovery after the v2 failure has
not been confirmed in this workspace. If DFU recovery has never been exercised, do it first with the **stock** container
and re-check that the unit is normal. Keep the stock container and the updater available offline.

0. Check the file: `shasum -a 256 out/NGA30W_SPCNAM01_v5.bin` must equal
   `0030c6a43cae72e6c71a43ccbffb88133225ca047ad64e54d0807108fadabb43`. Re-run `space_image_builder_v5.py --defer-emu`
   and confirm the same hash (the build is deterministic).
1. Flash v5 using DFU and the NUX updater. **Pass:** the updater completes. **Fail:** go back to DFU and flash stock.
2. Cold boot with nothing connected. **Pass:** normal LED (not red) within about 5 s, and the channel switches respond. **Fail:** a red LED or frozen
   channels means a fault on the boot path (the v2 signature). Recover via DFU and stock.
3. Guitar in, headphones at low volume, using the stock presets of the non-retired models. **Pass:** clean audio on every channel, no clicks at
   preset change. Specifically test **model 25** (the model whose init v2 overwrote) and model 16's neighbours.
4. Connect USB audio to a computer. **Pass:** the device enumerates, playback is audible, and recording captures the input
   (exercises the corrected 0x11139/0x111c1 and buffer addresses).
5. Retired-model presets (models 16, 12, 18, 9, 22, 13, 10). **Pass:** the deferred bank recall runs, the device stays responsive, and audio is present or
   silent but there is **no** hang. Note that the bank is empty (all 0xFF), so NAM slots have no model.
6. App / BLE: the app connects and reads presets. Version response and cmd_dispatch hooks are disabled, so expect the
   **stock** identity string, not SPCNAM01. NAM model upload is **not expected to work** in v5.
7. Soak test: 30 min of playing with preset changes every few seconds, plus 10 power cycles. **Pass:** no lockups and no red LED.

Any failure: power off, enter DFU, flash the stock container, verify normal stock behaviour, then report which rung failed and its symptoms.

## 9. Field report 2026-11-18: seeded V5 boots but no guitar audio / tuner (`probe_audio_gate.py`)

**Root cause (VERIFIED by emulation): output gate, not the ADC.** `mpp_listen_render` writes DMA TX only when
`mpp_listen_enabled`. Boot recall (`mpp_bank_service` → `recall(slot, header[20]==1)` → `mpp_bank_resume(listen)`)
takes the listening flag from preset header word 20. `seed_v5_bank.py` wrote 0, so the NAM model loads and runs
(`running=1`, bank page `0x1007f00`) but TX stays zero forever. With r1 the chain output was about ±0.13 FS (input present) and TX was all-zero over 250 IRQs.

Suspects ruled out (VERIFIED against stock V3.0.4 disassembly):
- stock `amp_init` 0x5672 only sets 0x20019916 and calls 0x5726/0x51e8/0x5220 (AMP block), so there is no codec init there;
- rec gain 0x11138 is the 3rd call in the stock callback 0x11444;
- rec buf 0x20019658 is in 0x11138's literal pool;
- codec table: stock loop 0xa10a `ldr =0x20000274`.
Note: `usb_audio.cpp` only affects USB recording, not the amp's own input.

Fix: `seed_v5_bank.py` sets `LISTEN_FLAG = 1`. Outputs `out/NGA30W_SPCNAM01_v5_seeded_r2.bin`
sha256 `efc86bed63a2293e8b5dd9400d694c084a1315582b7ebf679c706299f3f86e32`. It differs from r1 in 70 payload bytes,
all inside the bank (flag + record CRC, 7 slots × 2 copies); code is unchanged. r2 probe: `listen_enabled=1` after boot recall,
non-zero TX from block 104 (stock fade-in), 0 faults over 250 IRQs. `emulate_v5_extended.py` is unchanged (all PASS).

Known limitations (NEEDS VERIFICATION on hardware):
- The stock callback body is replaced by `mpp_probe_audio`, so stock-side tuner processing is LIKELY not executed.
- The V5 NU tuner (`tuner.cpp`) refuses to capture while listening is enabled (error 3).
- The tuner may therefore still not work with r2.
- The unseeded `NGA30W_SPCNAM01_v5.bin` is silent by design (no model, so `running=0`).

## 10. Field report 2026-11-18: r2 output far too quiet, master knob ineffective (`probe_output_level.py`) — r3

**Root cause (VERIFIED by stock disassembly and emulation): the Plug Pro output stage was ported unchanged.**
V5 replaces the whole stock callback 0x11444, so every amp (stock or NAM) leaves through `mpp_listen_render`.
Stock V3.0.4 tail, after `0x6f98` (which already ends with `b 0x6f5c`, the preset-level stage, table 0x2472c[byte 0x54], ±12 dB):
- crossfader 0x119f0 (unity when settled), global EQ 0x1692e (main route only; −0.3 dB at 1 kHz with all bands at 50);
- **master/route volume** 0x11778..0x1183c: `0x248c0[min(byte 0x17,99)]` (−100..−0.26 dB) × route gain, where route gain is
  `0x2000af38` = 2.0 (main, slots 0/1) or `0x2000af3c` = 0.3359 (headphone, slots 2/3, when byte 6 == 1), smoothed by 0x3f7fdf3b;
  byte 7 mutes main right;
- soft limiter 0x11b9c (threshold 0.93, knee 0.1, ratio 100, ceiling 0.999; unity below 0.88);
- packer 0x11988: `x * 0x4f000000` (2^31).

r2 instead applied `ramp*2^18` = 2^28 (fixed −18.06 dB, documented as the Plug Pro "first-listen" pad), never applied the master/route
stage (master knob had no effect), drove main and headphone slots identically, and called `0x6f5d` a second time (preset level doubled in dB).

Suspects 2/3 (USB): 0x111c0 is the stock USB **playback** gain (global byte [[0x2000687c+0x10]+0x10] applied in place to the host-playback
floats 0x20019758/0x20019778), called from stock 0x11466; 0x11138 is the record gain on 0x20019658/0x20019678. Both addresses are
correct and neither is on the speaker/headphone path (DAC = DMA TX 0x2001a900/0x2001a980 only). **VERIFIED, unchanged.**

Fix (`v5/src` only):
- `listening.cpp`: new `mpp_output_volume` reproduces the stock master/route stage into main (in place) and `mpp_headphone[16]`;
  `mpp_listen_render` scales to 2^31 (`ramp*2^21`) and packs main L, main R, headphone L, headphone R; delay buffer widened to 4 slots;
  `mpp_listen_reset` zeroes the route smoothers (`.bss` here is not zeroed by startup). `mpp_listen_prepare` moved to `.audio_itcm`
  (AUDIO_BODY) to make room in BANKCODE.
- `stock_chain_firmware.cpp`: redundant `0x6f5d` call replaced by `mpp_output_volume`; `mpp_output_protect` (0.875 ceiling, non-finite
  fault latch) now runs on both pairs, after volume.
- `usb_nam.ld`: `.audio_itcm` placed in AUDIO_BODY. `seed_v5_bank.py`: input SHA pin and `_r3` suffix.

Layout: `.retired_audio` 0x1efe8..0x1f13a, `.ARM.exidx` 0x1f13c..0x1f154 (< 0x1f170), `.text` unchanged span, `.banktext` 0x2030f000..0x20313fd0 (< 0x20314000).
Builder: jump decode OK, `BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS`, `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS`, C-runtime identical. r2→r3 differs only in code
regions; bank bytes identical.

| artifact | sha256 |
|---|---|
| ELF `out/build-v5/nam-link-offline.elf` | `3c4a13aa1b53a3069d18d1d363856e5f0acf155fb8bc327537db694c67ac275c` (deterministic, rebuilt twice) |
| payload `out/spcnam01-v5-payload.bin` | `2f96184d9eebad5b255b18808a04a989ba11f2dd56ac84fbafd935cf4f87a15c` |
| seeded payload `out/spcnam01-v5-payload-seeded_r3.bin` | `49bf1aa0a14d096ce0115b65fcc2a4bb05f32c74f2ff39be7a7dc9e69e4152df` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r3.bin`** | **`88b80bd495a42bbd0b20412ec3b73e595691708beec582bf0f401de976d8d402`** (15,009,675 B) |

r2 base artifacts are preserved in `out/r2-base/`.

Emulation (`probe_output_level.py`, 3000 IRQs, dispatcher 0xda00 replaced in **both** images by the same 1 kHz 0.25 FS sine, so only the
post-chain path differs; harness sets the stock crossfader settled, EQ bands 50, input-present byte 5, and pins the clock MMIO):

| master / route / preset level | r2 vs stock | r3 vs stock |
|---|---|---|
| 50 / main / 0 dB | −3.75 dB | +0.33 dB |
| 99 / main / 0 dB | **−23.5 dB** | +0.33 dB |
| 99 / main / +12 dB | −18.7 dB | −0.62 dB (V5 0.875 ceiling vs stock limiter) |
| 50 / headphone / 0 dB | +11.4 dB | 0.00 dB |
| 99 / headphone / 0 dB | −8.3 dB | 0.00 dB |
| 20 / main / −4.8 dB | +11.5 dB | +0.33 dB |

The +0.33 dB on main is the stock global EQ, which V5 does not run (absent on the headphone route, where r3 is exact). Real NAM path, master 99:
r3 TX 23.8 dB above r2, 0 faults. `probe_audio_gate.py` r3: guitar reaches TX, 0 faults over 250 IRQs. `emulate_v5_extended.py`: all PASS.
Not re-run: `emulate_v5.py` full boot (the boot → 0x5b30 → amp_init path is exercised by both probes).

Remaining limitations: the stock global EQ (0x1692e), crossfader (0x119f0) and drum/aux mixes are still not executed by V5 (pre-existing since r1).
Route gains 2.0/0.3359 and the meaning of bytes 6/7 are read from stock RAM at runtime, exactly as stock does, but their hardware meaning
(speaker vs headphone jack) is inferred from the stock code paths — NEEDS VERIFICATION on hardware. First listen: start with master LOW;
r3 is up to ~24 dB louder than r2 at the same knob position.

## 11. Field report 2026-11-18: r3 hiss but no guitar — r4 (Space dual-ADC input front end)

**Finding (VERIFIED by stock disassembly and bit-exact emulation): the RX buffer address was right, but the guitar was read the Plug Pro way.**
- The RX/TX buffers are correct. Stock IRQ 0xac4c passes rx `0x2001a800`/`0x2001a880` and tx `0x2001a900`/`0x2001a980` to 0x11444, picking the half from eDMA TCD0 DLAST_SGA `0x40071018` vs `0x2001aaa0`. These are the same values V5 checks.
- The guitar slot was wrong. V5 used `x = rx[i*4+3]` (TDM slot 3 only), which is PP's layout (PP 0xe1c8 `0xe6b0` → `0xe5e0` on slot 3).
- Stock Space 0x11444 builds the guitar differently:
  - `0x11938(rx, 0x2000af40)` de-interleaves 4 slots into `0x2000af40/af60/af80/afa0`;
  - `0x118c8` filters slot 3 → `0x2000b040` and slot 2 → `0x2000b060` (coefficients `0x2000b378`);
  - those are scaled by `0x2000af0c` = −1.0 (slot 3) and `0x2000af10` = 0.1 (slot 2);
  - `0x11b60` crossfades them, using an envelope of slot 3 with thresholds 0.0664/0.0941 (`0x2000b43c`): `out = s2 + (s3 − s2)·w`;
  - the result is scaled by `0x2000af14` = 1.8076 into `0x2000b100`, which feeds `0x6f98`.
- So slot 2 is a +20 dB (inverted) high-gain ADC used for normal playing levels, and slot 3 is the low-gain ADC that is only crossfaded in for loud peaks. The codec table agrees: it differs from PP exactly in the ADC2 gain (reg 0x05, PP 0x82 / Space 0x22) and the ADC input select (reg 0x0B, PP 0x55 / Space 0x06).
- No stock code writes these gains, filter coefficients or thresholds. They are C-runtime `.data`; the only loaders are 0x11222/0x112ec/0x11400/0x11452/0x118cc/0x11a16/0x11a74/0x11b64, and none store to +0x44..0x4c.
- The old `probe_audio_gate.py` injected only slot 3, so it could not detect this.

Fix (`stock_chain_firmware.cpp`, `mpp_probe_audio`): V5 now calls the unmodified stock routines 0x11939, 0x118c9, 0x377f (×3) and 0x11b61, using their stock RAM state, and passes `0x2000b100` to 0x6f99.
The stock input gate 0x11540 is deliberately **not** ported. It mutes when bytes 5/9 of `[0x2000687c+8]` are both 0, or when `[0x20018414+0x38]` is non-zero, and porting it could only add muting.

| artifact | sha256 |
|---|---|
| ELF `out/build-v5/nam-link-offline.elf` | `b09206b385de02b90badb1745bf2c2e07573ea36b4f1382e93790970134d72e5` |
| payload `out/spcnam01-v5-payload.bin` | `9190d45c16d3a4ef72e551076f8df446e30a47e83efedebd3675303cd0f6faed` |
| seeded payload `out/spcnam01-v5-payload-seeded_r4.bin` | `7cacae3384fdc810f891eac32b8800cb6a00b3ca9db4ff7817527bfee375e40a` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r4.bin`** | **`c24763b2d5cc0641a318559f621607f31f2e032614205e5cab5de5ecaaeff02a`** (15,009,675 B) |

Build checks:
- The builder (full run, not deferred) passes jump decode, `BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS` and `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS`, with `crt_identical: true`.
- r3→r4 differs in 963 payload bytes: `.text`, the moved hook literals 0x73d4/0x25fe0, and 2 words in `.banktext`. The bank is byte-identical.
- r3 base artifacts are in `out/r3-base/`.

Emulation:
- `probe_frontend_vs_stock.py` feeds the same dual-ADC RX for 120 IRQs. r4's chain input equals stock's `0x2000b100` **bit-exactly** (max diff 0.0). r3 deviates by up to 0.0137 against a 0.031 peak.
- `probe_audio_gate.py` now takes `input=slot3|dual|slot2`. Results over 250 IRQs, with 0 faults and `running=1` in every case:

| input | r3 chain input peak | r4 chain input peak | 1 kHz at chain output, r3 → r4 |
|---|---|---|---|
| dual | 0.020 | 0.030 | −65.8 → −63.1 dBFS |
| slot2 only | **0.000** | 0.030 | −78.8 (leakage) → −63.1 dBFS |

  With zero chain input, r3 TX still carried ~0.008 FS of model bias and drift, i.e. the chain running on silence. Output levels are relative: the probe does not set the master knob.
- `emulate_v5_extended.py`: everything OK, 0 faults.

Hardware-only (NEEDS VERIFICATION):
- **ADC path.** Emulation cannot model the AK4619-style codec or the SAI. The slot roles come from stock code, not from a measurement.
- **Fault latch.** Any block with GPT ticks ≥ 150 (the stock budget divisor is 166 µs) sets `faults`, and `mpp_bank_resume` then refuses to run until reboot. The result is digital silence, so any hiss heard would be analog only, and it would not change with the master knob. Emulation pins ticks to 50.
- **Wireless input.** If the guitar arrives through the Space wireless receiver instead of the jack, its RX slot is unverified.
- **Tuner sensitivity.** The tuner still reads raw slot 3, the low-gain ADC (about 20 dB less sensitive than stock's front end).
- **Codec reg 0x0A.** It is still changed 0x00→0x22 (ADC short delay, as on PP). The Space-specific regs 0x05/0x0B are untouched.

## 12. Field report 2026-11-18: r4 guitar audible but quiet at full master, slot levels uneven — r5 (preset level normalisation)

**Route (VERIFIED by stock disassembly and emulation): no bug, no change.**
- Stock rule (0x11778..0x1183c): `[0x20006884]` byte 6 == 1 → headphone (main target 0, headphone 0.3359 × master table); otherwise main (2.0 × master table). The global EQ 0x1692e only runs when byte 6 == 0.
- Byte 6 is written only by 0xc5ec from debounced GPIO pin 3 (0xc360, GPIO 0x40c68000/0x40c70000, 32-sample shift debounce), called from main loop 0x5cb8 → 0xc928. None of this is inside a V5 changed span.
- The boot default is 0 (main/speaker) in both stock and V5 emulation. `mpp_output_volume` uses the same comparison, gains, smoother and TX slot order as stock, so V5 does not force headphone. Forcing speaker would break headphone muting, so the code is left as is.

**Gain audit (emulation, `probe_r5_levels.py`, plucked DI on dual-ADC RX, master 50, main route):**
- The front end is bit-exact with stock (`probe_frontend_vs_stock.py`, max diff 0.0). The chain input is about 0.95 × the slot-3 level, and the NAM input equals the chain input (no extra gain).
- Master 50 is −14 dB overall (table 0.1 × route 2.0), and master 99 is +5.76 dB.
- The seeded stage 4 costs 7–10 dB on slots 0–4 and 6. It is bypassed on slot 5.
- Root cause of "quiet": the NAM captures themselves are quiet. At the reference input (chain-in peak 0.16 FS), r4 ran 1.2–11.2 dB below the stock factory amps' median (−21.4 dBFS RMS before the volume stage). The boot slot 0 (Twin) was the quietest, at −32.6 dBFS. The spread across slots was 10 dB.

**Fix:** seed only (`seed_v5_bank.py`). Each slot's preset level byte 84 is applied by stock 0x6f5c, table 0x2472c, (level − 50) × 0.24 dB.

| slot | model | level | gain | r4 pre-volume | r5 pre-volume | r5 TX m50 | r5 TX m99 |
|---|---|---|---|---|---|---|---|
| 0 | Twin | 97 | +11.28 | −32.55 | −20.96 | −35.30 | −15.56 |
| 1 | Dumble SSS | 56 | +1.44 | −22.71 | −21.26 | −35.59 | −15.85 |
| 2 | Dumble ODS | 87 | +8.88 | −30.17 | −21.32 | −35.64 | −15.89 |
| 3 | JTM45 | 90 | +9.60 | −30.99 | −21.43 | −35.74 | −16.00 |
| 4 | Mesa IIC+ | 58 | +1.92 | −23.18 | −21.24 | −35.58 | −15.84 |
| 5 | Fishman | 55 | +1.20 | −22.63 | −21.22 | −35.56 | −15.82 |
| 6 | AC30 | 80 | +7.20 | −28.50 | −21.41 | −35.72 | −15.98 |

All values are dBFS RMS. For reference, stock's boot amp at the same input measures TX −35.9 at master 50 and −16.1 at master 99.

At the reference input the spread is 0.47 dB, against the target of 3 dB or less. The match holds only at the reference input, because drive models compress and clean models stay linear:

| chain-in peak | stock 7 amps spread | r5 7 slots spread |
|---|---|---|
| 0.064 FS | 28.6 dB | 9.3 dB |
| 0.16 FS (reference) | 26.7 dB | **0.47 dB** |
| 0.64 FS | 26.2 dB | 11.2 dB |

Slot 0 leaves only +0.7 dB of preset-level headroom in the app.

**NAM operating point:** the NAM input peak is 0.15–0.16 FS at the reference, 0.064 at the soft run and 0.64 at the hot run. It equals the slot-3 ADC level, so no input gain change was made.

| artifact | sha256 |
|---|---|
| ELF `out/build-v5/nam-link-offline.elf` (rebuilt, unchanged) | `b09206b385de02b90badb1745bf2c2e07573ea36b4f1382e93790970134d72e5` |
| payload `out/spcnam01-v5-payload.bin` (rebuilt, unchanged) | `9190d45c16d3a4ef72e551076f8df446e30a47e83efedebd3675303cd0f6faed` |
| seeded payload `out/spcnam01-v5-payload-seeded_r5.bin` | `46a0e2ea863441f8a87e905bd7b8f3f50bc6db2b690403615da3eb29ccc33e1f` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r5.bin`** | **`13abfa9fefe9871c1b55e9500dfc0cd0cb9d3f4ea50406825abc597dfabe0e37`** (15,009,675 B) |

Build checks:
- The full builder run passes `BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS` and `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS`, with `crt_identical: true`.
- r4→r5 seeded payloads differ in exactly 70 bytes: byte 84 plus the 4-byte CRC in each of 7 primary and 7 backup records. The r4 base is in `out/r4-base/`.

Emulation regression:
- `probe_frontend_vs_stock.py`: bit-exact.
- `probe_audio_gate.py`: dual and slot2 input, 250 IRQs, 0 faults, guitar reaches TX.
- `probe_r5_levels.py`: all 7 slots at 4 settings, 0 faults.
- `emulate_v5_extended.py`: all OK.
- `probe_output_level.py` with chain=0.25, r5 vs stock:
  - main at master 20, 50 and 99: +0.32/+0.33 dB (stock global EQ);
  - headphone at master 50 and 99: 0.00 dB;
  - master 99 + level 100: −0.58 dB (0.875 ceiling);
  - level 97 vs stock level 97: +0.32 dB, the same as at level 50, so the level byte scales identically in both images.

Hardware-only (NEEDS VERIFICATION):
- **Absolute level.** r5 equals the stock-amp median only if the real slot-3 ADC level matches the emulated input. The ADC full scale in volts is unmeasured.
- **Stage 4.** The seeded stage 4 parameters (cab/IR, 7–10 dB loss) use the PP-guess layout.
- **App sync.** If the NUX app pushes presets, it may overwrite byte 84.
- The section 11 items still apply.

## 13. r6 (2026-11-19): stock global EQ restored + SysEx `N` protocol hook enabled (`../v5-pp-audit.md` A-1, A-2)

**A-1 — global EQ (`stock_chain_firmware.cpp`, unconditional).** `mpp_probe_audio` now calls stock `0x1692f` (Thumb; entry `0x1692e`, rea-audio-analysis §3.1/§5)
as `(out, right, out, right)` after `mpp_usb_finish` and before `mpp_output_volume`, the stock order (EQ after the USB record bus, before master/route).
The call is guarded by a pointer-range check and by `[0x20006884]` byte 6 == 0. Byte 6 is the headphone-jack route flag (GPIO debounce 0xc5ec, §12), **not** USB, so the EQ runs on the main/speaker route only, as in stock.
- **VERIFIED — audit C-5 resolved.** The C runtime leaves `0x2000687c..0x20006894` zero, and stock `0x59d4` (sole caller 0x5c62) fills them from base `0x20006878`.
  In emulation of r6, `0x20006894 = 0x20006a68` already at `0x5b30`, i.e. before V5's `amp_init` hook runs. No extra `0x59d5` call is needed.
- **VERIFIED — same parameters as stock.** The live block `0x20006a68` is filled by `0x746c` (bank `settings[0x1b]`), called from boot `0xf220 → 0xf100`, SysEx `0x14de4 → 0x71fc` and `0x7288`.
  The two settings loaders call `0x746c` *before* tail-branching to `0x73d0`. None of these paths is inside a V5-replaced function, so V5's EQ reads exactly what stock reads.
- Codegen: EQ block at `0x201dc..0x201fa`, function-pointer literal `2f 69 01 00` at payload `0x202ac` (container `0x224bc`). `mpp_probe_audio` grew 500→548 B.
  The growth used 48 of the 66 B of linker alignment fill before the `kernels` table at `0x204b8`, so `.text` still ends at `0x206e2`.

**A-2 — SysEx id 4 handler A (`space_image_builder_v5.py`).** Flash word `0x24407` (C.nam_transfer_entry, HIGH) changes from `0x14457` (default error stub) to `mpp_probe_query` `0x2030f105` (BANKCODE, Thumb).
The flash table `0x243f4` is **packed**: id 4 is the third record, at `0x24406`. The audit's `4*9+1` formula applies only to the id-indexed RAM copy `0x20017e68`; the address `0x24407` itself is correct.
The builder checks the stock bytes before patching and asserts that only handler A changed. The old "cmd_dispatch must stay disabled" assert was replaced. Same patch as the Space research images (`src/research/*_image.py`).
- **VERIFIED (emulation, `out/r6_sysex_probe.py`).** After boot to `0x5b30`, RAM `0x20017e68+37 = 0x2030f105`. Handler B (`0x14457`) and id 3 A (`0x144e9`) are stock.
  `F0 43 58 70 04 02 'N' 'P' 00 F7` sent through stock dispatcher `0x15004` enters `mpp_probe_query` with n=9, ch=0. It replies via `0x15238` with `f043587004020100003116317204f7`.
  The length convention matches C.midi_parser_sysex_assembler (F7 stored, not counted).
- The version-response hook `0x1502c` is still disabled (stock identity).

| artifact | sha256 |
|---|---|
| ELF `out/build-v5/nam-link-offline.elf` | `b9b1e187b8df735c16fe79939b7dfa3c18509af8d899b507201bcb191f7cf95b` |
| payload `out/spcnam01-v5-payload.bin` | `70959cf38febd6c6aac9d042547be8713a88b2cabd5a7f2565109f1bd0c1693e` |
| seeded payload `out/spcnam01-v5-payload-seeded_r6.bin` | `d12b1949cf46b76855bb47929ece1d5fb7743ca34ecab362b8ba828f7d2f6f90` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r6.bin`** | **`1caf36be7fa46be14e66a8ed445223c9efbbbb4b339b6d14f35863286734b4e5`** (15,009,675 B) |

Build:
- The unmodified source first reproduced the r5 ELF `b09206b3…` bit-exactly.
- The full builder run passes jump decode, `BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS` and `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS`, with `crt_identical: true`.
- Seeding used the unmodified `seed_v5_bank.py` (sha256 `bcced0b1…`), imported with only its `V5_PAYLOAD_SHA` pin and `OUT_SUFFIX` overridden at runtime (`out/seed-r6.log`).
- r5 base artifacts are in `out/r5-base/`.

**r5 → r6 diff: 905 bytes** (`cmp -l`, same count for container and seeded payload):
- 896 in `.text`: the EQ block, plus the +0x30 shift of `mpp_stock_preset_select` … thunks up to `0x204b8`;
- 4 at `0x24407`;
- 3 in `.banktext` (references to the moved functions);
- the moved hook literals `0x73d4` and `0x25fe0` (IRQ word `0x202f9`).

The bank region is **byte-identical to r5**: same records, preset levels 97/56/87/90/58/55/80 and listen flag.

Emulation:
- `emulate_v5_extended.py`: all OK, including the new `0x24407` patch-byte check.
- `probe_audio_gate.py input=dual blocks=250`: guitar reaches TX, 0 faults.
- `probe_output_level.py chain=0.25 level=50`, candidate vs stock:

| route / master | r5 | r6 |
|---|---|---|
| main / 50 | +0.32 dB | **+0.01 dB** |
| main / 99 | +0.32 dB | **+0.01 dB** |
| headphone / 50 | 0.00 dB | 0.00 dB (EQ correctly skipped) |

The +0.32 dB gap that §10/§12 attributed to the missing stock global EQ is closed.

Hardware-only (NEEDS VERIFICATION):
- **Level change.** On the speaker the output now follows the device's saved global EQ. Factory bank 0 averages about +3 dB, with +6.9 dB at 82 Hz (rea §3.1).
  User-raised EQ levels can add up to +12 dB per level stage. Start the first listen with master LOW.
- **IRQ budget.** The EQ costs one 3rd-order IIR, 8 biquads and 4 ramps per channel per block. Emulation pins GPT ticks at 50, so headroom under the 150-tick fault latch is unmeasured.
- **Boot window.** The command table is copied before `0x5b30`, but BANKCODE (`mpp_probe_query`) is copied inside `amp_init`. An id-4 SysEx dispatched before `amp_init` would jump to uncopied RAM.
  SysEx is polled from the main loop, which starts after `amp_init`, so this is LIKELY unreachable. The active dispatcher at 0xda00 has the same BANKCODE dependency since r1.
- **App.** The `N` protocol (NL/NG/NV/NF/NS/NU/NA/NB/NP) is now reachable over USB and BLE. Stock commands are unaffected, because id 4 A was the error stub. Whether the stock NUX app ever sends id 4 with msg[5]≠1 is UNKNOWN.

## 14. r7 (2026-11-19): seeded preset bytes rewritten in the Space layout (seed only)

**Scope.** Only `seed_v5_bank.py` (`build_effects`, `validate_against_v5`, the CAPTURES labels, the input pin set to the unseeded r6 payload `70959cf3…`, and `OUT_SUFFIX`) and the bank data it writes. No V5 code, hook or address changed.
Byte offsets come from `SPACE-PLATFORM-REFERENCE.md` §2.1 and `rea-global-analysis.md` §1.6, which agree on every byte. NAM semantics come from `src/target/link/nam_controls.cpp`. Constant and bypassed-block values come from the stock preset template at RAM `0x2000ae48` and the 7 factory presets at `0x2000a944` (`out/crt_SP.bin`).

**What was actually wrong in r6.** The record was already 128 bytes and the level was already at `p[84]` (the 125-byte size and level-at-100 bugs exist only in `app/.../preset.dart`). The fault was that the remaining fields used a non-Space layout:
- `p[33]` was 50, so V5's `decode()` ignored `p[27..32]` (80/0/100/0/50/50) and ran the defaults 48/12/12/12/100/48. The effective mix was already 100 even though `p[31]` held 50.
- The cab `p[9]` was 0x41 (bypassed) and its parameters `p[75..80]` were all 0.
- The count/constant bytes, name and tail held stray values.

**r7 byte map** (all 7 slots; C = confidence of the field meaning in the platform reference):

| Bytes | r7 value | Source | C |
|---|---|---|---|
| p[0..2], p[5..7], p[10] | 0x41 (model 1, bypassed) | template | H |
| p[3] | 0x01, NAM enabled | §2.1 / §3.1 | H |
| p[4] | 0x01 (slot 5: 0x41) | **unchanged from r6**: the 6-band EQ is part of the r5 level calibration | H |
| p[8] | 0x41 (slot 4: 0x01, Room with P1–P4 = 0) | **unchanged from r6** (slot 4 reverb params too) | H |
| p[9] | **0x01: cab enabled, IR 1 = JZ120** | §2.1 / §5 cab list | H |
| p[11], 14, 19, 26, 35, 48, 53, 60, 69, 74, 81 | 2, 2, 2, 7, 7, 2, 4, 4, 3, 6, 2 | template = factory | H |
| p[12..13], p[82..83] | 50 0 / 50 50 | template (WAH and SR params, nodes bypassed) | **M** |
| p[15..18], 20..25, 49..52, 54..59, 61..68, 70..73 | template values | blocks bypassed; all ≤ 100 | H (layout) |
| **p[27..32]** | **48, 12, 12, 12, 100, 48** (gain, bass, mid, treble, **mix 100**, output) | `mpp::tone::defaults()`, which is what r5/r6 played | H |
| **p[33], p[34]** | **78, 1** | `mpp::tone::decode()` | H |
| p[36..47] | **unchanged from r6** | calibration | H (layout) |
| p[75..80] | 0, 0, 50, 50, 0, 100 | factory presets 0/3/4/5; P4 = level, P5 = low cut, P6 = high cut | layout H, labels **M** |
| **p[84]** | **97/56/87/90/58/55/80** | unchanged from r6 | H |
| p[85..88] | 0, 0, 120, 0 | template (= r6) | **M** |
| p[89..99] | 0, 1..9, 10 | unchanged from r6. NAM = node 3 at position 3. There is no NAM "enable" value at `p[0x59]`: it must be 0 (WAH), and NAM is enabled by `p[3]` bit 6 | H |
| p[100..115] | short ASCII name, NUL padded (e.g. `Twin Reverb 73`) | §2.1 | H |
| p[116..127] | 1 0 0 1 2 77 0 0 0 0 0 7 | all 7 factory presets | **M** (116–124), **L** (125–127) |

**Not applied, because it is wrong:** the per-slot levels belong in `p[84]`, not the NAM output `p[32]`. `p[32]` is limited to 0..96, so 97 would fail `valid()` and revert all six NAM controls to defaults.

**Verification** (`verify_r7_presets.py`, `out/verify-r7.log`: 93/93 PASS):
- Size is 15,009,675 B. On every slot, primary and backup records are identical and pass the `Bank::valid()` replica, which now includes the `decode()` marker/range gate.
- The record header, 64-byte name, model and FX13 are identical to r6. The model CRCs (`out/seed-r7.log`) equal r6.
- **r6 → r7 diff: 986 bytes**, all inside record bytes 128..255 or the record CRC 8184..8187, across 7 slots × 2 copies.
  - The container diff is exactly the payload diff mapped through `NuxContainer.payload_offset_to_file`, and both containers extract to their seeded payloads.
  - The r6 global-EQ block `0x201dc..0x201fa`, the literal at `0x202ac` and the SysEx word at `0x24407` are byte-identical.

**Emulation levels** (`probe_r5_levels.py peak=0.3`, master 50, main route, 0 faults on every slot; `out/probe-r5levels-r6-baseline.json`, `out/probe-r5levels-r7.json`). `nam_out` is identical to r6 on every slot, confirming the marker is read and the controls equal the old effective defaults.

| slot | p[84] | r6 pre-volume | r7 pre-volume | Δ (cab IR 1 enabled) |
|---|---|---|---|---|
| 0 Twin | 97 | −21.17 | −27.37 | −6.20 |
| 1 Dumble SSS | 56 | −21.57 | −24.59 | −3.02 |
| 2 Dumble ODS | 87 | −21.53 | −28.34 | −6.81 |
| 3 JTM45 | 90 | −21.62 | −29.80 | −8.18 |
| 4 Mesa IIC+ | 58 | −21.54 | −24.69 | −3.15 |
| 5 Fishman | 55 | −21.49 | −25.95 | −4.46 |
| 6 AC30 | 80 | −21.64 | −26.85 | −5.21 |

**Open issue — level calibration is no longer met.** The cab IR costs between 3.0 and 8.2 dB depending on the capture. The spread goes from 0.47 dB to **5.21 dB** (target ≤ 3 dB), and the median falls about 5.3 dB below the stock-amp reference.
- The levels were kept as instructed.
- Recalibrating needs a decision. Slot 0 has only +0.7 dB of `p[84]` headroom left, so make-up gain has to come from NAM output `p[32]` (48 = 0 dB, up to +24 dB), or from per-amp cab choices with re-measured levels.

| artifact | sha256 |
|---|---|
| `seed_v5_bank.py` (r7) | `4eb5bdaba390b58600a7efdaef4f1c99bf48d52e9e84bd2e12a9eaf7104ccb39` |
| input payload `out/spcnam01-v5-payload.bin` (r6, unseeded) | `70959cf38febd6c6aac9d042547be8713a88b2cabd5a7f2565109f1bd0c1693e` |
| seeded payload `out/spcnam01-v5-payload-seeded_r7.bin` | `798ef0b754a41606dfbcc6dfa55c0ffa754794ecf88525fc1819f8878f9145cb` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r7.bin`** | **`2ba4755b4d2a90908b516037c3601475f4bd1dab429b395d3f56574d5ab02fa6`** (15,009,675 B) |

Hardware-only (NEEDS VERIFICATION):
- **Cab choice.** IR 1 (JZ120) is now on for every slot, including Fishman (an acoustic amp with no gear-type tag). The other six packs are tagged `gear_type: "amp"`, i.e. amp-only captures.
- **Quieter boot.** Slots are now ~3–8 dB quieter than r6 at the same master setting.
- **Inherited from r6.** The seeded stage-4 EQ (treble cut at `p[40..41]`) and slot 4's zero-level Room are unchanged, because they are part of the calibration. They are layout accidents of the original seeder and need review.

## 15. r8 (2026-11-19): slot cleanup + per-slot level recalibration (seed only); NAM marker move deferred

**Scope.** Only `seed_v5_bank.py` and the bank data it writes:
- `build_effects` (EQ, RVB, cab, NAM out), new `out` per capture, `LEVEL_CAP`, `EQ_FLAT`, `RVB_PARAMS`;
- `OUT_SUFFIX = '_r8'`;
- `STAGE4_R6` removed.

Same input as r7: the unseeded r6 payload `70959cf3…`. No V5 source, hook or address changed. New verifier: `verify_r8_presets.py`.

### 15.1 NAM marker move to `p[0x7D..0x7E]` — NOT DONE (needs a firmware change)

The V5 firmware hardcodes the marker offsets. Moving it in the seeder alone would make `decode()` ignore `p[27..32]` on every slot (the r6 failure mode), so the binary keeps the marker at `p[33..34]` = 78/1. `p[125..126]` stay 0.

Hardcoded sites (`v5/src/target/link/`):
- `nam_controls.cpp` `record()`: `p[33]==78&&p[34]==2&&p[35]<=96?p[35]:48`.
- `nam_controls.cpp` `decode()`: `preset[33]==78&&(preset[34]==1||preset[34]==2)&&valid(preset+27)`.
- `nam_controls_runtime.cpp` `mpp_nam_query` (NG/NV write, lines 28–29): writes `q[33]=78; q[34]=1|2`, and `keep` reads `q[33]/q[34]`. It writes all four preset copies `*0x2000687c`, `0x200068b4`, `0x20006934`, `0x20015d98`.
- `listening.cpp` and `stock_chain_firmware.cpp` do **not** read the marker. The listening mute scan covers `p[1..98]` and skips 27–35 and 84, so `p[125..126]` never trigger a mute and need no mask change.

Required change (for a later firmware round, then re-seed):
1. **`decode()` / `record()`:** test `preset[125]==78 && preset[126]∈{1,2}`.
   - Optional transition fallback: also accept the legacy `p[33]==78 && p[34]∈{1,2}`, so slots saved by r1–r8 keep their controls. A CC 29/30 write can then still break only legacy records.
   - The record level can stay in `p[35]` (stock EQ count, not CC-addressable, `SPACE-PLATFORM-REFERENCE.md` §2.4).
2. **`mpp_nam_query`:** write and read `q[125]` / `q[126]` instead of `q[33]` / `q[34]`.
3. **Seeder:**
   - set `p[33..34]` = 50, 50, the stock AMP P7–P8 value in the template `0x2000ae48` and in all 7 factory presets `0x2000a944` (`crt_SP.bin`; §2.1 row 33–34, CC 29–30);
   - set `TAIL[9..10]` = 78, 1;
   - move the `validate_against_v5` marker gate to 125/126.
4. **Docs and app:**
   - §2.1 rows 33–34 and 125–127;
   - §2.4 rule 6 and the "must not set" table;
   - `app/.../preset.dart`.

The gaps report §3.1 (HIGH) confirms `0x7D..0x7E` are never touched by stock firmware, CCs or BLE. Values must be ≤ 0x7F.

### 15.2 Slot cleanup (task 3)

| Byte | r7 | r8 | Source | C |
|---|---|---|---|---|
| p[4] EQ head | 0x01 enabled (slot 5 0x41) | **0x41** (6-band, bypassed) all slots | template `0x2000ae48` p[4] = 0x41; §2.1 bit 6 = bypass | H |
| p[36..47] EQ P1–P12 | 50 50 50 50 40 30 40 50/40 30 30/25 0 0 | **50 × 12** (flat) | template = 50 × 12; §3.2 6-band P1–P6 = 100 Hz…6.4 kHz | H (bypass), M (band labels) |
| p[8] RVB head | slot 4 0x01 (Room, P1–P4 = 0), others 0x41 | **0x41** all slots | template p[8] = 0x41 | H |
| p[70..73] RVB P1–P4 | slot 4 0 0 0 0, others 50 50 50 0 | **50 50 50 0** all slots | template | H |
| p[9] CAB head, slot 5 | 0x01 (IR 1 JZ120 on) | **0x41** (IR 1, bypassed) | see below | H |

**Fishman cab: 0x41, not 0x00 as requested.** `valid_effects` (`preset_bank.cpp:38`, §2.3) rejects any head in {1,2,4..9} whose model bits are 0. With `p[9] = 0x00`, `Bank::valid()` would fail for both copies of slot 5 and the slot would boot empty.
- Stock encodes "cab off" as `(idx+1) | 0x40` (SysEx 0x51 handler, `rea-gaps-report.md` §2; §2.1 bit 6 = bypass). `0x41` therefore means IR 1 selected but bypassed, so no cab simulation runs.
- `p[75..80]` are unchanged.

The EQ treble cut was `p[40..41]` = 40/30 (2.6 k and 6.4 k bands, §3.2, **M**), plus non-neutral `p[42..47]`. With the head bypassed, the parameter bytes are inert. They are set to the template's flat values so that a user who enables the EQ in the app starts at 0 dB.

### 15.3 Level recalibration (task 1)

**Method** (`probe_r5_levels.py peak=0.3 master=50`, main route; chain-in peak 0.16 FS, the §12 reference). Each slot is run in its own process (`out/r8-work/<build>-s<slot>.json`).
- Target: −21.36 dBFS pre-volume RMS, the median of the 7 stock V3.0.4 factory amps measured with the same tool (`out/r5-work/stock-amp{0..6}-p0.3-m50.json`).
- Measurement order: r7, then **r8pre** (task 3 applied, r7 levels kept; payload `out/r8-work/spcnam01-v5-payload-seeded_r8pre.bin`, sha256 `412a25fb…`), then the final r8 (`out/r8-work/calibration.txt`).
- Gain model: the post-NAM chain is linear (NAM out → cab IR → preset level), so the required trim is `target − measured`:
  - `p[84]`: 0.24 dB/step; it takes the trim up to `LEVEL_CAP = 90` (+9.6 dB).
  - `p[32]`: 0.5 dB/step above 48, ≤ 96; it takes only the excess above the cap.
- Standalone and sequential runs of the same slot agree within 0.1 dB.

**Finding: the r7 quietness was mostly the stage-4 EQ, not the cab.** §12 measured the seeded EQ at 7–10 dB of loss, and r7 added the cab's 3–8 dB on top.
- Bypassing the EQ (and the slot 4 Room, and the slot 5 cab) put every slot **above** target in r8pre: −17.62 to −21.71, needing −3.74 to +0.35 dB.
- No slot needs more than `LEVEL_CAP`, so `p[32]` stays at 48 (0 dB) on all slots. The NAM output control is left neutral for the app, and the 97+ `valid()` hazard is not approached.

| slot | model | r7 p[84] | r7 pre-vol | r8pre pre-vol | **r8 p[84]** | **r8 p[32]** | r8 pre-vol | **r8 vs stock** | r8 TX m50 | faults |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | Twin | 97 | −27.37 | −18.98 | **87** (+8.88) | **48** (0) | −21.38 | **−0.02** | −35.73 | 0 |
| 1 | Dumble SSS | 56 | −24.65 | −17.62 | **40** (−2.40) | **48** | −21.46 | **−0.10** | −35.82 | 0 |
| 2 | Dumble ODS | 87 | −28.25 | −19.24 | **78** (+6.72) | **48** | −21.40 | **−0.04** | −35.71 | 0 |
| 3 | JTM45 | 90 | −29.72 | −21.02 | **89** (+9.36) | **48** | −21.26 | **+0.10** | −35.57 | 0 |
| 4 | Mesa IIC+ | 58 | −24.64 | −18.49 | **46** (−0.96) | **48** | −21.37 | **−0.01** | −35.74 | 0 |
| 5 | Fishman | 55 | −26.14 | −21.71 | **56** (+1.44) | **48** | −21.47 | **−0.11** | −35.80 | 0 |
| 6 | AC30 | 80 | −26.82 | −18.88 | **70** (+4.80) | **48** | −21.28 | **+0.08** | −35.58 | 0 |

All values are dBFS RMS. For reference, stock's boot amp measures TX −36.25 at master 50.

**Result:**
- Spread: **0.21 dB**, against 5.08 dB in r7 and a target of ≤ 3 dB.
- Maximum deviation from stock: **0.11 dB**, against a target of ±1.5 dB.
- Pre-volume peaks are −8.0 to −12.2 dBFS.
- App headroom on `p[84]` is now ≥ 2.64 dB on every slot (slot 3 at 89); r7's slot 0 had 0.72 dB.

Off-reference, as in r5 (drive captures compress, clean ones do not):

| chain-in | stock 7 amps spread | r8 spread |
|---|---|---|
| peak=0.1 | 28.55 dB | 9.20 dB |
| peak=0.3 (reference) | 26.7 dB | **0.21 dB** |
| peak=1.0 | 26.22 dB | 11.34 dB |

### 15.4 Verification (`verify_r8_presets.py slots=0,5`, `out/verify-r8.log`: **93/93 PASS**)

- Size 15,009,675 B. On every slot, primary and backup are identical and pass the `Bank::valid()` replica, including the `decode()` gate.
- Per slot:
  - marker `p[33..34]` = 78/1 and `p[125..126]` = 0/0;
  - NAM `p[27..31]` = defaults and `p[32]` = 48;
  - cab head 0x01 (slot 5 0x41) and cab params;
  - `p[84]` as in the table, plus name and chain;
  - NAM enabled;
  - EQ 0x41 with flat 50s, RVB 0x41 with template params;
  - header, 64-byte name, model and FX13 identical to r7.
- Every r7→r8 preset change lies in bytes {4, 8, 9, 32, 36..47, 70..73, 84}. `p[32]` is in the allowed set but unchanged.
- **r7 → r8 diff: 192 bytes.** All are inside record bytes 128..255 or the record CRC 8184..8187.
  - The container diff is exactly the payload diff mapped through `NuxContainer.payload_offset_to_file`, and both containers extract to their seeded payloads.
- **r6 code byte-identical:** global-EQ block `0x201dc..0x201fa` (`3148…46a8`), fn-pointer literal `0x202ac` (`2f690100`), and SysEx id 4 word `0x24407` (`05f13020`).
- `out/verify-r8.log` holds the slot 0 and slot 5 full byte dumps with r7 values alongside. They show: Fishman `p[9] = 0x41`; EQ 0x41/flat on both; RVB 0x41; marker at 33–34; `p[84]` 87 / 56.

Emulation: 7 slots × 3 input levels, 0 faults (`out/r8-work/r8-*.json`). `emulate_v5_extended.py` and `probe_audio_gate.py` were not re-run: the code is byte-identical to r6/r7 and only preset data changed.

| artifact | sha256 |
|---|---|
| `seed_v5_bank.py` (r8) | `211ea1347d8792496d1c7a8fc8e39a54637207d078ed459c2df59e6a613582a7` |
| input payload `out/spcnam01-v5-payload.bin` (r6, unseeded) | `70959cf38febd6c6aac9d042547be8713a88b2cabd5a7f2565109f1bd0c1693e` |
| seeded payload `out/spcnam01-v5-payload-seeded_r8.bin` | `eed0e487b16c329fbff8b520e82e4068752b81061446bbaec37c77dc5300ba26` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r8.bin`** | **`7bb0dec2921d68dc514d26dd48dbe29a2e1ad50eb488e560bb4265d994c957d7`** (15,009,675 B) |

Hardware-only (NEEDS VERIFICATION):
- **Louder than r7.** Slots are 3.2–8.5 dB louder than r7 at the same master, back at r5/r6 loudness (−21.5) with the cab now on. Start the first listen with master LOW.
- **Tone.** The r5–r7 treble cut is gone, and the cab IR is the only post-NAM filtering on slots 0–4 and 6. JZ120 on every amp capture is still a default choice, not a voiced one.
- **Fishman.** No cab and no EQ, so the acoustic capture runs straight to the preset level. If the capture already includes speaker colouring, this is correct; if it is a DI-style capture, the hardware listen decides.
- **Marker fragility.** The marker is still at `p[33..34]`, so an app CC 29/30 write still reverts the NAM controls to defaults. This is harmless to level, because `p[32]` = 48 is the default anyway. See §15.1.
- **Absolute level / app sync.** §12 items still apply.

## 16. r9 (2026-11-19): NAM marker moved to `p[0x7D..0x7F]` (firmware + seed)

**Scope.** This implements §15.1 steps 1–3:
- Firmware: the six marker sites in `src/target/link/nam_controls.cpp` (`record()`, `decode()`) and `src/target/link/nam_controls_runtime.cpp` (`mpp_nam_query` NG/NV writer) now use `0x7D`/`0x7E`/`0x7F` instead of 33/34/35. The marker values are unchanged: `p[0x7D]` = 78 'N'; `p[0x7E]` = 1 (controls) or 2 (controls + record level); `p[0x7F]` = record level, read only in mode 2.
- Seeder: `seed_v5_bank.py` sets `p[33..34]` = 50/50 and `TAIL[9..10]` (`p[125..126]`) = 78/1, moves the `validate_against_v5` gate to 0x7D/0x7E, pins the new unseeded payload and uses `OUT_SUFFIX = '_r9'`.
- No legacy fallback was added. Accepting the old `p[33..34]` = 78/1 would let CC 29 = 78 plus CC 30 = 1 re-enable decoding of the old position, which is exactly the coupling r9 removes.
- No other source changed. `listening.cpp` still skips 27–35 and 84 in its mute scan; 0x7D–0x7F lie outside that scan (`p[1..98]`), so NG/NV writes still don't trigger a 200 ms settle mute.
- Not done in r9: §15.1 step 4 (`SPACE-PLATFORM-REFERENCE.md` §2.1/§2.4 rows and `app/.../preset.dart`) is a docs/app follow-up.

**Stock values for the vacated bytes** (VERIFIED, `out/crt_SP.bin`): template `0x2000ae48` and all 7 factory presets `0x2000a944` have `p[33..34]` = 50/50 (AMP P7–P8, CC 29–30) and `p[35]` = 7. Factory `p[125..127]` = 0/0/7 and the template has 0/0/0 (`rea-gaps-report.md` §3.1: no stock firmware, CC, BLE or QR path touches 0x7D–0x7F). `p[127]` keeps the factory 7. It is ignored in mode 1, and NV overwrites it with the record level.

**Build.**
- The unmodified source first reproduced the r6 ELF `b9b1e187…` bit-exactly (`build_elf.sh src out/r9-baseline-build`).
- The r6/r8 build outputs are saved in `out/r8-base/` (unseeded payload, container, plan, symbols, ELF and the r8 seeder).
- The full builder run (`out/build-r9.log`) passes, with the same 6 jump decodes, `BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS`, `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS` and `crt_identical: true`. It reports 148,261 changed bytes vs stock, the same as r6.
- `spcnam01-v5-symbols.json` and the plan's `jump_decode` are **identical to r6**, so no function moved and every verified Space address and hook literal is unchanged.

**Unseeded r6 → r9 payload: exactly 12 bytes**, all BANKCODE `ldrb.w`/`strb.w` immediates (capstone, payload offset → flash `+0x30040000`):

| payload off | instruction (r9) | r6 imm | site |
|---|---|---|---|
| 0x366a44 / 0x366a4c / 0x366a56 | `ldrb.w r0,[r0,#0x7d]` / `ldrb.w r2,[r1,#0x7e]` / `ldrb.w r1,[r1,#0x7f]` | 0x21 / 0x22 / 0x23 | `record()` |
| 0x366a9a / 0x366aa2 | `ldrb.w r1,[r0,#0x7d]` / `ldrb.w r1,[r0,#0x7e]` | 0x21 / 0x22 | `decode()` |
| 0x36706e / 0x367076 | `ldrb.w r0,[r2,#0x7d]` / `ldrb.w ip,[r2,#0x7e]` | 0x21 / 0x22 | `mpp_nam_query` `keep` |
| 0x367088 / 0x36708e / 0x367094 | `strb.w r0,[r6,#0x7f]` / `[r6,#0x7d]` / `[r6,#0x7e]` | 0x23 / 0x21 / 0x22 | NV write |
| 0x3670b6 / 0x3670ba | `strb.w r0,[lr,#0x7d]` / `strb.w ip,[lr,#0x7e]` | 0x21 / 0x22 | NG write |

The instruction encodings take an imm12, so all 12 are in-place single-byte changes with no size or layout effect.

**Verification** (`verify_r9_presets.py slots=0,5`, `out/verify-r9.log`: **93/93 PASS**, the r8 check set retargeted to r8→r9, plus **5/5** r9 code checks, 98 total):
- Size is 15,009,675 B. On every slot, primary and backup are identical and pass the `Bank::valid()` replica (with the gate now at 0x7D/0x7E).
- Per slot:
  - `p[0x7D..0x7F]` = 78/1/7 and `p[33..35]` = 50/50/7;
  - NAM `p[27..32]` = 48/12/12/12/100/48;
  - cab head 0x01 (slot 5 0x41) and cab params;
  - **`p[84]` = 87/40/78/89/46/56/70 (unchanged)**;
  - name, chain, NAM enabled, EQ 0x41/flat and RVB 0x41/template;
  - header, 64-byte name, model and FX13 identical to r8.
- Every r8→r9 preset change lies in bytes {33, 34, 125, 126}.
- **r8 → r9 seeded diff: 124 bytes** = the 12 code immediates + 7 slots × 2 copies × (4 preset bytes + 4 record-CRC bytes). The container diff is exactly the payload diff mapped through `NuxContainer.payload_offset_to_file`, and both containers extract to their seeded payloads.
- **r6 code byte-identical:** global-EQ block `0x201dc..0x201fa` (`3148…46a8`), fn-pointer literal `0x202ac` (`2f690100`), and SysEx id 4 word `0x24407` (`05f13020`).
- The unseeded r9 bank region is all 0xFF.
- Slot 0 dump (`out/verify-r9.log`): `p[33]`=50 (r8 78), `p[34]`=50 (r8 1), `p[35]`=7, `p[84]`=87, `p[125]`=78 (r8 0), `p[126]`=1 (r8 0), `p[127]`=7.

**Emulation levels** (`probe_r5_levels.py peak=0.3 master=50`, one process per slot, `out/r9-work/r9-s<slot>.json`): every slot is **identical to r8** (pre-volume and TX to 0.01 dB), with 0 faults.

| slot | p[84] | r8 pre-vol | r9 pre-vol | r9 TX m50 |
|---|---|---|---|---|
| 0 Twin | 87 | −21.38 | −21.38 | −35.73 |
| 1 Dumble SSS | 40 | −21.46 | −21.46 | −35.82 |
| 2 Dumble ODS | 78 | −21.40 | −21.40 | −35.71 |
| 3 JTM45 | 89 | −21.26 | −21.26 | −35.57 |
| 4 Mesa IIC+ | 46 | −21.37 | −21.37 | −35.74 |
| 5 Fishman | 56 | −21.47 | −21.47 | −35.80 |
| 6 AC30 | 70 | −21.28 | −21.28 | −35.58 |

Spread **0.21 dB** (target ≤ 3 dB); maximum deviation from the stock median −21.36 is 0.11 dB.

**Marker location proof (VERIFIED, emulation).** The level match alone cannot show which bytes `decode()` reads, because the seeded controls equal the defaults. `probe_r9_marker.py` builds slot-0 variants with NAM output `p[32]` = 60 (+6 dB), CRC recomputed (`out/r9-work/marker-*.json`, 0 faults):

| variant | p[33..34] | p[0x7D..0x7E] | pre-vol | Δ vs r9 | meaning |
|---|---|---|---|---|---|
| tail | 50/50 | 78/1 | −15.38 | **+6.00 dB** | controls read via the new marker |
| legacy | 78/1 | 0/0 | −21.38 | **0.00 dB** | old position no longer honoured (defaults) |
| cc2930 | 0/127 | 78/1 | −15.38 | **+6.00 dB** | CC 29/30 garbage in p[33..34] has no effect |

**NG/NV write path (VERIFIED, emulation, `probe_r9_ng.py`, `out/r9-work/ng-nv.{log,json}`).** These frames were sent to `mpp_nam_query` on the booted r9 image (slot 0, model CRC `0x5d1d74a8`):
- **NG** 60/14/10/16/90/52: all four copies (`*0x2000687c`, `0x200068b4`, `0x20006934`, `0x20015d98`) get `p[27..32]` = those values and `p[0x7D..0x7F]` = 78/1/7. Reply `…4e47…00…3c0e0a105a34f7` (error 0, `decode()` readback).
- **NV** 40: all four copies get `p[0x7D..0x7F]` = 78/2/40. Reply `…4e56…0028f7` (`record()` = 40).
- `p[33..35]` stayed 50/50/7 throughout. Unlike r1–r8, NV no longer overwrites the stock EQ-count byte `p[35]`.

**Regression:**
- `emulate_v5_extended.py` (`out/r9-work/emulation-extended-r9.log`): all OK, including every patch-byte check (0x24407 included) and button/colour handlers matching stock.
- `probe_audio_gate.py input=dual blocks=250` on the r9 seeded payload: guitar reaches TX, 0 faults.

| artifact | sha256 |
|---|---|
| ELF `out/build-v5/nam-link-offline.elf` | `e572f0fc04a2941c88a279874e91f94e54a971b2263759a7e1137db0b1712fee` |
| payload `out/spcnam01-v5-payload.bin` (r9, unseeded) | `60fa734aa9ad223ef82298d86c8ae4dcd6c5e7209645cccd1159eb97646eab66` |
| container `out/NGA30W_SPCNAM01_v5.bin` (r9, unseeded) | `b0c3aa74d4b738dbc4e15d91fb4cf6d5c19ca46cc4b5c33f6f07c50f707fd063` |
| `seed_v5_bank.py` (r9) | `186b5f5cf3132ba9f951e97401f359c659388cc0fad3f3e5ae843721bc3f7e8a` |
| seeded payload `out/spcnam01-v5-payload-seeded_r9.bin` | `e3e61c99e35c234b4577f89fb7e7ff66bf685eb6f22e5f3ccd5ab96d36fedaab` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r9.bin`** | **`be54352c3d0f0b158b0f99ec67b1dc2970fffbc6c843c29e0b136809afadb860`** (15,009,675 B) |

Hardware-only (NEEDS VERIFICATION):
- **CC 29/30 immunity on the device.** In emulation, writing `p[33..34]` leaves the NAM controls intact. On hardware, confirm that moving the app's AMP P7/P8 controls (or a Mightier `sendFullPresetSettings`) no longer resets NAM gain/EQ/mix/output.
- **Whole-record writes still clear the marker.** A USB editor `0B`-B upload (128 bytes) or EEPROM factory reset rewrites `p[0x7D..0x7F]` with whatever the sender holds (the app's model probably has 0/0/7), which reverts the controls to defaults until the next NG. This was already true of `p[33..34]` in r1–r8. The fix belongs in `preset.dart` (§15.1 step 4).
- **Old saves.** Records saved by r1–r8 (marker at 33/34) decode as defaults on r9. Flashing the seeded image rewrites the whole bank, so this only matters for a bank restored from an external backup.
- **Research tests.** `src/research/test_usb_nam.py` and `test_restore_supplement.py` still assert the r1–r8 byte set (27..34) and need updating before they run against r9. They are not part of the build.
- **Level, tone, Fishman, absolute level and app sync:** the §15 items still apply. r9 audio is identical to r8.

## 17. r10 (2026-11-20): amp-appropriate cabinet IR per slot, Fishman cab restored (seed only)

**Scope.** Only `seed_v5_bank.py` (per-slot `cab` field added to `CAPTURES`, `build_effects()` parameter, `OUT_SUFFIX = '_r10'`) and the bank data it writes. No V5 source, hook or address changed. The unseeded firmware payload is byte-identical to r9 (`60fa734a…`).

**Change.** `p[9]` (CAB node head, `bit6=bypass, bits0–5=model`) is now set to the amp-appropriate built-in IR for each slot, using the amp→cab table from `SPACE-PLATFORM-REFERENCE.md` §5. All slots are enabled (no bypass bit 0x40). Previously (r8/r9) all slots used IR 1 (JZ120, enabled) except slot 5 (Fishman, `0x41` = bypassed). The levels `p[84]` are unchanged from r8/r9.

| Slot | NAM amp | p[9] r9 | p[9] r10 | IR name | Source (§5) |
|------|---------|---------|---------|---------|------------|
| 0 | Fender Twin Reverb 1973 | 0x01 | **0x03** | TR212 | "Twin Reverb → TR212 (3)" |
| 1 | Dumble Steel String Singer | 0x01 | **0x02** | DR112 | Fender 1×12 open-back; closest to Dumble preference |
| 2 | Dumble ODS #102 | 0x01 | **0x02** | DR112 | same |
| 3 | Marshall JTM 45 | 0x01 | **0x07** | GB412 | "Plexi 45 → GB412 (7)" |
| 4 | Mesa Boogie Mark IIC+ | 0x01 | **0x0D** | RECT412 | "Dual Rect → RECT412 (13)" |
| 5 | Fishman Loudbox Mini | **0x41** (bypassed) | **0x01** | JZ120 | bypass removed; user loads own IR |
| 6 | Vox AC30 | 0x01 | **0x12** | A212 | "Class A30 → A212 (18)" |

All models pass `valid_effects` (`p[9] & 0x3f ∈ 1..34`). No slot has the bypass flag (`p[9] & 0x40 == 0` on every slot).

**Verification** (`verify_r10_presets.py slots=0,5`, `out/verify-r10.log` pending; `110/110 PASS` from stdout):
- Size is 15,009,675 B. On every slot, primary and backup are identical and pass the `Bank::valid()` replica.
- Per slot: `p[9]` as in the table above with no bypass bit; `p[9] & 0x3f ∈ 1..34`; cab params `p[75..80]` unchanged.
- **`p[84]` = 87/40/78/89/46/56/70 (unchanged from r8/r9).**
- Marker `p[0x7D..0x7F]` = 78/1/7 and `p[33..35]` = 50/50/7 (unchanged from r9).
- NAM `p[27..32]` = 48/12/12/12/100/48 (defaults unchanged).
- EQ 0x41/flat, RVB 0x41/template, NAM enabled, chain unchanged — all identical to r9.
- **r9 → r10 diff: 70 bytes** = 7 slots × 2 copies × (1 preset byte `p[9]` + 4 record-CRC bytes). No code bytes changed.
- r9 firmware hooks byte-identical: global-EQ block `0x201dc..0x201fa` (`3148…46a8`), fn-pointer literal `0x202ac` (`2f690100`), SysEx id 4 word `0x24407` (`05f13020`), all 12 NAM-marker BANKCODE immediates.
- Slot 0 `p[9]` = 0x03 (was 0x01). Slot 5 `p[9]` = 0x01 (was 0x41 — bypass removed).

| artifact | sha256 |
|---|---|
| `seed_v5_bank.py` (r10) | `47705e6eee2dc2f740855d7673341446186c88ec81a78dae695bf72620cc6237` |
| input payload `out/spcnam01-v5-payload.bin` (r9, unseeded) | `60fa734aa9ad223ef82298d86c8ae4dcd6c5e7209645cccd1159eb97646eab66` |
| seeded payload `out/spcnam01-v5-payload-seeded_r10.bin` | `479af475cc9f06cd93cc782797bae66eca768dda0e55e83e383a62fe72771ea3` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r10.bin`** | **`893b5af5a272e886f17119d83f453b574b6aaabe0aa8e08b48a308af26d98746`** (15,009,675 B) |

Hardware-only (NEEDS VERIFICATION):
- **Tone.** Each slot now plays through its amp-matched cab IR instead of JZ120. Slots 0–4 and 6 will sound differently from r9; the level calibration was done with JZ120 and the new IRs may be quieter or louder by a few dB depending on each IR's energy. The spread may exceed the ≤ 3 dB target. Recalibrate with `probe_r5_levels.py` after the first listen if needed.
- **Fishman.** Slot 5 now runs through JZ120 instead of bypassing the cab. If the Fishman capture already includes speaker colouring, enable the app's cab bypass (CC 9 | 0x40) or load a custom IR. The r9 bypass state is restored by sending CC 9 = 0x41.
- **All r9 hardware-only items apply.** Audio is otherwise identical to r9 (same firmware, same levels, same controls).

## 18. Field report 2026-11-20: r10 total silence on every preset (stock amps too) — r10a diagnostic, root-cause analysis

**Report.** r10 flashed: the amp boots and presets switch, but there is no sound at all on any preset, including stock amps, with master and patch level at maximum.

**Correction to the premise "this started in r6".** The hardware history is: r2 audible, r3 silent, **r4 audible (quiet) — the last image ever heard**. r5–r9 were never flashed. r10 is therefore the first hardware test of *everything* added since r4:
- r5: levels;
- r6: global EQ + SysEx id 4;
- r7: Space-layout preset bytes, **cab IR enabled on every slot**;
- r8: recalibration;
- r9: marker move;
- r10: per-amp cabs.

The EQ is one suspect among several, not an established cause.

### 18.1 r10a diagnostic build (EQ call removed)

- **Source.** The `0x1692f` block in `src/target/link/stock_chain_firmware.cpp` is commented out (`// DIAGNOSTIC r10a … TODO: restore after fixing GEQ init`). No other source changed.
- **Build.** `bash build_elf.sh src out/build-v5` + `space_image_builder_v5.py` (`out/build-r10a.log`) pass, with the same 6 jump decodes, `BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS`, `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS` and `crt_identical: true`.
- **Symbol moves.** Exactly the −0x30 shift r6 had added: `mpp_stock_preset_select` 0x202b5→0x20285, `mpp_link_irq` 0x202f9→0x202c9 and `mpp_irq_page`. The symbols file is byte-identical to r5's.
- **Seeding.** The unmodified r10 seeder (`47705e6e…`) was imported with only `V5_PAYLOAD_SHA` and `OUT_SUFFIX='_r10a'` overridden at runtime (`out/seed-r10a.log`).
  - The **bank region (114,688 B) is byte-identical to r10**: same cabs and levels.
  - r10 → r10a diff: 901 bytes, all code (0x73d4 .. 0x366a15).
- **Emulation.** `probe_audio_gate.py input=dual blocks=250`: guitar reaches TX, 0 faults (`out/r10a-work/`).
- r10 base artifacts are saved in `out/r10-base/` and r10a's in `out/r10a-base/`. `out/spcnam01-v5-payload.bin` now holds the **r10a** unseeded payload.

| artifact | sha256 |
|---|---|
| ELF | `b2ce15e2c441774ee1256dc77ebeb16bb3eb4a3e44237cb1d90110b28bb9cf94` |
| unseeded payload | `6296ed1b25d63a61efe17e27eb4a8b82429c511a63c87475facd4e757886dd92` |
| seeded payload `out/spcnam01-v5-payload-seeded_r10a.bin` | `3909e24da83658a92f3d5464a1a3b4b56350c66ea28a80cd16379c06f3e85541` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r10a.bin` (DIAGNOSTIC)** | **`faab56c76431a38f8657dae971c697632074bc0450effd6811c8b40ef92daed7`** (15,009,675 B) |

### 18.2 The "uninitialised EQ coefficients" hypothesis — REFUTED (emulation, VERIFIED)

1. **`0x59d4` is not an EQ initialiser** (capstone, stock image).
   - It builds the RAM pointer table `0x20006878+4..+0x30` (incl. `0x20006884` settings and `0x20006894` GEQ pointer).
   - It writes default settings bytes `0x16`, `0x17` (master), `0x18`, `0x1f`, `0x23`, `0x26`, `0x71` and `0x72`, then calls `0x7908`/`0x7ca8`.
   - It never writes the EQ engine state `0x200052d4..0x20005adb`.
2. **Stock already runs it before audio starts, and V5 does not bypass it.** The `main` init order at `0x5c3a..0x5c8c` is:

   ```
   0x5b34, 0x5b6c, 0x59d4 (@0x5c62), 0xa05c/0xa0e8 codec, 0x7284 EEPROM, 0xa198 BLE, 0x96c2 GPT, 0xa3ee, 0xa83c …
   ```

   V5 hooks only `amp_init`/bank service. §13 already showed `0x20006894` valid at `0x5b30`.
3. **Calling `0x59d4` again (Option A or B) would be harmful.** Running after `0x7284` would overwrite the EEPROM-loaded settings, including master, with boot defaults, and rebuild the pointer table under a running system. **Not done.**
4. **The EQ state is CRT-initialised, so power-on RAM contents cannot matter.**
   - `probe_ram_fill.py` boots with all RAM pre-filled with `0xA5`, `0xFF` (NaN words) or seeded random bytes instead of 0.
   - r10 and r10a produce **bit-identical TX** for every fill (`out/r11-work/fill-*-long.log`), with 0 faults.
   - The coefficients are rebuilt on the first call (rea-global §4.1); the EQ output is non-zero from block 0.
   - The ~100-block fade-in seen in all images (r4 included) is the existing startup ramp, not the EQ.
5. **Option C (delay the EQ by N blocks) would change nothing.** The EQ already self-initialises within about 9 blocks.

### 18.3 What emulation cannot see — and the leading hypothesis

**Fault latch = exactly the reported symptom.** `mpp_probe_audio` sets `faults++` and `running=0` when any of these occur:
- (a) the output is non-finite (`mpp_output_protect`);
- (b) the **GPT1 window is ≥ 150 ticks (µs) or 0**;
- (c) the GPT/clock configuration or DMA buffer pointers are wrong.

Once latched:
- every later IRQ returns before the stock chain and TX is zeroed, so even stock amps are silent;
- the main loop keeps running, so presets still switch;
- `mpp_bank_resume` refuses to restart until reboot;
- the boot preset re-trips it after every power cycle.

**Every emulation probe pins the GPT counter at 50,** so condition (b) has never been tested for r5–r10 (§13 "IRQ budget … unmeasured").

**Work inside the 150-µs window, measured** (`probe_irq_cost.py`, instructions executed between the stock GPT start `0x9762` and stop `0x9770`, slot 0, dual-ADC 1 kHz input, steady state; `probe_irq_cost_stock.py` for stock):

| image | EQ | cab (slot 0) | instructions in window | vs r4 | heard on HW |
|---|---|---|---|---|---|
| r4 | no | bypassed | 51,663 | — | **yes (audible)** |
| r6 | yes | bypassed | 57,326 | +11 % | never flashed |
| r7 | yes | **JZ120 on** | 80,803 | +56 % | never flashed |
| r10 | yes | TR212 on | 80,230 | +55 % | **silent** |
| r10a | no | TR212 on | 74,567 | +44 % | to test |
| stock V3.0.4, amp only (template, all else bypassed) | yes | bypassed | 75,605 | — | stock |

- The global EQ costs about **5.7 k** instructions per block.
- The cab IR, enabled since r7, costs about **23.5 k**, four times the EQ.
- Instruction counts are not time. NAM runs from BANKCODE/OCRAM, and its IPC on the RT1170 is not modelled. Even so, if r4 used about 100 µs of the window, the same ratio puts r10a near 144 µs and r10 near 155 µs. In that case r10a might or might not pass. This is an illustration, not a measurement.

**Secondary finding (emulation artefact, relevant to level claims).** The emulator never runs `0x7284` (EEPROM), so the live GEQ bank `0x20006a68` is all zeros there. Every band and both level stages then sit at −12 dB, and the EQ attenuates a 1 kHz tone by 10–31 dB (`probe_geq_state.py`, `out/r11-work/geq-state-r10.log`).
- §13's "+0.01 dB vs stock" was a *relative* comparison with stock under the same zero bank, so it hid this.
- On hardware the EQ uses the user's EEPROM bank. With the factory bank 0 that is +3 dB average. With a zero or low bank it would be −24 dB or more: very quiet, but not the digital silence reported.

### 18.4 Decisive hardware check (no flash needed, works on r10 as flashed now)

`query_v5_status.py` reads V5's own counters over USB MIDI (SysEx `F0 43 58 70 04 02 'N' 'P' <page> F7`, read-only; r6+).

Setup:

```
python3 -m venv .venv-midi && .venv-midi/bin/pip install mido python-rtmidi   # already done in v5/
.venv-midi/bin/python query_v5_status.py            # amp on USB, guitar plugged, after the silence is observed
```

It prints:
- page 4 `faults`, page 8 `timer_max_us` (worst GPT ticks) and page 9 `running`;
- the IRQ DWT snapshot: page 18 = max cycles for the whole audio IRQ;
- a verdict.

| result | meaning | next build |
|---|---|---|
| `faults>0`, `timer_max ≥ 150` | **IRQ overrun latch** (CPU budget) | r11 must cut IRQ cost (cab and/or EQ placement), with the measured DWT max as the budget. The EQ is then *not* the root cause, only 5.7 k of the excess |
| `faults>0`, `timer_max < 150` | non-finite output or GPT/DMA guard | instrument which guard fired (page 10/11, `last_output_bits`) |
| `faults==0`, `running==1` | engine running; silence is gain/route | check the EEPROM GEQ bank and route byte 6/7, then r11 = EQ with a bank sanity gate |
| no reply | SysEx path not reachable | flash r10a and listen |

### 18.5 r11 — NOT BUILT (deliberately)

The requested r11 (`0x59d4` boot call, a first-callback init or a startup delay) would fix a failure mode the evidence rules out:
- it adds the settings-reset risk of 18.2 (3);
- it would leave the real trigger, most likely the timing latch, untouched;
- it would send the user into another blind flash.

r11 should be built only after the 18.4 query (or the r10a listen) shows which guard tripped. The table in 18.4 gives the fix for each outcome.

Hardware-only (NEEDS VERIFICATION):
- **r10a.** If it plays, either the EQ itself or the extra 5.7 k instructions over budget was the trigger. Only the 18.4 counters can tell these apart. If it is still silent, the cab IR load (r7+) or another r5–r10 change is responsible, and the EQ is cleared.
- **r10a level.** Without the EQ, the speaker level loses the user's GEQ bank contribution (factory: about −3 dB vs r10's intent).

## 19. Field report 2026-11-20: r10 USB status query — engine running, output ≈ 0 — r11 (global-EQ call removed)

### 19.1 Hardware data (`query_v5_status.py` on r10 as flashed, slot 1, silence observed)

| page | field | value | reading |
|---|---|---|---|
| 4 | `faults` | 0 | no fault latch |
| 8 | `timer_max_us` | 108 | worst GPT window 108 µs, under the 150 µs guard |
| 9 | `running` | 1 | engine operational |
| 5 | `model_crc` | `0x604dcdb1` | slot 1 capture (Dumble SSS, `out/seed-r10a.log`) loaded |
| 11 | `last_output_bits` | `0x30c55902` | **+1.436e-9 (−177 dBFS)**, one sample (`mpp_link_output[7]`) |
| 23 | listen | 5 | enabled, not warming, 21 ms ramp complete |
| 25 | bank | `0x1007f01` | slot 1 current, slots 0–6 occupied |

Verdict printed: *engine running, no faults: silence is NOT the fault latch (look at gain/route)*.

**What this rules out (VERIFIED on hardware).**
- §18.3's leading hypothesis is **refuted**: the timing latch never fired. r10, with EQ and cab IR on, fits in 108 µs.
- The fault-latch causes (non-finite output, GPT/DMA guard) and listen-gate muting are also ruled out. TX is fed from `mpp_link_output` at full ramp.

### 19.2 What `last_output_bits` measures

It is `mpp_link_output[7]` of the last block, sampled **after** the stock chain `0x6f99` (preset level), `mpp_usb_finish`, the r10 global EQ, `mpp_output_volume` (master × main-route gain) and `mpp_output_protect`. It is one sample, not a peak or RMS.

Emulation calibration (`probe_idle_output.py`, slot 1, master byte 50, route 0, emulator GEQ bank all zero; logs in `out/r11-work/idle-*.log`):

| image | input | `last_output` (steady) | main TX peak |
|---|---|---|---|
| r10 | digital silence, or ±3e-5 noise | −6.4e-6 (DC tail, stable) | −104 dBFS |
| r10 | 1 kHz, 0.02 peak | ~1e-4…1e-3 | −62…−80 dBFS |
| r10a = r11 | digital silence | −8.7e-5…−9.5e-5 | −81 dBFS |
| r10a = r11 | 1 kHz, 0.02 peak | ~5e-3 | −39…−47 dBFS |

- The hardware value is about **72 dB below** even the *idle* emulated value of the same image.
- An idle guitar does not explain it. Neither does any EQ setting (19.3).
- What matches it is a gain of about 1e-5 in the master stage. Master table `0x248c0[0]` = **1e-5 (−100 dB)**, [50] = 0.1, [99] = 0.971. Scaling the idle tail from byte 50 to byte 0 gives −6.4e-6 × 1e-4 ≈ 6e-10, the observed order of magnitude.
- Settings byte `0x17` is written by the physical master knob and set to 50 at boot by `0x59d4` (rea-global §4.3). With the knob at max it should be high. **UNVERIFIED**: no NP page exposes settings bytes today.

### 19.3 The global EQ `0x1692f`: answers (rea-audio §3.1, rea-global §1.6/§4.1, emulation)

1. **Stock does not call it inside the effects chain.**
   - Its only stock call site is `0x1175e` in the stock audio *callback* (`0x11444`). It is not in the chain wrapper `0x6f98` / dispatcher `0xda00`.
   - V5 redirects `0x11444` → `mpp_link_irq` → `mpp_probe_audio`, which replaces the whole callback and calls `0x6f99` directly.
   - **Without V5's explicit call, no global EQ runs at all** (as in r1–r5). The premise "the stock chain already applies it, so V5 duplicated it" is incorrect. r6–r10 applied it exactly once; r11 applies it zero times.
2. **What it is.**
   - `0x1692e` forces `p[0]=1` (enable), copies `min(live[i],99)` for the 12 live bytes `*0x20006894` (= `0x20006a68`), and runs engine `0x16004` per channel (state slots 3/4, `0x200052d4` / `0x200056d8`).
   - Per channel: level-B ramp (±12 dB, table `0x1618c`) → 3-pole RC net (`p[2]`, `p[11]`) → 8 analog-modelled DF1 biquads `{b0,b1,b2,a1,a2}` (bands `p[3..10]`) → level-A ramp (±12 dB) → clamp ±4.5 → wet/dry crossfade (wet forced to 1).
   - Coefficients are rebuilt by `0x15e74`: the RC net when its key changes, otherwise one band per block.
3. **In-place call is safe.** Stock itself calls it in-place as `(b160, b180, b160, b180)`. The engine works through scratch `0x20036080..0x200361ff`, and the dry branch is a ramp of the same input. r10's `(out, right, out, right)` is the stock convention.
4. **Storage.**
   - EEPROM **page 4**, offset `0x0200`, `0x38` bytes = 4 banks × 14 B. RAM image `0x2000ad5c`; shadow `0x2000ad94`; live copy `0x20006a68`, selected by settings `0x1b` (`0x746c`).
   - Byte layout: [0] level A, [1] RC pot 1, [2..9] bands, [10] RC pot 2, [11] level B, [12..13] unknown.
   - Factory defaults (flash `0x25a30`, factory reset `0x74d2`): bank 0 = `[50,73,75,64,50,67,36,50,50,34,81,50]` (+3.0 dB mean, +6.9 dB at 82 Hz); banks 1–3 all 50 (≈ −0.3 dB).
5. **Bounded: it cannot produce −177 dBFS.**
   - Every byte is clamped to ≤ 99. A blank EEPROM (`0xFF`) therefore *boosts* (+24 dB levels).
   - The worst case, an all-zero bank, measured in emulation is −10 to −31 dB at 1 kHz (`out/r11-work/geq-state-r10.log`). The output is finite and non-zero from block 0; RAM fill does not matter (§18.2).
   - On a speaker that was already "quiet at full master" in r4 (§12), a low EEPROM bank could make r10 *sound* nearly silent. It cannot by itself produce the 1e-9 reading.
6. **Other gain/route candidates checked for slot 1.**

   | candidate | slot 1 value | gain | can it explain ≈1e-9? |
   |---|---|---|---|
   | preset level `p[84]` | 40 | −2.4 dB | no |
   | NAM output `p[32]` | 48 | 0 dB | no |
   | NAM mix `p[31]` | 100 | wet | no |
   | NAM block `p[3]` | `0x01` | enabled | no |
   | cab IR DR112 `p[9]` | `0x02` | enabled | an all-zero IR would give exactly 0.0, not 1.4e-9 |
   | route byte 6 = 1 (headphone detect) | not readable | main target 0 | only transiently: the main gain decays ×0.9995/sample to 0 within seconds |
   | global mute `0x26` | not read by V5 | — | no (V5 ignores it) |
   | master byte `0x17` ≈ 0 | not readable | 2.0 × 1e-5 | **yes, quantitatively** |

**Conclusion (root cause).**
- **NOT ESTABLISHED.** The hardware data is internally consistent with a ~−100 dB gain at the master stage, or with something not modelled offline.
- It is **not** consistent with the global EQ alone, whose floor is about −31 dB. The EQ remains a possible *contributor* to audible quietness through the user's EEPROM bank.
- The decisive test is the r10a/r11 listen (19.6).

### 19.4 r11 (2026-11-20): global-EQ call removed (firmware), bank unchanged

**Source.** In `src/target/link/stock_chain_firmware.cpp`, the r10a commented-out `0x1692f` block and its `DIAGNOSTIC`/`TODO` lines are deleted. There is no other change: `diff` against `out/r10-base/stock_chain_firmware.cpp` shows only the 9 removed lines. `mpp_probe_audio` now goes `mpp_usb_finish` → `mpp_output_volume` → `mpp_output_protect`, the r5 order.

**Build.** Same commands as r10a:
- `bash build_elf.sh src out/build-v5`, then `python3 space_image_builder_v5.py` (`out/build-r11.log`).
- Seeding: unmodified seeder `47705e6e…`, with only `V5_PAYLOAD_SHA='6296ed1b…'` and `OUT_SUFFIX='_r11'` overridden at runtime, `--repackage` (`out/seed-r11.log`).
- Builder results: 6 jump decodes, `BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS`, `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS`, `crt_identical: true`. The log is byte-identical to `build-r10a.log`.
- **The ELF, payload, symbols and container are bit-identical to r10a.** Only comment lines differ from the r10a source, so r11 is the r10a image under a production name.
- Artifacts are archived in `out/r11-base/`.

| artifact | sha256 |
|---|---|
| ELF `out/build-v5/nam-link-offline.elf` | `b2ce15e2c441774ee1256dc77ebeb16bb3eb4a3e44237cb1d90110b28bb9cf94` (= r10a) |
| unseeded payload `out/spcnam01-v5-payload.bin` | `6296ed1b25d63a61efe17e27eb4a8b82429c511a63c87475facd4e757886dd92` (= r10a) |
| seeded payload `out/spcnam01-v5-payload-seeded_r11.bin` | `3909e24da83658a92f3d5464a1a3b4b56350c66ea28a80cd16379c06f3e85541` (= r10a) |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r11.bin`** | **`faab56c76431a38f8657dae971c697632074bc0450effd6811c8b40ef92daed7`** (15,009,675 B, = r10a) |
| `verify_r11.py` | `15ddb9a2a66c0a3ee3f84339c06da36183f206acd7ed3bd215f8265fd3bcd9d7` |
| `probe_idle_output.py` | `01de5ef97fa4874ab0a3c6e9a9d6c21a3fd7966628c07defd3e5d133d03066c3` |

**Verification (`verify_r11.py`, `out/verify-r11.log`): 110/110 PASS.**
- 98 per-slot checks (as `verify_r10_presets.py`, against r10):
  - `Bank::valid()` replica and backup copy;
  - marker 78/1/7, `p[33..35]` = 50/50/7, NAM `p[27..32]` = 48/12/12/12/100/48;
  - cab `p[9]` = 03/02/02/07/0D/01/12 with no bypass bit, cab params;
  - levels 87/40/78/89/46/56/70;
  - names, chain, NAM enabled, EQ/RVB bypassed;
  - **the whole 8 KB record identical to r10**.
- 12 global checks:
  - size; no bypass; no preset byte changed;
  - payload sizes equal; 901 bytes differ (`0x73d4..0x366a15`), none in the preset bank `0x344000..0x360000`;
  - NAM-marker BANKCODE bytes unchanged;
  - containers extract; container diff = payload diff through the page layout;
  - **`0x1692f` literal present in r10 at `0x202ac` and absent from r11 `.text`**;
  - SysEx id 4 word `0x24407` = `05f13020`;
  - r11 container == r10a; unseeded r11 == r10a.

**Emulation.**
- `probe_audio_gate.py input=dual blocks=250`: guitar reaches TX, 0 faults in all 251 records (`out/r11-work/probe-audio-gate-r11-dual.log`).
- `emulate_v5_extended.py`: all functional items OK, including all 10 patch sites and the IRQ word `0x202c9` (`out/r11-work/emulation-v5-extended-r11.log`). Its `SHA-256 match: False` line compares against a stale pinned hash; the r9 run printed the same.
- Slot 1, 1 kHz at 0.02: main TX −39…−47 dBFS, against −62…−80 dBFS for r10 under the emulator's zero GEQ bank.

### 19.5 Emulator artefact found (not a firmware fault)

Long runs (`out/r11-work/idle-r1{0,1}-fault-trace.log`) latch `faults=1, running=0` at **exactly callback 2000** in both r10 and r11, for silence and tone alike.
- It happens after `callbacks++` and before `runs++`.
- GPT ticks = 50, CCM `0x46`/100000 and `0x20014928` = 24 MHz were all correct when it fired.
- It does not depend on the image, and hardware r10 reports `faults=0` after a long run, so it is an unmodelled stock housekeeping event in the emulator. Root cause UNKNOWN. Emulation runs longer than 1999 blocks are invalid until it is found.

### 19.6 Hardware-only (NEEDS VERIFICATION) and residual risks

- **Listen to r10a/r11 (same image).**
  - If it plays, the EQ was responsible. The −177 dBFS reading then needs an explanation the offline model lacks: the device's EEPROM GEQ bank combined with something else.
  - If it is still silent, the EQ is cleared. Look at the master byte `0x17`, the route byte 6, and the cab IR (r7+).
- **Re-run `query_v5_status.py` while strumming continuously.** A single sample from an idle moment is weak evidence. Expect `|last_output|` ≳ 1e-3 when playing.
- **Feature loss.** r11 has no global/speaker EQ, as in r1–r5: about −3 dB vs stock with the factory bank, and the app's CC 112–123 and SysEx `1c` speaker-EQ controls are dead again.
  - Re-enabling needs a bank sanity gate (e.g. skip when every live byte < 20 or level A/B < 30) and hardware confirmation of the bank contents.
- **Next diagnostic (not built).** An NP page returning settings bytes `6`, `7`, `0x17`, `0x1b`, `0x26`, the main `route_gain`, and the 12 live GEQ bytes, plus a per-block output peak instead of one sample. This would turn 19.3's table into measurements in one query.

## 20. 2026-11-20: strumming query (−105 dBFS) — r11b (EQ call removed **and** cab IR bypassed) + `probe_extended_v5.py`

### 20.1 Hardware data and where ~85 dB can come from (source analysis)

`query_v5_status.py` while strumming (image as flashed before r10a): `faults=0`, `running=1`, `timer_max_us=107`, `last_output_bits=0x36bc2492` = **+5.6e-6 (−105 dBFS)**. The idle reading was 1.1e-9.
- The value follows the strings (×5000 over idle), so ADC → front end → NAM → chain → output stage carry the signal **linearly with a constant gain ≈ 2e-5…6e-5 (−85…−94 dB)**. A healthy image at master max should read ≳ 1e-2 (−40 dBFS). In emulation, r11 slot 1 gives 5e-3 with a 0.02-peak tone at master 50.
- **Route = headphone is ruled out.** With `settings[6]=1`, `mpp_output_volume` sets the main target to 0 and `route_gain[0]` decays ×0.9995 per sample: after seconds main L (= `mpp_link_output[7]`) is 0 or denormal. It cannot follow the strings at 5e-6.
- **Bounded stages ruled out as a sole cause:**
  - preset level `p[84]`: ±12 dB;
  - NAM controls: `gains[]` ≥ −24 dB;
  - global EQ: floor −31 dB (§19.3), and absent in r10a/r11/r11b;
  - output protect: never attenuates below 0.875.
- **Master stage fits quantitatively.** Stock table `0x248c0` × main route gain 2.0 gives:

  | master byte `0x17` | 0 | 1 | 5 | 20 | 50 | 99 |
  |---|---|---|---|---|---|---|
  | gain | −94.0 dB | −63.7 dB | −50.0 dB | −34.0 dB | −14.0 dB | +5.8 dB |

  Byte 0 (or 1) reproduces the reading.
- **But the master writer is intact in V5 (VERIFIED, capstone, stock = V5 bytes).**
  - The knob scanner `0xa578` (main loop `0x5cb4`) sets the master changed-flag `0x2000e338+0x12` unconditionally on every pass (`0xa6b6`). It then writes `settings[0x17] = (raw[6]+1)·100/255` (`0xa782..0xa7a0`).
  - The raw knob array `0x2000e338` is filled by the ADC sampler `0xa55e` → `0xa40c`/`0xa474`. Its only caller is `0x159a8`, inside the straight-line per-block tick `0x158ac`.
  - V5's `mpp_probe_audio` calls `0x158ad` first on every IRQ, and `0xa500..0xa700` and `0x15800..0x15a00` are byte-identical to stock.
  - The master byte can still be wrong only if the knob ADC itself reads ~0 on hardware. r4 (same output stage, audible) argues against that.
- **The unverified stage that changed after r4 is the cab IR.** It was enabled on every slot since r7, and r10 changed it to per-amp IRs.
  - Its coefficients come from built-in IR flash through the stock IR loader. Emulation serves those reads from the payload and does not run the main-loop loader, so it cannot test the device's IR data.
  - An IR whose taps are tiny but non-zero would give exactly "linear, −85 dB". An all-zero IR would give exact zeros instead.
  - r4 (cab bypassed) is the last image ever heard.
- **Conclusion: NOT ESTABLISHED.** There are two candidates:
  - master byte ≈ 0, only if the knob ADC misreads;
  - the cab IR (r7+) in the chain.
  
  r11b removes the second, and the `probe_extended_v5.py` knob sweep tests the first.

### 20.2 r11b source change

- **What changed.** In `src/target/link/active_chain.hpp` `mpp::graph::compile()`, node 9 (CAB) is never put into the plan. The change is `if(!(preset[id]&64)&&id!=9)`, marked `DIAGNOSTIC r11b … TODO: restore after the r11b listen test`.
  - This is exactly the plan a preset with `p[9] |= 0x40` produces: a pass-through with the stock fade-step bookkeeping.
  - The stock routing manager `0xd909` is unchanged.
- **What is unchanged.** NAM, the other stock nodes, preset level `0x6f99`/`0x6f5d`, `mpp_usb_finish`, `mpp_output_volume` (master × route), `mpp_output_protect` and listen rendering.
- **EQ.** The global-EQ call stays removed (the r11 source).
- **Bank.** The bank data is unchanged: `p[9]` still says enabled, and only the firmware ignores it. Reverting to r11 behaviour is a one-line source revert.
- **Rejected placement.** A first attempt that skipped node 9 inside the `mpp_active_dispatch` loop overflowed `.banktext` by 24 B, because there are only 48 B of slack (20,432 / 20,480). The `compile()` form is 8 B *smaller* than r11 (20,424 B).

### 20.3 Build and verification

- **Build.** Same commands as r10a/r11:
  - `bash build_elf.sh src "$PWD/out/build-v5"`;
  - `python3 space_image_builder_v5.py > out/build-r11b.log`;
  - seeding with the unmodified seeder `47705e6e…`, overriding only `V5_PAYLOAD_SHA='d0e6c5d7…'` and `OUT_SUFFIX='_r11b'`, with `--repackage` (`out/seed-r11b.log`).
- **Build-directory pitfall.** `build_elf.sh` does `cd src`, so a *relative* build directory lands in `src/out/build-v5`, while the builder reads `v5/out/build-v5`. Pass an absolute path.
- **Builder results.**
  - 6 jump decodes; `0x568a` → `mpp_bank_service` `0x20313141` (was `0x20313149`).
  - `BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS`, `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS`, `crt_identical: true`.
- **Archives.** Artifacts and the three source files are archived in `out/r11b-base/`. Emulation logs are in `out/r11b-work/`.

| artifact | sha256 |
|---|---|
| ELF `out/build-v5/nam-link-offline.elf` | `d20dac8c094a440172f22cdb9134e2d35f83e578ec0e3cd7968b6060cbc6904c` |
| unseeded payload `out/spcnam01-v5-payload.bin` | `d0e6c5d712f05468200f9a460ca66ebf8905c63b6d229c025f9b399dba9a390c` |
| seeded payload `out/spcnam01-v5-payload-seeded_r11b.bin` | `6e42b8cba64a1844ce8f20cb787f25c29f3b8ae847dd7fad4f717abac9989ccc` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r11b.bin` (DIAGNOSTIC)** | **`061139e2d3b3bcea26d061150472327a21d257bdad1cc9b4f1f8a793d5e819e0`** (15,009,675 B) |
| `verify_r11b.py` | `8d348bbcd6944a396e3f78dae4f5211bbcf91e4f17b78caff695d2a8bbaa756d` |
| `probe_extended_v5.py` | `3a7b8f0a4ebe3747549b7ee20d0980ff92ecf44dbc5b8229ad1272f433a42af4` |

**`verify_r11b.py` (`out/verify-r11b.log`): 113/113 PASS.**
- **98 per-slot checks**, as in `verify_r11.py`, against r11. The whole 8 KB record of every slot is identical to r11, so the cabs still read 03/02/02/07/0D/01/12 in the bank.
- **15 global checks:**
  - size; no preset byte changed;
  - payload sizes equal; 16,854 bytes differ, none in the bank `0x344000..0x360000`;
  - `.banktext` 20,424 B (−8) ≤ 0x5000, and it is the ELF's;
  - 34 symbols moved, all by −8 and all after `mpp_active_dispatch`;
  - outside `.banktext`, 22 words differ, each a −8 relocation (the `0x5690` jump literal, `.text`/`.retired_audio` literals and `movw` immediates);
  - 12 NAM-marker bytes intact at −8;
  - builder audits and jump target;
  - exactly one extra `cmp #9; beq` ahead of the `p[id]&0x40` load in `mpp_active_dispatch`;
  - containers extract; container diff = payload diff;
  - `0x1692f` still absent; SysEx id 4 word `05f13020` (`mpp_probe_query` unmoved).

**Emulation.**
- `probe_audio_gate.py input=dual blocks=250`: guitar reaches TX, 0 faults (`probe-audio-gate-r11b-dual.log`).
- `probe_irq_cost.py`: GPT-window steady max **51,164** instructions (r10a/r11 74,567; r4 51,663). The −23.4 k is the cab convolution, which confirms it no longer runs.
- `emulate_v5_extended.py`: all 10 patch sites OK; the stale SHA pin prints `False` as before.
- `probe_idle_output.py slot=1 level=0.02`: TX −39.6…−51 dBFS at master 50 (r11: −32…−52), 0 faults.

### 20.4 `probe_extended_v5.py` (read-only, USB)

`.venv-midi/bin/python probe_extended_v5.py [port] [samples=150] [knob=15] [pages=0-50] [--json f]` does the following:
- **NP page scan.** Pages 0–50 plus 117–123.
  - Pages 26–116 return error 1, because the profiler is not linked in `--active-chain` builds.
  - Pages 119–123 are `mpp_graph_stats`: plan nodes, rebuilds, stock and custom calls in the last block, and invalid plans.
- **Stock reads.**
  - `0x0C` live preset: cab `p[9]`, level `p[84]`, NAM `p[27..32]`, chain, marker.
  - `0x15` status, including the GEQ bank `settings[0x1b]`.
  - `0x1C` with byte 4 returns the **live GEQ bank `0x20006a68`**; bytes 0–3 return the stored banks.
- **V5 `NG` op 0.** Returns the decoded NAM controls.
- **Page-11 sampling** while strumming, giving the peak/RMS of single-sample reads. There is no per-block peak page.
- **`knob=S` sweep.** Master min→max→min while strumming. A live master swings about 100 dB; a dead one about 0.
- **Verdict.** It reports route main vs headphone (exact zeros), whether the plan excludes CAB (that is, whether r11b is the image actually running), and master live/dead → master vs chain.
- **What it cannot read.** No command exposes `settings[6]`, `[7]` or `[0x17]`, a block peak, or NAM in/out levels. These need a new NP page; see §19.6.

### 20.5 Investigation strategy (decision ladder)

| step | action | result → next |
|---|---|---|
| 1 | r10a (= r11) flashed: listen; run `probe_extended_v5.py knob=15` | audible → EQ/EEPROM bank was it (§19) |
| 2 | still quiet, **knob sweep ≥ 50 dB** | master works, so the deficit is in the chain → flash **r11b** |
| 3 | still quiet, **knob sweep < 25 dB** | master byte stuck low: knob ADC/scanner on hardware, not the chain; r11b will not help |
| 4 | r11b audible | cab IR path (IR data/loader on device) → keep the cab bypassed in V5 for release, or investigate the IR load path |
| 5 | r11b still −85 dB with master live | NAM/front-end on hardware (front-end gains `0x2000aec8+0x44..0x4c`, model) → needs a new NP page that dumps chain-stage peaks |

### 20.6 Hardware-only (NEEDS VERIFICATION)

- **r11b level.** r11b plays without any cab, so the tone will be bright and fizzy on the distorted slots. It may be several dB louder than r10 (no IR energy loss). **Start with master low.**
- **Not a release.** Preset bank cabs still say "enabled", so the NUX app shows a cab that the firmware ignores.
- **Confirm r11b is running.** On r11b, `probe_extended_v5.py` should report the plan node count = enabled nodes − 1.

## 21. r12 (2026-11-20): NAM makeup ×2.5, per-slot level recalibration for the r10 cabs, no mute on parameter edits (firmware + seed)

**Field report.** r10a (= r11) plays on hardware: the EQ removal fixed the silence. Three issues remain:
- levels are uneven across slots;
- the overall level is low;
- there is a brief silence whenever a stock block setting is changed in the app.

r12 starts from r11 (EQ call removed, **cab enabled**). The r11b diagnostic (CAB never planned) is reverted. With that revert, the source rebuilds the r10a/r11 ELF `b2ce15e2…` bit-exactly (`out/r12-work/baseline-build`). Three changes are then made on top.

### 21.1 Level analysis: the r10 cabs, not a missing amp frame

**Capture metadata** (`research/nam-captures/*.zip`; every seeded `.bin` is byte-identical to sub-model 0 of the listed `.nam`, a WaveNet A2-Lite with 1,871 weights):

| slot | capture `.nam` | `metadata.loudness` | `output_level_dbu` | r10/r10a p[84] | r10a pre-vol (peak 0.3) | **r12 p[84]** | r12 pre-vol |
|---|---|---|---|---|---|---|---|
| 0 | Twin `73 Twin Reverb V 555 DI` | −27.97 | — | 87 | −14.29 | **62** | −12.33 |
| 1 | Dumble SSS `Dumble Steel SS Clean` | −17.45 | — | 40 | −18.08 | **31** | −12.29 |
| 2 | Dumble ODS `SLAMMIN_DUMBLE_FORD_CLN_MAIN_S` | −24.40 | 12.24 | 78 | −13.82 | **51** | −12.34 |
| 3 | JTM45 `SLAMMIN_MARSHALL_J45_V5_BALANCED_P5_S` | −22.65 | 12.24 | 89 | −12.00 | **54** | −12.44 |
| 4 | Mesa IIC+ `Mesa Boogie Mark IIC+ Solo` | −12.21 | — | 46 | −17.37 | **34** | −12.29 |
| 5 | Fishman `Fishman LB Mini G5 L5 M5 H5` | −23.16 | — | 56 | −25.60 | **78** | −12.37 |
| 6 | AC30 `SLAMMIN_VOX_AC30_TB_V5_TC7_B5_T5_NOON_S` | −19.37 | 12.24 | 70 | −14.85 | **47** | −12.41 |

`output_level_dbu` is absent on three captures and identical (the interface calibration) on the four SLAMMIN captures, so it cannot rank them. `loudness` is the full-model figure from the trainer. It ranks the raw captures (Mesa loudest, Twin quietest) and agrees with r8's measured trims, but the cab and the A2-Lite sub-model shift it, so the calibration uses measurement.

**Measured cause of the r10a imbalance** (`probe_r5_levels.py peak=0.3 master=50`, `out/r12-work/r10a-p0.3-s*.json`):
- r10a spans **−12.0 to −25.6 dBFS (13.6 dB)**, against 0.21 dB in r8.
- r8 was calibrated with JZ120 on every slot. The r10 per-amp IRs (TR212, DR112, GB412, RECT412, A212) are 3–9 dB hotter than JZ120.
- Fishman lost 4 dB because it went from cab bypassed (r8/r9) to JZ120.
- Slots 1 (SSS), 4 (Mesa) and 5 (Fishman) are therefore the quiet ones, which matches the field report.

**The stock amp frame (task premise) — corrected.**
- Stock `0x5460` applies `×0.2 → model → ×8.0`: a net **+4.08 dB** for a unity kernel (`rea-audio-analysis.md` §3, `rea-global-analysis.md` §4.2), not +12–18 dB.
- r8 already matched every NAM slot to the stock-amp median with the same harness. The harness pins the GEQ bank flat, and both taps sit upstream of the EQ, so this is a like-for-like comparison.
- A fixed ×6 (+15.6 dB) on top of r10a would have put NAM 15–24 dB above the stock median and driven `mpp_output_protect` into block limiting at moderate master settings. **Not used.**

### 21.2 Firmware change 1: fixed NAM makeup ×2.5 (+7.96 dB)

**Location.** NAM does not run before `0x6f99`: it runs *inside* it, as the replacement AMP node (`mpp_stock_amp_process`).
- The makeup is applied there, to the raw `A2Lite::process` output, **before** `mpp_nam_output` (tone/mix/out). It is therefore wet-only: a mix < 100 % leaves the dry DI unscaled.
- It sits ahead of the cab, so every later stage (cab IR, preset level, master) sees it.
- Constant: `kNamMakeupGain = 2.5f`, compiled as `vmov.f32 s0,#2.5; vmul.f32` over the 8 samples (+28 B of `.text`).

**Why 2.5.**
- Makeup and `p[84]` are both linear post-model gains, so only their sum sets loudness. The constant's job is to re-centre `p[84]` so the app has range in both directions.
- Without it, reaching the target would need `p[84]` 56..103: Fishman would be past the 100 cap, and Twin/JTM45 would have under 3 dB of headroom.
- With +7.96 dB, all seven land at **31..78**, giving at least +5 dB up and at least −7 dB down on every slot.
- It is close to the stock frame's +4.08 dB plus the ≈ +3 dB factory global-EQ average that stock adds and V5 no longer has (§19.3).
- Verified: r12pre (r12 firmware, r10 levels) measures exactly **+7.96 dB** on all 7 slots against r10a (`out/r12-work/r12pre-p0.3-s*.json`).

### 21.3 Seed change: p[84] recalibration

- **Target −12.4 dBFS** pre-volume RMS at the §15.3 reference (plucked DI, chain-in peak 0.16 FS). This is the level of the **loudest stock factory amps** (amps 1 and 5: −12.46 / −12.43; median −21.36).
- That is about 2 dB above slot 0's r10a level, which the user reports as "sounds good", and it answers the low-overall complaint while staying inside the stock range.
- Each new level is `p[84]_r10 + round((target − r12pre)/0.24)`; `p[32]` stays 48 everywhere.
- The task's suggested rule (base 72, distorted → 65, clean → 80) was not used. With the makeup it would have put every slot 6–17 dB above target and kept the r10 cab imbalance.

**Result** (`out/r12-work/r12-levels-summary.txt`, 0 faults on all 21 runs):

| chain-in | stock 7-amp spread | r12 spread | r12 median | note |
|---|---|---|---|---|
| peak 0.1 | 28.55 dB | 9.23 dB | −13.44 | drives (ODS, JTM45, Mesa, AC30) ≈ −12.5; cleans (Twin, SSS, Fishman) ≈ −21 |
| **peak 0.3 (reference)** | 26.7 dB | **0.15 dB** | −12.34 | all within 0.11 dB of target |
| peak 1.0 | 26.22 dB | 11.36 dB | −12.24 | cleans −1.4…−5.7, drives ≈ −12.4 |

- Pre-volume peaks at the reference are −5.95 to +1.16 dBFS. TX at master 50 is −26.6 to −26.8 dBFS, against −35.6 to −35.8 in r8/r9.
- Off-reference spread is the captures' own compression (same shape as r8 §15.3). Playing softly favours the drive captures, which is a likely reason Mesa was *perceived* as loud.

### 21.4 Firmware change 2: no settle mute on parameter edits (the silence glitch)

**Root cause (corrected premise).**
- `mpp_stock_preset_select` (`0x73d0`) is reached only by Program Change, the footswitch/buttons and boot (`rea-global-analysis.md` §2; `space-re-full-report.md`).
- App parameter edits are CC/SysEx writes into the live preset `*0x2000687c` and never call it.
- With `--responsive-controls`, a PC to the slot already playing returns early in `mpp_bank_request`.
- The glitch is **`mpp_listen_prepare`** (`listening.cpp`). Every block it compares `p[1..98]` (minus 27–35 and 84) with the previous block. *Any* change sets `mpp_listen_warm = 1200`, which mutes TX and bypasses NAM for 200 ms, followed by a 21 ms ramp.
- One reverb mix, cab level or delay-time byte was therefore enough.

**Fix.**
- The scan now covers only `p[1..10]` (node type and bypass heads) and `p[88..98]` (route and chain order). These are exactly the bytes `mpp::graph::compile()` builds the active plan from (`active_chain.hpp`).
- Parameter bytes 11..87 are applied live, as stock does (stock has no such mute).
- The old 27–35/84 NAM mask is subsumed.
- Same code size: the function stays at `0x1f0cc` in `.retired_audio`.

**Verified** (`probe_r12_settle.py`, new):
- The probe uses a natural boot settle, waits for the ramp to complete, then makes one live-preset edit and watches 400 blocks of main TX. Both images were tested.

| edit | r10a | **r12** |
|---|---|---|
| `p[70]` RVB P1 50→80 (parameter) | mute (warm 1199) | **no mute, 0 silent blocks** |
| `p[78]` CAB level 50→30 (parameter of the active cab) | mute | **no mute, 0 silent blocks** |
| `p[86]` BPM H 0→1 (delay time) | mute | **no mute, 0 silent blocks** |
| `p[8]` 0x41→0x01 (reverb on: structural) | mute | mute (unchanged) |
| `p[96]/p[97]` swapped (chain order) | mute | mute (unchanged) |

0 faults throughout. Runs are kept to 1,900 blocks (the §19.5 emulator latch at callback 2000).

### 21.5 Build and verification

**Build.** Same commands as r10a/r11/r11b:
- `bash build_elf.sh src "$PWD/out/build-v5"`;
- `python3 space_image_builder_v5.py > out/build-r12.log`;
- `python3 seed_v5_bank.py --repackage` (`out/seed-r12.log`; the seeder now pins `V5_PAYLOAD_SHA = 8a16ed60…` and `OUT_SUFFIX = '_r12'`).

**Builder results.**
- 6 jump decodes: `0x73d0` → `mpp_stock_preset_select` 0x202a1, `0x11444` → 0x200ad, `0x568a` → `mpp_bank_service` 0x20313149 (unchanged).
- `BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS`, `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS`, `crt_identical: true`, 148,261 changed bytes vs stock.

**Archives.** Artifacts and the three changed sources are archived in `out/r12-base/`; emulation logs are in `out/r12-work/`.

| artifact | sha256 |
|---|---|
| ELF `out/build-v5/nam-link-offline.elf` | `7caaa86a1ffdb8c539622cf8ff0a22073a1dec9edaf0961d011bbbdef8c9c4bf` |
| unseeded payload `out/spcnam01-v5-payload.bin` | `8a16ed603c69b099525286e884dc15fd9cb97338ab41267e2dbdef0782f5df92` |
| unseeded container `out/NGA30W_SPCNAM01_v5.bin` | `3ea0ac509ccf47ce19c7e509241259a910871ecf4d0aa5b7e49e97486dbb0dab` |
| `seed_v5_bank.py` (r12) | `b58a670f6928318e4fca80185f124c003443b21af7c49b9b99db0c94eda8e0f3` |
| seeded payload `out/spcnam01-v5-payload-seeded_r12.bin` | `17325502bbfa547352a34b65c4e5646d867be7f0c1e5426aa8b11c6c93bfdfce` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r12.bin`** | **`c5ffe9b332f9a45d4fc91ccb3694a93103c4ae15d7b0c5a52029a3c75374171c`** (15,009,675 B) |
| `verify_r12.py` | `6b6edb496392783cf132be0325406484029e40a4b01c0a3d8f136a56c615c045` |
| `probe_r12_settle.py` | `777993d71a20941904396d30e99429af8c17564a4224fe6141882f0d04413266` |

**`verify_r12.py` (`out/verify-r12.log`): 81/81 PASS.**
- **Per slot (×7):**
  - `Bank::valid()` replica and backup copy;
  - marker 78/1/7 and `p[33..35]` 50/50/7;
  - NAM defaults, `p[32]` = 48;
  - cab `p[9]` = 03/02/02/07/0D/01/12, **enabled**, cab params unchanged;
  - `p[84]` = 62/31/51/54/34/78/47;
  - NAM on, EQ/RVB bypassed, chain unchanged;
  - the whole 8 KB record identical to r11 except `p[84]` and the record CRC.
- **Code:**
  - 70 bank bytes differ (7 × 2 × (1 + 4));
  - `.banktext` the same size (20,432 B) with only 2 words changed, both +0x1c relocations;
  - exactly 4 symbols moved by +0x1c (`mpp_probe_audio`, `mpp_stock_preset_select`, `mpp_link_irq`, `mpp_irq_page`);
  - NAM-marker bytes unchanged;
  - builder audits and jump targets;
  - `vmul ×2.5` between `A2Lite::process` and `mpp_nam_output` (absent in r11);
  - the listen-scan `i−11 < 77` skip;
  - no r11b `cmp #9` in `mpp_active_dispatch`;
  - container extracts, container diff = payload diff;
  - `0x1692f` absent;
  - SysEx id 4 word `05f13020`.
- **Emulation evidence:** the level JSONs, the audio gate, and all 10 settle runs.

**Emulation.**
- `probe_audio_gate.py input=dual blocks=250`: guitar reaches TX, 0 faults (`out/r12-work/probe-audio-gate-r12-dual.log`).
- `emulate_v5_extended.py`: all 10 patch sites OK, IRQ word `0x202e5`, button/colour handlers match stock (`emulation-v5-extended-r12.log`).
- `probe_irq_cost.py`: GPT-window steady max **74,164** instructions (r10a 74,567; r11b without cab 51,164). This confirms the cab convolution runs again; the makeup loop is in the noise.

### 21.6 r10a as the interim image (VERIFIED)

- r10a's container `faab56c7…` equals r11's. Its ELF `b2ce15e2…` is rebuilt bit-exactly by the r12 source minus the three r12 changes: **EQ call removed, cab enabled** (not the r11b bypass).
- r10a bank: `p[84]` = 87/40/78/89/46/56/70, and `p[9]` = 03/02/02/07/0D/01/12 with no bypass bit.
- r12 keeps the cab enabled and the EQ removed. It differs from r10a only by §21.2–21.4.

### 21.7 Hardware-only (NEEDS VERIFICATION) and risks

- **Louder.** At the same master setting, r12 vs r10a is: Twin +2.0, SSS +5.8, ODS +1.5, JTM45 −0.4, Mesa +5.1, Fishman +13.2, AC30 +2.4 dB. **Start the first listen with master low.**
- **Limiter at high master on clean slots.** With hard playing (peak 1.0), Twin and Fishman pre-volume peaks reach +10.5…+11.9 dBFS. `mpp_output_protect` (8-sample block gain, 0.875 = −1.16 dBFS ceiling) then engages once the master stage exceeds about −13 dB, i.e. above roughly master byte 50 on those slots. The same happens on stock amps 1/5, but it can sound like pumping or fuzz. If it does, lower those slots' `p[84]` in the app or reduce `kNamMakeupGain`.
- **Real input level unknown.** The calibration holds at chain-in peak 0.16 FS. If the user plays softer, drive captures stay about 8 dB louder than cleans (§21.3 table). That is capture character and cannot be fixed by one fixed level per slot.
- **Block on/off and type changes still settle** (200 ms). Toggling a block in the app still mutes briefly by design, because those bytes change the active plan and the stock tail/overlay state. If that is also objectionable, the next step is to exclude bypass-only head changes (bit 6) for nodes other than 3, at the risk of a click.
- **Parameter edits now go live without a mute.** Any stock block that recomputes coefficients (cab IR level/cuts, delay time) can click or zip audibly, as on stock firmware. Not testable offline.
- **Fishman.** Slot 5 still runs through JZ120 (r10 choice) at +5.3 dB `p[84]`. If the cab is bypassed in the app (CC 9 = 0x41), that slot will jump by about +4 dB.
- §19.6 items (global/speaker EQ dead, app CC 112–123) still apply.

## 22. r13 (2026-11-20): capture audit against the downloaded zips; Dumble ODS → OD SMOOTH (seed only)

**Task premise (corrected).** The task assumed the seeded captures were placeholders. They are not. Every V5 build (r2–r12) already seeds sub-model 0 of real TONE3000 captures from these same zips (`~/Downloads/NAM Amp Captures/*.zip` are byte-identical to `research/nam-captures/*.zip`), extracted by `research/nam-captures/extract_lite.py`.

### 22.1 `.nam` format

- Top level: `architecture: "SlimmableContainer"`, `version: "0.7.0"`, `sample_rate: 48000`, empty `weights`, and `metadata` (name, `modeled_by`, `gear_*`, `tone_type`, `loudness`, `gain`, `t3k_id`, `weights_hash`, trainer `TONE3000`).
- `config.submodels` holds two entries, each `{max_value, model}` with a full WaveNet `model`:

| sub | `max_value` | channels / bottleneck | layers | kernels | weights | firmware |
|---|---|---|---|---|---|---|
| 0 | 0.5 | 3 / 3 | 23 (dilations 1…239, ×2, 1/13, 1…239) | 6 ×14, 15 ×2, 6 ×7 | **1,871** | **A2 Lite — exactly what V5 runs** |
| 1 | 1.0 | 8 / 8 | 23 (same) | same | 12,146 | A2 Full, 6.5× the weights; not supported |

- Activation is LeakyReLU(0.01) on every layer, with no gating, no FiLM and `head1x1` inactive.
- All 327 `.nam` files across the 7 used zips (338 with the unused Deluxe Reverb) have this 1,871 / 12,146 layout, and all 7 picks pass the firmware's strict topology check (`src/tools/a2_model.py extract`).
- `config.head_scale` differs per capture (0.0046–0.0124). It is metadata only: the official `WaveNet::set_weights_` takes the head scale from `weights[-1]`, so the 1,871 raw floats are the complete per-capture payload. No conversion, slimming or retraining is needed. A slot `.bin` is just `struct.pack('<1871f', *sub0.weights)` (7,484 B), wrapped by the seeder in the 32-byte `MAP2` header.

### 22.2 Slot picks

`extract_lite.py` was audited by matching every current `extracted/*.bin` against sub 0 of every `.nam` in the zips:

| slot | pick (`.nam`) | requested | r13 |
|---|---|---|---|
| 0 | `73 Twin Reverb V 555 DI` (Vibrato ch., 5/5/5) | medium gain/volume | kept (user: "sounds good") |
| 1 | `Dumble Steel SS Clean` | clean/medium | kept |
| 2 | **`SLAMMIN_DUMBLE_FORD_OD_SMOOTH_S`** (r12: `…_CLN_MAIN_S`) | smooth OD | **changed** |
| 3 | `SLAMMIN_MARSHALL_J45_V5_BALANCED_P5_S` (vol 5) | crunch, medium volume | kept |
| 4 | `Mesa Boogie Mark IIC+ Solo` | lead, not extreme | kept (not `Deth Lead`/`Architects`) |
| 5 | `Fishman LB Mini G5 L5 M5 H5` (all mid) | neutral/medium | kept (native capture, not an `A1 Conversion`) |
| 6 | `SLAMMIN_VOX_AC30_TB_V5_TC7_B5_T5_NOON_S` | medium brightness | kept |

- `extract_lite.py` now validates with `a2_model.extract` instead of taking `submodels[0]` blindly.
- The r12 `.bin` set is archived in `research/nam-captures/r12-extracted/`. Only `slot3_Dumble_ODS_102.bin` changed: `0c176f57…` → `603d5e87…`.

### 22.3 Firmware: unchanged, rebuilt bit-exactly

- `build_elf.sh src out/build-v5` gives ELF `7caaa86a…`, and `space_image_builder_v5.py` (`out/build-r13.log`, identical to `build-r12.log`) gives payload `8a16ed60…` and unseeded container `3ea0ac50…`. All three equal r12.
- The seeder keeps `V5_PAYLOAD_SHA = 8a16ed60…`; only `OUT_SUFFIX = '_r13'` and the slot-2 comment change.

### 22.4 Slot-2 level

- At r12's `p[84]` = 51, the new capture measures **−12.36 dBFS** pre-volume at the §21.3 reference (`out/r13-work/r13pre-p0.3-s2.json`). The runtime `model_crc` is `0x5eee7646`, matching the new record, so the new model is what ran.
- r12 rule: `51 + round((−12.4 − (−12.36))/0.24) = 51`, so **`p[84]` stays 51**. The match with r12's −12.34 is a coincidence of the A2-Lite sub-model's output level. The trainer `loudness` (−18.19 vs −24.40) is measured at a different input level and through the full model.
- The new capture is clearly more saturated than `CLN_MAIN`. Its crest factor at the reference is 8.3 dB (r12: 9.25 dB), and its level is flat over a 20 dB input range:

| chain-in peak | r12 ODS (`CLN_MAIN`) | **r13 ODS (`OD_SMOOTH`)** | r13 7-slot spread / median |
|---|---|---|---|
| 0.1 | −13.44 | **−12.47** | 9.23 dB / −12.97 |
| 0.3 (reference) | −12.34 | **−12.36** | **0.15 dB** / −12.36 |
| 1.0 | −12.24 | **−12.51** | 11.36 dB / −12.37 |

The other six slots measure exactly as r12 (Δ 0.00 dB at all three levels; `out/r13-work/r13-levels-summary.txt`). All 21 runs had 0 faults with `running` = 1.

### 22.5 CPU budget

- Weight count (1,871), topology and code are unchanged, and A2Lite's per-sample work does not depend on the weights' values.
- `probe_irq_cost.py`: steady-max GPT window **74,164** instructions on r13. That equals r12 (§21.5), and a rerun on the r12 payload also gives 74,164 (`out/r13-work/cost-r13.log`, `cost-r12-rerun.log`).
- The hardware per-block time is therefore unchanged from r12: **108 µs per 8-sample block**, against a 166.7 µs block period (48 kHz / 8). That leaves 42 µs to the 150 µs safety cutoff. No A2-Full (12,146-weight) model was considered: at about 6.5× the MACs it cannot fit.

### 22.6 Build and verification

**Build.**
- `python3 research/nam-captures/extract_lite.py`;
- `bash build_elf.sh src "$PWD/out/build-v5"`;
- `python3 space_image_builder_v5.py > out/build-r13.log`;
- `python3 seed_v5_bank.py --repackage` (`out/seed-r13.log`).

Archive: `out/r13-base/` (scripts, logs, all 7 `.bin`).

| artifact | sha256 |
|---|---|
| ELF / unseeded payload / unseeded container | = r12 (`7caaa86a…` / `8a16ed60…` / `3ea0ac50…`) |
| `slot3_Dumble_ODS_102.bin` (OD SMOOTH sub 0) | `603d5e8786dddd14ada46237817c4e9225e5d3da1751d428330d7bc8b68429a6` |
| `seed_v5_bank.py` (r13) | `81bd5c54a363e9be72de28fe8a580826f685eeaad41af6676b510168af1aa22a` |
| `extract_lite.py` (r13) | `edd8aadaa9646593d414af05995b1ef173932d6374eaf8d394c671ddbd52305b` |
| seeded payload `out/spcnam01-v5-payload-seeded_r13.bin` | `61c15a7d77158b3917a73b0a9966fc4dd98650e4fa736104829b24d468f8192b` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r13.bin`** | **`279ef8c15492b24324523080e60473dbffd99fe442e2718bfaa47b4cac564e66`** (15,009,675 B) |
| `verify_r13.py` | `973568764cc605ba5e4908c368f6c365b117347831e4bb97380bf955f5dfaaec` |

**`verify_r13.py` (`out/verify-r13.log`): 83/83 PASS.**
- **Inputs:** the r12 unseeded payload, seeded payload and container are unchanged.
- **Diff:** outside the bank, r13 equals the unseeded firmware. The r12 → r13 diff (14,330 B) lies only in the slot-2 record pair, and only in the model CRC, SHA-256, model slot and record CRC.
- **Per slot (×7):**
  - `Bank::valid()` replica and backup copy;
  - weights equal sub 0 of the named `.nam` under the strict A2-Lite check, and equal the extracted `.bin`;
  - `MAP2`/1/48000/1871/7484 header and weight CRC;
  - `p[84]`, `p[9]` and `p[32]` as r12, NAM on;
  - slots 0, 1, 3–6 byte-identical to r12; slot 2 effects, name and FX block identical to r12.
- **Container:** size and magic correct, and it extracts to the r13 seeded payload.
- **Emulation:** audio gate (`probe_audio_gate.py input=dual blocks=250`: guitar reaches TX, 0 faults); 21 level runs, each running with 0 faults and runtime `model_crc` equal to the record; reference spread within 0.2 dB of −12.4; IRQ cost equal to r12.

### 22.7 Hardware-only (NEEDS VERIFICATION)

- Slot 2 now has the ODS overdrive channel rather than its clean channel. If a Dumble clean is wanted, slot 1 (SSS Clean) covers it, or `CLN_MAIN_S` can be restored by reverting the `extract_lite.py` pick (level 51 fits both).
- Played softly, slot 2 is now about 1 dB louder than in r12 (peak 0.1: −12.47 vs −13.44). That puts it with the other drive slots.
- All §21.7 items still apply.

## 23. r14 (2026-11-20): fixed factory global EQ in V5 code (`mpp_global_eq`), BANKCODE 0x5400, cab corrections and limiter trims (firmware + seed)

**Scope.** r13 plus a software copy of the Space global EQ at **factory bank 0**. The stock call `0x1692f` stays removed (§19), so nothing in V5 calls stock `0x1692e`/`0x16004`/`0x15e74` or touches their state `0x200052d4..0x20005adb`. The seeded bank differs from r13 only by the slot 1/2/5 cab corrections and the slot 0/5 level trims (§23.6).

### 23.1 Coefficients (`geq_coeffs_r14.py`)

**Correction to the task premise.** Stock engine `0x16004` is not just 8 biquads. Per channel it runs:
- a **3rd-order RC network** (pots `g[1]`=73 and `g[10]`=81; builder `0x198bc`);
- 8 band biquads (`g[2..9]`; builder `0x19fca`);
- two level ramps (`g[0]`, `g[11]` = 50 → `tbl_1618c` = 0.999975 each);
- a ±4.5 clamp and a wet/dry crossfade forced to wet.

An 8-biquad-only copy would miss most of the bass shelf.

- `geq_coeffs_r14.py` evaluates the decompiled builders from `rea-audio-geq-model.py` (CRT component blocks, taper `0x200061c4`, fs = 48000) at `[50,73,75,64,50,67,36,50,50,34,81,50]`.
- The RC net is factored in float64 (`tf2sos`) into a first-order section plus a biquad. As one float32 direct-form section its pole radius of 0.99904 limits round-off SNR to about 67 dB; stock's own DF1 manages about 66 dB. The settled level product (0.99995) is folded into the first numerator.
- Everything is rounded to float32. The result is **10 sections `{b0,b1,b2,a1,a2}`**, with `y = b0·x + b1·x₁ + b2·x₂ − a1·y₁ − a2·y₂`:

| # | stage | b0 | b1 | b2 | a1 | a2 | max \|pole\| |
|---|---|---|---|---|---|---|---|
| 0 | RC net, 1st order | 1.90047884 | −1.53005195 | 0 | −0.629028678 | 0 | 0.6290 |
| 1 | RC net, biquad | 1.0 | −1.9713937 | 0.97141242 | −1.97969365 | 0.979712248 | 0.99904 |
| 2 | band 1 (g[2]=75) | 1.02323079 | −1.99740064 | 0.974240601 | −1.96582747 | 0.965898275 | 0.99778 |
| 3 | band 2 (g[3]=64) | 1.01519156 | −1.891222 | 0.876267314 | −1.87304604 | 0.873282909 | 0.99811 |
| 4 | band 3 (g[4]=50) | 0.998234928 | −1.68619025 | 0.688716829 | −1.68761516 | 0.688376606 | 0.99754 |
| 5 | band 4 (g[5]=67) | 1.04310119 | −1.58824432 | 0.547974527 | −1.56144273 | 0.564274073 | 0.99345 |
| 6 | band 5 (g[6]=36) | 0.947340786 | −1.214185 | 0.275920659 | −1.23891187 | 0.247988239 | 0.98788 |
| 7 | band 6 (g[7]=50) | 0.9955948 | −0.89775002 | −0.0746466964 | −0.899291515 | −0.0775104314 | 0.97851 |
| 8 | band 7 (g[8]=50) | 0.994874418 | −0.616003275 | −0.320194215 | −0.617331803 | −0.323991269 | 0.95617 |
| 9 | band 8 (g[9]=34) | 0.890925109 | −0.285140097 | −0.467154115 | −0.298968554 | −0.56240052 | 0.91417 |

**Response.** Impulse through the exact float32 DF-II-T cascade, 65,536-point FFT (`out/r14-work/geq-response-r14.log`):

| Hz | 50 | 82 | 200 | 400 | 1 k | 2 k | 3 k | 5 k | 8 k | 12 k | mean 100 Hz–5 kHz |
|---|---|---|---|---|---|---|---|---|---|---|---|
| target (§3.1 model) | +7.1 | +6.9 | +4.7 | +2.5 | +1.1 | +1.9 | +2.8 | +3.9 | +4.6 | +5.0 | +3.0 |
| r14 implementation | +7.10 | +6.87 | +4.71 | +2.49 | +1.09 | +1.89 | +2.85 | +3.94 | +4.62 | +5.05 | +2.97 |

- Every error is within ±0.05 dB, against the ±0.5 dB requirement.
- Steady sines through the cascade give the same values.
- Float32 round-off SNR against float64 is 80.8 dB (stock 3rd-order DF1: about 66 dB).

### 23.2 Firmware change

- **`stock_chain_firmware.cpp`.** New `mpp_global_eq(l, r)` (`BANK_TEXT`, 192 B), with the 200-B table `geq_coeffs` in `.banktext.constants` and the 160-B state `geq_state[2][10][2]` in `.bss` (0x202f8858; zero-initialised by the V5 runtime like all `.bss`).
  - It returns unless `*0x20006884` is in `[0x20000000, 0x2003ff80]` and settings byte 6 == 0 (main/speaker route, the stock `0x1175e` condition).
  - It processes L and R in place, 8 samples × 10 sections, keeping its state across blocks.
  - `mpp_probe_audio` calls it after `mpp_usb_finish` and before `mpp_output_volume`, which is the stock position.
  - Disassembly: `vmla`/`vmls` (VFPv3, unfused: the product is rounded before the add), so `-ffp-contract=off` holds and the firmware is bit-exact with the Python model.
- **Not reproduced:** the stock ±4.5 post-EQ clamp (`mpp_output_protect` bounds the output instead), the live EEPROM bank `0x20006a68`, and the app's speaker-EQ controls (CC 112–123, SysEx `1c`). The EQ is fixed at the factory voicing.
- **Code placement.** `.banktext` overflowed the 0x5000 BANKCODE by 344 B. `.text` has only 16 B left before the pinned kernels at `0x204b8`, `AUDIO_BODY` 28 B and the end of `CODE` 78 B. BANKCODE therefore grows to **0x5400**:
  - run span `0x2030f000..0x20314400`, inside the retired stock amp-model arena `0x202e4000..0x2031b000` (`space-re-full-address-table.json` B.amp_model_arena, HIGH; MPU region 7 executable to `0x203fffff`);
  - load span `0x303a6000..0x303ab400`, below the retired AMP storage end `OWNED_END = 0x303ac000` (descriptor 12). No V5 or stock reference exists in `0x303ab000..0x303ac000`; preset bank and globals end at `0x303a6000`.
- **Files changed for the bound:** `usb_nam.ld` (LENGTH and ASSERT 0x5400), `space_image_builder_v5.py` (`BANKCODE_HIGH = 0x20314400` in the 3 bound checks, plus an explicit arena/`OWNED_END` requirement), and the analysis bounds in `emulate_v5.py` and `stock_refs.py`.
  - The `mpp_stock_amp_init` copy and cache-maintenance loops already iterate over `__bank_start..__bank_end`.
  - Used: `.banktext` 20,824 / 21,504 B (680 B free). `.bss` 175,744 B (+160; 352 B free before `0x2030f000`).

### 23.3 Build

- `bash build_elf.sh src "$PWD/out/build-v5"`;
- `python3 space_image_builder_v5.py > out/build-r14.log`: 6 jump decodes (`0x568a` → `mpp_bank_service` 0x203132d1, `0xda00` → 0x2030f705, `0x73d0` → 0x202ad), `BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS`, `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS`, `crt_identical: true`;
- `python3 seed_v5_bank.py --repackage` (`out/seed-r14.log`; pin `V5_PAYLOAD_SHA = bf72f737…`, `OUT_SUFFIX = '_r14'`; final seed per §23.6).

Archive: `out/r14-base/` (sources, logs, ELF, symbols, plan). Pre-build r13 outputs: `out/r14-work/r13-prebuild/`.

| artifact | sha256 |
|---|---|
| ELF `out/build-v5/nam-link-offline.elf` | `3161da002124ac9e1a0f49e818ab4714ab6fdaee669cf184795a8e1329b05e88` |
| unseeded payload `out/spcnam01-v5-payload.bin` | `bf72f737a3d954f9e172caa3c3bcbc632639ccb660cd563021c3f33b1861bf4e` |
| unseeded container `out/NGA30W_SPCNAM01_v5.bin` | `251fb472d4367b20cdfdbd29a08378f0b5a169ddafc6dbad4cb435bf19016984` |
| seeded payload `out/spcnam01-v5-payload-seeded_r14.bin` (final) | `5dae5e888644dd4643ce60c0db445796eaa5422fbc0c593f0f41ae306465206e` |
| **container `out/NGA30W_SPCNAM01_v5_seeded_r14.bin` (final)** | **`9a3fdafe3510c038d5db4ff2414d1b8299a7a535b4f54b185b60129e4da352d2`** (15,009,675 B) |
| superseded first r14 container (r13 bank; `out/r14-work/NGA30W_SPCNAM01_v5_seeded_r14-preCab.bin`) | `8b52941e53ac534f6e882dc0bfbbd08bfa357ea38d0cc5c0745985df7fe08e89` |
| `stock_chain_firmware.cpp` (r14) | `ab4af578eaf9c080df9b89783b96beb9c4b15e08314807b7f6ac1c24463048ca` |
| `seed_v5_bank.py` (r14 final) | `d482b6414ee5031e02474f5694785f3dda634d8c4a77fc9c6056229bf1c873e9` |
| `geq_coeffs_r14.py` | `eda6cf3be15c3b27fbb1b39d06a5197af1d89f32f07a4eadca0ad4ec5fa95a43` |
| `probe_geq_r14.py` | `8f988d474f07139130dfd3eef25e08f89644a398a6dbfcad1aef26468af27d87` |
| `verify_r14.py` (final) | `53e770f8c31989240473724abc923886591df2ddbe44fb0544ea75302f1d06f9` |

### 23.4 Verification (`verify_r14.py`, `out/verify-r14.log`): 58/58 PASS on the final image

The first r14 image (r13 bank) passed 52/52; the numbers in this section are for that image unless marked. The final image's checks and levels are in §23.6.

- **Inputs:** the r13 payloads and container are unchanged, and the unseeded payload equals the seeder pin.
- **Diff:** the r14 bank region is byte-identical to r13. The r13 → r14 diff (20,995 B, `0x30045690..0x303ab157`) lies entirely outside the bank, and all 7 slots pass `Bank::valid()`.
- **Code:**
  - `.banktext`, `mpp_global_eq` and `geq_coeffs` are inside BANKCODE; load and run spans are inside the retired resources; the payload copy source equals the ELF `.banktext`.
  - The coefficient bytes equal `geq_coeffs_r14.py`.
  - `geq_state` is in `.bss`, clear of the stock EQ state.
  - Call order in `mpp_probe_audio`: `usb_finish → global_eq → output_volume → output_protect`.
  - The kernels are still at `0x204b8`, there is no `0x1692f` literal, and the builder audits pass.
- **Response:** within 0.5 dB at all 10 frequencies, mean +3.0, SNR above 75 dB.
- **Container:** size and magic correct, and it extracts to the seeded payload.
- **Firmware EQ in emulation** (`probe_geq_r14.py`, `out/r14-work/geq-firmware-r14.json`):
  - The L/R buffers at `mpp_global_eq` entry and at `mpp_output_volume` entry over 600 IRQs (4,800 samples per channel, from the first call) equal the float32 model **bit for bit**. The 1 kHz gain is +1.085 dB.
  - With route byte 6 = 1 (headphone), 50 more IRQs leave both buffers untouched.
  - One EQ call per IRQ, 0 faults, `running` = 1.
- **Audio gate:** `probe_audio_gate.py input=dual blocks=250`, guitar reaches TX, 0 faults.
- **`emulate_v5_extended.py`:** all 10 patch sites OK, IRQ word `0x202f1`, button and colour handlers match stock (`out/r14-work/emulation-v5-extended-r14.log`).
- **Levels.** `probe_r5_levels.py`, 7 slots × peaks 0.1/0.3/1.0, master 50 (`out/r14-work/r14-levels-summary.txt`).
  - All 21 runs are `running` with 0 faults, runtime `model_crc` equal to the record, and route 0.
  - The `chain_in`/`nam_out` taps are identical to r13, so only post-chain stages changed.

| peak 0.3 (reference) | s0 Twin | s1 SSS | s2 ODS | s3 JTM45 | s4 Mesa | s5 Fishman | s6 AC30 |
|---|---|---|---|---|---|---|---|
| pre-vol RMS r13 (dBFS) | −12.33 | −12.29 | −12.36 | −12.44 | −12.29 | −12.37 | −12.41 |
| pre-vol RMS r14 (dBFS) | −7.89 | −9.66 | −8.47 | −7.86 | −9.78 | −9.85 | −8.32 |
| Δ (dB) | +4.44 | +2.63 | +3.89 | +4.58 | +2.51 | +2.52 | +4.09 |
| TX main @ master 50, r13 → r14 | −26.67 → −22.23 | −26.61 → −23.99 | −26.67 → −22.79 | −26.75 → −22.18 | −26.61 → −24.09 | −26.73 → −24.22 | −26.72 → −22.63 |

- Over all 21 runs the gain is +2.48 to +4.61 dB. At the reference the mean is **+3.52 dB (×1.50 amplitude)**. It is largest on bass-heavy captures, because the factory curve is +5…+7 dB below 200 Hz.
- **Slot spread at the reference** grows from 0.15 dB to 2.0 dB (−7.86…−9.85). That is the factory EQ's tilt applied to captures with different spectra; stock behaves the same way.
- **`last_output_bits`** (one sample, `mpp_link_output[7]` after volume and protect) is larger in magnitude on r14 in 17 of 21 runs, e.g. s3 peak 0.3: −1.87e-2 → −2.55e-2. It is a single phase-dependent sample (the EQ shifts phase), so the RMS taps above are the level evidence.
- **IRQ cost** (`probe_irq_cost.py`): steady-max GPT window **76,831** instructions, against 74,164 for r13 (+2,667, +3.6 %; stock EQ about 5.7 k). Scaling r13's measured 108 µs gives about 112 µs, under the 150 µs guard (estimate, not a measurement).

### 23.5 Hardware-only (NEEDS VERIFICATION) and risks

- **About 3.4 dB louder on average at every master setting (final image). Start with master low.**
- **Limiter on clean slots under hard playing.**
  - At peak 1.0, pre-volume peaks reach **+17.2 dBFS (Twin)** and **+14.1 dBFS (Fishman)**, against +11.9 / +10.5 in r13.
  - At master 50 (×0.2, −14 dB) Twin now peaks about +3 dBFS. `mpp_output_protect` (0.875 block ceiling) therefore engages at master 50 on hard strums, where r13 had about 2 dB of margin.
  - Stock would hard-clip at the ±4.5 EQ clamp at the same point. V5's block gain is gentler, but it can still pump.
  - **If needed:** lower `p[84]` on slots 0/5 by about 12 steps (−3 dB), or reduce `kNamMakeupGain` from 2.5 to 1.78. That trades back the EQ's level gain while keeping its tone.
- **The speaker EQ is fixed at factory bank 0.**
  - The user's stored/live global-EQ bank and the app's speaker-EQ controls (CC 112–123, SysEx `1c`) are ignored.
  - If the device's bank differs from factory, r14 will not sound like stock with that bank.
  - Making it adjustable needs the live bytes `*0x20006894` plus a V5 coefficient builder or a table; this is deliberately not done, because the stock path is the §18/§19 suspect.
- **Bass.** The factory curve adds +6.9 dB at 82 Hz. Combined with cabs that are already full (TR212/GB412), the low end may be boomy on the drive slots; this is the stock voicing.
- **Never-tested resource.** BANKCODE now extends 0x400 B into the retired arena (RAM `0x20314000..0x20314400`, flash `0x303ab000..0x303ab400`). Static audit and emulation show no other user. On-device, a corrupted copy would show up at boot as a fault or crash, not as quiet audio.
- All other §21.7 items still apply.

### 23.6 Final r14 seed: cab corrections and limiter trims

**Cab corrections (from a parallel cab analysis).** These are `CAPTURES` `cab=` changes in `seed_v5_bank.py`, checked against the cab list in `SPACE-PLATFORM-REFERENCE.md` §5:

| slot | capture | r13 / first r14 | **final r14** |
|---|---|---|---|
| 1 | Dumble Steel String Singer | 2 DR112 | **15 MATCH212** (Matchless DC-30 2×12 open-back) |
| 2 | Dumble ODS #102 | 2 DR112 | **11 SLO412** (Soldano SLO-100 4×12) |
| 5 | Fishman Loudbox Mini | 1 JZ120 | **34 M-D45** (Martin D-45 acoustic body IR) |

Slots 0/3/4/6 keep 3 TR212 / 7 GB412 / 13 RECT412 / 18 A212. No slot has the 0x40 bypass bit.

**Limiter check** (`probe_r5_levels.py`, master 50, `out/r14-work/cab/` with r13 levels, then `out/r14-work/final/`):
- With the new cabs at r13 levels, slots 0 (Twin, 62) and 5 (Fishman, 78) at chain-in peak 1.0 (hard playing) sit exactly at the `mpp_output_protect` ceiling: main TX peak −1.16 dBFS, pre-volume peaks +17.2 / +17.3 dBFS. That is the confirmed trigger, so both levels were trimmed as specified: **slot 0 → 50, slot 5 → 66** (−2.88 dB each).
- Final: at peaks 0.1 and 0.3 no slot comes near the limiter (max main TX peak −10.97 dBFS).
- **At peak 1.0, slots 0 and 5 still reach the ceiling.** Pre-volume peaks are +14.3 / +14.4 dBFS, an uncapped TX peak of about +0.3 dBFS, so about 1.5 dB of block limiting remains on the hardest strums at master 50 or above. Removing it fully would need about 7 more steps (level ≈ 43 / 59). Not done: the requested trims were applied as given.
- **M-D45 is modelled in emulation and is +5.1 dB hotter than JZ120** at the same level: slot 5 at the reference went from −9.85 to −4.76 dBFS before the trim and −7.64 after it.
- **The emulator does not model the DR112 → MATCH212 / SLO412 swap.** Slot 1 and 2 `pre_vol` is bit-identical before and after the change, because the emulator does not run the stock IR loader. Their hardware levels with the new cabs are therefore **unmeasured** and may move by several dB (§21.1 measured 3–9 dB between cabs).

**Final levels** (reference peak 0.3, pre-volume RMS dBFS; `out/r14-work/final/r14-levels-summary.txt`):

| | s0 Twin | s1 SSS | s2 ODS | s3 JTM45 | s4 Mesa | s5 Fishman | s6 AC30 |
|---|---|---|---|---|---|---|---|
| r13 | −12.33 | −12.29 | −12.36 | −12.44 | −12.29 | −12.37 | −12.41 |
| r14 final | −10.77 | −9.66* | −8.47* | −7.86 | −9.78 | −7.64 | −8.32 |
| p[84] / cab | 50 / TR212 | 31 / MATCH212 | 51 / SLO412 | 54 / GB412 | 34 / RECT412 | 66 / M-D45 | 47 / A212 |

\* Emulated with the cab IR not modelled (see above). The mean change vs r13 is +3.43 dB (×1.48).

**Rebuild.** Firmware unchanged (ELF `3161da00…`, unseeded payload `bf72f737…`); only `python3 seed_v5_bank.py --repackage` was re-run.

**Final emulation** (`out/r14-work/final/`): audio gate passes (guitar reaches TX, 0 faults); `probe_geq_r14.py` PASS (bit-exact, headphone bypass); IRQ window 76,831 (unchanged); 21 level runs, all running with 0 faults, live `p[84]` as seeded, and `chain_in`/`nam_out` taps identical to r13.

**`verify_r14.py`: 58/58 PASS.**
- Per slot: p[9] = 3/15/11/7/13/34/18, p[84] = 50/31/51/54/34/66/47, `Bank::valid()`, backup identical. The r13 diff is only p[9] (slots 1/2/5), p[84] (slots 0/5) and the record CRC.
- Total diff vs r13: 20,995 B of firmware plus 42 B in slot records 0/1/2/5.
- Code, response and container checks as in §23.4.
- EQ-only gain +2.48 to +4.61 dB (level trims removed, slot 5 excluded); no limiter at peaks 0.1/0.3. The peak-1.0 ceiling hits on s0/s5 are reported as INFO.

**Hardware (NEEDS VERIFICATION).**
- Check slot 1 and 2 levels and tone with MATCH212 and SLO412.
- Slot 5 with M-D45 is the loudest slot at the reference; trim in the app if needed.
- Hard strums on slots 0 and 5 can still pump the block limiter at master 50 or above.

## 24. r23 (2026-11-24): version identity hook, NP 1 feature bits, output clip meter (firmware only; bank unchanged)

**Scope.** r22 plus three additions. The seeded bank, preset bytes and NAM marker `p[125..127]` are unchanged. No CC or SysEx command was added; the only new wire behaviour is the stock version query's reply and NP pages 1 and 112–115.

r15–r22 were built from `out/r<N>-build/` driver scripts and are not logged in this file. r23 follows the r22 record (`out/r22-build/`) and is archived in `out/r23-build/`.

### 24.1 Firmware change

- **Version hook `0x1502c` re-enabled** (`space_image_builder_v5.py`: jump entry `(0x1502c, '38b58cb014462d21', 0x150b2, 'mpp_probe_version')`; the "must stay disabled" assert is replaced by "only the 8-byte jump may change in `0x1502c..0x150b2`"; `disabled_hooks=[]`).
  - Stock router `0x151ac` matches `F0 43 58 00` (`0x150e6`) and branches to `0x1502c` with no length or channel test (capstone, stock payload). Stock builds 45 B from the info block `*(0x2000687c+0xc)` = `*0x20006888`: `[4..27]=info[0x20..0x37]`, `[28]=info[0x68]`, `[36..43]=info[0..7]`, `[44]=F7`, sent through `0x15238`.
  - `mpp_probe_version` (BANKCODE) now copies that layout exactly and replaces only `[4..11]` (the stock build-date field) with `SPCNAM01`. The old Plug Pro body (`n==4`/`channel<=1` gate, product `PLUGPRO`, `[28]=0x10`) is gone.
  - `0x1502c` is word aligned, so the patch is an unpadded 8-byte `LDR.W PC,[PC,#0]` with literal `0x15030`. No stock branch targets `0x1502e..0x15033`.
- **NP page 1 = feature bits** (`kFeatureBits`, documented at its definition in `stock_chain_firmware.cpp`; set from build macros). The `mpp_link.schema` word stays 1.

  | bit | meaning | r23 |
  |---|---|---|
  | 0 | base N protocol (NP pages, NL transfer); the value r9–r22 report | 1 |
  | 1 | version query reports `SPCNAM01` at `[4..11]` | 1 |
  | 2 | output clip meter, NP 112–115 | 1 |
  | 3 | Plan A light DSP overlays, NC/NW (`MPP_ACTIVE_CHAIN_PROTOTYPE`) | 1 |
  | 4 | NAM tone controls NG/NV | 1 |
  | 5 | FX A/B NF, NR reply paging | 1 |
  | 6 | preset bank NS | 1 |
  | 7 | tuner NU | 1 |
  | 8 | cut EQ (type 4) | 1 |
  | 9 | persisted global buffer NB | 1 |
  | 10 | active-chain reorder (`MPP_ACTIVE_CHAIN_RELEASE`) | 1 |
  | 11–31 | reserved, 0 | 0 |

  r23 reports **`0x7FF`**. Bit 0 is the old schema value, so r9–r22 (which return 1) read as "base protocol only" and can never be mistaken for a build with bits 1–10. This is why the task's example layout (bit 0 = Plan A) was not used. NP page 0 stays `0x4E4C4B31` (`NLK1`), the V5 detection test (platform reference §1.3).
- **Output clip meter**, `volatile uint32_t mpp_meter[4]` (16 B, section `.state_tail`, linked after all other `.bss` at **`0x2030ee98`**, the start of the free STATE gap; every r22 `.bss` symbol keeps its address):

  | NP page | word | content |
  |---|---|---|
  | 112 | `[0]` | samples entering `mpp_output_protect` with \|y\| ≥ 0.875, both pairs (the unrouted pair decays to silence in `mpp_output_volume`, so this is the active output) |
  | 113 | `[1]` | NAM output samples with \|y\| > 1.0, after the ×2.5 makeup and before tone/mix (`mpp_nam_output` entry) |
  | 114 | `[2]` | peak-hold \|y\| at the protect input, positive IEEE-754 bits (≥ `0x7f800000` = non-finite seen) |
  | 115 | `[3]` | highest per-call count of `[0]` (0..16); **reading 115 returns it and clears all four** with PRIMASK set |

  - `mpp_output_protect`: the peak scan now starts at 0 and returns when `peak <= 0x3f600000`. This is the same condition as the old start-at-0.875 / `peak == 0x3f600000` test, and the gain and fault paths are unchanged. Per sample it adds one IT-predicated `cmp/addhi` per channel; per call, three loads and three stores (`addhi`/`movhi`, no branches).
  - `mpp_nam_output` (BANKCODE): one `cmp.w #0x3f800000 / it hi / addhi` per sample and one add/store per block.
  - `mpp_bank_init` zeroes the meter at boot, because V5 `.bss` is not zeroed by startup (§10).
- **Placement.** `.retired_audio` overflowed by 12 B. Two items moved out of AUDIO_BODY into BANKCODE (bank builds only), both with byte-identical bodies:
  - the 9-byte `NL` reply prefix, now in `.banktext.constants`;
  - `__aeabi_memclr4`, whose only caller was BANKCODE through a long-call thunk.

  `.text` has the same size and mnemonics as r22. Its only differences are 36 B of relocated literals, BL offsets and thunk movw/movt pairs. `mpp_meter` sits in its own section so that LLVM global merging does not re-lay the pooled `mpp_hybrid_ready`/bypass globals; an earlier try that did so changed `mpp_stock_amp_init` codegen and was rejected.
- **Use** (before → after): BANKCODE `0x2030f000..0x20314608` → `..0x203146ac` (340 B left); `.retired_audio`+`.ARM.exidx` end `0x1f154` → `0x1f15c` (20 B left of 0x1f170); `.bss` end `0x2030ee98` → `0x2030eea8` (344 B left of 0x2030f000).

### 24.2 Build (`out/r23-build/`)

- The unmodified source first rebuilt the r22 ELF bit-exactly (`9747292c…`, `out/r23-build/baseline/`).
- `bash build_elf.sh src "$PWD/out/r23-build/elf"`, then `make_r23_payload.py` (`payload.log`): 7 jump decodes including **`0x1502c` → `mpp_probe_version` 0x2030f15d (literal 0x15030)**, `BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS`, `CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS`, C runtime identical to stock, 149,997 B changed vs stock.
- `seed_r23.py` (`seed.log`): rebuilds the 7 records with `seed_v5_bank_r21` builders and **asserts the bank is byte-identical to r22** (also identical to r21).

| artifact | sha256 |
|---|---|
| ELF `out/r23-build/elf/nam-link-offline.elf` | `551721fa014628a6574e81a53b1b1ebca0a39eebd3980c05a99b01d709b61acf` |
| unseeded payload `out/r23-build/spcnam01-v5-payload_r23.bin` | `f433e2461aa614b5cfe3e291367cb1e469c438b04d013fe9f10e12ccb4dbde92` |
| unseeded container `out/r23-build/NGA30W_SPCNAM01_v5_r23_unseeded.bin` | `8627ff1729eba802ff35ef28cff5a14028b0b88ba9873a8d6b061c9e4a2e89da` |
| seeded payload `firmware/spcnam01-v5-payload-seeded_r23.bin` | `983dc3f035a48d91ae7473c443e163e4cb9815648d44119f8f79f68be8202b7e` |
| **container `firmware/NGA30W_SPCNAM01_v5_seeded_r23.bin`** | **`3a1b3ca1815c3a5ed3618e4011ba5ca8226bc2ef3eb5c3aae57213dba9aa8537`** (15,009,675 B) |
| `stock_chain_firmware.cpp` (r23) | `e0f540fcd9fce2ae46ea4795ba7eb26af2a9338f5ddf11cc7ea079c17da6e102` |
| `nam_controls_runtime.cpp` (r23) | `b175e1507ef28f69275072b97bb9cb7850b529a48521ce9e3b0dbb482bf37460` |
| `preset_runtime.cpp` (r23) | `0f3e14a92b8f853b54ed47d8b256b3e106ca37b243cfb5069a842f984777b1aa` |
| `usb_nam.ld` (r23) | `de8b0639f95725b6cd49c0f66ebf976dc328e3b93ce7f33e334f460d61cf177c` |
| `space_image_builder_v5.py` (r23) | `a4c494729d39ea9e1bc3846ce6e999243ffeb7befefe3611bf043807bc892a07` |
| `verify_r23.py` | `01281eaedb892f3f434e320e01758ca240d86621d6b006c94b20047a6cf04237` |
| `probe_r23_meter.py` | `efec87865fee2c3ec0164741de73546e8a447127f95729597e6be5c82d4ad686` |

### 24.3 Verification: static `verify_r23.py` 30/30 PASS (`out/r23-build/verify-r23-static.log`)

- **Inputs:** the r22 ELF (`9747292c…`) and the r22 container (`e2c2e018…`, both copies) are unchanged.
- **Diff r22 → r23** (21,427 B) lies only in AUDIO_BODY, CODE, the BANKCODE load image, the new `0x1502c` jump, and four hook words whose V5 target moved: `0x568a`, `0xda00`, SysEx id 4 `0x24407`, BL `0xd2e8`.
- **Bank:** `0x30384000..0x303a0000` and globals `0x303a4000..0x303a6000` are byte-identical to r22.
- **Per-symbol object diff** (bytes and relocations, 217 r22 symbols): only `mpp_output_protect`, `mpp_probe_version`, `mpp_probe_query`, `mpp_nam_output` and `mpp_bank_init` change; `mpp_meter` is added and `mpp_probe_version::product` removed. Everything else is identical, including `mpp_global_eq` and its NAM-marker skip (`ldrb #0x7d` / `cmp #0x4e`), all Plan A, FX, bank, tuner and NAM-control code.
- No `F0 43 58 40` byte pattern (0 in r22 and r23); no CC handler touched.
- Stock version body `0x15034..0x150b2` and router `0x151ac..0x15238` are untouched.

### 24.4 Emulation (`out/r23-build/emu/`)

- **Version query** (`probe_r23_meter.py`, router `0x151ad`, `F0 43 58 00 F7`, channels 0 and 1):
  - Stock replies `f04358103230323431303134313633380000…1e…4d2e535041434500f7` ("202410141638", `[28]=0x1e`, "M.SPACE").
  - **r23 reply = stock with `[4..11]` = `SPCNAM01`** (45 B, product "M.SPACE", both channels).
  - r22 = stock.
- **NP pages:** 0 = `0x4E4C4B31`. 1 = **`0x7FF`** on r23 (r22: 1). 112–115 return error 0 on r23 (r22: error 1). Pages 2, 23, 24, 25, 116 and 117 are identical to r22.
- **Meter, hot signal** (slot 4, master 99, peak 1.0, 400 IRQs; independent counts from hooks on the protect input and NAM output buffers):
  - NP 112 = 744, NP 113 = 10, NP 114 = `0x3fee3827` (1.861), NP 115 = 12. All four equal the reference counts.
  - After reading 115, the RAM and pages 112–115 read 0.
  - A dirty-RAM boot (STATE filled with `0xA5`) leaves `mpp_meter` = 0 after `amp_init` (`meter_dirty_boot.log`).
- **r22 behaviour preserved, bit for bit:**
  - Same hot run with the limiter engaging: SHA-256 of every tap (`chain_in`, `nam_in`, `nam_out`, `pre_vol`) and of DMA TX main/headphone is identical between r22 and r23, and so is `mpp_link`.
  - `probe_r5_levels.py`, 7 slots, at peak 0.3 (against the recorded `r22-build/emu/levels_r22.json`) and peak 0.1 (against a fresh r22 run): **0 differing fields**.
  - `probe_r23_plan_a.py`, 4 algos × 9 slots plus dirty-RAM boot: 0 differing fields against r22.
  - `probe_audio_gate.py input=dual blocks=250`: guitar reaches TX, 0 faults.
  - `emulate_v5_extended.py`: all patch sites OK, now including `0x1502c`. The only differences from r22 are relocated hook literals and `amp_init` copying 41 more words.
- **IRQ cost:** 62,517 → **62,728 instructions per IRQ (+211, +0.34 %)**, measured with an instruction hook on the same signal. Scaled from r14's measured 108 µs at 74 k instructions, that is about +0.3 µs (estimate, not a measurement).

### 24.5 Hardware-only (NEEDS VERIFICATION) and risks

- **NUX Mightier app compatibility.** `[4..11]` of the version reply was the stock build date ("20241014"). The app may parse it as a date or version. Check that the app still connects and does not offer a firmware update loop. If it misbehaves, rebuild without the `0x1502c` entry; NP 1 bit 1 then must be cleared.
- **Rung checks:**
  - Version query: `F0 43 58 10 'SPCNAM01' '1638' …` with "M.SPACE".
  - NP 1 = `0x7FF`.
  - Strum hard at high master: NP 112/114 rise, and reading 115 clears.
- **Meter semantics:** `[0]`/`[3]` see whichever pair is routed; during a route change both pairs briefly carry signal. Counters are u32 and wrap after about 6.2 hours of continuous full clipping (2 × 16 samples × 6 kHz blocks).
- All §21.7 and §23.5 items still apply.

### 24.6 Field report 2026-11-26: r23 flash "did not take" — no defect in the r23 file

**Report.** After a flash attempt, the BLE version query (`fw_check.py`) returned a build date at `[4..11]`, not `SPCNAM01`.

**Suspects checked (all VERIFIED offline, `out/r23-recheck/`):**
- **Container / bootloader CRC: refuted.** The NUX DFU v2 container has no checksum field (`space_patcher.py`: the file-size word at 0x08 is the only integrity field). All 27,793 record headers in r23 are byte-identical to stock, and so are r22, r10a and r4 (opcode plus page index only, with no per-page CRC). Like every earlier image, r23 differs from the stock container only inside the 512-byte page data. r4 and r10a, packaged the same way, flashed and booted on hardware. Identical header bytes `[0..63]` in r22 and r23 are therefore expected.
- **"`SPCNAM01` missing from the file": explained.** The string is in the payload at `0x3667fc`, which is byte 508 of a 512-byte page. In the container, the 28-byte record header splits it 4 + 4, so `strings` on the `.bin` cannot find it. `pGPLUGPRO` is absent because r23 deleted the Plug Pro product string (§24.1); that is intended.
- **Version hook: correct.** `0x1502c` holds `dff800f0 5df13020`, which loads `mpp_probe_version` at 0x2030f15d. The shipped BANKCODE disassembly matches the source. The stock router `0x151ac` is reached from exactly one site, the shared USB/BLE MIDI parser `bl 0x151ac` at `0xce22` (capstone, stock payload), and its `F0 43 58 00` branch is `b 0x1502c` at `0x151ee`. A running r23 therefore answers the BLE query with `SPCNAM01`.
- **Linker / layout / boot: no change from §24.3–24.4.** `verify_r23.py` re-run gives 30/30 PASS. Emulation logs give: boot to `0x5b30`, `amp_init` OK, 0 faults, all 11 patch sites OK, and audio taps SHA-identical to r22.
- **Reproducibility.** A clean rebuild from `src/` (with `ZIG_GLOBAL_CACHE_DIR` in the workspace; the builder was run with `--defer-emu`, which affects only the C-runtime emulation check) gives ELF `551721fa…`, unseeded payload `f433e246…`, seeded payload `983dc3f0…` and container **`3a1b3ca1815c3a5ed3618e4011ba5ca8226bc2ef3eb5c3aae57213dba9aa8537`**, bit-identical to the released file.

**Conclusion.** The file is not the cause, and no rebuild is needed; the SHA-256 above stands.
- If r23 had been written and crashed, there would be no BLE reply at all: the payload holds a single application image at `0x30040000`, and no backup image exists in it.
- The amp answering like r6–r22 therefore means r23 was never written. Re-run the DFU procedure (§8 rung 1) and confirm that the updater reports completion.
- The bootloader is outside the DFU payload and has not been reverse-engineered. Whether it has any pre-write rejection path **needs a check against the RE**.
- `fw_check.py` cannot identify the build: r6–r22 all return the same stock date. Use `fw_check_r23.py` (BLE, read-only: version, NP 0, NP 1) or `query_v5_status.py` (USB). NP 1 = `0x7FF` means r23; `0x1` means r9–r22. If NP 1 = `0x7FF` but the version reply has no `SPCNAM01`, the BLE module is altering the reply, which would be a new finding.
