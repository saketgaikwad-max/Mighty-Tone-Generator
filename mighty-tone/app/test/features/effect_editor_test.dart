import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:space_tones/core/models/effect.dart';
import 'package:space_tones/core/models/nam_capture.dart';
import 'package:space_tones/core/state/amp_state.dart';
import 'package:space_tones/core/state/connection_state.dart';
import 'package:space_tones/core/theme/boss_theme.dart';
import 'package:space_tones/features/amp/effect_editor.dart';
import 'package:space_tones/widgets/boss_fader.dart';

Future<ProviderContainer> _pump(WidgetTester tester) async {
  tester.view.physicalSize = const Size(393 * 2, 2400 * 2);
  tester.view.devicePixelRatio = 2.0;
  addTearDown(tester.view.reset);
  final c = ProviderContainer(
    overrides: [isConnectedProvider.overrideWithValue(false)],
  );
  addTearDown(c.dispose);
  await tester.pumpWidget(
    UncontrolledProviderScope(
      container: c,
      child: MaterialApp(
        theme: BossTheme.dark,
        home: const Scaffold(body: SingleChildScrollView(child: EffectEditor())),
      ),
    ),
  );
  await tester.pump();
  return c;
}

Future<void> _settle(WidgetTester tester) =>
    tester.pump(const Duration(milliseconds: 400));

Finder _faderReadout(String label, String value) => find.descendant(
      of: find.widgetWithText(BossFader, label),
      matching: find.text(value),
    );

void main() {
  testWidgets('NAM footswitch shows without a capture and toggles ON/BYP',
      (tester) async {
    final c = await _pump(tester);
    expect(c.read(ampProvider).selectedSlot.loadedCapture, isNull);
    expect(find.byType(EditorFootswitch), findsOneWidget);
    expect(find.text('ON'), findsOneWidget);

    await tester.tap(find.byType(EditorFootswitch));
    await tester.pump();
    expect(find.text('BYP'), findsOneWidget);
    expect(c.read(ampProvider).selectedSlot.enabled, isFalse);
  });

  testWidgets('NAM faders show help on ?', (tester) async {
    await _pump(tester);
    expect(find.text('?'), findsNWidgets(5));
    await tester.tap(find.text('?').first);
    await tester.pump();
    expect(
      find.text('Gain: ${namToneHelp['Gain']}'),
      findsOneWidget,
    );
    for (final name in ['Gain', 'Bass', 'Mid', 'Treble', 'Output']) {
      expect(namToneHelp[name], isNotEmpty, reason: name);
    }
  });

  testWidgets('tapping a value box lets you type a clamped value',
      (tester) async {
    final c = await _pump(tester);
    await tester.tap(_faderReadout('Gain', '50'));
    await _settle(tester);
    expect(find.byType(AlertDialog), findsOneWidget);
    await tester.enterText(find.byType(TextField), '250');
    await tester.tap(find.text('OK'));
    await _settle(tester);
    expect(tester.takeException(), isNull);
    expect(c.read(ampProvider).chain.namTone[0], 96);
    expect(_faderReadout('Gain', '96'), findsOneWidget);

    await tester.tap(_faderReadout('Treble', '50'));
    await _settle(tester);
    await tester.enterText(find.byType(TextField), '7');
    await tester.tap(find.text('OK'));
    await _settle(tester);
    expect(c.read(ampProvider).chain.namTone[3], 7);
  });

  testWidgets('cancelled value entry changes nothing', (tester) async {
    final c = await _pump(tester);
    final before = c.read(ampProvider).chain.namTone;
    await tester.tap(_faderReadout('Bass', '50'));
    await _settle(tester);
    await tester.enterText(find.byType(TextField), '3');
    await tester.tap(find.text('Cancel'));
    await _settle(tester);
    expect(c.read(ampProvider).chain.namTone, before);
  });

  testWidgets('PEQ bands use Switches and the PEQ footswitch',
      (tester) async {
    final c = await _pump(tester);
    c.read(ampProvider.notifier).selectSlotType(EffectSlotType.eq);
    await tester.pump();
    expect(find.byType(Switch), findsNWidgets(4));
    expect(find.byType(EditorFootswitch), findsOneWidget);
    final wasOn = c.read(ampProvider).chain.peq.bands[0].enabled;
    await tester.tap(find.byType(Switch).first);
    await tester.pump();
    expect(c.read(ampProvider).chain.peq.bands[0].enabled, !wasOn);
  });

  testWidgets('capture params: selector pills and toggle switch',
      (tester) async {
    final c = await _pump(tester);
    final n = c.read(ampProvider.notifier);
    final mod = c.read(ampProvider).chain.indexOfType(EffectSlotType.mod);
    n.loadCapture(
      mod,
      const NamCapture(
        name: 'Test Chorus',
        sha256Hash: 'abc',
        sizeBytes: 1,
        gearType: NamGearType.mod,
        effectParams: [
          EffectParameter(name: 'Rate', defaultValue: 40),
          EffectParameter(
            name: 'Mode',
            defaultValue: 0,
            maxValue: 2,
            paramType: ParamType.selector,
            options: ['Chorus', 'Flanger', 'Vibe'],
          ),
          EffectParameter(
            name: 'Stereo',
            defaultValue: 0,
            maxValue: 1,
            paramType: ParamType.toggle,
          ),
        ],
      ),
    );
    n.selectSlot(mod);
    await tester.pump();

    expect(find.widgetWithText(BossFader, 'Rate'), findsOneWidget);
    expect(find.byType(PillSelector), findsOneWidget);
    for (final o in ['CHORUS', 'FLANGER', 'VIBE']) {
      expect(find.text(o), findsOneWidget);
    }
    await tester.tap(find.text('VIBE'));
    await tester.pump();
    expect(c.read(ampProvider).selectedSlot.parameters['Mode'], 2);

    final sw = tester.widget<Switch>(find.byType(Switch));
    expect(sw.value, isFalse);
    expect(sw.thumbColor!.resolve({}), Colors.white);
    expect(sw.trackColor!.resolve({WidgetState.selected}), BossColors.led);
    await tester.tap(find.byType(Switch));
    await tester.pump();
    expect(c.read(ampProvider).selectedSlot.parameters['Stereo'], 1);
  });
}
