/// NAM tab — local capture library with TONE3000 browse entry point.
///
/// Layout (top to bottom):
///   BROWSE TONE3000  (full-width action button → bottom sheet)
///   NAM Library module  (storage LCD meter)
///   Filter bar  (ON AMP | ON PHONE | ALL)
///   Captures list  (NamCaptureRow per capture)
///   Multi-select action bar  (shown when ≥1 capture is selected)
library;

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/nam_capture.dart';
import '../../core/state/nam_library_state.dart';
import '../../core/theme/boss_theme.dart';
import '../../widgets/bevel_border.dart';
import '../../widgets/boss_lcd_panel.dart';
import '../../widgets/boss_module.dart';
import 'nam_capture_row.dart';
import 'tone3000_browse_sheet.dart';

// ─────────────────────────────────────────────────────────────────────────────
//  Filter enum
// ─────────────────────────────────────────────────────────────────────────────

enum LibraryFilter { onAmp, onPhone, all }

// ─────────────────────────────────────────────────────────────────────────────
//  NAM segment widget
// ─────────────────────────────────────────────────────────────────────────────

class NamSegment extends ConsumerStatefulWidget {
  const NamSegment({super.key});

  @override
  ConsumerState<NamSegment> createState() => _NamSegmentState();
}

class _NamSegmentState extends ConsumerState<NamSegment> {
  LibraryFilter _filter = LibraryFilter.all;
  bool _multiSelect = false;
  final Set<String> _selected = {};

  // ── Filter logic ─────────────────────────────────────────────────────────

  List<NamCapture> _applyFilter(NamLibraryState state) {
    final all = state.localCaptures;
    return switch (_filter) {
      LibraryFilter.onAmp =>
          all.where((c) => c.isLoadedOnAmp).toList(),
      LibraryFilter.onPhone =>
          all.where((c) => c.isOnDevice && !c.isLoadedOnAmp).toList(),
      LibraryFilter.all => all,
    };
  }

