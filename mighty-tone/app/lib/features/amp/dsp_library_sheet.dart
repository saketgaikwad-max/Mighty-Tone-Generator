/// DSP Library bottom sheet — browse DaisySP effects and assign to a chain slot.
///
/// Opened by long-pressing any of the 9 reorderable chain block cards.
/// Sends the NS op NC firmware command and NS op NW param SysEx on
/// user confirmation.  Never sends CC 29, CC 30, CC 90, CC 91, or CC 92.
library;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/dsp_effect.dart';
import '../../core/state/amp_state.dart';
import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_fader.dart';
import '../../widgets/boss_led.dart';

// ---------------------------------------------------------------------------
// DspLibrarySheet
// ---------------------------------------------------------------------------

/// Modal bottom sheet for browsing the DaisySP catalog and assigning an
/// effect to [slotIndex].
///
/// Usage:
/// ```dart
/// showModalBottomSheet(
///   context: context,
///   isScrollControlled: true,
///   backgroundColor: Colors.transparent,
///   builder: (_) => DspLibrarySheet(
///     slotIndex: 3,
///     slotName: 'MODULATION',
///     currentAlgoId: 0,
///   ),
/// );
/// ```
class DspLibrarySheet extends ConsumerStatefulWidget {
  const DspLibrarySheet({
    super.key,
    required this.slotIndex,
    required this.slotName,
    required this.currentAlgoId,
  });

  /// Chain slot index (0–8) that this sheet is editing.
  final int slotIndex;

  /// Display name of the slot shown in the header (uppercase, e.g. 'GATE').
  final String slotName;

  /// The algo currently assigned to this slot (0 = Stock).
  final int currentAlgoId;

  @override
  ConsumerState<DspLibrarySheet> createState() => _DspLibrarySheetState();
}

class _DspLibrarySheetState extends ConsumerState<DspLibrarySheet> {
  /// The algo ID currently highlighted / selected in the sheet UI.
  late int _selectedAlgoId;

  /// Per-algo param0 values (in the param's min–max range).
  final Map<int, double> _param0 = {};

  /// Per-algo param1 values (in the param's min–max range).
  final Map<int, double> _param1 = {};

  @override
  void initState() {
    super.initState();
    _selectedAlgoId = widget.currentAlgoId;
    // Seed param values from catalog defaults.
    for (final e in kDspCatalog) {
      _param0[e.algoId] = e.param0.defaultValue;
      _param1[e.algoId] = e.param1.defaultValue;
    }
  }

  // ---- Actions ------------------------------------------------------------

  void _selectEffect(int algoId) {
    setState(() => _selectedAlgoId = algoId);
  }

  /// Send NS op NC + optional param CCs, then close.
  void _assign() {
    final notifier = ref.read(ampProvider.notifier);
    notifier.assignSlotAlgo(widget.slotIndex, _selectedAlgoId);

    if (_selectedAlgoId != 0) {
      final effect = kDspCatalog.firstWhere(
        (e) => e.algoId == _selectedAlgoId,
        orElse: () => kDspCatalog.first,
      );
      // Normalise to 0.0–1.0 and send both params in one NS op NW message.
      final p0 = (_param0[_selectedAlgoId]! - effect.param0.min) /
          (effect.param0.max - effect.param0.min);
      final p1 = (_param1[_selectedAlgoId]! - effect.param1.min) /
          (effect.param1.max - effect.param1.min);
      notifier.setSlotParam(widget.slotIndex, p0.clamp(0.0, 1.0), p1.clamp(0.0, 1.0));
    }
    Navigator.pop(context);
  }

  /// Send algo_id=0 (Stock restore) and close.
  void _restoreStock() {
    ref.read(ampProvider.notifier).assignSlotAlgo(widget.slotIndex, 0);
    Navigator.pop(context);
  }

  // ---- Build --------------------------------------------------------------

