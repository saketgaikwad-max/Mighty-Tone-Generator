# SPCNAM01 Firmware Build Reproducibility Audit

**Date:** 2026-11-13  
**Work dir:** `/tmp/space-repro/`  
**Source:** `~/Guitar/mighty-tone/firmware/mighty-nam-space-generated/`

---

## 1. Tooling Status

| Tool | Version | Status |
|------|---------|--------|
| python3 | 3.9 (Apple CLT) | OK |
| elftools | 0.32 | OK |
| capstone | 5.0.7 | OK |
| unicorn | 2.1.4 | Installed via `pip3 install --user unicorn` |
| ziglang (pip) | bundled Zig 0.13.0 | OK — used by build script |
| Zig 0.13.0 | `~/tools/zig-macos-aarch64-0.13.0/zig` | OK (backup path) |

**Note:** Zig's tmp-dir creation (`~/.cache/zig/tmp/`) is blocked inside the
Cursor sandbox; must run the build outside the sandbox (or with `all` permissions).

---

## 2. ELF Build

**Command:**
```bash
cd ~/Guitar/mighty-tone/firmware/mighty-nam-space-generated
python3 tools/build_link_firmware.py /tmp/space-repro \
  --stock-chain --m7-conv --fast-bypass --m7-dense --prime-state \
  --irq-timing --listening --early-output --output-buffer \
  --preset-bank --performance --tuner --fx-blocks --cut-eq \
  --responsive-controls --nam-pointer --adc-short-delay \
  --global-buffer --driver-timing --active-chain \
  --usb-nam-controls --pitch-quality
```

**Result:** SUCCESS (exit 0, ~3 s)  
**ELF sha256:** `5e4aba1c0ad06ec5663c5afb256f490324712c39a40864bbc0fe433108da66ce`  
**Deterministic:** ✅ Two independent builds produced identical sha256.

### Section Table

| Section | Address | Size (bytes) |
|---------|---------|-------------|
| `.banktext` | `0x2030f000` | 20256 |
| `.retired_audio` | `0x0001e8fc` | 228 |
| `.text` | `0x0001f360` | 4994 |
| `.ARM.exidx` | `0x0001e9e0` | 24 |
| `.bss` (NOBITS) | `0x202e4020` | 175320 |

### Key `mpp_*` Hook Targets

All 76 symbols match `spcnam01-v4-symbols.json` exactly.

| Symbol | Address |
|--------|---------|
| `mpp_output_protect` | `0x0001e8fd` |
| `mpp_track_dwt_reset` | `0x0001e9c9` |
| `mpp_stock_amp_init` | `0x0001ff59` |
| `mpp_stock_amp_process` | `0x0002000d` |
| `mpp_probe_audio` | `0x00020091` |
| `mpp_stock_preset_select` | `0x0002023d` |
| `mpp_link_irq` | `0x00020281` |
| `mpp_codec_startup_write` | `0x00020591` |
| `mpp_active_dispatch` | `0x2030f57d` |
| `mpp_bank_service` | `0x20313099` |

---

## 3. Image Build

**Command:**
```bash
cp ~/Guitar/mighty-tone/firmware/space_image_builder.py /tmp/space-repro/space_image_builder_repro.py
sed -i '' 's|/tmp/space-build|/tmp/space-repro|g' /tmp/space-repro/space_image_builder_repro.py
python3 /tmp/space-repro/space_image_builder_repro.py
```

**Result:** SUCCESS — all verification checks passed  
**Payload sha256:** `779bc4b9534176f22e11a249a456bc0aa85ec4675a9625b7fde337cdb5ed6b18`  
**Container sha256:** `1ce0a9af7f2a51f84946d3cb241ddec989f2dd5d069cddcdb9765a8c30199805`  
**Changed bytes from stock:** 147,979  
**Deterministic:** ✅ Two independent builds produced identical payload sha256.

---

## 4. Comparison Against Reference Payloads

| Metric | vs `spcnam01-payload-v2.bin` (V4) | vs `spcnam01-payload-v3.bin` |
|--------|----------------------------------|------------------------------|
| Payload size | 14,229,504 (match) | 14,229,504 (match) |
| SHA-256 match | ❌ | ❌ |
| Total bytes differ | 113,127 | 113,128 |

**V4 is NOT reproduced byte-for-byte.**

### Diff Breakdown

| Region | Offset range | Bytes differ | Explanation |
|--------|-------------|-------------|-------------|
| Preset bank data | `0x344000–0x360000` | 109,176 | v2 contains live user presets written to flash; repro correctly produces blank (0xFF) bank — **not a code difference** |
| `.text` code body | `0x1f360–0x206e2` | 2,562 | Source code evolved since v2/v3 were built |
| `.banktext` code body | `0x366000–0x36bf20` | 1,366 | Same — different source revision |
| Hook trampolines | `0x5460, 0x5672, 0x73d0, 0x11444` | 8 | Symbol addresses differ vs v2 (see below) |
| Version-resp area | `0x1502e–0x15035` | 8 | v2 applied the version_resp hook; current build skips it for stock-app compatibility |
| Other | scattered | 7 | Minor residuals |

### Root Cause

`spcnam01-payload-v2.bin` and `spcnam01-payload-v3.bin` were built from an **earlier
source revision** in which:

1. `mpp_*` function layout placed symbols at different addresses, e.g.:
   - `mpp_stock_amp_process`: v2=`0x0001fa59`, current=`0x0002000d`
   - `mpp_stock_amp_init`: v2=`0x0001f9a5`, current=`0x0001ff59`
   - `mpp_probe_audio`: v2=`0x0001fadd`, current=`0x00020091`

2. The `version_resp` hook (`0x1502c`) and `cmd_dispatch` hook (`0x24407`) were
   applied; the current build leaves them as stock bytes for NUX app compatibility.

3. v2 and v3 themselves differ by only 115 bytes across 2 ranges
   (`0xa116`, `0x2065e–0x206cf`), indicating sequential minor source edits.

The **current source tree is internally reproducible** (same ELF and payload sha256
on every build) and all 76 hook-target addresses match `spcnam01-v4-symbols.json`.

---

## 5. Blockers

None. Build is clean and deterministic from the current source.

The non-reproducibility against v2/v3 reflects **source code evolution after those
payloads were captured**, not a build-system defect. To reproduce a historical payload
exactly, the matching source commit would be required.
