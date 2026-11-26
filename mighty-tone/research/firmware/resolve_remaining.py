#!/usr/bin/env python3
"""Resolve the remaining unmatched relocations using stronger strategies:
  - Flash: wider search range, smaller windows, MOVW/MOVT-aware matching
  - RAM: MOVW/MOVT pattern scan, neighbor offset derivation, full-binary pool scan
"""
import struct, json, sys, time
from pathlib import Path

RESEARCH = Path(__file__).parent

def read_u16(data, off):
    return struct.unpack_from('<H', data, off)[0]

def read_u32(data, off):
    return struct.unpack_from('<I', data, off)[0]

def mask_bl(data):
    m = bytearray(data)
    i = 0
    while i < len(m) - 3:
        hw = (m[i+1] << 8) | m[i]
        if (hw & 0xF800) == 0xF000:
            hw2 = (m[i+3] << 8) | m[i+2]
            if (hw2 & 0xD000) == 0xD000 or (hw2 & 0xD000) == 0x9000:
                m[i] = 0; m[i+1] &= 0xF8; m[i+2] = 0; m[i+3] &= 0xD0
                i += 4; continue
        if (hw & 0xF800) == 0x4800:
            m[i] = 0; i += 2; continue
        i += 2
    return bytes(m)


def decode_movw_movt(data, off):
    """Decode a MOVW/MOVT pair at off. Returns (value, True) or (None, False)."""
    if off + 8 > len(data):
        return None, False
    hw1 = read_u16(data, off)
    hw2 = read_u16(data, off + 2)
    # MOVW: 11110 i 10 0100 imm4 | 0 imm3 Rd imm8
    if (hw1 & 0xFBF0) == 0xF240 and (hw2 & 0x8000) == 0:
        imm4 = hw1 & 0xF
        i = (hw1 >> 10) & 1
        imm3 = (hw2 >> 12) & 7
        imm8 = hw2 & 0xFF
        rd = (hw2 >> 8) & 0xF
        lo = (imm4 << 12) | (i << 11) | (imm3 << 8) | imm8
        # Check for MOVT following
        hw3 = read_u16(data, off + 4)
        hw4 = read_u16(data, off + 6)
        if (hw3 & 0xFBF0) == 0xF2C0 and (hw4 & 0x8000) == 0:
            rd2 = (hw4 >> 8) & 0xF
            if rd2 == rd:
                imm4_t = hw3 & 0xF
                i_t = (hw3 >> 10) & 1
                imm3_t = (hw4 >> 12) & 7
                imm8_t = hw4 & 0xFF
                hi = (imm4_t << 12) | (i_t << 11) | (imm3_t << 8) | imm8_t
                return (hi << 16) | lo, True
    return None, False


def find_movw_movt_refs(firmware, target_addr, search_limit):
    """Find MOVW/MOVT instruction pairs that load target_addr."""
    refs = []
    for off in range(0, min(len(firmware) - 8, search_limit), 2):
        val, ok = decode_movw_movt(firmware, off)
        if ok and val == target_addr:
            refs.append(off)
    return refs


def find_all_pool_refs(firmware, target_addr, search_limit=None):
    """Find literal pool entries anywhere in firmware (not just first 0x40000)."""
    needle = struct.pack('<I', target_addr)
    limit = search_limit or len(firmware) - 4
    refs = []
    for i in range(0, limit, 4):
        if firmware[i:i+4] == needle:
            refs.append(i)
    return refs


def match_code_context(pp, sp, pp_code_off, search_limit, ctx_sizes=[16, 12, 8, 6]):
    """Match code around pp_code_off in Space using masked bytes."""
    for ctx in ctx_sizes:
        half = ctx // 2
        start = max(0, pp_code_off - half)
        end = min(len(pp), pp_code_off + half)
        chunk = pp[start:end]
        if len(chunk) < 6:
            continue
        masked = mask_bl(chunk)
        matches = []
        for pos in range(0, min(len(sp) - len(chunk), search_limit)):
            if mask_bl(sp[pos:pos + len(chunk)]) == masked:
                matches.append(pos)
        if len(matches) == 1:
            return matches[0] + (pp_code_off - start), "unique"
        elif 1 < len(matches) <= 3:
            best = min(matches, key=lambda x: abs(x - (pp_code_off - start) - pp_code_off))
            return best + (pp_code_off - start), f"best_of_{len(matches)}"
    return None, "none"


