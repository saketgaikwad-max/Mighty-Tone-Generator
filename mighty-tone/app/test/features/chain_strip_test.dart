import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:space_tones/core/models/effect.dart';
import 'package:space_tones/core/state/amp_state.dart';
import 'package:space_tones/core/state/connection_state.dart';
import 'package:space_tones/core/state/meter_state.dart';
import 'package:space_tones/core/theme/boss_theme.dart';
import 'package:space_tones/features/amp/amp_screen.dart';
import 'package:space_tones/features/amp/chain_strip.dart';
import 'package:space_tones/widgets/chain_block_card.dart';

Future<ProviderContainer> _pump(
  WidgetTester tester, {
  Widget home = const Scaffold(body: Center(child: ChainStrip())),
  List<Override> overrides = const [],
  double width = 600,
}) async {
  tester.view.physicalSize = Size(width * 2, 2900 * 2);
  tester.view.devicePixelRatio = 2.0;
  addTearDown(tester.view.reset);
  final container = ProviderContainer(
    overrides: [isConnectedProvider.overrideWithValue(false), ...overrides],
  );
  addTearDown(container.dispose);
  await tester.pumpWidget(
    UncontrolledProviderScope(
      container: container,
      child: MaterialApp(theme: BossTheme.dark, home: home),
    ),
  );
  await tester.pump(const Duration(milliseconds: 300));
  return container;
}

Finder _card(int cell) => find.byType(ChainBlockCard).at(cell);

ChainBlockCard _cardWidget(WidgetTester tester, int cell) =>
    tester.widget<ChainBlockCard>(_card(cell));

/// Border painted by the card face (foreground decoration).
Border _border(WidgetTester tester, int cell) {
  final face = tester.widget<AnimatedContainer>(
    find.descendant(of: _card(cell), matching: find.byType(AnimatedContainer)),
  );
  return (face.foregroundDecoration! as BoxDecoration).border! as Border;
}

