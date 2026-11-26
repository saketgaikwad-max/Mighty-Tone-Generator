/// DaisySP DSP effect catalog for the Space Tones firmware extension (Plan A).
///
/// Plan A effects require no SDRAM — they run from internal MCU RAM only.
/// New effects can be added here as the firmware supports them.
library;

// ---------------------------------------------------------------------------
// DspParam — one adjustable parameter of a DaisySP effect.
// ---------------------------------------------------------------------------

/// A single knob/fader parameter for a DaisySP effect algorithm.
///
/// [min] and [max] define the UI slider range (in [unit]).
/// [defaultValue] is the initial value shown in the DSP Library sheet.
/// The firmware CC mapping is: CC value 0–127 = min–max (linear).
class DspParam {
  final String name;
  final double min;
  final double max;
  final double defaultValue;

  /// Unit suffix shown in the fader readout (e.g. 'Hz', '%', '').
  final String unit;

  const DspParam({
    required this.name,
    required this.min,
    required this.max,
    required this.defaultValue,
    this.unit = '',
  });
}

// ---------------------------------------------------------------------------
// DspEffect — one algorithm in the DaisySP catalog.
// ---------------------------------------------------------------------------

/// A DaisySP DSP algorithm available for assignment to any of the 9 slots.
///
/// [algoId] must match the firmware algo_id used in the NS op NC command:
///   0 = Stock (restore default), 1 = Tremolo, 2 = Phaser, 3 = Auto Wah.
///
/// [param0] is p0Raw in NS op NW (rate / sensitivity; 0–127).
/// [param1] is p1Raw in NS op NW (depth / Q; 0–127, or 0 if unused).
class DspEffect {
  final int algoId;
  final String name;

  /// Broad category label for grouping in the DSP Library sheet.
  final String category;

  /// One-sentence description shown below the effect name.
  final String description;

  /// Short icon string (emoji or 1–2 character label) for the icon badge.
  final String icon;

  final DspParam param0;
  final DspParam param1;

  const DspEffect({
    required this.algoId,
    required this.name,
    required this.category,
    required this.description,
    required this.icon,
    required this.param0,
    required this.param1,
  });
}

// ---------------------------------------------------------------------------
// kDspCatalog — Plan A effect catalog (4 effects, no SDRAM required).
// ---------------------------------------------------------------------------

/// Complete catalog of DaisySP effects available on the Plan A firmware.
///
/// Order here determines the display order in the DSP Library sheet.
/// The [DspEffect.category] field drives the category grouping.
const List<DspEffect> kDspCatalog = [
  // ── Default ──────────────────────────────────────────────────────────────
  DspEffect(
    algoId: 0,
    name: 'Stock',
    category: 'Default',
    description: 'Restore original slot effect',
    icon: '\u21ba', // ↺ counterclockwise arrow
    param0: DspParam(name: 'N/A', min: 0, max: 1, defaultValue: 0),
    param1: DspParam(name: 'N/A', min: 0, max: 1, defaultValue: 0),
  ),

  // ── Modulation ───────────────────────────────────────────────────────────
  DspEffect(
    algoId: 1,
    name: 'Tremolo',
    category: 'Modulation',
    description: 'LFO amplitude modulation — pulsing volume effect',
    icon: '~',
    param0: DspParam(name: 'Rate',  min: 1,  max: 10,  defaultValue: 2,  unit: 'Hz'),
    param1: DspParam(name: 'Depth', min: 0,  max: 100, defaultValue: 70, unit: '%'),
  ),
  DspEffect(
    algoId: 2,
    name: 'Phaser',
    category: 'Modulation',
    description: 'Allpass phaser with LFO sweep',
    icon: '\u2248', // ≈ approximately equal
    param0: DspParam(name: 'Rate',  min: 1, max: 5,   defaultValue: 1,  unit: 'Hz'),
    param1: DspParam(name: 'Depth', min: 0, max: 100, defaultValue: 60, unit: '%'),
  ),

  // ── Filter ───────────────────────────────────────────────────────────────
  DspEffect(
    algoId: 3,
    name: 'Auto Wah',
    category: 'Filter',
    description: 'Envelope-follower filter — wah that responds to pick attack',
    icon: 'AW',
    param0: DspParam(name: 'Sensitivity', min: 0, max: 100, defaultValue: 80, unit: '%'),
    param1: DspParam(name: 'Q',           min: 0, max: 100, defaultValue: 50, unit: '%'),
  ),
];
