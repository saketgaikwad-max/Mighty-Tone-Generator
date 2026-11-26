#!/usr/bin/env python3
"""
Seed the SPCNAM01 V5 firmware with r19 preset parameter changes.

r19 changes from r18 — sound engineering audit corrections:

FINDINGS FROM AUDIT:
  1. All 7 captures are amp-only (gear_type="amp") EXCEPT slot 5 (AER, amp+cab).
     No double-cabbing issue for slots 0-4, 6 — cab blocks stay active.
  2. Slot 4 (Mesa Mark IIC+): NAM metadata reveals gear_make="Ibanez TS9 Tube
     Screamer" across ALL files in the Mesa zip (upload metadata error on TONE3000).
     The model IS a Tube Screamer capture, not a Mesa amp.  r19 applies gain=62
     to get maximum drive character from the TS9 through the Mesa Rectifier cab
     and raises level to 55 for consistent loudness matching.  The correct fix is
     to source an authentic Mesa Mark IIC+ capture; flag for follow-up.
  3. Global software EQ (+6.9 dB @ 82 Hz, mean +3 dB) is applied AFTER the full
     chain (after NAM, cab, preset level) as speaker-compensation for the Space's
     12W built-in speaker.  It uses fixed factory-bank-0 coefficients regardless
     of app settings.  This EQ is appropriate for the hardware speaker path and
     applies equally to all presets; not a per-capture bug.
  4. kNamMakeupGain = 2.5f (+7.96 dB) is applied inline after NAM output and
     before the cab/chain stages.  This is a fixed wet makeup and cannot be
     tuned per-preset; it is correct and unchanged.

GAIN CORRECTIONS (p[27], 0.5 dB/step, 48 = 0 dB):
  - Slot 0 Fender Twin:   48 → 30  (clean bell character — was driving into mild crunch)
  - Slot 1 Dumble SSS:    48 → 35  (lush clean — capture trained at low input level)
  - Slot 2 Dumble ODS:    48 → 50  (smooth OD channel — slight push)
  - Slot 3 JTM45:         58 → 60  (bluesy crunch — small push into more breakup)
  - Slot 4 Mesa (TS9!):   25 → 62  (TS9 capture: gain was absurdly low; push into drive)
  - Slot 5 AER:           35 → 35  (unchanged — acoustic stays clean)
  - Slot 6 Vox AC30:      48 → 55  (class-A overdrive character — was too clean)

LEVEL CORRECTIONS (p[84], (level-50)*0.24 dB):
  - Slot 0 Fender Twin:   65 → 80  (+7.20 dB vs ref; was +3.60; capture loudness -27.97 dBFS)
  - Slot 1 Dumble SSS:    31 → 58  (+1.92 dB vs ref; was -4.56; suspiciously low)
  - Slot 2 Dumble ODS:    51 → 55  (+1.20 dB vs ref; was +0.24)
  - Slot 3 JTM45:         54 → 55  (+1.20 dB vs ref; was +0.96; keep)
  - Slot 4 Mesa (TS9!):   20 → 55  (+1.20 dB vs ref; was -7.20; now level-matched)
  - Slot 5 AER:           66 → 66  (unchanged)
  - Slot 6 Vox AC30:      47 → 52  (+0.48 dB vs ref; was -0.72; slight raise)

CAB ASSIGNMENTS: unchanged from r18. All amp-only captures use hardware cab IR.
  Slot 5 AER remains bypassed (amp+cab capture).

The unseeded payload (spcnam01-v5-payload.bin) is the same firmware binary as
r14/r15/r16/r17/r18.

Usage:
    python3 seed_v5_bank_r19.py [--repackage]

    Without --repackage: patches out/spcnam01-v5-payload.bin and writes
                         out/spcnam01-v5-payload-seeded_r19.bin
    With --repackage:    also repackages the NUX DFU container to
                         out/NGA30W_SPCNAM01_v5_seeded_r19.bin  and copies it
                         to ../NGA30W_SPCNAM01_v5.bin (firmware root)
"""
import hashlib, shutil, struct, sys, zlib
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
OUT_SUFFIX = '_r19'

