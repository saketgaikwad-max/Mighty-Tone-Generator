import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:test/test.dart';
import 'package:space_tones/core/state/amp_state.dart';

// ═══════════════════════════════════════════════════════════════════════════
//  NAM tone CC wiring test
//
//  Verifies that setNamTone(gain:g, bass:b, mid:m, treble:t, output:o) sends:
//    CC 23 = gain   (ampPara1)
//    CC 24 = bass   (ampPara2)
//    CC 25 = mid    (ampPara3)
//    CC 26 = treble (ampPara4)
//    CC 27 = mix    → MUST NOT be sent (firmware keeps at 100)
//    CC 28 = output (ampPara6)
//
//  Source: SPACE-PLATFORM-REFERENCE §1.7 (authoritative).
// ═══════════════════════════════════════════════════════════════════════════

/// Build a container that captures outgoing MIDI bytes via [midiSendProvider].
///
/// No real BLE connection is needed; [midiSendProvider] is overridden with a
/// simple list accumulator, bypassing all connection checks.
ProviderContainer _containerWithCapture(List<Uint8List> sink) {
  final c = ProviderContainer(overrides: [
    midiSendProvider.overrideWithValue((bytes) => sink.add(Uint8List.fromList(bytes))),
  ]);
  addTearDown(c.dispose);
  return c;
}

/// Extract `{ccNumber: value}` from a list of BLE-MIDI CC messages.
///
/// BLE-MIDI CC format: `[0x80, 0x80, 0xB0, ccNumber, value]`
/// Only parses messages that are Control Change (byte[2] == 0xB0).
Map<int, int> _parseCcs(List<Uint8List> messages) {
  final result = <int, int>{};
  for (final msg in messages) {
    if (msg.length >= 5 && msg[2] == 0xB0) {
      result[msg[3]] = msg[4];
    }
  }
  return result;
}

void main() {
  group('NAM tone CC wiring — SPACE-PLATFORM-REFERENCE §1.7', () {
    test(
        'setNamTone(gain:g, bass:b, mid:m, treble:t, output:o) '
        'sends CC 23=g, 24=b, 25=m, 26=t, 28=o and NEVER sends CC 27', () {
      const g = 60;  // gain  → CC 23
      const b = 20;  // bass  → CC 24
      const m = 30;  // mid   → CC 25
      const t = 40;  // treble → CC 26
      // mix (CC 27): NEVER sent — firmware keeps it at 100 internally
      const o = 70;  // output → CC 28

      final sent = <Uint8List>[];
      final c = _containerWithCapture(sent);
      c.read(ampProvider.notifier).setNamTone(
        gain: g.toDouble(),
        bass: b.toDouble(),
        mid: m.toDouble(),
        treble: t.toDouble(),
        output: o.toDouble(),
      );

      final ccs = _parseCcs(sent);

      expect(ccs[23], g, reason: 'CC 23 must carry NAM gain');
      expect(ccs[24], b, reason: 'CC 24 must carry NAM bass');
      expect(ccs[25], m, reason: 'CC 25 must carry NAM mid');
      expect(ccs[26], t, reason: 'CC 26 must carry NAM treble');
      expect(
        ccs.containsKey(27),
        isFalse,
        reason: 'CC 27 (NAM mix) must NEVER be sent from faders — '
            'firmware keeps it at 100 (full wet)',
      );
      expect(ccs[28], o, reason: 'CC 28 must carry NAM output');
    });

    test('setNamToneParam index mapping matches same CC assignments', () {
      const g = 50, b = 10, m = 15, t = 25, o = 80;

      final sent = <Uint8List>[];
      final c = _containerWithCapture(sent);
      final n = c.read(ampProvider.notifier);

      n.setNamToneParam(0, g.toDouble()); // Gain   → CC 23
      n.setNamToneParam(1, b.toDouble()); // Bass   → CC 24
      n.setNamToneParam(2, m.toDouble()); // Mid    → CC 25
      n.setNamToneParam(3, t.toDouble()); // Treble → CC 26
      n.setNamToneParam(4, 100.0);         // Mix    → no CC
      n.setNamToneParam(5, o.toDouble()); // Output → CC 28

      final ccs = _parseCcs(sent);

      expect(ccs[23], g, reason: 'paramIndex 0 (Gain)   → CC 23');
      expect(ccs[24], b, reason: 'paramIndex 1 (Bass)   → CC 24');
      expect(ccs[25], m, reason: 'paramIndex 2 (Mid)    → CC 25');
      expect(ccs[26], t, reason: 'paramIndex 3 (Treble) → CC 26');
      expect(
        ccs.containsKey(27),
        isFalse,
        reason: 'paramIndex 4 (Mix) must not send CC 27',
      );
      expect(ccs[28], o, reason: 'paramIndex 5 (Output) → CC 28');
    });

    test('gain is clamped to 96, output is clamped to 96', () {
      final sent = <Uint8List>[];
      final c = _containerWithCapture(sent);
      c.read(ampProvider.notifier).setNamTone(
        gain: 200.0,   // above 96 → should clamp to 96
        bass: 50.0,
        mid: 50.0,
        treble: 50.0,
        output: 200.0, // above 96 → should clamp to 96
      );

      final ccs = _parseCcs(sent);
      expect(ccs[23], 96, reason: 'gain clamped to 96');
      expect(ccs[28], 96, reason: 'output clamped to 96');
      expect(ccs.containsKey(27), isFalse,
          reason: 'CC 27 (mix) never sent even with high values');
    });

    test('never sends CC 29 or CC 30 for any NAM tone combination', () {
      final sent = <Uint8List>[];
      final c = _containerWithCapture(sent);

      // Exercise all parameter indices via setNamToneParam.
      final n = c.read(ampProvider.notifier);
      for (var i = 0; i < 6; i++) {
        n.setNamToneParam(i, 50.0);
      }

      final ccs = _parseCcs(sent);
      expect(ccs.containsKey(29), isFalse, reason: 'CC 29 must NEVER be sent');
      expect(ccs.containsKey(30), isFalse, reason: 'CC 30 must NEVER be sent');
    });
  });
}