  // ── Build ─────────────────────────────────────────────────────────────────

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(namLibraryProvider);
    final filtered = _applyFilter(state);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Expanded(
          child: ListView(
            padding: const EdgeInsets.symmetric(horizontal: 12),
            children: [
              const SizedBox(height: 4),

              // ── Action buttons: BROWSE TONE3000 | IMPORT NAM FILE ──
              Row(
                children: [
                  Expanded(
                    child: _FullWidthButton(
                      label: 'BROWSE TONE3000',
                      icon: Icons.open_in_new,
                      onTap: _onBrowseTone3000,
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: _FullWidthButton(
                      label: 'IMPORT NAM FILE',
                      icon: Icons.upload_file,
                      onTap: _onImportNamFile,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 10),

              // ── Storage LCD ──
              BossModule(
                title: 'NAM LIBRARY',
                child: BossLcdPanel(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                  child: _StorageMeter(state: state),
                ),
              ),
              const SizedBox(height: 8),

              // ── Filter bar ──
              _FilterBar(
                current: _filter,
                onChanged: (f) {
                  setState(() {
                    _filter = f;
                    // Clear multi-select when filter changes.
                    _multiSelect = false;
                    _selected.clear();
                  });
                },
              ),
              const SizedBox(height: 4),

              // ── Capture list ──
              if (filtered.isEmpty)
                _emptyState()
              else
                ...filtered.map(
                  (c) => NamCaptureRow(
                    capture: c,
                    isSelected: _selected.contains(c.sha256Hash),
                    inMultiSelect: _multiSelect,
                    onLongPress: () => setState(() {
                      _multiSelect = true;
                      _selected.add(c.sha256Hash);
                    }),
                    onToggleSelect: () => setState(() {
                      if (_selected.contains(c.sha256Hash)) {
                        _selected.remove(c.sha256Hash);
                        if (_selected.isEmpty) _multiSelect = false;
                      } else {
                        _selected.add(c.sha256Hash);
                      }
                    }),
                    onLoadToAmp: (c.isOnDevice && !c.isLoadedOnAmp)
                        ? () => _loadToAmp(c)
                        : null,
                    onRemoveFromAmp:
                        c.isLoadedOnAmp ? () => _removeFromAmp(c) : null,
                    onDelete: () => _deleteCapture(c),
                    showProgress: state.isTransferring &&
                        (state.transferMessage?.contains(c.name) ?? false),
                    progress: state.transferProgress,
                  ),
                ),

              const SizedBox(height: 24),
            ],
          ),
        ),

        // ── Batch offload bar (multi-select) ──
        if (_multiSelect && _selected.isNotEmpty)
          _MultiSelectBar(
            count: _selected.length,
            onOffload: _batchOffload,
            onCancel: () => setState(() {
              _multiSelect = false;
              _selected.clear();
            }),
          ),
      ],
    );
  }

  // ── Helpers ───────────────────────────────────────────────────────────────

  Widget _emptyState() {
    return const Padding(
      padding: EdgeInsets.symmetric(vertical: 32),
      child: Text(
        'NO CAPTURES IN THIS VIEW',
        textAlign: TextAlign.center,
        style: TextStyle(
            fontSize: 9, letterSpacing: 1.4, color: BossColors.textDim),
      ),
    );
  }

  void _onBrowseTone3000() {
    showModalBottomSheet(
      context: context,
      backgroundColor: BossColors.surfaceDark,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (_) => const Tone3000BrowseSheet(),
    );
  }

  Future<void> _onImportNamFile() async {
    // Open the native file picker restricted to .nam files.
    final result = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['nam'],
      allowMultiple: false,
    );

    if (result == null || result.files.isEmpty) return; // user cancelled
    final file = result.files.single;
    if (file.path == null) return; // path unavailable on some platforms

    try {
      await ref
          .read(namLibraryProvider.notifier)
          .importFromPath(file.path!, file.name);

      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            'IMPORTED ${file.name.toUpperCase()}',
            style: const TextStyle(
              letterSpacing: 1.4,
              color: BossColors.textPrimary,
            ),
          ),
          backgroundColor: BossColors.surfaceDark,
          duration: const Duration(seconds: 2),
        ),
      );
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            'IMPORT FAILED: $e',
            style: const TextStyle(
              letterSpacing: 1.0,
              color: BossColors.textPrimary,
            ),
          ),
          backgroundColor: BossColors.ledRed,
          duration: const Duration(seconds: 3),
        ),
      );
    }
  }

  void _loadToAmp(NamCapture capture) {
    final slot = ref.read(namLibraryProvider).firstEmptySlot ?? 0;
    ref.read(namLibraryProvider.notifier).loadCaptureToAmp(capture, slot);
  }

  void _removeFromAmp(NamCapture capture) {
    if (capture.ampSlotIndex != null) {
      ref
          .read(namLibraryProvider.notifier)
          .offloadFromDevice(capture.ampSlotIndex!);
    }
  }

  void _deleteCapture(NamCapture capture) =>
      ref.read(namLibraryProvider.notifier).deleteCapture(capture.sha256Hash);

  void _batchOffload() {
    final notifier = ref.read(namLibraryProvider.notifier);
    final deviceCaptures = ref.read(namLibraryProvider).deviceCaptures;
    for (final hash in _selected.toList()) {
      final idx = deviceCaptures.indexWhere((c) => c?.sha256Hash == hash);
      if (idx >= 0) {
        // ignore: discarded_futures
        notifier.offloadFromDevice(idx);
      }
    }
    setState(() {
      _multiSelect = false;
      _selected.clear();
    });
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Full-width Boss-styled button
//  Used for both BROWSE TONE3000 and IMPORT NAM FILE.
// ─────────────────────────────────────────────────────────────────────────────

class _FullWidthButton extends StatefulWidget {
  const _FullWidthButton({
    required this.label,
    required this.icon,
    required this.onTap,
  });
  final String label;
  final IconData icon;
  final VoidCallback onTap;

  @override
  State<_FullWidthButton> createState() => _FullWidthButtonState();
}

class _FullWidthButtonState extends State<_FullWidthButton> {
  bool _pressed = false;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTapDown: (_) => setState(() => _pressed = true),
      onTapUp: (_) {
        setState(() => _pressed = false);
        widget.onTap();
      },
      onTapCancel: () => setState(() => _pressed = false),
      child: Transform.translate(
        offset: Offset(0, _pressed ? 1.0 : 0.0),
        child: CustomPaint(
          foregroundPainter: BevelBorderPainter(
            radius: 14,
            width: 1.5,
            top: Colors.white.withOpacity(0.22),
            left: Colors.white.withOpacity(0.14),
            bottom: Colors.black.withOpacity(0.5),
            right: Colors.black.withOpacity(0.3),
          ),
          child: _buildBody(),
        ),
      ),
    );
  }

  Widget _buildBody() {
    return AnimatedContainer(
        duration: const Duration(milliseconds: 80),
        width: double.infinity,
        padding:
            const EdgeInsets.symmetric(horizontal: 11.5, vertical: 12.5),
        constraints: const BoxConstraints(minHeight: 44),
        decoration: BoxDecoration(
          color: BossColors.bossBtn,
          borderRadius: BorderRadius.circular(14),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withOpacity(0.45),
              offset: const Offset(0, 2),
              blurRadius: 6,
            ),
          ],
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
              widget.icon,
              size: 13,
              color: BossColors.textPrimary.withOpacity(0.85),
            ),
            const SizedBox(width: 6),
            Flexible(
              child: Text(
                widget.label,
                style: const TextStyle(
                  fontSize: 8,
                  letterSpacing: 1.4,
                  fontWeight: FontWeight.w600,
                  color: BossColors.textPrimary,
                ),
                overflow: TextOverflow.ellipsis,
              ),
            ),
          ],
        ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Storage meter (inside BossModule → BossLcdPanel)
// ─────────────────────────────────────────────────────────────────────────────

class _StorageMeter extends StatelessWidget {
  const _StorageMeter({required this.state});
  final NamLibraryState state;

