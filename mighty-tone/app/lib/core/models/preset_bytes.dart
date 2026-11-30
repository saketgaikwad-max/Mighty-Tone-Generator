import 'dart:typed_data';

/// Raw 128-byte preset record with typed getters and setters.
///
/// Byte map: SPACE-PLATFORM-REFERENCE.md §2.1 (authoritative for r24+).
///
/// **RULES:**
/// - ALWAYS preserve bytes read from device. NEVER zero the whole buffer.
/// - All setters validate ranges and throw [RangeError] if violated.
/// - r24 stores NAM controls as 0–100; the firmware decodes internally
///   (remap_eq for bass/mid/treble, clamp96 for gain/out).
class PresetBytes {
  /// The underlying 128-byte buffer.
  final Uint8List _bytes;

  /// Expected preset record length.
  static const int length = 128;

  /// Construct from a list of bytes. Must be exactly 128 bytes.
  PresetBytes(List<int> bytes) : _bytes = Uint8List.fromList(bytes) {
    if (bytes.length != length) {
      throw ArgumentError('Preset must be $length bytes, got ${bytes.length}');
    }
  }

  /// Construct an empty (zeroed) 128-byte record.
  ///
  /// Prefer constructing from device-read bytes instead.
  PresetBytes.empty() : _bytes = Uint8List(length);

  /// Copy constructor — creates a deep copy of the backing bytes.
  PresetBytes.from(PresetBytes other)
      : _bytes = Uint8List.fromList(other._bytes);

  // ---- Node head bytes (p[0..10]) ----------------------------------------

  /// Firmware nodes: WAH(0), CMP(1), EFX(2), AMP/NAM(3), EQ(4), NG(5),
  /// MOD(6), DLY(7), RVB(8), CAB(9), SR(10).
  ///
  /// Head byte layout: bit 6 = bypass, bits 0–5 = model index.

  /// Whether node [node] (0–10) is bypassed (bit 6 set).
  bool isNodeBypassed(int node) {
    _rangeCheck(node, 0, 10, 'node');
    return (_bytes[node] & 0x40) != 0;
  }

  /// Model index for node [node] (0–10), bits 0–5.
  int nodeModel(int node) {
    _rangeCheck(node, 0, 10, 'node');
    return _bytes[node] & 0x3f;
  }

  /// Set the bypass state for node [node] (0–10).
  void setNodeBypass(int node, bool bypass) {
    _rangeCheck(node, 0, 10, 'node');
    if (bypass) {
      _bytes[node] |= 0x40;
    } else {
      _bytes[node] &= ~0x40;
    }
  }

  /// Set the model index for node [node] (0–10). Preserves the bypass bit.
  void setNodeModel(int node, int model) {
    _rangeCheck(node, 0, 10, 'node');
    _rangeCheck(model, 0, 63, 'model');
    _bytes[node] = (_bytes[node] & 0x40) | (model & 0x3f);
  }

  /// Raw head byte for node [node] (0–10).
  int nodeHead(int node) {
    _rangeCheck(node, 0, 10, 'node');
    return _bytes[node];
  }

  // ---- NAM controls (p[27..32]) ------------------------------------------
  //
  // In r24 firmware, stored values are 0–100. The firmware decodes internally:
  //   gain/out: clamp96(v) — values 97–100 are clamped to 96 (0.5 dB/step, 48=0dB)
  //   bass/mid/treble: remap_eq(v) = v*24/100 — 50 = flat (0 dB)
  //   mix: 0–100 (100 = full wet, default)

  /// NAM gain (p[27], CC 23). r24 stored 0–100.
  int get namGain => _bytes[27];
  set namGain(int v) {
    _rangeCheck(v, 0, 100, 'namGain');
    _bytes[27] = v;
  }

  /// NAM bass (p[28], CC 24). r24 stored 0–100 (50 = flat).
  int get namBass => _bytes[28];
  set namBass(int v) {
    _rangeCheck(v, 0, 100, 'namBass');
    _bytes[28] = v;
  }

  /// NAM mid (p[29], CC 25). r24 stored 0–100 (50 = flat).
  int get namMid => _bytes[29];
  set namMid(int v) {
    _rangeCheck(v, 0, 100, 'namMid');
    _bytes[29] = v;
  }

  /// NAM treble (p[30], CC 26). r24 stored 0–100 (50 = flat).
  int get namTreble => _bytes[30];
  set namTreble(int v) {
    _rangeCheck(v, 0, 100, 'namTreble');
    _bytes[30] = v;
  }

  /// NAM dry/wet mix % (p[31], CC 27). 0–100, default 100 (full wet).
  int get namMix => _bytes[31];
  set namMix(int v) {
    _rangeCheck(v, 0, 100, 'namMix');
    _bytes[31] = v;
  }

