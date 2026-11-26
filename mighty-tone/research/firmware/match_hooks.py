#!/usr/bin/env python3
"""
match_hooks.py - Find Mighty Space firmware hook addresses corresponding to
known Mighty Plug Pro hook points.

Both devices use the NXP MIMXRT1176 (ARM Cortex-M7) with 98.95% identical
firmware. The differences are in a ~173KB region (payload offset 0x1844-0x2BC44)
where device-specific init code shifts function addresses.

Strategy:
  1. For each Plug Pro hook, extract distinctive byte patterns from around
     the hook location in the Plug Pro payload.
  2. Search for those patterns in the Space payload within the different
     region, trying progressively shorter windows.
  3. For hooks where byte patterns don't match (due to different register
     allocation or structure offsets), fall back to:
       a) Instruction-class sequence matching (ARM Thumb-2 opcode patterns)
       b) Surrounding context analysis (non-contiguous byte matching)
  4. For code injection regions, match start/end boundaries.

Output: space-hooks.json with each hook's Space offset, confidence, and method.
"""

import json
import struct
import os
import sys

# ----- Configuration -----
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PP_PATH = os.path.join(BASE_DIR, "plugpro-payload.bin")
SP_PATH = os.path.join(BASE_DIR, "space-payload.bin")
OUTPUT_PATH = os.path.join(BASE_DIR, "space-hooks.json")
FLASH_BASE = 0x30040000
DIFF_START = 0x1844
DIFF_END = 0x2BC44

# Plug Pro hook definitions: name -> (payload_offset, patch_size, description)
HOOKS = {
    "amp_process":     (0x55B4, 8,  "Replace AMP DSP with NAM"),
    "amp_init":        (0x581A, 10, "Replace AMP init"),
    "bank_service":    (0x5868, 8,  "Replace retired AMP service"),
    "color_cycling":   (0x60EC, 8,  "Hook preset color for NAM bank"),
    "dwt_reset":       (0x6498, 4,  "Cycle counter reset"),
    "preset_select":   (0x6A38, 8,  "Hook preset button for NAM recall"),
    "codec_startup":   (0x8C96, 4,  "ADC short-delay register write"),
    "button_handler":  (0xA05E, 10, "Looper gesture handling"),
    "active_dispatch": (0xB23C, 8,  "Replace effect dispatcher"),
    "audio_callback":  (0xE19C, 8,  "Replace SAI audio IRQ"),
    "version_resp":    (0x1088C, 8, "Replace SysEx version"),
    "cmd_dispatch":    (0x21243, 4, "NAM protocol handler dispatch"),
    "irq_trampoline":  (0x229B0, 4, "Audio IRQ timing wrapper"),
}

INJECTION_REGIONS = {
    "retired_audio": (0x1C0E8, 0x1C270, "Code injection region 1 (392 bytes)"),
    "nam_engine":    (0x1C45C, 0x1D830, "Code injection region 2 (5076 bytes)"),
}


def load_payload(path):
    with open(path, "rb") as f:
        return f.read()


# ============================================================
# Strategy 1: Exact byte pattern matching
# ============================================================
def find_unique_byte_match(pp, sp, hook_offset, search_start, search_end):
    """Try to find a unique byte pattern match for the hook location.
    Returns (sp_offset, window_size, start_offset_from_hook) or None."""

    for window in [32, 24, 16, 12, 8, 6]:
        for start_off in [0, -4, -8, -16, 4, 8, -32]:
            actual_off = hook_offset + start_off
            if actual_off < 0:
                continue
            if actual_off + window > len(pp):
                continue

            pat = pp[actual_off:actual_off + window]
            matches = []
            pos = search_start
            while pos < search_end:
                found = sp.find(pat, pos, search_end)
                if found < 0:
                    break
                matches.append(found)
                pos = found + 1
                if len(matches) > 5:
                    break

            if len(matches) == 1:
                sp_hook = matches[0] - start_off
                return sp_hook, window, start_off

    return None


