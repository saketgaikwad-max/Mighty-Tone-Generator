import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:space_tones/core/theme/boss_theme.dart';
import 'package:space_tones/features/amp/amp_screen.dart';

/// Suppress MissingPluginException from flutter_reactive_ble when tests run
/// on the host (no native BLE platform). Called once before all golden tests.
void _mockBleChannels() {
  final messenger =
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;

  // Method channel: handles initialize(), deinitialize(), scan commands, etc.
  messenger.setMockMethodCallHandler(
    const MethodChannel('flutter_reactive_ble_method'),
    (call) async => null,
  );

  // Event channels: return empty streams so statusStream / scan / connect
  // subscriptions don't throw.
  for (final channelName in const [
    'flutter_reactive_ble_status',
    'flutter_reactive_ble_connected_device',
    'flutter_reactive_ble_char_update',
    'flutter_reactive_ble_scan',
  ]) {
    messenger.setMockStreamHandler(
      EventChannel(channelName),
      MockStreamHandler.inline(onListen: (_, __) {}, onCancel: (_) {}),
    );
  }
}

Future<void> _pumpScreen(WidgetTester tester) async {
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
}

void main() {
  setUpAll(_mockBleChannels);

  testWidgets('AmpScreen golden – iPhone 15 Pro', (tester) async {
    tester.view.physicalSize = const Size(1179, 2556);
    tester.view.devicePixelRatio = 3.0;
    addTearDown(tester.view.reset);

    await _pumpScreen(tester);

    await expectLater(
      find.byType(MaterialApp),
      matchesGoldenFile('goldens/amp_screen.png'),
    );
  });

  testWidgets('AmpScreen golden – tall viewport (all three sections)',
      (tester) async {
    tester.view.physicalSize = const Size(393 * 3, 2900 * 3);
    tester.view.devicePixelRatio = 3.0;
    addTearDown(tester.view.reset);

    await _pumpScreen(tester);

    await expectLater(
      find.byType(MaterialApp),
      matchesGoldenFile('goldens/amp_screen_tall.png'),
    );
  });
}
