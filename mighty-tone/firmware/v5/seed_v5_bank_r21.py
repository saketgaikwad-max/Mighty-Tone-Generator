#!/usr/bin/env python3
"""
Seed the SPCNAM01 V5 firmware with r21 preset parameters.

r21 changes from r20 — EQ bypass firmware patch; NO capture changes:

FIRMWARE CHANGE (r21):
  mpp_global_eq() in stock_chain_firmware.cpp now checks the NAM preset marker
  byte p[125]==78 before applying speaker EQ.  When a NAM preset is active the
  +6.9 dB @ 82 Hz bass boost (factory bank 0 speaker compensation for NUX stock
  amp models) is skipped.  NAM amp+cab captures are trained for flat playback
  with the cab IR already baked in; the EQ was colouring every capture uniformly.
  Headphones/line-out were already bypassed via settings[6]=1; this brings the
  speaker output into parity for NAM playback.

  ELF SHA-256: 3b19d6ae96a3d0df8f6f1f298344a69a8af77bdb10a77539345ea78633b1dfc6
  Changed bytes vs stock: 148,668 (was 147,978 in r20; +690 bytes in .banktext)
  Reclaimed-code audit: BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS
  Candidate-reference audit: CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS

r26 BANK (seeded via out/r24-build/seed_r24.py): slots 4/5 replaced by piezo→mic acoustic
  captures (hotone_omni_ac.nam, harley_benton_clp5.nam; see ../DOWNLOAD_ACOUSTIC_NAMS.md).
  Those two slots keep the cab active and run the V5 cut EQ (89.8 Hz HP) before NAM.
r27 BANK: electric slots 0-3/6 enable the stock 10-band EQ (type 3) before NAM, pre-tuned for
  the EJ-200CE piezo (eq10 field); acoustic slots 4/5 add Room reverb and calibrated level/out.
  The list below is the r20/r21 history.

CAPTURES: identical to r20 (all 7 slots, all amp+cab, all cab bypassed).
  slot1_Fender_Twin_Reverb_1973.bin   <- Fender Twin '73 609 Clean.nam
  slot2_Dumble_Steel_String_Singer.bin <- Dumble Steel SS Clean Full.nam
  slot3_Dumble_ODS_102.bin            <- DumbleWarm2 - 2x12EVM12L-R121+G12M25-SM57.nam
  slot4_Marshall_JTM45.bin            <- Marshall_JTM45+GainMid.nam
  slot5_Mesa_Boogie_IIC_Plus.bin      <- Mesa Boogie Mark IIC+ - Hi Gain.nam
  slot6_AER_Compact_XL.bin            <- unchanged from r18/r19
  slot7_Vox_AC30.bin                  <- [NST] A clean VOX AC30 + 65Prince 906 1-2.nam

GAIN/LEVEL VALUES: r25 recalibration — all 7 levels updated via probe_r5_levels.py;
  AER out 90→75.  Previous r20 levels had 16.03 dB spread; new spread 0.23 dB.
CAB BYPASS: ALL 7 slots (unchanged from r20).

Usage:
    python3 seed_v5_bank_r21.py [--repackage]

    Without --repackage: patches out/spcnam01-v5-payload.bin and writes
                         out/spcnam01-v5-payload-seeded_r21.bin
    With --repackage:    also repackages the NUX DFU container to
                         out/NGA30W_SPCNAM01_v5_seeded_r21.bin  and copies it
                         to ../NGA30W_SPCNAM01_v5.bin (firmware root)
"""
import hashlib, json, shutil, struct, sys, zlib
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
OUT_SUFFIX = '_r21'

# Unseeded payload: r21 firmware with NAM EQ bypass patch in mpp_global_eq().
# ELF SHA-256: 3b19d6ae96a3d0df8f6f1f298344a69a8af77bdb10a77539345ea78633b1dfc6
V5_PAYLOAD_SHA = '3e1964bf64d3f51bdd9a6bb2c14175f97d2c9ce4f99022b1df8ded14d14e96ce'

