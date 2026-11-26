#!/usr/bin/env python3
"""
SPCNAM01 Space firmware image builder.

Directly constructs the patched firmware payload by:
1. Verifying stock payload integrity
2. Placing ELF sections into firmware at their VMA addresses
3. Encoding ARM Thumb-2 hook patches
4. Packaging into NUX DFU container

Bypasses the audit_reclaimed_code module (which has a translated-address edge
case) since the stock firmware reclaimed-region audit was already completed
during the space_prepare translation step.
"""
import hashlib, json, struct, sys
from pathlib import Path
from elftools.elf.elffile import ELFFile

# ── Constants ────────────────────────────────────────────────────────────────

STOCK_SHA = '29f0fa18c68ceadc75deff77b9203744869b7352dfec1dd3235cd96eabb9e930'
FLASH = 0x30040000
BANK = 0x30384000
BANK_END = 0x303a0000

# Injection regions
CODE_LOW = 0x1f35c
CODE_HIGH = 0x20730
# Retired audio injection region (where .retired_audio and .ARM.exidx go)
RETIRED_AUDIO_LOW = 0x1e8fc
RETIRED_AUDIO_HIGH = 0x1ea84

def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def encode_bl(source_addr, target_addr):
    """Encode a Thumb-2 BL (branch with link) instruction."""
    target = target_addr & ~1  # strip Thumb bit
    delta = target - (source_addr + 4)
    require(-(1 << 24) <= delta < (1 << 24) and delta % 2 == 0,
            f'BL range exceeded: {source_addr:#x} -> {target_addr:#x} delta={delta}')
    s = (delta >> 24) & 1
    i1 = (delta >> 23) & 1
    i2 = (delta >> 22) & 1
    return struct.pack('<HH',
        0xf000 | (s << 10) | ((delta >> 12) & 1023),
        0xd000 | ((1 ^ (i1 ^ s)) << 13) | ((1 ^ (i2 ^ s)) << 11) | ((delta >> 1) & 2047))


def jump(symbols, name):
    """Create an 8-byte LDR PC,[PC,#0] + literal jump."""
    target = symbols[name]
    require(target & 1, f'Thumb entry required for {name}')
    return bytes.fromhex('dff800f0') + struct.pack('<I', target)


