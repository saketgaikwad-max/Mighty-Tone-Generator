#!/usr/bin/env python3
"""Re-match ALL 13 hooks using PURE firmware (page headers stripped).

Previous matching used the flat container data which includes 28-byte page headers
every 540 bytes. This script uses the properly extracted firmware-only data.
"""
import struct, json
from pathlib import Path

RESEARCH = Path(__file__).parent
FLASH_BASE = 0x30040000

HOOKS = {
    "amp_process":     0x55b4,
    "amp_init":        0x581a,
    "bank_service":    0x5868,
    "color_cycling":   0x60ec,
    "dwt_reset":       0x6498,
    "preset_select":   0x6a38,
    "codec_startup":   0x8c96,
    "button_handler":  0xa05e,
    "active_dispatch": 0xb23c,
    "audio_callback":  0xe19c,
    "version_resp":    0x1088c,
    "cmd_dispatch":    0x21243,
    "irq_trampoline":  0x229b0,
}

INJECTION = {
    "retired_audio": (0x1c0e8, 0x1c270, 392),
    "nam_engine":    (0x1c45c, 0x1d830, 5076),
}


def read_u16(data, off):
    return struct.unpack_from('<H', data, off)[0]


def mask_bl(data):
    """Mask relative branch targets in Thumb-2 BL/B.W instructions."""
    m = bytearray(data)
    i = 0
    while i < len(m) - 3:
        hw = (m[i+1] << 8) | m[i]
        if (hw & 0xF800) == 0xF000:
            hw2 = (m[i+3] << 8) | m[i+2]
            if (hw2 & 0xD000) == 0xD000 or (hw2 & 0xD000) == 0x9000:
                m[i] = 0; m[i+1] &= 0xF8; m[i+2] = 0; m[i+3] &= 0xD0
                i += 4; continue
        if (hw & 0xF800) == 0x4800:  # LDR PC-relative
            m[i] = 0; i += 2; continue
        i += 2
    return bytes(m)


def search_masked(pp, sp, pp_off, window_sizes=[32, 24, 16, 12, 8]):
    """Search for masked byte pattern from PP in SP."""
    for ws in window_sizes:
        if pp_off + ws > len(pp):
            continue
        pp_chunk = pp[pp_off:pp_off + ws]
        pp_masked = mask_bl(pp_chunk)

        matches = []
        for pos in range(0, min(len(sp) - ws, 0x30000)):
            sp_chunk = sp[pos:pos + ws]
            sp_masked = mask_bl(sp_chunk)
            if sp_masked == pp_masked:
                matches.append(pos)

        if len(matches) == 1:
            return matches[0], ws, "unique"
        elif len(matches) > 1 and len(matches) <= 5:
            # Pick closest to PP offset
            best = min(matches, key=lambda x: abs(x - pp_off))
            return best, ws, f"best_of_{len(matches)}"

    return None, 0, "none"


def search_context_pattern(pp, sp, pp_off, context=8):
    """Search for non-relocatable instruction sequences around the hook."""
    patterns = []
    for delta in range(-context, context + 4, 2):
        off = pp_off + delta
        if off < 0 or off + 2 > len(pp):
            continue
        hw = read_u16(pp, off)
        # Skip BL first halfword and LDR PC-relative
        if (hw & 0xF800) == 0xF000 or (hw & 0xF800) == 0x4800:
            continue
        patterns.append((delta, hw))

    for plen in range(min(6, len(patterns)), 2, -1):
        for si in range(len(patterns) - plen + 1):
            sub = patterns[si:si + plen]
            matches = []
            for base in range(0, min(len(sp) - 32, 0x30000)):
                ok = True
                for delta, val in sub:
                    soff = base + delta
                    if soff < 0 or soff + 2 > len(sp):
                        ok = False; break
                    if read_u16(sp, soff) != val:
                        ok = False; break
                if ok:
                    matches.append(base)
            if len(matches) == 1:
                return matches[0], plen, "unique_context"
            elif 1 < len(matches) <= 3:
                best = min(matches, key=lambda x: abs(x - pp_off))
                return best, plen, f"context_best_{len(matches)}"

    return None, 0, "none"


def find_injection_regions(sp, pp_start, pp_end, pp_size):
    """Find equivalent injection region in Space by searching for the same
    'retired AMP model' data pattern."""
    # Extract a chunk from the middle of the PP injection region
    # This data is retired AMP model code that should be similar in Space
    # Search for the boundary patterns instead
    pass


