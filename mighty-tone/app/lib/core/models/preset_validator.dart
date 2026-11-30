import 'preset_bytes.dart';

/// Port of `validate_against_v5` from `seed_v5_bank_r21.py` — effects-block
/// portion only (the 128-byte preset, not the full 8192-byte record).
///
/// Source: `firmware/v5/seed_v5_bank_r21.py` lines 280–320.
/// Reference: SPACE-PLATFORM-REFERENCE.md §2.3 (valid_effects gate).
///
/// Returns `true` if the preset bytes would pass the V5 save/recall gate.
///
/// Note on NAM control limits:
///   r21/r22: gain≤96, bass≤24, mid≤24, treble≤24, mix≤100, out≤96.
///   r24+:    all six ≤100 (firmware remaps internally).
///   This function uses the r21 limits from the seed script source, which
///   are the strictest and compatible with both r22 and r24 firmware.
bool isValidPreset(PresetBytes p) {
  final bytes = p.toBytes();

  // 1. Every byte must be ≤ 127 (7-bit MIDI safe).
  for (var i = 0; i < 128; i++) {
    if (bytes[i] > 127) return false;
  }

  // 2. AMP/NAM node model must be non-zero (p[3] & 0x3f ≠ 0).
  if ((bytes[3] & 0x3f) == 0) return false;

  // 3. Node model ranges: for each node k, model (p[k] & 63) must be 1..max.
  //    ids  = [CMP(1), EFX(2), EQ(4), NG(5), MOD(6), DLY(7), RVB(8), CAB(9)]
  //    maxv = [ 3,      13,     4,     1,      13,     5,      6,      34   ]
  const ids = [1, 2, 4, 5, 6, 7, 8, 9];
  const maxv = [3, 13, 4, 1, 13, 5, 6, 34];
  for (var i = 0; i < ids.length; i++) {
    final v = bytes[ids[i]] & 0x3f;
    if (v == 0 || v > maxv[i]) return false;
  }

  // 4. Chain link: p[89]=0 (WAH fixed first), p[99]=10 (SR fixed last).
  if (bytes[89] != 0 || bytes[99] != 10) return false;

  // 5. p[90..98] must be a permutation of 1..9.
  var mask = 0;
  for (var i = 90; i < 99; i++) {
    final v = bytes[i];
    if (v < 1 || v > 9 || (mask & (1 << v)) != 0) return false;
    mask |= 1 << v;
  }

  // 6. Parameter bytes must be ≤ 100.
  //    starts = [CMP P1(15), EFX P1(20), EQ P1(36), NG P1(49),
  //              MOD P1(54), DLY P1(61), RVB P1(70), CAB P1(75)]
  //    sizes  = [4,          6,          12,         4,
  //              6,          8,          4,          6         ]
  const starts = [15, 20, 36, 49, 54, 61, 70, 75];
  const sizes = [4, 6, 12, 4, 6, 8, 4, 6];
  for (var j = 0; j < starts.length; j++) {
    for (var i = 0; i < sizes[j]; i++) {
      if (bytes[starts[j] + i] > 100) return false;
    }
  }

  // 7. NAM marker: p[125]=78 'N', p[126] ∈ {1, 2}.
  if (bytes[0x7d] != 78 || (bytes[0x7e] != 1 && bytes[0x7e] != 2)) {
    return false;
  }

  // 8. NAM controls (p[27..32]) within r21 limits.
  //    NAM_LIMITS = (96, 24, 24, 24, 100, 96) from seed_v5_bank_r21.py.
  //    These are the strictest valid bounds; r24 firmware accepts 0–100 for
  //    all six and remaps internally, but stored values ≤ these limits are
  //    guaranteed safe on every firmware version.
  const namLimits = [96, 24, 24, 24, 100, 96];
  for (var i = 0; i < 6; i++) {
    if (bytes[27 + i] > namLimits[i]) return false;
  }

  return true;
}

