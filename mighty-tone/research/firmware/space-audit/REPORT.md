# Mighty Space V3.0.4 — mighty-nam port space/hook audit

Inputs: Space stock payload `29f0fa18…`, PP V3.0.5 payload `e971240a…`, failing payload
`firmware/spcnam01-payload-v2.bin` (`ad67adb6…`). Note `/tmp/space-build/spcnam01-payload.bin`
is a *different* build (`779bc4b9…`). Static analysis only (capstone 5.0.7); no device I/O.
Helper: `fn_match.py` (PP→Space function matcher by mnemonic sequence / literal pools).

Labels: **VERIFIED** = reproduced from bytes in this audit; **LIKELY** = strong indirect evidence;
**UNKNOWN** = needs emulation or hardware.

## 0. Root causes (ranked)

1. **VERIFIED — two (three) boot-path hooks jump to garbage.** `space_image_builder.jump()` emits
   `ldr.w pc,[pc,#0]` + literal with no alignment pad. Upstream `image.py` inserts `00bf` (NOP) when
   `at%4==2`. Thumb literal address = `Align(PC+4,4)`, so at a halfword-aligned site the CPU loads the
   word that overlaps the LDR's own second halfword:

   | site | role | word actually loaded | intended |
   |---|---|---|---|
   | 0x5672 | `mpp_stock_amp_init` (called from 0x5b30) | `0xf9a5f000` | `0x0001f9a5` |
   | 0x568a | `mpp_bank_service` (called from 0x5cc8) | `0x3099f000` | `0x20313099` |
   | 0x1502e | version patch (`38b5`+jump; present in v2) | `0xf04df000` | `0x2030f04d` |

   Bit0 = 0 in all of them, so the jump faults with INVSTATE → HardFault (or goes to unmapped
   memory). 0x5460, 0x73d0, 0x11444 and 0xda00 are word-aligned and decode correctly. A fault at the
   amp-init/background-service stage matches all the symptoms: red LED, no audio, frozen channels, and
   the app getting no replies. The 0x1502c variant also leaves `push {r3,r4,r5,lr}` unbalanced
   (upstream jumps at the function entry, with no push).
2. **VERIFIED — `.retired_audio`/`.ARM.exidx` overwrite a live amp model.** The region 0x1e8fc–0x1ea84
   is the **init callback of amp model 25** (descriptor 0x1dd9c=0x1e8fd, process 0x1dd98=0x1ea85).
   Model 25 is *not* retired on PP. The PP region 0x1c0e8–0x1c270 is the **model 16** init. Models 16
   and 25 have byte-identical code (both 0x188 long, both with data size 0x351bc), so a pattern match
   would pick the wrong twin. In Space the model 16 init is at **0x1efe8–0x1f170**. The generated
   Space `audit_reclaimed_code.py` labels `16:(0x1ea85,0x1e8fd)`, which is actually model 25. v2
   changed 252 bytes there.
3. **VERIFIED — the composed relocation map has wrong USB-audio addresses that end up in banktext.**
   PP `probe_audio` 0xe19c calls 0xde24/0xdeb8 at e1b6/e1be. The Space equivalent 0x11444 calls
   **0x11138/0x111c0** at 0x1145e/0x11466. Their mnemonic match is 16/16, and their literals
   reproduce the PP structure (record and play buffers 0x100 apart). The v2 payload instead contains
   these literals at 0x367144…0x36727c:
   - 0x10ec9 (rec gain) → should be **0x11139**
   - 0x168a1 (play gain) → **0x111c1**
   - 0x200006e8 (rec buf) → **0x20019658**
   - 0x20010d14 (play buf) → **0x20019758**
   - 0x20015a30/0x20015b30 → **0x20019678/0x20019778**

   `usb_audio.cpp` zeroes 16 floats at the wrong RAM addresses and calls random code. This corrupts
   memory or faults whenever the USB-audio path runs. **LIKELY** another wrong entry:
   0x15639 → 0xd851 (`link_firmware.cpp:41`). The PP target 0x11448 is the `bl` from probe_audio
   0xe1b2, whose Space equivalent is `bl 0x158ac` at 0x1145a (sim 10/40 vs 2/40 for 0xd850). It
   should be **0x158ad**. The literal was not found in v2, so this path may be compiled out.

## A. What upstream checks (PP) — VERIFIED from source

- `audit_reclaimed_code.py` (generated for V3 via `prepare.py` text substitution) checks the following:
  - Region 0x1c0e8–0x1d830 = 7 retired AMP models {16,12,18,9,22,13,10} (callbacks fields 6/7 of
    the 32-byte descriptors at 0x1ab60).
  - It recursively decodes each callback root up to the next root and requires that there are no
    indirect calls or jumps, no escapes, and no calls into the span.
  - A linear sweep requires that every incoming branch into the span comes from the literal pool of
    the preceding function (root 0x1befc = model 17 process).
  - There must be no PC-relative literal reads into the span.
  - In the **whole file**, every odd aligned word in the span must be exactly one of the 14
    descriptor callbacks (`len==14`).
