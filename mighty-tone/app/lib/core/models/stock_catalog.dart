// GENERATED from knowledge/device/mighty-space.json
// DO NOT edit by hand — run `tools/gen_stock_catalog.dart` to regenerate.
//
// Source: mighty-space.json (extracted from mightier_amp MIT (c) 2020-2021
// Dian Iliev "Tuntorius"). See byteMap and CC table in
// SPACE-PLATFORM-REFERENCE.md §1.7 and §2.1.

// ignore_for_file: lines_longer_than_80_chars

/// Parameter descriptor for one knob/switch of a stock NUX effect model.
///
/// [byteIndex] is the byte position in the 128-byte preset record (§2.1).
/// [cc] is the MIDI CC number that sets this parameter live (§1.7).
/// [min] and [max] are the stock firmware ranges (0–100 for most).
/// V5 NAM control range enforcement (CC 23–28, §1.6.6) is performed by
/// [Preset.toBytes] and must NOT be widened here.
class StockParam {
  final String key;
  final String label;
  final int byteIndex;
  final int cc;
  final int defaultValue;
  final int min;
  final int max;

  const StockParam({
    required this.key,
    required this.label,
    required this.byteIndex,
    required this.cc,
    required this.defaultValue,
    required this.min,
    required this.max,
  });
}

/// One stock NUX effect algorithm available on the Mighty Space.
///
/// [nuxIndex] is the lower-6-bit value of the slot header byte (p[0..10])
/// AND the value sent on the slot's head CC (CC 0–10) to select this model.
/// [params] are ordered by firmware parameter slot (P1 first).
class StockEffectModel {
  final String id;
  final int nuxIndex;
  final String name;
  final List<StockParam> params;

  const StockEffectModel({
    required this.id,
    required this.nuxIndex,
    required this.name,
    required this.params,
  });
}

// ---------------------------------------------------------------------------
// V5 save-gate limits (§2.3 valid_effects).
// ---------------------------------------------------------------------------

/// V5 refuses to save a preset with EFX model index > [kV5EfxMaxModel].
/// EFX 14 (Touch Wah) must not be selected on V5; show only 1–13 in picker.
const int kV5EfxMaxModel = 13;

/// V5 refuses to save a preset with MOD model index > [kV5ModMaxModel].
/// MOD 14 (Mono Octave) must not be selected on V5.
const int kV5ModMaxModel = 13;

/// V5 refuses to save a preset with DLY model index > [kV5DlyMaxModel].
/// DLY 6 (Phi Delay) must not be selected on V5.
const int kV5DlyMaxModel = 5;

/// V5 refuses to save a preset with CAB model index > [kV5CabMaxModel].
/// User IR slots 35–54 cannot be saved on V5.
const int kV5CabMaxModel = 34;

