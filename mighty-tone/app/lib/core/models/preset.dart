import 'dart:convert' show base64Decode, base64Encode;
import 'dart:typed_data';

import 'package:equatable/equatable.dart';

import 'chain.dart';

/// Bank color palette indices (matches NUX hardware LED colors).
enum BankColor {
  red,    // 0
  orange, // 1
  yellow, // 2
  green,  // 3
  cyan,   // 4
  blue,   // 5
  purple; // 6

  static BankColor fromIndex(int index) =>
      BankColor.values[index.clamp(0, BankColor.values.length - 1)];
}

/// A complete amp preset — signal chain, metadata, and NAM extension.
class Preset extends Equatable {
  /// Name given to presets that have never been named.
  static const String defaultName = 'Untitled';

  /// Preset display name (max 16 characters on device).
  final String name;

  /// The signal chain with all effect slots.
  final SignalChain chain;

  /// Master output volume (0-100).
  final int masterVolume;

  /// BPM for tempo-synced effects (40-300).
  final int bpm;

  /// Bank color LED on the hardware (0-6).
  final BankColor bankColor;

  /// Slot position within the bank (0-6).
  final int slotIndex;

  // ---- NAM extension fields ----

  /// SHA-256 hash of the loaded NAM model (null = no NAM model loaded).
  final String? namModelHash;

  /// Human-readable name of the NAM model.
  final String? namModelName;

  /// TONE3000 listing ID for this model.
  final String? tone3000Id;

  /// TONE3000 thumbnail image URL.
  final String? tone3000ImageUrl;

  /// Raw 128-byte preset record as last read from the device.
  ///
  /// Used by [toBytes] to preserve bytes the app does not manage (count
  /// bytes, name field, BPM, scene data, footswitch assignments, etc.).
  /// Null for presets that were never read back from the device.
  final Uint8List? rawBytes;

  const Preset({
    required this.name,
    required this.chain,
    this.masterVolume = 50,
    this.bpm = 120,
    this.bankColor = BankColor.cyan,
    this.slotIndex = 0,
    this.namModelHash,
    this.namModelName,
    this.tone3000Id,
    this.tone3000ImageUrl,
    this.rawBytes,
  });

  /// Create a default empty preset, seeded from [_stockTemplate].
  ///
  /// Uses display-friendly initial NAM tone defaults: Gain=50, Out=70
  /// (slightly higher than the firmware stock 48/48 for a better first impression).
  /// Mix is always 100 (never changed). Bass/Mid/Treble stay at 50 (flat).
  factory Preset.empty({int slotIndex = 0}) {
    final bytes = _stockTemplate();
    bytes[_masterVolumeOffset] = 70;
    // Display-friendly NAM tone defaults at p[27..32]:
    // Gain=50/96, Bass=50/100, Mid=50/100, Treble=50/100, Mix=100 (always), Out=70/96
    bytes[27] = 50;  // Gain (clamped ≤96 on send)
    bytes[32] = 70;  // Out  (clamped ≤96 on send)
    // Chain bypass states and NAM tone come from the same bytes, so the UI
    // shows NAM and CAB on exactly as the template (and the amp) has them.
    final chain = SignalChain.fromBytes(bytes);
    return Preset(
      name: defaultName,
      chain: chain,
      masterVolume: 70,
      slotIndex: slotIndex,
      rawBytes: bytes,
    );
  }

  Preset copyWith({
    String? name,
    SignalChain? chain,
    int? masterVolume,
    int? bpm,
    BankColor? bankColor,
    int? slotIndex,
    String? namModelHash,
    bool clearNamModel = false,
    String? namModelName,
    String? tone3000Id,
    String? tone3000ImageUrl,
    Uint8List? rawBytes,
    bool clearRawBytes = false,
  }) {
    return Preset(
      name: name ?? this.name,
      chain: chain ?? this.chain,
      masterVolume: masterVolume ?? this.masterVolume,
      bpm: bpm ?? this.bpm,
      bankColor: bankColor ?? this.bankColor,
      slotIndex: slotIndex ?? this.slotIndex,
      namModelHash: clearNamModel ? null : (namModelHash ?? this.namModelHash),
      namModelName: clearNamModel ? null : (namModelName ?? this.namModelName),
      tone3000Id: clearNamModel ? null : (tone3000Id ?? this.tone3000Id),
      tone3000ImageUrl:
          clearNamModel ? null : (tone3000ImageUrl ?? this.tone3000ImageUrl),
      rawBytes: clearRawBytes ? null : (rawBytes ?? this.rawBytes),
    );
  }

