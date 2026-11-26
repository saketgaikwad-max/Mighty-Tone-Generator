/// A2-Lite .nam → MAP2 slot converter.
///
/// Strictly validates that the input is a WaveNet A2-Lite capture at 48 kHz
/// with exactly 1871 finite float32 weights matching the A2-Lite topology.
/// Any deviation is rejected with a clear user-facing error message.
///
/// Reference: `docs/SPACE-PLATFORM-REFERENCE.md` §4.1 (MAP2 slot format).
/// Ported from: `mighty-tone/firmware/v5/src/tools/a2_model.py` and
///              `.research/mighty-nam/app/packages/nam_link/lib/src/model.dart`.
library;

import 'dart:convert';
import 'dart:typed_data';

import 'package:collection/collection.dart';

import 'tone3000_catalog.dart' show crc32;

// ═══════════════════════════════════════════════════════════════════════════
//  Public result type
// ═══════════════════════════════════════════════════════════════════════════

sealed class A2LiteResult {
  const A2LiteResult();
}

/// Successful conversion.
/// [slotBytes] is the 8 192-byte MAP2 slot, ready for the NL upload protocol.
final class A2LiteOk extends A2LiteResult {
  final Uint8List slotBytes;
  const A2LiteOk(this.slotBytes);
}

/// Validation failure.
/// [message] is a human-facing string suitable for display in the UI,
/// e.g. 'Not A2-Lite: weight count is 2048, expected 1871'.
final class A2LiteError extends A2LiteResult {
  final String message;
  const A2LiteError(this.message);
}

// ═══════════════════════════════════════════════════════════════════════════
//  Constants  (§4.1 — do NOT change without matching the firmware)
// ═══════════════════════════════════════════════════════════════════════════

/// Number of float32 weights in an A2-Lite model.  Strict: exactly 1871.
/// One extra or one fewer → rejected.
const int kA2LiteWeightCount = 1871;

/// Total size of a MAP2 slot in bytes (§2.3 V5Record.model + 0xFF padding).
const int kMap2SlotBytes = 8192;

const int _headerBytes   = 32;             // 8 × u32 header words
const int _weightsEnd    = _headerBytes + kA2LiteWeightCount * 4; // = 7 516
const int _magic         = 0x3241504d;     // 'MAP2' little-endian
const String _reqVersion = '0.7.0';
const String _reqArch    = 'WaveNet';
const int _reqRate       = 48000;
const double _maxF32     = 3.402823466e38; // max finite single-precision value

// ═══════════════════════════════════════════════════════════════════════════
//  A2-Lite topology  (must match firmware/v5/src/tools/a2_model.py exactly)
//
//  Inlined here so the app has zero dependency on the .research tree.
//  Source of truth: .research/mighty-nam/…/nam_link/lib/src/topology.dart.
// ═══════════════════════════════════════════════════════════════════════════

// ignore: lines_longer_than_80_chars
// Verbatim copy of topology.dart from the research tree — do NOT edit manually.
// Source: .research/mighty-nam/app/packages/nam_link/lib/src/topology.dart
Map<String, dynamic> _liteTopology() => jsonDecode(
  r'{"layers":[{"input_size":1,"condition_size":1,"head":{"out_channels":1,"kernel_size":16,"bias":true},"channels":3,"kernel_sizes":[6,6,6,6,6,6,6,6,6,6,6,6,6,6,15,15,6,6,6,6,6,6,6],"dilations":[1,3,7,17,41,101,239,1,3,7,17,41,101,239,1,13,1,3,7,17,41,101,239],"activation":[{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01},{"type":"LeakyReLU","negative_slope":0.01}],"bottleneck":3,"head1x1":{"active":false,"out_channels":1,"groups":1},"layer1x1":{"active":true,"groups":1},"groups_input":1,"groups_input_mixin":1,"gating_mode":["none","none","none","none","none","none","none","none","none","none","none","none","none","none","none","none","none","none","none","none","none","none","none"],"secondary_activation":[null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null],"slimmable":null,"conv_pre_film":{"active":false,"shift":true,"groups":1},"conv_post_film":{"active":false,"shift":true,"groups":1},"input_mixin_pre_film":{"active":false,"shift":true,"groups":1},"input_mixin_post_film":{"active":false,"shift":true,"groups":1},"activation_pre_film":{"active":false,"shift":true,"groups":1},"activation_post_film":{"active":false,"shift":true,"groups":1},"layer1x1_post_film":{"active":false,"shift":true,"groups":1},"head1x1_post_film":{"active":false,"shift":true,"groups":1}}],"head":null}',
) as Map<String, dynamic>;

// ═══════════════════════════════════════════════════════════════════════════
//  Converter
// ═══════════════════════════════════════════════════════════════════════════