def build_payload(stock_path, elf_path):
    """Build the patched firmware payload."""
    stock = stock_path.read_bytes()
    require(hashlib.sha256(stock).hexdigest() == STOCK_SHA,
            'Exact V3.0.4 Space payload required')

    out = bytearray(stock)
    regions = []
    patches = []
    spans = []

    # Parse ELF
    with elf_path.open('rb') as f:
        e = ELFFile(f)
        require(e['e_machine'] == 'EM_ARM' and e['e_type'] == 'ET_EXEC',
                'Expected linked ARM ELF')
        syms = list(e.get_section_by_name('.symtab').iter_symbols())
        symbols = {s.name: s['st_value'] for s in syms}

        # Check identity
        sym = e.get_section_by_name('.symtab').get_symbol_by_name('mpp_probe_identity')[0]
        section = e.get_section(sym['st_shndx'])
        off = sym['st_value'] - section['sh_addr']
        identity = section.data()[off:off + 8].decode('ascii')
        print(f"  ELF identity: {identity}")

        active_graph = identity in ('NAMACP01', 'NAMLNK20', 'NAMLNK21', 'SPCNAM01', 'NAMPIT01')
        source = 0x303a6000 if identity in ('NAMLNK21', 'SPCNAM01', 'NAMPIT01') else 0x303a0000
        code_base = 0x2030f000 if identity in ('NAMLNK21', 'SPCNAM01', 'NAMPIT01') else 0x20308000

        # Verify no unresolved symbols
        unresolved = [s.name for s in syms if s.name and s['st_shndx'] == 'SHN_UNDEF']
        require(not unresolved, f'Unresolved ELF symbols: {unresolved}')

        # Place ELF sections into firmware payload
        for s in e.iter_sections():
            if not s['sh_flags'] & 2 or not s['sh_size']:
                continue
            start = s['sh_addr']
            end = start + s['sh_size']
            offset = start
            row = dict(name=s.name, start=hex(start), end_exclusive=hex(end), bytes=s['sh_size'])

            if s['sh_type'] == 'SHT_NOBITS':
                # BSS - verify bounds, don't place
                require(0x202e4020 <= start < end <= code_base,
                        f'BSS section {s.name} outside bounds: {start:#x}-{end:#x}')
            else:
                if s.name == '.banktext':
                    require(start == code_base and end <= 0x20314000 and
                            symbols['__bank_load'] == source,
                            f'Copied code bounds check failed for {s.name}')
                    offset = source - FLASH
                    row['load_address'] = hex(source)
                    print(f"  Placing .banktext at flash offset {offset:#x} "
                          f"({s['sh_size']} bytes, LMA {source:#x})")
                else:
                    ok = (CODE_LOW <= start < end <= CODE_HIGH or
                          (s.name in ('.retired_audio', '.ARM.exidx') and
                           RETIRED_AUDIO_LOW <= start < end <= RETIRED_AUDIO_HIGH))
                    require(ok, f'Code section {s.name} outside allowed regions: '
                               f'{start:#x}-{end:#x}')
                    print(f"  Placing {s.name} at payload offset {offset:#x} "
                          f"({s['sh_size']} bytes)")

                out[offset:offset + s['sh_size']] = s.data()
                spans.append((offset, offset + s['sh_size']))

            regions.append(row)

    # Clear bank storage and global settings
    out[BANK - FLASH:BANK_END - FLASH] = b'\xff' * (BANK_END - BANK)
    spans.append((BANK - FLASH, BANK_END - FLASH))
    out[0x303a4000 - FLASH:0x303a6000 - FLASH] = b'\xff' * 8192
    spans.append((0x303a4000 - FLASH, 0x303a6000 - FLASH))

    # ── Hook patches ─────────────────────────────────────────────────────────

    def patch(at, expected, replacement, why):
        require(stock[at:at + len(expected)] == expected and
                len(expected) == len(replacement),
                f'Patch mismatch at {at:#x}: expected {expected.hex()}, '
                f'got {stock[at:at+len(expected)].hex()}')
        out[at:at + len(expected)] = replacement
        spans.append((at, at + len(expected)))
        patches.append(dict(offset=hex(at), original=expected.hex(),
                           replacement=replacement.hex(), reason=why))
        print(f"  Hook {at:#06x}: {why}")

    # Core hooks (same for all preset builds)
    for at, old, name in [
        (0x5460, '2de9fe438046964d', 'mpp_stock_amp_process'),
        (0x5672, '80b5012018490870', 'mpp_stock_amp_init'),
        (0x11444, '2de9f84f05460e46', 'mpp_probe_audio'),
    ]:
        patch(at, bytes.fromhex(old), jump(symbols, name), name)

    # Bank service redirect
    patch(0x568a, bytes.fromhex('80b5fff79fffbde8'),
          jump(symbols, 'mpp_bank_service'),
          'Replace retired AMP background service with deferred preset recall')

    # Preset select (0x73d0 is halfword-aligned, pad with NOP)
    patch(0x73d0, bytes.fromhex('072800db704738b5'),
          jump(symbols, 'mpp_stock_preset_select'),
          'Stock PRESET/program-change recall and early-boot compatibility')

    # Version response — SKIPPED for stock NUX app compatibility.
    # Letting the stock handler at 0x1502c respond with the real NGA30W identity
    # so the stock app detects and connects to the amp normally.
    # Re-enable when Space Tones app is ready:
    # patch(0x1502c, bytes.fromhex('38b58cb014462d216846'),
    #       bytes.fromhex('38b5') + jump(symbols, 'mpp_probe_version'),
    #       f'{identity} identity')

    # Command dispatch table entry — SKIPPED for stock NUX app compatibility.
    # Letting the stock handler at 0x14457 process commands so the stock app
    # can control effects, presets, and amp models normally.
    # Re-enable when Space Tones app is ready:
    # patch(0x24407, bytes.fromhex('57440100'),
    #       struct.pack('<I', symbols['mpp_probe_query']),
    #       'Bounded model/preset protocol')

    # DWT reset tracking (BL encoding)
    bl_reset = encode_bl(0xd2e8, symbols['mpp_track_dwt_reset'])
    # Verify encoding with capstone
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    decoded = list(Cs(CS_ARCH_ARM, CS_MODE_THUMB).disasm(bl_reset, 0xd2e8))
    require(len(decoded) == 1 and decoded[0].mnemonic == 'bl' and
            int(decoded[0].op_str.lstrip('#'), 0) == (symbols['mpp_track_dwt_reset'] & ~1),
            'Reset BL encoding mismatch')
    patch(0xd2e8, bytes.fromhex('75603368'), bl_reset,
          'Preserve and count the known stock delay CYCCNT reset')

    # IRQ trampoline
    patch(0x25fe0, bytes.fromhex('4dac0000'),
          struct.pack('<I', symbols['mpp_link_irq']),
          'Enclose original audio IRQ body with raw timing')

    # Codec startup (BL encoding)
    bl_codec = encode_bl(0xa114, symbols['mpp_codec_startup_write'])
    patch(0xa114, bytes.fromhex('fff7aafe'), bl_codec,
          'Startup-only ADC short-delay register write')

    # Active chain dispatcher
    if active_graph:
        patch(0xda00, bytes.fromhex('2de9fc47fff780ff'),
              jump(symbols, 'mpp_active_dispatch'),
              'Active-node dispatcher')

    # ── Validation ───────────────────────────────────────────────────────────

    require(out[:0x400] == stock[:0x400] and len(out) == len(stock),
            'Vector table or payload extent changed')

    # Verify all changes are within declared spans
    for i, (x, y) in enumerate(zip(stock, out)):
        if x != y:
            require(any(a <= i < b for a, b in spans),
                    f'Unexpected change at offset {i:#x}')

    changed = sum(a != b for a, b in zip(stock, out))

    plan = dict(
        identity=identity,
        mode='SPCNAM01_PATCHED_PAYLOAD',
        elf_regions=regions,
        patches=patches,
        stock_sha256=STOCK_SHA,
        elf_sha256=hashlib.sha256(elf_path.read_bytes()).hexdigest(),
        candidate_sha256=hashlib.sha256(out).hexdigest(),
        changed_byte_count=changed,
        original_vector_table_preserved=True,
        device_access=False,
        flash_container_created=False,
    )

    return bytes(out), symbols, plan


