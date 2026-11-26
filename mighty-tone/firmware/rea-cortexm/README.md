# Space V3.0.4 Cortex-M7 (Thumb-2) analysis setup for REA and Ghidra

Stock input: `research/firmware/space-firmware-pure.bin` (sha256 `29f0fa18…`). Do not use `firmware/spcnam01-payload.bin`; it is the patched V1 candidate.

## Memory map used

The image is linked at **0x0** (i.MX RT1176 ITCM), so the address equals the file offset.
The vector table at 0x0 gives SP 0x20036000 and Reset 0x25c49.
IRQ0 points to the veneer 0x25fdc, and its literal 0xac4d selects the audio IRQ at **0xac4c** (not 0x3000ac4c).

| range | contents |
|---|---|
| 0x00000–0x2a000 | ITCM code (vectors, drivers, audio path) |
| 0x2a000–0x5a000 | ITCM rodata |
| 0x5a000–0xf0000 | position-independent Thumb-2 DSP routines mixed with float tables (runtime overlay address unconfirmed) |
| 0xf0000–end | tables / IR data |
| 0x20000000 | DTCM (empty section) |
| 0x40000000 | peripherals (empty section, so the decompiler shows `DAT_4007xxxx` symbols) |

## Why REA's raw-binary mode is wrong here

REA 6.7.0 maps `--target-format raw-binary --architecture arm` to `ARM:LE:32:v7` (ARM mode, hard-coded in `dist/ghidra/GhidraRawBinaryLanguage.js`).
It rejects `REA_GHIDRA_LANGUAGE_ID` for raw imports, and it forces an `entry` function at the load address, which here is the stack-pointer word.
The fix is a thin ELF wrapper that contains the identical bytes. Ghidra then picks `ARM:LE:32:v8` from the ELF header, and the `$t`/`$d` mapping symbols and Thumb (`|1`) `STT_FUNC` symbols put every function in Thumb mode.
`REA_GHIDRA_LANGUAGE_ID=ARM:LE:32:Cortex` also works with the ELF and gives identical results. It is not used because every later REA call would need the same variable.

## Rebuild

```bash
export JAVA_HOME=/Users/saket.gaikwad/tools/jdk-21.0.5+11/Contents/Home
export GHIDRA_INSTALL_DIR=/Users/saket.gaikwad/tools/ghidra_12.1.4_PUBLIC
cd /Users/saket.gaikwad/Guitar/mighty-tone/firmware/rea-cortexm

# 1. Ghidra headless, Cortex-M language, vector/veneer/pointer seeding -> function list
#    (-scriptPath must be a real path: /tmp -> /private/tmp breaks Ghidra's script bundle lookup)
cp SeedCortexVectors.java ExportFunctions.java /private/tmp/
$GHIDRA_INSTALL_DIR/support/analyzeHeadless /private/tmp/ghidra-space-re SpaceV304 \
  -import ../../research/firmware/space-firmware-pure.bin \
  -loader BinaryLoader -loader-baseAddr 0x0 \
  -processor ARM:LE:32:Cortex -cspec default -overwrite \
  -scriptPath /private/tmp -preScript SeedCortexVectors.java \
  -postScript ExportFunctions.java $PWD/space-functions.tsv

# 2. ELF wrapper (refuses any input whose sha256 is not stock)
python3 make_space_elf.py ../../research/firmware/space-firmware-pure.bin space-functions.tsv space-firmware-pure-cortexm7.elf

# 3. REA snapshot (CLI)
rea analyze space-firmware-pure-cortexm7.elf --provider ghidra --snapshot ../rea-spcnam01-stock-CORRECT.snapshot
```

## Use

```bash
F=/Users/saket.gaikwad/Guitar/mighty-tone/firmware/rea-cortexm/space-firmware-pure-cortexm7.elf
S=/Users/saket.gaikwad/Guitar/mighty-tone/firmware/rea-spcnam01-stock-CORRECT.snapshot
rea search "$F" --kind procedures audio --provider ghidra --snapshot "$S"
rea decompile "$F" 0xac4c --provider ghidra --snapshot "$S"
```

MCP (`user-rea`): run `open_binary` with `path=$F` and `provider_id=ghidra`.
The CLI snapshot carries the CLI workflow profile, which the MCP server rejects (`profile_mismatch`). With MCP, use `../rea-spcnam01-stock-CORRECT.mcp.snapshot` or no snapshot.
Each open re-runs Ghidra auto-analysis, which takes about 20 seconds.
