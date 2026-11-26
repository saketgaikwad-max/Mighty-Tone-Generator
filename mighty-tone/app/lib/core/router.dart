import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../features/amp/amp_screen.dart';
import '../features/nam_library/nam_library_screen.dart';
import '../features/drums/drums_screen.dart';
import '../features/settings/settings_screen.dart';
import '../widgets/app_shell.dart';

final _rootNavigatorKey = GlobalKey<NavigatorState>();

// 4 confirmed tabs (Sprint 1):
//   0 = AMP         → /amp
//   1 = LIBRARY     → /library  (NamLibraryScreen; Patches absorbed internally)
//   2 = DRUMS       → /drums    (always visible — per Sprint-1 spec decision)
//   3 = SETTINGS    → /settings
final routerProvider = Provider<GoRouter>((ref) {
  return GoRouter(
    navigatorKey: _rootNavigatorKey,
    initialLocation: '/amp',
    routes: [
      ShellRoute(
        builder: (context, state, child) => AppShell(child: child),
        routes: [
          GoRoute(path: '/amp',      builder: (_, __) => const AmpScreen()),
          GoRoute(path: '/library',  builder: (_, __) => const NamLibraryScreen()),
          GoRoute(path: '/drums',    builder: (_, __) => const DrumsScreen()),
          GoRoute(path: '/settings', builder: (_, __) => const SettingsScreen()),
        ],
      ),
    ],
  );
});
