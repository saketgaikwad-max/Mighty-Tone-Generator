import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/chain.dart';
import '../../core/models/dsp_effect.dart';
import '../../core/models/effect.dart';
import '../../core/state/amp_state.dart';
import '../../core/theme/boss_theme.dart';
import '../../widgets/chain_block_card.dart';
import 'dsp_library_sheet.dart';

/// Zig-zag signal chain display with arrow/curve connectors.
///
/// Lays out blocks in rows of 4, alternating LTR and RTL,
/// with horizontal arrow connectors between blocks in a row
/// and curved turn connectors between rows.
///
/// The eq slot renders as a PEQ card variant (firmware-baked, no capture).
class ChainStrip extends ConsumerWidget {
  const ChainStrip({super.key});

  static const int _blocksPerRow = 4;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final ampState = ref.watch(ampProvider);
    final chain = ampState.chain;
    final selectedIdx = ampState.selectedSlotIndex;
    final notifier = ref.read(ampProvider.notifier);

    // Build a flat list of block data: all 11 slots
    final blocks = <_BlockData>[];
    for (var i = 0; i < chain.slots.length; i++) {
      blocks.add(_BlockData(
        index: i,
        slot: chain.slots[i],
        isSelected: i == selectedIdx,
      ));
    }

    // Split into rows of _blocksPerRow
    final rows = <List<_BlockData>>[];
    for (var i = 0; i < blocks.length; i += _blocksPerRow) {
      final end = (i + _blocksPerRow).clamp(0, blocks.length);
      rows.add(blocks.sublist(i, end));
    }

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 2),
      child: Column(
        children: [
          for (var rowIdx = 0; rowIdx < rows.length; rowIdx++) ...[
            if (rowIdx > 0) _TurnConnector(isRightToLeft: rowIdx.isOdd),
            _ChainRow(
              blocks: rows[rowIdx],
              chain: chain,
              isReversed: rowIdx.isOdd,
              slotAlgoIds: ampState.slotAlgoIds,
              onBlockTap: (data) => notifier.selectSlot(data.index),
              onBlockLongPress: (data) {
                // Slots 0–8: open DSP library to assign a DaisySP algorithm.
                if (data.index < 9) {
                  showModalBottomSheet<void>(
                    context: context,
                    isScrollControlled: true,
                    backgroundColor: Colors.transparent,
                    builder: (_) => DspLibrarySheet(
                      slotIndex: data.index,
                      slotName: chain
                          .slotAt(data.index)
                          .slotType
                          .displayName
                          .toUpperCase(),
                      currentAlgoId: ampState.slotAlgoIds[data.index],
                    ),
                  );
                } else {
                  // Slots 9–10 (Cab / SR): keep existing bypass toggle.
                  final isCabLocked =
                      data.slot.slotType == EffectSlotType.cab &&
                          ampState.isAmpCabLoaded;
                  if (!isCabLocked && data.slot.isNotEmpty) {
                    notifier.toggleSlotBypass(data.index);
                  }
                }
              },
              onAddTap: () => _showAddCaptureDialog(context),
              showAddButton: rowIdx == rows.length - 1,
              isAmpCabActive: ampState.isAmpCabLoaded,
            ),
          ],
        ],
      ),
    );
  }

  void _showAddCaptureDialog(BuildContext context) {
    showDialog(
      context: context,
      builder: (_) => AlertDialog(
        backgroundColor: BossColors.surfaceDark,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: const BorderSide(color: BossColors.outline),
        ),
        title: const Text(
          'NAM Library',
          style: TextStyle(
            fontSize: 17,
            fontWeight: FontWeight.w500,
            letterSpacing: 1,
            color: BossColors.textPrimary,
          ),
        ),
        content: const Text(
          'Browse TONE3000 captures and load one into this slot.\n\n'
          'Select a chain block first, then pick a capture from the library.',
          style: TextStyle(fontSize: 12, color: BossColors.textSecondary),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('OK', style: TextStyle(color: BossColors.led)),
          ),
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Internal data model
// ---------------------------------------------------------------------------

class _BlockData {
  final int index;
  final ChainSlot slot;
  final bool isSelected;

  const _BlockData({
    required this.index,
    required this.slot,
    required this.isSelected,
  });
}

// ---------------------------------------------------------------------------
// Row widget
// ---------------------------------------------------------------------------

class _ChainRow extends StatelessWidget {
  const _ChainRow({
    required this.blocks,
    required this.chain,
    required this.isReversed,
    required this.onBlockTap,
    required this.onAddTap,
    required this.slotAlgoIds,
    this.onBlockLongPress,
    this.showAddButton = false,
    this.isAmpCabActive = false,
  });

  final List<_BlockData> blocks;
  final SignalChain chain;
  final bool isReversed;
  final ValueChanged<_BlockData> onBlockTap;
  final ValueChanged<_BlockData>? onBlockLongPress;
  final VoidCallback onAddTap;
  final bool showAddButton;

  /// DaisySP algorithm IDs for the 9 reorderable slots (from AmpState).
  /// Length is always 9; slots beyond index 8 (Cab/SR) use 0.
  final List<int> slotAlgoIds;

  /// Forwarded from [AmpState.isAmpCabLoaded]; true when an amp+cab capture
  /// is loaded in the NAM slot so the cab block can show its 'IN NAM' badge.
  final bool isAmpCabActive;

  /// Look up the DaisySP algo name for display, or null if Stock.
  String? _dspAlgoName(int slotIndex) {
    final algoId =
        slotIndex < slotAlgoIds.length ? slotAlgoIds[slotIndex] : 0;
    if (algoId == 0) return null;
    for (final e in kDspCatalog) {
      if (e.algoId == algoId) return e.name;
    }
    return null;
  }

  @override
  Widget build(BuildContext context) {
    final children = <Widget>[];
    final ordered = isReversed ? blocks.reversed.toList() : blocks;

    for (var i = 0; i < ordered.length; i++) {
      final data = ordered[i];
      final slot = data.slot;
      final algoId = data.index < slotAlgoIds.length
          ? slotAlgoIds[data.index]
          : 0;
      final dspName = _dspAlgoName(data.index);

      if (slot.isEmpty && slot.slotType != EffectSlotType.eq && algoId == 0) {
        // Empty non-PEQ slot with no DSP assigned → "TAP TO ADD" placeholder.
        // Long-press still opens DSP library so user can assign an effect.
        children.add(
          ChainBlockCard.empty(
            onTap: () => onAddTap(),
            onLongPress: onBlockLongPress != null
                ? () => onBlockLongPress!(data)
                : null,
          ),
        );
      } else if (slot.slotType == EffectSlotType.eq) {
        // Always render as PEQ card regardless of capture state.
        children.add(
          ChainBlockCard.peqSlot(
            peq: chain.peq,
            isSelected: data.isSelected,
            onTap: () => onBlockTap(data),
          ),
        );
      } else {
        // Non-empty slot OR empty slot with a DSP algo assigned.
        children.add(
          ChainBlockCard.fromSlot(
            slot: slot,
            isSelected: data.isSelected,
            onTap: () => onBlockTap(data),
            onLongPress: onBlockLongPress != null
                ? () => onBlockLongPress!(data)
                : null,
            // Show 'IN NAM' badge on the cab block when an amp+cab NAM capture
            // is loaded (cab IR is already included in that capture).
            isAmpCabActive:
                slot.slotType == EffectSlotType.cab && isAmpCabActive,
            // Show DSP algo name + badge when a custom algorithm is assigned.
            dspAlgoName: dspName,
          ),
        );
      }

      // Arrow connector (not after the last block in row)
      if (i < ordered.length - 1) {
        children.add(const _HorizontalArrow());
      }
    }

    // Add button at the end of the last row if there's room
    if (showAddButton && ordered.length < 4) {
      children.add(const _HorizontalArrow());
      children.add(ChainBlockCard.empty(onTap: onAddTap));
    }

    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: children,
    );
  }
}

// ---------------------------------------------------------------------------
// Arrow / turn connectors
// ---------------------------------------------------------------------------

class _HorizontalArrow extends StatelessWidget {
  const _HorizontalArrow();

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 16,
      height: 20,
      child: CustomPaint(painter: _ArrowPainter()),
    );
  }
}

