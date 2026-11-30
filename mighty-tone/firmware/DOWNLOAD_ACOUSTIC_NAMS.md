# Download the two acoustic NAM captures (r26 bank, slots 4 and 5)

The r26 bank replaces slot 4 (Mesa Boogie IIC+) and slot 5 (AER Compact XL) with piezo-to-mic
acoustic captures. The seed script will not build until both files are in place.

## 1. Download

| Firmware slot | Capture | TONE3000 page | Model to pick | Save as |
|---|---|---|---|---|
| 4 | Hotone OMNI AC | https://www.tone3000.com/tones/hotone-omni-ac-74904 | the **A2-Lite** model (ESR 0.0028) | `hotone_omni_ac.nam` |
| 5 | Harley Benton CLP parlor | https://www.tone3000.com/tones/acoustic-guitar-parlor-piezo-to-microphone-models-59478 | model **CLP5**, **A2-Lite** (ESR 0.0288) | `harley_benton_clp5.nam` |

Only A2-Lite (architecture version 2) files load. Standard, feather, and nano NAM files are
rejected by the strict check in `v5/src/tools/a2_model.py`. A `SlimmableContainer` file that
contains an A2-Lite submodel is also accepted. Do not rename a different model to these names.

## 2. Place the files here

```
~/Guitar/mighty-tone/firmware/hotone_omni_ac.nam
~/Guitar/mighty-tone/firmware/harley_benton_clp5.nam
```

That is the same folder as the existing `slot1_Fender_Twin_Reverb_1973.bin` ... `slot7_Vox_AC30.bin`.

## 3. Build

```
cd ~/Guitar/mighty-tone/firmware/v5/out/r24-build
python3 seed_r24.py
```

Outputs (the flashed r24 build files are not overwritten):

- `spcnam01-v5-payload-seeded_r24_acoustic.bin`
- `NGA30W_SPCNAM01_v5_seeded_r24_acoustic.bin` + `.sha256`

The script checks that electric slots 0, 1, 2, 3 and 6 are byte-identical to the current r24 bank.

## 4. Before flashing

1. Calibrate loudness. Slots 4 and 5 ship with placeholder `level=50`, `out=48`. Run the offline
   probe from `~/Guitar/mighty-tone/firmware/v5`:
   `python3 probe_r5_levels.py out/r24-build/spcnam01-v5-payload-seeded_r24_acoustic.bin slots=0,1,2,3,4,5,6 syms=out/r24-build/spcnam01-v5-symbols_r24.json`
   Then set `level` and `out` for slots 4 and 5 in `seed_v5_bank_r21.py` CAPTURES to match the
   other slots, and rebuild.
2. After the DFU flash, run `fw_check_usb.py`: model CRC is not 0, listen mode is 0, and the ready flag is 1.
   Check NP page 8 ticks are below 150 on slots 4 and 5, because the cut EQ and cab are active there.
3. Plug in the EJ-200CE, strum, and confirm sound on every slot.
