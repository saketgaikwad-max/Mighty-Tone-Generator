#!/usr/bin/env python3
"""Match functions between NUX Mighty Plug Pro and Mighty Space firmware.

Uses multiple strategies:
1. Identical-region anchoring (functions at same address in both)
2. Masked byte hash matching (ignore BL/B relative offsets)
3. Function size + instruction count matching
4. Call graph matching (functions calling same targets in identical region)
5. Raw byte pattern search in payload binaries

Outputs space-hooks.json with confidence ratings.
"""

import json, hashlib, struct, sys
from pathlib import Path
from collections import defaultdict

RESEARCH = Path(__file__).parent
FLASH_BASE = 0x30040000
DIFF_REGION_START = 0x1844   # payload offset where differences begin
DIFF_REGION_END   = 0x2BC44  # payload offset where differences end
IDENTICAL_START   = 0x44044  # payload offset where identical region starts

# The 15 hook points (Plug Pro payload offsets)
HOOKS = {
    "amp_process":     {"offset": 0x55b4,  "size": 8},
    "amp_init":        {"offset": 0x581a,  "size": 10},
    "bank_service":    {"offset": 0x5868,  "size": 8},
    "color_cycling":   {"offset": 0x60ec,  "size": 8},
    "dwt_reset":       {"offset": 0x6498,  "size": 4},
    "preset_select":   {"offset": 0x6a38,  "size": 8},
    "codec_startup":   {"offset": 0x8c96,  "size": 4},
    "button_handler":  {"offset": 0xa05e,  "size": 10},
    "active_dispatch": {"offset": 0xb23c,  "size": 8},
    "audio_callback":  {"offset": 0xe19c,  "size": 8},
    "version_resp":    {"offset": 0x1088c, "size": 8},
    "cmd_dispatch":    {"offset": 0x21243, "size": 4},
    "irq_trampoline":  {"offset": 0x229b0, "size": 4},
}

INJECTION_REGIONS = {
    "retired_audio": {"start": 0x1c0e8, "end": 0x1c270, "size": 392},
    "nam_engine":    {"start": 0x1c45c, "end": 0x1d830, "size": 5076},
}


def payload_to_flash(offset):
    return FLASH_BASE + offset

def flash_to_payload(addr):
    return addr - FLASH_BASE


def load_function_list(path):
    """Load Ghidra function list: {flash_addr: {"size": int, "name": str}}"""
    funcs = {}
    for line in Path(path).read_text().splitlines():
        parts = line.split()
        if len(parts) >= 3:
            addr = int(parts[0], 16)
            size = int(parts[1])
            name = parts[2]
            funcs[addr] = {"size": size, "name": name, "payload_offset": flash_to_payload(addr)}
        elif len(parts) == 2:
            addr = int(parts[0], 16)
            size = int(parts[1])
            funcs[addr] = {"size": size, "name": f"FUN_{addr:08x}", "payload_offset": flash_to_payload(addr)}
    return funcs


def load_detailed_functions(path):
    """Load Ghidra detailed export TSV."""
    funcs = {}
    if not Path(path).exists():
        return funcs
    lines = Path(path).read_text().splitlines()
    if not lines:
        return funcs
    header = lines[0].split('\t')
    for line in lines[1:]:
        parts = line.split('\t')
        if len(parts) < 6:
            continue
        addr_str = parts[0]
        addr = int(addr_str, 16) if addr_str.startswith("0x") else int(addr_str.replace(":", ""), 16)
        funcs[addr] = {
            "size": int(parts[1]),
            "instr_count": int(parts[2]),
            "byte_hash": parts[3],
            "call_targets": parts[4].split(",") if parts[4] else [],
            "first_bytes": parts[5],
        }
    return funcs


def find_containing_function(funcs, payload_offset):
    """Find which function contains a given payload offset."""
    target_flash = payload_to_flash(payload_offset)
    best = None
    for addr, info in funcs.items():
        if addr <= target_flash < addr + info["size"]:
            return addr, info
        if addr <= target_flash and (best is None or addr > best):
            best = addr
    if best and best + funcs[best]["size"] > target_flash:
        return best, funcs[best]
    return None, None