// ---------------------------------------------------------------------------
// AMP models (node 3, head CC 3, byteMap AMP_Para1–6 → p[27..32], CC 23–28)
// ---------------------------------------------------------------------------
//
// V5 override: on r9+ firmware, node 3 is the NAM block. The head byte
// model index is ignored (only bit 6 / bypass matters). AMP parameters
// p[27..32] become NAM controls (gain/bass/mid/treble/mix/out). Stock amp
// model names are listed here for display-only use (preset round-tripping
// and the model picker when in stock-amp mode).
//
// IMPORTANT: param min/max values here are STOCK ranges (0–100). The V5
// NAM range enforcement (CC 23 ≤96, CC 24–26 ≤24, CC 27 ≤100, CC 28 ≤96)
// is applied by Preset.toBytes() and must NOT be performed here.
/// 29 stock amp models. nuxIndex matches CC 3 head-byte value (1–29).
const List<StockEffectModel> kAmpModels = [
  StockEffectModel(
    id: 'amp.jazz-clean',
    nuxIndex: 1,
    name: 'Jazz Clean',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 65, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 70, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 65, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 55, min: 0, max: 100),
          StockParam(key: 'bright', label: 'Bright', byteIndex: 32, cc: 28, defaultValue: 1, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.deluxe-rvb',
    nuxIndex: 2,
    name: 'Deluxe Rvb',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 65, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 80, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 70, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 60, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.bass-mate',
    nuxIndex: 3,
    name: 'Bass Mate',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 85, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 70, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 55, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.tweedy',
    nuxIndex: 4,
    name: 'Tweedy',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 78, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 80, min: 0, max: 100),
          StockParam(key: 'tone', label: 'Tone', byteIndex: 32, cc: 28, defaultValue: 68, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.twin-reverb',
    nuxIndex: 5,
    name: 'Twin Reverb',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'bright', label: 'Bright', byteIndex: 32, cc: 28, defaultValue: 1, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.hiwire',
    nuxIndex: 6,
    name: 'Hiwire',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 76, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 75, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 62, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 54, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.cali-crunch',
    nuxIndex: 7,
    name: 'Cali Crunch',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 92, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 42, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 59, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 66, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 49, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.class-a15',
    nuxIndex: 8,
    name: 'Class A15',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'cut', label: 'Cut', byteIndex: 32, cc: 28, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.class-a30',
    nuxIndex: 9,
    name: 'Class A30',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 80, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'cut', label: 'Cut', byteIndex: 32, cc: 28, defaultValue: 40, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.plexi-100',
    nuxIndex: 10,
    name: 'Plexi 100',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 71, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 66, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 62, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 53, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 67, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.plexi-45',
    nuxIndex: 11,
    name: 'Plexi 45',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 26, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 53, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 62, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 53, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 67, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.brit-800',
    nuxIndex: 12,
    name: 'Brit 800',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 44, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 81, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 35, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 71, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 52, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 58, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.1987x50',
    nuxIndex: 13,
    name: '1987x50',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 44, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 81, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 35, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 71, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 52, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 58, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.slo-100',
    nuxIndex: 14,
    name: 'Slo 100',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 44, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 81, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 35, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 71, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 52, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 58, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.fireman-hbe',
    nuxIndex: 15,
    name: 'Fireman HBE',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 70, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 77, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 55, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 65, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 70, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.dual-rect',
    nuxIndex: 16,
    name: 'Dual Rect',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 70, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 55, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 65, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 65, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.die-vh4',
    nuxIndex: 17,
    name: 'DIE VH4',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 68, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 72, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 41, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 64, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 55, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 51, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.vibro-king',
    nuxIndex: 18,
    name: 'Vibro King',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'bright', label: 'Bright', byteIndex: 32, cc: 28, defaultValue: 1, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.budda',
    nuxIndex: 19,
    name: 'Budda',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'cut', label: 'Cut', byteIndex: 32, cc: 28, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.mr-z38',
    nuxIndex: 20,
    name: 'Mr. Z38',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 44, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 81, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 35, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 71, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 52, min: 0, max: 100),
          StockParam(key: 'cut', label: 'Cut', byteIndex: 32, cc: 28, defaultValue: 58, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.super-rvb',
    nuxIndex: 21,
    name: 'Super Rvb',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 65, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 70, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 65, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 55, min: 0, max: 100),
          StockParam(key: 'bright', label: 'Bright', byteIndex: 32, cc: 28, defaultValue: 1, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.brit-blues',
    nuxIndex: 22,
    name: 'Brit Blues',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.match-d30',
    nuxIndex: 23,
    name: 'Match D30',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'cut', label: 'Cut', byteIndex: 32, cc: 28, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.brit-2000',
    nuxIndex: 24,
    name: 'Brit 2000',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.uber-higain',
    nuxIndex: 25,
    name: 'Uber HiGain',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'presence', label: 'Presence', byteIndex: 32, cc: 28, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.agl',
    nuxIndex: 26,
    name: 'AGL',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 61, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 89, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 72, min: 0, max: 100),
          StockParam(key: 'mid_freq', label: 'Mid Freq', byteIndex: 32, cc: 28, defaultValue: 63, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 63, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.mld',
    nuxIndex: 27,
    name: 'MLD',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 70, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 91, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 59, min: 0, max: 100),
          StockParam(key: 'mid_freq', label: 'Mid Freq', byteIndex: 32, cc: 28, defaultValue: 63, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 61, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.optima-air',
    nuxIndex: 28,
    name: 'Optima Air',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 72, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 100, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'amp.stageman',
    nuxIndex: 29,
    name: 'Stageman',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 27, cc: 23, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'master', label: 'Master', byteIndex: 28, cc: 24, defaultValue: 90, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 29, cc: 25, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'mid', label: 'Middle', byteIndex: 30, cc: 26, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 31, cc: 27, defaultValue: 50, min: 0, max: 100),
    ],
  ),
];