class _ArrowPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = BossColors.chromeDark
      ..strokeWidth = 1.3
      ..strokeCap = StrokeCap.round;

    final cy = size.height / 2;
    canvas.drawLine(Offset(0, cy), Offset(size.width - 4, cy), paint);
    canvas.drawLine(
      Offset(size.width - 6, cy - 3),
      Offset(size.width - 2, cy),
      paint,
    );
    canvas.drawLine(
      Offset(size.width - 6, cy + 3),
      Offset(size.width - 2, cy),
      paint,
    );
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

class _TurnConnector extends StatelessWidget {
  const _TurnConnector({required this.isRightToLeft});
  final bool isRightToLeft;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 16,
      child: Padding(
        padding: EdgeInsets.only(
          left: isRightToLeft ? 0 : 6,
          right: isRightToLeft ? 6 : 0,
        ),
        child: Align(
          alignment:
              isRightToLeft ? Alignment.centerRight : Alignment.centerLeft,
          child: SizedBox(
            width: 28,
            height: 16,
            child: CustomPaint(
              painter: _TurnPainter(flipX: !isRightToLeft),
            ),
          ),
        ),
      ),
    );
  }
}

class _TurnPainter extends CustomPainter {
  const _TurnPainter({this.flipX = false});
  final bool flipX;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = BossColors.chromeDark.withOpacity(0.65)
      ..strokeWidth = 1.3
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    if (flipX) {
      canvas.scale(-1, 1);
      canvas.translate(-size.width, 0);
    }

    final path = Path()
      ..moveTo(size.width, 0)
      ..quadraticBezierTo(
        size.width, size.height, size.width - 14, size.height,
      );

    canvas.drawPath(path, paint);

    final endPaint = Paint()
      ..color = BossColors.chromeDark.withOpacity(0.65)
      ..strokeWidth = 1.3
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(
      Offset(size.width - 14, size.height),
      Offset(size.width - 10, size.height - 3),
      endPaint,
    );
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