def main():
    pp = open(RESEARCH / "plugpro-firmware-pure.bin", "rb").read()
    sp = open(RESEARCH / "space-firmware-pure.bin", "rb").read()

    print(f"Pure PP firmware: {len(pp)} bytes")
    print(f"Pure SP firmware: {len(sp)} bytes")

    # Verify identical region
    ident_start = 0x40000  # approximate start of identical region
    match_count = sum(1 for i in range(ident_start, min(ident_start + 10000, len(pp), len(sp)))
                      if pp[i] == sp[i])
    print(f"Identical region check ({ident_start:#x}+10000): {match_count}/10000 bytes match")

    results = {}

    print("\n" + "=" * 70)
    print("RE-MATCHING ALL HOOKS ON PURE FIRMWARE")
    print("=" * 70)

    for name, pp_off in HOOKS.items():
        print(f"\n--- {name} (PP pure offset {pp_off:#x}) ---")

        # Show what's at this offset in PP
        if pp_off + 8 <= len(pp):
            hw = read_u16(pp, pp_off)
            context = pp[pp_off:pp_off+8].hex()
            print(f"  PP bytes: {context} (hw={hw:#06x})")

        # Strategy 1: Masked byte match
        sp_off, ws, method = search_masked(pp, sp, pp_off)
        if sp_off is not None:
            sp_hw = read_u16(sp, sp_off) if sp_off + 2 <= len(sp) else 0
            pp_hw = read_u16(pp, pp_off)
            instr_match = sp_hw == pp_hw

            if method == "unique" and ws >= 16:
                confidence = "VERIFIED"
            elif method == "unique" and ws >= 8:
                confidence = "HIGH"
            elif ws >= 16:
                confidence = "HIGH"
            elif ws >= 8:
                confidence = "MEDIUM-HIGH"
            else:
                confidence = "MEDIUM"

            print(f"  ✅ Masked match: SP {sp_off:#x} ({ws}B, {method})")
            print(f"     SP bytes: {sp[sp_off:sp_off+8].hex()}")
            print(f"     Instruction match: {instr_match}")

            results[name] = {
                "pp_offset": f"{pp_off:#x}",
                "sp_offset": f"{sp_off:#x}",
                "confidence": confidence,
                "method": f"masked_{ws}B_{method}",
                "instr_match": instr_match,
            }
        else:
            # Strategy 2: Context pattern
            sp_off2, plen, method2 = search_context_pattern(pp, sp, pp_off)
            if sp_off2 is not None:
                confidence = "MEDIUM-HIGH" if method2.startswith("unique") else "MEDIUM"
                print(f"  ⚠️ Context match: SP {sp_off2:#x} ({plen} instrs, {method2})")
                results[name] = {
                    "pp_offset": f"{pp_off:#x}",
                    "sp_offset": f"{sp_off2:#x}",
                    "confidence": confidence,
                    "method": f"context_{plen}_{method2}",
                }
            else:
                print(f"  ❌ No match found")
                results[name] = {
                    "pp_offset": f"{pp_off:#x}",
                    "sp_offset": "UNRESOLVED",
                    "confidence": "NONE",
                }

    # Injection regions
    print("\n" + "=" * 70)
    print("INJECTION REGIONS")
    print("=" * 70)

    for name, (pp_start, pp_end, size) in INJECTION.items():
        # The injection regions contain retired AMP model code
        # Search for the boundary bytes in Space
        boundary = pp[pp_start:pp_start + 32]
        masked_boundary = mask_bl(boundary)

        matches = []
        for pos in range(0, min(len(sp) - 32, 0x30000)):
            if mask_bl(sp[pos:pos + 32]) == masked_boundary:
                matches.append(pos)

        if matches:
            sp_start = matches[0]
            sp_end = sp_start + (pp_end - pp_start)
            print(f"  {name}: PP {pp_start:#x}-{pp_end:#x} → SP {sp_start:#x}-{sp_end:#x}")
            results[f"_inject_{name}"] = {
                "pp_start": f"{pp_start:#x}",
                "pp_end": f"{pp_end:#x}",
                "sp_start": f"{sp_start:#x}",
                "sp_end": f"{sp_end:#x}",
                "size": pp_end - pp_start,
                "confidence": "HIGH",
            }
        else:
            print(f"  {name}: boundary not found, trying end boundary...")
            boundary_end = pp[pp_end - 32:pp_end]
            masked_end = mask_bl(boundary_end)
            for pos in range(0, min(len(sp) - 32, 0x30000)):
                if mask_bl(sp[pos:pos + 32]) == masked_end:
                    sp_end = pos + 32
                    sp_start = sp_end - (pp_end - pp_start)
                    print(f"  {name}: PP {pp_start:#x}-{pp_end:#x} → SP {sp_start:#x}-{sp_end:#x} (end-anchored)")
                    results[f"_inject_{name}"] = {
                        "pp_start": f"{pp_start:#x}",
                        "sp_start": f"{sp_start:#x}",
                        "sp_end": f"{sp_end:#x}",
                        "size": pp_end - pp_start,
                        "confidence": "MEDIUM-HIGH",
                    }
                    break

    # Summary
    print("\n" + "=" * 70)
    print("FINAL PURE-FIRMWARE HOOK MAP")
    print("=" * 70)

    verified = 0
    for name in HOOKS:
        r = results.get(name, {})
        conf = r.get("confidence", "NONE")
        icon = "✅" if conf in ("VERIFIED", "HIGH") else "⚠️" if conf in ("MEDIUM-HIGH", "MEDIUM") else "❌"
        if conf in ("VERIFIED", "HIGH"):
            verified += 1
        print(f"  {icon} {name:20s} PP={r.get('pp_offset','?'):>8s} → SP={r.get('sp_offset','?'):>8s}  [{conf}]")

    print(f"\n  VERIFIED/HIGH: {verified}/13")

    outpath = RESEARCH / "space-hooks-pure.json"
    with open(outpath, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\n  Saved to: {outpath}")


if __name__ == "__main__":
    main()