  @override
  Widget build(BuildContext context) {
    return ConstrainedBox(
      constraints: BoxConstraints(
        maxHeight: MediaQuery.of(context).size.height * 0.78,
      ),
      child: SafeArea(
        top: false,
        child: Container(
          decoration: const BoxDecoration(
            color: BossColors.surfaceDarker,
            borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              _buildHandle(),
              _buildHeader(),
              const Padding(
                padding: EdgeInsets.symmetric(horizontal: 16),
                child: Divider(height: 1, thickness: 1, color: BossColors.outline),
              ),
              Flexible(child: _buildEffectList()),
              const Padding(
                padding: EdgeInsets.symmetric(horizontal: 16),
                child: Divider(height: 1, thickness: 1, color: BossColors.outline),
              ),
              _buildFooter(),
            ],
          ),
        ),
      ),
    );
  }

  // ---- Header & handle ----------------------------------------------------

  Widget _buildHandle() {
    return Center(
      child: Container(
        width: 36,
        height: 4,
        margin: const EdgeInsets.only(top: 10, bottom: 4),
        decoration: BoxDecoration(
          color: BossColors.outline,
          borderRadius: BorderRadius.circular(2),
        ),
      ),
    );
  }

  Widget _buildHeader() {
    // Look up the name of the effect currently assigned (may differ from
    // _selectedAlgoId if the user browsed but hasn't tapped Assign yet).
    final currentEffect = kDspCatalog.firstWhere(
      (e) => e.algoId == widget.currentAlgoId,
      orElse: () => kDspCatalog.first,
    );

    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 10, 16, 10),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'DSP LIBRARY',
                  style: TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.w500,
                    letterSpacing: 1,
                    color: BossColors.textPrimary,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  'ASSIGN TO: ${widget.slotName}',
                  style: const TextStyle(
                    fontSize: 9,
                    fontWeight: FontWeight.w600,
                    letterSpacing: 1.4,
                    color: BossColors.textSecondary,
                  ),
                ),
              ],
            ),
          ),
          // Current assignment chip (shows only when a custom algo is active).
          if (widget.currentAlgoId != 0)
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
              decoration: BoxDecoration(
                color: BossColors.led.withOpacity(0.1),
                borderRadius: BorderRadius.circular(8),
                border: Border.all(color: BossColors.led.withOpacity(0.4)),
              ),
              child: Text(
                currentEffect.name.toUpperCase(),
                style: const TextStyle(
                  fontSize: 8,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 1.2,
                  color: BossColors.led,
                ),
              ),
            ),
        ],
      ),
    );
  }

  // ---- Effect list --------------------------------------------------------

  Widget _buildEffectList() {
    // Collect unique categories in catalog order.
    final seenCats = <String>{};
    final categories = <String>[];
    for (final e in kDspCatalog) {
      if (seenCats.add(e.category)) categories.add(e.category);
    }

    return SingleChildScrollView(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final cat in categories) ...[
            _buildCategoryHeader(cat),
            for (final effect in kDspCatalog.where((e) => e.category == cat))
              _buildEffectRow(effect),
          ],
          const SizedBox(height: 8),
        ],
      ),
    );
  }

  Widget _buildCategoryHeader(String category) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 2),
      child: Text(
        category.toUpperCase(),
        style: const TextStyle(
          fontSize: 9,
          fontWeight: FontWeight.w600,
          letterSpacing: 1.4,
          color: BossColors.textDim,
        ),
      ),
    );
  }

  Widget _buildEffectRow(DspEffect effect) {
    final isSelected = effect.algoId == _selectedAlgoId;
    // Show param sliders only when the effect is selected and has real params.
    final showParams = isSelected && effect.param0.name != 'N/A';

    return GestureDetector(
      onTap: () => _selectEffect(effect.algoId),
      behavior: HitTestBehavior.opaque,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 2),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 180),
          curve: Curves.easeInOut,
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          decoration: BoxDecoration(
            color: isSelected ? BossColors.led.withOpacity(0.07) : Colors.transparent,
            borderRadius: BorderRadius.circular(10),
            border: Border.all(
              color: isSelected ? BossColors.led.withOpacity(0.35) : Colors.transparent,
              width: 1,
            ),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              // ── Effect identity row ─────────────────────────────────────
              Row(
                crossAxisAlignment: CrossAxisAlignment.center,
                children: [
                  // Icon badge
                  Container(
                    width: 30,
                    height: 30,
                    decoration: BoxDecoration(
                      color: BossColors.recess,
                      borderRadius: BorderRadius.circular(7),
                      border: Border.all(
                        color: isSelected
                            ? BossColors.led.withOpacity(0.5)
                            : BossColors.outline,
                        width: 1,
                      ),
                    ),
                    alignment: Alignment.center,
                    child: Text(
                      effect.icon,
                      style: TextStyle(
                        fontSize: 11,
                        color: isSelected ? BossColors.led : BossColors.textSecondary,
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  // Name + description
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          effect.name,
                          style: TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                            letterSpacing: 0.5,
                            color: isSelected
                                ? BossColors.textPrimary
                                : BossColors.textSecondary,
                          ),
                        ),
                        const SizedBox(height: 1),
                        Text(
                          effect.description,
                          style: const TextStyle(
                            fontSize: 10,
                            color: BossColors.textDim,
                            height: 1.3,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  // Selected LED indicator
                  BossLed(isOn: isSelected, size: 8),
                ],
              ),
              // ── Param sliders (expanded only for the selected effect) ───
              if (showParams)
                Padding(
                  padding: const EdgeInsets.only(top: 12),
                  child: Column(
                    children: [
                      BossFader(
                        label: effect.param0.name,
                        value: _param0[effect.algoId]!,
                        min: effect.param0.min,
                        max: effect.param0.max,
                        unit: effect.param0.unit,
                        onChanged: (v) {
                          setState(() => _param0[effect.algoId] = v);
                          final p0Norm = (v - effect.param0.min) /
                              (effect.param0.max - effect.param0.min);
                          final p1Norm =
                              (_param1[effect.algoId]! - effect.param1.min) /
                                  (effect.param1.max - effect.param1.min);
                          ref.read(ampProvider.notifier).setSlotParam(
                                widget.slotIndex,
                                p0Norm.clamp(0.0, 1.0),
                                p1Norm.clamp(0.0, 1.0),
                              );
                        },
                      ),
                      const SizedBox(height: 8),
                      BossFader(
                        label: effect.param1.name,
                        value: _param1[effect.algoId]!,
                        min: effect.param1.min,
                        max: effect.param1.max,
                        unit: effect.param1.unit,
                        onChanged: (v) {
                          setState(() => _param1[effect.algoId] = v);
                          final p0Norm =
                              (_param0[effect.algoId]! - effect.param0.min) /
                                  (effect.param0.max - effect.param0.min);
                          final p1Norm = (v - effect.param1.min) /
                              (effect.param1.max - effect.param1.min);
                          ref.read(ampProvider.notifier).setSlotParam(
                                widget.slotIndex,
                                p0Norm.clamp(0.0, 1.0),
                                p1Norm.clamp(0.0, 1.0),
                              );
                        },
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }

  // ---- Footer -------------------------------------------------------------

  Widget _buildFooter() {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 10, 16, 16),
      child: Row(
        children: [
          // Restore Stock (secondary action — left side)
          TextButton(
            onPressed: _restoreStock,
            style: TextButton.styleFrom(
              padding:
                  const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              foregroundColor: BossColors.textDim,
            ),
            child: const Text(
              'RESTORE STOCK',
              style: TextStyle(
                fontSize: 9,
                fontWeight: FontWeight.w600,
                letterSpacing: 1.4,
                color: BossColors.textDim,
              ),
            ),
          ),
          const Spacer(),
          // Assign (primary action — teal, right side)
          TextButton(
            onPressed: _assign,
            style: TextButton.styleFrom(
              backgroundColor: BossColors.led,
              padding:
                  const EdgeInsets.symmetric(horizontal: 24, vertical: 10),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(10),
              ),
            ),
            child: const Text(
              'ASSIGN',
              style: TextStyle(
                fontSize: 11,
                fontWeight: FontWeight.w700,
                letterSpacing: 1.6,
                color: BossColors.recess,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
