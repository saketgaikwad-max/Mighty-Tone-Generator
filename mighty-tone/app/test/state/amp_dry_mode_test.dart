import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:test/test.dart';
import 'package:space_tones/core/models/effect.dart';
import 'package:space_tones/core/models/preset.dart';
import 'package:space_tones/core/state/amp_state.dart';

// ═══════════════════════════════════════════════════════════════════════════
//  Header-CC bypass, 0x0D chain order and DRY (bypass-all, Route A).
//
//  Source: SPACE-PLATFORM-REFERENCE §1.6.3 (0x0D), §1.7 / §2.4-3 / §3.4
//  (header CC = model | 0x40 if bypassed), §3.3 / §7 rule 7 (9 ids only).
// ═══════════════════════════════════════════════════════════════════════════

ProviderContainer _container(List<Uint8List> sink) {
  final c = ProviderContainer(overrides: [
    midiSendProvider
        .overrideWithValue((bytes) => sink.add(Uint8List.fromList(bytes))),
  ]);
  addTearDown(c.dispose);
  return c;
}

/// `(cc, value)` pairs from BLE-MIDI CC messages `[80 80 B0 cc value]`.
List<(int, int)> _ccs(List<Uint8List> messages) => [
      for (final m in messages)
        if (m.length >= 5 && m[2] == 0xB0) (m[3], m[4]),
    ];

List<Uint8List> _sysEx(List<Uint8List> messages) =>
    [for (final m in messages) if (m.length > 2 && m[2] == 0xF0) m];

/// Default preset bytes with distinct model numbers in the node heads
/// (bypass bits as in the stock template: only NAM 3 and CAB 9 enabled).
Preset _presetWithModels() {
  final bytes = Uint8List.fromList(Preset.empty().rawBytes!);
  const models = {1: 2, 2: 5, 3: 1, 4: 4, 5: 1, 6: 11, 7: 3, 8: 6, 9: 12};
  for (final MapEntry(key: node, value: model) in models.entries) {
    bytes[node] = model | (bytes[node] & 0x40);
  }
  return Preset.fromBytes(bytes);
}

void _expectNoForbidden(List<Uint8List> sent) {
  for (final (cc, value) in _ccs(sent)) {
    expect([29, 30, 83], isNot(contains(cc)), reason: 'forbidden CC $cc');
    if (cc >= 1 && cc <= 9) {
      expect(value & 0x3F, isNot(0), reason: 'CC $cc carried model 0');
    }
  }
  for (final m in _sysEx(sent)) {
    expect(m.sublist(2, 6), isNot([0xF0, 0x43, 0x58, 0x40]),
        reason: 'DFU SysEx header must never be sent');
  }
}

