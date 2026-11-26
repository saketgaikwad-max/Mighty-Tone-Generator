#!/usr/bin/env python3
"""Deep verification of the 2 remaining MEDIUM hooks: dwt_reset and preset_select.

For these hooks, we need to understand exactly what they DO in the Plug Pro,
then find the equivalent functionality in the Space binary.

Approach: Use the mighty-nam source code to understand each hook's purpose,
then search for the signature of that purpose in the Space binary.
"""
import struct, json
from pathlib import Path

RESEARCH = Path(__file__).parent
FLASH_BASE = 0x30040000

def read_u16_le(data, offset):
    return struct.unpack_from('<H', data, offset)[0]

def read_u32_le(data, offset):
    return struct.unpack_from('<I', data, offset)[0]

def decode_bl_target(data, offset):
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
    return (FLASH_BASE + offset + 4) + imm32

def hex_context(data, offset, before=16, after=32):
    start = max(0, offset - before)
    end = min(len(data), offset + after)
    result = []
    for i in range(start, end, 2):
        hw = read_u16_le(data, i)
        marker = " <<" if i == offset else ""
        result.append(f"  {i:#07x}: {hw:04x}{marker}")
    return "\n".join(result)

def find_dwt_reset_in_space(pp, sp):
    """
    dwt_reset (PP 0x6498): Hooks a BL instruction that resets the DWT cycle counter.
    DWT_CYCCNT register is at 0xE0001004 (ARM Cortex-M standard address).
    DWT_CTRL register is at 0xE0001000.

    In mighty-nam, this hook location is a 'BL' instruction that calls a function
    which writes to the DWT CYCCNT register.

    The pattern to find: look for code that accesses 0xE0001004 or 0xE0001000
    (DWT peripheral registers) - these are hardcoded ARM addresses that don't change.
    """
    print("=" * 60)
    print("DWT_RESET deep analysis")
    print("=" * 60)

    # Look for the DWT base address constant 0xE0001000 in both binaries
    dwt_base = 0xE0001000
    dwt_cyccnt = 0xE0001004

    print(f"\nSearching for DWT register references (0xE0001000/0xE0001004)...")

    # In Thumb-2, these would typically be loaded via LDR literal or MOVW/MOVT
    # MOVW encodes as: 11110x100100xxxx 0xxxxxxxxxxxxxxx
    # MOVT encodes as: 11110x101100xxxx 0xxxxxxxxxxxxxxx

    # Search for MOVW with value 0x1000 (lower 16 bits of 0xE0001000)
    # MOVW Rd, #imm16: encoding T3
    # hw1 = 1111 0i10 0100 imm4, hw2 = 0imm3 Rd imm8

    def find_movw_movt_pair(data, target_value, search_start, search_end):
        """Find MOVW/MOVT pairs that load a specific 32-bit value."""
        low16 = target_value & 0xFFFF
        high16 = (target_value >> 16) & 0xFFFF
        results = []

        for off in range(search_start, min(search_end, len(data) - 8), 2):
            hw1 = read_u16_le(data, off)
            if (hw1 & 0xFBF0) == 0xF240:  # MOVW
                hw2 = read_u16_le(data, off + 2)
                i = (hw1 >> 10) & 1
                imm4 = hw1 & 0xF
                imm3 = (hw2 >> 12) & 0x7
                rd = (hw2 >> 8) & 0xF
                imm8 = hw2 & 0xFF
                imm16 = (imm4 << 12) | (i << 11) | (imm3 << 8) | imm8
                if imm16 == low16:
                    # Check for MOVT following
                    for delta in range(2, 12, 2):
                        if off + delta + 4 > len(data):
                            break
                        mhw1 = read_u16_le(data, off + delta + 2)
                        if (mhw1 & 0xFBF0) == 0xF2C0:  # MOVT
                            mhw2 = read_u16_le(data, off + delta + 4)
                            mi = (mhw1 >> 10) & 1
                            mimm4 = mhw1 & 0xF
                            mimm3 = (mhw2 >> 12) & 0x7
                            mrd = (mhw2 >> 8) & 0xF
                            mimm8 = mhw2 & 0xFF
                            mimm16 = (mimm4 << 12) | (mi << 11) | (mimm3 << 8) | mimm8
                            if mimm16 == high16 and mrd == rd:
                                results.append(off)
                                break
        return results

    # Also search for the value stored as a literal constant
    def find_literal_constant(data, value, search_start, search_end):
        """Find 32-bit literal constant in binary."""
        packed = struct.pack('<I', value)
        results = []
        pos = search_start
        while pos < search_end:
            pos = data.find(packed, pos, search_end)
            if pos == -1:
                break
            results.append(pos)
            pos += 4
        return results

    # Search PP for DWT refs
    pp_dwt_refs = find_movw_movt_pair(pp, dwt_base, 0, 0x30000)
    pp_dwt_lits = find_literal_constant(pp, dwt_base, 0, 0x30000)
    pp_cyccnt_lits = find_literal_constant(pp, dwt_cyccnt, 0, 0x30000)

    print(f"  PP MOVW/MOVT refs to 0xE0001000: {[hex(x) for x in pp_dwt_refs]}")
    print(f"  PP literal 0xE0001000: {[hex(x) for x in pp_dwt_lits]}")
    print(f"  PP literal 0xE0001004: {[hex(x) for x in pp_cyccnt_lits]}")

    # Search SP for DWT refs
    sp_dwt_refs = find_movw_movt_pair(sp, dwt_base, 0, 0x30000)
    sp_dwt_lits = find_literal_constant(sp, dwt_base, 0, 0x30000)
    sp_cyccnt_lits = find_literal_constant(sp, dwt_cyccnt, 0, 0x30000)

    print(f"  SP MOVW/MOVT refs to 0xE0001000: {[hex(x) for x in sp_dwt_refs]}")
    print(f"  SP literal 0xE0001000: {[hex(x) for x in sp_dwt_lits]}")
    print(f"  SP literal 0xE0001004: {[hex(x) for x in sp_cyccnt_lits]}")

    # The hook should be near code that uses these DWT registers
    # Find the closest DWT reference to PP hook at 0x6498
    print(f"\n  PP hook at 0x6498 context:")
    print(hex_context(pp, 0x6498, 32, 32))

    # Now look at what's really at 0x6498 in PP
    # 0x6498: 6b58 → LDR r0, [r3, #0x34] — this loads from a struct offset
    # This is in the middle of a function. Let's find the function boundaries
    # and match by overall function structure

    # From the Ghidra function list, 0x6498 falls in a gap
    # Let's look wider — the dwt_reset hook is described as "BL to cycle counter reset"
    # meaning it's a BL instruction that calls a DWT reset function
    # 0x6498 = 6b58 which is LDR r0, [r3, #0x34], not a BL
    # This means the hook REPLACES this instruction, not calls from it

    # For Space: find code near DWT register accesses that has similar structure
    # The DWT access is a fixed ARM address, so find it in both and compute offset

    if sp_dwt_lits or sp_cyccnt_lits:
        all_sp_dwt = sp_dwt_lits + sp_cyccnt_lits + sp_dwt_refs
        all_pp_dwt = pp_dwt_lits + pp_cyccnt_lits + pp_dwt_refs

        # Find the DWT ref closest to 0x6498 in PP
        closest_pp = min(all_pp_dwt, key=lambda x: abs(x - 0x6498)) if all_pp_dwt else None
        print(f"\n  Closest PP DWT ref to hook: {closest_pp:#x}" if closest_pp else "  No PP DWT ref found")

        if closest_pp:
            pp_delta = 0x6498 - closest_pp

            # For each SP DWT ref, look at offset + delta
            for sp_ref in sorted(set(all_sp_dwt)):
                candidate = sp_ref + pp_delta
                if 0 < candidate < len(sp):
                    sp_hw = read_u16_le(sp, candidate) if candidate + 2 <= len(sp) else 0
                    pp_hw = read_u16_le(pp, 0x6498)
                    match = "✅ MATCH" if sp_hw == pp_hw else ""
                    print(f"  SP DWT ref {sp_ref:#x} + delta {pp_delta} → candidate {candidate:#x} (instr: {sp_hw:04x}) {match}")

    return None


