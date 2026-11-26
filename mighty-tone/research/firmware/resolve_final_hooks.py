#!/usr/bin/env python3
"""Final resolution of dwt_reset and preset_select using anchor-based approach."""
import struct, json
from pathlib import Path

RESEARCH = Path(__file__).parent
FLASH_BASE = 0x30040000

def read_u16_le(data, offset):
    return struct.unpack_from('<H', data, offset)[0]

def hex_dump(data, offset, count=20):
    for i in range(count):
        o = offset + i * 2
        if o + 2 > len(data):
            break
        hw = read_u16_le(data, o)
        print(f"    {o:#07x}: {hw:04x}")

def main():
    pp = (RESEARCH / "plugpro-payload.bin").read_bytes()
    sp = (RESEARCH / "space-payload.bin").read_bytes()
    hooks = json.loads((RESEARCH / "space-hooks.json").read_text())

    print("=" * 60)
    print("RESOLVING dwt_reset")
    print("=" * 60)

    # DWT literal is at PP 0x6c84, SP 0xe0d8
    # The function containing the DWT access should be nearby in both
    # PP dwt_reset hook is at 0x6498, which is 0x7EC bytes before the DWT literal
    # Let's look at the function structure around the PP hook

    # From Ghidra: PP 0x6498 is in a gap, but nearby functions include:
    # FUN_30046430 (size 22) and FUN_3004644c (size 76)
    # The hook at 0x6498 is at payload 0x6498, flash 0x30046498
    # This is inside FUN_3004644c (0x4644c to 0x46498 = 76 bytes? No, 0x4644c + 76 = 0x46498)
    # So FUN_3004644c ends right at the hook! The hook is at the last instruction.

    # Actually let's re-check: 0x3004644c is the function start, size=76
    # 0x3004644c + 76 = 0x30046498 — so 0x6498 is the byte AFTER FUN_3004644c
    # The next function in the PP list near this area...

    # Let's find by structure: search for the instruction sequence leading up to the hook
    # PP bytes at 0x648c-0x6498: 4b59 f892 5020 f005 0503 2d03 d104
    # These are register operations that don't depend on addresses
    seq = bytes([0x03, 0x2d, 0x04, 0xd1])  # 2d03 d104 — CMP r5,#3; BNE+4
    pp_pos = pp.find(seq, 0x6490, 0x64a0)
    print(f"  PP anchor sequence '2d03 d104' at: {pp_pos:#x}" if pp_pos >= 0 else "  not found")

    # Search in Space
    sp_candidates = []
    pos = 0
    while pos < 0x30000:
        pos = sp.find(seq, pos, 0x30000)
        if pos == -1:
            break
        sp_candidates.append(pos)
        pos += 2

    print(f"  SP anchor sequence found at: {[hex(x) for x in sp_candidates]}")

    # For each candidate, check if the next instruction matches PP's 6b58 (LDR r0,[r3,#0x34])
    pp_hook_instr = read_u16_le(pp, 0x6498)
    print(f"  PP hook instruction: {pp_hook_instr:04x} (LDR r0, [r3, #0x34])")

    for sp_pos in sp_candidates:
        # In PP, the sequence is at 0x6494, hook is at 0x6498 (4 bytes later)
        candidate_hook = sp_pos + (0x6498 - 0x6494)
        if candidate_hook + 2 > len(sp):
            continue
        sp_instr = read_u16_le(sp, candidate_hook)
        match = "✅ MATCH" if sp_instr == pp_hook_instr else ""
        print(f"    Candidate: SP {candidate_hook:#x}, instr={sp_instr:04x} {match}")
        if sp_instr == pp_hook_instr:
            print(f"\n  ✅ dwt_reset RESOLVED: Space offset = {candidate_hook:#x}")
            print(f"     Context around match:")
            hex_dump(sp, candidate_hook - 16, 16)

            hooks["dwt_reset"]["space_offset"] = f"{candidate_hook:#x}"
            hooks["dwt_reset"]["space_flash"] = f"{FLASH_BASE + candidate_hook:#x}"
            hooks["dwt_reset"]["confidence"] = "HIGH"
            hooks["dwt_reset"]["match_method"] += " + anchor_resolved"
            break

    print("\n" + "=" * 60)
    print("RESOLVING preset_select")
    print("=" * 60)

    # PP preset_select at 0x6a38: CBZ r0, +0x1C
    # The surrounding pattern: 68a0 7c00 b170 (LDR r0,[r4,#8]; LDRB r0,[r0]; CBZ r0,+0x1C)
    # The full seq didn't match. Let's try just the context before:
    # 2801 d016 68a0 7c00 b170  — CMP r0,#1; BEQ+0x2C; LDR r0,[r4,#8]; LDRB r0,[r0]; CBZ r0,...

    # Try the wider unique pattern before the hook
    seq1 = bytes([0x01, 0x28, 0x16, 0xd0])  # 2801 d016 — CMP r0,#1; BEQ
    pp_pos1 = pp.find(seq1, 0x6a28, 0x6a40)
    print(f"  PP anchor '2801 d016' at: {pp_pos1:#x}" if pp_pos1 >= 0 else "  not found")

    sp_cands = []
    pos = 0
    while pos < 0x30000:
        pos = sp.find(seq1, pos, 0x30000)
        if pos == -1:
            break
        # Check if followed by 68a0 7c00 and some CBZ variant
        if pos + 8 < len(sp):
            next1 = read_u16_le(sp, pos + 4)
            next2 = read_u16_le(sp, pos + 6)
            if next1 == 0x68a0 and next2 == 0x7c00:
                sp_cands.append(pos)
        pos += 2

    print(f"  SP matches for '2801 d016 68a0 7c00': {[hex(x) for x in sp_cands]}")

    if not sp_cands:
        # Try without the BEQ offset (d016 is relative, might be different)
        seq2 = bytes([0xa0, 0x68, 0x00, 0x7c])  # 68a0 7c00
        pos = 0
        sp_cands2 = []
        while pos < 0x30000:
            pos = sp.find(seq2, pos, 0x30000)
            if pos == -1:
                break
            # Check if next is CBZ (b1xx or b9xx)
            if pos + 4 < len(sp):
                next_hw = read_u16_le(sp, pos + 4)
                if (next_hw & 0xFD00) == 0xB100 or (next_hw & 0xFD00) == 0xB900:
                    sp_cands2.append(pos)
            pos += 2
        print(f"  SP matches for '68a0 7c00' + CBZ: {[hex(x) for x in sp_cands2]}")

        for sp_pos in sp_cands2:
            candidate = sp_pos + 4  # CBZ is 4 bytes after 68a0
            sp_instr = read_u16_le(sp, candidate)
            print(f"\n  Candidate: SP {candidate:#x}, instr={sp_instr:04x}")
            print(f"  Context:")
            hex_dump(sp, candidate - 16, 20)

            # Verify: check if further context matches
            # In PP: after CBZ (b170), next is 4873 (LDR r0, [PC, #0x1CC])
            pp_after = read_u16_le(pp, 0x6a3a)
            sp_after = read_u16_le(sp, candidate + 2)
            # Both should be LDR PC-relative (48xx)
            if (pp_after & 0xF800) == 0x4800 and (sp_after & 0xF800) == 0x4800:
                print(f"  ✅ Both followed by LDR PC-relative: PP={pp_after:04x} SP={sp_after:04x}")
                hooks["preset_select"]["space_offset"] = f"{candidate:#x}"
                hooks["preset_select"]["space_flash"] = f"{FLASH_BASE + candidate:#x}"
                hooks["preset_select"]["confidence"] = "HIGH"
                hooks["preset_select"]["match_method"] += " + context_resolved"
                print(f"\n  ✅ preset_select RESOLVED: Space offset = {candidate:#x}")
                break

    elif sp_cands:
        # Use the exact match
        for sp_pos in sp_cands:
            candidate = sp_pos + 8  # 2801 d016 68a0 7c00 → CBZ at +8
            sp_instr = read_u16_le(sp, candidate)
            if (sp_instr & 0xFD00) == 0xB100:
                hooks["preset_select"]["space_offset"] = f"{candidate:#x}"
                hooks["preset_select"]["space_flash"] = f"{FLASH_BASE + candidate:#x}"
                hooks["preset_select"]["confidence"] = "HIGH"
                hooks["preset_select"]["match_method"] += " + full_context_resolved"
                print(f"\n  ✅ preset_select RESOLVED: Space offset = {candidate:#x}")
                break

    # Save updated hooks
    (RESEARCH / "space-hooks.json").write_text(json.dumps(hooks, indent=2) + "\n")

    # Print final summary
    print("\n\n" + "=" * 60)
    print("FINAL COMPLETE HOOK ADDRESS MAP")
    print("=" * 60)
    for name, h in hooks.items():
        if name.startswith("_"):
            continue
        conf = h["confidence"]
        icon = "✅" if conf in ("HIGH", "MEDIUM-HIGH") else "⚠️"
        print(f"  {icon} {name:20s} PP={h['plugpro_offset']:>8s} → SP={h['space_offset']:>8s}  [{conf}]")

    high = sum(1 for h in hooks if not h.startswith("_") and hooks[h]["confidence"] in ("HIGH", "MEDIUM-HIGH"))
    total = sum(1 for h in hooks if not h.startswith("_"))
    print(f"\n  Confidence: {high}/{total} HIGH or MEDIUM-HIGH")

if __name__ == "__main__":
    main()
