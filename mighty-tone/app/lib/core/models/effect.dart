import 'package:equatable/equatable.dart';

// ---------------------------------------------------------------------------
// Signal chain slot types — fixed 11-slot architecture.
// ---------------------------------------------------------------------------

/// Fixed slot positions in the signal chain.
///
/// **Enum ordinals match firmware audio-chain node indices 0–10.**
/// CC n selects the effect type for node n; CC values are defined in
/// [CC.wahType]…[CC.srType] in `midi_protocol.dart`.
///
/// Hardware order (CC 0–10, matching [defaultOrder]):
///   wah(0) → comp(1) → efx(2) → nam(3) → eq(4) → gate(5)
///   → mod(6) → delay(7) → reverb(8) → cab(9) → sr(10)
enum EffectSlotType {
  wah,    // 0: WAH / Expression  (CC 0 = wahType)
  comp,   // 1: Compressor        (CC 1 = compType)
  efx,    // 2: EFX               (CC 2 = efxType)
  nam,    // 3: AMP / NAM         (CC 3 = ampType)
  eq,     // 4: Graphic EQ        (CC 4 = eqType)
  gate,   // 5: Noise Gate        (CC 5 = gateType)
  mod,    // 6: Modulation        (CC 6 = modType)
  delay,  // 7: Delay             (CC 7 = delayType)
  reverb, // 8: Reverb            (CC 8 = reverbType)
  cab,    // 9: Cabinet / IR      (CC 9 = cabType)
  sr;     // 10: Send / Return    (CC 10 = srType)

  String get displayName => switch (this) {
        wah    => 'WAH',
        comp   => 'Compressor',
        efx    => 'EFX',
        nam    => 'NAM',
        eq     => 'EQ',
        gate   => 'Gate',
        mod    => 'Modulation',
        delay  => 'Delay',
        reverb => 'Reverb',
        cab    => 'Cabinet',
        sr     => 'Send/Return',
      };

  /// Short badge label (uppercase).
  String get shortName => switch (this) {
        wah    => 'WAH',
        comp   => 'COMP',
        efx    => 'EFX',
        nam    => 'NAM',
        eq     => 'EQ',
        gate   => 'GATE',
        mod    => 'MOD',
        delay  => 'DELAY',
        reverb => 'REVERB',
        cab    => 'CAB',
        sr     => 'SR',
      };

  /// Firmware audio-chain node id (0–10) — identical to the enum ordinal.
  int get nodeId => index;

  /// Plan A light-DSP slot (0–8) for this node, or null for the WAH (0) and
  /// SR (10) endpoints. `active_chain.cpp` only intercepts node ids 1..9 and
  /// indexes `g_slot_algo[nodeId - 1]`.
  int? get planASlot => (nodeId >= 1 && nodeId <= 9) ? nodeId - 1 : null;

  /// Hardware node order — ordinals map 1:1 to firmware CC indices 0–10.
  static const List<EffectSlotType> defaultOrder = [
    wah, comp, efx, nam, eq, gate, mod, delay, reverb, cab, sr,
  ];

  /// Canonical signal-engineering order — same as [defaultOrder] because the
  /// firmware processes nodes in CC-index sequence.
  ///
  /// wah → comp → efx → nam → eq → gate → mod → delay → reverb → cab → sr
  static const List<EffectSlotType> canonicalOrder = [
    wah, comp, efx, nam, eq, gate, mod, delay, reverb, cab, sr,
  ];
}

// ---------------------------------------------------------------------------
// Parameter types
// ---------------------------------------------------------------------------

/// How a parameter is controlled in the UI.
enum ParamType { continuous, toggle, selector }

/// One knob/fader/switch on a NAM capture or firmware EQ band.
class EffectParameter extends Equatable {
  final String name;
  final double minValue;
  final double maxValue;
  final double defaultValue;
  final ParamType paramType;

  /// Label options for selector-type params (e.g. wah types, modes).
  final List<String> options;

  const EffectParameter({
    required this.name,
    required this.defaultValue,
    this.minValue = 0,
    this.maxValue = 100,
    this.paramType = ParamType.continuous,
    this.options = const [],
  });

  @override
  List<Object?> get props =>
      [name, minValue, maxValue, defaultValue, paramType, options];
}

/// Shell class kept for serialization compatibility.
///
/// No instances of this exist in the new all-NAM architecture — the stock
/// NUX effect catalog has been removed. See [NamCapture.effectParams].
class EffectDefinition extends Equatable {
  final int nuxIndex;
  final String name;
  final EffectSlotType category;
  final List<EffectParameter> parameters;
  final int? defaultCabIndex;

  const EffectDefinition({
    required this.nuxIndex,
    required this.name,
    required this.category,
    required this.parameters,
    this.defaultCabIndex,
  });