  /// Whether this preset has an active NAM model loaded.
  ///
  /// True when the r9+ NAM marker is present at p[125..126]:
  /// p[125] == 'N' (0x4E) and p[126] ∈ {1, 2}.
  bool get isNamPreset {
    final b = rawBytes;
    if (b == null || b.length < 128) return false;
    return b[125] == 78 && (b[126] == 1 || b[126] == 2);
  }

  /// Truncated name for the 16-char device display.
  String get deviceName {
    if (name.length <= 16) return name.padRight(16);
    return name.substring(0, 16);
  }

  // ---- Binary serialization (128-byte NUX preset format, r9+) ----

  /// Byte layout constants (§2.1 of SPACE-PLATFORM-REFERENCE.md).
  static const int _presetLength = 128;
  /// p[84] = CC 73 MASTER / preset output level (§1.7).
  static const int _masterVolumeOffset = 84;
  /// p[27..32]: NAM controls — gain, bass, mid, treble, mix, out (CC 23–28, §1.7).
  static const int _namToneOffset = 27;
  /// p[125]: 'N' marker (r9+). p[126]: version 1 or 2. p[127]: USB record level if v2.
  static const int _namMarkerOffset = 125;

  /// 128-byte base for presets that were never read from the device.
  ///
  /// Mirrors `firmware/v5/seed_v5_bank_r21.py` `build_effects()`: stock V3.0.4
  /// template (RAM 0x2000ae48) with node 3 = NAM enabled, every other block
  /// bypassed, NAM defaults 48/50/50/50/100/48 (r24 stored scale, as in
  /// `out/r24-build/seed_r24.py`), level 50 (0 dB), and the
  /// factory tail with the r9 marker p[125..127] = [78, 1, 7]. Must satisfy
  /// `valid_effects` (§2.3) or V5 rejects the save.
  static Uint8List _stockTemplate() {
    final bytes = Uint8List.fromList(const <int>[
      // p[0..10] node heads: model 1, bit 6 = bypass; p[3] NAM on, p[9] CAB IR 1 on
      0x41, 0x41, 0x41, 0x01, 0x41, 0x41, 0x41, 0x41, 0x41, 0x01, 0x41,
      2, 50, 0, //                       p[11..13]  WAH count, P1-P2
      2, 81, 20, 0, 0, //                p[14..18]  CMP count, P1-P4
      2, 90, 50, 50, 0, 0, 0, //         p[19..25]  EFX count, P1-P6
      7, 48, 50, 50, 50, 100, 48, //     p[26..32]  AMP count, NAM controls
      50, 50, //                         p[33..34]  AMP P7-P8 (inert since r9)
      7, 50, 50, 50, 50, 50, 50, 50, 50, 50, 50, 50, 50, // p[35..47] EQ
      2, 20, 50, 0, 0, //                p[48..52]  NG count, P1-P4
      4, 50, 50, 20, 6, 0, 0, //         p[53..59]  MOD count, P1-P6
      4, 50, 50, 50, 6, 0, 0, 0, 0, //   p[60..68]  DLY count, P1-P8
      3, 50, 50, 50, 0, //               p[69..73]  RVB count, P1-P4
      6, 0, 0, 50, 50, 0, 100, //        p[74..80]  CAB count, P1-P6
      2, 50, 50, //                      p[81..83]  SR count, P1-P2
      50, //                             p[84]      MASTER (0 dB)
      0, 0, 120, //                      p[85..87]  delay-time flag, BPM H/L
      0, //                              p[88]      route bits
      0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, // p[89..99] LINK1-11
      0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, // p[100..115] name
      1, 0, 0, 1, 2, 77, 0, 0, 0, //     p[116..124] SW, PD, format 0x4D, scenes
      78, 1, 7, //                       p[125..127] NAM marker
    ]);
    assert(bytes.length == _presetLength);
    return bytes;
  }

