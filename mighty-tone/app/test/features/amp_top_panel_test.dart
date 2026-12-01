import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:space_tones/core/models/effect.dart';
import 'package:space_tones/core/state/amp_state.dart';
import 'package:space_tones/core/state/connection_state.dart';
import 'package:space_tones/core/theme/boss_theme.dart';
import 'package:space_tones/features/amp/amp_screen.dart';
import 'package:space_tones/widgets/boss_vertical_meter.dart';

Future<ProviderContainer> _pumpAmp(WidgetTester tester) async {
  tester.view.physicalSize = const Size(393 * 2, 2900 * 2);
  tester.view.devicePixelRatio = 2.0;
  addTearDown(tester.view.reset);

  final container = ProviderContainer();
  addTearDown(container.dispose);
  await tester.pumpWidget(
    UncontrolledProviderScope(
      container: container,
      child: MaterialApp(
        theme: BossTheme.dark,
        home: const Scaffold(body: SafeArea(child: AmpScreen())),
      ),
    ),
  );
  await tester.pump(const Duration(milliseconds: 300));
  return container;
}

/// Container for pure state tests; keeps the BLE plugin from being created.
ProviderContainer _container() {
  final c = ProviderContainer(
    overrides: [isConnectedProvider.overrideWithValue(false)],
  );
  addTearDown(c.dispose);
  return c;
}

Future<void> _settle(WidgetTester tester) =>
    tester.pump(const Duration(milliseconds: 400));

