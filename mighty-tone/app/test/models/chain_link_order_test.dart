import 'package:flutter_test/flutter_test.dart';
import 'package:space_tones/core/models/chain.dart';
import 'package:space_tones/core/models/effect.dart';

void main() {
  group('EffectSlotType.planASlot', () {
    test('nodes 1..9 map to node id - 1; endpoints have none', () {
      expect(EffectSlotType.wah.planASlot, isNull);
      expect(EffectSlotType.sr.planASlot, isNull);
      for (final t in EffectSlotType.values) {
        if (t == EffectSlotType.wah || t == EffectSlotType.sr) continue;
        expect(t.planASlot, t.index - 1, reason: t.name);
      }
    });
  });

  group('SignalChain link order p[89..99]', () {
    void expectValid(List<int> link) {
      expect(link.length, 11);
      expect(link.first, 0);
      expect(link.last, 10);
      expect(link.sublist(1, 10).toSet(), {1, 2, 3, 4, 5, 6, 7, 8, 9});
    }

    test('default chain writes 0..10', () {
      final bytes = SignalChain.empty().toBytes();
      expect(bytes.sublist(89, 100), [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
    });

    test('moving WAH/SR into the middle keeps endpoints pinned', () {
      final chain = SignalChain.empty()
          .reorderSlots(0, 5) // WAH into the middle
          .reorderSlots(10, 2); // SR into the middle
      final link = chain.toBytes().sublist(89, 100);
      expectValid(link);
    });

    test('middle reorder is preserved', () {
      final chain = SignalChain.empty().reorderSlots(8, 1); // reverb → front
      final link = chain.toBytes().sublist(89, 100);
      expectValid(link);
      expect(link, [0, 8, 1, 2, 3, 4, 5, 6, 7, 9, 10]);
    });

    test('duplicate or missing nodes are clamped to a permutation', () {
      final slots = [
        for (var i = 0; i < 11; i++) ChainSlot.empty(EffectSlotType.comp),
      ];
      expectValid(SignalChain.linkOrderBytes(slots));
      expectValid(SignalChain.linkOrderBytes(const []));
    });
  });
}
