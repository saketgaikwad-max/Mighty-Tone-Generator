import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/preset.dart';
import '../../core/state/amp_state.dart';
import '../../core/state/patches_state.dart';
import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_module.dart';
import '../../widgets/boss_switcher.dart';
import 'patches_sheets.dart';

class PatchesScreen extends ConsumerStatefulWidget {
  const PatchesScreen({super.key});

  @override
  ConsumerState<PatchesScreen> createState() => _PatchesScreenState();
}

class _PatchesScreenState extends ConsumerState<PatchesScreen> {
  int _tabIndex = 0; // 0 = Amp (7 slots), 1 = Phone (Hive)

  @override
  Widget build(BuildContext context) {
    final patches = ref.watch(patchesProvider);

    return SingleChildScrollView(
      padding: const EdgeInsets.symmetric(horizontal: 12),
      child: Column(
        children: [
          const SizedBox(height: 12),
          BossModule(
            title: 'Patch Library',
            kicker: '7 SLOTS\nBANK A',
            child: BossSwitcher(
              options: const ['Amp', 'Phone'],
              selectedIndex: _tabIndex,
              onChanged: (i) => setState(() => _tabIndex = i),
              isBoxStyle: true,
            ),
          ),
          const SizedBox(height: 12),
          BossModule(
            child: _tabIndex == 0
                ? _buildAmpTab(patches)
                : _buildPhoneTab(patches),
          ),
          const SizedBox(height: 12),
        ],
      ),
    );
  }

  // ── Amp tab: 7 device slots ───────────────────────────────────────────────

  Widget _buildAmpTab(PatchesState patches) {
    if (patches.isLoading) return _loading();
    return Column(
      children: List.generate(7, (i) {
        final preset = i < patches.devicePresets.length
            ? patches.devicePresets[i]
            : null;
        return _PatchRow(
          slotNumber: i + 1,
          bankColor: BossColors.bank[i % BossColors.bank.length],
          name: preset?.name ?? 'Empty',
          detail: preset != null ? _chainSummary(preset) : '—',
          isEmpty: preset == null,
          trailing: preset != null
              ? _ActionChip(
                  'LOAD',
                  () => _loadToAmpState(preset),
                  BossColors.led,
                )
              : null,
          onTap: preset != null
              ? () => _showPresetDetail(context, preset)
              : null,
        );
      }),
    );
  }

  // ── Phone tab: Hive-persisted presets ─────────────────────────────────────

  Widget _buildPhoneTab(PatchesState patches) {
    if (patches.isLoading) return _loading();
    if (patches.phonePresets.isEmpty) {
      return const Padding(
        padding: EdgeInsets.symmetric(vertical: 32),
        child: Text(
          'NO SAVED PATCHES\nSave from the Amp tab to build your library.',
          textAlign: TextAlign.center,
          style: TextStyle(
            fontSize: 9,
            letterSpacing: 1.2,
            color: BossColors.textDim,
            height: 1.6,
          ),
        ),
      );
    }
    return Column(
      children: patches.phonePresets.asMap().entries.map((e) {
        final preset = e.value;
        return _PatchRow(
          slotNumber: e.key + 1,
          bankColor: BossColors.bank[
              preset.bankColor.index % BossColors.bank.length],
          name: preset.name,
          detail: _chainSummary(preset),
          isEmpty: false,
          trailing: _ActionChip(
            'SEND TO AMP',
            () => _showSlotPicker(context, preset),
            BossColors.led,
          ),
          onTap: () => _showPresetDetail(context, preset),
          onLongPress: () => _confirmDelete(context, preset),
        );
      }).toList(),
    );
  }

  // ── Helpers ───────────────────────────────────────────────────────────────

  Widget _loading() => const Padding(
        padding: EdgeInsets.symmetric(vertical: 24),
        child: Center(
          child: CircularProgressIndicator(
            valueColor: AlwaysStoppedAnimation(BossColors.led),
            strokeWidth: 2,
          ),
        ),
      );

  String _chainSummary(Preset preset) {
    final parts = <String>[];
    if (preset.namModelName != null) parts.add(preset.namModelName!);
    for (final slot in preset.chain.slots) {
      if (slot.isNotEmpty && slot.loadedCapture != null) {
        final n = slot.loadedCapture!.name;
        if (!parts.contains(n)) parts.add(n);
      }
      if (parts.length >= 3) break;
    }
    return parts.isEmpty ? 'Empty chain' : parts.join(' · ');
  }

