import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:space_tones/core/theme/boss_theme.dart';
import 'package:space_tones/widgets/boss_vertical_meter.dart';

Future<void> _pump(WidgetTester tester, Widget child) => tester.pumpWidget(
      MaterialApp(home: Scaffold(body: Center(child: child))),
    );

void main() {
  test('segment colour bands: 1–10 teal, 11–13 amber, 14–16 red', () {
    for (var s = 1; s <= 10; s++) {
      expect(BossVerticalMeter.litColorFor(s), BossColors.led);
    }
    for (var s = 11; s <= 13; s++) {
      expect(BossVerticalMeter.litColorFor(s), BossColors.meterYellow);
    }
    for (var s = 14; s <= 16; s++) {
      expect(BossVerticalMeter.litColorFor(s), BossColors.meterRed);
    }
  });

  test('lit count scales with value and clamps', () {
    expect(BossVerticalMeter.litCountFor(0), 0);
    expect(BossVerticalMeter.litCountFor(0.5), 8);
    expect(BossVerticalMeter.litCountFor(1), 16);
    expect(BossVerticalMeter.litCountFor(2), 16);
    expect(BossVerticalMeter.litCountFor(-1), 0);
  });

  testWidgets('connected meter shows label and readout, 28 dp wide',
      (tester) async {
    await _pump(tester, const BossVerticalMeter(value: 0.42, label: 'CPU'));
    expect(find.text('CPU'), findsOneWidget);
    expect(find.text('42%'), findsOneWidget);
    expect(tester.getSize(find.byType(BossVerticalMeter)).width, 28);
    expect(tester.takeException(), isNull);
  });

  testWidgets('disconnected meter hides the readout', (tester) async {
    await _pump(
      tester,
      const BossVerticalMeter(value: 0.42, label: 'OUT', connected: false),
    );
    expect(find.text('OUT'), findsOneWidget);
    expect(find.text('42%'), findsNothing);
  });
}
