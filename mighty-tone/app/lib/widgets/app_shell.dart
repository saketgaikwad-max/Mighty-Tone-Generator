import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import '../core/theme/boss_theme.dart';

// A single nav destination descriptor.
class _NavItem {
  final String path;
  final String label;
  final IconData icon;
  const _NavItem(this.path, this.label, this.icon);
}

/// Root shell widget — wraps every tab's content in a Scaffold with the
/// 4-tab Boss-style bottom nav bar.
///
/// Tab order (confirmed Sprint-1 spec):
///   0  AMP       /amp
///   1  LIBRARY   /library   (NamLibraryScreen; Patches is an internal segment)
///   2  DRUMS     /drums     (always visible — no firmware gate)
///   3  SETTINGS  /settings
class AppShell extends StatelessWidget {
  final Widget child;
  const AppShell({super.key, required this.child});

  static const _items = <_NavItem>[
    _NavItem('/amp',      'AMP',      Icons.tune),
    _NavItem('/library',  'LIBRARY',  Icons.library_music),
    _NavItem('/drums',    'DRUMS',    Icons.music_note),
    _NavItem('/settings', 'SETTINGS', Icons.settings),
  ];

  int _currentIndex(BuildContext context) {
    final location = GoRouterState.of(context).uri.path;
    final idx = _items.indexWhere((item) => item.path == location);
    return idx >= 0 ? idx : 0;
  }

  @override
  Widget build(BuildContext context) {
    final index = _currentIndex(context);
    return Scaffold(
      body: SafeArea(child: child),
      bottomNavigationBar: _BossNavBar(
        currentIndex: index,
        items: _items,
        onTap: (i) => context.go(_items[i].path),
      ),
    );
  }
}

class _BossNavBar extends StatelessWidget {
  final int currentIndex;
  final List<_NavItem> items;
  final ValueChanged<int> onTap;

  const _BossNavBar({
    required this.currentIndex,
    required this.items,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.fromLTRB(12, 0, 12, 26),
      padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
      decoration: BoxDecoration(
        color: BossColors.recess,
        border: Border.all(color: BossColors.subtleBorder),
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withOpacity(0.5),
            blurRadius: 6,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceAround,
        children: List.generate(items.length, (i) {
          final active = i == currentIndex;
          final item = items[i];
          return Expanded(
            child: GestureDetector(
              onTap: () => onTap(i),
              behavior: HitTestBehavior.opaque,
              child: Container(
                padding:
                    const EdgeInsets.symmetric(vertical: 5, horizontal: 4),
                decoration: BoxDecoration(
                  color: active ? BossColors.bossBtn : Colors.transparent,
                  border: Border.all(
                    color:
                        active ? BossColors.bossBtnBorder : Colors.transparent,
                  ),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      item.icon,
                      size: 18,
                      // Active: BossColors.led (teal). Inactive: BossColors.textDim.
                      color: active ? BossColors.led : BossColors.textDim,
                    ),
                    const SizedBox(height: 4),
                    Text(
                      item.label,
                      style: TextStyle(
                        fontSize: 8,
                        letterSpacing: 1.4,
                        color: active ? BossColors.led : BossColors.textDim,
                      ),
                    ),
                    const SizedBox(height: 4),
                    // Active LED dot with teal glow.
                    Container(
                      width: 9,
                      height: 9,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: active ? BossColors.led : BossColors.ledOff,
                        boxShadow: active
                            ? [
                                BoxShadow(
                                  color: BossColors.led.withOpacity(0.75),
                                  blurRadius: 8,
                                ),
                              ]
                            : null,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          );
        }),
      ),
    );
  }
}
