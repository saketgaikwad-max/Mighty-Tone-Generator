#!/usr/bin/env python3
"""
Seed the SPCNAM01 V5 firmware with the original 7 NAM captures.

V5 ships with an empty bank (all 0xFF). This script writes the 7 NAM A2-Lite
captures into the preset bank region so they are immediately available after
flashing, without needing the app to upload them.

The preset record format matches V5's preset_bank.cpp validation exactly:
  - Magic 'NPBI', version 1, slot index, generation 1
  - Model CRC, flags, buffer size, reserved
  - SHA-256, name, effects (128 bytes), model weights (7516 bytes)
  - FX extension block, record CRC, 'DONE' marker

Usage:
    python3 seed_v5_bank.py [--repackage]

    Without --repackage: patches out/spcnam01-v5-payload.bin and writes
                         out/spcnam01-v5-payload-seeded.bin
    With --repackage:    also repackages the NUX DFU container to
                         out/NGA30W_SPCNAM01_v5_seeded.bin
"""
import hashlib, struct, sys, zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
RF = Path.home() / 'Guitar/mighty-tone/research/firmware'

FLASH = 0x30040000
BANK = 0x30384000
BANK_END = 0x303a0000
BANK_OFFSET = BANK - FLASH
SLOT_RECORD = 8192
SLOT_PAIR = 16384

NAM_MAGIC = 0x3241504d     # 'MAP2'
NAM_WEIGHTS = 1871
NAM_WEIGHT_BYTES = NAM_WEIGHTS * 4

PRESET_MAGIC = 0x3142504e  # 'NPBI'
FX_MAGIC = 0x33315846      # 'FX13'
END_MAGIC = 0x454e4f44     # 'DONE'

# Header word 20 is the saved listening flag. Boot recall passes it to
# mpp_bank_resume(); with 0 the model runs but mpp_listen_render never writes
# DMA TX, so the amp is silent until the app arms listening.
LISTEN_FLAG = 1
OUT_SUFFIX = '_r15'

# Unseeded r14 payload: r12/r13 firmware (NAM makeup x2.5, narrowed listen-settle scan, §21)
# plus the fixed factory software global EQ mpp_global_eq and BANKCODE 0x5400 (§23).
# The seeded bank data is unchanged from r13 (§22).
V5_PAYLOAD_SHA = 'bf72f737a3d954f9e172caa3c3bcbc632639ccb660cd563021c3f33b1861bf4e'

