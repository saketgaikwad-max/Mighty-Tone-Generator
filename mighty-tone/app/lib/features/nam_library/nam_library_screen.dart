/// Library screen shell — 4-segment tabs: NAM | DSP | STOCK | PATCHES.
///
/// Replaces the old NamLibraryScreen single-view with a segmented layout.
/// Patches is absorbed here as the 4th segment; no separate /patches route.
library;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_switcher.dart';
import 'dsp_segment.dart';
import 'nam_segment.dart';
import 'patches_segment.dart';
import 'stock_segment.dart';

// ─────────────────────────────────────────────────────────────────────────────
//  Library screen
// ─────────────────────────────────────────────────────────────────────────────

class NamLibraryScreen extends ConsumerStatefulWidget {
  const NamLibraryScreen({super.key});

  @override
  ConsumerState<NamLibraryScreen> createState() => _NamLibraryScreenState();
}

class _NamLibraryScreenState extends ConsumerState<NamLibraryScreen> {
  int _tabIndex = 0;

  static const _tabs = ['NAM', 'DSP', 'STOCK', 'PATCHES'];

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // ── Segment tabs ────────────────────────────────────────────────
        Padding(
          padding: const EdgeInsets.fromLTRB(12, 12, 12, 0),
          child: BossSwitcher(
            options: _tabs,
            selectedIndex: _tabIndex,
            onChanged: (i) => setState(() => _tabIndex = i),
            isBoxStyle: true,
          ),
        ),
        const SizedBox(height: 8),
        // ── Segment content ─────────────────────────────────────────────
        // IndexedStack preserves each segment's scroll/state across tab switches.
        Expanded(
          child: IndexedStack(
            index: _tabIndex,
            children: const [
              NamSegment(),
              DspSegment(),
              StockSegment(),
              PatchesSegment(),
            ],
          ),
        ),
      ],
    );
  }
}