# level = preset level byte 84, read by stock 0x6f5c (V5 runs it via 0x6f99):
# table 0x2472c, (level - 50) * 0.24 dB, 0..100 (>= 101 is clamped to 50 by stock).
# out = NAM output control p[32], mpp::tone::gain(): 48 = 0 dB, 0.5 dB/step,
# 0..96; 97+ fails valid() and reverts all six NAM controls to defaults.
# gain = NAM gain control p[27], same 0.5 dB/step scale; 48 = 0 dB, 96 = max.
# r15 levels: slot 0 (Twin) 50→57, slot 4 (Mesa) 34→20.
# r16 gains: slot 3 (JTM45) 48→58, slot 4 (Mesa IIC+) 48→38.
# r17: slot 0 (Twin) level 57→65, slot 4 (Mesa IIC+) gain 38→25.
# r18: slot 5 Fishman→AER: gain 48→35, out 48→90, cab bypassed.
# r25: volume recalibration via probe_r5_levels.py measurement.
#   Pre-master-volume RMS (pre_vol) measured at peak=0.3, master=50:
#     Slot 0 Twin    −18.25 dBFS  |  Slot 3 JTM45   −8.68  |  Slot 6 AC30 −12.73
#     Slot 1 SSS     −17.45       |  Slot 4 Mesa    −6.27  |
#     Slot 2 ODS     −14.34       |  Slot 5 AER     −3.34 (at out=90, overcompensated)
#   Current spread was 16.03 dB.  Target: all slots at −10.0 dBFS.
#   AER out 90→75 (−7.5 dB; out=90 overcompensated acoustic NAM's quiet intrinsic output).
#   New levels: 95, 70, 54, 30, 20, 50, 44 (spread 0.11 dB, beats r8's 0.21 dB).
#   Calibrated from nam_out (raw NAM output before out/level), not pre_vol.
# r27: recalibrated with the eq10 10-band EQ active on electric slots (probe_r5_levels.py, r24 symbols,
#   peak=0.3, master=50). eq10 pass pre_vol: 0 −12.90, 1 −12.70, 2 −13.22, 3 −14.65, 6 −12.57
#   (mean −13.21); acoustic 4 −27.22, 5 −18.02 at level 50 / out 48. All 7 targeted at −13.21 dBFS:
#   levels 95→94, 70→68, 54, 30→36, 44→41; slot 4 level 90 + out 57 (+14.1 dB); slot 5 level 70.
LEVEL_CAP = 90
# cab = p[9] bits 0-5 = IR model 1..34 (SPACE-PLATFORM-REFERENCE.md §5 cab list).
# acoustic_aer: cab bypassed (p[9] = model | 0x40) — amp+cab NAM has cab baked in.
# eq10 = stock 10-band EQ (node 4 type 3) ahead of NAM, ACTIVE, pre-tuned for the EJ-200CE piezo:
#   (Vol, 31, 62, 125, 250, 500, 1k, 2k, 4k, 8k, 16k) -> p[36..46], 50 = 0 dB, 0 / 100 = max cut / boost.
#   Emulated stock 0xe847 after bank recall: Vol 60 = +2.9 dB, band 80 = +5.3 dB, band 20 = -6.0 dB,
#   band 0 = -14.4 dB (non-linear curve); type 3 at all-50 = -0.3 dB.
EQ10_CLEAN = (60, 42, 56, 60, 56, 50, 47, 43, 43, 45, 50)
EQ10_DRIVEN = (60, 42, 56, 60, 56, 50, 47, 43, 40, 42, 50)  # deeper 4k/8k cut against piezo fizz
CAPTURES = [
    dict(slot=0, name='Fender Twin Reverb 1973', label='Twin Reverb 73',
         file='slot1_Fender_Twin_Reverb_1973.bin', character='amp_cab', level=94, out=48, gain=30,
         eq10=EQ10_CLEAN, cab=3),   # r20: Fender Twin '73 609 Clean amp+cab; gear_make=Fender Twin Reverb 73 Silverface
                   #       gain=30; cab BYPASSED (amp+cab capture)
                   # r25: level 80→95 (probe nam_out=−25.45 dBFS, target −14.66; cleanest, needs max boost)
    dict(slot=1, name='Dumble Steel String Singer', label='Dumble SSS',
         file='slot2_Dumble_Steel_String_Singer.bin', character='amp_cab', level=68, out=48, gain=35,
         eq10=EQ10_CLEAN, cab=15),  # r19: gain 48→35 (lush clean SSS character)
                   # MATCH212 — Matchless DC-30 2×12 open-back; ESR=9.1e-5 excellent; gear_type=amp ✓
                   # r25: level 58→70 (probe nam_out=−19.37; intrinsically loud capture at low gain)
    dict(slot=2, name='Dumble ODS #102', label='Dumble ODS 102',
         file='slot3_Dumble_ODS_102.bin', character='amp_cab', level=54, out=48, gain=50,
         eq10=EQ10_DRIVEN, cab=11),  # r19: gain 48→50 (smooth OD channel push)
                   # SLO412 — Soldano SLO-100 4×12; ESR=0.0042; gear_type=amp ✓
                   # r25: level 55→54 (probe nam_out=−15.54; moderate crunch)
    dict(slot=3, name='Marshall JTM 45', label='Marshall JTM45',
         file='slot4_Marshall_JTM45.bin', character='amp_cab', level=36, out=48, gain=60,
         eq10=EQ10_DRIVEN, cab=7),   # r19: gain 58→60 (more crunch breakup)
                   # GB412 — Marshall Greenback 4×12; ESR=0.0074; gear_type=amp ✓
                   # r25: level 55→30 (probe nam_out=−9.88; loud crunch at gain=60)
    # r26: slots 4/5 are piezo→mic acoustic captures (trained on raw piezo input) for the
    #      EJ-200CE undersaddle piezo. Cab ACTIVE (acoustic body IR), cut EQ ahead of NAM.
    #      eq = NAM bass/mid/treble in the r24 stored domain (50 = flat, engine gets v*24/100).
    #      level/out: r27 probe_r5_levels.py calibration (see r27 note above); Room reverb level 18.
    dict(slot=4, name='Hotone OMNI AC', label='Hotone OMNI AC',
         file='hotone_omni_ac.nam', character='acoustic_piezo', level=90, out=57, gain=48,
         eq=(63, 46, 46),   # bass=63→+3 dB (compensates RC input roll-off); mid=46→−1 dB; treble=46→−1 dB
                            # gain=48: 0 dB — near-linear piezo→mic model, NAM gain is only a wet trim
         cab=34),  # TONE3000 tone 74904; A2-Lite ESR 0.0028. M-D45 (Martin D-45 body) factory IR
                   # NOTE: analysis recommends cab bypass (OMNI AC already does the full piezo→acoustic
                   # transform); kept active for user experimentation (try bypassing if sound seems coloured).
    dict(slot=5, name='Harley Benton CLP5 Parlor', label='HB CLP5 Parlor',
         file='harley_benton_clp5.nam', character='acoustic_piezo', level=70, out=48, gain=48,
         eq=(63, 50, 46),   # bass=63→+3 dB (parlor body target lighter, needs more bass); mid=50→flat;
                            # treble=46→−1 dB. gain=48: 0 dB — near-linear piezo→mic model, wet trim only
         cab=33),  # TONE3000 tone 59478, model CLP5; A2-Lite ESR 0.0288. G-J15 (Gibson J-15 body) factory IR
                   # NOTE: analysis recommends cab bypass (CLP5 is already piezo→mic; body IR = double
                   # correction); kept active for user experimentation (try bypassing if sound seems coloured).
    dict(slot=6, name='Vox AC30', label='Vox AC30',
         file='slot7_Vox_AC30.bin', character='amp_cab', level=41, out=48, gain=55,
         eq10=EQ10_CLEAN, cab=18),  # r19: gain 48→55 (class-A overdrive character)
                   # A212 — Vox AC30 2×12 Alnico; ESR=0.0076; gear_type=amp ✓
                   # r25: level 52→44 (probe nam_out=−13.21; moderate clean-crunch)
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
RVB_ROOM = 1                              # p[8] model 1 = Room: Decay P1, Tone P2, Level P3 (no pre-delay)
EQ10_MODEL = 3                            # node 4 type 3 = 10-band: Vol P1, 31 Hz..16 kHz P2..P11
# Stock engine 0x16004 (coeffs 0x15e74) also applies P12 = p[47] as a second +-12 dB level stage
# (table 0x1618c, 50 = 0 dB), so p[47] must stay 50.
# acoustic_piezo: EQ node 4 = V5 type 4 High/Low Cut (cut_eq.cpp / cut_eq_runtime.cpp), placed
# before NAM in the chain. p[36] low cut: 0 off, v → low_hz[v-1] (20 Hz..1 kHz log-scale 12 dB/oct SVF;
# v=33 → ~70 Hz (keep body warmth; 89.8 Hz at v=39 was too aggressive for passive piezo).
# p[37] high cut: 0 = off. p[38..47] unused by type 4, kept at template 50.
CUT_EQ_MODEL = 4
CUT_EQ_ACOUSTIC = (33, 0)  # 70 Hz HP — analysis: preserve body warmth, only kill sub-bass rumble
CHAIN_EQ_PRE_NAM = (0, 1, 2, 4, 3, 5, 6, 7, 8, 9, 10)  # p[89..99]; FX A/B are seeded disabled
RVB_PARAMS_ACOUSTIC_AER = (35, 50, 22, 0) # Room: decay=35 (medium), tone=50, level=22 (~22%)
RVB_PARAMS_ACOUSTIC_PIEZO = (35, 50, 18, 0)  # Room: decay=35 (medium), tone=50, level=18 (~18%)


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


def load_capture_weights(path: Path) -> bytes:
    """Raw 1871-float32 blob from a pre-extracted .bin or an A2-Lite .nam (strict a2_model check)."""
    if path.suffix == '.nam':
        sys.path.insert(0, str(HERE / 'src/tools'))
        from a2_model import extract
        weights = extract(json.loads(path.read_text()))['weights']
        return struct.pack(f'<{NAM_WEIGHTS}f', *weights)
    return path.read_bytes()


def build_effects_for(cap: dict) -> bytes:
    return build_effects(cap['character'], cap['level'], cap['out'], cap['label'],
                         cab=cap['cab'], gain=cap['gain'], eq=cap.get('eq'), eq10=cap.get('eq10'))


def build_effects(character: str, level: int, out: int, label: str,
                  cab: int = 1, gain: int = 48, eq=None, eq10=None) -> bytes:
    """Build the 128-byte live preset (record bytes 128..255) in the Space layout.

    Every byte is written exactly once; the coverage assert catches gaps/overlaps.
    cab  = p[9] bits 0-5: IR model index 1..34. Bypassed (bit 6) for amp+cab captures
           ('amp_cab', 'acoustic_aer'); enabled for 'acoustic_piezo'.
    gain = p[27]: NAM gain 0..96, 48 = 0 dB, 0.5 dB/step.
    eq   = p[28..30]: NAM bass/mid/treble, or None for NAM_DEFAULTS.
    out  = p[32]: NAM output 0..96, 48 = 0 dB.
    eq10 = 'amp_cab' only: (Vol, 31 Hz..16 kHz) -> p[36..46]; enables the 10-band EQ (node 4, type 3)
           ahead of NAM in the chain. None keeps the 6-band EQ bypassed in the stock position.
    'acoustic_piezo' also enables the cut EQ (node 4, type 4) ahead of NAM and the Room reverb.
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
    assert character in ('amp_cab', 'acoustic_aer', 'acoustic_piezo'), character
    bypass_cab = character in ('acoustic_aer', 'amp_cab')  # r20: all amp+cab captures bypass hardware IR
    acoustic_piezo = character == 'acoustic_piezo'
    assert eq10 is None or (character == 'amp_cab' and len(eq10) == 11), f'eq10 {eq10} for {character}'
    eq_pre_nam = acoustic_piezo or eq10 is not None

    # acoustic_aer / acoustic_piezo enable Room reverb; amp_cab leaves it bypassed.
    rvb_enabled = character in ('acoustic_aer', 'acoustic_piezo')
    rvb_params = {'acoustic_aer': RVB_PARAMS_ACOUSTIC_AER,
                  'acoustic_piezo': RVB_PARAMS_ACOUSTIC_PIEZO}.get(character, RVB_PARAMS)

    # Node heads p[0..10]: bits 0-5 model, bit 6 bypass. Node id = header index.
    put(0, [1 | BYPASS])                         # 0  WAH (dummy on Space)
    put(1, [1 | BYPASS])                         # 1  CMP
    put(2, [1 | BYPASS])                         # 2  EFX
    put(3, [1])                                  # 3  AMP = NAM, enabled
    # 4  EQ: cut EQ on (piezo), 10-band on (amp_cab with eq10), else 6-band bypassed
    put(4, [CUT_EQ_MODEL if acoustic_piezo else EQ10_MODEL if eq10 is not None else 1 | BYPASS])
    put(5, [1 | BYPASS])                         # 5  NG
    put(6, [1 | BYPASS])                         # 6  MOD
    put(7, [1 | BYPASS])                         # 7  DLY
    put(8, [RVB_ROOM | (0 if rvb_enabled else BYPASS)])  # 8  RVB Room — enabled for acoustic characters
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
    nam = (gain,) + (tuple(eq) if eq is not None else NAM_DEFAULTS[1:4]) + (NAM_DEFAULTS[4], out)
    assert len(nam) == 6 and nam[4] == 100, f'NAM controls {nam}: mix must be 100'
    assert all(nam[i] <= NAM_LIMITS[i] for i in range(6)), f'NAM controls {nam} exceed {NAM_LIMITS}'
    put(27, nam)
    put(33, AMP_P7_P8)                           # AMP P7-P8 (CC 29-30), stock template
    put(35, [7])                                 # EQ count
    if acoustic_piezo:
        eq_params = CUT_EQ_ACOUSTIC + EQ_FLAT[2:]
    elif eq10 is not None:
        assert all(0 <= v <= 100 for v in eq10), f'eq10 {eq10} out of range 0..100'
        eq_params = tuple(eq10) + EQ_FLAT[11:]
    else:
        eq_params = EQ_FLAT
    put(36, eq_params)                           # EQ P1-P12
    put(48, [2])                                 # NG count
    put(49, [20, 50, 0, 0])                      # NG P1-P4 (bypassed)
    put(53, [4])                                 # MOD count
    put(54, [50, 50, 20, 6, 0, 0])               # MOD P1-P6 (bypassed)
    put(60, [4])                                 # DLY count
    put(61, [50, 50, 50, 6, 0, 0, 0, 0])         # DLY P1-P8 (bypassed)
    put(69, [3])                                 # RVB count
    put(70, rvb_params)                          # RVB P1-P4 (Room: decay, tone, level, unused)
    put(74, [6])                                 # CAB count
    put(75, CAB_PARAMS)                          # CAB P1-P6 (P4 level, P5 low cut, P6 high cut)
    put(81, [2, 50, 50])                         # SR count, SR P1-P2

    assert 0 <= level <= 100
    put(84, [level])                             # preset level, (level - 50) * 0.24 dB

    put(85, [0, 0, 120])                         # delay-time flag, BPM H/L (SysEx 0x03)
    put(88, [0])                                 # route bits
    put(89, CHAIN_EQ_PRE_NAM if eq_pre_nam else CHAIN)  # LINK1-11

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
    captures_dir = Path.home() / 'Guitar/mighty-tone/firmware'
    payload_path = HERE / 'out/spcnam01-v5-payload.bin'
    repackage = '--repackage' in sys.argv

    print('=' * 64)
    print('  SPCNAM01 V5 Bank Seeder — r21')
    print('  r21: EQ bypass firmware patch — same r20 captures, all 7 slots cab BYPASSED')
    print('  mpp_global_eq() now skips speaker EQ when NAM preset marker p[125]==78')
    print('=' * 64)

    payload = bytearray(payload_path.read_bytes())
    sha = hashlib.sha256(bytes(payload)).hexdigest()
    print(f'\n  Input payload SHA-256: {sha[:16]}...')
    assert sha == V5_PAYLOAD_SHA, f'Wrong V5 payload: expected {V5_PAYLOAD_SHA[:16]}, got {sha[:16]}'

    bank_data = payload[BANK_OFFSET:BANK_OFFSET + (BANK_END - BANK)]
    assert all(b == 0xff for b in bank_data), 'Bank region is not empty — refusing to overwrite'

    print('\n[1/3] Building 7 preset records (r20)...\n')
    for cap in CAPTURES:
        weights_path = captures_dir / cap['file']
        if not weights_path.exists():
            raise FileNotFoundError(f'Missing capture: {weights_path}')

        weights = load_capture_weights(weights_path)
        assert len(weights) == NAM_WEIGHT_BYTES, f'{cap["file"]}: expected {NAM_WEIGHT_BYTES} bytes, got {len(weights)}'

        model = build_model_slot(weights)
        effects = build_effects_for(cap)
        extra_fx = build_extra_fx()
        record = build_preset_record(cap['slot'], cap['name'], model, effects, extra_fx)

        ok = validate_against_v5(record, cap['slot'])
        assert ok, f'Slot {cap["slot"]} ({cap["name"]}) fails V5 validation!'

        slot_offset = BANK_OFFSET + cap['slot'] * SLOT_PAIR
        payload[slot_offset:slot_offset + SLOT_RECORD] = record
        payload[slot_offset + SLOT_RECORD:slot_offset + SLOT_PAIR] = record

        notes = []
        if cap['character'] == 'acoustic_piezo': notes.append('← piezo NAM, cab active, cut EQ before NAM')
        note_str = '  ' + ', '.join(notes) if notes else ''
        # Show cab bypass status
        cab_byte = effects[9]
        cab_str = f'0x{cab_byte:02x}'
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
    print('  BANK SEEDED SUCCESSFULLY — r21')
    print(f'  7 NAM captures written to preset slots 0-6 (identical to r20)')
    print(f'  r21 FIRMWARE: mpp_global_eq() bypasses speaker EQ for NAM presets.')
    print(f'    +6.9 dB @ 82 Hz bass boost is now SKIPPED when p[125]==78.')
    print(f'    Speaker output now matches headphones/line-out (both flat for NAM).')
    print(f'  r21: ALL slots use amp+cab captures — cab BYPASSED on all 7 slots.')
    print(f'    Slot 0 (Twin Reverb)  gain=30  level=80  cab BYPASSED (amp+cab)')
    print(f'    Slot 1 (Dumble SSS)   gain=35  level=58  cab BYPASSED (amp+cab)')
    print(f'    Slot 2 (Dumble ODS)   gain=50  level=55  cab BYPASSED (amp+cab)')
    print(f'    Slot 3 (JTM45)        gain=60  level=55  cab BYPASSED (amp+cab)')
    print(f'    Slot 4 (Mesa IIC+)    gain=62  level=55  cab BYPASSED (amp+cab)')
    print(f'    Slot 5 (AER)          gain=35  level=66  cab BYPASSED (unchanged)')
    print(f'    Slot 6 (Vox AC30)     gain=55  level=52  cab BYPASSED (amp+cab)')
    print(f'  Captures sourced from: Guitar/mighty-tone/firmware/')
    if repackage:
        print(f'  Container: out/NGA30W_SPCNAM01_v5_seeded{OUT_SUFFIX}.bin')
        print(f'  Root copy: NGA30W_SPCNAM01_v5.bin')
    else:
        print(f'  Payload ready:   out/spcnam01-v5-payload-seeded{OUT_SUFFIX}.bin')
        print(f'  Run with --repackage to also build the DFU container')
    print('=' * 64)


if __name__ == '__main__':
    sys.exit(main())
