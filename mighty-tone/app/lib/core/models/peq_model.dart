import 'dart:typed_data';

import 'package:equatable/equatable.dart';

/// One band of the firmware-baked parametric EQ.
///
/// The hardware PEQ has 4 bands, each with center frequency, gain, and Q.
/// This is a pure-DSP firmware feature — not a NAM capture.
class PeqBand extends Equatable {
  /// Center frequency in Hz (20–20 000).
  final double centerFreqHz;

  /// Gain in dB (-18 to +18).
  final double gainDb;

  /// Q factor (0.3–10.0).
  final double q;

  /// Whether this band is active.
  final bool enabled;

  const PeqBand({
    required this.centerFreqHz,
    required this.gainDb,
    required this.q,
    this.enabled = true,
  });

  PeqBand copyWith({
    double? centerFreqHz,
    double? gainDb,
    double? q,
    bool? enabled,
  }) {
    return PeqBand(
      centerFreqHz: (centerFreqHz ?? this.centerFreqHz)
          .clamp(20.0, 20000.0),
      gainDb: (gainDb ?? this.gainDb).clamp(-18.0, 18.0),
      q: (q ?? this.q).clamp(0.3, 10.0),
      enabled: enabled ?? this.enabled,
    );
  }

  @override
  List<Object?> get props => [centerFreqHz, gainDb, q, enabled];
}

/// Firmware-baked 4-band parametric EQ.
///
/// Unlike other chain slots, the PEQ is always present regardless of which
/// NAM captures are loaded. It is controlled via its own MIDI CC range.
class ParametricEQ extends Equatable {
  /// The four EQ bands (always exactly 4).
  final List<PeqBand> bands;

  /// Whether the entire PEQ is active (whole-unit on/off).
  final bool enabled;

  const ParametricEQ({required this.bands, this.enabled = true});

  /// Default 4-band state: 100 Hz, 500 Hz, 2 kHz, 8 kHz — all flat.
  factory ParametricEQ.defaults() {
    return const ParametricEQ(
      bands: [
        PeqBand(centerFreqHz: 100,  gainDb: 0, q: 1.0),
        PeqBand(centerFreqHz: 500,  gainDb: 0, q: 1.0),
        PeqBand(centerFreqHz: 2000, gainDb: 0, q: 1.0),
        PeqBand(centerFreqHz: 8000, gainDb: 0, q: 1.0),
      ],
    );
  }

  ParametricEQ copyWith({List<PeqBand>? bands, bool? enabled}) {
    return ParametricEQ(
      bands: bands ?? this.bands,
      enabled: enabled ?? this.enabled,
    );
  }

  /// Return a new ParametricEQ with [band] replaced at [index].
  ParametricEQ updateBand(int index, PeqBand band) {
    assert(index >= 0 && index < bands.length, 'Band index out of range');
    final updated = List<PeqBand>.from(bands);
    updated[index] = band;
    return copyWith(bands: updated);
  }

  // ---- Binary serialization stubs ----------------------------------------

  /// Encode to bytes for the firmware PEQ protocol (placeholder layout).
  ///
  /// Layout: 4 bands × 4 bytes = 16 bytes.
  ///   byte 0: freq mapped 20–20000 → 0–127
  ///   byte 1: gain mapped -18..+18 → 0–127 (centre = 63)
  ///   byte 2: Q mapped 0.3..10 → 0–127
  ///   byte 3: 0x01 if band enabled, 0x00 if not
  Uint8List toBytes() {
    final data = Uint8List(16);
    for (var i = 0; i < bands.length && i < 4; i++) {
      final b = bands[i];
      data[i * 4 + 0] = ((b.centerFreqHz - 20) / (20000 - 20) * 127)
          .round()
          .clamp(0, 127);
      data[i * 4 + 1] = ((b.gainDb + 18) / 36 * 127)
          .round()
          .clamp(0, 127);
      data[i * 4 + 2] = ((b.q - 0.3) / (10.0 - 0.3) * 127)
          .round()
          .clamp(0, 127);
      data[i * 4 + 3] = b.enabled ? 1 : 0;
    }
    return data;
  }

  /// Decode from the firmware PEQ byte format.
  factory ParametricEQ.fromBytes(Uint8List data) {
    if (data.length < 16) return ParametricEQ.defaults();
    final bands = <PeqBand>[];
    for (var i = 0; i < 4; i++) {
      bands.add(PeqBand(
        centerFreqHz:
            data[i * 4 + 0] / 127 * (20000 - 20) + 20,
        gainDb:
            data[i * 4 + 1] / 127 * 36 - 18,
        q:
            data[i * 4 + 2] / 127 * (10.0 - 0.3) + 0.3,
        enabled: data[i * 4 + 3] != 0,
      ));
    }
    return ParametricEQ(bands: bands);
  }

  @override
  List<Object?> get props => [bands, enabled];
}