def resolve_flash(pp, sp, pp_off, search_limit=0x40000):
    """Try harder strategies for unresolved flash entries."""
    # Strategy 1: Try even smaller windows (4 bytes) with uniqueness
    for ws in [4]:
        if pp_off + ws > len(pp):
            continue
        pp_chunk = pp[pp_off:pp_off + ws]
        matches = []
        for pos in range(0, min(len(sp) - ws, search_limit)):
            if sp[pos:pos + ws] == pp_chunk:
                matches.append(pos)
        if len(matches) == 1:
            return matches[0], f"exact_{ws}B_unique", "HIGH"
        elif 1 < len(matches) <= 3:
            best = min(matches, key=lambda x: abs(x - pp_off))
            return best, f"exact_{ws}B_best{len(matches)}", "MEDIUM"

    # Strategy 2: Wider context with more surrounding code
    for ctx_range in [(-20, 20), (-32, 32)]:
        patterns = []
        for delta in range(ctx_range[0], ctx_range[1], 2):
            off = pp_off + delta
            if off < 0 or off + 2 > len(pp):
                continue
            hw = read_u16(pp, off)
            if (hw & 0xF800) == 0xF000 or (hw & 0xF800) == 0x4800:
                continue
            if hw == 0 or hw == 0xFFFF:
                continue
            patterns.append((delta, hw))

        for plen in range(min(10, len(patterns)), 3, -1):
            for si in range(len(patterns) - plen + 1):
                sub = patterns[si:si + plen]
                matches = []
                for base in range(0, min(len(sp) - 64, search_limit)):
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
                    return matches[0], f"wide_ctx_{plen}instr", "HIGH"
                elif 1 < len(matches) <= 3:
                    best = min(matches, key=lambda x: abs(x - pp_off))
                    return best, f"wide_ctx_{plen}instr_best{len(matches)}", "MEDIUM"

    # Strategy 3: Check if this is a data address (e.g. a constant table) — try raw match
    if pp_off + 16 <= len(pp):
        chunk = pp[pp_off:pp_off + 16]
        if all(b == 0 for b in chunk):
            return None, "zero_region", "NONE"
        matches = []
        for pos in range(0, min(len(sp) - 16, search_limit)):
            if sp[pos:pos + 16] == chunk:
                matches.append(pos)
        if len(matches) == 1:
            return matches[0], "raw_16B", "HIGH"

    return None, "exhausted", "NONE"


def resolve_ram(pp, sp, pp_ram_addr, resolved_ram, search_limit=0x40000):
    """Try harder strategies for unresolved RAM entries."""
    # Strategy 1: MOVW/MOVT pattern
    movw_refs = find_movw_movt_refs(pp, pp_ram_addr, search_limit)
    for pp_movw_off in movw_refs:
        # Match surrounding code (skip the MOVW/MOVT itself — 8 bytes)
        # Use code BEFORE the MOVW
        for before in [8, 12, 16]:
            start = pp_movw_off - before
            if start < 0:
                continue
            chunk = pp[start:pp_movw_off]
            masked = mask_bl(chunk)
            matches = []
            for pos in range(0, min(len(sp) - len(chunk) - 8, search_limit)):
                if mask_bl(sp[pos:pos + len(chunk)]) == masked:
                    matches.append(pos)
            if len(matches) == 1:
                sp_movw_off = matches[0] + before
                val, ok = decode_movw_movt(sp, sp_movw_off)
                if ok and (val & 0xFFF00000) == 0x20000000:
                    return val, f"movw_movt_before{before}"
            elif 1 < len(matches) <= 3:
                candidates = []
                for m in matches:
                    sp_movw_off = m + before
                    val, ok = decode_movw_movt(sp, sp_movw_off)
                    if ok and (val & 0xFFF00000) == 0x20000000:
                        candidates.append(val)
                if len(set(candidates)) == 1:
                    return candidates[0], f"movw_movt_consensus{len(matches)}"

    # Strategy 2: Wider literal pool search (beyond 0x40000)
    pp_pool_refs = find_all_pool_refs(pp, pp_ram_addr, search_limit=0x30000)
    for pp_pool_off in pp_pool_refs:
        # Find LDR instructions referencing this pool entry
        for code_off in range(max(0, pp_pool_off - 1024), min(pp_pool_off + 4, search_limit), 2):
            if code_off + 2 > len(pp):
                break
            hw = read_u16(pp, code_off)
            if (hw & 0xF800) != 0x4800:
                continue
            imm8 = hw & 0xFF
            effective = ((code_off) & ~3) + 4 + imm8 * 4
            if effective != pp_pool_off:
                continue
            reg = (hw >> 8) & 7
            # Try wider context around the LDR
            for ctx in [16, 12, 8]:
                start = max(0, code_off - ctx)
                end = min(len(pp), code_off + ctx)
                chunk = pp[start:end]
                masked = mask_bl(chunk)
                matches = []
                for pos in range(0, min(len(sp) - len(chunk), search_limit)):
                    if mask_bl(sp[pos:pos + len(chunk)]) == masked:
                        matches.append(pos)
                if len(matches) == 1:
                    sp_code_off = matches[0] + (code_off - start)
                    sp_hw = read_u16(sp, sp_code_off)
                    if (sp_hw & 0xF800) == 0x4800:
                        sp_imm = sp_hw & 0xFF
                        sp_pool = ((sp_code_off) & ~3) + 4 + sp_imm * 4
                        if sp_pool + 4 <= len(sp):
                            sp_ram = read_u32(sp, sp_pool)
                            if (sp_ram & 0xFFF00000) == 0x20000000:
                                return sp_ram, f"wide_pool_ctx{ctx}"
                    # Maybe LDR moved — scan nearby
                    for d in range(-4, 6, 2):
                        c = sp_code_off + d
                        if c < 0 or c + 2 > len(sp):
                            continue
                        h2 = read_u16(sp, c)
                        if (h2 & 0xF800) == 0x4800 and ((h2 >> 8) & 7) == reg:
                            si = h2 & 0xFF
                            sp2 = ((c) & ~3) + 4 + si * 4
                            if sp2 + 4 <= len(sp):
                                sr = read_u32(sp, sp2)
                                if (sr & 0xFFF00000) == 0x20000000:
                                    return sr, f"wide_pool_ldr_delta{d}"

    # Strategy 3: Offset derivation from resolved neighbors
    # Find closest resolved RAM address and apply same delta
    if resolved_ram:
        closest = None
        min_dist = float('inf')
        for pp_addr, sp_addr in resolved_ram.items():
            dist = abs(pp_ram_addr - pp_addr)
            if dist < min_dist and dist > 0:
                min_dist = dist
                closest = (pp_addr, sp_addr)
        if closest and min_dist <= 0x100:
            pp_ref, sp_ref = closest
            delta = sp_ref - pp_ref
            candidate = pp_ram_addr + delta
            return candidate, f"neighbor_delta_0x{delta:x}_dist{min_dist}"

    return None, "exhausted"