abstract final class A2LiteConverter {
  A2LiteConverter._();

  // ── Public API ────────────────────────────────────────────────────────────

  /// Convert raw `.nam` bytes to an 8 192-byte MAP2 slot.
  ///
  /// All requirements from §4.1 are enforced:
  ///   - File ≤ 4 MB
  ///   - Valid JSON
  ///   - architecture = "WaveNet" (or SlimmableContainer with exactly one
  ///     matching A2-Lite submodel)
  ///   - version = "0.7.0"
  ///   - sample_rate = 48 000 Hz exactly
  ///   - config matches the A2-Lite topology exactly (minus head_scale)
  ///   - weight count = 1 871 exactly
  ///   - all weights are finite single-precision float32 values
  ///
  /// Returns [A2LiteOk] with the slot on success, or [A2LiteError] with a
  /// human-facing message on any failure.
  static A2LiteResult convert(Uint8List bytes) {
    if (bytes.length > 4 * 1024 * 1024) {
      return const A2LiteError('Not A2-Lite: file is too large (max 4 MB)');
    }
    try {
      return A2LiteOk(_convertInternal(bytes));
    } on _ValidationError catch (e) {
      return A2LiteError(e.message);
    } catch (e) {
      return A2LiteError('Not A2-Lite: unexpected error — $e');
    }
  }

  /// Validate a MAP2 slot that was previously serialised (e.g. from storage).
  ///
  /// Returns true only if all header fields, CRC, weight finiteness, and
  /// 0xFF padding match the §4.1 specification.
  static bool validateSlot(Uint8List slot) {
    if (slot.length != kMap2SlotBytes) return false;
    final b = ByteData.sublistView(slot);
    // Check the five fixed header words (magic, version, rate, count, bytes).
    final expected = [_magic, 1, _reqRate, kA2LiteWeightCount, kA2LiteWeightCount * 4];
    for (var i = 0; i < expected.length; i++) {
      if (b.getUint32(i * 4, Endian.little) != expected[i]) return false;
    }
    // flag1 = 1, flag0 = 0.
    if (b.getUint32(24, Endian.little) != 1) return false;
    if (b.getUint32(28, Endian.little) != 0) return false;
    // CRC over weight bytes at @20.
    if (b.getUint32(20, Endian.little) !=
        crc32(slot.sublist(_headerBytes, _weightsEnd))) {
      return false;
    }
    // All weights must be finite.
    for (var off = _headerBytes; off < _weightsEnd; off += 4) {
      if (!b.getFloat32(off, Endian.little).isFinite) return false;
    }
    // Padding must be all 0xFF.
    return slot.skip(_weightsEnd).every((b) => b == 0xff);
  }

  // ── Internal ──────────────────────────────────────────────────────────────

  static Uint8List _convertInternal(Uint8List bytes) {
    // Parse JSON — throws _ValidationError on bad input.
    final Object? decoded;
    try {
      decoded = jsonDecode(utf8.decode(bytes));
    } on FormatException catch (e) {
      throw _ValidationError('Not A2-Lite: could not parse as JSON — $e');
    }
    if (decoded is! Map<String, dynamic>) {
      throw const _ValidationError('Not A2-Lite: not a valid NAM JSON file');
    }

    // Extract the model map (direct WaveNet or one submodel from SlimmableContainer).
    final model = decoded['architecture'] == 'SlimmableContainer'
        ? _extractSlimmable(decoded)
        : decoded;

    return _validateAndBuild(model);
  }

  // ── SlimmableContainer ────────────────────────────────────────────────────

  /// Finds exactly one A2-Lite compatible submodel inside a SlimmableContainer.
  /// Throws [_ValidationError] on any structural problem.
  static Map<String, dynamic> _extractSlimmable(Map<String, dynamic> outer) {
    final version = outer['version'];
    if (version != _reqVersion) {
      throw _ValidationError(
          'Not A2-Lite: SlimmableContainer version is $version, '
          'expected $_reqVersion');
    }
    final config  = outer['config'];
    final subList = config is Map ? config['submodels'] : null;
    if (subList is! List) {
      throw const _ValidationError(
          'Not A2-Lite: SlimmableContainer has no submodels array');
    }

    final matches = <Map<String, dynamic>>[];
    for (final sub in subList) {
      if (sub is! Map || sub['model'] is! Map<String, dynamic>) continue;
      final m = Map<String, dynamic>.from(sub['model'] as Map);
      // Inherit sample_rate from the container when not set on the submodel.
      if (!m.containsKey('sample_rate')) {
        m['sample_rate'] = outer['sample_rate'];
      }
      // Quick pre-filter before the full topology check.
      if (m['version'] == _reqVersion &&
          m['architecture'] == _reqArch &&
          m['sample_rate'] == _reqRate) {
        matches.add(m);
      }
    }

    return switch (matches.length) {
      0 => throw const _ValidationError(
          'Not A2-Lite: no compatible A2 Lite submodel found in '
          'SlimmableContainer'),
      1 => matches.single,
      _ => throw const _ValidationError(
          'Not A2-Lite: more than one compatible submodel — ambiguous'),
    };
  }

