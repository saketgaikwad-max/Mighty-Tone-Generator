#!/usr/bin/env python3
"""
Resolve the final two unresolved Space hook addresses:
  1. color_cycling (PP: 0x60ec)
  2. button_handler (PP: 0xa05e)

Strategy:
  - button_handler: Find callers of preset_select (SP: 0x73d0) and structurally
    match the surrounding function against the PP button_handler.
  - color_cycling: Locate the LED update function in Space (the last BL target
    in the polling loop), then find the inline preset-color assignment code.

Both firmwares are 14,229,504-byte "pure" images (no USB HID envelope).
Flash base: 0x30040000  (firmware offset 0 = flash 0x30040000).
"""
import json, struct, sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

DIR = Path(__file__).resolve().parent
PP_PATH = DIR / "plugpro-firmware-pure.bin"
SP_PATH = DIR / "space-firmware-pure.bin"
HOOKS_PATH = DIR / "space-hooks-pure.json"

pp = PP_PATH.read_bytes()
sp = SP_PATH.read_bytes()

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
md.detail = True

# ---------------------------------------------------------------------------
# Utility: find all BL / B.W instructions targeting a given address
# ---------------------------------------------------------------------------
def find_branches_to(fw, target, max_addr=0x30000):
    """Return [(kind, caller_addr), ...] for BL and B.W branches to target."""
    results = []
    for addr in range(0, min(len(fw), max_addr), 2):
        hw0 = struct.unpack_from('<H', fw, addr)[0]
        hw1 = struct.unpack_from('<H', fw, addr + 2)[0]
        for kind, mask, val in [('BL', 0xD000, 0xD000), ('B.W', 0xD000, 0x9000)]:
            if (hw0 & 0xF800) == 0xF000 and (hw1 & mask) == val:
                S  = (hw0 >> 10) & 1
                i10 = hw0 & 0x3FF
                J1 = (hw1 >> 13) & 1
                J2 = (hw1 >> 11) & 1
                i11 = hw1 & 0x7FF
                I1 = (~(J1 ^ S)) & 1
                I2 = (~(J2 ^ S)) & 1
                off = (S << 24) | (I1 << 23) | (I2 << 22) | (i10 << 12) | (i11 << 1)
                if S:
                    off |= 0xFE000000
                t = (addr + 4 + off) & 0xFFFFFFFF
                if t == target:
                    results.append((kind, addr))
    return results


def disasm(fw, start, length):
    """Return list of capstone instructions."""
    code = fw[start:start + length]
    return list(md.disasm(code, start))


def read32(fw, off):
    return struct.unpack_from('<I', fw, off)[0]


def read16(fw, off):
    return struct.unpack_from('<H', fw, off)[0]


# ===================================================================
#  1. RESOLVE button_handler (PP: 0xa05e)
# ===================================================================
print("=" * 70)
print("RESOLVING button_handler")
print("=" * 70)

# Known: PP preset_select = 0x6a38, SP preset_select = 0x73d0
SP_PRESET_SELECT = 0x73d0
PP_BUTTON_HANDLER = 0xa05e

# Find all callers of preset_select in Space
sp_callers = find_branches_to(sp, SP_PRESET_SELECT)
print(f"Callers of SP preset_select (0x{SP_PRESET_SELECT:04x}):")
for kind, addr in sp_callers:
    print(f"  {kind} at 0x{addr:04x}")

# PP button_handler structure:
#   PUSH {r4, r5, r6, lr}
#   BL <init_func>
#   LDR r4, [pc, #imm]    -- struct pointer
#   LDR r5, [pc, #imm]    -- button state pointer
#   LDR r1, [r4, #8]      -- read struct member
#   LDRB r0, [r5, #8]     -- read button state
#   LDRB.W r1, [r1, #0x5f] -- mode indicator (PP uses 0x5f)
#   CMP r1, #1
#   BNE <else>

# For each caller of preset_select, search backward for PUSH {r4,r5,r6,lr}
sp_button_handler = None

