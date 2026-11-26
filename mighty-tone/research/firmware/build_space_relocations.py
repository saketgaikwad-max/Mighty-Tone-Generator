#!/usr/bin/env python3
"""Build Space relocations.json by matching all V3.0.5 PP addresses to Space equivalents.

Categories:
  1. Already-resolved hooks (11) — from space-hooks-pure.json
  2. Injection region cross-refs (16) — computed via relative offset
  3. Flash code entries (101) — masked byte matching
  4. RAM variable entries (39) — literal pool cross-reference analysis
"""
import struct, json, sys, time
from pathlib import Path
from collections import defaultdict

RESEARCH = Path(__file__).parent

# Injection region boundaries (V3.0.5 PP pure-firmware offsets)
PP_INJECT_RETIRED = (0x1c0e8, 0x1c270)
PP_INJECT_NAM     = (0x1c45c, 0x1d830)
SP_INJECT_RETIRED = (0x1e8fc, 0x1ea84)
SP_INJECT_NAM     = (0x1f35c, 0x20730)

SEARCH_LIMIT = 0x40000  # different region extends to ~0x2BC44, pad generously


def read_u16(data, off):
    return struct.unpack_from('<H', data, off)[0]

def read_u32(data, off):
    return struct.unpack_from('<I', data, off)[0]


def mask_bl(data):
    """Mask relative branch targets in Thumb-2 BL/B.W and LDR PC-relative."""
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


def search_masked(pp, sp, pp_off, window_sizes=[32, 24, 16, 12, 8, 6]):
    """Search for masked byte pattern from PP in SP. Returns (sp_off, window_size, method)."""
    for ws in window_sizes:
        if pp_off + ws > len(pp):
            continue
        pp_chunk = pp[pp_off:pp_off + ws]
        pp_masked = mask_bl(pp_chunk)

        matches = []
        limit = min(len(sp) - ws, SEARCH_LIMIT)
        for pos in range(0, limit):
            sp_chunk = sp[pos:pos + ws]
            sp_masked = mask_bl(sp_chunk)
            if sp_masked == pp_masked:
                matches.append(pos)

        if len(matches) == 1:
            return matches[0], ws, "unique"
        elif len(matches) > 1 and len(matches) <= 5:
            best = min(matches, key=lambda x: abs(x - pp_off))
            return best, ws, f"best_of_{len(matches)}"

    return None, 0, "none"


def search_context(pp, sp, pp_off, context=12):
    """Search for non-relocatable instruction sequences around the offset."""
    patterns = []
    for delta in range(-context, context + 4, 2):
        off = pp_off + delta
        if off < 0 or off + 2 > len(pp):
            continue
        hw = read_u16(pp, off)
        if (hw & 0xF800) == 0xF000 or (hw & 0xF800) == 0x4800:
            continue
        patterns.append((delta, hw))

    for plen in range(min(8, len(patterns)), 2, -1):
        for si in range(len(patterns) - plen + 1):
            sub = patterns[si:si + plen]
            matches = []
            limit = min(len(sp) - 32, SEARCH_LIMIT)
            for base in range(0, limit):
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


def find_literal_pool_refs(firmware, ram_addr):
    """Find all locations in firmware where a 4-byte LE value matches ram_addr.
    These are literal pool entries. Returns list of firmware offsets."""
    needle = struct.pack('<I', ram_addr)
    refs = []
    for i in range(0, min(len(firmware) - 4, SEARCH_LIMIT), 4):  # literal pools are word-aligned
        if firmware[i:i+4] == needle:
            refs.append(i)
    return refs


def find_code_referencing_pool(firmware, pool_off):
    """Find LDR Rn, [PC, #imm] instructions that reference a given literal pool offset.
    Returns list of (code_off, register) tuples."""
    refs = []
    # LDR Rn, [PC, #imm8*4] = 0x4800 | (Rn<<8) | imm8
    # PC-relative: effective = (code_off & ~3) + 4 + imm8*4
    for code_off in range(max(0, pool_off - 1024), min(pool_off + 4, SEARCH_LIMIT), 2):
        if code_off + 2 > len(firmware):
            break
        hw = read_u16(firmware, code_off)
        if (hw & 0xF800) != 0x4800:
            continue
        imm8 = hw & 0xFF
        reg = (hw >> 8) & 7
        effective = ((code_off) & ~3) + 4 + imm8 * 4
        if effective == pool_off:
            refs.append((code_off, reg))
    return refs


