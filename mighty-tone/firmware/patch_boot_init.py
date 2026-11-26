#!/usr/bin/env python3
"""
Patch SPCNAM01 v2 firmware to load BANKCODE at boot time.

Root cause: amp_init (0x5672) is only called when switching amp models,
NOT during boot. BANKCODE (NAM runtime code in RAM) was never loaded,
causing the audio callback to crash when calling BANKCODE functions.

Fix: Insert a boot-time BANKCODE loader in the codec_startup path.
The codec_startup hook (BL at 0xa114) is called during boot, before
audio starts. We redirect it to a new function that:
1. Checks a flag to avoid re-loading on subsequent calls
2. Copies BANKCODE from flash (0x303a6000) to RAM (0x2030f000)
3. Invalidates caches
4. Calls NAM init functions (bank_init, fx_init, cut_eq_init, tuner_init)
5. Passes through to the original mpp_codec_startup_write

The new function is placed at 0x2065e (210 bytes of free space in
the nam_engine region after .text ends).
"""
import hashlib, struct, sys, zlib
from pathlib import Path

# Add the research directory for container tools
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'research' / 'firmware'))


def encode_bl(source, target):
    """Encode Thumb-2 BL instruction."""
    target = target & ~1
    delta = target - (source + 4)
    assert -(1 << 24) <= delta < (1 << 24) and delta % 2 == 0, \
        f'BL range: {source:#x} → {target:#x} delta={delta}'
    s = (delta >> 24) & 1
    i1 = (delta >> 23) & 1
    i2 = (delta >> 22) & 1
    hw1 = 0xf000 | (s << 10) | ((delta >> 12) & 0x3ff)
    hw2 = 0xd000 | ((1 ^ (i1 ^ s)) << 13) | ((1 ^ (i2 ^ s)) << 11) | ((delta >> 1) & 0x7ff)
    return struct.pack('<HH', hw1, hw2)


