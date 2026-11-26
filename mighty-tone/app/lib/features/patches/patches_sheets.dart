/// Bottom sheets used by [PatchesScreen]: preset detail and slot picker.
library;

import 'package:flutter/material.dart';

import '../../core/models/preset.dart';
import '../../core/theme/boss_theme.dart';

// ─────────────────────────────────────────────────────────────────────────────
//  Preset detail sheet
// ─────────────────────────────────────────────────────────────────────────────

class PresetDetailSheet extends StatelessWidget {
  const PresetDetailSheet({super.key, required this.preset});
  final Preset preset;

  @override
  Widget build(BuildContext context) {
    final parts = <String>[];
    if (preset.namModelName != null) {
      parts.add('NAM: ${preset.namModelName}');
    }
    for (final slot in preset.chain.slots) {
      if (slot.isNotEmpty && slot.loadedCapture != null) {
        parts.add(
          '${slot.slotType.name.toUpperCase()}: ${slot.loadedCapture!.name}',
        );
      }
    }

    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            preset.name,
            style: const TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w600,
              color: BossColors.textPrimary,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            'BPM ${preset.bpm}  •  VOL ${preset.masterVolume}',
            style: const TextStyle(
              fontFamily: 'ShareTechMono',
              fontSize: 10,
              color: BossColors.textSecondary,
            ),
          ),
          const SizedBox(height: 14),
          ...parts.map(
            (p) => Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: Text(
                p,
                style: const TextStyle(
                  fontSize: 11,
                  color: BossColors.textSecondary,
                ),
              ),
            ),
          ),
          if (parts.isEmpty)
            const Text(
              'Empty chain',
              style: TextStyle(color: BossColors.textDim),
            ),
        ],
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Slot picker sheet
// ─────────────────────────────────────────────────────────────────────────────

class SlotPickerSheet extends StatelessWidget {
  const SlotPickerSheet({
    super.key,
    required this.preset,
    required this.onSlotSelected,
  });

  final Preset preset;
  final ValueChanged<int> onSlotSelected;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(20),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            'Send "${preset.name}" to slot:',
            style: const TextStyle(
              fontSize: 14,
              fontWeight: FontWeight.w600,
              color: BossColors.textPrimary,
            ),
          ),
          const SizedBox(height: 16),
          Wrap(
            spacing: 10,
            runSpacing: 10,
            children: List.generate(7, (i) {
              final bankColor =
                  BossColors.bank[i % BossColors.bank.length];
              return GestureDetector(
                onTap: () => onSlotSelected(i),
                child: Container(
                  width: 48,
                  height: 48,
                  decoration: BoxDecoration(
                    color: bankColor.withOpacity(0.2),
                    border: Border.all(
                      color: bankColor.withOpacity(0.7),
                      width: 1.5,
                    ),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Center(
                    child: Text(
                      '${i + 1}',
                      style: TextStyle(
                        fontFamily: 'ShareTechMono',
                        fontSize: 20,
                        color: bankColor,
                      ),
                    ),
                  ),
                ),
              );
            }),
          ),
        ],
      ),
    );
  }
}
