import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:space_tones/core/models/effect.dart';
import 'package:space_tones/core/models/preset.dart';
import 'package:space_tones/core/state/amp_state.dart';
import 'package:space_tones/core/theme/boss_theme.dart';
import 'package:space_tones/features/amp/amp_screen.dart';
import 'package:space_tones/features/amp/chain_strip.dart';
import 'package:space_tones/features/amp/effect_editor.dart';
import 'package:space_tones/main.dart';
import 'package:space_tones/widgets/boss_fader.dart';
import 'package:space_tones/widgets/boss_module.dart';
import 'package:space_tones/widgets/chain_block_card.dart';

// Paint-time exceptions inside a decorated box skip painting its children,
// which shows up on device as empty grey module cards. These tests fail on
// any such exception and assert the visible content of every section.

const _devices = {
  'iPhone 15 Pro': (Size(1179, 2556), 3.0),
  'iPhone SE': (Size(750, 1334), 2.0),
};

const _bankTileNames = [
  'Twin Reverb 73',
  'Dumble SSS',
  'Dumble ODS',
  'Marshall JTM45',
  'Hotone OMNI AC',
  'HB CLP5 Parlor',
  'Vox AC30',
];

Future<ProviderContainer> _pumpAmp(WidgetTester tester) async {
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

Finder _inChain(Finder f) =>
    find.descendant(of: find.byType(ChainStrip), matching: f);

Finder _inEditor(Finder f) =>
    find.descendant(of: find.byType(EffectEditor), matching: f);

Finder _inTopPanel(Finder f) =>
    find.descendant(of: find.byType(BossModule).first, matching: f);

void _expectTopPanel() {
  expect(find.text('Untitled'), findsOneWidget);
  expect(find.text('BANK A · SLOT 1'), findsOneWidget);
  expect(find.text('STOCK'), findsOneWidget);
  expect(find.text('WHOLE BANK'), findsNothing);
  expect(find.text('SINGLE'), findsNothing);
  expect(find.text('SAVE'), findsNothing);
  expect(find.text('TO MOBILE'), findsNothing);
  for (final label in [
    'AMP',
    'PHONE',
    'SHARE QR',
    'LOAD QR',
    'UNDO',
    'REDO',
    'MORE',
    'OPTIMIZE',
    'MATCH LEVELS',
  ]) {
    expect(_inTopPanel(find.text(label)), findsOneWidget, reason: label);
  }
  for (final name in _bankTileNames) {
    expect(_inTopPanel(find.text(bankTileShortName(name))), findsWidgets,
        reason: 'bank tile "$name"');
  }
  expect(find.text('PATCH VOL'), findsOneWidget);
  expect(find.byType(Slider), findsNothing);
  expect(_inTopPanel(find.byType(BossFader)), findsOneWidget);
  expect(find.byIcon(Icons.keyboard_arrow_up), findsOneWidget);
  expect(find.byIcon(Icons.tune), findsOneWidget);
}

void _expectChain() {
  // 11 firmware blocks + the trailing add-capture button.
  expect(_inChain(find.byType(ChainBlockCard)), findsNWidgets(12));
  expect(_inChain(find.text('TAP TO\nADD')), findsOneWidget);
  expect(_inChain(find.text('PARAM EQ')), findsOneWidget);
  for (final type in EffectSlotType.defaultOrder) {
    if (type == EffectSlotType.eq) continue;
    // Badge (and, for short names like WAH, also the label).
    expect(_inChain(find.text(type.shortName)), findsWidgets,
        reason: 'chain block badge ${type.shortName}');
  }
}

void _expectNamEditor() {
  expect(_inEditor(find.text('NAM TONE')), findsOneWidget);
  expect(_inEditor(find.text('NAM CAPTURE')), findsOneWidget);
  expect(_inEditor(find.byType(BossFader)), findsNWidgets(5));
  for (final label in ['Gain', 'Bass', 'Mid', 'Treble', 'Output']) {
    expect(_inEditor(find.text(label)), findsOneWidget);
  }
  // Fader readouts for the Preset.empty() NAM tone defaults.
  // Gain 50 plus Bass/Mid/Treble 50 (flat in the r24 stored scale).
  expect(_inEditor(find.text('50')), findsNWidgets(4));
  expect(_inEditor(find.text('70')), findsOneWidget);
}

void main() {
  for (final MapEntry(key: name, value: (size, dpr)) in _devices.entries) {
    testWidgets('AmpScreen renders all sections on $name', (tester) async {
      tester.view.physicalSize = size;
      tester.view.devicePixelRatio = dpr;
      addTearDown(tester.view.reset);

      final container = await _pumpAmp(tester);
      expect(tester.takeException(), isNull);
      final initialChain = container.read(ampProvider).chain;

      _expectTopPanel();

      await tester.scrollUntilVisible(find.text('Signal Chain'), 200);
      await tester.scrollUntilVisible(find.text('PARAM EQ'), 100);
      _expectChain();

      await tester.scrollUntilVisible(find.text('Output'), 200);
      _expectNamEditor();

      final state = container.read(ampProvider);
      expect(state.selectedSlot.slotType, EffectSlotType.nam);
      // Scrolling the page past the chain must not toggle any block.
      expect(state.chain, initialChain);
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('all three sections are in one render tree (tall viewport)',
      (tester) async {
    tester.view.physicalSize = const Size(393 * 2, 2900 * 2);
    tester.view.devicePixelRatio = 2.0;
    addTearDown(tester.view.reset);

    await _pumpAmp(tester);
    expect(tester.takeException(), isNull);

    // Top panel, Signal Chain and EffectEditor modules.
    expect(find.byType(BossModule), findsNWidgets(3));
    _expectTopPanel();
    _expectChain();
    _expectNamEditor();
    expect(tester.takeException(), isNull);
  });

  testWidgets('device-read preset (r22 slot 0) renders with NAM selected',
      (tester) async {
    tester.view.physicalSize = const Size(393 * 2, 2900 * 2);
    tester.view.devicePixelRatio = 2.0;
    addTearDown(tester.view.reset);

    final container = await _pumpAmp(tester);
    final bytes = File('test/fixtures/r22_slot0.bin').readAsBytesSync();
    container
        .read(ampProvider.notifier)
        .loadPreset(Preset.fromBytes(Uint8List.fromList(bytes)));
    await tester.pump(const Duration(milliseconds: 300));
    expect(tester.takeException(), isNull);

    // Header shows the name read from p[100..115]; the bank tile shows the
    // short caption.
    expect(find.text('Twin Reverb 73'), findsOneWidget);
    expect(find.text('Twin R…'), findsOneWidget);
    expect(find.text('MODIFIED'), findsOneWidget);
    _expectChain();
    expect(_inEditor(find.text('NAM TONE')), findsOneWidget);
    expect(_inEditor(find.byType(BossFader)), findsNWidgets(5));
    expect(container.read(ampProvider).selectedSlot.slotType,
        EffectSlotType.nam);
  });

  testWidgets('Full app shell renders AMP and Library tabs without errors',
      (tester) async {
    tester.view.physicalSize = const Size(1179, 2556);
    tester.view.devicePixelRatio = 3.0;
    addTearDown(tester.view.reset);

    await tester.pumpWidget(const ProviderScope(child: SpaceTonesApp()));
    await tester.pump(const Duration(milliseconds: 300));
    expect(tester.takeException(), isNull);
    expect(find.text('Untitled'), findsOneWidget);
    expect(find.byType(ChainStrip), findsOneWidget);

    await tester.tap(find.text('LIBRARY').last);
    await tester.pump(const Duration(milliseconds: 300));
    expect(tester.takeException(), isNull);
  });
}