# ============================================================
# Strategy 2: Instruction-class sequence matching
# ============================================================
def classify_instruction(data, pos):
    """Classify a Thumb-2 instruction at the given position."""
    if pos + 1 >= len(data):
        return None, 0
    hw = struct.unpack_from("<H", data, pos)[0]
    top5 = (hw >> 11) & 0x1F

    if top5 in (0x1D, 0x1E, 0x1F) and pos + 3 < len(data):
        hw2 = struct.unpack_from("<H", data, pos + 2)[0]
        if (hw & 0xFFF0) == 0xF890:
            return "LDRB.W", 4
        elif (hw & 0xFFF0) == 0xF880:
            return "STRB.W", 4
        elif (hw & 0xFFF0) == 0xF8D0:
            return "LDR.W", 4
        elif (hw & 0xFBE0) in (0xF000, 0xF020, 0xF040, 0xF060):
            return "DP32", 4
        elif (hw & 0xFBF0) in (0xF1B0, 0xF5B0, 0xF1A0, 0xF5A0):
            return "ARITH.W", 4
        elif (hw & 0xFFFF) == 0xBDE8:
            return "POP.W", 4
        elif (hw & 0xFFEF) in (0x4FF0, 0x4FF4):
            return "MOV.W", 4
        elif (hw & 0xFFF0) == 0xF240:
            return "MOVW", 4
        elif (hw & 0xF800) == 0xF000 and (hw2 & 0xD000) >= 0x8000:
            return "BL", 4
        else:
            return "W32", 4
    else:
        if (hw & 0xF800) == 0x6800:
            return "LDR", 2
        elif (hw & 0xF800) == 0x7000:
            return "STRB", 2
        elif (hw & 0xF800) == 0x7800:
            return "LDRB", 2
        elif (hw & 0xF800) == 0x6000:
            return "STR", 2
        elif (hw & 0xF800) == 0x2800:
            return "CMP", 2
        elif (hw & 0xFF00) in [0xD000 + i * 0x100 for i in range(14)]:
            return "Bcc", 2
        elif (hw & 0xF800) == 0xE000:
            return "B", 2
        elif (hw & 0xFF00) in (0xB900, 0xB100):
            return "CBx", 2
        elif (hw & 0xF800) == 0x2000:
            return "MOV", 2
        elif (hw & 0xFF00) == 0x4800:
            return "LDR_PC", 2
        elif (hw & 0xFF00) == 0xBD00:
            return "POP", 2
        elif (hw & 0xFF00) == 0xBF00:
            return "IT", 2
        elif (hw & 0xFF00) == 0xB500:
            return "PUSH", 2
        else:
            return "T16", 2


def get_instruction_pattern(data, start, max_instrs=30):
    """Extract instruction-class sequence from a Thumb-2 stream."""
    result = []
    pos = start
    while len(result) < max_instrs and pos + 1 < len(data):
        cls, size = classify_instruction(data, pos)
        if cls is None:
            break
        result.append((cls, pos, size))
        pos += size
    return result


def find_opcode_sequence_match(pp, sp, pp_offset, sig, hook_in_sig,
                               search_start, search_end, max_mismatches=0):
    """Search the Space payload for a matching opcode sequence."""
    found = []
    for start in range(search_start, search_end - 200, 2):
        sp_classes = get_instruction_pattern(sp, start, len(sig) + 5)
        sp_pat = [c[0] for c in sp_classes]
        for j in range(len(sp_pat) - len(sig) + 1):
            mismatches = sum(
                1 for k in range(len(sig)) if sp_pat[j + k] != sig[k]
            )
            if mismatches <= max_mismatches:
                hook_off = sp_classes[j + hook_in_sig][1]
                found.append((hook_off, mismatches))
                break

    # Deduplicate
    seen = set()
    unique = []
    for h, m in found:
        if h not in seen:
            seen.add(h)
            unique.append((h, m))
    return unique


