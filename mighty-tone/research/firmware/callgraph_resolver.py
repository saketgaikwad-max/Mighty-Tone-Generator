#!/usr/bin/env python3
"""Resolve disputed hooks using Ghidra's call graph data.

Key insight: functions in the different region that call the SAME functions
in the identical region (offset >= 0x44044) must be equivalent functions.
This is a very reliable matching signal because call targets in the identical
region are at the SAME addresses in both firmwares.
"""
import json
from pathlib import Path
from collections import defaultdict

RESEARCH = Path(__file__).parent
FLASH_BASE = 0x30040000
IDENTICAL_START = FLASH_BASE + 0x44044  # Functions at same address in both

def load_ghidra_calls(path):
    """Load Ghidra TSV with call targets."""
    funcs = {}
    for line in Path(path).read_text().splitlines()[1:]:  # skip header
        parts = line.split('\t')
        if len(parts) < 4:
            continue
        addr = int(parts[0], 16)
        size = int(parts[1])
        instr_count = int(parts[2])
        calls_str = parts[3].strip()
        call_targets = []
        if calls_str:
            for c in calls_str.split(','):
                c = c.strip()
                if c:
                    call_targets.append(int(c, 16))
        funcs[addr] = {
            "size": size,
            "instr_count": instr_count,
            "call_targets": call_targets,
            "identical_calls": [t for t in call_targets if t >= IDENTICAL_START],
            "diff_calls": [t for t in call_targets if t < IDENTICAL_START],
        }
    return funcs

def find_containing_function(funcs, flash_addr):
    """Find which function contains a given flash address."""
    for addr, info in funcs.items():
        if addr <= flash_addr < addr + info["size"]:
            return addr, info
    return None, None

def match_by_identical_calls(pp_funcs, sp_funcs, pp_func_addr):
    """Find Space function that calls the same identical-region functions."""
    if pp_func_addr not in pp_funcs:
        return []

    pp_info = pp_funcs[pp_func_addr]
    pp_ident_calls = set(pp_info["identical_calls"])

    if not pp_ident_calls:
        return []

    candidates = []
    for sp_addr, sp_info in sp_funcs.items():
        if sp_addr >= IDENTICAL_START:
            continue  # Only look in the different region
        sp_ident_calls = set(sp_info["identical_calls"])
        if not sp_ident_calls:
            continue

        shared = pp_ident_calls & sp_ident_calls
        if shared:
            # Score by: number of shared calls / total unique calls
            union = pp_ident_calls | sp_ident_calls
            score = len(shared) / len(union) if union else 0
            candidates.append({
                "addr": sp_addr,
                "size": sp_info["size"],
                "shared_calls": len(shared),
                "total_pp": len(pp_ident_calls),
                "total_sp": len(sp_ident_calls),
                "score": score,
                "shared_targets": sorted(shared),
                "size_match": sp_info["size"] == pp_info["size"],
                "instr_match": sp_info["instr_count"] == pp_info["instr_count"],
            })

    # Sort by score (descending), then by size match
    candidates.sort(key=lambda x: (-x["score"], -x["shared_calls"], not x["size_match"]))
    return candidates