  @override
  List<Object?> get props => [nuxIndex, name, category];
}

// NAM captures replace stock effects — see NamCapture.effectParams.
// All gateEffects, compEffects, driveEffects, ampEffects, cabEffects,
// eqEffects, modEffects, delayEffects, reverbEffects, extraFxEffects and
// effectsForSlot() have been removed.

// ---------------------------------------------------------------------------
// Stock NUX DSP effect catalog
// ---------------------------------------------------------------------------

/// Minimal descriptor for one stock NUX DSP effect algorithm.
///
/// [index] is the lower-6-bit value of the slot header byte, identical to
/// the effect-type CC value sent to select this algorithm.
/// [name] is the display name as shown on the hardware.
class StockEffect {
  final int index;
  final String name;

  const StockEffect(this.index, this.name);
}

/// Catalog of stock NUX DSP effect algorithms available on the Mighty Space.
///
/// Keys are [EffectSlotType] values; each list maps effect-type index
/// (lower 6 bits of slot header / CC value) to a human-readable name.
/// Only the five most important slot types are catalogued here; WAH, EFX,
/// Cabinet, and SR catalogs can be added when needed.
const Map<EffectSlotType, List<StockEffect>> nuxEffectCatalog = {

  // ---- Compressor (node 1, CC 1 = compType) -------------------------------
  EffectSlotType.comp: [
    StockEffect(0, 'Rose Comp'),
    StockEffect(1, 'K Comp'),
    StockEffect(2, 'Studio Comp'),
  ],

  // ---- AMP / NAM (node 3, CC 3 = ampType) --------------------------------
  EffectSlotType.nam: [
    StockEffect(0,  'JZ120'),
    StockEffect(1,  'Twin'),
    StockEffect(2,  'Deluxe'),
    StockEffect(3,  'BF Double'),
    StockEffect(4,  'JTM45'),
    StockEffect(5,  'Plexi'),
    StockEffect(6,  'JCM800'),
    StockEffect(7,  'AFD'),
    StockEffect(8,  'SLO100'),
    StockEffect(9,  'FIREMAN'),
    StockEffect(10, 'DUAL REC'),
    StockEffect(11, 'DIE VH4'),
    StockEffect(12, 'B-MAN'),
    StockEffect(13, 'MATCH D'),
    StockEffect(14, '65 BASSGUY'),
    StockEffect(15, 'AC30'),
    StockEffect(16, 'Brit 2000'),
  ],

  // ---- Modulation (node 6, CC 6 = modType) --------------------------------
  EffectSlotType.mod: [
    StockEffect(0, 'Chorus'),
    StockEffect(1, 'Flanger'),
    StockEffect(2, 'Phaser'),
    StockEffect(3, 'Tremolo'),
    StockEffect(4, 'Vibrato'),
  ],

  // ---- Delay (node 7, CC 7 = delayType) -----------------------------------
  EffectSlotType.delay: [
    StockEffect(0, 'Digital Delay'),
    StockEffect(1, 'Analog Delay'),
    StockEffect(2, 'Tape Echo'),
    StockEffect(3, 'Mod Delay'),
  ],

  // ---- Reverb (node 8, CC 8 = reverbType) ---------------------------------
  EffectSlotType.reverb: [
    StockEffect(0, 'Hall'),
    StockEffect(1, 'Room'),
    StockEffect(2, 'Plate'),
    StockEffect(3, 'Spring'),
    StockEffect(4, 'Studio'),
    StockEffect(5, 'Mod Reverb'),
    StockEffect(6, 'Cave'),
  ],
};

// ---------------------------------------------------------------------------
// NAM tone controls — 6 fixed parameters, always present in the NAM slot.
// ---------------------------------------------------------------------------

/// Fixed NAM tone knobs sent as MIDI CC alongside the loaded capture.
///
/// r24+ stored scale (p[27..32]): gain/out 0–96 (48 = 0 dB; firmware clamps
/// 97–100 to 96), bass/mid/treble 0–100 (50 = flat, remapped v*24/100).
const namToneParameters = [
  EffectParameter(name: 'Gain',   defaultValue: 48, minValue: 0, maxValue: 96),
  EffectParameter(name: 'Bass',   defaultValue: 50, minValue: 0, maxValue: 100),
  EffectParameter(name: 'Mid',    defaultValue: 50, minValue: 0, maxValue: 100),
  EffectParameter(name: 'Treble', defaultValue: 50, minValue: 0, maxValue: 100),
  EffectParameter(name: 'Mix',    defaultValue: 100, minValue: 0, maxValue: 100),
  EffectParameter(name: 'Output', defaultValue: 48, minValue: 0, maxValue: 96),
];