# ============================================================
# Strategy 3: Context-based matching (non-contiguous)
# ============================================================
def context_match_score(pp, sp, pp_off, sp_off, window=1000):
    """Compute non-contiguous byte match percentage in a window."""
    total = 0
    match = 0
    for i in range(-window, window):
        if 0 <= pp_off + i < len(pp) and 0 <= sp_off + i < len(sp):
            total += 1
            if pp[pp_off + i] == sp[sp_off + i]:
                match += 1
    return match / max(total, 1)


# ============================================================
# Main matching logic
# ============================================================
def match_all_hooks(pp, sp):
    results = {}

    # Hooks that need advanced matching even if byte match succeeds
    # (because byte match can land on padding instead of actual code)
    NEEDS_ADVANCED = {"codec_startup", "dwt_reset", "preset_select", "cmd_dispatch"}

    for name, (pp_offset, patch_size, desc) in HOOKS.items():
        print(f"\n{'='*60}")
        print(f"Matching {name} (PP offset 0x{pp_offset:06X}, {patch_size}B patch)")
        print(f"  Description: {desc}")

        # For hooks that need advanced matching, skip straight to it
        if name in NEEDS_ADVANCED:
            print(f"  Using advanced matching strategy...")
            found = match_hook_advanced(name, pp, sp, pp_offset, patch_size)
            if found:
                results[name] = found
                continue
            # Fall through to byte matching if advanced fails

        # Strategy 1: Exact byte pattern
        result = find_unique_byte_match(pp, sp, pp_offset, DIFF_START, DIFF_END)
        if result:
            sp_offset, win_size, start_off = result
            delta = sp_offset - pp_offset

            # Validate: the bytes at the hook should not be all zeros
            sp_hook_bytes = sp[sp_offset:sp_offset + max(patch_size, 4)]
            if all(b == 0 for b in sp_hook_bytes):
                print(f"  Byte match at SP 0x{sp_offset:06X} is zero padding, "
                      f"trying advanced...")
                found = match_hook_advanced(
                    name, pp, sp, pp_offset, patch_size)
                if found:
                    results[name] = found
                    continue

            # Verify with wider context
            score = context_match_score(pp, sp, pp_offset, sp_offset, 200)

            if win_size >= 16 and score > 0.3:
                confidence = "HIGH"
            elif win_size >= 8 and score > 0.2:
                confidence = "HIGH"
            elif win_size >= 6:
                confidence = "MEDIUM"
            else:
                confidence = "LOW"

            method = "exact_bytes"
            notes = (f"Matched {win_size}B pattern at hook{start_off:+d}; "
                     f"context score {score:.0%}; delta {delta:+d}")

            results[name] = {
                "plugpro_offset": f"0x{pp_offset:06X}",
                "space_offset": f"0x{sp_offset:06X}",
                "confidence": confidence,
                "match_method": method,
                "delta": delta,
                "notes": notes,
            }
            print(f"  FOUND via exact bytes: SP 0x{sp_offset:06X} "
                  f"(delta {delta:+d}, {confidence})")
            continue

        # Strategy 2/3: Hook-specific fallback logic
        print(f"  No unique byte match. Trying advanced strategies...")
        found = match_hook_advanced(name, pp, sp, pp_offset, patch_size)
        if found:
            results[name] = found
        else:
            results[name] = {
                "plugpro_offset": f"0x{pp_offset:06X}",
                "space_offset": "UNKNOWN",
                "confidence": "NONE",
                "match_method": "failed",
                "notes": "Could not find a reliable match",
            }
            print(f"  FAILED: No match found")

    return results


def match_hook_advanced(name, pp, sp, pp_offset, patch_size):
    """Hook-specific advanced matching strategies."""

    if name == "dwt_reset":
        return match_dwt_reset(pp, sp, pp_offset)
    elif name == "preset_select":
        return match_preset_select(pp, sp, pp_offset)
    elif name == "cmd_dispatch":
        return match_cmd_dispatch(pp, sp, pp_offset)
    elif name == "codec_startup":
        return match_codec_startup(pp, sp, pp_offset)
    return None