def main():
    pp_funcs = load_ghidra_calls(RESEARCH / "plugpro-calls.tsv")
    sp_funcs = load_ghidra_calls(RESEARCH / "space-calls.tsv")

    print(f"Loaded {len(pp_funcs)} PP functions, {len(sp_funcs)} SP functions (with call graphs)")

    # The 5 disputed hooks with their PP payload offsets
    disputed = {
        "cmd_dispatch":   0x21243,
        "preset_select":  0x6a38,
        "dwt_reset":      0x6498,
        "button_handler": 0xa05e,
        "codec_startup":  0x8c96,
    }

    prior_results = {
        "cmd_dispatch":   {"A": 0x1ead7, "B": 0x246c3},
        "preset_select":  {"A": 0x8670, "B": 0xd572},
        "dwt_reset":      {"A": 0x4c64, "B": 0x651e},
        "button_handler": {"A": 0x11e34, "B": 0xa05e},
        "codec_startup":  {"A": 0xa260, "B": 0xa266},
    }

    results = {}

    for hook_name, pp_offset in disputed.items():
        pp_flash = FLASH_BASE + pp_offset
        print(f"\n{'='*60}")
        print(f"  {hook_name} (PP offset {pp_offset:#x}, flash {pp_flash:#x})")
        print(f"  Prior results: A={prior_results[hook_name]['A']:#x}, B={prior_results[hook_name]['B']:#x}")
        print(f"{'='*60}")

        # Find containing function
        func_addr, func_info = find_containing_function(pp_funcs, pp_flash)

        if func_addr:
            print(f"  PP containing function: {func_addr:#x}, size={func_info['size']}, instrs={func_info['instr_count']}")
            print(f"  PP identical-region calls: {[hex(x) for x in func_info['identical_calls']]}")
            print(f"  PP diff-region calls: {[hex(x) for x in func_info['diff_calls']]}")

            offset_in_func = pp_flash - func_addr
            print(f"  Hook is at offset +{offset_in_func} within function")

            # Match by call graph
            candidates = match_by_identical_calls(pp_funcs, sp_funcs, func_addr)

            if candidates:
                print(f"\n  Top candidates by call graph:")
                for i, c in enumerate(candidates[:5]):
                    sp_hook = (c["addr"] - FLASH_BASE) + offset_in_func
                    prior_a = prior_results[hook_name]["A"]
                    prior_b = prior_results[hook_name]["B"]
                    confirms = ""
                    if sp_hook == prior_a:
                        confirms = " ← CONFIRMS Analysis A"
                    elif sp_hook == prior_b:
                        confirms = " ← CONFIRMS Analysis B"
                    elif abs(sp_hook - prior_a) <= 8:
                        confirms = f" ← NEAR Analysis A (delta {sp_hook - prior_a})"
                    elif abs(sp_hook - prior_b) <= 8:
                        confirms = f" ← NEAR Analysis B (delta {sp_hook - prior_b})"

                    print(f"    {i+1}. SP func {c['addr']:#x} (size={c['size']}, "
                          f"shared={c['shared_calls']}/{c['total_pp']}, "
                          f"score={c['score']:.2f}, "
                          f"size_match={c['size_match']}, "
                          f"instr_match={c['instr_match']})")
                    print(f"       → Hook would be at SP offset {sp_hook:#x}{confirms}")

                best = candidates[0]
                sp_hook_offset = (best["addr"] - FLASH_BASE) + offset_in_func

                # Determine confidence
                if best["score"] >= 0.8 and best["size_match"]:
                    confidence = "VERIFIED"
                elif best["score"] >= 0.6:
                    confidence = "HIGH"
                elif best["score"] >= 0.4 and best["shared_calls"] >= 2:
                    confidence = "MEDIUM-HIGH"
                else:
                    confidence = "MEDIUM"

                # Extra boost if it confirms one of the prior analyses
                prior_a = prior_results[hook_name]["A"]
                prior_b = prior_results[hook_name]["B"]
                if sp_hook_offset == prior_a or sp_hook_offset == prior_b:
                    if confidence == "HIGH":
                        confidence = "VERIFIED"
                    elif confidence == "MEDIUM-HIGH":
                        confidence = "HIGH"

                results[hook_name] = {
                    "space_offset": sp_hook_offset,
                    "confidence": confidence,
                    "evidence": f"call_graph: {best['shared_calls']} shared identical-region targets, score={best['score']:.2f}, size_match={best['size_match']}",
                    "confirms": "A" if sp_hook_offset == prior_a else "B" if sp_hook_offset == prior_b else "NEITHER",
                }

                print(f"\n  VERDICT: {confidence} → Space offset {sp_hook_offset:#x} (confirms {'Analysis ' + results[hook_name]['confirms'] if results[hook_name]['confirms'] != 'NEITHER' else 'neither prior analysis'})")
            else:
                print(f"  No call graph matches found!")
                results[hook_name] = {"space_offset": None, "confidence": "UNRESOLVED"}
        else:
            print(f"  Hook not inside any Ghidra function — may be in data/table")

            # For hooks not in functions, check if the address is a data reference
            # (like button_handler which might be a pointer in a table)
            results[hook_name] = {"space_offset": None, "confidence": "UNRESOLVED", "note": "not in any function"}

    # Print final summary
    print("\n\n" + "=" * 60)
    print("CALL GRAPH RESOLUTION SUMMARY")
    print("=" * 60)
    for name, r in results.items():
        if r["space_offset"] is not None:
            print(f"  {name:20s} → {r['space_offset']:#x} [{r['confidence']}] confirms={r.get('confirms','?')}")
        else:
            print(f"  {name:20s} → UNRESOLVED [{r['confidence']}]")

    # Save results
    (RESEARCH / "callgraph-resolution.json").write_text(json.dumps(results, indent=2, default=str) + "\n")
    print(f"\nSaved to callgraph-resolution.json")

if __name__ == "__main__":
    main()