  @override
  Widget build(BuildContext context) {
    final used = state.usedStorageBytes;
    final total = state.totalStorageBytes;
    final ratio = total > 0 ? (used / total).clamp(0.0, 1.0) : 0.0;

    return Column(
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            const Text(
              'DEVICE STORAGE',
              style: TextStyle(
                fontSize: 9,
                letterSpacing: 1.4,
                fontWeight: FontWeight.w600,
                color: BossColors.textSecondary,
              ),
            ),
            Text(
              '${state.deviceSlotCount} / 7 SLOTS',
              style: const TextStyle(
                fontFamily: 'ShareTechMono',
                fontSize: 11,
                color: BossColors.segLit,
              ),
            ),
          ],
        ),
        const SizedBox(height: 6),
        ClipRRect(
          borderRadius: BorderRadius.circular(3),
          child: LinearProgressIndicator(
            value: ratio,
            backgroundColor: BossColors.lcdDim,
            valueColor: const AlwaysStoppedAnimation(BossColors.led),
            minHeight: 7,
          ),
        ),
        const SizedBox(height: 6),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(
              '${(used / (1024 * 1024)).toStringAsFixed(1)} MB USED',
              style: TextStyle(
                fontFamily: 'ShareTechMono',
                fontSize: 10,
                color: BossColors.segLit.withOpacity(0.7),
              ),
            ),
            Text(
              '${(total / (1024 * 1024)).toStringAsFixed(1)} MB TOTAL',
              style: TextStyle(
                fontFamily: 'ShareTechMono',
                fontSize: 10,
                color: BossColors.segLit.withOpacity(0.7),
              ),
            ),
          ],
        ),
      ],
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Filter bar  (ON AMP | ON PHONE | ALL)
// ─────────────────────────────────────────────────────────────────────────────

class _FilterBar extends StatelessWidget {
  const _FilterBar({required this.current, required this.onChanged});
  final LibraryFilter current;
  final ValueChanged<LibraryFilter> onChanged;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        _Chip(
          label: 'ON AMP',
          isActive: current == LibraryFilter.onAmp,
          onTap: () => onChanged(LibraryFilter.onAmp),
        ),
        const SizedBox(width: 6),
        _Chip(
          label: 'ON PHONE',
          isActive: current == LibraryFilter.onPhone,
          onTap: () => onChanged(LibraryFilter.onPhone),
        ),
        const SizedBox(width: 6),
        _Chip(
          label: 'ALL',
          isActive: current == LibraryFilter.all,
          onTap: () => onChanged(LibraryFilter.all),
        ),
      ],
    );
  }
}

class _Chip extends StatelessWidget {
  const _Chip(
      {required this.label, required this.isActive, required this.onTap});
  final String label;
  final bool isActive;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: GestureDetector(
        onTap: onTap,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 150),
          padding: const EdgeInsets.symmetric(vertical: 7),
          decoration: BoxDecoration(
            color:
                isActive ? BossColors.bossBtn : BossColors.recess,
            border: Border.all(
              color: isActive
                  ? BossColors.led.withOpacity(0.65)
                  : BossColors.subtleBorder,
            ),
            borderRadius: BorderRadius.circular(8),
          ),
          child: Text(
            label,
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 9,
              fontWeight: FontWeight.w600,
              letterSpacing: 1.4,
              color: isActive ? BossColors.led : BossColors.textDim,
            ),
          ),
        ),
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Multi-select action bar
// ─────────────────────────────────────────────────────────────────────────────

class _MultiSelectBar extends StatelessWidget {
  const _MultiSelectBar({
    required this.count,
    required this.onOffload,
    required this.onCancel,
  });
  final int count;
  final VoidCallback onOffload;
  final VoidCallback onCancel;

  @override
  Widget build(BuildContext context) {
    return Container(
      color: BossColors.surfaceDarker,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
      child: Row(
        children: [
          Text(
            '$count SELECTED',
            style: const TextStyle(
              fontSize: 9,
              letterSpacing: 1.4,
              fontWeight: FontWeight.w600,
              color: BossColors.textPrimary,
            ),
          ),
          const Spacer(),
          GestureDetector(
            onTap: onOffload,
            child: Container(
              padding:
                  const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
              decoration: BoxDecoration(
                border: Border.all(
                    color: BossColors.ledRed.withOpacity(0.7)),
                borderRadius: BorderRadius.circular(8),
              ),
              child: const Text(
                'OFFLOAD',
                style: TextStyle(
                  fontSize: 9,
                  letterSpacing: 1.4,
                  fontWeight: FontWeight.w600,
                  color: BossColors.ledRed,
                ),
              ),
            ),
          ),
          const SizedBox(width: 12),
          GestureDetector(
            onTap: onCancel,
            child: const Text(
              'CANCEL',
              style: TextStyle(
                  fontSize: 9,
                  letterSpacing: 1.4,
                  color: BossColors.textDim),
            ),
          ),
        ],
      ),
    );
  }
}