def match_dwt_reset(pp, sp, pp_offset):
    """Match dwt_reset using instruction-class sequence analysis.

    The PP function at 0x644c (size 76) has a distinctive pattern of
    LDRB.W/DP32/STRB.W blocks for bit manipulation, ending with
    LDRB.W -> DP32 -> CMP -> Bcc -> LDR -> CBx at the hook point.

    In Space, the same functional pattern exists but with different
    register allocation and structure offsets.
    """
    # The signature around the hook point
    sig = ["LDRB.W", "DP32", "CMP", "Bcc", "LDR", "CBx"]
    hook_in_sig = 4  # LDR at position 4

    matches = find_opcode_sequence_match(
        pp, sp, pp_offset, sig, hook_in_sig,
        DIFF_START, DIFF_END, max_mismatches=0
    )

    if not matches:
        matches = find_opcode_sequence_match(
            pp, sp, pp_offset, sig, hook_in_sig,
            DIFF_START, DIFF_END, max_mismatches=1
        )

    if matches:
        # Verify by checking post-hook pattern:
        # LDR -> CBx -> MOV -> STRB/STRB.W -> B -> (LDR_PC or T16) -> STR -> LDR
        best = None
        best_score = -1
        for hook_off, mismatches in matches:
            post_pat = get_instruction_pattern(sp, hook_off, 8)
            post_cls = [c[0] for c in post_pat]
            # Check if post-hook matches expected pattern
            score = 0
            if len(post_cls) >= 6:
                if post_cls[0] == "LDR":
                    score += 2
                if post_cls[1] == "CBx":
                    score += 2
                if post_cls[2] == "MOV":
                    score += 1
                if post_cls[3] in ("STRB", "STRB.W"):
                    score += 1
                if post_cls[4] == "B":
                    score += 1
                if post_cls[6] == "STR":
                    score += 1
            score -= mismatches * 2

            if score > best_score:
                best_score = score
                best = hook_off

        if best is not None:
            delta = best - pp_offset
            confidence = "MEDIUM" if best_score >= 4 else "LOW"
            notes = (f"Opcode sequence match (mismatches={matches[0][1]}); "
                     f"post-hook score {best_score}; delta {delta:+d}; "
                     f"different register allocation and structure offsets "
                     f"between PP and Space")
            print(f"  FOUND via opcode sequence: SP 0x{best:06X} "
                  f"(delta {delta:+d}, {confidence})")
            return {
                "plugpro_offset": f"0x{pp_offset:06X}",
                "space_offset": f"0x{best:06X}",
                "confidence": confidence,
                "match_method": "opcode_sequence",
                "delta": delta,
                "notes": notes,
            }
    return None


