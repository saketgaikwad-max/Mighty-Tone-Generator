import 'package:equatable/equatable.dart';

import 'effect.dart';

// ---------------------------------------------------------------------------
// Gear type enum — covers every TONE3000 capture category.
// ---------------------------------------------------------------------------

/// What category of gear a NAM capture models.
///
/// Every chain slot (gate, comp, drive, amp, cab, mod, delay, reverb) is
/// filled by a NAM capture of the matching gear type. The only exception is
/// the firmware-baked parametric EQ ([ParametricEQ]), which is not a capture.
enum NamGearType {
  amp,
  ampCab,  // amp + cab in one capture (saves two slots)
  cab,
  drive,   // overdrive, distortion, fuzz
  comp,    // compressor
  gate,    // noise gate
  mod,     // modulation: chorus, flanger, phaser, tremolo
  delay,
  reverb,
  eq,      // graphic / parametric EQ capture (rare — PEQ is firmware-baked)
  multi,   // multi-effect capture
  pedal;   // generic pedal / other

  String get displayName => switch (this) {
        amp    => 'Amp',
        ampCab => 'Amp + Cab',
        cab    => 'Cabinet',
        drive  => 'Drive',
        comp   => 'Compressor',
        gate   => 'Gate',
        mod    => 'Modulation',
        delay  => 'Delay',
        reverb => 'Reverb',
        eq     => 'EQ',
        multi  => 'Multi',
        pedal  => 'Pedal',
      };

  /// Short badge label (uppercase).
  String get shortLabel => switch (this) {
        amp    => 'AMP',
        ampCab => 'AMP+CAB',
        cab    => 'CAB',
        drive  => 'DRIVE',
        comp   => 'COMP',
        gate   => 'GATE',
        mod    => 'MOD',
        delay  => 'DELAY',
        reverb => 'REVERB',
        eq     => 'EQ',
        multi  => 'MULTI',
        pedal  => 'PEDAL',
      };
}

// ---------------------------------------------------------------------------
// Which NAM model architecture was used for training.
// ---------------------------------------------------------------------------

enum NamModelType {
  a2Lite,
  a2Full;

  String get displayName => switch (this) {
        a2Lite => 'A2 Lite',
        a2Full => 'A2 Full',
      };
}

// ---------------------------------------------------------------------------
// TONE3000 metadata attached to a NAM capture listing.
// ---------------------------------------------------------------------------

class NamCaptureMetadata extends Equatable {
  final String? tone3000Id;
  final String? imageUrl;
  final String? creatorName;
  final int downloadCount;
  final String? description;
  final String? license;

  const NamCaptureMetadata({
    this.tone3000Id,
    this.imageUrl,
    this.creatorName,
    this.downloadCount = 0,
    this.description,
    this.license,
  });

  const NamCaptureMetadata.empty()
      : tone3000Id = null,
        imageUrl = null,
        creatorName = null,
        downloadCount = 0,
        description = null,
        license = null;

  NamCaptureMetadata copyWith({
    String? tone3000Id,
    String? imageUrl,
    String? creatorName,
    int? downloadCount,
    String? description,
    String? license,
  }) {
    return NamCaptureMetadata(
      tone3000Id: tone3000Id ?? this.tone3000Id,
      imageUrl: imageUrl ?? this.imageUrl,
      creatorName: creatorName ?? this.creatorName,
      downloadCount: downloadCount ?? this.downloadCount,
      description: description ?? this.description,
      license: license ?? this.license,
    );
  }

  @override
  List<Object?> get props =>
      [tone3000Id, imageUrl, creatorName, downloadCount, description, license];
}

// ---------------------------------------------------------------------------
// NAM capture — the core unit of the all-NAM signal chain.
// ---------------------------------------------------------------------------

/// A single NAM capture (neural amp model file).
///
/// Every chain slot is filled by a [NamCapture] fetched from TONE3000.
/// The capture's [effectParams] list drives the per-slot fader UI.
class NamCapture extends Equatable {
  /// Display name shown in the library and chain block.
  final String name;

  /// SHA-256 hash of the .nam file — the unique identifier.
  final String sha256Hash;

  /// File size in bytes.
  final int sizeBytes;

  /// What gear category this capture models.
  final NamGearType gearType;

  /// Architecture used during training.
  final NamModelType modelType;

  /// TONE3000 and social metadata.
  final NamCaptureMetadata metadata;

  /// Device amp slot index (0–6). Null means only stored on phone.
  final int? ampSlotIndex;

