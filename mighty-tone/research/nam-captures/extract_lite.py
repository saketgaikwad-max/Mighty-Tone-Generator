#!/usr/bin/env python3
"""
Extract A2-Lite (sub 0) weights from SlimmableContainer .nam files.

Each .nam is a JSON file with architecture=SlimmableContainer containing two
submodels: sub 0 = A2-Lite (1,871 weights), sub 1 = A2-Full (12,146 weights).

This script extracts sub 0's float32 weights as a raw binary blob for each
selected capture, ready for injection into the NUX firmware.

Output: extracted/<slot>_<name>.bin (7,484 bytes each = 1,871 × 4)
"""

import json
import struct
import zipfile
import sys
from pathlib import Path

CAPTURES_DIR = Path(__file__).parent

SLOTS = {
    1: {
        "name": "Fender_Twin_Reverb_1973",
        "zip": "1973 Fender Twin Reverb.zip",
        "pick": "73 Twin Reverb V 555 DI.nam",
        "note": "Pristine clean, John Mayer (Vibrato channel)",
    },
    2: {
        "name": "Dumble_Steel_String_Singer",
        "zip": "Dumble Steel String Singer.zip",
        "pick": "Dumble Steel SS Clean.nam",
        "note": "Sparkly clean, articulate",
    },
    3: {
        "name": "Dumble_ODS_102",
        "zip": "Dumble ODS #102 Ford Hyper Accuracy+.zip",
        "pick": "SLAMMIN_DUMBLE_FORD_OD_SMOOTH_S.nam",
        "note": "Smooth OD channel (r13; r12 used SLAMMIN_DUMBLE_FORD_CLN_MAIN_S.nam)",
    },
    4: {
        "name": "Marshall_JTM45",
        "zip": "Marshall JTM 45 [Hyper Accuracy+].zip",
        "pick": "SLAMMIN_MARSHALL_J45_V5_BALANCED_P5_S.nam",
        "note": "Bluesy edge-of-breakup",
    },
    5: {
        "name": "Mesa_Boogie_IIC_Plus",
        "zip": "Mesa Boogie Mark IIC+.zip",
        "pick": "Mesa Boogie Mark IIC+ Solo.nam",
        "note": "Smooth lead/drive, Santana",
    },
    6: {
        "name": "Fishman_Loudbox",
        "zip": "Fishman Loudbox Mini Charge.zip",
        "pick": "Fishman LB Mini G5 L5 M5 H5.nam",
        "note": "Acoustic/mandolin — disable NUX cab slot!",
    },
    7: {
        "name": "Vox_AC30",
        "zip": "VOX AC30 CH [Hyper Accuracy+].zip",
        "pick": "SLAMMIN_VOX_AC30_TB_V5_TC7_B5_T5_NOON_S.nam",
        "note": "Chimey British clean",
    },
}

EXPECTED_LITE_WEIGHTS = 1871
EXPECTED_BIN_SIZE = EXPECTED_LITE_WEIGHTS * 4  # 7,484 bytes


A2_TOOLS = CAPTURES_DIR.parent.parent / "firmware" / "v5" / "src" / "tools"
sys.path.insert(0, str(A2_TOOLS))
from a2_model import extract as a2_extract  # noqa: E402  strict firmware topology check


def extract_lite_weights(nam_json: dict) -> bytes:
    lite = a2_extract(nam_json)
    weights = lite["weights"]
    if len(weights) != EXPECTED_LITE_WEIGHTS:
        raise ValueError(
            f"Expected {EXPECTED_LITE_WEIGHTS} weights, got {len(weights)}"
        )

    return struct.pack(f"<{len(weights)}f", *weights)


def main():
    out_dir = CAPTURES_DIR / "extracted"
    out_dir.mkdir(exist_ok=True)

    results = []
    errors = []

    for slot, info in sorted(SLOTS.items()):
        zname = info["zip"]
        pick = info["pick"]
        name = info["name"]

        if zname is None:
            # Slot 1: Twin Reverb was downloaded separately
            loose = list(CAPTURES_DIR.glob("*Twin*Reverb*.nam")) + \
                    list(CAPTURES_DIR.glob("*twin*reverb*.nam"))
            if not loose:
                errors.append(f"Slot {slot} ({name}): no Twin Reverb .nam found loose")
                continue
            nam_path = loose[0]
            print(f"Slot {slot}: {name} — reading {nam_path.name}")
            with open(nam_path) as f:
                nam_data = json.load(f)
        else:
            zpath = CAPTURES_DIR / zname
            if not zpath.exists():
                errors.append(f"Slot {slot} ({name}): zip not found: {zname}")
                continue
            print(f"Slot {slot}: {name} — extracting '{pick}' from {zname}")
            with zipfile.ZipFile(zpath) as zf:
                with zf.open(pick) as f:
                    nam_data = json.load(f)

        try:
            raw = extract_lite_weights(nam_data)
        except Exception as e:
            errors.append(f"Slot {slot} ({name}): {e}")
            continue

        out_path = out_dir / f"slot{slot}_{name}.bin"
        out_path.write_bytes(raw)
        results.append((slot, name, out_path, len(raw), info["note"]))
        print(f"  → {out_path.name} ({len(raw)} bytes)")

    print(f"\n{'='*60}")
    print(f"Extracted {len(results)}/7 captures:")
    for slot, name, path, size, note in results:
        ok = "✓" if size == EXPECTED_BIN_SIZE else "✗ SIZE MISMATCH"
        print(f"  Slot {slot}: {path.name} ({size} bytes) {ok} — {note}")

    if errors:
        print(f"\nErrors ({len(errors)}):")
        for e in errors:
            print(f"  • {e}")

    total_bytes = sum(r[3] for r in results)
    print(f"\nTotal: {total_bytes:,} bytes ({total_bytes/1024:.1f} KB)")
    print(f"Available injection space: 5,076 bytes (nam_engine region)")
    if total_bytes > 0:
        print(f"Bytes per capture: {total_bytes // len(results)}")

    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