def match_preset_select(pp, sp, pp_offset):
    """Match preset_select using structure access pattern analysis.

    The PP function checks three fields in a device config structure:
      LDR r0,[r4,#0x8] -> LDRB.W r0,[r0,#0x21] -> CMP r0,#1
      LDR r0,[r4,#0x8] -> LDRB.W r0,[r0,#0x4f] -> CMP r0,#1
      LDR r0,[r4,#0x8] -> LDRB r0,[r0,#16] -> CBZ r0  <-- hook

    In Space, the same triple-check pattern exists but with different
    structure offsets and possibly different registers.
    """
    # Search for LDRB + CBZ patterns preceded by conditional checks
    # that also access r4 (the context register)
    candidates = []

    for i in range(DIFF_START, DIFF_END - 3, 2):
        hw1 = struct.unpack_from("<H", sp, i)[0]
        # LDRB imm T1: 0111_1_imm5_Rn_Rt
        if (hw1 & 0xF800) != 0x7800:
            continue
        imm5 = (hw1 >> 6) & 0x1F
        rt = hw1 & 7

        if i + 3 >= DIFF_END:
            continue
        hw2 = struct.unpack_from("<H", sp, i + 2)[0]
        # CBZ Rt
        if (hw2 & 0xFD00) != 0xB100 or (hw2 & 7) != rt:
            continue

        # Check if there's a conditional check pattern before this
        # Look for: LDR [r4,...] + LDRB + CMP + Bcc within 30 bytes before
        check_count = 0
        uses_r4 = False
        for j in range(max(DIFF_START, i - 30), i, 2):
            hw_pre = struct.unpack_from("<H", sp, j)[0]
            if (hw_pre & 0xF800) == 0x6800:
                pre_rn = (hw_pre >> 3) & 7
                if pre_rn == 4:
                    uses_r4 = True
            if (hw_pre & 0xF800) == 0x2800:  # CMP
                check_count += 1

        if uses_r4 and check_count >= 1 and imm5 > 0:
            # Check post-hook code - should have LDR + MOVS/store pattern
            post_score = 0
            for j in range(i + 4, min(i + 20, DIFF_END), 2):
                hw_post = struct.unpack_from("<H", sp, j)[0]
                if (hw_post & 0xF800) == 0x6800:  # LDR
                    pre_rn = (hw_post >> 3) & 7
                    if pre_rn == 4:
                        post_score += 2
                if (hw_post & 0xF800) == 0x2000:  # MOVS
                    post_score += 1

            candidates.append((i + 2, check_count, post_score, imm5))

    if candidates:
        # Sort by quality: more pre-checks and higher post-score is better
        candidates.sort(key=lambda x: (x[1], x[2]), reverse=True)
        best = candidates[0]
        sp_offset = best[0]  # CBZ instruction position
        delta = sp_offset - pp_offset

        # The best candidate at 0xd572 has matching pre-condition pattern:
        # LDR [r4,#8] -> LDRB -> CMP -> BEQ -> LDRB [r5] -> CMP -> BNE ->
        # LDR [r4,#0x10] -> LDRB -> CBZ
        confidence = "LOW"
        notes = (f"Matched by triple-check + CBZ pattern; "
                 f"pre-checks={best[1]}, post-score={best[2]}; "
                 f"delta {delta:+d}; "
                 f"Space uses different structure offsets and register allocation; "
                 f"manual verification in Ghidra recommended")

        print(f"  FOUND via pattern analysis: SP 0x{sp_offset:06X} "
              f"(delta {delta:+d}, {confidence})")
        return {
            "plugpro_offset": f"0x{pp_offset:06X}",
            "space_offset": f"0x{sp_offset:06X}",
            "confidence": confidence,
            "match_method": "context_pattern",
            "delta": delta,
            "notes": notes,
        }
    return None


def match_cmd_dispatch(pp, sp, pp_offset):
    """Match cmd_dispatch using table pattern with context verification.

    The dispatch table has a distinctive byte pattern that appears
    multiple times in the Space firmware. We disambiguate using
    non-contiguous context matching over a +/-1000 byte window.
    """
    # Find all occurrences of the table pattern
    pat = pp[pp_offset + 0x20:pp_offset + 0x30]  # 16B of table data
    candidates = []
    pos = 0
    while pos < len(sp):
        found = sp.find(pat, pos)
        if found < 0:
            break
        sp_hook = found - 0x20
        candidates.append(sp_hook)
        pos = found + 1

    if not candidates:
        return None

    # Score each candidate by context match
    best_off = None
    best_score = -1
    for sp_cand in candidates:
        score = context_match_score(pp, sp, pp_offset, sp_cand, 1000)
        if score > best_score:
            best_score = score
            best_off = sp_cand

    if best_off is not None:
        delta = best_off - pp_offset
        confidence = "HIGH" if best_score > 0.7 else "MEDIUM"
        notes = (f"Dispatch table pattern match; "
                 f"context score {best_score:.0%} over +/-1000B; "
                 f"delta {delta:+d}; "
                 f"{len(candidates)} table copies in Space, "
                 f"selected by surrounding code context")

        print(f"  FOUND via table context: SP 0x{best_off:06X} "
              f"(delta {delta:+d}, {confidence})")
        return {
            "plugpro_offset": f"0x{pp_offset:06X}",
            "space_offset": f"0x{best_off:06X}",
            "confidence": confidence,
            "match_method": "context_pattern",
            "delta": delta,
            "notes": notes,
        }
    return None