- The retirement dependency is spelled out in the code: amp process and amp init (0x55b4, 0x581a) are
  redirected and bank service 0x5868 is replaced. The descriptor words stay stock, but their
  consumers become unreachable. So the descriptor entries are *not* neutralised; the hooks do that
  job.
- `image.py` also checks the following:
  - Flash 0x30384000–0x303ac000 is owned only by descriptor 12 (base 0x30380000, size 0x2c428).
  - The only aligned word in that range is 0x2312c, which is compressed initializer data. This is
    proven by unicorn-emulating the C runtime (0x22641) and hashing the resulting DTCM.
  - Section bounds, the jump NOP padding, BL range, the 0x21243 dispatch layout and the 0x229b0 IRQ
    value.
  - That no change falls outside the allowlist.

## B. Space regions and the 23 refs

- **VERIFIED:** Space 0x1f35c–0x20730 = models 12 (0x1f35c), 18 (0x1f6cc), 9 (0x1fa2c), 22 (0x1fd78),
  13 (0x200b8), 10 (0x203f4). The next function is model 14 init at 0x20730. These are the *same model
  IDs* as PP's 0x1c45c–0x1d830, and the PP→Space delta is a constant +0x2f00. The nam_engine region
  is correct.
- **VERIFIED:** 12 of the 23 refs are the descriptor callbacks for models 9, 10, 12, 13, 18 and 22
  (0x1db98/9c, 0x1dbb8/bc, 0x1dbf8/fc, 0x1dc18/1c, 0x1dcb8/bc, 0x1dd38/3c), matching PP's 12.
- **LIKELY:** the other 11 are not pointers. None of them is the target of a PC-relative load
  (0x1ad14 and 0x28f7c are only "loaded" by data mis-decoded as code). They break down as follows:
  - Six (0x10720, 0x13290, 0x1806c, 0x18088, 0x18e4c, 0x18ec8) are the second halfword of a `bl`
    followed by `movs r1,r0` (`0x0001`).
  - 0xe294, 0xeee8 and 0x153e4 sit inside the instruction stream.
  - 0x1ad14 = 0x20026 follows a `bkpt 0xab` (semihosting `ADP_Stopped_ApplicationExit`).
  - 0x28f7c = 0x2015c is even, in a data/table area.

  The extra hits on Space happen because the Space span (0x0001f35c–0x00020730) overlaps common BL
  low-halfword encodings.
- **VERIFIED:** the full-file odd-word scan finds 6961 hits for Space in 0x1646a8–0x32f3c0 (flash
  data/tables), against 0 for PP. The upstream whole-file assertion therefore *cannot* pass
  unchanged on Space. It has to be limited to the code image (≤0x2c000) or replaced by explicit
  classification. This is probably why the builder bypassed it, but bypassing also dropped the
  identity check that would have caught root cause 2.
- Model 16 span 0x1efe8–0x1f35c: 13 refs. 2 are descriptors (0x1dc78/7c). The 11 even values
  (0x1f000, 0x1f040, 0x1f044, 0x1f080, 0x1f1c0, plus odd 0x1f10d ×2) also appear in PP's code, where
  that span is unrelated. **LIKELY** these are constants or instruction bytes, not pointers.

## C. Corrected injection plan

- **nam_engine:** keep 0x1f35c–0x20730 (0x13d4 bytes, models 12/18/9/22/13/10). **VERIFIED same
  identity as PP.**
- **AUDIO_BODY (`.retired_audio` + `.ARM.exidx`):** move to **0x1efe8–0x1f170** (0x188 bytes, model 16
  init, same size as PP). Optionally use all of 0x1efe8–0x1f35c (model 16 init + process, 0x374
  bytes) like PP. **Do not touch 0x1e8fc–0x1ec74 (model 25).**
- Refs to leave as-is (the hooks make them unreachable, as upstream does): 14 descriptor words
  0x1db98/9c, 0x1dbb8/bc, 0x1dbf8/fc, 0x1dc18/1c, 0x1dc78/7c, 0x1dcb8/bc, 0x1dd38/3c.
- Audit constants for a Space port of `audit_reclaimed_code`:
  - `LOW,HIGH=0x1efe8,0x20730`
  - previous-function root = **0x1edfc** (model 17 process 0x1edfd)
  - `MODELS={16:(0x1f171,0x1efe9),12:(0x1f4e5,0x1f35d),18:(0x1f85d,0x1f6cd),9:(0x1fba5,0x1fa2d),22:(0x1ff11,0x1fd79),13:(0x20249,0x200b9),10:(0x20585,0x203f5)}`
  - descriptor base 0x1da60
  - raw-ref scan limited to the code image, plus the 11 classified exceptions above.
- Fix `jump()`: add `00bf` padding when `at%4==2` (10-byte patch). 0x5672 has 0x18 bytes available
  and 0x568a has 0xe, so the padded patch fits in both. If the version hook is re-enabled, patch at
  0x1502c exactly like upstream (no `38b5` prefix).