/// A more permissive validator that uses r24 stored limits (all ≤ 100).
///
/// Use this when the target firmware is known to be r24+.
/// The structural checks are identical to [isValidPreset]; only the NAM
/// control limits are relaxed to match the r24 valid() behavior.
bool isValidPresetR24(PresetBytes p) {
  final bytes = p.toBytes();

  for (var i = 0; i < 128; i++) {
    if (bytes[i] > 127) return false;
  }

  if ((bytes[3] & 0x3f) == 0) return false;

  const ids = [1, 2, 4, 5, 6, 7, 8, 9];
  const maxv = [3, 13, 4, 1, 13, 5, 6, 34];
  for (var i = 0; i < ids.length; i++) {
    final v = bytes[ids[i]] & 0x3f;
    if (v == 0 || v > maxv[i]) return false;
  }

  if (bytes[89] != 0 || bytes[99] != 10) return false;

  var mask = 0;
  for (var i = 90; i < 99; i++) {
    final v = bytes[i];
    if (v < 1 || v > 9 || (mask & (1 << v)) != 0) return false;
    mask |= 1 << v;
  }

  const starts = [15, 20, 36, 49, 54, 61, 70, 75];
  const sizes = [4, 6, 12, 4, 6, 8, 4, 6];
  for (var j = 0; j < starts.length; j++) {
    for (var i = 0; i < sizes[j]; i++) {
      if (bytes[starts[j] + i] > 100) return false;
    }
  }

  if (bytes[0x7d] != 78 || (bytes[0x7e] != 1 && bytes[0x7e] != 2)) {
    return false;
  }

  // r24: all six NAM controls must be ≤ 100 (the firmware remaps internally).
  for (var i = 0; i < 6; i++) {
    if (bytes[27 + i] > 100) return false;
  }

  return true;
}

/// Describes why a preset failed validation.
///
/// Returns a human-readable string listing every failing check,
/// or `null` if the preset is valid.
String? validatePresetErrors(PresetBytes p) {
  final bytes = p.toBytes();
  final errors = <String>[];

  for (var i = 0; i < 128; i++) {
    if (bytes[i] > 127) {
      errors.add('p[$i]=${bytes[i]} exceeds 127 (not 7-bit safe)');
    }
  }

  if ((bytes[3] & 0x3f) == 0) {
    errors.add('AMP/NAM model is zero (p[3]=${bytes[3]})');
  }

  const ids = [1, 2, 4, 5, 6, 7, 8, 9];
  const maxv = [3, 13, 4, 1, 13, 5, 6, 34];
  const names = ['CMP', 'EFX', 'EQ', 'NG', 'MOD', 'DLY', 'RVB', 'CAB'];
  for (var i = 0; i < ids.length; i++) {
    final v = bytes[ids[i]] & 0x3f;
    if (v == 0 || v > maxv[i]) {
      errors.add('${names[i]} model=$v out of range 1..${maxv[i]} '
          '(p[${ids[i]}]=${bytes[ids[i]]})');
    }
  }

  if (bytes[89] != 0) errors.add('p[89]=${bytes[89]} must be 0 (WAH fixed)');
  if (bytes[99] != 10) errors.add('p[99]=${bytes[99]} must be 10 (SR fixed)');

  var mask = 0;
  for (var i = 90; i < 99; i++) {
    final v = bytes[i];
    if (v < 1 || v > 9) {
      errors.add('LINK p[$i]=$v out of range 1..9');
    } else if ((mask & (1 << v)) != 0) {
      errors.add('LINK p[$i]=$v is a duplicate');
    }
    mask |= 1 << v;
  }

  const starts = [15, 20, 36, 49, 54, 61, 70, 75];
  const sizes = [4, 6, 12, 4, 6, 8, 4, 6];
  const blockNames = ['CMP', 'EFX', 'EQ', 'NG', 'MOD', 'DLY', 'RVB', 'CAB'];
  for (var j = 0; j < starts.length; j++) {
    for (var i = 0; i < sizes[j]; i++) {
      if (bytes[starts[j] + i] > 100) {
        errors.add('${blockNames[j]} param p[${starts[j] + i}]='
            '${bytes[starts[j] + i]} exceeds 100');
      }
    }
  }

  if (bytes[0x7d] != 78) {
    errors.add('NAM marker p[125]=${bytes[0x7d]} (expected 78)');
  }
  if (bytes[0x7e] != 1 && bytes[0x7e] != 2) {
    errors.add('NAM marker version p[126]=${bytes[0x7e]} (expected 1 or 2)');
  }

  const namLimits = [96, 24, 24, 24, 100, 96];
  const namNames = ['gain', 'bass', 'mid', 'treble', 'mix', 'out'];
  for (var i = 0; i < 6; i++) {
    if (bytes[27 + i] > namLimits[i]) {
      errors.add('NAM ${namNames[i]} p[${27 + i}]=${bytes[27 + i]} '
          'exceeds ${namLimits[i]}');
    }
  }

  return errors.isEmpty ? null : errors.join('; ');
}