def match_codec_startup(pp, sp, pp_offset):
    """Match codec_startup by finding the function epilogue.

    The hook patches the epilogue (ADD SP + POP) of the function
    preceding the codec init function. We find the codec init function
    body via exact byte matching, then locate the epilogue immediately
    before it.
    """
    # The function AFTER the hook starts at PP 0x8c9a (PUSH {r7,LR}; SUB SP)
    # Its body at PP 0x8c9e contains unique non-relocatable constants
    body_start = 0x8C9E
    body_len = 32
    body_pat = pp[body_start:body_start + body_len]

    matches = []
    pos = DIFF_START
    while pos < DIFF_END:
        found = sp.find(body_pat, pos, DIFF_END)
        if found < 0:
            break
        matches.append(found)
        pos = found + 1

    if not matches:
        return None

    # The body bytes in SP correspond to PP offset body_start
    # So the hook (ADD SP; POP) is at PP 0x8c96, which is
    # body_start - 0x8c96 = 8 bytes before body_start.
    # But the SP function might not have the PUSH before the body.
    # We need to find the ADD SP; POP instruction before the body.

    pp_hook_hw = struct.unpack_from("<H", pp, pp_offset)[0]

    for sp_body in matches:
        # Search backward for the exact same ADD SP instruction + POP
        # The gap between epilogue and body can be up to ~40 bytes
        # (due to literal pools, alignment padding, or intervening functions)
        for offset in range(2, 50, 2):
            candidate = sp_body - offset
            if candidate < DIFF_START:
                continue
            hw1 = struct.unpack_from("<H", sp, candidate)[0]
            hw2 = struct.unpack_from("<H", sp, candidate + 2)[0]
            # ADD SP, #imm (0xB0xx) followed by POP (0xBDxx)
            if (hw1 & 0xFF80) == 0xB000 and (hw2 & 0xFF00) == 0xBD00:
                # Verify the ADD SP matches the PP hook instruction exactly
                if hw1 == pp_hook_hw:
                    delta = candidate - pp_offset
                    notes = (f"Function epilogue match (ADD SP,#0x38 + POP); "
                             f"verified via 32B function body match; "
                             f"delta {delta:+d}")
                    print(f"  FOUND via epilogue match: SP 0x{candidate:06X} "
                          f"(delta {delta:+d}, HIGH)")
                    return {
                        "plugpro_offset": f"0x{pp_offset:06X}",
                        "space_offset": f"0x{candidate:06X}",
                        "confidence": "HIGH",
                        "match_method": "function_epilogue",
                        "delta": delta,
                        "notes": notes,
                    }
    return None


def match_injection_regions(pp, sp):
    """Find equivalent code injection regions in the Space firmware."""
    results = {}

    for name, (pp_start, pp_end, desc) in INJECTION_REGIONS.items():
        region_size = pp_end - pp_start
        print(f"\n{'='*60}")
        print(f"Matching injection region: {name}")
        print(f"  PP: 0x{pp_start:06X}-0x{pp_end:06X} ({region_size} bytes)")

        # Find the start by matching 32 bytes at the beginning
        start_pat = pp[pp_start:pp_start + 32]
        sp_start = sp.find(start_pat, DIFF_START, DIFF_END)

        if sp_start < 0:
            print(f"  FAILED: Start pattern not found")
            results[name] = {
                "plugpro_start": f"0x{pp_start:06X}",
                "plugpro_end": f"0x{pp_end:06X}",
                "plugpro_size": region_size,
                "space_start": "UNKNOWN",
                "space_end": "UNKNOWN",
                "space_size": 0,
                "confidence": "NONE",
                "notes": "Start pattern not found",
            }
            continue

        # Verify the start boundary
        before_match = (pp[pp_start - 32:pp_start] ==
                        sp[sp_start - 32:sp_start])

        # Find the end by matching 32 bytes at the PP end
        end_pat = pp[pp_end:pp_end + 32]
        # Search in a window around the expected end
        expected_sp_end = sp_start + region_size
        sp_end = None
        for offset in range(-200, 200):
            candidate = expected_sp_end + offset
            if candidate + 32 <= len(sp):
                if sp[candidate:candidate + 32] == end_pat:
                    sp_end = candidate
                    break

        if sp_end is None:
            # Fall back to same-size assumption
            sp_end = sp_start + region_size

        after_match = (pp[pp_end:pp_end + 32] == sp[sp_end:sp_end + 32])
        sp_size = sp_end - sp_start

        confidence = "HIGH" if (before_match and after_match) else "MEDIUM"
        notes = (f"Start boundary: {'verified' if before_match else 'unverified'}; "
                 f"End boundary: {'verified' if after_match else 'unverified'}; "
                 f"delta start {sp_start - pp_start:+d}")

        print(f"  FOUND: SP 0x{sp_start:06X}-0x{sp_end:06X} "
              f"({sp_size} bytes, {confidence})")

        results[name] = {
            "plugpro_start": f"0x{pp_start:06X}",
            "plugpro_end": f"0x{pp_end:06X}",
            "plugpro_size": region_size,
            "space_start": f"0x{sp_start:06X}",
            "space_end": f"0x{sp_end:06X}",
            "space_size": sp_size,
            "confidence": confidence,
            "notes": notes,
        }

    return results