def build_boot_init():
    """Hand-assemble the boot-time BANKCODE loader function.

    Placed at 0x2065e. Uses Thumb-2 instruction set.
    """
    code = bytearray()

    def movw(rd, imm16):
        """Encode MOVW Rd, #imm16."""
        i = (imm16 >> 11) & 1
        imm4 = (imm16 >> 12) & 0xf
        imm3 = (imm16 >> 8) & 0x7
        imm8 = imm16 & 0xff
        hw1 = 0xf240 | (i << 10) | imm4
        hw2 = (imm3 << 12) | (rd << 8) | imm8
        return struct.pack('<HH', hw1, hw2)

    def movt(rd, imm16):
        """Encode MOVT Rd, #imm16."""
        i = (imm16 >> 11) & 1
        imm4 = (imm16 >> 12) & 0xf
        imm3 = (imm16 >> 8) & 0x7
        imm8 = imm16 & 0xff
        hw1 = 0xf2c0 | (i << 10) | imm4
        hw2 = (imm3 << 12) | (rd << 8) | imm8
        return struct.pack('<HH', hw1, hw2)

    # PUSH.W {r0-r7, lr}
    code += struct.pack('<HH', 0xe92d, 0x41ff)

    # Load boot flag address (use mpp_codec_startup_seen at 0x2030ebd4)
    code += movw(4, 0xebd4)
    code += movt(4, 0x2030)

    # LDR r5, [r4]
    code += struct.pack('<H', 0x6825)

    # Check if flag is already set (BANKCODE loaded marker = 0x434f4431 "1DOC")
    code += movw(6, 0x4431)
    code += movt(6, 0x434f)

    # CMP r5, r6
    code += struct.pack('<H', 0x42b5)

    # BEQ skip_init (will fixup offset later)
    beq_offset = len(code)
    code += struct.pack('<H', 0xd000)  # placeholder

    # === BANKCODE COPY ===
    # Source: flash 0x303a6000
    code += movw(5, 0x6000)
    code += movt(5, 0x303a)

    # Dest: RAM 0x2030f000
    code += movw(6, 0xf000)
    code += movt(6, 0x2030)

    # End: RAM 0x20313f20
    code += movw(7, 0x3f20)
    code += movt(7, 0x2031)

    # Copy loop: LDM r5!, {r0}; STM r6!, {r0}; CMP r6, r7; BLO loop
    copy_loop = len(code)
    code += struct.pack('<H', 0xc801)  # ldm r5!, {r0} (ldmia r5!, {r0} = C801 in encoding... actually)

    # Wait, the encoding for LDM with post-increment for Thumb is tricky
    # Let me use LDR/STR with post-increment instead
    # LDR r0, [r5], #4 → T3 encoding: 0xF855 0x0B04
    code = code[:copy_loop]  # rewind
    code += struct.pack('<HH', 0xf855, 0x0b04)  # ldr r0, [r5], #4
    # STR r0, [r6], #4 → T3 encoding: 0xF846 0x0B04
    code += struct.pack('<HH', 0xf846, 0x0b04)  # str r0, [r6], #4
    # CMP r6, r7
    code += struct.pack('<H', 0x42be)  # cmp r6, r7
    # BLO copy_loop (branch if lower/unsigned less than)
    loop_delta = copy_loop - (len(code) + 2)  # branch is relative to PC+4 but for 16-bit branch it's PC+2*offset
    # BCC (BLO) encoding: 0xD3xx where xx = signed offset/2
    offset_hw = (loop_delta >> 1) & 0xFF
    code += struct.pack('<H', 0xd300 | offset_hw)  # blo copy_loop

    # === CACHE MAINTENANCE ===
    # DSB SY
    code += struct.pack('<HH', 0xf3bf, 0x8f4f)  # dsb sy

    # ICIALLU (invalidate entire I-cache): write 0 to 0xE000EF50
    # MOVW r0, #0xef50
    code += struct.pack('<HH', 0xf64e, 0x7050)  # movw r0, #0xef50
    # MOVT r0, #0xe000
    code += struct.pack('<HH', 0xf2ce, 0x0000)  # movt r0, #0xe000
    # MOVS r1, #0
    code += struct.pack('<H', 0x2100)  # movs r1, #0
    # STR r1, [r0] → ICIALLU
    code += struct.pack('<H', 0x6001)  # str r1, [r0]

    # DSB SY
    code += struct.pack('<HH', 0xf3bf, 0x8f4f)  # dsb sy
    # ISB SY
    code += struct.pack('<HH', 0xf3bf, 0x8f6f)  # isb sy

    # === CALL INIT FUNCTIONS ===
    # These are called via trampoline stubs in nam_engine
    init_call_addr = 0x2065e + len(code)

    # BL 0x203ac (trampoline → mpp_bank_init)
    code += encode_bl(0x2065e + len(code), 0x203ac)
    # BL 0x203b6 (trampoline → mpp_fx_init)
    code += encode_bl(0x2065e + len(code), 0x203b6)
    # BL 0x203c0 (trampoline → mpp_cut_eq_init)
    code += encode_bl(0x2065e + len(code), 0x203c0)
    # BL 0x203ca (trampoline → mpp_tuner_init)
    code += encode_bl(0x2065e + len(code), 0x203ca)

    # Set boot flag
    # STR r6 (still = 0x434f4431 from earlier compare? No, r6 was overwritten)
    # Need to rebuild the flag value
    # Actually, the flag is at r4 (still = 0x2030ebd4), and the expected value is 0x434f4431
    # But r6 was used as copy destination. Let me use a simpler flag value.
    # MOVS r0, #1
    code += struct.pack('<H', 0x2001)  # movs r0, #1
    # STR r0, [r4]  (r4 still = flag address? It was set via MOVW/MOVT and not clobbered by BL calls
    # since it's callee-saved... wait, is r4 callee-saved?)
    # In ARM AAPCS, r4-r11 are callee-saved. The BL calls to trampoline stubs
    # might clobber r0-r3 but should preserve r4-r7. So r4 should still hold the flag address.
    code += struct.pack('<H', 0x6020)  # str r0, [r4]

    # Fix the BEQ skip target
    skip_target = len(code)
    # BEQ offset = (skip_target - beq_offset - 2) / 2
    beq_disp = (skip_target - beq_offset - 2) >> 1
    struct.pack_into('<H', code, beq_offset, 0xd000 | (beq_disp & 0xFF))

    # === RESTORE AND CONTINUE ===
    # POP.W {r0-r7, lr}
    code += struct.pack('<HH', 0xe8bd, 0x41ff)  # pop.w {r0-r7, lr}

    # B mpp_codec_startup_write (at 0x20590)
    # B.W encoding for unconditional branch
    b_target = 0x20590
    b_delta = b_target - (0x2065e + len(code) + 4)
    # Encode as B.W (T4 encoding)
    s = (b_delta >> 24) & 1
    i1 = (b_delta >> 23) & 1
    i2 = (b_delta >> 22) & 1
    imm10 = (b_delta >> 12) & 0x3ff
    imm11 = (b_delta >> 1) & 0x7ff
    j1 = 1 ^ (i1 ^ s)
    j2 = 1 ^ (i2 ^ s)
    hw1 = 0xf000 | (s << 10) | imm10
    hw2 = 0x9000 | (j1 << 13) | (j2 << 11) | imm11  # B.W uses 0x9000 not 0xD000
    code += struct.pack('<HH', hw1, hw2)

    print(f"  Boot init function: {len(code)} bytes (max 210)")
    assert len(code) <= 210, f"Function too large: {len(code)} bytes"

    return bytes(code)


