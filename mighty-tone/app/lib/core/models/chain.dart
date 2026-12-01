import 'dart:typed_data';

import 'package:equatable/equatable.dart';

import 'effect.dart';
import 'nam_capture.dart';
import 'peq_model.dart';

// ---------------------------------------------------------------------------
// ChainSlot — one position in the signal chain.
// ---------------------------------------------------------------------------

/// One slot in the 11-slot signal chain.
///
/// Each slot holds a [NamCapture] fetched from TONE3000. The eq slot is
/// special — its [loadedCapture] is always null; use [SignalChain.peq]
/// for the firmware-baked parametric EQ controls.
class ChainSlot extends Equatable {
  final EffectSlotType slotType;

  /// Currently loaded NAM capture (null = empty / blank slot).
  final NamCapture? loadedCapture;

  /// Whether this slot passes audio (false = bypassed).
  final bool enabled;

  /// Current parameter values keyed by parameter name.
  ///
  /// Values are clamped to the range defined by [NamCapture.effectParams].
  final Map<String, double> parameters;

  const ChainSlot({
    required this.slotType,
    this.loadedCapture,
    this.enabled = false,
    this.parameters = const {},
  });

  /// Create a slot with a capture loaded and its default parameter values.
  factory ChainSlot.withCapture(
    EffectSlotType slotType,
    NamCapture capture,
  ) {
    return ChainSlot(
      slotType: slotType,
      loadedCapture: capture,
      enabled: true,
      parameters: {
        for (final p in capture.effectParams) p.name: p.defaultValue,
      },
    );
  }

  /// Create an empty slot — no capture loaded.
  factory ChainSlot.empty(EffectSlotType slotType) {
    return ChainSlot(slotType: slotType);
  }

  bool get isEmpty => loadedCapture == null;
  bool get isNotEmpty => loadedCapture != null;

  ChainSlot copyWith({
    NamCapture? loadedCapture,
    bool clearCapture = false,
    bool? enabled,
    Map<String, double>? parameters,
  }) {
    return ChainSlot(
      slotType: slotType,
      loadedCapture:
          clearCapture ? null : (loadedCapture ?? this.loadedCapture),
      enabled: enabled ?? this.enabled,
      parameters: parameters ?? this.parameters,
    );
  }

  @override
  List<Object?> get props => [slotType, loadedCapture, enabled, parameters];
}

// ---------------------------------------------------------------------------
// SignalChain — the full 11-slot chain + firmware PEQ.
// ---------------------------------------------------------------------------

/// The 11-slot signal chain plus the firmware-baked parametric EQ.
class SignalChain extends Equatable {
  final List<ChainSlot> slots;

  /// NAM tone controls (separate from slot parameters). 6 values:
  /// [Gain, Bass, Mid, Treble, Level, Master].
  final List<double> namTone;

  /// Firmware-baked 4-band parametric EQ (always present, not a capture).
  final ParametricEQ peq;

  const SignalChain({
    required this.slots,
    required this.namTone,
    required this.peq,
  });

  /// Create a chain with all 11 slots empty and default PEQ.
  factory SignalChain.empty() {
    return SignalChain(
      slots: EffectSlotType.defaultOrder.map(ChainSlot.empty).toList(),
      namTone: [
        for (final p in namToneParameters) p.defaultValue,
      ],
      peq: ParametricEQ.defaults(),
    );
  }

  /// Return a copy with slots reordered into canonical signal-engineering
  /// order: wah → comp → efx → nam → eq → gate → mod → delay → reverb →
  /// cab → sr  (see [EffectSlotType.canonicalOrder]).
  factory SignalChain.optimized(SignalChain source) {
    final reordered = EffectSlotType.canonicalOrder.map((type) {
      return source.slotForType(type) ?? ChainSlot.empty(type);
    }).toList();
    return SignalChain(
      slots: reordered,
      namTone: source.namTone,
      peq: source.peq,
    );
  }

  // ---- Accessors ----------------------------------------------------------

  ChainSlot slotAt(int index) => slots[index];

  ChainSlot? slotForType(EffectSlotType type) {
    final idx = slots.indexWhere((s) => s.slotType == type);
    return idx >= 0 ? slots[idx] : null;
  }

  int indexOfType(EffectSlotType type) =>
      slots.indexWhere((s) => s.slotType == type);

  // ---- Mutations (return new immutable copies) ----------------------------