  void _loadToAmpState(Preset preset) {
    ref.read(ampProvider.notifier).loadPreset(preset);
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content: Text('Loaded: ${preset.name}'),
      backgroundColor: BossColors.surfaceDark,
      duration: const Duration(seconds: 1),
    ));
  }

  void _showPresetDetail(BuildContext context, Preset preset) {
    showModalBottomSheet(
      context: context,
      backgroundColor: BossColors.surfaceDark,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (_) => PresetDetailSheet(preset: preset),
    );
  }

  void _showSlotPicker(BuildContext context, Preset preset) {
    showModalBottomSheet(
      context: context,
      backgroundColor: BossColors.surfaceDark,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) => SlotPickerSheet(
        preset: preset,
        onSlotSelected: (slot) {
          Navigator.pop(ctx);
          ref.read(patchesProvider.notifier).sendToAmp(preset, slot);
          ScaffoldMessenger.of(context).showSnackBar(SnackBar(
            content: Text('Sent "${preset.name}" to slot ${slot + 1}'),
            backgroundColor: BossColors.surfaceDark,
            duration: const Duration(seconds: 1),
          ));
        },
      ),
    );
  }

  void _confirmDelete(BuildContext context, Preset preset) {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: BossColors.surfaceDark,
        title: Text('Delete "${preset.name}"?',
            style: const TextStyle(color: BossColors.textPrimary)),
        content: const Text(
          'This will remove it from phone storage.',
          style: TextStyle(color: BossColors.textSecondary),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel',
                style: TextStyle(color: BossColors.textSecondary)),
          ),
          TextButton(
            onPressed: () {
              Navigator.pop(ctx);
              ref.read(patchesProvider.notifier).deleteFromPhone(preset.name);
            },
            child: const Text('Delete',
                style: TextStyle(color: BossColors.ledRed)),
          ),
        ],
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Patch row widget
// ─────────────────────────────────────────────────────────────────────────────

class _PatchRow extends StatelessWidget {
  const _PatchRow({
    required this.slotNumber,
    required this.bankColor,
    required this.name,
    required this.detail,
    required this.isEmpty,
    this.trailing,
    this.onTap,
    this.onLongPress,
  });

  final int slotNumber;
  final Color bankColor;
  final String name;
  final String detail;
  final bool isEmpty;
  final Widget? trailing;
  final VoidCallback? onTap;
  final VoidCallback? onLongPress;

  @override
  Widget build(BuildContext context) {
    final row = Container(
      padding: const EdgeInsets.symmetric(vertical: 10),
      decoration: const BoxDecoration(
        border: Border(
          bottom: BorderSide(color: Color(0x50727A80), width: 1),
        ),
      ),
      child: Row(
        children: [
          SizedBox(
            width: 24,
            child: Text(
              '$slotNumber',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontFamily: 'ShareTechMono',
                fontSize: 22,
                color: isEmpty ? BossColors.textDim : BossColors.segLit,
              ),
            ),
          ),
          const SizedBox(width: 10),
          Container(
            width: 20,
            height: 28,
            decoration: BoxDecoration(
              color: isEmpty ? BossColors.recess : bankColor,
              borderRadius: BorderRadius.circular(5),
              boxShadow: isEmpty
                  ? null
                  : [
                      BoxShadow(
                        color: bankColor.withOpacity(0.4),
                        blurRadius: 8,
                      ),
                    ],
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  name,
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w500,
                    letterSpacing: 0.3,
                    color: isEmpty
                        ? BossColors.textDim
                        : BossColors.textPrimary,
                  ),
                  overflow: TextOverflow.ellipsis,
                ),
                if (!isEmpty) ...[
                  const SizedBox(height: 3),
                  Text(
                    detail,
                    style: const TextStyle(
                      fontSize: 8,
                      letterSpacing: 0.6,
                      color: BossColors.textSecondary,
                    ),
                    overflow: TextOverflow.ellipsis,
                  ),
                ],
              ],
            ),
          ),
          if (trailing != null) ...[
            const SizedBox(width: 8),
            trailing!,
          ] else
            const Text(
              '›',
              style: TextStyle(fontSize: 16, color: BossColors.textDim),
            ),
        ],
      ),
    );

    if (onTap != null || onLongPress != null) {
      return GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: onTap,
        onLongPress: onLongPress,
        child: row,
      );
    }
    return row;
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Small action chip
// ─────────────────────────────────────────────────────────────────────────────

class _ActionChip extends StatelessWidget {
  const _ActionChip(this.label, this.onTap, this.color);
  final String label;
  final VoidCallback onTap;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 5),
        decoration: BoxDecoration(
          border: Border.all(color: color.withOpacity(0.6), width: 1),
          borderRadius: BorderRadius.circular(10),
        ),
        child: Text(
          label,
          style: TextStyle(
            fontSize: 7.5,
            letterSpacing: 0.8,
            fontWeight: FontWeight.w600,
            color: color,
          ),
        ),
      ),
    );
  }
}
