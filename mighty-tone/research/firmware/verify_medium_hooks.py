#!/usr/bin/env python3
"""Cross-validate the 5 MEDIUM confidence hook matches using multiple strategies:
1. Look at the actual instruction at the hook site — what does it DO?
2. Check what functions are called from nearby addresses
3. Use the mighty-nam relocations.json known patterns for validation
4. Look for unique data constants near the hook
"""
import json, struct
from pathlib import Path

RESEARCH = Path(__file__).parent
FLASH_BASE = 0x30040000

def read_u16_le(data, offset):
    return struct.unpack_from('<H', data, offset)[0]

def read_u32_le(data, offset):
    return struct.unpack_from('<I', data, offset)[0]

def decode_bl_target(data, offset):
    """Decode ARM Thumb BL instruction target address."""
    hw1 = read_u16_le(data, offset)
    hw2 = read_u16_le(data, offset + 2)
    if (hw1 & 0xF800) != 0xF000:
        return None
    if (hw2 & 0xD000) != 0xD000:
        return None
    s = (hw1 >> 10) & 1
    j1 = (hw2 >> 13) & 1
    j2 = (hw2 >> 11) & 1
    i1 = ~(j1 ^ s) & 1
    i2 = ~(j2 ^ s) & 1
    imm10 = hw1 & 0x3FF
    imm11 = hw2 & 0x7FF
    imm32 = (s << 24) | (i1 << 23) | (i2 << 22) | (imm10 << 12) | (imm11 << 1)
    if s:
        imm32 |= 0xFE000000
        imm32 -= 0x100000000
    target = (FLASH_BASE + offset + 4) + imm32
    return target

def disasm_context(data, offset, label, count=10):
    """Show raw hex context around a hook point."""
    start = max(0, offset - 8)
    end = min(len(data), offset + count * 2 + 8)
    print(f"\n  {label} context at offset {offset:#x}:")
    for i in range(start, end, 2):
        hw = read_u16_le(data, i)
        marker = " <-- HOOK" if i == offset else ""
        bl_target = decode_bl_target(data, i)
        bl_info = f" (BL → {bl_target:#x})" if bl_target else ""
        print(f"    {i:#07x}: {hw:04x}{bl_info}{marker}")

def search_unique_pattern(pp_data, sp_data, pp_offset, context_size=6):
    """Search for a unique non-relocatable instruction pattern around the hook."""
    # Get instructions around the hook, skipping BL instructions
    patterns = []
    for delta in range(-8, 16, 2):
        off = pp_offset + delta
        if off < 0 or off + 2 > len(pp_data):
            continue
        hw = read_u16_le(pp_data, off)
        # Skip BL first halfword and LDR PC-relative
        if (hw & 0xF800) == 0xF000:
            continue
        if (hw & 0xF800) == 0x4800:
            continue
        patterns.append((delta, hw))

    # Try different pattern lengths
    for plen in range(min(6, len(patterns)), 1, -1):
        for start_idx in range(len(patterns) - plen + 1):
            sub_pattern = patterns[start_idx:start_idx + plen]
            offsets_from_hook = [p[0] for p in sub_pattern]
            values = [p[1] for p in sub_pattern]

            # Search in Space binary
            matches = []
            for sp_base in range(0x1000, min(0x30000, len(sp_data) - 32)):
                found = True
                for i, (delta, val) in enumerate(sub_pattern):
                    sp_off = sp_base + delta - offsets_from_hook[0]
                    if sp_off < 0 or sp_off + 2 > len(sp_data):
                        found = False
                        break
                    sp_hw = read_u16_le(sp_data, sp_off)
                    if sp_hw != val:
                        found = False
                        break
                if found:
                    adjusted = sp_base - offsets_from_hook[0]
                    # Adjust to put the match at the hook offset position
                    match_offset = sp_base + (pp_offset - (pp_offset + offsets_from_hook[0]))
                    matches.append(adjusted)

            if len(matches) == 1:
                return matches[0] + offsets_from_hook[0], plen, "unique_pattern"
            elif 1 < len(matches) <= 3:
                return matches[0] + offsets_from_hook[0], plen, f"best_of_{len(matches)}"

    return None, 0, "no_match"


def check_call_targets_match(pp_data, sp_data, pp_offset, sp_offset, identical_start=0x44044):
    """Check if BL instructions near both offsets call the same targets in the identical region."""
    pp_calls = []
    sp_calls = []

    for delta in range(-16, 32, 2):
        pp_target = decode_bl_target(pp_data, pp_offset + delta)
        if pp_target and (pp_target - FLASH_BASE) >= identical_start:
            pp_calls.append((delta, pp_target))

        sp_target = decode_bl_target(sp_data, sp_offset + delta)
        if sp_target and (sp_target - FLASH_BASE) >= identical_start:
            sp_calls.append((delta, sp_target))

    # Check if same targets are called (at any position)
    pp_targets = set(t for _, t in pp_calls)
    sp_targets = set(t for _, t in sp_calls)
    shared = pp_targets & sp_targets

    return shared, pp_calls, sp_calls