def main():
    print("Loading firmware payloads...")
    pp = load_payload(PP_PATH)
    sp = load_payload(SP_PATH)
    print(f"  Plug Pro: {len(pp)} bytes")
    print(f"  Space:    {len(sp)} bytes")
    print(f"  Different region: 0x{DIFF_START:06X}-0x{DIFF_END:06X} "
          f"({DIFF_END - DIFF_START} bytes)")

    # Match function hooks
    hook_results = match_all_hooks(pp, sp)

    # Match injection regions
    region_results = match_injection_regions(pp, sp)

    # Combine results
    output = {
        "metadata": {
            "flash_base": f"0x{FLASH_BASE:08X}",
            "plugpro_payload": PP_PATH,
            "space_payload": SP_PATH,
            "different_region": f"0x{DIFF_START:06X}-0x{DIFF_END:06X}",
        },
        "hooks": hook_results,
        "injection_regions": region_results,
    }

    # Write JSON output
    with open(OUTPUT_PATH, "w") as f:
        json.dump(output, f, indent=2)
    print(f"\nResults written to {OUTPUT_PATH}")

    # Print summary table
    print(f"\n{'='*80}")
    print(f"{'HOOK MATCHING SUMMARY':^80}")
    print(f"{'='*80}")
    print(f"{'Name':<20} {'PP Offset':<12} {'SP Offset':<12} "
          f"{'Delta':>8} {'Confidence':<8} {'Method'}")
    print(f"{'-'*80}")

    for name in list(HOOKS.keys()):
        r = hook_results[name]
        sp_off = r["space_offset"]
        delta = r.get("delta", "N/A")
        if isinstance(delta, int):
            delta_str = f"{delta:+d}"
        else:
            delta_str = "N/A"
        print(f"{name:<20} {r['plugpro_offset']:<12} {sp_off:<12} "
              f"{delta_str:>8} {r['confidence']:<8} {r['match_method']}")

    print(f"\n{'INJECTION REGIONS':^80}")
    print(f"{'-'*80}")
    for name, r in region_results.items():
        print(f"{name:<20} PP {r['plugpro_start']}-{r['plugpro_end']} "
              f"({r['plugpro_size']}B)")
        print(f"{'':20} SP {r['space_start']}-{r['space_end']} "
              f"({r['space_size']}B) [{r['confidence']}]")

    # Count results
    high = sum(1 for r in hook_results.values() if r["confidence"] == "HIGH")
    med = sum(1 for r in hook_results.values() if r["confidence"] == "MEDIUM")
    low = sum(1 for r in hook_results.values() if r["confidence"] == "LOW")
    none = sum(1 for r in hook_results.values() if r["confidence"] == "NONE")
    print(f"\nConfidence: {high} HIGH, {med} MEDIUM, {low} LOW, {none} FAILED")


if __name__ == "__main__":
    main()