# Unseeded payload: same firmware binary as r14/r15/r16/r17.
V5_PAYLOAD_SHA = 'bf72f737a3d954f9e172caa3c3bcbc632639ccb660cd563021c3f33b1861bf4e'

# level = preset level byte 84, read by stock 0x6f5c (V5 runs it via 0x6f99):
# table 0x2472c, (level - 50) * 0.24 dB, 0..100 (>= 101 is clamped to 50 by stock).
# out = NAM output control p[32], mpp::tone::gain(): 48 = 0 dB, 0.5 dB/step,
# 0..96; 97+ fails valid() and reverts all six NAM controls to defaults.
# gain = NAM gain control p[27], same 0.5 dB/step scale; 48 = 0 dB, 96 = max.
# r15 levels: slot 0 (Twin) 50→57, slot 4 (Mesa) 34→20.
# r16 gains: slot 3 (JTM45) 48→58, slot 4 (Mesa IIC+) 48→38.
# r17: slot 0 (Twin) level 57→65, slot 4 (Mesa IIC+) gain 38→25.
# r18: slot 5 Fishman→AER: gain 48→35, out 48→90, cab bypassed.
LEVEL_CAP = 90
# cab = p[9] bits 0-5 = IR model 1..34 (SPACE-PLATFORM-REFERENCE.md §5 cab list).
# acoustic_aer: cab bypassed (p[9] = model | 0x40) — amp+cab NAM has cab baked in.
CAPTURES = [
    dict(slot=0, name='Fender Twin Reverb 1973', label='Twin Reverb 73',
         file='slot1_Fender_Twin_Reverb_1973.bin', character='clean', level=80, out=48, gain=30,
         cab=3),   # r19: gain 48→30 (clean bell character, training gain=0.011 very low DI)
                   #       level 65→80 (+7.2 dB; capture loudness -27.97 dBFS — quiet capture)
                   # TR212 — Fender Twin Reverb 2×12 open-back; gear_type=amp ✓
    dict(slot=1, name='Dumble Steel String Singer', label='Dumble SSS',
         file='slot2_Dumble_Steel_String_Singer.bin', character='clean', level=58, out=48, gain=35,
         cab=15),  # r19: gain 48→35 (lush clean SSS character), level 31→58 (+1.92 dB)
                   # MATCH212 — Matchless DC-30 2×12 open-back; ESR=9.1e-5 excellent; gear_type=amp ✓
    dict(slot=2, name='Dumble ODS #102', label='Dumble ODS 102',
         file='slot3_Dumble_ODS_102.bin', character='crunch', level=55, out=48, gain=50,
         cab=11),  # r19: gain 48→50 (smooth OD channel push), level 51→55
                   # SLO412 — Soldano SLO-100 4×12; ESR=0.0042; gear_type=amp ✓
    dict(slot=3, name='Marshall JTM 45', label='Marshall JTM45',
         file='slot4_Marshall_JTM45.bin', character='crunch', level=55, out=48, gain=60,
         cab=7),   # r19: gain 58→60 (more crunch breakup), level 54→55
                   # GB412 — Marshall Greenback 4×12; ESR=0.0074; gear_type=amp ✓
    dict(slot=4, name='Mesa Boogie Mark IIC+', label='Mesa Mark IIC+',
         file='slot5_Mesa_Boogie_IIC_Plus.bin', character='lead', level=55, out=48, gain=62,
         cab=13),  # r19: gain 25→62 (TS9 capture at drive; NAM metadata=Ibanez TS9 — WRONG MODEL)
                   #       level 20→55; RECT412 — Mesa Rectifier 4×12
                   # *** AUDIT FLAG: slot5_Mesa_Boogie_IIC_Plus.bin is an Ibanez TS9 Tube Screamer
                   # *** capture (gear_make="Ibanez TS9 Tube Screamer" in ALL Mesa zip files).
                   # *** Needs replacement with authentic Mesa Mark IIC+ capture. ***
    dict(slot=5, name='AER Compact XL', label='AER Compact XL',
         file='slot6_AER_Compact_XL.bin', character='acoustic_aer', level=66, out=90, gain=35,
         cab=1),   # r18/r19 unchanged: amp+cab NAM — cab bypassed (p[9]=0x41); ESR=0.0015
    dict(slot=6, name='Vox AC30', label='Vox AC30',
         file='slot7_Vox_AC30.bin', character='clean', level=52, out=48, gain=55,
         cab=18),  # r19: gain 48→55 (class-A overdrive character), level 47→52
                   # A212 — Vox AC30 2×12 Alnico; ESR=0.0076; gear_type=amp ✓
]