for _, caller_addr in sp_callers:
    # Search backward for the function prologue
    for probe in range(caller_addr - 2, max(caller_addr - 600, 0), -2):
        hw = read16(sp, probe)
        if hw == 0xb570:  # PUSH {r4, r5, r6, lr}
            # Check the function pattern
            insns = disasm(sp, probe, 32)
            if len(insns) < 6:
                continue
            # Verify: PUSH, BL, LDR/LDR.W, LDR/LDR.W, LDR, LDRB
            i0 = insns[0]
            if i0.mnemonic != 'push' or 'r4' not in i0.op_str or 'lr' not in i0.op_str:
                continue
            i1 = insns[1]
            if i1.mnemonic != 'bl':
                continue
            # Check for mode comparison pattern (CMP rX, #1) within first 12 instructions
            has_mode_cmp = False
            for ins in insns[2:12]:
                if ins.mnemonic == 'cmp' and '#1' in ins.op_str:
                    has_mode_cmp = True
                    break
            if not has_mode_cmp:
                continue
            # Check for struct access [r4, #8]
            has_r4_8 = False
            for ins in insns[2:10]:
                if 'r4, #8' in ins.op_str or '[r4, #8]' in ins.op_str:
                    has_r4_8 = True
                    break
            if not has_r4_8:
                continue
            # Strong candidate
            sp_button_handler = probe
            print(f"\nButton handler candidate at 0x{probe:04x} (from caller at 0x{caller_addr:04x})")
            break
    if sp_button_handler is not None:
        break

if sp_button_handler is not None:
    print(f"\n--- Verification: Comparing PP 0x{PP_BUTTON_HANDLER:04x} with SP 0x{sp_button_handler:04x} ---")

    pp_insns = disasm(pp, PP_BUTTON_HANDLER, 40)
    sp_insns = disasm(sp, sp_button_handler, 40)

    print("\nPP button_handler first 10 instructions:")
    for ins in pp_insns[:10]:
        print(f"  0x{ins.address:04x}: {ins.mnemonic:8s} {ins.op_str}")

    print(f"\nSP button_handler candidate first 10 instructions:")
    for ins in sp_insns[:10]:
        print(f"  0x{ins.address:04x}: {ins.mnemonic:8s} {ins.op_str}")

    # Structural verification
    checks = []

    # Check 1: Both start with PUSH {r4, r5, r6, lr}
    c1 = (pp_insns[0].mnemonic == 'push' and sp_insns[0].mnemonic == 'push'
          and 'r4' in pp_insns[0].op_str and 'r4' in sp_insns[0].op_str
          and 'lr' in pp_insns[0].op_str and 'lr' in sp_insns[0].op_str)
    checks.append(("PUSH {r4,r5,r6,lr}", c1))

    # Check 2: Both have BL as second instruction
    c2 = pp_insns[1].mnemonic == 'bl' and sp_insns[1].mnemonic == 'bl'
    checks.append(("BL to init function", c2))

    # Check 3: Both load from [r4, #8]
    pp_has_r4_8 = any('[r4, #8]' in i.op_str for i in pp_insns[:8])
    sp_has_r4_8 = any('[r4, #8]' in i.op_str for i in sp_insns[:8])
    c3 = pp_has_r4_8 and sp_has_r4_8
    checks.append(("LDR from [r4, #8]", c3))

    # Check 4: Both read button state from [r5, #8]
    pp_has_r5_8 = any('[r5, #8]' in i.op_str for i in pp_insns[:8])
    sp_has_r5_8 = any('[r5, #8]' in i.op_str for i in sp_insns[:8])
    c4 = pp_has_r5_8 and sp_has_r5_8
    checks.append(("LDRB from [r5, #8]", c4))

    # Check 5: Both have CMP #1 for mode check
    pp_cmp1 = any(i.mnemonic == 'cmp' and '#1' in i.op_str for i in pp_insns[:10])
    sp_cmp1 = any(i.mnemonic == 'cmp' and '#1' in i.op_str for i in sp_insns[:10])
    c5 = pp_cmp1 and sp_cmp1
    checks.append(("CMP #1 mode check", c5))

    # Check 6: SP function calls preset_select (0x73d0)
    sp_func_insns = disasm(sp, sp_button_handler, 600)
    sp_calls_ps = any(i.mnemonic == 'bl' and f'#0x{SP_PRESET_SELECT:x}' in i.op_str
                      for i in sp_func_insns)
    checks.append(("Calls preset_select", sp_calls_ps))

    # Check 7: PP has counter wrap at CMP #4, SP should too
    pp_full = disasm(pp, PP_BUTTON_HANDLER, 200)
    pp_cmp4 = any(i.mnemonic == 'cmp' and '#4' in i.op_str for i in pp_full)
    sp_cmp4 = any(i.mnemonic == 'cmp' and '#4' in i.op_str for i in sp_func_insns[:100])
    c7 = pp_cmp4 and sp_cmp4
    checks.append(("CMP #4 counter wrap", c7))

    # Check 8: Both use AND #1, RSB #1 pattern for effect toggle
    def has_and_rsb(insns):
        for idx in range(len(insns) - 1):
            if (insns[idx].mnemonic == 'and' and '#1' in insns[idx].op_str
                    and insns[idx + 1].mnemonic.startswith('rsb') and '#1' in insns[idx + 1].op_str):
                return True
        return False
    c8 = has_and_rsb(pp_full) and has_and_rsb(sp_func_insns)
    checks.append(("AND #1 / RSB #1 toggle", c8))

    print("\nStructural checks:")
    all_pass = True
    for name, result in checks:
        status = "PASS" if result else "FAIL"
        if not result:
            all_pass = False
        print(f"  [{status}] {name}")

    if all_pass:
        print(f"\n  ** button_handler VERIFIED at SP 0x{sp_button_handler:04x} **")
    else:
        print(f"\n  WARNING: Some checks failed - review manually")