  /// Load a NAM capture into the given slot index.
  SignalChain loadCapture(int slotIndex, NamCapture capture) {
    final updated = List<ChainSlot>.from(slots);
    updated[slotIndex] = ChainSlot.withCapture(
      slots[slotIndex].slotType,
      capture,
    );
    return _copy(slots: updated);
  }

  /// Remove the loaded capture from a slot (return to blank).
  SignalChain removeCapture(int slotIndex) {
    final updated = List<ChainSlot>.from(slots);
    updated[slotIndex] = ChainSlot.empty(slots[slotIndex].slotType);
    return _copy(slots: updated);
  }

  /// Toggle bypass on a slot.
  SignalChain bypassSlot(int slotIndex, {bool? enabled}) {
    final updated = List<ChainSlot>.from(slots);
    updated[slotIndex] = slots[slotIndex].copyWith(
      enabled: enabled ?? !slots[slotIndex].enabled,
    );
    return _copy(slots: updated);
  }

  /// Set a single parameter value on a slot.
  SignalChain setParameter(int slotIndex, String paramName, double value) {
    final slot = slots[slotIndex];
    final newParams = Map<String, double>.from(slot.parameters);
    newParams[paramName] = value;
    final updated = List<ChainSlot>.from(slots);
    updated[slotIndex] = slot.copyWith(parameters: newParams);
    return _copy(slots: updated);
  }

  /// Set a NAM tone parameter by index (0–5: Gain, Bass, Mid, Treble, Level, Master).
  SignalChain setNamTone(int paramIndex, double value) {
    final newTone = List<double>.from(namTone);
    newTone[paramIndex] = value.clamp(
      namToneParameters[paramIndex].minValue,
      namToneParameters[paramIndex].maxValue,
    );
    return SignalChain(slots: slots, namTone: newTone, peq: peq);
  }

  /// Replace the parametric EQ state.
  SignalChain withPeq(ParametricEQ newPeq) {
    return SignalChain(slots: slots, namTone: namTone, peq: newPeq);
  }

  /// Reorder slots by moving from [oldIndex] to [newIndex].
  SignalChain reorderSlots(int oldIndex, int newIndex) {
    if (oldIndex == newIndex) return this;
    final updated = List<ChainSlot>.from(slots);
    final moved = updated.removeAt(oldIndex);
    updated.insert(newIndex, moved);
    return _copy(slots: updated);
  }

  SignalChain _copy({List<ChainSlot>? slots}) {
    return SignalChain(
      slots: slots ?? this.slots,
      namTone: namTone,
      peq: peq,
    );
  }

  // ---- Binary serialization (128-byte preset format, r9+) ----------------

  /// Serialize to the NUX 128-byte r9+ preset binary format.
  ///
  /// **Always** starts from [_chainStockTemplate] — a valid stock preset
  /// template that satisfies the firmware's `valid_effects` gate (§2.3).
  /// Never starts from a zeroed buffer: zeroing bytes 0–127 and writing only
  /// the modelled fields causes `valid_effects` to fail on save because the
  /// count bytes and WAH/EQ constant bytes become 0.
  ///
  /// For round-trip-safe serialisation of device-read presets, use
  /// [Preset.toBytes] instead — it starts from [Preset.rawBytes] when
  /// available and only patches the bytes the app owns (§2.4-1).
  Uint8List toBytes() {
    // Rule §2.4-1 / §2.3: start from a valid stock template, never from zeros.
    final data = _chainStockTemplate();

    // Update head bytes: preserve the model index from the template; only
    // set or clear the bypass bit (bit 6 = 0x40) according to slot.enabled.
    // Node N's head byte lives at p[N] (§2.1) — not at i*8.
    for (final slot in slots) {
      final nodeId = slot.slotType.index; // 0–10 matches firmware node IDs
      if (nodeId >= 11) continue;
      final current = data[nodeId];
      data[nodeId] = slot.enabled
          ? current & ~0x40  // clear bypass bit
          : current | 0x40;  // set   bypass bit
    }

    // Write chain link order at p[89..99] (§2.1 LINK1–LINK11).
    data.setRange(89, 100, linkOrderBytes(slots));

    // Write NAM tone controls (p[27..32]) in the r24+ stored scale (§1.7).
    if (namTone.length >= 6) {
      data[27] = namTone[0].round().clamp(0, 96);  // gain   ≤96
      data[28] = namTone[1].round().clamp(0, 100); // bass   ≤100 (50 = flat)
      data[29] = namTone[2].round().clamp(0, 100); // mid    ≤100 (50 = flat)
      data[30] = namTone[3].round().clamp(0, 100); // treble ≤100 (50 = flat)
      data[31] = namTone[4].round().clamp(0, 100); // mix    ≤100 (100 = full wet)
      data[32] = namTone[5].round().clamp(0, 96);  // out    ≤96
    }

    // Preserve NAM marker from stock template at p[125..126] (r9+ location §2.4-6).
    // The stock template already carries p[125..127] = [78, 1, 7]; no write needed.

    return data;
  }