# level = preset level byte 84, read by stock 0x6f5c (V5 runs it via 0x6f99):
# table 0x2472c, (level - 50) * 0.24 dB, 0..100 (>= 101 is clamped to 50 by stock).
# out = NAM output control p[32], mpp::tone::gain(): 48 = 0 dB, 0.5 dB per step,
# 0..96; 97+ fails valid() and reverts all six NAM controls to defaults.
# r12: with the firmware NAM makeup x2.5 (+7.96 dB) and each slot's own cab below
# (EQ and reverb bypassed, no global EQ), they bring the full chain
# (NAM -> makeup -> cab IR -> preset level) to -12.4 dBFS RMS before the
# master/route stage: the level of the loudest stock V3.0.4 factory amps (1 and 5,
# out/r5-work/stock-amp*-p0.3-m50.json; median -21.36), for a plucked DI peaking at
# 0.16 FS at the chain input (probe_r5_levels.py peak=0.3). Drive models
# compress, so the match is exact only near that reference level.
# p[84] carries the trim up to LEVEL_CAP; make-up beyond that goes into p[32].
# r14: slots 0 (Twin) 62 -> 50 and 5 (Fishman, now M-D45) 78 -> 66, because the software
# global EQ made both hit mpp_output_protect at master 50 under hard playing (§23.6).
# r15: slot 0 (Twin) 50 -> 57 (too quiet at normal use, 57 avoids limiter under hard playing)
#      slot 4 (Mesa IIC+) 34 -> 20 (still too loud versus other presets on hardware).
# label = preset name p[100..115] (<= 15 ASCII + NUL); name = 64-byte V5 slot name.
LEVEL_CAP = 90
# cab = p[9] bits 0-5 = IR model 1..34 (SPACE-PLATFORM-REFERENCE.md §5 cab list, V5 save ≤ 34).
# All cabs are enabled (no 0x40 bypass bit). Assignments are from §5 amp→cab table.
#   3=TR212  7=GB412  11=SLO412  13=RECT412  15=MATCH212  18=A212 (Vox AC30 2x12)  34=M-D45
CAPTURES = [
    dict(slot=0, name='Fender Twin Reverb 1973', label='Twin Reverb 73',
         file='slot1_Fender_Twin_Reverb_1973.bin', character='clean', level=57, out=48,
         cab=3),   # TR212 — Fender Twin Reverb 2×12 open-back (§5: "Twin Reverb → TR212 (3)")
    dict(slot=1, name='Dumble Steel String Singer', label='Dumble SSS',
         file='slot2_Dumble_Steel_String_Singer.bin', character='clean', level=31, out=48,
         cab=15),  # MATCH212 — Matchless DC-30 2×12 open-back, warm/articulate (r14; was DR112)
    # r13: capture is SLAMMIN_DUMBLE_FORD_OD_SMOOTH_S (r12: CLN_MAIN_S); measured
    # -12.36 dBFS pre-vol at level 51 (VERIFICATION-V5.md §22), so level is unchanged.
    dict(slot=2, name='Dumble ODS #102', label='Dumble ODS 102',
         file='slot3_Dumble_ODS_102.bin', character='crunch', level=51, out=48,
         cab=11),  # SLO412 — Soldano SLO-100 4×12, warm mids, ODS design heritage (r14; was DR112)
    dict(slot=3, name='Marshall JTM 45', label='Marshall JTM45',
         file='slot4_Marshall_JTM45.bin', character='crunch', level=54, out=48,
         cab=7),   # GB412 — Marshall Greenback 4×12 (§5: "Plexi 45 → GB412 (7)")
    dict(slot=4, name='Mesa Boogie Mark IIC+', label='Mesa Mark IIC+',
         file='slot5_Mesa_Boogie_IIC_Plus.bin', character='lead', level=20, out=48,
         cab=13),  # RECT412 — Mesa Rectifier 4×12 V30 (§5: "Dual Rect → RECT412 (13)")
    dict(slot=5, name='Fishman Loudbox Mini', label='Fishman Loudbox',
         file='slot6_Fishman_Loudbox.bin', character='acoustic', level=66, out=48,
         cab=34),  # M-D45 — Martin D-45 acoustic body IR for the acoustic amp (r14; was JZ120)
    dict(slot=6, name='Vox AC30', label='Vox AC30',
         file='slot7_Vox_AC30.bin', character='clean', level=47, out=48,
         cab=18),  # A212 — Vox AC30 2×12 Alnico (§5: "Class A30 → A212 (18)")
]

# Preset byte map: SPACE-PLATFORM-REFERENCE.md §2.1 / rea-global-analysis.md §1.6
# (firmware RE, 128-byte record). Constant and bypassed-block values come from the
# stock V3.0.4 preset template at RAM 0x2000ae48 (crt_SP.bin, init routine 0x714c).
BYPASS = 0x40
NAM_DEFAULTS = (48, 12, 12, 12, 100, 48)  # mpp::tone::defaults(): gain, bass, mid, treble, mix %, out
NAM_LIMITS = (96, 24, 24, 24, 100, 96)    # mpp::tone::valid()
# V5 (r9+) decode()/record() and the NG/NV writer read the marker from the preset
# tail: p[0x7D] 'N', p[0x7E] = 1 (controls only) or 2 (+ record level p[0x7F]).
# Stock firmware, app CCs and BLE never touch 0x7D..0x7F (rea-gaps-report.md §3.1).
NAM_MARKER = 78
AMP_P7_P8 = (50, 50)                      # p[33..34]: template 0x2000ae48 and all 7 factory presets
CAB_PARAMS = (0, 0, 50, 50, 0, 100)       # p[75..80]: stock factory presets 0, 3, 4, 5
CHAIN = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10)  # p[89..99]; node 3 (NAM) at position 3
# p[116..127]: all 7 stock factory presets, except p[125..126] = NAM marker 'N', 1.
# p[127] keeps the factory 7; it is read as the record level only when p[126] == 2.
TAIL = (1, 0, 0, 1, 2, 77, 0, 0, 0, NAM_MARKER, 1, 7)
EQ_FLAT = (50,) * 12                      # p[36..47]: stock template 0x2000ae48 (6-band, all 0 dB)
RVB_PARAMS = (50, 50, 50, 0)              # p[70..73]: stock template 0x2000ae48


def crc32(data):
    c = 0xffffffff
    for b in data:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ (0xedb88320 if c & 1 else 0)
    return c ^ 0xffffffff


def build_model_slot(weights_data: bytes) -> bytes:
    assert len(weights_data) == NAM_WEIGHT_BYTES
    crc = crc32(weights_data)
    header = struct.pack('<8I',
        NAM_MAGIC, 1, 48000, NAM_WEIGHTS, NAM_WEIGHT_BYTES, crc, 1, 0)
    padding = b'\xff' * (SLOT_RECORD - 32 - NAM_WEIGHT_BYTES)
    return header + weights_data + padding