else:
    print("ERROR: Could not find button_handler in Space firmware")

# ===================================================================
#  2. RESOLVE color_cycling (PP: 0x60ec)
# ===================================================================
print("\n" + "=" * 70)
print("RESOLVING color_cycling")
print("=" * 70)

PP_COLOR_CYCLING = 0x60ec

# --- PP analysis ---
print("\n--- PP color_cycling analysis ---")
print(f"PP address: 0x{PP_COLOR_CYCLING:04x}")
pp_cc_insns = disasm(pp, PP_COLOR_CYCLING, 16)
for ins in pp_cc_insns:
    print(f"  0x{ins.address:04x}: {ins.mnemonic:8s} {ins.op_str}")

# PP color_cycling is tail-called from the LED update function at 0x6196
# via B at 0x62cc. The LED function is the last BL target in the PP polling loop.
# The PP polling loop calls the LED function at 0x5ca4: bl 0x6196

PP_LED_FUNC = 0x6196
PP_LED_CALLER = 0x5ca4
print(f"\nPP LED update function: 0x{PP_LED_FUNC:04x} (called from 0x{PP_LED_CALLER:04x})")
print(f"PP LED function tail-calls color_cycling via B at 0x62cc")

# PP LED function loads the struct pointer and reads mode from struct+8+0x5f
# PP GPIO addresses: 0x40c60084 (port B), 0x40c5c084 (port A)

# --- SP analysis ---
print("\n--- SP LED update function analysis ---")

# The SP polling loop structure:
# 0x5cb4: bl 0xa578
# 0x5cb8: bl 0xc928   <- dispatcher (calls button_handler etc.)
# 0x5cbc: bl 0x5cde
# 0x5cc0: bl 0xcd56
# 0x5cc4: bl 0x7012
# 0x5cc8: bl 0x568a   <- bank_service
# 0x5ccc: bl 0x795c
# 0x5cd0: bl 0xad4c
# 0x5cd4: bl 0x7608
# 0x5cd8: bl 0xcfba   <- LAST BL before loop-back = LED update function
# 0x5cdc: b  0x5c9a   <- loop back

SP_LED_FUNC = 0xcfba
print(f"SP LED update function: 0x{SP_LED_FUNC:04x} (last BL in polling loop at 0x5cd8)")

# Verify SP LED function structure matches PP LED function
sp_led_insns = disasm(sp, SP_LED_FUNC, 30)
print("\nSP LED function first instructions:")
for ins in sp_led_insns[:8]:
    print(f"  0x{ins.address:04x}: {ins.mnemonic:8s} {ins.op_str}")

# Verification:
# PP LED function: reads mode from [struct+8]+0x5f, CMP #1
# SP LED function: reads mode from [struct+8]+0x80, CMP #1

led_checks = []

# Check 1: Both push to stack
c1 = sp_led_insns[0].mnemonic == 'push'
led_checks.append(("PUSH prologue", c1))

# Check 2: SP LED function reads mode from struct and compares to 1
sp_led_mode = any(i.mnemonic == 'cmp' and '#1' in i.op_str for i in sp_led_insns[:8])
led_checks.append(("CMP #1 mode check", sp_led_mode))

# Check 3: SP LED function reads from [r4, #8]
sp_led_r4 = any('[r4, #8]' in i.op_str for i in sp_led_insns[:5])
led_checks.append(("LDR [r4, #8]", sp_led_r4))

# Check 4: SP LED function reads mode from offset 0x80 (vs PP 0x5f)
sp_led_0x80 = any('0x80' in i.op_str for i in sp_led_insns[:8])
pp_led_insns = disasm(pp, PP_LED_FUNC, 30)
pp_led_0x5f = any('0x5f' in i.op_str for i in pp_led_insns[:8])
led_checks.append(("Mode offset (PP 0x5f, SP 0x80)", sp_led_0x80 and pp_led_0x5f))

