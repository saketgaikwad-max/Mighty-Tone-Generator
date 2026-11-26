/// PATCHES segment — absorbs PatchesScreen into the Library tab.
///
/// Reuses the patchesProvider and Preset model. Visual structure matches
/// the existing PatchesScreen but adds QR icon and simplified filter chips.
///
/// Full patches logic (slot selection, QR, preset detail) is a later sprint.
/// This just needs to compile and show the right visual structure.
library;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/preset.dart';
import '../../core/state/patches_state.dart';
import '../../core/theme/boss_theme.dart';

// ─────────────────────────────────────────────────────────────────────────────
//  Patches filter
// ─────────────────────────────────────────────────────────────────────────────

enum _PatchFilter { onAmp, onPhone, all }

// ─────────────────────────────────────────────────────────────────────────────
//  Patches segment widget
// ─────────────────────────────────────────────────────────────────────────────

class PatchesSegment extends ConsumerStatefulWidget {
  const PatchesSegment({super.key});

  @override
  ConsumerState<PatchesSegment> createState() =>
      _PatchesSegmentState();
}

class _PatchesSegmentState extends ConsumerState<PatchesSegment> {
  _PatchFilter _filter = _PatchFilter.onAmp;

  @override
  Widget build(BuildContext context) {
    final patches = ref.watch(patchesProvider);
    final rows = _buildRows(patches);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // ── Filter bar ──
        Padding(
          padding: const EdgeInsets.fromLTRB(12, 8, 12, 8),
          child: _FilterBar(
            current: _filter,
            onChanged: (f) => setState(() => _filter = f),
          ),
        ),

        // ── Patch list ──
        // Note: BossModule wraps Column(mainAxisSize:min) internally,
        // which can't contain an unbounded ListView — use a plain ListView
        // here and rely on the app scaffold background color.
        Expanded(
          child: ListView.builder(
            padding:
                const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            itemCount: rows.length,
            itemBuilder: (_, i) => _PatchRowWidget(
              entry: rows[i],
              onTap: () => _onPatchTap(rows[i]),
              onQrTap: () => _showQrSoon(context),
            ),
          ),
        ),
      ],
    );
  }

  // ── Build row data ────────────────────────────────────────────────────────

  List<_PatchEntry> _buildRows(PatchesState patches) {
    return switch (_filter) {
      _PatchFilter.onAmp => List.generate(
          patches.devicePresets.length,
          (i) => _PatchEntry(
            slotNumber: i + 1,
            preset: patches.devicePresets[i],
            bankColor:
                BossColors.bank[i % BossColors.bank.length],
            source: _PatchSource.amp,
          ),
        ),
      _PatchFilter.onPhone => patches.phonePresets
          .asMap()
          .entries
          .map(
            (e) => _PatchEntry(
              slotNumber: e.key + 1,
              preset: e.value,
              bankColor: BossColors
                  .bank[e.value.bankColor.index % BossColors.bank.length],
              source: _PatchSource.phone,
            ),
          )
          .toList(),
      _PatchFilter.all => [
          ...List.generate(
            patches.devicePresets.length,
            (i) => _PatchEntry(
              slotNumber: i + 1,
              preset: patches.devicePresets[i],
              bankColor:
                  BossColors.bank[i % BossColors.bank.length],
              source: _PatchSource.amp,
            ),
          ),
          ...patches.phonePresets.asMap().entries.map(
                (e) => _PatchEntry(
                  slotNumber: e.key + 1,
                  preset: e.value,
                  bankColor: BossColors.bank[
                      e.value.bankColor.index % BossColors.bank.length],
                  source: _PatchSource.phone,
                ),
              ),
        ],
    };
  }

  // ── Actions ───────────────────────────────────────────────────────────────

  void _onPatchTap(_PatchEntry entry) {
    if (entry.preset == null) return;
    // TODO: load patch to amp / show detail sheet
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text('Load "${entry.preset!.name}" — TODO'),
        backgroundColor: BossColors.surfaceDark,
        duration: const Duration(seconds: 1),
      ),
    );
  }

  void _showQrSoon(BuildContext context) {
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Text('QR COMING SOON'),
        backgroundColor: BossColors.surfaceDark,
        duration: Duration(seconds: 2),
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Row data
// ─────────────────────────────────────────────────────────────────────────────

enum _PatchSource { amp, phone }

class _PatchEntry {
  const _PatchEntry({
    required this.slotNumber,
    this.preset,
    required this.bankColor,
    required this.source,
  });
  final int slotNumber;
  final Preset? preset;
  final Color bankColor;
  final _PatchSource source;
}

// ─────────────────────────────────────────────────────────────────────────────
//  Patch row widget
// ─────────────────────────────────────────────────────────────────────────────

class _PatchRowWidget extends StatelessWidget {
  const _PatchRowWidget({
    required this.entry,
    required this.onTap,
    required this.onQrTap,
  });
  final _PatchEntry entry;
  final VoidCallback onTap;
  final VoidCallback onQrTap;

  String get _stateLabel => switch (entry.source) {
        _PatchSource.amp => 'ON AMP',
        _PatchSource.phone => 'SAVED',
      };

  Color get _stateColor => switch (entry.source) {
        _PatchSource.amp => BossColors.led,
        _PatchSource.phone => BossColors.glowBlue,
      };

  @override
  Widget build(BuildContext context) {
    final preset = entry.preset;
    final isEmpty = preset == null;

    return GestureDetector(
      onTap: isEmpty ? null : onTap,
      behavior: HitTestBehavior.opaque,
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 10),
        decoration: const BoxDecoration(
          border: Border(
              bottom:
                  BorderSide(color: Color(0x50727A80), width: 1)),
        ),
        child: Row(
          children: [
            // ── Slot number ──
            SizedBox(
              width: 24,
              child: Text(
                '${entry.slotNumber}',
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontFamily: 'ShareTechMono',
                  fontSize: 22,
                  color:
                      isEmpty ? BossColors.textDim : BossColors.segLit,
                ),
              ),
            ),
            const SizedBox(width: 10),
            // ── Color swatch ──
            Container(
              width: 20,
              height: 28,
              decoration: BoxDecoration(
                color: isEmpty
                    ? BossColors.recess
                    : entry.bankColor,
                borderRadius: BorderRadius.circular(5),
                boxShadow: isEmpty
                    ? null
                    : [
                        BoxShadow(
                          color: entry.bankColor.withOpacity(0.4),
                          blurRadius: 8,
                        ),
                      ],
              ),
            ),
            const SizedBox(width: 10),
            // ── Name + state indicator ──
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    preset?.name ?? 'Empty',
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
                    const SizedBox(height: 2),
                    Text(
                      _stateLabel,
                      style: TextStyle(
                        fontSize: 8,
                        letterSpacing: 0.8,
                        fontWeight: FontWeight.w600,
                        color: _stateColor,
                      ),
                    ),
                  ],
                ],
              ),
            ),
            // ── QR icon ──
            if (!isEmpty)
              GestureDetector(
                onTap: onQrTap,
                child: const Padding(
                  padding: EdgeInsets.all(6),
                  child: Icon(Icons.qr_code,
                      size: 18, color: BossColors.textDim),
                ),
              )
            else
              const SizedBox(width: 32),
          ],
        ),
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Filter bar
// ─────────────────────────────────────────────────────────────────────────────

class _FilterBar extends StatelessWidget {
  const _FilterBar({required this.current, required this.onChanged});
  final _PatchFilter current;
  final ValueChanged<_PatchFilter> onChanged;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        _Chip(
          label: 'ON AMP',
          isActive: current == _PatchFilter.onAmp,
          onTap: () => onChanged(_PatchFilter.onAmp),
        ),
        const SizedBox(width: 6),
        _Chip(
          label: 'ON PHONE',
          isActive: current == _PatchFilter.onPhone,
          onTap: () => onChanged(_PatchFilter.onPhone),
        ),
        const SizedBox(width: 6),
        _Chip(
          label: 'ALL',
          isActive: current == _PatchFilter.all,
          onTap: () => onChanged(_PatchFilter.all),
        ),
      ],
    );
  }
}

class _Chip extends StatelessWidget {
  const _Chip(
      {required this.label,
      required this.isActive,
      required this.onTap});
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