- Fix the relocations listed in root cause 3. Wrong entries: `0x19eb8→0x1ea84` (the generated audit
  root) and the AUDIO_BODY origin 0x1c0e8→0x1e8fc. Correct targets: 0x1f170 / 0x1edfc and 0x1efe8.
- Re-audit every composed relocation flagged LOW (≤11/16 bytes matching at the mapped address). There
  are 37, listed by `fn_match.py`-style comparison. Most are used only by host tests/VM scripts. The
  ones compiled into firmware that remain unverified are 0xe881→0x6f5d (`stock_chain_firmware.cpp`,
  not in the usb_nam build), 0x14ec6/0x14f08 (comments/report strings), and the irregular-delta RAM
  entries 0x2000b01c→0x2000c81c and 0x2000dac8→0x20013df0 (`usb_audio.cpp`). Status: **UNKNOWN**.
- Restore the image.py checks: allowlist, flash ownership and a C-runtime emulation.

## D. Other hooks and RAM/flash regions

- **VERIFIED (structure):** the hook sites correspond instruction-for-instruction to the PP sites
  (prologue, register use and immediate constants identical, only PC-relative offsets differ):
  0x5460↔55b4, 0x5672↔581a, 0x568a↔5868, 0x73d0↔6a38, 0x11444↔e19c, 0xda00↔b23c, 0xd2e8↔6498,
  0xa114↔8c96, 0x1502c↔1088c. 0x25fe0 holds 0xac4d, which matches the map 0x95a5→0xac4d.
  0x24407 = 0x14457 dispatch entry, the same layout as PP 0x21243 (v2 patches it; the current
  builder source does not).
- **Defect (VERIFIED):** alignment, see root cause 1. The builder comment on 0x73d0 ("pad with NOP")
  is wrong: 0x73d0 is word-aligned. The sites that actually need padding are 0x5672 and 0x568a.
- **STATE 0x202e4020–0x2030f000 / BANKCODE 0x2030f000–0x20314000 — LIKELY OK:**
  - Space has the same amp-pool literals as PP (0x202e4000/0x2031b000 at 0x5350/0x5358 ↔ PP
    0x54a4/0x54ac), so this RAM belongs to the hooked amp init.
  - The other in-range words mirror PP's 1:1, and most of them are instruction-stream coincidences.
  - The Space-only 0x9104/0x9118/0x912c are entries in a regular 0x20xx2002 constant table at
    0x8fd8–0x90b4.
  - **UNKNOWN:** the C-runtime scatter/zero-init on Space (reset 0x25c49; PP check emulated 0x22641)
    was not emulated.
- **Flash banks — VERIFIED:**
  - Descriptor 12 owns 0x30380000+0x2c428 in both firmwares.
  - The stock flash bytes 0x340000–0x36c428 are byte-identical PP vs Space.
  - Space has *zero* aligned words in 0x30384000–0x303ac000 (PP had one, 0x2312c). The nearest are
    0x303ac428/0x303ad428 (descriptors 18/16 field 5, outside the cleared range) and 0x303af882 at
    0x11094 (outside, likely a coincidence).
  - Clearing 0x30384000–0x303a0000 and 0x303a4000–0x303a6000 and placing banktext at 0x303a6000
    therefore only destroys model 12's data, same as PP. Safe *provided model 12 is unreachable*.

## E. Emulation feasibility

- capstone 5.0.7 and pyelftools are importable; **unicorn is not installed** (`pip install unicorn`
  should work over the allowed PyPI network).
- The upstream `candidate_vm.py` maps flash at 0, DTCM at 0x20000000, stubs peripherals and runs
  bounded calls (amp init, IRQ trampoline, audio callback). Adapting it to Space needs:
  - Space addresses: reset 0x25c49, C-runtime entry (the 0x25c70 area), init caller 0x5b30, IRQ
    word 0x25fe0 → 0xac4d.
  - The VM's peripheral-stub list, re-derived for Space.
  - A Space build of the ELF.
- A minimal check would already catch root cause 1. Run each patched entry point and assert that PC
  lands in `.text`/`.banktext`. Run the C runtime and the amp-init path until return. This is about a
  day's work. Running the full audio callback needs the codec/DMA stubs (more work).

## Remaining unknowns (need emulation or hardware)

1. Whether any stock path besides the hooked amp_process/init still dispatches descriptor callbacks
   for models 9/10/12/13/16/18/22. Examples: a preset recall selecting those IDs through a
   different routine, or the NUX app's model list.
2. The Space C-runtime init: zero/copy ranges vs STATE/BANKCODE.
3. The 37 LOW-similarity relocations, especially the RAM ones used by `usb_audio.cpp` and
   `active_chain.cpp`.
4. Whether the Space hardware differs (MPU/cache, BT audio, extra DSP blocks) in ways the PP-derived
   code assumes away. The fault would only be observable on the device.