  /// Parse from the 128-byte r9+ preset binary format.
  ///
  /// Stores the raw bytes for round-trip-safe serialisation via [toBytes].
  ///
  /// [presetName] is an optional override. When null (the default) the name
  /// is read directly from p[100..115] (16-char NUL-padded ASCII, §2.1).
  /// Pass a non-null, non-empty string when the caller has a trusted name
  /// that should supersede whatever is in the bytes (e.g. a Hive JSON entry
  /// produced by old firmware that did not embed the name in preset bytes).
  factory Preset.fromBytes(
    Uint8List data, {
    int slotIndex = 0,
    String? presetName,
    String? namModelHash,
    String? namModelName,
    String? tone3000Id,
    String? tone3000ImageUrl,
  }) {
    if (data.length < _presetLength) {
      throw FormatException(
        'Preset data must be at least $_presetLength bytes, got ${data.length}',
      );
    }

    var chain = SignalChain.fromBytes(data);

    // Read master volume from p[84] (CC 73).
    final masterVol = data[_masterVolumeOffset].clamp(0, 100);

    // Read NAM tone controls if the r9+ marker is present at p[125..126].
    if (data[_namMarkerOffset] == 78 /* 'N' */ &&
        (data[_namMarkerOffset + 1] == 1 || data[_namMarkerOffset + 1] == 2)) {
      final tone = List<double>.generate(
        6,
        (i) => data[_namToneOffset + i].toDouble(),
      );
      chain = SignalChain(slots: chain.slots, namTone: tone, peq: chain.peq);
    }

    // Read preset name from p[100..115] (16-char NUL-padded 7-bit ASCII, §2.1).
    // Fall back to the caller-supplied override when provided; use 'Untitled'
    // when neither the bytes nor the override supply a non-empty name.
    final String resolvedName;
    if (presetName != null && presetName.isNotEmpty) {
      resolvedName = presetName; // caller override (e.g. Hive backward-compat)
    } else {
      final nameBytes = data.sublist(100, 116);
      final byteName = String.fromCharCodes(
        nameBytes.takeWhile((b) => b > 0 && b < 128),
      ).trim();
      resolvedName = byteName.isNotEmpty ? byteName : 'Untitled';
    }

    return Preset(
      name: resolvedName,
      chain: chain,
      masterVolume: masterVol,
      slotIndex: slotIndex,
      namModelHash: namModelHash,
      namModelName: namModelName,
      tone3000Id: tone3000Id,
      tone3000ImageUrl: tone3000ImageUrl,
      rawBytes: Uint8List.fromList(data.sublist(0, _presetLength)),
    );
  }