print("\nLED function structural checks:")
for name, result in led_checks:
    status = "PASS" if result else "FAIL"
    print(f"  [{status}] {name}")

# Now find the color assignment code within the SP LED function
# In PP, the LED function tail-calls 0x60ec at the end via:
#   ldr r0, [r4, #8]; ldrb r0, [r0, #2]; pop; b 0x60ec
# In SP, the LED function has inline color assignment:
#   At 0xd034: ldr r1, [pc, ...]; ldrb r0, [r0, #2]; add.w r2, ...; ldr r0, ...; bl 0x9622

print("\n--- Locating color assignment code in SP LED function ---")

# Search for the pattern: LDRB r0, [r0, #2] (loads preset slot) followed by
# table indexing, within the LED function body
sp_led_full = disasm(sp, SP_LED_FUNC, 300)

color_hook_addr = None
for idx, ins in enumerate(sp_led_full):
    if ins.mnemonic == 'ldrb' and 'r0, [r0, #2]' in ins.op_str:
        # Check context: should be preceded by a LDR (table base) and followed
        # by table indexing (ADD with shift) and a BL to color setter
        if idx > 0 and idx + 3 < len(sp_led_full):
            prev = sp_led_full[idx - 1]
            next1 = sp_led_full[idx + 1]
            next2 = sp_led_full[idx + 2]
            # prev should load a table pointer (LDR from literal pool)
            if prev.mnemonic == 'ldr' and 'pc' in prev.op_str:
                # next1 should be ADD with shift (table indexing)
                if 'add' in next1.mnemonic and 'lsl' in next1.op_str:
                    # next2 should load from the indexed table
                    if next2.mnemonic == 'ldr':
                        color_hook_addr = prev.address
                        print(f"Found color assignment at 0x{color_hook_addr:04x}")
                        print("  Code sequence:")
                        for j in range(max(0, idx - 2), min(len(sp_led_full), idx + 5)):
                            marker = ' <-- HOOK' if sp_led_full[j].address == color_hook_addr else ''
                            print(f"    0x{sp_led_full[j].address:04x}: {sp_led_full[j].mnemonic:8s} {sp_led_full[j].op_str}{marker}")
                        break

if color_hook_addr is None:
    print("ERROR: Could not find color assignment code in SP LED function")
    sys.exit(1)

# Verify alignment for the jump mechanism
alignment = color_hook_addr % 4
hook_size = 8 if alignment == 0 else 10
print(f"\nHook address: 0x{color_hook_addr:04x}")
print(f"Alignment: {'4-byte aligned' if alignment == 0 else 'needs NOP prefix'}")
print(f"Hook size: {hook_size} bytes")

# Verify the 8 bytes being replaced
replaced_bytes = sp[color_hook_addr:color_hook_addr + hook_size]
print(f"Bytes at hook site: {replaced_bytes.hex()}")

# --- Cross-verify with PP caller structure ---
print("\n--- Cross-verification ---")

# In PP: the B at 0x62cc targets 0x60ec (color_cycling).
# Just before the B, the code reads slot from [r4, #8] offset 2:
#   0x62c4: ldr r0, [r4, #8]
#   0x62c6: ldrb r0, [r0, #2]   <-- same slot offset
# In SP: the code at 0xd036 does ldrb r0, [r0, #2] <-- same slot offset!

pp_slot_insn = disasm(pp, 0x62c6, 2)[0]
sp_slot_offset = color_hook_addr + 2  # the LDRB follows the LDR
sp_slot_insn = disasm(sp, sp_slot_offset, 2)[0]

print(f"PP slot load: 0x{pp_slot_insn.address:04x}: {pp_slot_insn.mnemonic} {pp_slot_insn.op_str}")
print(f"SP slot load: 0x{sp_slot_insn.address:04x}: {sp_slot_insn.mnemonic} {sp_slot_insn.op_str}")
slot_match = ('r0, [r0, #2]' in pp_slot_insn.op_str and 'r0, [r0, #2]' in sp_slot_insn.op_str)
print(f"Slot access match: {'YES' if slot_match else 'NO'}")