// ---------------------------------------------------------------------------
// CAB models (node 9, head CC 9, byteMap CAB_Para4–6 → p[78..80], CC 68–70)
// ---------------------------------------------------------------------------
//
// nuxIndex 1–34: factory cab IRs. nuxIndex 35–54: user IR slots.
// V5 save gate: CAB model index must be ≤ kV5CabMaxModel (34).
// CAB P1–P3 (p[75..77], CC 65–67) are undocumented firmware params; not
// surfaced here — the app leaves them at the stock template default values.
/// 34 stock + 20 user IR cab models. nuxIndex matches CC 9 head-byte (1–54).
const List<StockEffectModel> kCabModels = [
  StockEffectModel(
    id: 'cab.jz120',
    nuxIndex: 1,
    name: 'JZ120',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.dr112',
    nuxIndex: 2,
    name: 'DR112',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.tr212',
    nuxIndex: 3,
    name: 'TR212',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.hiwire412',
    nuxIndex: 4,
    name: 'HIWIRE412',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.cali-112',
    nuxIndex: 5,
    name: 'CALI 112',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.a112',
    nuxIndex: 6,
    name: 'A112',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.gb412',
    nuxIndex: 7,
    name: 'GB412',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.m1960ax',
    nuxIndex: 8,
    name: 'M1960AX',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.m1960av',
    nuxIndex: 9,
    name: 'M1960AV',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.m1960tv',
    nuxIndex: 10,
    name: 'M1960TV',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.slo412',
    nuxIndex: 11,
    name: 'SLO412',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.fireman-412',
    nuxIndex: 12,
    name: 'FIREMAN 412',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.rect-412',
    nuxIndex: 13,
    name: 'RECT 412',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.die412',
    nuxIndex: 14,
    name: 'DIE412',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.match212',
    nuxIndex: 15,
    name: 'MATCH212',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.uber412',
    nuxIndex: 16,
    name: 'UBER412',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.bs410',
    nuxIndex: 17,
    name: 'BS410',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.a212',
    nuxIndex: 18,
    name: 'A212',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.m1960ahw',
    nuxIndex: 19,
    name: 'M1960AHW',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.m1936',
    nuxIndex: 20,
    name: 'M1936',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.budda112',
    nuxIndex: 21,
    name: 'BUDDA112',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.z212',
    nuxIndex: 22,
    name: 'Z212',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.superverb410',
    nuxIndex: 23,
    name: 'SUPERVERB410',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.vibroking310',
    nuxIndex: 24,
    name: 'VIBROKING310',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.agl-db810',
    nuxIndex: 25,
    name: 'AGL_DB810',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.amp-sv212',
    nuxIndex: 26,
    name: 'AMP_SV212',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.amp-sv410',
    nuxIndex: 27,
    name: 'AMP_SV410',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.amp-sv810',
    nuxIndex: 28,
    name: 'AMP_SV810',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.bassguy410',
    nuxIndex: 29,
    name: 'BASSGUY410',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.eden410',
    nuxIndex: 30,
    name: 'EDEN410',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.mkb410',
    nuxIndex: 31,
    name: 'MKB410',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.g-hbird',
    nuxIndex: 32,
    name: 'G-HBIRD',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.g-j15',
    nuxIndex: 33,
    name: 'G-J15',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.m-d45',
    nuxIndex: 34,
    name: 'M-D45',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-1',
    nuxIndex: 35,
    name: 'User IR 1',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-2',
    nuxIndex: 36,
    name: 'User IR 2',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-3',
    nuxIndex: 37,
    name: 'User IR 3',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-4',
    nuxIndex: 38,
    name: 'User IR 4',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-5',
    nuxIndex: 39,
    name: 'User IR 5',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-6',
    nuxIndex: 40,
    name: 'User IR 6',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-7',
    nuxIndex: 41,
    name: 'User IR 7',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-8',
    nuxIndex: 42,
    name: 'User IR 8',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-9',
    nuxIndex: 43,
    name: 'User IR 9',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-10',
    nuxIndex: 44,
    name: 'User IR 10',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-11',
    nuxIndex: 45,
    name: 'User IR 11',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-12',
    nuxIndex: 46,
    name: 'User IR 12',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-13',
    nuxIndex: 47,
    name: 'User IR 13',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-14',
    nuxIndex: 48,
    name: 'User IR 14',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-15',
    nuxIndex: 49,
    name: 'User IR 15',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-16',
    nuxIndex: 50,
    name: 'User IR 16',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-17',
    nuxIndex: 51,
    name: 'User IR 17',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-18',
    nuxIndex: 52,
    name: 'User IR 18',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-19',
    nuxIndex: 53,
    name: 'User IR 19',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'cab.user-ir-20',
    nuxIndex: 54,
    name: 'User IR 20',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 78, cc: 68, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'lowcut', label: 'Low Cut', byteIndex: 79, cc: 69, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'hicut', label: 'High Cut', byteIndex: 80, cc: 70, defaultValue: 100, min: 0, max: 100),
    ],
  ),
];