def mask_bl_instructions(data):
    """Mask out relative address fields in BL/B.W Thumb-2 instructions."""
    masked = bytearray(data)
    i = 0
    while i < len(masked) - 3:
        hw = (masked[i+1] << 8) | masked[i]
        if (hw & 0xF800) == 0xF000:
            hw2 = (masked[i+3] << 8) | masked[i+2]
            if (hw2 & 0xD000) == 0xD000 or (hw2 & 0xD000) == 0x9000:
                masked[i] = 0
                masked[i+1] = masked[i+1] & 0xF8
                masked[i+2] = 0
                masked[i+3] = masked[i+3] & 0xD0
                i += 4
                continue
        # Also mask LDR literal (PC-relative) loads
        # Thumb: 01001xxx xxxxxxxx (LDR Rt, [PC, #imm])
        if (hw & 0xF800) == 0x4800:
            masked[i] = 0
            i += 2
            continue
        i += 2
    return bytes(masked)


def search_pattern_in_binary(pattern, binary, start=0, end=None):
    """Search for a byte pattern in binary data."""
    if end is None:
        end = len(binary)
    idx = binary.find(pattern, start, end)
    return idx


def match_by_size_and_position(pp_funcs, sp_funcs, pp_func_addr, pp_func_info):
    """Find Space function by size match within the different region."""
    target_size = pp_func_info["size"]
    pp_offset = flash_to_payload(pp_func_addr)

    candidates = []
    for addr, info in sp_funcs.items():
        sp_offset = flash_to_payload(addr)
        if DIFF_REGION_START <= sp_offset <= DIFF_REGION_END:
            if info["size"] == target_size:
                candidates.append((addr, info, abs(sp_offset - pp_offset)))

    candidates.sort(key=lambda x: x[2])
    return candidates


def match_by_masked_bytes(pp_binary, sp_binary, pp_func_addr, pp_func_size):
    """Match by masked byte pattern in the Space binary."""
    pp_offset = flash_to_payload(pp_func_addr)

    raw_bytes = pp_binary[pp_offset:pp_offset + min(pp_func_size, 64)]
    if len(raw_bytes) < 8:
        return []

    masked = mask_bl_instructions(raw_bytes)

    candidates = []
    search_start = DIFF_REGION_START
    search_end = min(DIFF_REGION_END + 0x10000, len(sp_binary))

    # Try different pattern lengths
    for plen in [min(len(masked), 32), min(len(masked), 16), min(len(masked), 8)]:
        pattern = masked[:plen]
        # Search by sliding window with masking
        for pos in range(search_start, search_end - plen):
            sp_chunk = sp_binary[pos:pos + plen]
            sp_masked = mask_bl_instructions(sp_chunk)
            if sp_masked == pattern:
                candidates.append(pos)
        if candidates:
            break

    return candidates


def match_by_call_graph(pp_detailed, sp_detailed, pp_func_addr):
    """Match by identical call targets in the identical region."""
    if pp_func_addr not in pp_detailed:
        return []

    pp_info = pp_detailed[pp_func_addr]
    pp_calls = set()
    for target in pp_info.get("call_targets", []):
        try:
            t = int(target, 16) if isinstance(target, str) else target
            if flash_to_payload(t) >= IDENTICAL_START:
                pp_calls.add(t)
        except (ValueError, TypeError):
            continue

    if not pp_calls:
        return []

    candidates = []
    for addr, info in sp_detailed.items():
        sp_offset = flash_to_payload(addr)
        if not (DIFF_REGION_START <= sp_offset <= DIFF_REGION_END):
            continue

        sp_calls = set()
        for target in info.get("call_targets", []):
            try:
                t = int(target, 16) if isinstance(target, str) else target
                if flash_to_payload(t) >= IDENTICAL_START:
                    sp_calls.add(t)
            except (ValueError, TypeError):
                continue

        if pp_calls and pp_calls == sp_calls:
            candidates.append((addr, info, len(pp_calls)))

    candidates.sort(key=lambda x: -x[2])
    return candidates