def match_ram_entry(pp, sp, pp_ram_addr):
    """Match a RAM variable address from PP to Space.
    Strategy: find literal pool ref in PP, match surrounding code to Space,
    then read Space's literal pool at the corresponding position."""
    pp_pool_refs = find_literal_pool_refs(pp, pp_ram_addr)
    if not pp_pool_refs:
        return None, "no_pool_ref"

    for pp_pool_off in pp_pool_refs:
        code_refs = find_code_referencing_pool(pp, pp_pool_off)
        if not code_refs:
            continue

        for code_off, reg in code_refs:
            # Try to match the code around this LDR instruction in Space
            # Use instructions AROUND the LDR (not the LDR itself, since its imm differs)
            for ctx_start in range(-8, -2, 2):
                ctx_end = ctx_start + 12
                pp_start = code_off + ctx_start
                pp_end = code_off + ctx_end
                if pp_start < 0 or pp_end > len(pp):
                    continue

                pp_chunk = pp[pp_start:pp_end]
                pp_masked = mask_bl(pp_chunk)

                limit = min(len(sp) - (ctx_end - ctx_start), SEARCH_LIMIT)
                matches = []
                for pos in range(0, limit):
                    sp_chunk = sp[pos:pos + (ctx_end - ctx_start)]
                    sp_masked = mask_bl(sp_chunk)
                    if sp_masked == pp_masked:
                        matches.append(pos)

                if len(matches) == 1:
                    sp_code_off = matches[0] - ctx_start
                    # Now find what LDR at sp_code_off points to
                    if sp_code_off + 2 > len(sp):
                        continue
                    sp_hw = read_u16(sp, sp_code_off)
                    if (sp_hw & 0xF800) != 0x4800:
                        # The instruction at the same position might not be LDR
                        # Try scanning nearby for LDR with same register
                        found_ldr = False
                        for delta in range(-4, 6, 2):
                            check = sp_code_off + delta
                            if check < 0 or check + 2 > len(sp):
                                continue
                            hw2 = read_u16(sp, check)
                            if (hw2 & 0xF800) == 0x4800 and ((hw2 >> 8) & 7) == reg:
                                sp_imm = hw2 & 0xFF
                                sp_pool = ((check) & ~3) + 4 + sp_imm * 4
                                if sp_pool + 4 <= len(sp):
                                    sp_ram = read_u32(sp, sp_pool)
                                    if (sp_ram & 0xFFF00000) == 0x20000000:
                                        return sp_ram, f"context_ldr_delta{delta}"
                                        found_ldr = True
                                        break
                        if found_ldr:
                            break
                        continue

                    sp_imm = sp_hw & 0xFF
                    sp_pool = ((sp_code_off) & ~3) + 4 + sp_imm * 4
                    if sp_pool + 4 <= len(sp):
                        sp_ram = read_u32(sp, sp_pool)
                        if (sp_ram & 0xFFF00000) == 0x20000000:
                            return sp_ram, "pool_match"

                elif len(matches) > 1 and len(matches) <= 5:
                    # Try all matches, collect RAM candidates
                    candidates = []
                    for m in matches:
                        sp_code_off = m - ctx_start
                        if sp_code_off + 2 > len(sp):
                            continue
                        sp_hw = read_u16(sp, sp_code_off)
                        if (sp_hw & 0xF800) != 0x4800:
                            continue
                        sp_imm = sp_hw & 0xFF
                        sp_pool = ((sp_code_off) & ~3) + 4 + sp_imm * 4
                        if sp_pool + 4 <= len(sp):
                            sp_ram = read_u32(sp, sp_pool)
                            if (sp_ram & 0xFFF00000) == 0x20000000:
                                candidates.append(sp_ram)
                    if len(set(candidates)) == 1:
                        return candidates[0], f"pool_consensus_{len(matches)}"

    return None, "unresolved"


def handle_odd_offset(pp, sp, pp_off, results):
    """For offsets like 0x55b5 (= 0x55b4 + 1), derive from the base match."""
    base = pp_off - 1
    base_hex = f"0x{base:x}"
    for v305, info in results.items():
        if v305 == base_hex and info.get("sp_offset"):
            sp_base = int(info["sp_offset"], 16)
            return sp_base + 1, "derived_from_base+1"
    return None, "base_not_found"