def build_effects(character: str, level: int, out: int, label: str, cab: int = 1) -> bytes:
    """Build the 128-byte live preset (record bytes 128..255) in the Space layout.

    Every byte is written exactly once; the coverage assert catches gaps/overlaps.
    cab = p[9] bits 0-5: IR model index 1..34, always enabled (no bypass bit).
    """
    e = bytearray(128)
    written = set()

    def put(at, values):
        for i, v in enumerate(values):
            assert at + i not in written, f'p[{at + i}] written twice'
            assert 0 <= v <= 127, f'p[{at + i}] = {v} > 0x7f'
            written.add(at + i)
            e[at + i] = v

    # Node heads p[0..10]: bits 0-5 model, bit 6 bypass. Node id = header index.
    put(0, [1 | BYPASS])                         # 0  WAH (dummy on Space)
    put(1, [1 | BYPASS])                         # 1  CMP
    put(2, [1 | BYPASS])                         # 2  EFX
    put(3, [1])                                  # 3  AMP = NAM, enabled
    put(4, [1 | BYPASS])                         # 4  EQ 6-band, bypassed (template)
    put(5, [1 | BYPASS])                         # 5  NG
    put(6, [1 | BYPASS])                         # 6  MOD
    put(7, [1 | BYPASS])                         # 7  DLY
    put(8, [1 | BYPASS])                         # 8  RVB Room, bypassed (template)
    # 9 CAB — slot-specific IR model, always enabled (no bypass flag). Valid range 1..34.
    # model 0 fails valid_effects, so cab must be >= 1. Never set 0x40 on any slot.
    assert 1 <= cab <= 34, f'cab model {cab} out of range 1..34'
    put(9, [cab])
    put(10, [1 | BYPASS])                        # 10 SR (tail)

    put(11, [2, 50, 0])                          # WAH count, WAH P1-P2
    put(14, [2])                                 # CMP count
    put(15, [81, 20, 0, 0])                      # CMP P1-P4 (bypassed)
    put(19, [2])                                 # EFX count
    put(20, [90, 50, 50, 0, 0, 0])               # EFX P1-P6 (bypassed)
    put(26, [7])                                 # AMP count
    assert 0 <= out <= NAM_LIMITS[5]
    put(27, NAM_DEFAULTS[:5] + (out,))           # NAM gain, bass, mid, treble, mix, out
    put(33, AMP_P7_P8)                           # AMP P7-P8 (CC 29-30), stock template
    put(35, [7])                                 # EQ count
    put(36, EQ_FLAT)                             # EQ P1-P12
    put(48, [2])                                 # NG count
    put(49, [20, 50, 0, 0])                      # NG P1-P4 (bypassed)
    put(53, [4])                                 # MOD count
    put(54, [50, 50, 20, 6, 0, 0])               # MOD P1-P6 (bypassed)
    put(60, [4])                                 # DLY count
    put(61, [50, 50, 50, 6, 0, 0, 0, 0])         # DLY P1-P8 (bypassed)
    put(69, [3])                                 # RVB count
    put(70, RVB_PARAMS)                          # RVB P1-P4
    put(74, [6])                                 # CAB count
    put(75, CAB_PARAMS)                          # CAB P1-P6 (P4 level, P5 low cut, P6 high cut)
    put(81, [2, 50, 50])                         # SR count, SR P1-P2

    assert 0 <= level <= 100
    put(84, [level])                             # preset level, (level - 50) * 0.24 dB

    put(85, [0, 0, 120])                         # delay-time flag, BPM H/L (SysEx 0x03)
    put(88, [0])                                 # route bits
    put(89, CHAIN)                               # LINK1-11

    name = label.encode('ascii')
    assert 0 < len(name) <= 15 and all(32 <= c < 127 for c in name)
    put(100, list(name) + [0] * (16 - len(name)))  # preset name, NUL padded
    put(116, TAIL)

    assert written == set(range(128)), f'unwritten bytes: {sorted(set(range(128)) - written)}'
    return bytes(e)


def build_extra_fx() -> bytes:
    return bytes([
        1, 0, 2, 12, 100, 30, 50, 0, 50, 50, 0, 0, 0, 0, 0, 0,
        2, 0, 3, 12, 100, 30, 50, 0, 50, 50, 0, 0, 0, 0, 0, 0,
    ])