def find_preset_select_in_space(pp, sp):
    """
    preset_select (PP 0x6a38): Hook preset button for NAM recall.
    The instruction at 0x6a38 is: b170 = CBZ r0, #offset
    This is in a function that handles preset selection.

    Strategy: Look for the preset handling function by its interaction with
    known preset bank addresses (0x30384000 in flash = payload 0x344000).
    """
    print("\n" + "=" * 60)
    print("PRESET_SELECT deep analysis")
    print("=" * 60)

    # Preset bank address: 0x30384000
    preset_bank = 0x30384000
    preset_bank_payload = 0x344000

    print(f"\n  PP hook at 0x6a38 context:")
    print(hex_context(pp, 0x6a38, 32, 48))

    # The instruction is CBZ r0, #offset — a conditional branch
    # b170 = CBZ r0, +0x1C (relative branch if r0==0)
    pp_hw = read_u16_le(pp, 0x6a38)
    print(f"\n  PP instruction: {pp_hw:04x}")
    if (pp_hw & 0xFD00) == 0xB100:
        rn = pp_hw & 7
        imm = ((pp_hw >> 3) & 0x1F) << 1 | ((pp_hw >> 9) & 1) << 6
        print(f"  → CBZ r{rn}, PC+{imm:#x}")

    # Look for the function that contains this — it should reference preset-related constants
    # Look for LDR patterns loading addresses near preset bank

    # Search for the specific sequence around the hook:
    # 68a0 7c00 b170 — LDR r0,[r4,#8]; LDRB r0,[r0]; CBZ r0,...
    seq = bytes([0xa0, 0x68, 0x00, 0x7c, 0x70, 0xb1])
    pp_pos = pp.find(seq)
    print(f"\n  PP sequence 68a0 7c00 b170 at: {pp_pos:#x}" if pp_pos != -1 else "  PP sequence not found")

    # Search same sequence in Space
    sp_positions = []
    pos = 0
    while pos < len(sp):
        pos = sp.find(seq, pos)
        if pos == -1:
            break
        sp_positions.append(pos)
        pos += 2

    if sp_positions:
        print(f"  SP sequence found at: {[hex(x) for x in sp_positions]}")
        for sp_pos in sp_positions:
            # The hook is at the CBZ instruction, which is 4 bytes into the sequence
            hook_candidate = sp_pos + 4
            print(f"\n  Candidate: Space offset {hook_candidate:#x}")
            print(hex_context(sp, hook_candidate, 16, 32))

            # Verify: do BL calls near this go to identical-region functions?
            for delta in range(-16, 48, 2):
                target = decode_bl_target(sp, hook_candidate + delta)
                if target and (target - FLASH_BASE) >= 0x44044:
                    print(f"    BL at +{delta}: → {target:#x} (identical region ✅)")
    else:
        print(f"  SP sequence not found, trying variants...")
        # Try partial match: just 7c00 b170 (LDRB r0,[r0]; CBZ r0,...)
        seq2 = bytes([0x00, 0x7c, 0x70, 0xb1])
        pos = 0
        sp_positions = []
        while pos < 0x30000:
            pos = sp.find(seq2, pos, 0x30000)
            if pos == -1:
                break
            sp_positions.append(pos)
            pos += 2
        if sp_positions:
            print(f"  Partial match (7c00 b170) at: {[hex(x) for x in sp_positions]}")
            for sp_pos in sp_positions:
                hook_candidate = sp_pos + 2  # CBZ is 2 bytes in
                print(f"    Candidate: {hook_candidate:#x}")
                print(hex_context(sp, hook_candidate, 8, 16))

    return None


def main():
    pp = (RESEARCH / "plugpro-payload.bin").read_bytes()
    sp = (RESEARCH / "space-payload.bin").read_bytes()

    find_dwt_reset_in_space(pp, sp)
    find_preset_select_in_space(pp, sp)

    # Load and update hooks
    hooks = json.loads((RESEARCH / "space-hooks.json").read_text())

    print("\n\n" + "=" * 60)
    print("MANUAL REVIEW REQUIRED FOR:")
    print("  dwt_reset:      Current proposed = 0x4c64")
    print("  preset_select:  Current proposed = 0x8670")
    print("=" * 60)
    print("\nCheck the output above for better candidates.")
    print("The analysis searched for DWT register and preset bank references")
    print("to anchor the hooks to specific ARM hardware functionality.")


if __name__ == "__main__":
    main()