def main():
    pp = open(RESEARCH / "plugpro-firmware-pure.bin", "rb").read()
    sp = open(RESEARCH / "space-firmware-pure.bin", "rb").read()

    with open(RESEARCH / "space-relocations-detail.json") as f:
        detail = json.load(f)

    with open(RESEARCH / "space-relocations.json") as f:
        current = json.load(f)

    entries = detail["entries"]
    unresolved = [(k, v) for k, v in entries.items() if v["sp_offset"] == "UNRESOLVED"]

    print(f"Attempting to resolve {len(unresolved)} remaining entries...")
    print(f"  Flash: {sum(1 for k,v in unresolved if int(k,16) < 0x20000000)}")
    print(f"  RAM:   {sum(1 for k,v in unresolved if int(k,16) >= 0x20000000)}")
    print()

    # Build resolved RAM map for neighbor derivation
    resolved_ram = {}
    for k, v in entries.items():
        addr = int(k, 16)
        if addr >= 0x20000000 and v["sp_offset"] != "UNRESOLVED":
            resolved_ram[addr] = int(v["sp_offset"], 16)

    newly_resolved = 0
    still_unresolved = []
    t_start = time.time()

    for idx, (v305_hex, info) in enumerate(sorted(unresolved, key=lambda x: int(x[0], 16))):
        v305 = int(v305_hex, 16)
        pct = (idx + 1) / len(unresolved)
        elapsed = time.time() - t_start
        eta = (elapsed / pct - elapsed) if pct > 0.1 else 0

        if v305 >= 0x20000000:
            sp_addr, method = resolve_ram(pp, sp, v305, resolved_ram)
            if sp_addr is not None:
                entries[v305_hex] = {"sp_offset": f"0x{sp_addr:x}", "confidence": "MEDIUM", "method": f"r2_{method}"}
                current[v305_hex] = f"0x{sp_addr:x}"
                resolved_ram[v305] = sp_addr
                newly_resolved += 1
                print(f"  ✓ RAM    {v305_hex} -> 0x{sp_addr:x} ({method})")
            else:
                still_unresolved.append(v305_hex)
                print(f"  ✗ RAM    {v305_hex} -> still unresolved ({method})")
        else:
            sp_off, method, conf = resolve_flash(pp, sp, v305)
            if sp_off is not None:
                entries[v305_hex] = {"sp_offset": f"0x{sp_off:x}", "confidence": conf, "method": f"r2_{method}"}
                current[v305_hex] = f"0x{sp_off:x}"
                newly_resolved += 1
                print(f"  ✓ FLASH  {v305_hex} -> 0x{sp_off:x} ({method}) [{conf}]")
            else:
                still_unresolved.append(v305_hex)
                print(f"  ✗ FLASH  {v305_hex} -> still unresolved ({method})")

        sys.stdout.write(f"\r  [{idx+1}/{len(unresolved)}] ETA:{eta:.0f}s   \n")

    total = detail["total"]
    now_resolved = detail["resolved"] + newly_resolved
    print(f"\n{'='*50}")
    print(f"ROUND 2 RESULTS")
    print(f"{'='*50}")
    print(f"Newly resolved:    {newly_resolved}")
    print(f"Still unresolved:  {len(still_unresolved)}")
    print(f"Total resolved:    {now_resolved}/{total} ({100*now_resolved/total:.1f}%)")

    if still_unresolved:
        print(f"\nREMAINING UNRESOLVED:")
        for k in still_unresolved:
            print(f"  {k}")

    # Save updated files
    detail["resolved"] = now_resolved
    with open(RESEARCH / "space-relocations.json", "w") as f:
        json.dump(current, f, indent=2)
    with open(RESEARCH / "space-relocations-detail.json", "w") as f:
        json.dump(detail, f, indent=2)
    print(f"\nUpdated space-relocations.json ({len(current)} entries)")


if __name__ == "__main__":
    main()