void main() {
  testWidgets('2 × 6 zig-zag grid of 56 × 64 blocks', (tester) async {
    await _pump(tester);
    expect(find.byType(ChainBlockCard), findsNWidgets(12));

    final origins = [
      for (var c = 0; c < 12; c++) tester.getTopLeft(_card(c)),
    ];
    for (var c = 0; c < 12; c++) {
      expect(tester.getSize(_card(c)), const Size(56, 64), reason: 'cell $c');
    }
    // Row 1 left-to-right.
    for (var c = 1; c < 6; c++) {
      expect(origins[c].dy, origins[0].dy);
      expect(origins[c].dx, greaterThan(origins[c - 1].dx));
    }
    // Row 2 right-to-left, first block directly below the last of row 1.
    expect(origins[6].dx, origins[5].dx);
    for (var c = 7; c < 12; c++) {
      expect(origins[c].dy, origins[6].dy);
      expect(origins[c].dx, lessThan(origins[c - 1].dx));
    }
    expect(origins[11].dx, origins[0].dx);
    // Turn connector adds at most 24 dp between rows.
    final rowGap = origins[6].dy - (origins[0].dy + 64);
    expect(rowGap, greaterThan(0));
    expect(rowGap, lessThanOrEqualTo(24));

    expect(find.text('TAP TO\nADD'), findsOneWidget);
  });

  testWidgets('grid scales down without overflow on a 320 dp screen',
      (tester) async {
    await _pump(tester, width: 320);
    expect(tester.takeException(), isNull);
    expect(find.byType(ChainBlockCard), findsNWidgets(12));
    final rect = tester.getRect(_card(0));
    expect(rect.width, lessThan(56));
    expect(rect.right, lessThanOrEqualTo(320));
  });

  testWidgets('badges, source tags and names', (tester) async {
    final c = await _pump(tester);
    final chain = c.read(ampProvider).chain;
    final expectations = {
      EffectSlotType.wah: ('WAH', 'STK', 'WAH'),
      EffectSlotType.comp: ('COMP', 'STK', 'COMP'),
      EffectSlotType.efx: ('DRV', 'STK', 'EFX'),
      EffectSlotType.nam: ('AMP', 'NAM', 'NAM'),
      EffectSlotType.eq: ('EQ', 'STK', 'PARAM EQ'),
      EffectSlotType.gate: ('GATE', 'STK', 'GATE'),
      EffectSlotType.mod: ('MOD', 'STK', 'MOD'),
      EffectSlotType.delay: ('DLY', 'STK', 'DELAY'),
      EffectSlotType.reverb: ('RVB', 'STK', 'REVERB'),
      EffectSlotType.cab: ('CAB', 'STK', 'CAB'),
      EffectSlotType.sr: ('S/R', 'STK', 'SR'),
    };
    for (final MapEntry(key: type, value: (badge, tag, name))
        in expectations.entries) {
      final card = _cardWidget(tester, chain.indexOfType(type));
      expect(card.typeBadge, badge, reason: '$type badge');
      expect(card.sourceTag, tag, reason: '$type tag');
      expect(card.blockName, name, reason: '$type name');
      expect(
        find.descendant(of: _card(chain.indexOfType(type)), matching: find.text(name)),
        findsWidgets,
        reason: '$type label is rendered',
      );
    }
  });

  testWidgets('DSP algo assignment shows the DSP tag', (tester) async {
    final c = await _pump(tester);
    final mod = c.read(ampProvider).chain.indexOfType(EffectSlotType.mod);
    c.read(ampProvider.notifier)
        .assignSlotAlgo(EffectSlotType.mod.planASlot!, 1);
    await tester.pump();
    expect(_cardWidget(tester, mod).sourceTag, 'DSP');
  });

  testWidgets('borders: selected blue, active green, bypassed 1 dp grey',
      (tester) async {
    final c = await _pump(tester);
    final chain = c.read(ampProvider).chain;
    final nam = chain.indexOfType(EffectSlotType.nam);
    final cab = chain.indexOfType(EffectSlotType.cab);
    final gate = chain.indexOfType(EffectSlotType.gate);
    expect(c.read(ampProvider).selectedSlotIndex, nam);

    expect(_border(tester, nam).top.color, BossColors.blockSelected);
    expect(_border(tester, nam).top.width, 2);
    expect(_border(tester, cab).top.color, BossColors.statusGreen);
    expect(_border(tester, cab).top.width, 2);
    expect(_border(tester, gate).top.color, BossColors.blockInactive);
    expect(_border(tester, gate).top.width, 1);
  });

  testWidgets('long-press + drag up bypasses, drag down enables',
      (tester) async {
    final c = await _pump(tester);
    final cab = c.read(ampProvider).chain.indexOfType(EffectSlotType.cab);
    expect(c.read(ampProvider).chain.slots[cab].enabled, isTrue);

    // Long-press to arm, then drag up ≥ 20 dp → bypass.
    final g1 = await tester.startGesture(tester.getCenter(_card(cab)));
    await tester.pump(const Duration(milliseconds: 600)); // arm fires at 500 ms
    await g1.moveBy(const Offset(0, -30));
    await tester.pump();
    expect(c.read(ampProvider).chain.slots[cab].enabled, isFalse);
    expect(_border(tester, cab).top.color, BossColors.blockInactive);
    await g1.up();
    await tester.pumpAndSettle();

    // Long-press to arm, then drag down ≥ 20 dp → enable.
    final g2 = await tester.startGesture(tester.getCenter(_card(cab)));
    await tester.pump(const Duration(milliseconds: 600));
    await g2.moveBy(const Offset(0, 30));
    await tester.pump();
    expect(c.read(ampProvider).chain.slots[cab].enabled, isTrue);
    expect(_border(tester, cab).top.color, BossColors.statusGreen);
    await g2.up();
    await tester.pumpAndSettle();
  });

  testWidgets('long-press + drag up on EQ block toggles the PEQ',
      (tester) async {
    final c = await _pump(tester);
    final eq = c.read(ampProvider).chain.indexOfType(EffectSlotType.eq);
    c.read(ampProvider.notifier).setSlotEnabled(eq, true);
    await tester.pump();

    final g = await tester.startGesture(tester.getCenter(_card(eq)));
    await tester.pump(const Duration(milliseconds: 600));
    await g.moveBy(const Offset(0, -30));
    await tester.pump();
    expect(c.read(ampProvider).chain.peq.enabled, isFalse);
    await g.up();
    await tester.pumpAndSettle();
  });

  testWidgets('quick fling without long press does not toggle', (tester) async {
    // A fast fling ends before the 500 ms long-press timer fires, so the card
    // is never armed and the slot state does not change.
    final c = await _pump(tester);
    final cab = c.read(ampProvider).chain.indexOfType(EffectSlotType.cab);
    await tester.fling(_card(cab), const Offset(0, -80), 1000);
    await tester.pumpAndSettle();
    expect(c.read(ampProvider).chain.slots[cab].enabled, isTrue);
  });

  testWidgets('single large-delta drag cancels long press and does not toggle',
      (tester) async {
    // A move whose delta exceeds kTouchSlop (18 dp) in one event rejects the
    // long-press recognizer before the 500 ms timer fires, so the card is
    // never armed.
    final c = await _pump(tester);
    final cab = c.read(ampProvider).chain.indexOfType(EffectSlotType.cab);
    final gesture = await tester.startGesture(tester.getCenter(_card(cab)));
    await gesture.moveBy(const Offset(0, -20)); // 20 dp > kTouchSlop (18 dp)
    await gesture.up();
    await tester.pumpAndSettle();
    expect(c.read(ampProvider).chain.slots[cab].enabled, isTrue);
  });

  testWidgets('tap still selects a block', (tester) async {
    final c = await _pump(tester);
    final gate = c.read(ampProvider).chain.indexOfType(EffectSlotType.gate);
    await tester.tap(_card(gate));
    await tester.pump();
    expect(c.read(ampProvider).selectedSlotIndex, gate);
  });

  group('CPU HIGH', () {
    const hot = MeterLevels(
      output: 0.4,
      cpu: 0.9,
      slotCpu: [0.02, 0.04, 0.05, 0.6, 0.06, 0.02, 0.05, 0.06, 0.08, 0.05, 0.01],
      bankPeaks: [0, 0, 0, 0, 0, 0, 0],
    );

    testWidgets('hidden at the mock CPU level', (tester) async {
      await _pump(
        tester,
        home: const Scaffold(body: SafeArea(child: AmpScreen())),
        width: 393,
      );
      expect(find.text('CPU HIGH'), findsNothing);
      for (var i = 0; i < 12; i++) {
        expect(_cardWidget(tester, i).isCpuHot, isFalse);
      }
    });

    testWidgets('badge shown and hottest block flagged above 85%',
        (tester) async {
      await _pump(
        tester,
        home: const Scaffold(body: SafeArea(child: AmpScreen())),
        width: 393,
        overrides: [meterLevelsProvider.overrideWithValue(hot)],
      );
      expect(find.text('CPU HIGH'), findsOneWidget);
      expect(_cardWidget(tester, 3).isCpuHot, isTrue);
      // Cab (active, not selected, not hottest) keeps its green border while
      // the hot NAM block is selected, so selection wins there.
      expect(_border(tester, 9).top.color, BossColors.statusGreen);

      // Select another block: the hot block's border turns red.
      await tester.tap(_card(0));
      await tester.pump();
      expect(_border(tester, 3).top.color, BossColors.ledRed);
    });
  });

  testWidgets('chain header has an OPTIMIZE button', (tester) async {
    await _pump(
      tester,
      home: const Scaffold(body: SafeArea(child: AmpScreen())),
      width: 393,
    );
    expect(find.text('OPTIMIZE'), findsNWidgets(2));
  });

  testWidgets('DRY latches: banner, dimmed hollow blocks, swipe blocked',
      (tester) async {
    final c = await _pump(
      tester,
      home: const Scaffold(body: SafeArea(child: AmpScreen())),
      width: 393,
    );
    final cab = c.read(ampProvider).chain.indexOfType(EffectSlotType.cab);
    expect(find.text('DRY — CHAIN BYPASSED'), findsNothing);
    expect(_cardWidget(tester, cab).isActive, isTrue);

    await tester.tap(find.text('DRY'));
    await tester.pump();
    expect(c.read(ampProvider).isDryMode, isTrue);
    expect(find.text('DRY — CHAIN BYPASSED'), findsOneWidget);
    for (var i = 0; i < 11; i++) {
      expect(_cardWidget(tester, i).isActive, isFalse, reason: 'cell $i');
      final dim = find.ancestor(of: _card(i), matching: find.byType(Opacity));
      expect(tester.widget<Opacity>(dim.first).opacity, 0.35);
    }

    final g = await tester.startGesture(tester.getCenter(_card(cab)));
    await tester.pump(const Duration(milliseconds: 600));
    await g.moveBy(const Offset(0, -30));
    await tester.pump();
    await g.up();
    await tester.pump();
    expect(find.text('Chain bypassed — tap DRY to return'), findsOneWidget);
    expect(c.read(ampProvider).chain.slots[cab].enabled, isTrue);
    await tester.pump(const Duration(seconds: 5));

    await tester.tap(find.text('DRY'));
    await tester.pump();
    expect(c.read(ampProvider).isDryMode, isFalse);
    expect(find.text('DRY — CHAIN BYPASSED'), findsNothing);
    expect(_cardWidget(tester, cab).isActive, isTrue);
  });
}
