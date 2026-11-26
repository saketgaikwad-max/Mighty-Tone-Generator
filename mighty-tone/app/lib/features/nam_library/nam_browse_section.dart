/// Self-contained TONE3000 browse panel widget.
library;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/nam_capture.dart';
import '../../core/state/nam_library_state.dart';
import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_module.dart';
import 'nam_capture_row.dart';

/// Expandable TONE3000 catalog search + results, wired to [namLibraryProvider].
/// [activeGearType] from the parent's category filter is forwarded to the API.
class NamBrowseSection extends ConsumerStatefulWidget {
  const NamBrowseSection({super.key, this.activeGearType});
  final NamGearType? activeGearType;

  @override
  ConsumerState<NamBrowseSection> createState() => _NamBrowseSectionState();
}

class _NamBrowseSectionState extends ConsumerState<NamBrowseSection> {
  final _ctrl = TextEditingController();

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  void didUpdateWidget(NamBrowseSection old) {
    super.didUpdateWidget(old);
    // Re-trigger search when the category filter changes.
    if (old.activeGearType != widget.activeGearType) _search();
  }

  void _search() {
    ref.read(namLibraryProvider.notifier).browseTone3000(
          _ctrl.text.trim(),
          widget.activeGearType,
          1,
        );
  }

  void _download(NamCapture c) {
    final id = c.metadata.tone3000Id;
    if (id != null) {
      ref.read(namLibraryProvider.notifier).downloadCapture(id);
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(namLibraryProvider);
    return BossModule(
      title: 'TONE3000',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Search field
          Container(
            padding:
                const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
            decoration: BoxDecoration(
              color: BossColors.recess,
              borderRadius: BorderRadius.circular(8),
              border: Border.all(color: BossColors.subtleBorder),
            ),
            child: Row(children: [
              const Icon(Icons.search, size: 14, color: BossColors.textDim),
              const SizedBox(width: 8),
              Expanded(
                child: TextField(
                  controller: _ctrl,
                  style: const TextStyle(
                      fontSize: 11, color: BossColors.textPrimary),
                  decoration: const InputDecoration(
                    hintText: 'Search captures...',
                    hintStyle:
                        TextStyle(fontSize: 11, color: BossColors.textDim),
                    isDense: true,
                    border: InputBorder.none,
                    contentPadding: EdgeInsets.zero,
                  ),
                  onSubmitted: (_) => _search(),
                ),
              ),
              GestureDetector(
                onTap: _search,
                child: const Text(
                  'GO',
                  style: TextStyle(
                    fontSize: 9,
                    letterSpacing: 1.4,
                    fontWeight: FontWeight.w600,
                    color: BossColors.led,
                  ),
                ),
              ),
            ]),
          ),
          const SizedBox(height: 10),
          // Results area
          if (state.isBrowsing)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 20),
              child: Center(
                child: CircularProgressIndicator(
                  valueColor: AlwaysStoppedAnimation(BossColors.led),
                  strokeWidth: 2,
                ),
              ),
            )
          else if (state.browseError != null)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 12),
              child: Text(
                state.browseError!,
                textAlign: TextAlign.center,
                style: const TextStyle(
                    fontSize: 9, letterSpacing: 1, color: BossColors.ledRed),
              ),
            )
          else if (state.browseCatalog.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 16),
              child: Text(
                'SEARCH TO BROWSE CAPTURES',
                textAlign: TextAlign.center,
                style: TextStyle(
                    fontSize: 9,
                    letterSpacing: 1.4,
                    color: BossColors.textDim),
              ),
            )
          else
            ...state.browseCatalog.map(
              (c) => NamCaptureRow(
                capture: c,
                onDownload: () => _download(c),
              ),
            ),
        ],
      ),
    );
  }
}