def build_preset_record(slot: int, name: str, model_slot: bytes,
                        effects: bytes, extra_fx: bytes) -> bytes:
    assert len(model_slot) == SLOT_RECORD
    assert len(effects) == 128
    assert len(extra_fx) == 32

    record = bytearray(b'\xff' * SLOT_RECORD)
    model_crc = crc32(model_slot)
    model_sha = hashlib.sha256(model_slot).digest()

    struct.pack_into('<8I', record, 0,
        PRESET_MAGIC, 1, slot, 1, model_crc, LISTEN_FLAG, 8, 0)

    record[32:64] = model_sha

    name_bytes = name.encode('ascii')[:63]
    record[64:64 + len(name_bytes)] = name_bytes
    record[64 + len(name_bytes)] = 0
    for i in range(64 + len(name_bytes) + 1, 128):
        record[i] = 0

    record[128:256] = effects
    record[256:256 + 7516] = model_slot[:7516]

    struct.pack_into('<I', record, 7808, FX_MAGIC)
    record[7812:7844] = extra_fx

    record_crc = crc32(bytes(record[:8184]))
    struct.pack_into('<II', record, 8184, record_crc, END_MAGIC)

    return bytes(record)


def validate_against_v5(record: bytes, slot: int) -> bool:
    """Replicate V5's Bank::valid() check exactly."""
    def w(off): return struct.unpack_from('<I', record, off)[0]

    if w(0) != PRESET_MAGIC: return False
    if w(4) != 1: return False
    if w(8) != slot: return False
    if not w(12): return False
    if w(20) != LISTEN_FLAG: return False
    if w(24) not in (8, 16, 32): return False
    if w(28) != 0: return False
    if w(8188) != END_MAGIC: return False
    if w(8184) != crc32(record[:8184]): return False

    p = record[128:256]
    for i in range(128):
        if p[i] > 127: return False
    ids = [1, 2, 4, 5, 6, 7, 8, 9]
    maxv = [3, 13, 4, 1, 13, 5, 6, 34]
    for i in range(8):
        v = p[ids[i]] & 63
        if v == 0 or v > maxv[i]: return False
    if not (p[3] & 63): return False

    mask = 0
    for i in range(90, 99):
        if p[i] < 1 or p[i] > 9 or (mask & (1 << p[i])):
            return False
        mask |= 1 << p[i]

    starts = [15, 20, 36, 49, 54, 61, 70, 75]
    sizes = [4, 6, 12, 4, 6, 8, 4, 6]
    for j in range(8):
        for i in range(sizes[j]):
            if p[starts[j] + i] > 100: return False

    # mpp::tone::decode(): without these the six NAM controls fall back to defaults.
    if p[0x7D] != NAM_MARKER or p[0x7E] not in (1, 2): return False
    if any(p[27 + i] > NAM_LIMITS[i] for i in range(6)): return False
    if p[89] != 0 or p[99] != 10: return False

    name = record[64:128]
    end = False
    for i in range(64):
        if name[i] == 0:
            end = True
        elif end or name[i] < 32 or name[i] == 127:
            return False
    if not end or not name[0]: return False

    header = [0x3241504d, 1, 48000, 1871, 7484]
    for i in range(5):
        if w(256 + 4 * i) != header[i]: return False
    if w(256 + 24) != 1 or w(256 + 28) != 0: return False
    if w(256 + 20) != crc32(record[256 + 32:256 + 32 + 7484]): return False

    return True