# Preset byte map: SPACE-PLATFORM-REFERENCE.md §2.1 / rea-global-analysis.md §1.6
# (firmware RE, 128-byte record). Constant and bypassed-block values come from the
# stock V3.0.4 preset template at RAM 0x2000ae48 (crt_SP.bin, init routine 0x714c).
BYPASS = 0x40
NAM_DEFAULTS = (48, 12, 12, 12, 100, 48)  # mpp::tone::defaults(): gain, bass, mid, treble, mix%, out
NAM_LIMITS = (96, 24, 24, 24, 100, 96)    # mpp::tone::valid()
# V5 (r9+) decode()/record() and the NG/NV writer read the marker from the preset
# tail: p[0x7D] 'N', p[0x7E] = 1 (controls only) or 2 (+ record level p[0x7F]).
NAM_MARKER = 78
AMP_P7_P8 = (50, 50)                      # p[33..34]: template 0x2000ae48 and all 7 factory presets
CAB_PARAMS = (0, 0, 50, 50, 0, 100)       # p[75..80]: stock factory presets 0, 3, 4, 5
CHAIN = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10)  # p[89..99]; node 3 (NAM) at position 3
# p[116..127]: all 7 stock factory presets, except p[125..126] = NAM marker 'N', 1.
TAIL = (1, 0, 0, 1, 2, 77, 0, 0, 0, NAM_MARKER, 1, 7)
EQ_FLAT = (50,) * 12                      # p[36..47]: stock template 0x2000ae48 (6-band, all 0 dB)
RVB_PARAMS = (50, 50, 50, 0)              # p[70..73]: stock template 0x2000ae48
RVB_PARAMS_ACOUSTIC_AER = (35, 50, 22, 0) # decay=35 (medium), pre=50, mix=22 (~22%)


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