  /// Chain link order for p[89..99], always valid for the firmware:
  /// p[89] = 0 (WAH), p[99] = 10 (SR), p[90..98] = a permutation of 1..9.
  ///
  /// Node ids 1..9 keep their relative order from [slots]; duplicates and
  /// endpoints found mid-chain are dropped, and missing ids are appended in
  /// ascending order.
  static List<int> linkOrderBytes(List<ChainSlot> slots) {
    final middle = <int>[];
    for (final slot in slots) {
      final id = slot.slotType.nodeId;
      if (id >= 1 && id <= 9 && !middle.contains(id)) middle.add(id);
    }
    for (var id = 1; id <= 9; id++) {
      if (!middle.contains(id)) middle.add(id);
    }
    return [0, ...middle, 10];
  }

  /// 128-byte stock preset template — identical to [Preset._stockTemplate].
  ///
  /// Defined here (not imported from [Preset]) to avoid a circular dependency.
  /// Keep this in sync with the copy in `preset.dart`.  Mirrors
  /// `firmware/v5/seed_v5_bank_r21.py` `build_effects()`: stock V3.0.4
  /// template (RAM 0x2000ae48) with node 3 = NAM enabled, every other block
  /// bypassed, NAM defaults 48/50/50/50/100/48 (r24 stored scale, as in
  /// `out/r24-build/seed_r24.py`), level 50 (0 dB), and the
  /// factory tail with the r9 marker p[125..127] = [78, 1, 7].  Must satisfy
  /// `valid_effects` (§2.3) or V5 rejects the save.
  static Uint8List _chainStockTemplate() {
    return Uint8List.fromList(const <int>[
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
  }

  /// Parse a signal chain from the NUX 128-byte r9+ preset binary format.
  ///
  /// NAM captures are NOT embedded in preset bytes — they are loaded
  /// separately via TONE3000 protocol. Only slot order and enabled states
  /// are decoded here.
  factory SignalChain.fromBytes(Uint8List data) {
    if (data.length < 100) {
      throw const FormatException('Preset data too short');
    }

    // Read chain order from bytes 89-99.
    final slotOrder = <EffectSlotType>[];
    for (var i = 0; i < 11; i++) {
      final typeIdx = data[89 + i];
      slotOrder.add(typeIdx < EffectSlotType.values.length
          ? EffectSlotType.values[typeIdx]
          : EffectSlotType.defaultOrder[i]);
    }

    // Build slots from order; captures are loaded separately via TONE3000.
    // Node N's head byte lives at p[N] (§2.1); slotType.index == N.
    final slots = List<ChainSlot>.generate(slotOrder.length, (i) {
      final slotType = slotOrder[i];
      final nodeId = slotType.index; // 0–10
      if (nodeId >= 11 || nodeId >= data.length) return ChainSlot.empty(slotType);

      final typeByte = data[nodeId]; // p[N] is node N's head byte
      final enabled = (typeByte & 0x40) == 0 && typeByte != 0;
      // Slot is empty until a capture is loaded from TONE3000
      return ChainSlot(slotType: slotType, enabled: enabled);
    });

    // Read NAM tone if r9+ marker is present at p[125..126].
    // Defaults: 48/50/50/50/100/48 (gain/bass/mid/treble/mix/out, r24 scale).
    // Note: p[33..34] are plain AMP P7/P8 since r9 and must NOT be used as a marker.
    List<double> namTone = [48, 50, 50, 50, 100, 48];
    if (data.length >= 128 &&
        data[125] == 78 /* 'N' */ &&
        (data[126] == 1 || data[126] == 2)) {
      namTone = List<double>.generate(
        6,
        (i) => data[27 + i].toDouble(),
      );
    }

    return SignalChain(
      slots: slots,
      namTone: namTone,
      peq: ParametricEQ.defaults(),
    );
  }

  @override
  List<Object?> get props => [slots, namTone, peq];
}