  /// Serialize to the 128-byte r9+ preset binary format.
  ///
  /// Rule §2.4-1: starts from [rawBytes] when available to preserve every
  /// byte the app does not manage (count bytes, name, BPM, scene data, etc.).
  /// Only the fields explicitly owned by the app are patched.
  /// For presets with no [rawBytes], starts from [_stockTemplate], never from
  /// a zeroed buffer.
  Uint8List toBytes() {
    final data = (rawBytes != null && rawBytes!.length >= _presetLength)
        ? Uint8List.fromList(rawBytes!.sublist(0, _presetLength))
        : _stockTemplate();

    // Patch master volume (p[84], CC 73).
    data[_masterVolumeOffset] = masterVolume.clamp(0, 100);

    // Patch NAM tone controls (p[27..32]) in the r24+ stored scale (§1.7).
    if (chain.namTone.length >= 6) {
      data[27] = chain.namTone[0].round().clamp(0, 96);  // gain   ≤96
      data[28] = chain.namTone[1].round().clamp(0, 100); // bass   ≤100 (50 = flat)
      data[29] = chain.namTone[2].round().clamp(0, 100); // mid    ≤100 (50 = flat)
      data[30] = chain.namTone[3].round().clamp(0, 100); // treble ≤100 (50 = flat)
      data[31] = chain.namTone[4].round().clamp(0, 100); // mix    ≤100 (100 = full wet)
      data[32] = chain.namTone[5].round().clamp(0, 96);  // out    ≤96
    }

    // Set NAM marker at p[125..126] (r9+ location, §2.4-6).
    // Preserve existing version (1 or 2) from the device; default to 1.
    // p[127] = USB record level, managed only via NV SysEx — do not write here.
    data[_namMarkerOffset] = 78; // 'N'
    if (data[_namMarkerOffset + 1] != 1 && data[_namMarkerOffset + 1] != 2) {
      data[_namMarkerOffset + 1] = 1; // version 1: NAM controls only
    }

    // Write preset name to p[100..115] (16-char NUL-padded 7-bit ASCII, §2.1).
    // Truncate to 16 chars; fill remainder with 0x00 (not spaces).
    final encodedName = name.length > 16 ? name.substring(0, 16) : name;
    for (var i = 0; i < 16; i++) {
      data[100 + i] =
          i < encodedName.length ? (encodedName.codeUnitAt(i) & 0x7F) : 0;
    }

    return data;
  }

  // ---- JSON serialization (Hive phone storage) ----

  /// Serialize to JSON map for Hive storage.
  ///
  /// The full signal chain is encoded as base64 via [toBytes] so that
  /// all effect slot data is preserved without recursively serializing
  /// [SignalChain] → [ChainSlot] → [EffectDefinition].
  Map<String, dynamic> toJson() => {
        'name': name,
        'bpm': bpm,
        'bankColorIndex': bankColor.index,
        'slotIndex': slotIndex,
        'namModelHash': namModelHash,
        'namModelName': namModelName,
        'tone3000Id': tone3000Id,
        'tone3000ImageUrl': tone3000ImageUrl,
        'presetBytes': base64Encode(toBytes()),
      };

  /// Reconstruct a [Preset] from a JSON map produced by [toJson].
  factory Preset.fromJson(Map<String, dynamic> json) {
    final b64 = json['presetBytes'] as String?;
    Uint8List bytes;
    if (b64 != null) {
      try {
        bytes = Uint8List.fromList(base64Decode(b64));
      } catch (_) {
        bytes = _stockTemplate();
      }
    } else {
      bytes = _stockTemplate();
    }

    // Migrate old 125-byte Hive entries to the 128-byte r9+ format.
    // p[125..126] stay 0 so the old p[27..32] are not trusted as NAM controls;
    // toBytes() writes the marker. p[127] takes the factory value 7.
    if (bytes.length == 125) {
      final padded = Uint8List(_presetLength);
      padded.setRange(0, 125, bytes);
      padded[127] = 7;
      bytes = padded;
    } else if (bytes.length < _presetLength) {
      bytes = _stockTemplate();
    }

    return Preset.fromBytes(
      bytes,
      slotIndex: json['slotIndex'] as int? ?? 0,
      presetName: json['name'] as String? ?? 'Untitled',
      namModelHash: json['namModelHash'] as String?,
      namModelName: json['namModelName'] as String?,
      tone3000Id: json['tone3000Id'] as String?,
      tone3000ImageUrl: json['tone3000ImageUrl'] as String?,
    ).copyWith(
      bpm: json['bpm'] as int? ?? 120,
      bankColor: BankColor.fromIndex(json['bankColorIndex'] as int? ?? 0),
    );
  }

  @override
  List<Object?> get props => [
        name,
        chain,
        masterVolume,
        bpm,
        bankColor,
        slotIndex,
        namModelHash,
      ];
}