def find_injection_regions(sp_binary, sp_funcs):
    """Find retired AMP model regions in Space firmware suitable for code injection.

    These are contiguous regions of old AMP model data/code that can be reclaimed.
    In the Plug Pro, mighty-nam uses regions at payload 0x1c0e8-0x1c270 and 0x1c45c-0x1d830.
    The Space should have similar regions at nearby (but shifted) offsets.
    """
    results = {}

    # Look for the same function boundaries in Space
    # The injection regions are between/within retired AMP model functions
    # Search for large gaps between functions in the diff region
    sorted_funcs = sorted(
        [(addr, info) for addr, info in sp_funcs.items()
         if DIFF_REGION_START <= flash_to_payload(addr) <= DIFF_REGION_END + 0x10000],
        key=lambda x: x[0]
    )

    # Find gaps > 256 bytes between functions (potential code injection sites)
    gaps = []
    for i in range(len(sorted_funcs) - 1):
        end_of_current = sorted_funcs[i][0] + sorted_funcs[i][1]["size"]
        start_of_next = sorted_funcs[i+1][0]
        gap = start_of_next - end_of_current
        if gap > 256:
            gaps.append({
                "start": flash_to_payload(end_of_current),
                "end": flash_to_payload(start_of_next),
                "size": gap,
                "after_func": f"FUN_{sorted_funcs[i][0]:08x}",
                "before_func": f"FUN_{sorted_funcs[i+1][0]:08x}",
            })

    results["gaps"] = gaps
    return results