  /// NAM output level (p[32], CC 28). r24 stored 0–100.
  int get namOut => _bytes[32];
  set namOut(int v) {
    _rangeCheck(v, 0, 100, 'namOut');
    _bytes[32] = v;
  }

  // ---- Master volume (p[84]) ---------------------------------------------

  /// Preset output level (p[84], CC 73). 0–100, 50 = 0 dB.
  int get masterVolume => _bytes[84];
  set masterVolume(int v) {
    _rangeCheck(v, 0, 100, 'masterVolume');
    _bytes[84] = v;
  }

  // ---- Preset name (p[100..115]) -----------------------------------------

  /// Preset name from p[100..115], 16-byte NUL-padded ASCII.
  String get name {
    return String.fromCharCodes(
      _bytes.sublist(100, 116).takeWhile((b) => b != 0),
    );
  }

  /// Set the preset name. Truncated to 16 chars; NUL-padded.
  /// Only printable ASCII (0x20–0x7E) is allowed.
  set name(String n) {
    final clamped = n.length > 16 ? n.substring(0, 16) : n;
    for (var i = 0; i < 16; i++) {
      if (i < clamped.length) {
        final c = clamped.codeUnitAt(i);
        _bytes[100 + i] = (c >= 0x20 && c <= 0x7E) ? c : 0x3F; // '?' fallback
      } else {
        _bytes[100 + i] = 0;
      }
    }
  }

  // ---- NAM marker (p[125..127]) ------------------------------------------

  /// Whether the r9+ NAM marker is present and valid.
  /// p[125]=78 'N' and p[126] ∈ {1, 2}.
  bool get hasNamMarker => _bytes[125] == 78 && (_bytes[126] == 1 || _bytes[126] == 2);

  /// NAM marker version: 1 = controls only, 2 = controls + record level.
  int get namMarkerVersion => _bytes[126];

  /// USB record level (p[127]). Only valid if [namMarkerVersion] == 2.
  int get namRecordLevel => _bytes[127];
  set namRecordLevel(int v) {
    _rangeCheck(v, 0, 96, 'namRecordLevel');
    _bytes[127] = v;
  }

  // ---- Chain order (p[89..99]) -------------------------------------------

  /// Chain LINK bytes p[89..99]. p[89]=0 and p[99]=10 are fixed endpoints.
  /// p[90..98] is a permutation of 1..9.
  List<int> get chainOrder => List<int>.from(_bytes.sublist(89, 100));

  // ---- AMP P7/P8 (p[33..34]) preserved stock bytes ----------------------

  /// AMP P7 (p[33], CC 29). Stock template value 50. NEVER send CC 29 on V5.
  int get ampP7 => _bytes[33];

  /// AMP P8 (p[34], CC 30). Stock template value 50. NEVER send CC 30 on V5.
  int get ampP8 => _bytes[34];

  // ---- Raw byte access ---------------------------------------------------

  /// Read a single byte at [offset].
  int operator [](int offset) {
    _rangeCheck(offset, 0, length - 1, 'offset');
    return _bytes[offset];
  }

  /// Write a single byte at [offset]. Validates the value is 0–127 (MIDI-safe).
  void operator []=(int offset, int value) {
    _rangeCheck(offset, 0, length - 1, 'offset');
    _rangeCheck(value, 0, 127, 'value');
    _bytes[offset] = value;
  }

  // ---- Serialization -----------------------------------------------------

  /// Return a copy of the 128 bytes. The original buffer is not exposed.
  List<int> toBytes() => List<int>.from(_bytes);

  /// Return a Uint8List copy of the 128 bytes.
  Uint8List toUint8List() => Uint8List.fromList(_bytes);

  // ---- Equality ----------------------------------------------------------

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is PresetBytes && _bytesEqual(_bytes, other._bytes);

  @override
  int get hashCode {
    var h = 0;
    for (var i = 0; i < _bytes.length; i++) {
      h = (h * 31 + _bytes[i]) & 0x7fffffff;
    }
    return h;
  }

  @override
  String toString() =>
      'PresetBytes(name="$name", master=$masterVolume, '
      'namGain=$namGain, namMix=$namMix, '
      'marker=${hasNamMarker ? "v$namMarkerVersion" : "none"})';

  // ---- Internal ----------------------------------------------------------

  static void _rangeCheck(int v, int min, int max, String label) {
    if (v < min || v > max) {
      throw RangeError.range(v, min, max, label);
    }
  }

  static bool _bytesEqual(Uint8List a, Uint8List b) {
    if (a.length != b.length) return false;
    for (var i = 0; i < a.length; i++) {
      if (a[i] != b[i]) return false;
    }
    return true;
  }
}