# Check that the SP color table pointer is in RAM (runtime-filled)
pool_offset = color_hook_addr
# 16-bit LDR Rt, [PC, #imm]: PC = (addr+4) & ~3, offset = imm * 4
# Parse the actual immediate from the instruction encoding
ldr_hw = read16(sp, pool_offset)
if (ldr_hw & 0xF800) == 0x4800:  # LDR Rt, [PC, #imm8*4]
    imm8 = ldr_hw & 0xFF
    pc_val = (pool_offset + 4) & ~3
    pool_target = pc_val + imm8 * 4
    table_ptr = read32(sp, pool_target)
    print(f"\nColor table pointer: 0x{table_ptr:08x} (from literal pool at 0x{pool_target:04x})")
    if 0x20000000 <= table_ptr < 0x20100000:
        print("  -> RAM address (colors are runtime-generated, as expected)")
    else:
        print("  -> Flash/ROM address")

# --- Final verification: SP LED function calls color setter at 0x9622 ---
color_setter_called = any(i.mnemonic == 'bl' and '0x9622' in i.op_str
                          for i in sp_led_full if i.address > color_hook_addr)
print(f"\nSP LED function calls color setter (0x9622) after hook point: {'YES' if color_setter_called else 'NO'}")

# ===================================================================
#  3. SUMMARY AND UPDATE
# ===================================================================
print("\n" + "=" * 70)
print("SUMMARY")
print("=" * 70)

results = {}

if sp_button_handler is not None and all_pass:
    print(f"\n  button_handler: PP 0x{PP_BUTTON_HANDLER:04x} -> SP 0x{sp_button_handler:04x} [VERIFIED]")
    results["button_handler"] = {
        "pp_offset": f"0x{PP_BUTTON_HANDLER:04x}",
        "sp_offset": f"0x{sp_button_handler:x}",
        "confidence": "VERIFIED",
        "method": "preset_select_callgraph_plus_structural_match",
        "instr_match": True,
        "notes": (
            "Found by tracing callers of preset_select (SP 0x73d0). "
            "Structural match: PUSH{r4,r5,r6,lr}, BL init, LDR r4/r5 from pool, "
            "LDR [r4,#8], LDRB [r5,#8], mode CMP #1, AND/RSB toggle, CMP #4 wrap, "
            "calls preset_select. SP uses struct offset 0x80 for mode (PP uses 0x5f) "
            "and offset 0x28 for effect struct (PP uses 0x20). SP has additional "
            "button handling for multi-button Mighty Space hardware."
        )
    }
else:
    print(f"\n  button_handler: UNRESOLVED")
    results["button_handler"] = {
        "pp_offset": f"0x{PP_BUTTON_HANDLER:04x}",
        "sp_offset": "UNRESOLVED",
        "confidence": "NONE"
    }

if color_hook_addr is not None:
    print(f"  color_cycling:  PP 0x{PP_COLOR_CYCLING:04x} -> SP 0x{color_hook_addr:04x} [HIGH]")
    results["color_cycling"] = {
        "pp_offset": f"0x{PP_COLOR_CYCLING:04x}",
        "sp_offset": f"0x{color_hook_addr:x}",
        "confidence": "HIGH",
        "method": "led_function_structural_match",
        "instr_match": False,
        "notes": (
            "PP uses a standalone switch/case function with TBB and direct GPIO writes "
            "(0x40c60084). SP uses inline color table lookup + call to color setter "
            "(0x9622). The SP LED update function (0xcfba) is the last BL in the "
            "polling loop, matching PP's LED function (0x6196) position. The hook "
            "point is at the start of the preset-color assignment: LDR table base, "
            "LDRB slot from [struct+8, #2], ADD index, LDR color, BL setter. "
            "8-byte hook replaces table lookup; custom code sets r0=color and "
            "branches to 0xd03e (BL 0x9622). SP GPIO ports differ from PP: "
            "SP uses 0x40c64084/0x40c68084/0x40c6c084 vs PP 0x40c60084/0x40c5c084."
        )
    }
else:
    print(f"  color_cycling:  UNRESOLVED")
    results["color_cycling"] = {
        "pp_offset": f"0x{PP_COLOR_CYCLING:04x}",
        "sp_offset": "UNRESOLVED",
        "confidence": "NONE"
    }

# ===================================================================
#  4. UPDATE space-hooks-pure.json
# ===================================================================
print(f"\n--- Updating {HOOKS_PATH} ---")

with open(HOOKS_PATH) as f:
    hooks = json.load(f)

for name, data in results.items():
    if name in hooks:
        hooks[name] = data
        print(f"  Updated '{name}': sp_offset = {data['sp_offset']}, confidence = {data['confidence']}")

with open(HOOKS_PATH, 'w') as f:
    json.dump(hooks, f, indent=2)
    f.write('\n')

print(f"\nDone. Updated {HOOKS_PATH}")