def main():
    print("=" * 70)
    print("NUX Mighty Space Hook Address Matcher")
    print("=" * 70)

    # Load function lists
    pp_funcs = load_function_list(RESEARCH / "ghidra-functions-plugpro.txt")
    sp_funcs = load_function_list(RESEARCH / "ghidra-functions-space.txt")
    print(f"Loaded {len(pp_funcs)} Plug Pro functions, {len(sp_funcs)} Space functions")

    # Load detailed exports if available
    pp_detailed = load_detailed_functions(RESEARCH / "plugpro-detailed.tsv")
    sp_detailed = load_detailed_functions(RESEARCH / "space-detailed.tsv")
    if pp_detailed:
        print(f"Loaded {len(pp_detailed)} detailed Plug Pro functions")
    if sp_detailed:
        print(f"Loaded {len(sp_detailed)} detailed Space functions")

    # Load raw binaries
    pp_binary = (RESEARCH / "plugpro-payload.bin").read_bytes()
    sp_binary = (RESEARCH / "space-payload.bin").read_bytes()
    print(f"Plug Pro payload: {len(pp_binary)} bytes")
    print(f"Space payload: {len(sp_binary)} bytes")

    # Verify identical region
    ident_match = pp_binary[IDENTICAL_START:IDENTICAL_START+1000] == sp_binary[IDENTICAL_START:IDENTICAL_START+1000]
    print(f"Identical region check (offset {IDENTICAL_START:#x}): {'PASS' if ident_match else 'FAIL'}")

    results = {}

    print("\n" + "=" * 70)
    print("MATCHING HOOK POINTS")
    print("=" * 70)

    for hook_name, hook_info in HOOKS.items():
        pp_offset = hook_info["offset"]
        pp_flash = payload_to_flash(pp_offset)
        print(f"\n--- {hook_name} (PP offset {pp_offset:#x}, flash {pp_flash:#x}) ---")

        # Find containing function
        func_addr, func_info = find_containing_function(pp_funcs, pp_offset)
        if func_addr:
            print(f"  Containing function: {func_info['name']} at {func_addr:#x}, size={func_info['size']}")
        else:
            print(f"  WARNING: No containing function found!")
            func_info = {"size": 64}
            func_addr = pp_flash

        best_match = None
        best_confidence = "NONE"
        match_method = "none"
        notes = []

        # Strategy 1: Exact masked byte match
        masked_pp = mask_bl_instructions(pp_binary[pp_offset:pp_offset+32])
        for window in [32, 24, 16, 12, 8]:
            if window > len(masked_pp):
                continue
            pattern = masked_pp[:window]
            for pos in range(DIFF_REGION_START, min(DIFF_REGION_END + 0x10000, len(sp_binary) - window)):
                sp_chunk = sp_binary[pos:pos + window]
                sp_masked = mask_bl_instructions(sp_chunk)
                if sp_masked == pattern:
                    offset_in_func = pp_offset - flash_to_payload(func_addr) if func_addr else 0
                    best_match = pos
                    if window >= 24:
                        best_confidence = "HIGH"
                    elif window >= 16:
                        best_confidence = "MEDIUM-HIGH"
                    else:
                        best_confidence = "MEDIUM"
                    match_method = f"masked_bytes_{window}B"
                    notes.append(f"Matched {window} masked bytes at Space offset {pos:#x}")
                    break
            if best_match is not None:
                break

        # Strategy 2: Function size + position matching
        if best_match is None and func_addr:
            candidates = match_by_size_and_position(pp_funcs, sp_funcs, func_addr, func_info)
            if candidates:
                # If hook is at an offset within the function, apply same offset
                offset_in_func = pp_offset - flash_to_payload(func_addr)
                sp_func_addr = candidates[0][0]
                best_match = flash_to_payload(sp_func_addr) + offset_in_func
                if len(candidates) == 1:
                    best_confidence = "MEDIUM-HIGH"
                    match_method = "unique_size_match"
                else:
                    best_confidence = "MEDIUM"
                    match_method = f"size_match_{len(candidates)}_candidates"
                notes.append(f"Function size {func_info['size']}, {len(candidates)} candidate(s)")
                notes.append(f"Best candidate: FUN_{sp_func_addr:08x} (closest position)")

        # Strategy 3: Call graph matching (if detailed data available)
        if best_confidence in ("NONE", "LOW") and pp_detailed and sp_detailed and func_addr:
            cg_candidates = match_by_call_graph(pp_detailed, sp_detailed, func_addr)
            if cg_candidates:
                offset_in_func = pp_offset - flash_to_payload(func_addr)
                sp_func_addr = cg_candidates[0][0]
                cg_match = flash_to_payload(sp_func_addr) + offset_in_func
                shared_calls = cg_candidates[0][2]

                if best_match is None:
                    best_match = cg_match
                    best_confidence = "MEDIUM-HIGH" if shared_calls >= 3 else "MEDIUM"
                    match_method = f"call_graph_{shared_calls}_shared"
                elif cg_match == best_match:
                    best_confidence = "HIGH"
                    notes.append(f"Call graph confirms match ({shared_calls} shared targets)")
                else:
                    notes.append(f"Call graph suggests different addr {cg_match:#x} ({shared_calls} shared)")

        result = {
            "plugpro_offset": f"{pp_offset:#x}",
            "plugpro_flash": f"{pp_flash:#x}",
            "space_offset": f"{best_match:#x}" if best_match is not None else "UNRESOLVED",
            "space_flash": f"{payload_to_flash(best_match):#x}" if best_match is not None else "UNRESOLVED",
            "confidence": best_confidence,
            "match_method": match_method,
            "notes": "; ".join(notes) if notes else "",
        }

        if func_addr:
            result["containing_function"] = {
                "plugpro": f"{func_addr:#x}",
                "size": func_info["size"],
                "offset_in_func": pp_offset - flash_to_payload(func_addr),
            }

        results[hook_name] = result

        status = "✅" if best_confidence in ("HIGH", "MEDIUM-HIGH") else "⚠️" if best_confidence == "MEDIUM" else "❌"
        print(f"  {status} Space offset: {result['space_offset']} ({best_confidence}) via {match_method}")

    # Find injection regions
    print("\n" + "=" * 70)
    print("FINDING CODE INJECTION REGIONS")
    print("=" * 70)

    injection = find_injection_regions(sp_binary, sp_funcs)

    print(f"\nFound {len(injection['gaps'])} gaps > 256 bytes:")
    for gap in injection["gaps"]:
        print(f"  {gap['start']:#x}-{gap['end']:#x} ({gap['size']} bytes) between {gap['after_func']} and {gap['before_func']}")

    results["_injection_regions"] = injection
    results["_injection_plugpro"] = INJECTION_REGIONS

    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)

    high = sum(1 for h in HOOKS if results[h]["confidence"] in ("HIGH", "MEDIUM-HIGH"))
    medium = sum(1 for h in HOOKS if results[h]["confidence"] == "MEDIUM")
    low = sum(1 for h in HOOKS if results[h]["confidence"] in ("LOW", "NONE"))

    print(f"  HIGH/MEDIUM-HIGH confidence: {high}/13")
    print(f"  MEDIUM confidence: {medium}/13")
    print(f"  LOW/UNRESOLVED: {low}/13")

    overall = "READY" if low == 0 and high >= 10 else "NEEDS REVIEW" if low <= 3 else "INSUFFICIENT"
    print(f"\n  Overall: {overall}")

    # Write output
    output_path = RESEARCH / "space-hooks.json"
    output_path.write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nResults written to: {output_path}")


if __name__ == "__main__":
    main()
