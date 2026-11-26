#!/usr/bin/env python3
"""
Build SPCNAM01 starter bank with 7 NAM captures and patch into firmware image.

Creates 7 preset records in the format expected by the mighty-nam preset_bank
runtime, writes them into the bank flash region of the firmware payload, and
repackages the NUX DFU container.

Usage:
    python3 build_space_starter_bank.py
"""
import hashlib, struct, sys, zlib
from pathlib import Path

FLASH = 0x30040000
BANK = 0x30384000
BANK_END = 0x303a0000
BANK_OFFSET = BANK - FLASH
SLOT_RECORD = 8192
SLOT_PAIR = 16384  # record + backup copy

# NAM model slot constants
NAM_MAGIC = 0x3241504d     # 'MAP2'
NAM_WEIGHTS = 1871
NAM_WEIGHT_BYTES = NAM_WEIGHTS * 4  # 7484

# Preset record constants
PRESET_MAGIC = 0x3142504e  # 'NPBI'
FX_MAGIC = 0x33315846      # 'FX13'
END_MAGIC = 0x454e4f44     # 'DONE'

CAPTURES = [
    dict(slot=1, color=0, name='Fender Twin Reverb 1973',
         file='slot1_Fender_Twin_Reverb_1973.bin', character='clean'),
    dict(slot=2, color=1, name='Dumble Steel String Singer',
         file='slot2_Dumble_Steel_String_Singer.bin', character='clean'),
    dict(slot=3, color=2, name='Dumble ODS #102',
         file='slot3_Dumble_ODS_102.bin', character='crunch'),
    dict(slot=4, color=3, name='Marshall JTM 45',
         file='slot4_Marshall_JTM45.bin', character='crunch'),
    dict(slot=5, color=4, name='Mesa Boogie Mark IIC+',
         file='slot5_Mesa_Boogie_IIC_Plus.bin', character='lead'),
    dict(slot=6, color=5, name='AER Compact XL',
         file='slot6_AER_Compact_XL.bin', character='acoustic_aer'),
    dict(slot=7, color=6, name='Vox AC30',
         file='slot7_Vox_AC30.bin', character='clean'),
]


def build_model_slot(weights_data: bytes) -> bytes:
    """Build an 8192-byte NAM model slot from raw float32 weights."""
    assert len(weights_data) == NAM_WEIGHT_BYTES, \
        f'Expected {NAM_WEIGHT_BYTES} weight bytes, got {len(weights_data)}'
    crc = zlib.crc32(weights_data)
    header = struct.pack('<8I',
        NAM_MAGIC,          # magic
        1,                  # version
        48000,              # sample rate
        NAM_WEIGHTS,        # weight count
        NAM_WEIGHT_BYTES,   # weight byte count
        crc,                # CRC32 of weights
        1,                  # flag 1
        0,                  # flag 2
    )
    padding = b'\xff' * (SLOT_RECORD - 32 - NAM_WEIGHT_BYTES)
    return header + weights_data + padding