void main() {
  group('bypassSlot preserves model bits', () {
    test('bypass and enable keep the head model in the low 6 bits', () {
      final sent = <Uint8List>[];
      final c = _container(sent);
      final n = c.read(ampProvider.notifier)..loadPreset(_presetWithModels());
      final efx = c.read(ampProvider).chain.indexOfType(EffectSlotType.efx);

      n.bypassSlot(efx, enabled: true);
      n.bypassSlot(efx, enabled: false);
      expect(_ccs(sent), [(2, 0x05), (2, 0x45)]);
    });

    test('never sends 0x00 on CC 1–9 for any slot, on or off', () {
      final sent = <Uint8List>[];
      final c = _container(sent);
      final n = c.read(ampProvider.notifier);
      final slots = c.read(ampProvider).chain.slots.length;
      for (var i = 0; i < slots; i++) {
        n.bypassSlot(i, enabled: true);
        n.bypassSlot(i, enabled: false);
      }
      final heads = _ccs(sent).where((p) => p.$1 >= 1 && p.$1 <= 9).toList();
      expect(heads, hasLength(18));
      expect(heads.map((p) => p.$2), isNot(contains(0x00)));
      // CC 3 (NAM): stock-template model 1, bit 6 = bypass.
      expect(heads.where((p) => p.$1 == 3).map((p) => p.$2), [0x01, 0x41]);
      _expectNoForbidden(sent);
    });

    test('a zero model byte falls back to model 1', () {
      final bytes = Uint8List.fromList(Preset.empty().rawBytes!);
      bytes[3] = 0x00;
      final sent = <Uint8List>[];
      final c = _container(sent);
      final n = c.read(ampProvider.notifier)
        ..loadPreset(Preset.fromBytes(bytes));
      final nam = c.read(ampProvider).chain.indexOfType(EffectSlotType.nam);
      n.bypassSlot(nam, enabled: false);
      expect(_ccs(sent), [(3, 0x41)]);
    });
  });

  group('sendChainOrder (SysEx 0x0D)', () {
    test('frames exactly 9 ids as F0 43 58 70 0D 01 09 <ids> F7', () {
      final sent = <Uint8List>[];
      final n = _container(sent).read(ampProvider.notifier);
      const ids = [5, 1, 6, 2, 3, 9, 4, 8, 7];
      n.sendChainOrder(ids);
      expect(sent.single, [
        0x80, 0x80, 0xF0, 0x43, 0x58, 0x70, 0x0D, 0x01, 0x09, ...ids,
        0x80, 0xF7, //
      ]);
    });

    test('rejects anything but a permutation of 1..9 and sends nothing', () {
      final sent = <Uint8List>[];
      final n = _container(sent).read(ampProvider.notifier);
      final bad = <List<int>>[
        [],
        [1, 2, 3, 4, 5, 6, 7, 8],
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        [0, 1, 2, 3, 4, 5, 6, 7, 8],
        [1, 1, 2, 3, 4, 5, 6, 7, 8],
        [1, 2, 3, 4, 5, 6, 7, 8, 10],
      ];
      for (final ids in bad) {
        expect(() => n.sendChainOrder(ids), throwsArgumentError,
            reason: '$ids');
      }
      expect(sent, isEmpty);
    });

    test('reorderSlots and optimizeChain send the new 9-id order', () {
      final sent = <Uint8List>[];
      final c = _container(sent);
      final n = c.read(ampProvider.notifier);
      final reverb = c.read(ampProvider).chain.indexOfType(EffectSlotType.reverb);
      n.reorderSlots(reverb, 1); // reverb (node 8) to the front of 1..9
      n.optimizeChain();
      final frames = _sysEx(sent);
      expect(frames, hasLength(2));
      expect(frames[0].sublist(9, 18), [8, 1, 2, 3, 4, 5, 6, 7, 9]);
      expect(frames[1].sublist(9, 18), [1, 2, 3, 4, 5, 6, 7, 8, 9]);
      _expectNoForbidden(sent);
    });
  });

  group('toggleDryMode', () {
    test('enter bypasses enabled nodes, exit restores them', () {
      final sent = <Uint8List>[];
      final c = _container(sent);
      final n = c.read(ampProvider.notifier)..loadPreset(_presetWithModels());
      final chainBefore = c.read(ampProvider).chain;
      final enabledBefore = [for (final s in chainBefore.slots) s.enabled];

      n.toggleDryMode();
      expect(c.read(ampProvider).isDryMode, isTrue);
      expect(c.read(ampProvider).chain, chainBefore,
          reason: 'DRY must not edit the chain (never reaches preset bytes)');
      // Stock-template states: NAM (3) and CAB (9) are the enabled nodes.
      expect(_ccs(sent), [(3, 0x41), (9, 0x4C)]);

      sent.clear();
      n.toggleDryMode();
      expect(c.read(ampProvider).isDryMode, isFalse);
      expect([for (final s in c.read(ampProvider).chain.slots) s.enabled],
          enabledBefore);
      expect(_ccs(sent), [(3, 0x01), (9, 0x0C)]);
      _expectNoForbidden(sent);
    });

    test('blocks bypassSlot, setSlotEnabled and reorderSlots while DRY', () {
      final sent = <Uint8List>[];
      final c = _container(sent);
      final n = c.read(ampProvider.notifier)..toggleDryMode();
      final chain = c.read(ampProvider).chain;
      final gate = chain.indexOfType(EffectSlotType.gate);
      sent.clear();

      n.bypassSlot(gate, enabled: true);
      expect(n.setSlotEnabled(gate, true), isFalse);
      n.reorderSlots(gate, 1);
      n.optimizeChain();
      expect(c.read(ampProvider).chain, chain);
      expect(sent, isEmpty);
    });

    test('auto-exits on loadPreset without sending restore CCs', () {
      final sent = <Uint8List>[];
      final c = _container(sent);
      final n = c.read(ampProvider.notifier)..toggleDryMode();
      expect(c.read(ampProvider).isDryMode, isTrue);
      sent.clear();

      n.loadPreset(_presetWithModels());
      expect(c.read(ampProvider).isDryMode, isFalse);
      expect(sent, isEmpty);

      // A later DRY cycle starts from the new preset, not stale states.
      n.toggleDryMode();
      n.toggleDryMode();
      expect(_ccs(sent), [(3, 0x41), (9, 0x4C), (3, 0x01), (9, 0x0C)]);
    });

    test('auto-exits on bank switch', () {
      final sent = <Uint8List>[];
      final c = _container(sent);
      final n = c.read(ampProvider.notifier)..toggleDryMode();
      sent.clear();
      n.selectBankSlot(2);
      expect(c.read(ampProvider).isDryMode, isFalse);
      expect(_ccs(sent), isEmpty, reason: 'PC recalls the slot head bytes');
    });
  });
}