void main() {
  group('AmpState', () {
    test('starts STOCK and clean', () {
      final c = _container();
      final s = c.read(ampProvider);
      expect(s.unsaved, isFalse);
      expect(s.patchState, PatchState.stock);
    });

    test('any parameter change sets unsaved and MODIFIED', () {
      final c = _container();
      c.read(ampProvider.notifier).setNamToneParam(0, 60);
      expect(c.read(ampProvider).unsaved, isTrue);
      expect(c.read(ampProvider).patchState, PatchState.modified);
    });

    test('bank slot switch clears unsaved', () {
      final c = _container();
      final n = c.read(ampProvider.notifier);
      n.setMasterVolume(40);
      n.selectBankSlot(3);
      expect(c.read(ampProvider).unsaved, isFalse);
      expect(c.read(ampProvider).activeBankSlot, 3);
    });

    test('renamePreset trims, ignores empty, and marks MODIFIED', () {
      final c = _container();
      final n = c.read(ampProvider.notifier);
      n.renamePreset('   ');
      expect(c.read(ampProvider).currentPreset.name, 'Untitled');
      n.renamePreset('  Plexi  ');
      expect(c.read(ampProvider).currentPreset.name, 'Plexi');
      expect(c.read(ampProvider).patchState, PatchState.modified);
    });

    test('toggleSlotEnabled flips a slot and is undoable', () {
      final c = _container();
      final n = c.read(ampProvider.notifier);
      final gate = c.read(ampProvider).chain.indexOfType(EffectSlotType.gate);
      expect(c.read(ampProvider).chain.slots[gate].enabled, isFalse);
      n.toggleSlotEnabled(gate);
      expect(c.read(ampProvider).chain.slots[gate].enabled, isTrue);
      expect(c.read(ampProvider).unsaved, isTrue);
      n.undo();
      expect(c.read(ampProvider).chain.slots[gate].enabled, isFalse);
    });

    test('setSlotEnabled on the EQ slot drives the PEQ flag', () {
      final c = _container();
      final n = c.read(ampProvider.notifier);
      final eq = c.read(ampProvider).chain.indexOfType(EffectSlotType.eq);
      final before = c.read(ampProvider).chain.peq.enabled;
      expect(n.setSlotEnabled(eq, !before), isTrue);
      expect(c.read(ampProvider).chain.peq.enabled, !before);
      expect(n.setSlotEnabled(eq, !before), isFalse);
    });
  });

  group('Top panel', () {
    testWidgets('chevron collapses to meters + compact vol and back',
        (tester) async {
      await _pumpAmp(tester);
      expect(find.byIcon(Icons.keyboard_arrow_up), findsOneWidget);
      expect(find.byType(BossVerticalMeter), findsNothing);

      await tester.tap(find.byKey(const ValueKey('top-panel-chevron')));
      await _settle(tester);
      expect(tester.takeException(), isNull);
      expect(find.byIcon(Icons.keyboard_arrow_down), findsOneWidget);
      expect(find.byType(BossVerticalMeter), findsNWidgets(2));
      expect(find.text('OUT'), findsOneWidget);
      expect(find.text('PATCH VOL'), findsOneWidget);
      expect(find.text('MATCH LEVELS'), findsNothing);
      expect(find.text('WHOLE BANK'), findsNothing);
      // Disconnected in tests: meters show no readout.
      expect(find.text('40%'), findsNothing);

      final icon = tester.widget<Icon>(find.byIcon(Icons.keyboard_arrow_down));
      expect(icon.color, Colors.white);

      await tester.tap(find.byKey(const ValueKey('top-panel-chevron')));
      await _settle(tester);
      expect(find.byIcon(Icons.keyboard_arrow_up), findsOneWidget);
      expect(find.text('MATCH LEVELS'), findsOneWidget);
    });

    testWidgets('tap preset name renames via dialog', (tester) async {
      final c = await _pumpAmp(tester);
      await tester.tap(find.byKey(const ValueKey('preset-name')));
      await _settle(tester);
      expect(find.byType(AlertDialog), findsOneWidget);
      await tester.enterText(find.byType(TextField), 'Dumble Lead');
      await tester.tap(find.text('Rename'));
      await _settle(tester);
      expect(tester.takeException(), isNull);
      expect(c.read(ampProvider).currentPreset.name, 'Dumble Lead');
      expect(find.text('Dumble Lead'), findsOneWidget);
      expect(find.text('MODIFIED'), findsOneWidget);
    });

    testWidgets('stub buttons show coming-soon SnackBars', (tester) async {
      await _pumpAmp(tester);
      final stubs = {
        const ValueKey('tuner-button'): 'Tuner — coming soon',
      };
      for (final MapEntry(key: key, value: msg) in stubs.entries) {
        await tester.tap(find.byKey(key));
        await tester.pump();
        expect(find.text(msg), findsOneWidget);
      }
      for (final (label, msg) in [
        ('AMP', 'Save to Amp — coming soon'),
        ('PHONE', 'Save to Phone — coming soon'),
        ('MATCH LEVELS', 'Match Levels — coming soon'),
      ]) {
        await tester.tap(find.text(label).first);
        await tester.pump();
        expect(find.text(msg), findsOneWidget, reason: label);
      }
    });

    testWidgets('switching bank slot with unsaved edits asks first',
        (tester) async {
      final c = await _pumpAmp(tester);
      c.read(ampProvider.notifier).setMasterVolume(30);
      await tester.pump();

      await tester.tap(find.text('Marsha…'));
      await _settle(tester);
      expect(find.text('Unsaved changes will be lost. Continue?'),
          findsOneWidget);
      await tester.tap(find.text('Cancel'));
      await _settle(tester);
      expect(c.read(ampProvider).activeBankSlot, 0);
      expect(c.read(ampProvider).unsaved, isTrue);

      await tester.tap(find.text('Marsha…'));
      await _settle(tester);
      await tester.tap(find.text('Discard'));
      await _settle(tester);
      expect(c.read(ampProvider).activeBankSlot, 3);
      expect(c.read(ampProvider).unsaved, isFalse);
      expect(find.text('BANK A · SLOT 4 · EDITED'), findsOneWidget);
    });

    testWidgets('clean state switches bank slot without a dialog',
        (tester) async {
      final c = await _pumpAmp(tester);
      await tester.tap(find.byIcon(Icons.chevron_right));
      await _settle(tester);
      expect(find.byType(AlertDialog), findsNothing);
      expect(c.read(ampProvider).activeBankSlot, 1);
    });

    testWidgets('bank tiles carry mock peak levels', (tester) async {
      await _pumpAmp(tester);
      const expected = [0.4, 0.7, 0.5, 0.6, 0.3, 0.8, 0.5];
      for (var i = 0; i < 7; i++) {
        final bar = tester.widget<FractionallySizedBox>(
          find.byKey(ValueKey('bank-peak-$i')),
        );
        expect(bar.widthFactor, expected[i]);
      }
    });
  });
}