def build_default_effects(character: str) -> bytes:
    """Build a 128-byte effect chain config for a NAM preset.

    All stock effects bypassed by default. NAM amp slot is active.
    The effect config is 128 bytes of CC-style parameter values.
    """
    effects = bytearray(128)

    # Head bytes (0-10): effect model index, high bit 6 = bypass
    # Format: (nuxIndex | 0x40) = bypassed, nuxIndex = enabled
    effects[0] = 0x40  # Gate: bypassed (model 0)
    effects[1] = 0x40  # Comp: bypassed
    effects[2] = 0x40  # Drive: bypassed
    effects[3] = 0x00  # NAM Amp: ENABLED (model 0 = use loaded capture)
    effects[4] = 0x00  # Cab: ENABLED (model 0 = default stock cab)
    effects[5] = 0x40  # EQ: bypassed
    effects[6] = 0x40  # Mod: bypassed
    effects[7] = 0x40  # Delay: bypassed
    effects[8] = 0x40  # Reverb: bypassed for clean presets

    # FX A and FX B: bypassed
    effects[9] = 0x41   # FX A: bypassed (model 1 = pitch)
    effects[10] = 0x42  # FX B: bypassed (model 2 = wah)

    # Parameter defaults (bytes 11-83)
    # Gate params (CC 11-14)
    effects[11] = 50   # Gate threshold
    effects[12] = 50   # Gate decay

    # Comp params
    effects[13] = 50   # Comp threshold
    effects[14] = 50   # Comp ratio
    effects[15] = 50   # Comp attack
    effects[16] = 50   # Comp release
    effects[17] = 50   # Comp level

    # Drive params
    effects[18] = 50   # Drive
    effects[19] = 50   # Drive tone
    effects[20] = 50   # Drive level

    # NAM amp tone params (these are the 6 NAM tone controls)
    effects[21] = 50   # Gain
    effects[22] = 50   # Bass
    effects[23] = 50   # Mid
    effects[24] = 50   # Treble
    effects[25] = 80   # Level (slightly higher for audible output)
    effects[26] = 50   # Presence

    # Cab params
    effects[27] = 80   # Cab level
    effects[28] = 0    # Low cut (off)
    effects[29] = 100  # High cut (fully open)

    # EQ params (6-band graphic, CC 31-36)
    for i in range(31, 37):
        effects[i] = 50  # Flat EQ

    # Mod params
    effects[37] = 50   # Rate
    effects[38] = 50   # Depth
    effects[39] = 50   # Mix

    # Delay params
    effects[40] = 40   # Time
    effects[41] = 30   # Feedback
    effects[42] = 40   # Mix

    # Reverb params
    effects[43] = 50   # Decay
    effects[44] = 30   # Pre-delay
    effects[45] = 30   # Mix

    # FX A params (CC 50-55)
    for i in range(50, 56):
        effects[i] = 50

    # FX B params (CC 56-61)
    for i in range(56, 62):
        effects[i] = 50

    # Adjust for character
    if character == 'crunch':
        effects[21] = 65   # Higher gain
        effects[25] = 75   # Good level
    elif character == 'lead':
        effects[21] = 80   # High gain
        effects[22] = 55   # Slightly boosted bass
        effects[24] = 60   # Boosted treble
        effects[25] = 70   # Strong level
        effects[8] = 0x00  # Enable reverb
        effects[43] = 40   # Reverb decay
        effects[45] = 25   # Subtle reverb mix
    elif character == 'acoustic_aer':
        effects[4] = 0x40  # Bypass cab — AER capture has cab baked in (amp+cab NAM)
        effects[21] = 35   # Low gain — acoustic amps are clean
        effects[22] = 48   # Bass: slightly below center (acoustic doesn't need bass boost)
        effects[23] = 52   # Mid: very slightly boosted for presence
        effects[24] = 50   # Treble: neutral
        effects[25] = 90   # Output level: high — acoustic amps are quiet captures
        effects[8] = 0x00  # Enable reverb — acoustic always benefits from reverb
        effects[43] = 35   # Reverb decay: medium
        effects[45] = 22   # Reverb mix: subtle (~22%)
    elif character == 'clean':
        effects[21] = 40   # Low gain for clean
        effects[25] = 85   # Good clean level

    # Master volume (byte 84)
    effects[84] = 50  # ~40% master volume — safe default

    # Channel (byte 85)
    effects[85] = 0

    # BPM high/low (bytes 86-87)
    effects[86] = 0   # BPM high byte
    effects[87] = 120  # BPM low byte (120 BPM)

    # Drum type (byte 88)
    effects[88] = 0

    # Chain order LINK bytes (89-99): standard order
    for i in range(11):
        effects[89 + i] = i

    # Name bytes (100-112): leave as zeros (firmware will show capture name)

    return bytes(effects)