  /// Whether this capture file exists on the phone's local storage.
  final bool isOnDevice;

  /// Knobs/faders the capture exposes in the effect editor.
  ///
  /// Populated from TONE3000 metadata when available.
  /// Defaults to a single generic Level fader when not specified.
  final List<EffectParameter> effectParams;

  const NamCapture({
    required this.name,
    required this.sha256Hash,
    required this.sizeBytes,
    this.gearType = NamGearType.amp,
    this.modelType = NamModelType.a2Lite,
    this.metadata = const NamCaptureMetadata.empty(),
    this.ampSlotIndex,
    this.isOnDevice = false,
    this.effectParams = const [
      EffectParameter(name: 'Level', defaultValue: 100),
    ],
  });

  /// Whether this capture is currently loaded in one of the 7 amp slots.
  bool get isLoadedOnAmp => ampSlotIndex != null;

  /// Whether this capture is only on the phone (not on the amp).
  bool get isLocalOnly => !isLoadedOnAmp && isOnDevice;

  NamCapture copyWith({
    String? name,
    String? sha256Hash,
    int? sizeBytes,
    NamGearType? gearType,
    NamModelType? modelType,
    NamCaptureMetadata? metadata,
    int? ampSlotIndex,
    bool clearAmpSlot = false,
    bool? isOnDevice,
    List<EffectParameter>? effectParams,
  }) {
    return NamCapture(
      name: name ?? this.name,
      sha256Hash: sha256Hash ?? this.sha256Hash,
      sizeBytes: sizeBytes ?? this.sizeBytes,
      gearType: gearType ?? this.gearType,
      modelType: modelType ?? this.modelType,
      metadata: metadata ?? this.metadata,
      ampSlotIndex:
          clearAmpSlot ? null : (ampSlotIndex ?? this.ampSlotIndex),
      isOnDevice: isOnDevice ?? this.isOnDevice,
      effectParams: effectParams ?? this.effectParams,
    );
  }

  // ---- Hive serialization (no code generation) --------------------------

  /// Serialises to a plain [Map] suitable for storage in a Hive box.
  ///
  /// The enum fields are stored as their [name] string so that renamed values
  /// can be handled gracefully by [fromMap]'s `orElse` fallback.
  ///
  /// [effectParams] is intentionally omitted: locally-imported captures always
  /// use the default `[Level]` param, and TONE3000 params are re-fetched live.
  ///
  /// Callers may add an extra `'filePath'` key for local-file captures before
  /// persisting; that key is not part of the model but is used by
  /// [NamLibraryNotifier._loadInitialState] for file-existence checks.
  Map<String, dynamic> toMap() => {
        'name': name,
        'sha256Hash': sha256Hash,
        'sizeBytes': sizeBytes,
        'gearType': gearType.name,
        'modelType': modelType.name,
        'isOnDevice': isOnDevice,
        'ampSlotIndex': ampSlotIndex,
        'tone3000Id': metadata.tone3000Id,
        'imageUrl': metadata.imageUrl,
        'creatorName': metadata.creatorName,
        'downloadCount': metadata.downloadCount,
        'description': metadata.description,
        'license': metadata.license,
      };

  /// Deserialises a [NamCapture] from a plain map (e.g. read from Hive).
  ///
  /// All fields fall back to safe defaults so a corrupt / partial entry
  /// never crashes the app.
  factory NamCapture.fromMap(Map<String, dynamic> m) => NamCapture(
        name: m['name'] as String? ?? '',
        sha256Hash: m['sha256Hash'] as String? ?? '',
        sizeBytes: (m['sizeBytes'] as num?)?.toInt() ?? 0,
        gearType: NamGearType.values.firstWhere(
          (e) => e.name == m['gearType'],
          orElse: () => NamGearType.amp,
        ),
        modelType: NamModelType.values.firstWhere(
          (e) => e.name == m['modelType'],
          orElse: () => NamModelType.a2Lite,
        ),
        isOnDevice: m['isOnDevice'] as bool? ?? false,
        ampSlotIndex: m['ampSlotIndex'] as int?,
        metadata: NamCaptureMetadata(
          tone3000Id: m['tone3000Id'] as String?,
          imageUrl: m['imageUrl'] as String?,
          creatorName: m['creatorName'] as String?,
          downloadCount: (m['downloadCount'] as num?)?.toInt() ?? 0,
          description: m['description'] as String?,
          license: m['license'] as String?,
        ),
      );

  @override
  List<Object?> get props => [sha256Hash, ampSlotIndex, isOnDevice];
}