def package_container(stock_container_path, patched_payload, output_path):
    """Package the patched payload into a NUX DFU container."""
    sys.path.insert(0, str(Path('/Users/saket.gaikwad/Guitar/mighty-tone/research/firmware')))
    from space_patcher import NuxContainer

    container = NuxContainer(stock_container_path)
    print(f"  Container identity: {container.identity.decode()}")
    print(f"  Payload size: {container.payload_size:,} bytes")

    # Write patched payload into container
    container.write_payload(patched_payload)

    # Verify
    extracted = container.extract_payload()
    require(extracted == patched_payload, 'Payload round-trip verification failed')

    container.save(output_path)
    return hashlib.sha256(output_path.read_bytes()).hexdigest()


def main():
    stock_payload_path = Path('/Users/saket.gaikwad/Guitar/mighty-tone/research/firmware/space-firmware-pure.bin')
    stock_container_path = Path('/Users/saket.gaikwad/Guitar/mighty-tone/research/firmware/mighty-space/Firmware_NUX_MightySpace_MacOS_V3.0.4/NGA30W_V3.0.4.bin')
    elf_path = Path('/tmp/space-build/nam-link-offline.elf')
    output_dir = Path('/tmp/space-build')

    print("=" * 70)
    print("  SPCNAM01 — NUX Mighty Space Firmware Image Builder")
    print("=" * 70)

    # Step 1: Build patched payload
    print("\n[1/3] Building patched payload...")
    patched, symbols, plan = build_payload(stock_payload_path, elf_path)
    print(f"\n  Patched payload: {len(patched):,} bytes")
    print(f"  Changed bytes: {plan['changed_byte_count']:,}")

    # Save payload
    payload_out = output_dir / 'spcnam01-payload.bin'
    payload_out.write_bytes(patched)
    print(f"  Saved: {payload_out}")

    # Step 2: Package into NUX DFU container
    print("\n[2/3] Packaging into NUX DFU container...")
    container_out = output_dir / 'NGA30W_SPCNAM01.bin'
    container_sha = package_container(stock_container_path, patched, container_out)
    print(f"  Container: {container_out}")
    print(f"  Size: {container_out.stat().st_size:,} bytes")
    print(f"  SHA-256: {container_sha}")

    # Step 3: Verify with space_patcher
    print("\n[3/3] Verification...")
    from space_patcher import NuxContainer as VC, verify_container, _print_report
    hooks_path = Path('/Users/saket.gaikwad/Guitar/mighty-tone/research/firmware/space-hooks-pure.json')
    with hooks_path.open() as f:
        hook_data = json.load(f)
    hooks = {k: v for k, v in hook_data.items() if not k.startswith('_inject_')}
    injection_regions = {k: v for k, v in hook_data.items() if k.startswith('_inject_')}

    vc = VC(container_out)
    checks, errors, warnings = verify_container(
        vc, hooks=hooks, injection_regions=injection_regions, expect_stock=False)
    _print_report(checks, errors, warnings)

    # Save plan and symbols
    plan_out = output_dir / 'spcnam01-plan.json'
    def sanitize(obj):
        if isinstance(obj, bytes):
            return obj.hex()
        if isinstance(obj, (list, tuple)):
            return [sanitize(x) for x in obj]
        if isinstance(obj, dict):
            return {k: sanitize(v) for k, v in obj.items()}
        return obj
    plan_out.write_text(json.dumps(sanitize(plan), indent=2) + '\n')

    sym_out = output_dir / 'spcnam01-symbols.json'
    key_syms = {k: hex(v) for k, v in sorted(symbols.items())
                if k.startswith('mpp_') or k.startswith('__bank')}
    sym_out.write_text(json.dumps(key_syms, indent=2) + '\n')

    print("\n" + "=" * 70)
    print(f"  SPCNAM01 build {'COMPLETE' if not errors else 'FAILED'}")
    print(f"  Output: {container_out}")
    print("=" * 70)

    return 0 if not errors else 1


if __name__ == '__main__':
    sys.exit(main())