def build_extra_fx() -> bytes:
    """Build 32-byte extra FX block (FX A + FX B default configs)."""
    return bytes([
        1, 0, 2, 12, 100, 30, 50, 0, 50, 50, 0, 0, 0, 0, 0, 0,  # FX A
        2, 0, 3, 12, 100, 30, 50, 0, 50, 50, 0, 0, 0, 0, 0, 0,  # FX B
    ])


def build_preset_record(color: int, name: str, model_slot: bytes,
                        effects: bytes, extra_fx: bytes) -> bytes:
    """Build a complete 8192-byte preset record."""
    assert len(model_slot) == SLOT_RECORD
    assert len(effects) == 128
    assert len(extra_fx) == 32

    record = bytearray(b'\xff' * SLOT_RECORD)

    model_crc = zlib.crc32(model_slot)
    model_sha = hashlib.sha256(model_slot).digest()

    # Header (bytes 0-31)
    struct.pack_into('<8I', record, 0,
        PRESET_MAGIC,   # magic 'NPBI'
        1,              # version
        color,          # color index (0-6)
        1,              # flags
        model_crc,      # CRC32 of full model slot
        1,              # saved flag
        8,              # format version
        0,              # reserved
    )

    # SHA-256 of model slot (bytes 32-63)
    record[32:64] = model_sha

    # Name (bytes 64-127)
    name_bytes = name.encode('ascii')[:64]
    record[64:64 + len(name_bytes)] = name_bytes
    for i in range(64 + len(name_bytes), 128):
        record[i] = 0

    # Effect chain config (bytes 128-255)
    record[128:256] = effects

    # NAM model data — first 7516 bytes of the model slot
    # (32-byte header + 7484 weights)
    record[256:7772] = model_slot[:7516]

    # FX extension block
    struct.pack_into('<I', record, 7808, FX_MAGIC)
    record[7812:7844] = extra_fx

    # CRC32 of entire record (bytes 0-8183) + end magic
    record_crc = zlib.crc32(bytes(record[:8184]))
    struct.pack_into('<II', record, 8184, record_crc, END_MAGIC)

    return bytes(record)


def build_starter_bank(captures_dir: Path) -> bytes:
    """Build the complete 114688-byte bank with 7 presets."""
    bank = bytearray(b'\xff' * (BANK_END - BANK))

    for cap in CAPTURES:
        weights_path = captures_dir / cap['file']
        if not weights_path.exists():
            raise FileNotFoundError(f'Missing capture: {weights_path}')

        weights = weights_path.read_bytes()
        model = build_model_slot(weights)
        effects = build_default_effects(cap['character'])
        extra_fx = build_extra_fx()
        record = build_preset_record(cap['color'], cap['name'], model,
                                     effects, extra_fx)

        # Each slot is a 16384-byte pair (record + backup copy)
        slot_offset = cap['color'] * SLOT_PAIR
        bank[slot_offset:slot_offset + SLOT_RECORD] = record
        # Write backup copy in second half
        bank[slot_offset + SLOT_RECORD:slot_offset + SLOT_PAIR] = record

        print(f'  Slot {cap["slot"]} ({cap["name"]}): '
              f'model CRC=0x{zlib.crc32(model):08x}, '
              f'record CRC=0x{zlib.crc32(bytes(record[:8184])):08x}')

    return bytes(bank)


def patch_firmware(payload_path: Path, bank: bytes, output_path: Path):
    """Write the starter bank into the firmware payload and repackage."""
    payload = bytearray(payload_path.read_bytes())

    # Write bank into payload
    payload[BANK_OFFSET:BANK_OFFSET + len(bank)] = bank

    # Verify
    assert payload[BANK_OFFSET:BANK_OFFSET + len(bank)] == bank

    output_path.write_bytes(bytes(payload))
    return hashlib.sha256(bytes(payload)).hexdigest()


