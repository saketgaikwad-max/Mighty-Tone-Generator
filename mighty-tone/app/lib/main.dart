import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:hive_flutter/hive_flutter.dart';
import 'core/protocol/tone3000_auth.dart' show SecureSessionStore;
import 'core/protocol/tone3000_client.dart' show tone3000SessionStoreProvider;
import 'core/theme/boss_theme.dart';
import 'core/router.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Hive.initFlutter();
  await Hive.openBox<Map>('nam_captures');

  // Inject the OS-keychain-backed session store so tokens survive app restarts.
  // The Tone3000AuthNotifier auto-calls restoreSession() on first creation,
  // so no explicit restore call is needed here.
  runApp(
    ProviderScope(
      overrides: [
        tone3000SessionStoreProvider
            .overrideWithValue(SecureSessionStore()),
      ],
      child: const SpaceTonesApp(),
    ),
  );
}

class SpaceTonesApp extends ConsumerWidget {
  const SpaceTonesApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final router = ref.watch(routerProvider);
    return MaterialApp.router(
      title: 'Space Tones',
      debugShowCheckedModeBanner: false,
      theme: BossTheme.dark,
      routerConfig: router,
    );
  }
}