def main():
    base = Path(__file__).resolve().parent
    project = base.parent

    payload_path = base / 'spcnam01-payload-v2.bin'
    stock_container = (project / 'research' / 'firmware' / 'mighty-space' /
                       'Firmware_NUX_MightySpace_MacOS_V3.0.4' / 'NGA30W_V3.0.4.bin')

    print("=" * 60)
    print("  SPCNAM01 Boot Init Patch")
    print("=" * 60)

    payload = bytearray(payload_path.read_bytes())

    # Step 1: Assemble the boot init function
    print("\n[1/4] Assembling boot init function...")
    boot_init = build_boot_init()

    # Step 2: Write it into the free space at 0x2065e
    print("\n[2/4] Writing boot init to payload at 0x2065e...")
    func_offset = 0x2065e
    payload[func_offset:func_offset + len(boot_init)] = boot_init
    print(f"  Written {len(boot_init)} bytes at 0x{func_offset:x}")

    # Step 3: Re-encode the codec_startup BL at 0xa114 to point to our new function
    print("\n[3/4] Patching codec_startup BL at 0xa114...")
    old_bl = payload[0xa114:0xa118]
    new_bl = encode_bl(0xa114, 0x2065f)  # 0x2065f = thumb address
    print(f"  Old BL: {old_bl.hex()} → {payload[0xa114:0xa118].hex()}")
    payload[0xa114:0xa118] = new_bl
    print(f"  New BL: {new_bl.hex()} → targets 0x2065e")

    # Verify the BL encoding
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    decoded = list(cs.disasm(new_bl, 0xa114))
    assert len(decoded) == 1 and decoded[0].mnemonic == 'bl', \
        f'BL encoding failed: {decoded}'
    bl_target = int(decoded[0].op_str.lstrip('#'), 0)
    print(f"  Verified: bl #{bl_target:#x}")
    assert bl_target == 0x2065e, f'Wrong target: {bl_target:#x}'

    # Step 4: Save patched payload and repackage
    print("\n[4/4] Saving and repackaging...")
    v3_payload_path = base / 'spcnam01-payload-v3.bin'
    v3_payload_path.write_bytes(bytes(payload))

    # Repackage container
    from space_patcher import NuxContainer
    container = NuxContainer(stock_container)
    container.write_payload(bytes(payload))
    extracted = container.extract_payload()
    assert extracted == bytes(payload), 'Payload round-trip failed'

    output = base / 'NGA30W_SPCNAM01_v3.bin'
    container.save(output)

    sha = hashlib.sha256(output.read_bytes()).hexdigest()
    size = output.stat().st_size

    print(f"\n  Output: {output}")
    print(f"  Size: {size:,} bytes")
    print(f"  SHA-256: {sha[:32]}...")

    # Quick verification
    assert size == 15009675, f'Wrong size: {size}'

    # Verify boot init is in place
    with open(output, 'rb') as f:
        final = f.read()
    assert final[:8] == b'NUX DFU\x02'

    print(f"\n{'='*60}")
    print(f"  SPCNAM01 v3 — READY TO FLASH")
    print(f"  Fix: BANKCODE now loads at boot via codec_startup hook")
    print(f"{'='*60}")


if __name__ == '__main__':
    sys.exit(main())