def repackage_container(stock_container: Path, patched_payload: bytes,
                        output: Path):
    """Repackage patched payload into NUX DFU container."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / '..' /
                           'research' / 'firmware'))
    from space_patcher import NuxContainer

    container = NuxContainer(stock_container)
    container.write_payload(patched_payload)
    extracted = container.extract_payload()
    assert extracted == patched_payload, 'Payload round-trip failed'
    container.save(output)
    return hashlib.sha256(output.read_bytes()).hexdigest()


def main():
    base = Path(__file__).resolve().parent
    project = base.parent

    captures_dir = project / 'research' / 'nam-captures' / 'extracted'
    payload_path = base / 'spcnam01-payload.bin'
    stock_container = (project / 'research' / 'firmware' / 'mighty-space' /
                       'Firmware_NUX_MightySpace_MacOS_V3.0.4' /
                       'NGA30W_V3.0.4.bin')

    print('=' * 60)
    print('  SPCNAM01 Starter Bank Builder')
    print('=' * 60)

    # Step 1: Build the starter bank
    print('\n[1/4] Building starter bank with 7 NAM captures...')
    bank = build_starter_bank(captures_dir)
    non_ff = sum(1 for b in bank if b != 0xFF)
    print(f'  Bank size: {len(bank)} bytes, {non_ff} data bytes')

    # Step 2: Verify each record
    print('\n[2/4] Verifying preset records...')
    for i in range(7):
        offset = i * SLOT_PAIR
        record = bank[offset:offset + SLOT_RECORD]
        magic = struct.unpack_from('<I', record, 0)[0]
        end = struct.unpack_from('<I', record, 8188)[0]
        stored_crc = struct.unpack_from('<I', record, 8184)[0]
        computed_crc = zlib.crc32(record[:8184])
        name = record[64:128].split(b'\0')[0].decode('ascii', errors='replace')

        crc_ok = stored_crc == computed_crc
        magic_ok = magic == PRESET_MAGIC
        end_ok = end == END_MAGIC

        # Check NAM model magic inside the record
        nam_magic = struct.unpack_from('<I', record, 256)[0]
        nam_ok = nam_magic == NAM_MAGIC

        status = '✓' if (crc_ok and magic_ok and end_ok and nam_ok) else '✗'
        print(f'  Slot {i}: {status} | {name} | '
              f'magic={"OK" if magic_ok else "FAIL"} '
              f'nam={"OK" if nam_ok else "FAIL"} '
              f'crc={"OK" if crc_ok else "FAIL"} '
              f'end={"OK" if end_ok else "FAIL"}')

    # Step 3: Patch the firmware payload
    print('\n[3/4] Patching firmware payload...')
    payload_sha = patch_firmware(payload_path, bank,
                                base / 'spcnam01-payload-v2.bin')
    print(f'  Patched payload SHA-256: {payload_sha[:16]}...')

    # Step 4: Repackage into NUX DFU container
    print('\n[4/4] Repackaging NUX DFU container...')
    patched_payload = (base / 'spcnam01-payload-v2.bin').read_bytes()
    container_sha = repackage_container(
        stock_container, patched_payload,
        base / 'NGA30W_SPCNAM01_v2.bin')
    final_size = (base / 'NGA30W_SPCNAM01_v2.bin').stat().st_size
    print(f'  Container SHA-256: {container_sha[:16]}...')
    print(f'  Container size: {final_size:,} bytes')

    # Final verification
    print('\n' + '=' * 60)
    print(f'  Output: {base / "NGA30W_SPCNAM01_v2.bin"}')

    # Quick sanity check on the output
    with open(base / 'NGA30W_SPCNAM01_v2.bin', 'rb') as f:
        final = f.read()
    assert len(final) == 15009675, f'Wrong container size: {len(final)}'
    assert final[:8] == b'NUX DFU\x02', 'Wrong container magic'
    print('  Container format: OK')
    print('  Size: OK (15,009,675 bytes)')
    print('  READY TO FLASH')
    print('=' * 60)

    return 0


if __name__ == '__main__':
    sys.exit(main())