  // ── Strict validation ─────────────────────────────────────────────────────

  static Uint8List _validateAndBuild(Map<String, dynamic> model) {
    // 1. Version / architecture / sample_rate.
    final version = model['version'];
    if (version != _reqVersion) {
      throw _ValidationError(
          'Not A2-Lite: version is $version, expected $_reqVersion');
    }
    final arch = model['architecture'];
    if (arch != _reqArch) {
      throw _ValidationError(
          'Not A2-Lite: architecture is $arch, expected $_reqArch '
          '(standard / feather / nano NAM files are not supported)');
    }
    final rate = model['sample_rate'];
    if (rate != _reqRate) {
      throw _ValidationError(
          'Not A2-Lite: sample rate is $rate Hz, expected $_reqRate Hz');
    }

    // 2. Topology check (strips head_scale first — not stored in the slot).
    final rawConfig = model['config'];
    if (rawConfig is! Map<String, dynamic>) {
      throw const _ValidationError('Not A2-Lite: missing model config object');
    }
    final config    = Map<String, dynamic>.from(rawConfig);
    final headScale = config.remove('head_scale');
    if (headScale is! num || !(headScale as num).isFinite) {
      throw const _ValidationError(
          'Not A2-Lite: missing or non-finite head_scale in config');
    }
    if (!const DeepCollectionEquality().equals(config, _liteTopology())) {
      throw const _ValidationError(
          'Not A2-Lite: config does not match the A2 Lite topology '
          '(wrong channels, kernel sizes, dilations, or FiLM settings)');
    }

    // 3. Weight count — the strict §4.1 check.
    final weights = model['weights'];
    if (weights is! List) {
      throw const _ValidationError('Not A2-Lite: missing weights array');
    }
    final count = (weights as List).length;
    if (count != kA2LiteWeightCount) {
      throw _ValidationError(
          'Not A2-Lite: weight count is $count, '
          'expected $kA2LiteWeightCount');
    }

    // 4. All weights must be finite float32-range values.
    for (var i = 0; i < kA2LiteWeightCount; i++) {
      final w = weights[i];
      if (w is! num) {
        throw _ValidationError(
            'Not A2-Lite: weight[$i] is ${w.runtimeType}, expected num');
      }
      final d = (w as num).toDouble();
      if (!d.isFinite || d.abs() > _maxF32) {
        throw _ValidationError(
            'Not A2-Lite: weight[$i] = $w is not a finite float32 value');
      }
    }

    // 5. Build MAP2 slot.
    return _buildSlot(weights);
  }

  // ── MAP2 slot builder  (§4.1) ─────────────────────────────────────────────
  //
  // Offset  Size   Value
  //  @0     u32    'MAP2'  0x3241504d  (magic)
  //  @4     u32    1                   (version)
  //  @8     u32    48 000              (sample rate)
  //  @12    u32    1 871               (weight count)
  //  @16    u32    7 484               (weight bytes = count × 4)
  //  @20    u32    crc32(slot[32..7515])
  //  @24    u32    1                   (flag1)
  //  @28    u32    0                   (flag0)
  //  @32    f32[1871]  weights, little-endian
  //  @7516..8191   0xFF

  static Uint8List _buildSlot(List<dynamic> weights) {
    final slot = Uint8List(kMap2SlotBytes)..fillRange(0, kMap2SlotBytes, 0xff);
    final view  = ByteData.sublistView(slot);

    // Write weights at offset 32.
    for (var i = 0; i < kA2LiteWeightCount; i++) {
      view.setFloat32(
        _headerBytes + i * 4,
        (weights[i] as num).toDouble(),
        Endian.little,
      );
    }

    // CRC32 over the weight bytes (slot[32..7515]).
    final wCrc = crc32(slot.sublist(_headerBytes, _weightsEnd));

    // Write 8-word header.
    final hdr = <int>[
      _magic,
      1,
      _reqRate,
      kA2LiteWeightCount,
      kA2LiteWeightCount * 4,
      wCrc, // @20
      1,    // flag1 @24
      0,    // flag0 @28
    ];
    for (var i = 0; i < hdr.length; i++) {
      view.setUint32(i * 4, hdr[i], Endian.little);
    }

    return slot;
  }
}

// ═══════════════════════════════════════════════════════════════════════════
//  Private exception
// ═══════════════════════════════════════════════════════════════════════════

class _ValidationError implements Exception {
  final String message;
  const _ValidationError(this.message);
}