def main():
    pp = (RESEARCH / "plugpro-payload.bin").read_bytes()
    sp = (RESEARCH / "space-payload.bin").read_bytes()
    hooks = json.loads((RESEARCH / "space-hooks.json").read_text())

    medium_hooks = {
        "color_cycling":  {"pp": 0x60ec, "proposed_sp": 0x5fc8},
        "dwt_reset":      {"pp": 0x6498, "proposed_sp": 0x4c64},
        "preset_select":  {"pp": 0x6a38, "proposed_sp": 0x8670},
        "codec_startup":  {"pp": 0x8c96, "proposed_sp": 0x8ca2},
        "button_handler": {"pp": 0xa05e, "proposed_sp": 0xa05e},
    }

    print("=" * 70)
    print("CROSS-VALIDATION OF MEDIUM CONFIDENCE HOOKS")
    print("=" * 70)

    verified = {}

    for name, info in medium_hooks.items():
        pp_off = info["pp"]
        proposed_sp = info["proposed_sp"]

        print(f"\n{'='*60}")
        print(f"  {name}: PP={pp_off:#x}, proposed Space={proposed_sp:#x}")
        print(f"{'='*60}")

        disasm_context(pp, pp_off, "Plug Pro", 8)
        disasm_context(sp, proposed_sp, "Space (proposed)", 8)

        # Strategy 1: Unique pattern search
        found_off, plen, method = search_unique_pattern(pp, sp, pp_off)
        if found_off is not None:
            print(f"\n  Pattern search: found at Space {found_off:#x} via {method} ({plen} instructions)")
            if found_off == proposed_sp:
                print(f"  ✅ CONFIRMS proposed offset")
            else:
                print(f"  ⚠️ DIFFERENT from proposed! Pattern says {found_off:#x}")
        else:
            print(f"\n  Pattern search: no unique match found")

        # Strategy 2: Check call targets in identical region
        shared, pp_calls, sp_calls = check_call_targets_match(pp, sp, pp_off, proposed_sp)
        if shared:
            print(f"\n  Call target check: {len(shared)} shared targets in identical region")
            for t in shared:
                print(f"    → {t:#x}")
            print(f"  ✅ Call targets match")
        else:
            print(f"\n  Call target check: no shared identical-region targets nearby")
            if pp_calls:
                print(f"    PP calls: {[(d, hex(t)) for d, t in pp_calls]}")
            if sp_calls:
                print(f"    SP calls: {[(d, hex(t)) for d, t in sp_calls]}")

        # Strategy 3: Check if the instruction AT the hook is the same type
        pp_hw = read_u16_le(pp, pp_off)
        sp_hw = read_u16_le(sp, proposed_sp)
        pp_type = "BL" if (pp_hw & 0xF800) == 0xF000 else "LDR_PC" if (pp_hw & 0xF800) == 0x4800 else f"OTHER({pp_hw:04x})"
        sp_type = "BL" if (sp_hw & 0xF800) == 0xF000 else "LDR_PC" if (sp_hw & 0xF800) == 0x4800 else f"OTHER({sp_hw:04x})"
        print(f"\n  Instruction type: PP={pp_type}, SP={sp_type}")
        if pp_type == sp_type:
            print(f"  ✅ Same instruction type at hook site")
        elif pp_hw == sp_hw:
            print(f"  ✅ Exact same halfword at hook site")
        else:
            print(f"  ⚠️ Different instruction types!")

        # Final verdict
        confidence_boost = 0
        final_offset = proposed_sp

        if found_off is not None and found_off == proposed_sp:
            confidence_boost += 2
        elif found_off is not None:
            final_offset = found_off
            confidence_boost += 1

        if shared:
            confidence_boost += 2

        if pp_type == sp_type or pp_hw == sp_hw:
            confidence_boost += 1

        final_confidence = "HIGH" if confidence_boost >= 3 else "MEDIUM-HIGH" if confidence_boost >= 2 else "MEDIUM"
        print(f"\n  VERDICT: {final_confidence} → Space offset {final_offset:#x}")

        verified[name] = {
            "space_offset": final_offset,
            "confidence": final_confidence,
            "pattern_match": found_off,
            "shared_call_targets": len(shared),
            "instruction_type_match": pp_type == sp_type or pp_hw == sp_hw,
        }

    # Update the hooks JSON
    for name, v in verified.items():
        if name in hooks:
            hooks[name]["space_offset"] = f"{v['space_offset']:#x}"
            hooks[name]["space_flash"] = f"{FLASH_BASE + v['space_offset']:#x}"
            hooks[name]["confidence"] = v["confidence"]
            hooks[name]["match_method"] += f" + cross_validated"
            hooks[name]["notes"] += f"; Cross-val: pattern={'match' if v['pattern_match']==v['space_offset'] else 'alt'}, calls={v['shared_call_targets']}, instr={'match' if v['instruction_type_match'] else 'diff'}"

    (RESEARCH / "space-hooks.json").write_text(json.dumps(hooks, indent=2) + "\n")
    print("\n\nUpdated space-hooks.json with cross-validated results.")

    # Final summary
    print("\n" + "=" * 70)
    print("FINAL HOOK ADDRESS MAP")
    print("=" * 70)
    for name in list(medium_hooks.keys()) + [h for h in hooks if h not in medium_hooks and not h.startswith("_")]:
        if name.startswith("_"):
            continue
        h = hooks[name]
        print(f"  {name:20s} PP={h['plugpro_offset']:>8s} → SP={h['space_offset']:>8s}  [{h['confidence']}]")


if __name__ == "__main__":
    main()