// ---------------------------------------------------------------------------
// EFX models (node 2, head CC 2, byteMap EFX_Para1–6 → p[20..25], CC 17–22)
// ---------------------------------------------------------------------------
//
// V5 save gate: EFX model index must be ≤ kV5EfxMaxModel (13).
// EFX 14 (Touch Wah) is not saved by V5; hide in model picker.
/// 14 EFX models (nuxIndex 1–14). V5 save allows 1–13 only.
const List<StockEffectModel> kEfxModels = [
  StockEffectModel(
    id: 'efx.distortion-plus',
    nuxIndex: 1,
    name: 'Distortion+',
    params: [
          StockParam(key: 'output', label: 'Output', byteIndex: 20, cc: 17, defaultValue: 75, min: 0, max: 100),
          StockParam(key: 'sensitivity', label: 'Sensitivity', byteIndex: 21, cc: 18, defaultValue: 80, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.rc-boost',
    nuxIndex: 2,
    name: 'RC Boost',
    params: [
          StockParam(key: 'volume', label: 'Volume', byteIndex: 21, cc: 18, defaultValue: 40, min: 0, max: 100),
          StockParam(key: 'gain', label: 'Gain', byteIndex: 20, cc: 17, defaultValue: 35, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 22, cc: 19, defaultValue: 35, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 23, cc: 20, defaultValue: 70, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.ac-boost',
    nuxIndex: 3,
    name: 'AC Boost',
    params: [
          StockParam(key: 'volume', label: 'Volume', byteIndex: 21, cc: 18, defaultValue: 40, min: 0, max: 100),
          StockParam(key: 'gain', label: 'Gain', byteIndex: 20, cc: 17, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'bass', label: 'Bass', byteIndex: 22, cc: 19, defaultValue: 35, min: 0, max: 100),
          StockParam(key: 'treble', label: 'Treble', byteIndex: 23, cc: 20, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.dist-one',
    nuxIndex: 4,
    name: 'Dist One',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 20, cc: 17, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'drive', label: 'Drive', byteIndex: 22, cc: 19, defaultValue: 40, min: 0, max: 100),
          StockParam(key: 'tone', label: 'Tone', byteIndex: 21, cc: 18, defaultValue: 55, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.t-screamer',
    nuxIndex: 5,
    name: 'T Screamer',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 22, cc: 19, defaultValue: 55, min: 0, max: 100),
          StockParam(key: 'drive', label: 'Drive', byteIndex: 20, cc: 17, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'tone', label: 'Tone', byteIndex: 21, cc: 18, defaultValue: 60, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.blues-drive',
    nuxIndex: 6,
    name: 'Blues Drive',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 20, cc: 17, defaultValue: 40, min: 0, max: 100),
          StockParam(key: 'gain', label: 'Gain', byteIndex: 22, cc: 19, defaultValue: 65, min: 0, max: 100),
          StockParam(key: 'tone', label: 'Tone', byteIndex: 21, cc: 18, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.morning-drive',
    nuxIndex: 7,
    name: 'Morning Drive',
    params: [
          StockParam(key: 'volume', label: 'Volume', byteIndex: 20, cc: 17, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'drive', label: 'Drive', byteIndex: 21, cc: 18, defaultValue: 70, min: 0, max: 100),
          StockParam(key: 'tone', label: 'Tone', byteIndex: 22, cc: 19, defaultValue: 65, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.eat-dist',
    nuxIndex: 8,
    name: 'Eat Dist',
    params: [
          StockParam(key: 'volume', label: 'Volume', byteIndex: 22, cc: 19, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'distortion', label: 'Distortion', byteIndex: 20, cc: 17, defaultValue: 65, min: 0, max: 100),
          StockParam(key: 'filter', label: 'Filter', byteIndex: 21, cc: 18, defaultValue: 70, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.red-dirt',
    nuxIndex: 9,
    name: 'Red Dirt',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 22, cc: 19, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'drive', label: 'Drive', byteIndex: 20, cc: 17, defaultValue: 65, min: 0, max: 100),
          StockParam(key: 'tone', label: 'Tone', byteIndex: 21, cc: 18, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.crunch',
    nuxIndex: 10,
    name: 'Crunch',
    params: [
          StockParam(key: 'volume', label: 'Volume', byteIndex: 20, cc: 17, defaultValue: 25, min: 0, max: 100),
          StockParam(key: 'gain', label: 'Gain', byteIndex: 22, cc: 19, defaultValue: 45, min: 0, max: 100),
          StockParam(key: 'tone', label: 'Tone', byteIndex: 21, cc: 18, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.muff-fuzz',
    nuxIndex: 11,
    name: 'Muff Fuzz',
    params: [
          StockParam(key: 'volume', label: 'Volume', byteIndex: 20, cc: 17, defaultValue: 40, min: 0, max: 100),
          StockParam(key: 'sustain', label: 'Sustain', byteIndex: 22, cc: 19, defaultValue: 40, min: 0, max: 100),
          StockParam(key: 'tone', label: 'Tone', byteIndex: 21, cc: 18, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.katana',
    nuxIndex: 12,
    name: 'Katana',
    params: [
          StockParam(key: 'volume', label: 'Volume', byteIndex: 21, cc: 18, defaultValue: 45, min: 0, max: 100),
          StockParam(key: 'boost', label: 'Boost', byteIndex: 20, cc: 17, defaultValue: 0, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.st-singer',
    nuxIndex: 13,
    name: 'ST Singer',
    params: [
          StockParam(key: 'volume', label: 'Volume', byteIndex: 20, cc: 17, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'gain', label: 'Gain', byteIndex: 21, cc: 18, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'filter', label: 'Filter', byteIndex: 22, cc: 19, defaultValue: 40, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'efx.touch-wah',
    nuxIndex: 14,
    name: 'Touch Wah',
    params: [
          StockParam(key: 'type', label: 'Type', byteIndex: 20, cc: 17, defaultValue: 1, min: 0, max: 100),
          StockParam(key: 'wow', label: 'Wow', byteIndex: 21, cc: 18, defaultValue: 35, min: 0, max: 100),
          StockParam(key: 'sense', label: 'Sense', byteIndex: 22, cc: 19, defaultValue: 90, min: 0, max: 100),
          StockParam(key: 'level', label: 'Level', byteIndex: 24, cc: 21, defaultValue: 100, min: 0, max: 100),
          StockParam(key: 'direction', label: 'Up/Down Switch', byteIndex: 23, cc: 20, defaultValue: 0, min: 0, max: 100),
    ],
  ),
];

// ---------------------------------------------------------------------------
// MOD models (node 6, head CC 6, byteMap MOD_Para1–6 → p[54..59], CC 47–52)
// ---------------------------------------------------------------------------
//
// V5 save gate: MOD model index must be ≤ kV5ModMaxModel (13).
// MOD 14 (Mono Octave) is not saved by V5; hide in model picker.
/// 14 MOD models (nuxIndex 1–14). V5 save allows 1–13 only.
const List<StockEffectModel> kModModels = [
  StockEffectModel(
    id: 'mod.ce-1',
    nuxIndex: 1,
    name: 'CE-1',
    params: [
          StockParam(key: 'rate', label: 'Rate', byteIndex: 56, cc: 49, defaultValue: 39, min: 0, max: 100),
          StockParam(key: 'depth', label: 'Depth', byteIndex: 55, cc: 48, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'intensity', label: 'Intensity', byteIndex: 54, cc: 47, defaultValue: 32, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.ce-2',
    nuxIndex: 2,
    name: 'CE-2',
    params: [
          StockParam(key: 'rate', label: 'Rate', byteIndex: 54, cc: 47, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'depth', label: 'Depth', byteIndex: 55, cc: 48, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.st-chorus',
    nuxIndex: 3,
    name: 'ST Chorus',
    params: [
          StockParam(key: 'rate', label: 'Rate', byteIndex: 56, cc: 49, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'width', label: 'Width', byteIndex: 55, cc: 48, defaultValue: 36, min: 0, max: 100),
          StockParam(key: 'intensity', label: 'Intensity', byteIndex: 54, cc: 47, defaultValue: 74, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.vibrato',
    nuxIndex: 4,
    name: 'Vibrato',
    params: [
          StockParam(key: 'rate', label: 'Rate', byteIndex: 54, cc: 47, defaultValue: 56, min: 0, max: 100),
          StockParam(key: 'depth', label: 'Depth', byteIndex: 55, cc: 48, defaultValue: 68, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.detune',
    nuxIndex: 5,
    name: 'Detune',
    params: [
          StockParam(key: 'shift_l', label: 'Shift-L', byteIndex: 54, cc: 47, defaultValue: 54, min: 0, max: 100),
          StockParam(key: 'shift_r', label: 'Shift-R', byteIndex: 56, cc: 49, defaultValue: 0, min: 0, max: 100),
          StockParam(key: 'mix', label: 'Mix', byteIndex: 55, cc: 48, defaultValue: 80, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.flanger',
    nuxIndex: 6,
    name: 'Flanger',
    params: [
          StockParam(key: 'rate', label: 'Rate', byteIndex: 55, cc: 48, defaultValue: 59, min: 0, max: 100),
          StockParam(key: 'width', label: 'Width', byteIndex: 56, cc: 49, defaultValue: 63, min: 0, max: 100),
          StockParam(key: 'level', label: 'Level', byteIndex: 54, cc: 47, defaultValue: 59, min: 0, max: 100),
          StockParam(key: 'feedback', label: 'Feedback', byteIndex: 57, cc: 50, defaultValue: 63, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.phase-90',
    nuxIndex: 7,
    name: 'Phase 90',
    params: [
          StockParam(key: 'speed', label: 'Speed', byteIndex: 54, cc: 47, defaultValue: 60, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.phase-100',
    nuxIndex: 8,
    name: 'Phase 100',
    params: [
          StockParam(key: 'speed', label: 'Speed', byteIndex: 55, cc: 48, defaultValue: 39, min: 0, max: 100),
          StockParam(key: 'intensity', label: 'Intensity', byteIndex: 54, cc: 47, defaultValue: 60, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.s-c-f',
    nuxIndex: 9,
    name: 'S.C.F.',
    params: [
          StockParam(key: 'speed', label: 'Speed', byteIndex: 54, cc: 47, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'width', label: 'Width', byteIndex: 55, cc: 48, defaultValue: 70, min: 0, max: 100),
          StockParam(key: 'intensity', label: 'Intensity', byteIndex: 57, cc: 50, defaultValue: 60, min: 0, max: 100),
          StockParam(key: 'mode', label: 'Mode', byteIndex: 56, cc: 49, defaultValue: 1, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.u-vibe',
    nuxIndex: 10,
    name: 'U-Vibe',
    params: [
          StockParam(key: 'speed', label: 'Speed', byteIndex: 54, cc: 47, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'volume', label: 'Volume', byteIndex: 55, cc: 48, defaultValue: 80, min: 0, max: 100),
          StockParam(key: 'intensity', label: 'Intensity', byteIndex: 56, cc: 49, defaultValue: 80, min: 0, max: 100),
          StockParam(key: 'mode', label: 'Mode', byteIndex: 57, cc: 50, defaultValue: 0, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.tremolo',
    nuxIndex: 11,
    name: 'Tremolo',
    params: [
          StockParam(key: 'rate', label: 'Rate', byteIndex: 54, cc: 47, defaultValue: 70, min: 0, max: 100),
          StockParam(key: 'depth', label: 'Depth', byteIndex: 55, cc: 48, defaultValue: 15, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.rotary',
    nuxIndex: 12,
    name: 'Rotary',
    params: [
          StockParam(key: 'speed', label: 'Speed', byteIndex: 55, cc: 48, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'balance', label: 'Balance', byteIndex: 54, cc: 47, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.sch-1',
    nuxIndex: 13,
    name: 'SCH-1',
    params: [
          StockParam(key: 'rate', label: 'Rate', byteIndex: 54, cc: 47, defaultValue: 30, min: 0, max: 100),
          StockParam(key: 'depth', label: 'Depth', byteIndex: 55, cc: 48, defaultValue: 70, min: 0, max: 100),
          StockParam(key: 'tone', label: 'Tone', byteIndex: 56, cc: 49, defaultValue: 60, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'mod.mono-octave',
    nuxIndex: 14,
    name: 'Mono Octave',
    params: [
          StockParam(key: 'sub', label: 'Sub', byteIndex: 54, cc: 47, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'dry', label: 'Dry', byteIndex: 55, cc: 48, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'up', label: 'Up', byteIndex: 56, cc: 49, defaultValue: 50, min: 0, max: 100),
    ],
  ),
];

// ---------------------------------------------------------------------------
// DLY models (node 7, head CC 7, byteMap DLY_Para1–8 → p[61..68], CC 53–60)
// ---------------------------------------------------------------------------
//
// V5 save gate: DLY model index must be ≤ kV5DlyMaxModel (5).
// DLY 6 (Phi Delay) is not saved by V5; hide in model picker.
/// 6 DLY models (nuxIndex 1–6). V5 save allows 1–5 only.
const List<StockEffectModel> kDlyModels = [
  StockEffectModel(
    id: 'dly.analog',
    nuxIndex: 1,
    name: 'Analog',
    params: [
          StockParam(key: 'intensity', label: 'Intensity', byteIndex: 63, cc: 55, defaultValue: 52, min: 0, max: 100),
          StockParam(key: 'rate', label: 'Rate', byteIndex: 61, cc: 53, defaultValue: 34, min: 0, max: 100),
          StockParam(key: 'echo', label: 'Echo', byteIndex: 62, cc: 54, defaultValue: 45, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'dly.digital-delay',
    nuxIndex: 2,
    name: 'Digital Delay',
    params: [
          StockParam(key: 'level', label: 'E.Level', byteIndex: 61, cc: 53, defaultValue: 49, min: 0, max: 100),
          StockParam(key: 'time', label: 'Time', byteIndex: 63, cc: 55, defaultValue: 48, min: 0, max: 100),
          StockParam(key: 'feedback', label: 'Feedback', byteIndex: 62, cc: 54, defaultValue: 68, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'dly.modulation',
    nuxIndex: 3,
    name: 'Modulation',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 62, cc: 54, defaultValue: 68, min: 0, max: 100),
          StockParam(key: 'time', label: 'Time', byteIndex: 61, cc: 53, defaultValue: 49, min: 0, max: 100),
          StockParam(key: 'repeat', label: 'Repeat', byteIndex: 64, cc: 56, defaultValue: 48, min: 0, max: 100),
          StockParam(key: 'mod', label: 'Mod', byteIndex: 63, cc: 55, defaultValue: 68, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'dly.tape-echo',
    nuxIndex: 4,
    name: 'Tape Echo',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 62, cc: 54, defaultValue: 43, min: 0, max: 100),
          StockParam(key: 'time', label: 'Time', byteIndex: 61, cc: 53, defaultValue: 61, min: 0, max: 100),
          StockParam(key: 'repeat', label: 'Repeat', byteIndex: 63, cc: 55, defaultValue: 56, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'dly.pan-delay',
    nuxIndex: 5,
    name: 'Pan Delay',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 63, cc: 55, defaultValue: 45, min: 0, max: 100),
          StockParam(key: 'time', label: 'Time', byteIndex: 61, cc: 53, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'repeat', label: 'Repeat', byteIndex: 62, cc: 54, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'dly.phi-delay',
    nuxIndex: 6,
    name: 'Phi Delay',
    params: [
          StockParam(key: 'time', label: 'Time', byteIndex: 61, cc: 53, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'repeat', label: 'Repeat', byteIndex: 62, cc: 54, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'level', label: 'Mix', byteIndex: 63, cc: 55, defaultValue: 45, min: 0, max: 100),
    ],
  ),
];

// ---------------------------------------------------------------------------
// RVB models (node 8, head CC 8, byteMap RVB_Para1–4 → p[70..73], CC 61–64)
// ---------------------------------------------------------------------------
/// 6 RVB models (nuxIndex 1–6).
const List<StockEffectModel> kRvbModels = [
  StockEffectModel(
    id: 'rvb.room',
    nuxIndex: 1,
    name: 'Room',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 72, cc: 63, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'decay', label: 'Decay', byteIndex: 70, cc: 61, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'tone', label: 'Tone', byteIndex: 71, cc: 62, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'rvb.hall',
    nuxIndex: 2,
    name: 'Hall',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 73, cc: 64, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'decay', label: 'Decay', byteIndex: 70, cc: 61, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'predelay', label: 'Pre Delay', byteIndex: 71, cc: 62, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'liveliness', label: 'Liveliness', byteIndex: 72, cc: 63, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'rvb.plate',
    nuxIndex: 3,
    name: 'Plate',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 71, cc: 62, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'decay', label: 'Decay', byteIndex: 70, cc: 61, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'rvb.spring',
    nuxIndex: 4,
    name: 'Spring',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 71, cc: 62, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'decay', label: 'Decay', byteIndex: 70, cc: 61, defaultValue: 32, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'rvb.shimmer',
    nuxIndex: 5,
    name: 'Shimmer',
    params: [
          StockParam(key: 'mix', label: 'Mix', byteIndex: 70, cc: 61, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'decay', label: 'Decay', byteIndex: 71, cc: 62, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'shimmer', label: 'Shimmer', byteIndex: 72, cc: 63, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'rvb.damp',
    nuxIndex: 6,
    name: 'Damp',
    params: [
          StockParam(key: 'mix', label: 'Mix', byteIndex: 70, cc: 61, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'depth', label: 'Depth', byteIndex: 71, cc: 62, defaultValue: 50, min: 0, max: 100),
    ],
  ),
];

// ---------------------------------------------------------------------------
// CMP models (node 1, head CC 1, byteMap CMP_Para1–4 → p[15..18], CC 13–16)
// ---------------------------------------------------------------------------
/// 3 compressor models (nuxIndex 1–3).
const List<StockEffectModel> kCmpModels = [
  StockEffectModel(
    id: 'comp.rose-comp',
    nuxIndex: 1,
    name: 'Rose Comp',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 16, cc: 14, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'sustain', label: 'Sustain', byteIndex: 15, cc: 13, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'comp.k-comp',
    nuxIndex: 2,
    name: 'K Comp',
    params: [
          StockParam(key: 'level', label: 'Level', byteIndex: 16, cc: 14, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'sustain', label: 'Sustain', byteIndex: 15, cc: 13, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'clipping', label: 'Clipping', byteIndex: 17, cc: 15, defaultValue: 50, min: 0, max: 100),
    ],
  ),
  StockEffectModel(
    id: 'comp.studio-comp',
    nuxIndex: 3,
    name: 'Studio Comp',
    params: [
          StockParam(key: 'gain', label: 'Gain', byteIndex: 17, cc: 15, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'threshold', label: 'Threshold', byteIndex: 15, cc: 13, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'ratio', label: 'Ratio', byteIndex: 16, cc: 14, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'release', label: 'Release', byteIndex: 18, cc: 16, defaultValue: 50, min: 0, max: 100),
    ],
  ),
];

// ---------------------------------------------------------------------------
// NG (Noise Gate) model (node 5, head CC 5, byteMap NG_Para1–4 → p[49..52], CC 43–46)
// ---------------------------------------------------------------------------
/// 1 noise gate model (nuxIndex 1).
const List<StockEffectModel> kNgModels = [
  StockEffectModel(
    id: 'gate.noise-gate',
    nuxIndex: 1,
    name: 'Noise Gate',
    params: [
          StockParam(key: 'sensitivity', label: 'Sensitivity', byteIndex: 49, cc: 43, defaultValue: 50, min: 0, max: 100),
          StockParam(key: 'decay', label: 'Decay', byteIndex: 50, cc: 44, defaultValue: 50, min: 0, max: 100),
    ],
  ),
];
