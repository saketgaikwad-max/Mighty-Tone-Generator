import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/dsp_effect.dart';
import '../../core/models/effect.dart';
import '../../core/state/amp_state.dart';
import '../../core/state/meter_state.dart';
import '../../core/theme/boss_theme.dart';
import '../../widgets/chain_block_card.dart';
import 'dsp_library_sheet.dart';

/// Zig-zag signal chain: 2 rows × 6 cells (11 firmware blocks + ADD).
///
/// Row 1 runs left-to-right (slots 0–5); row 2 runs right-to-left
/// (slots 6–10, then ADD). Arrows join neighbours in a row and a rounded
/// bracket connector turns from the end of row 1 into the start of row 2.
/// The grid scales down to fit narrow screens.
class ChainStrip extends ConsumerWidget {
  const ChainStrip({super.key});

  static const int blocksPerRow = 6;
  static const double gap = 6;
  static const double rowGap = 16;

  /// Room to the right of row 1 for the turn connector.
  static const double turnMargin = 10;

  static const double gridWidth = blocksPerRow * ChainBlockCard.width +
      (blocksPerRow - 1) * gap +
      turnMargin;
  static const double gridHeight = 2 * ChainBlockCard.height + rowGap;

  /// Top-left of grid cell [cell] (0–11, chain order).
  static Offset cellOrigin(int cell) {
    final row = cell ~/ blocksPerRow;
    final col = cell % blocksPerRow;
    final visualCol = row.isEven ? col : blocksPerRow - 1 - col;
    return Offset(
      visualCol * (ChainBlockCard.width + gap),
      row * (ChainBlockCard.height + rowGap),
    );
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final ampState = ref.watch(ampProvider);
    final meters = ref.watch(meterLevelsProvider);
    final chain = ampState.chain;
    final notifier = ref.read(ampProvider.notifier);
    final hotSlot = meters.isCpuHigh ? meters.hottestSlot : -1;
    final isDry = ampState.isDryMode;

    void onSwipe(int index, bool enabled) {
      if (isDry) {
        ScaffoldMessenger.maybeOf(context)
          ?..hideCurrentSnackBar()
          ..showSnackBar(const SnackBar(
            content: Text('Chain bypassed — tap DRY to return'),
          ));
        return;
      }
      if (notifier.setSlotEnabled(index, enabled)) {
        HapticFeedback.lightImpact();
      }
    }

    final cards = <Widget>[];
    for (var i = 0; i < chain.slots.length; i++) {
      // DRY shows every block bypassed (hollow LED); the chain keeps the
      // user's states for restore.
      final slot = isDry
          ? chain.slots[i].copyWith(enabled: false)
          : chain.slots[i];
      final isSelected = i == ampState.selectedSlotIndex;
      if (slot.slotType == EffectSlotType.eq) {
        cards.add(ChainBlockCard.peqSlot(
          peq: isDry ? chain.peq.copyWith(enabled: false) : chain.peq,
          isSelected: isSelected,
          isCpuHot: i == hotSlot,
          onTap: () => notifier.selectSlot(i),
          onSwipeEnable: (en) => onSwipe(i, en),
        ));
        continue;
      }
      cards.add(ChainBlockCard.fromSlot(
        slot: slot,
        isSelected: isSelected,
        isCpuHot: i == hotSlot,
        onTap: () => notifier.selectSlot(i),
        onLongPress: () => _onLongPress(context, ref, i),
        onSwipeEnable: (en) => onSwipe(i, en),
        // 'IN NAM' on the cab block when an amp+cab capture is loaded (the
        // cab IR is already part of that capture).
        isAmpCabActive:
            slot.slotType == EffectSlotType.cab && ampState.isAmpCabLoaded,
        dspAlgoName: _dspAlgoName(ampState.slotAlgoIds, slot.slotType.planASlot),
      ));
    }
    cards.add(ChainBlockCard.empty(
      onTap: () => _showAddCaptureDialog(context),
    ));

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Center(
        child: FittedBox(
          fit: BoxFit.scaleDown,
          child: SizedBox(
            width: gridWidth,
            height: gridHeight,
            child: Stack(
              children: [
                Positioned.fill(
                  child: CustomPaint(
                    painter: _ChainConnectorPainter(cellCount: cards.length),
                  ),
                ),
                for (var c = 0; c < cards.length; c++)
                  Positioned(
                    left: cellOrigin(c).dx,
                    top: cellOrigin(c).dy,
                    child: isDry && c < chain.slots.length
                        ? Opacity(opacity: 0.35, child: cards[c])
                        : cards[c],
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  /// DaisySP algorithm name for Plan A [planASlot], or null when Stock.
  static String? _dspAlgoName(List<int> slotAlgoIds, int? planASlot) {
    if (planASlot == null) return null;
    final algoId = planASlot < slotAlgoIds.length ? slotAlgoIds[planASlot] : 0;
    if (algoId == 0) return null;
    for (final e in kDspCatalog) {
      if (e.algoId == algoId) return e.name;
    }
    return null;
  }

  void _onLongPress(BuildContext context, WidgetRef ref, int index) {
    final ampState = ref.read(ampProvider);
    final slot = ampState.chain.slotAt(index);
    // Nodes 1–9: open DSP library. The firmware addresses Plan A slots by
    // node id − 1, not by display position (the chain may be reordered).
    final planASlot = slot.slotType.planASlot;
    if (planASlot != null) {
      showModalBottomSheet<void>(
        context: context,
        isScrollControlled: true,
        backgroundColor: Colors.transparent,
        builder: (_) => DspLibrarySheet(
          slotIndex: planASlot,
          slotName: slot.slotType.displayName.toUpperCase(),
          currentAlgoId: ampState.slotAlgoIds[planASlot],
        ),
      );
      return;
    }
    // WAH / SR endpoints (nodes 0 and 10): keep existing bypass toggle.
    final isCabLocked =
        slot.slotType == EffectSlotType.cab && ampState.isAmpCabLoaded;
    if (!isCabLocked && slot.isNotEmpty) {
      ref.read(ampProvider.notifier).toggleSlotBypass(index);
    }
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
// Connectors: in-row arrows + rounded turn from row 1 into row 2
// ---------------------------------------------------------------------------

class _ChainConnectorPainter extends CustomPainter {
  const _ChainConnectorPainter({required this.cellCount});

  final int cellCount;

  static const double _strokeWidth = 2;
  static const double _turnStep = 8;
  static const double _cornerRadius = 6;
  static const double _arrowSize = 3;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = BossColors.line
      ..strokeWidth = _strokeWidth
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    const w = ChainBlockCard.width;
    const midY = ChainBlockCard.height / 2;

    // Arrows between neighbours in the same row, pointing along the flow.
    for (var c = 0; c + 1 < cellCount; c++) {
      if ((c + 1) % ChainStrip.blocksPerRow == 0) continue;
      final a = ChainStrip.cellOrigin(c);
      final b = ChainStrip.cellOrigin(c + 1);
      final y = a.dy + midY;
      if (b.dx > a.dx) {
        final start = a.dx + w + 1;
        final end = b.dx - 1;
        canvas.drawLine(Offset(start, y), Offset(end, y), paint);
        _arrowHead(canvas, Offset(end, y), pointsRight: true, paint: paint);
      } else {
        final start = a.dx - 1;
        final end = b.dx + w + 1;
        canvas.drawLine(Offset(start, y), Offset(end, y), paint);
        _arrowHead(canvas, Offset(end, y), pointsRight: false, paint: paint);
      }
    }

    // Turn: right edge of the last row-1 block → right, down, left into the
    // first row-2 block (directly below it, since row 2 runs right-to-left).
    if (cellCount > ChainStrip.blocksPerRow) {
      final from = ChainStrip.cellOrigin(ChainStrip.blocksPerRow - 1);
      final to = ChainStrip.cellOrigin(ChainStrip.blocksPerRow);
      final startX = from.dx + w;
      final endX = to.dx + w;
      final turnX = startX + _turnStep;
      final y1 = from.dy + midY;
      final y2 = to.dy + midY;
      const r = Radius.circular(_cornerRadius);
      final path = Path()
        ..moveTo(startX, y1)
        ..lineTo(turnX - _cornerRadius, y1)
        ..arcToPoint(Offset(turnX, y1 + _cornerRadius), radius: r)
        ..lineTo(turnX, y2 - _cornerRadius)
        ..arcToPoint(Offset(turnX - _cornerRadius, y2), radius: r)
        ..lineTo(endX, y2);
      canvas.drawPath(path, paint);
      _arrowHead(canvas, Offset(endX, y2), pointsRight: false, paint: paint);
    }
  }

  void _arrowHead(
    Canvas canvas,
    Offset tip, {
    required bool pointsRight,
    required Paint paint,
  }) {
    final back = pointsRight ? -_arrowSize : _arrowSize;
    canvas.drawPath(
      Path()
        ..moveTo(tip.dx + back, tip.dy - _arrowSize)
        ..lineTo(tip.dx, tip.dy)
        ..lineTo(tip.dx + back, tip.dy + _arrowSize),
      paint,
    );
  }

  @override
  bool shouldRepaint(_ChainConnectorPainter old) => old.cellCount != cellCount;
}