def build_effects(character: str, level: int, out: int, label: str,
                  cab: int = 1, gain: int = 48) -> bytes:
    """Build the 128-byte live preset (record bytes 128..255) in the Space layout.

    Every byte is written exactly once; the coverage assert catches gaps/overlaps.
    cab  = p[9] bits 0-5: IR model index 1..34, always enabled (no bypass bit)
           EXCEPT for character='acoustic_aer' where cab is bypassed (amp+cab NAM).
    gain = p[27]: NAM gain 0..96, 48 = 0 dB, 0.5 dB/step.
    out  = p[32]: NAM output 0..96, 48 = 0 dB.
    """
    e = bytearray(128)
    written = set()

    def put(at, values):
        for i, v in enumerate(values):
            assert at + i not in written, f'p[{at + i}] written twice'
            assert 0 <= v <= 127, f'p[{at + i}] = {v} > 0x7f'
            written.add(at + i)
            e[at + i] = v

    # r18: acoustic_aer bypasses the hardware cab IR — the AER capture already
    # has the cab/speaker response baked in (gear_type="amp_cab").
    # Per SPACE-PLATFORM-REFERENCE.md §5: "bypass node 9 (CC 9 | 0x40) for amp+cab".
    bypass_cab = (character == 'acoustic_aer')

    # acoustic_aer enables reverb; all other characters leave it bypassed.
    rvb_enabled = (character == 'acoustic_aer')
    rvb_params = RVB_PARAMS_ACOUSTIC_AER if rvb_enabled else RVB_PARAMS

    # Node heads p[0..10]: bits 0-5 model, bit 6 bypass. Node id = header index.
    put(0, [1 | BYPASS])                         # 0  WAH (dummy on Space)
    put(1, [1 | BYPASS])                         # 1  CMP
    put(2, [1 | BYPASS])                         # 2  EFX
    put(3, [1])                                  # 3  AMP = NAM, enabled
    put(4, [1 | BYPASS])                         # 4  EQ 6-band, bypassed (template)
    put(5, [1 | BYPASS])                         # 5  NG
    put(6, [1 | BYPASS])                         # 6  MOD
    put(7, [1 | BYPASS])                         # 7  DLY
    put(8, [1 | (0 if rvb_enabled else BYPASS)]) # 8  RVB Room — enabled for acoustic_aer
    # 9 CAB — slot-specific IR model. For amp+cab NAM, bypass bit set (0x40).
    # Validator strips bit 6 and checks model 1..34. p[9]=1|0x40=0x41 passes.
    assert 1 <= cab <= 34, f'cab model {cab} out of range 1..34'
    put(9, [cab | (BYPASS if bypass_cab else 0)])
    put(10, [1 | BYPASS])                        # 10 SR (tail)

    put(11, [2, 50, 0])                          # WAH count, WAH P1-P2
    put(14, [2])                                 # CMP count
    put(15, [81, 20, 0, 0])                      # CMP P1-P4 (bypassed)
    put(19, [2])                                 # EFX count
    put(20, [90, 50, 50, 0, 0, 0])               # EFX P1-P6 (bypassed)
    put(26, [7])                                 # AMP count
    assert 0 <= gain <= NAM_LIMITS[0], f'gain {gain} out of range 0..{NAM_LIMITS[0]}'
    assert 0 <= out <= NAM_LIMITS[5], f'out {out} out of range 0..{NAM_LIMITS[5]}'
    # p[27..32]: NAM gain, bass, mid, treble, mix%, out
    put(27, (gain,) + NAM_DEFAULTS[1:5] + (out,))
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
    put(70, rvb_params)                          # RVB P1-P4 (decay, pre-delay, mix, type)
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
    print('  SPCNAM01 V5 Bank Seeder — r19')
    print('  r19: Sound engineering audit — gain/level corrections all 7 slots')
    print('  CRITICAL: Mesa slot is an Ibanez TS9 capture (not Mesa amp!)')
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
                                cab=cap['cab'], gain=cap['gain'])
        extra_fx = build_extra_fx()
        record = build_preset_record(cap['slot'], cap['name'], model, effects, extra_fx)

        ok = validate_against_v5(record, cap['slot'])
        assert ok, f'Slot {cap["slot"]} ({cap["name"]}) fails V5 validation!'

        slot_offset = BANK_OFFSET + cap['slot'] * SLOT_PAIR
        payload[slot_offset:slot_offset + SLOT_RECORD] = record
        payload[slot_offset + SLOT_RECORD:slot_offset + SLOT_PAIR] = record

        notes = []
        if cap['slot'] == 4: notes.append('← AUDIT: TS9 Tube Screamer capture (not Mesa amp!)')
        if cap['slot'] == 5: notes.append('← amp+cab NAM, cab bypassed')
        note_str = '  ' + ', '.join(notes) if notes else ''
        # Show cab bypass status
        cab_byte = cap['cab'] | (BYPASS if cap['character'] == 'acoustic_aer' else 0)
        cab_str = f'0x{cab_byte:02x}' if cap['character'] == 'acoustic_aer' else f'{cap["cab"]:2d}'
        print(f'  Slot {cap["slot"]}: ✓ {cap["name"]:30s} [{cap["character"]:12s}]  '
              f'gain={cap["gain"]:2d}  '
              f'level={cap["level"]:3d} ({(cap["level"] - 50) * 0.24:+.2f} dB)  '
              f'out={cap["out"]:2d}  cab={cab_str}  '
              f'model={crc32(model):#010x}  record={crc32(record[:8184]):#010x}{note_str}')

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
        cab_head = rec[128 + 9]  # p[9] = CAB head byte

        crc_ok = stored_crc == computed_crc
        magic_ok = magic == PRESET_MAGIC
        end_ok = end == END_MAGIC
        backup_ok = rec == backup
        v5_ok = validate_against_v5(bytes(rec), i)
        cab_bypassed = bool(cab_head & 0x40)

        status = '✓' if all([crc_ok, magic_ok, end_ok, backup_ok, v5_ok]) else '✗'
        cab_note = ' [cab bypassed]' if cab_bypassed else ''
        print(f'  Slot {i}: {status} | {name:30s} | '
              f'magic={"OK" if magic_ok else "FAIL"} '
              f'crc={"OK" if crc_ok else "FAIL"} '
              f'end={"OK" if end_ok else "FAIL"} '
              f'backup={"OK" if backup_ok else "FAIL"} '
              f'v5={"OK" if v5_ok else "FAIL"}'
              f'{cab_note}')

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
        print(f'  Container SHA-256: {container_sha}')
        final_size = out_container.stat().st_size
        assert final_size == 15009675, f'Wrong container size: {final_size}'

        # Copy to firmware root as the canonical v5 release
        root_copy = HERE.parent / 'NGA30W_SPCNAM01_v5.bin'
        shutil.copy2(out_container, root_copy)
        print(f'\n  Copied to: {root_copy}')
        print(f'  Root SHA-256: {hashlib.sha256(root_copy.read_bytes()).hexdigest()}')

    print('\n' + '=' * 64)
    print('  BANK SEEDED SUCCESSFULLY — r19')
    print(f'  7 NAM captures written to preset slots 0-6')
    print(f'  r19 gain/level corrections (sound engineering audit):')
    print(f'    Slot 0 (Twin Reverb)  gain 48→30  level 65→80  (+7.20 dB vs ref)')
    print(f'    Slot 1 (Dumble SSS)   gain 48→35  level 31→58  (+1.92 dB vs ref)')
    print(f'    Slot 2 (Dumble ODS)   gain 48→50  level 51→55  (+1.20 dB vs ref)')
    print(f'    Slot 3 (JTM45)        gain 58→60  level 54→55  (+1.20 dB vs ref)')
    print(f'    Slot 4 (Mesa/TS9!)    gain 25→62  level 20→55  (+1.20 dB vs ref)')
    print(f'    Slot 5 (AER)          gain 35=35  level 66=66  cab BYPASSED (amp+cab)')
    print(f'    Slot 6 (Vox AC30)     gain 48→55  level 47→52  (+0.48 dB vs ref)')
    print(f'  CRITICAL: Slot 4 capture is an Ibanez TS9 Tube Screamer, not Mesa amp.')
    print(f'  Replace slot5_Mesa_Boogie_IIC_Plus.bin with authentic Mesa capture.')
    if repackage:
        print(f'  Container: out/NGA30W_SPCNAM01_v5_seeded{OUT_SUFFIX}.bin')
        print(f'  Root copy: NGA30W_SPCNAM01_v5.bin')
    else:
        print(f'  Payload ready:   out/spcnam01-v5-payload-seeded{OUT_SUFFIX}.bin')
        print(f'  Run with --repackage to also build the DFU container')
    print('=' * 64)


if __name__ == '__main__':
    sys.exit(main())