def main():
    captures_dir = Path.home() / 'Guitar/mighty-tone/research/nam-captures/extracted'
    payload_path = HERE / 'out/spcnam01-v5-payload.bin'
    repackage = '--repackage' in sys.argv

    print('=' * 64)
    print('  SPCNAM01 V5 Bank Seeder')
    print('  Restoring the original 7 NAM captures into V5 firmware')
    print('=' * 64)

    payload = bytearray(payload_path.read_bytes())
    sha = hashlib.sha256(bytes(payload)).hexdigest()
    print(f'\n  Input payload SHA-256: {sha[:16]}...')
    assert sha == V5_PAYLOAD_SHA, f'Wrong V5 payload: expected {V5_PAYLOAD_SHA[:16]}, got {sha[:16]}'

    bank_data = payload[BANK_OFFSET:BANK_OFFSET + (BANK_END - BANK)]
    assert all(b == 0xff for b in bank_data), 'Bank region is not empty — refusing to overwrite'

    print('\n[1/3] Building 7 preset records...\n')
    for cap in CAPTURES:
        weights_path = captures_dir / cap['file']
        if not weights_path.exists():
            raise FileNotFoundError(f'Missing capture: {weights_path}')

        weights = weights_path.read_bytes()
        assert len(weights) == NAM_WEIGHT_BYTES, f'{cap["file"]}: expected {NAM_WEIGHT_BYTES} bytes, got {len(weights)}'

        model = build_model_slot(weights)
        effects = build_effects(cap['character'], cap['level'], cap['out'], cap['label'],
                                cab=cap['cab'])
        extra_fx = build_extra_fx()
        record = build_preset_record(cap['slot'], cap['name'], model, effects, extra_fx)

        ok = validate_against_v5(record, cap['slot'])
        assert ok, f'Slot {cap["slot"]} ({cap["name"]}) fails V5 validation!'

        slot_offset = BANK_OFFSET + cap['slot'] * SLOT_PAIR
        payload[slot_offset:slot_offset + SLOT_RECORD] = record
        payload[slot_offset + SLOT_RECORD:slot_offset + SLOT_PAIR] = record

        print(f'  Slot {cap["slot"]}: ✓ {cap["name"]:30s} [{cap["character"]:8s}]  '
              f'level={cap["level"]:3d} ({(cap["level"] - 50) * 0.24:+.2f} dB)  '
              f'out={cap["out"]:2d} ({(cap["out"] - 48) * 0.5:+.1f} dB)  '
              f'cab={cap["cab"]:2d} (p[9]=0x{cap["cab"]:02x})  '
              f'model={crc32(model):#010x}  record={crc32(record[:8184]):#010x}')

    print('\n[2/3] Verifying all 7 preset records...\n')
    for i in range(7):
        offset = BANK_OFFSET + i * SLOT_PAIR
        rec = payload[offset:offset + SLOT_RECORD]
        backup = payload[offset + SLOT_RECORD:offset + SLOT_PAIR]

        magic = struct.unpack_from('<I', rec, 0)[0]
        end = struct.unpack_from('<I', rec, 8188)[0]
        stored_crc = struct.unpack_from('<I', rec, 8184)[0]
        computed_crc = crc32(rec[:8184])
        name = rec[64:128].split(b'\0')[0].decode('ascii', errors='replace')

        crc_ok = stored_crc == computed_crc
        magic_ok = magic == PRESET_MAGIC
        end_ok = end == END_MAGIC
        backup_ok = rec == backup
        v5_ok = validate_against_v5(bytes(rec), i)

        status = '✓' if all([crc_ok, magic_ok, end_ok, backup_ok, v5_ok]) else '✗'
        print(f'  Slot {i}: {status} | {name:30s} | '
              f'magic={"OK" if magic_ok else "FAIL"} '
              f'crc={"OK" if crc_ok else "FAIL"} '
              f'end={"OK" if end_ok else "FAIL"} '
              f'backup={"OK" if backup_ok else "FAIL"} '
              f'v5={"OK" if v5_ok else "FAIL"}')

    seeded = bytes(payload)
    seeded_sha = hashlib.sha256(seeded).hexdigest()
    out_payload = HERE / f'out/spcnam01-v5-payload-seeded{OUT_SUFFIX}.bin'
    out_payload.write_bytes(seeded)

    print(f'\n[3/3] Writing seeded payload...')
    print(f'  Output: {out_payload}')
    print(f'  SHA-256: {seeded_sha[:16]}...')

    if repackage:
        print('\n[4/4] Repackaging NUX DFU container...')
        stock_container = RF / 'mighty-space/Firmware_NUX_MightySpace_MacOS_V3.0.4/NGA30W_V3.0.4.bin'
        sys.path.insert(0, str(RF))
        from space_patcher import NuxContainer

        container = NuxContainer(stock_container)
        container.write_payload(seeded)
        extracted = container.extract_payload()
        assert extracted == seeded, 'Payload round-trip failed'

        out_container = HERE / f'out/NGA30W_SPCNAM01_v5_seeded{OUT_SUFFIX}.bin'
        container.save(out_container)
        container_sha = hashlib.sha256(out_container.read_bytes()).hexdigest()
        print(f'  Output: {out_container}')
        print(f'  Container SHA-256: {container_sha[:16]}...')
        final_size = out_container.stat().st_size
        assert final_size == 15009675, f'Wrong container size: {final_size}'

    print('\n' + '=' * 64)
    print('  BANK SEEDED SUCCESSFULLY')
    print(f'  7 NAM captures written to preset slots 0-6')
    if repackage:
        print(f'  Container ready: out/NGA30W_SPCNAM01_v5_seeded{OUT_SUFFIX}.bin')
    else:
        print(f'  Payload ready:   out/spcnam01-v5-payload-seeded.bin')
        print(f'  Run with --repackage to also build the DFU container')
    print('=' * 64)


if __name__ == '__main__':
    sys.exit(main())