def main():
    pp = open(RESEARCH / "plugpro-firmware-pure.bin", "rb").read()
    sp = open(RESEARCH / "space-firmware-pure.bin", "rb").read()

    with open("/Users/saket.gaikwad/Guitar/.research/mighty-nam/firmware/ports/v3/relocations.json") as f:
        mn_reloc = json.load(f)

    with open(RESEARCH / "space-hooks-pure.json") as f:
        hooks = json.load(f)

    # Build resolved hooks map: V3.0.5 PP offset -> Space offset
    hook_map = {}
    for name, info in hooks.items():
        if name.startswith("_inject_"):
            continue
        pp_off = int(info["pp_offset"], 16)
        sp_off = info["sp_offset"]
        if sp_off != "UNRESOLVED":
            hook_map[pp_off] = int(sp_off, 16)

    # Results: key = V3.0.5 PP hex, value = Space hex
    results = {}
    stats = defaultdict(int)

    # Identify +1 offset pairs for deferred resolution
    v305_values = sorted(set(int(v, 16) for v in mn_reloc.values()))
    plus_one_bases = set()
    for val in v305_values:
        if (val - 1) in v305_values:
            plus_one_bases.add(val)

    print(f"PP firmware: {len(pp)} bytes")
    print(f"SP firmware: {len(sp)} bytes")
    print(f"Relocation entries: {len(mn_reloc)}")
    print(f"Already resolved hooks: {len(hook_map)}")
    print()

    # Process all entries
    deferred_odd = []  # (v156_hex, v305_hex, v305_int) for +1 offsets
    sorted_entries = sorted(mn_reloc.items(), key=lambda x: int(x[1], 16))
    total_entries = len(sorted_entries)
    t_start = time.time()
    completed = 0

    for idx, (v156_hex, v305_hex) in enumerate(sorted_entries):
        v305 = int(v305_hex, 16)

        # Category 1: Already resolved hook
        if v305 in hook_map:
            sp_off = hook_map[v305]
            results[v305_hex] = {"sp_offset": f"0x{sp_off:x}", "confidence": "VERIFIED", "method": "hook_match"}
            stats["hook"] += 1
            print(f"  HOOK     {v305_hex:>10s} -> 0x{sp_off:x}")
            continue

        # Category 2: Injection region (retired_audio)
        if PP_INJECT_RETIRED[0] <= v305 <= PP_INJECT_RETIRED[1]:
            rel = v305 - PP_INJECT_RETIRED[0]
            sp_off = SP_INJECT_RETIRED[0] + rel
            results[v305_hex] = {"sp_offset": f"0x{sp_off:x}", "confidence": "HIGH", "method": "inject_retired_offset"}
            stats["inject"] += 1
            print(f"  INJECT_R {v305_hex:>10s} -> 0x{sp_off:x} (rel +0x{rel:x})")
            continue

        # Category 2: Injection region (nam_engine)
        if PP_INJECT_NAM[0] <= v305 <= PP_INJECT_NAM[1]:
            rel = v305 - PP_INJECT_NAM[0]
            sp_off = SP_INJECT_NAM[0] + rel
            results[v305_hex] = {"sp_offset": f"0x{sp_off:x}", "confidence": "HIGH", "method": "inject_nam_offset"}
            stats["inject"] += 1
            print(f"  INJECT_N {v305_hex:>10s} -> 0x{sp_off:x} (rel +0x{rel:x})")
            continue

        # Category 4: RAM
        if v305 >= 0x20000000:
            sp_ram, method = match_ram_entry(pp, sp, v305)
            if sp_ram is not None:
                results[v305_hex] = {"sp_offset": f"0x{sp_ram:x}", "confidence": "HIGH", "method": f"ram_{method}"}
                stats["ram_ok"] += 1
                print(f"  RAM      {v305_hex:>10s} -> 0x{sp_ram:x} ({method})")
            else:
                results[v305_hex] = {"sp_offset": "UNRESOLVED", "confidence": "NONE", "method": f"ram_{method}"}
                stats["ram_fail"] += 1
                print(f"  RAM_FAIL {v305_hex:>10s} -> UNRESOLVED ({method})")
            continue

        # Category 3: Flash — check for +1 offset (defer)
        if v305 & 1 and (v305 - 1) in set(int(v, 16) for v in mn_reloc.values()):
            deferred_odd.append((v156_hex, v305_hex, v305))
            print(f"  DEFER+1  {v305_hex:>10s} (will derive from 0x{v305-1:x})")
            continue

        # Category 3: Flash — masked byte matching
        sp_off, ws, method = search_masked(pp, sp, v305)
        if sp_off is not None:
            if method == "unique" and ws >= 12:
                conf = "VERIFIED"
            elif method == "unique" and ws >= 6:
                conf = "HIGH"
            elif ws >= 12:
                conf = "HIGH"
            else:
                conf = "MEDIUM"
            results[v305_hex] = {"sp_offset": f"0x{sp_off:x}", "confidence": conf, "method": f"masked_{ws}B_{method}"}
            stats["flash_masked"] += 1
            print(f"  FLASH    {v305_hex:>10s} -> 0x{sp_off:x} ({ws}B {method}) [{conf}]")
        else:
            # Fallback: context pattern
            sp_off2, plen, method2 = search_context(pp, sp, v305)
            if sp_off2 is not None:
                conf = "MEDIUM" if "best" in method2 else "HIGH"
                results[v305_hex] = {"sp_offset": f"0x{sp_off2:x}", "confidence": conf, "method": f"ctx_{plen}_{method2}"}
                stats["flash_ctx"] += 1
                print(f"  FLASH_C  {v305_hex:>10s} -> 0x{sp_off2:x} ({plen} instr {method2}) [{conf}]")
            else:
                results[v305_hex] = {"sp_offset": "UNRESOLVED", "confidence": "NONE", "method": "none"}
                stats["flash_fail"] += 1
                print(f"  FAIL     {v305_hex:>10s} -> UNRESOLVED")

        # Progress bar
        completed += 1
        elapsed = time.time() - t_start
        pct = completed / total_entries
        if completed > 2 and elapsed > 0:
            eta = elapsed / pct - elapsed
            eta_str = f"{eta:.0f}s"
        else:
            eta_str = "..."
        bar_len = 30
        filled = int(bar_len * pct)
        bar = '█' * filled + '░' * (bar_len - filled)
        sys.stdout.write(f"\r  [{bar}] {completed}/{total_entries} ({pct*100:.0f}%) ETA:{eta_str}   ")
        sys.stdout.flush()

    print()  # newline after progress bar

    # Resolve deferred +1 offsets
    for v156_hex, v305_hex, v305 in deferred_odd:
        base_hex = f"0x{v305 - 1:x}"
        if base_hex in results and results[base_hex]["sp_offset"] != "UNRESOLVED":
            sp_base = int(results[base_hex]["sp_offset"], 16)
            sp_off = sp_base + 1
            results[v305_hex] = {"sp_offset": f"0x{sp_off:x}", "confidence": results[base_hex]["confidence"], "method": "derived_base+1"}
            stats["derived"] += 1
            print(f"  DERIVE+1 {v305_hex:>10s} -> 0x{sp_off:x}")
        else:
            # Try direct matching as fallback
            sp_off, ws, method = search_masked(pp, sp, v305)
            if sp_off is not None:
                results[v305_hex] = {"sp_offset": f"0x{sp_off:x}", "confidence": "MEDIUM", "method": f"odd_masked_{ws}B"}
                stats["flash_masked"] += 1
                print(f"  ODD_MASK {v305_hex:>10s} -> 0x{sp_off:x}")
            else:
                results[v305_hex] = {"sp_offset": "UNRESOLVED", "confidence": "NONE", "method": "none"}
                stats["flash_fail"] += 1
                print(f"  ODD_FAIL {v305_hex:>10s} -> UNRESOLVED")

    # Summary
    total = len(mn_reloc)
    resolved = sum(1 for v in results.values() if v["sp_offset"] != "UNRESOLVED")
    unresolved = total - resolved

    print(f"\n{'='*60}")
    print(f"SUMMARY")
    print(f"{'='*60}")
    print(f"Total entries:    {total}")
    print(f"Resolved:         {resolved} ({100*resolved/total:.1f}%)")
    print(f"Unresolved:       {unresolved}")
    print()
    for k, v in sorted(stats.items()):
        print(f"  {k:20s}: {v}")

    if unresolved > 0:
        print(f"\nUNRESOLVED ENTRIES:")
        for k, v in sorted(results.items(), key=lambda x: int(x[0], 16)):
            if v["sp_offset"] == "UNRESOLVED":
                print(f"  {k} ({v['method']})")

    # Build final relocations.json: V3.0.5 PP -> Space
    final = {}
    for v305_hex, info in sorted(results.items(), key=lambda x: int(x[0], 16)):
        if info["sp_offset"] != "UNRESOLVED":
            final[v305_hex] = info["sp_offset"]

    outpath = RESEARCH / "space-relocations.json"
    with open(outpath, "w") as f:
        json.dump(final, f, indent=2)
    print(f"\nWrote {len(final)} entries to {outpath}")

    # Also write detailed report
    report_path = RESEARCH / "space-relocations-detail.json"
    with open(report_path, "w") as f:
        json.dump({"stats": dict(stats), "total": total, "resolved": resolved,
                    "entries": results}, f, indent=2)
    print(f"Wrote detailed report to {report_path}")

    return unresolved


if __name__ == "__main__":
    sys.exit(main())
