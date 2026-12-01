import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/preset.dart';
import '../../core/state/amp_state.dart';
import '../../core/state/connection_state.dart' as conn_state;
import '../../core/state/meter_state.dart';
import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_action_button.dart';
import '../../widgets/boss_fader.dart';
import '../../widgets/boss_led.dart';
import '../../widgets/boss_module.dart';
import '../../widgets/boss_vertical_meter.dart';
import '../../widgets/patch_state_pill.dart';
import '../../widgets/text_entry_dialog.dart';
import 'chain_strip.dart';
import 'connection_pill.dart';
import 'connection_progress_overlay.dart';
import 'effect_editor.dart';

class AmpScreen extends ConsumerWidget {
  const AmpScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final isConnecting =
        ref.watch(conn_state.connectionProvider).status ==
            conn_state.ConnectionStatus.connecting;

    return Stack(
      children: [
        // ── Main content column ────────────────────────────────────────────
        Column(
          children: [
            // App bar
            const _AmpAppBar(),
            // Connection status pill (non-intrusive, below title bar)
            const ConnectionPill(),
            // Scrollable content
            Expanded(
              child: ListView(
                padding: const EdgeInsets.fromLTRB(12, 0, 12, 16),
                children: const [
                  _TopPanelModule(),
                  SizedBox(height: 12),
                  _SignalChainModule(),
                  SizedBox(height: 12),
                  EffectEditor(),
                ],
              ),
            ),
          ],
        ),
        // ── Connection progress overlay (full-screen, shown while connecting) ─
        if (isConnecting) const ConnectionProgressOverlay(),
      ],
    );
  }
}

// =============================================================================
// 1. APP BAR
// =============================================================================

class _AmpAppBar extends ConsumerWidget {
  const _AmpAppBar();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final conn = ref.watch(conn_state.connectionProvider);
    final isConnected = conn.status.isConnected;
    final battery = conn.batteryLevel;

    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 8, 20, 10),
      child: Row(
        children: [
          // Left: wordmark
          Expanded(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.baseline,
              textBaseline: TextBaseline.alphabetic,
              children: [
                const Flexible(
                  child: Text(
                    'SPACE TONES',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontSize: 19,
                      fontWeight: FontWeight.w600,
                      letterSpacing: 2.4,
                      color: BossColors.textPrimary,
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                Flexible(
                  child: Text(
                    'NAM amp\ncontroller',
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontSize: 7,
                      letterSpacing: 1.6,
                      height: 1.25,
                      color: BossColors.textPrimary.withValues(alpha: 0.9),
                    ),
                  ),
                ),
              ],
            ),
          ),
          // Right: BLE indicator + battery
          Row(
            children: [
              _BleIndicator(isConnected: isConnected),
              const SizedBox(width: 10),
              Text(
                battery != null ? '$battery%' : '--',
                style: const TextStyle(
                  fontFamily: 'ShareTechMono',
                  fontSize: 12,
                  color: BossColors.textPrimary,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// BLE connection indicator — teal ring + bluetooth icon.
class _BleIndicator extends StatelessWidget {
  const _BleIndicator({required this.isConnected});
  final bool isConnected;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 28,
      height: 28,
      decoration: isConnected
          ? BoxDecoration(
              shape: BoxShape.circle,
              border: Border.all(
                color: BossColors.led.withValues(alpha: 0.75),
                width: 1.5,
              ),
              boxShadow: [
                BoxShadow(
                  color: BossColors.led.withValues(alpha: 0.55),
                  blurRadius: 10,
                ),
                BoxShadow(
                  color: BossColors.led.withValues(alpha: 0.25),
                  blurRadius: 20,
                ),
              ],
            )
          : null,
      child: Icon(
        Icons.bluetooth,
        size: 16,
        color: isConnected
            ? BossColors.textPrimary
            : BossColors.textPrimary.withValues(alpha: 0.3),
      ),
    );
  }
}

// =============================================================================
// 2. TOP PANEL MODULE — collapsible big panel. Collapsed: OUT/CPU LED meters
//    around the preset header + compact PATCH VOL. Expanded: patch state,
//    PATCH VOL, action buttons, 7 bank tiles, MATCH LEVELS, OUT/CPU bars.
// =============================================================================

/// Preset names shown on the 7 slot tiles (static display for MVP).
const _presetNames = [
  'Twin Reverb 73',
  'Dumble SSS',
  'Dumble ODS',
  'Marshall JTM45',
  'Hotone OMNI AC',
  'HB CLP5 Parlor',
  'Vox AC30',
];

/// Bank tile caption: at most 6 characters, then '…'.
String bankTileShortName(String name) =>
    name.length <= 6 ? name : '${name.substring(0, 6).trimRight()}…';

class _TopPanelModule extends ConsumerStatefulWidget {
  const _TopPanelModule();

  @override
  ConsumerState<_TopPanelModule> createState() => _TopPanelModuleState();
}

class _TopPanelModuleState extends ConsumerState<_TopPanelModule> {
  /// Whether the full panel is expanded (default: true).
  bool _isExpanded = true;

  void _toggleExpanded() => setState(() => _isExpanded = !_isExpanded);

  void _stub(String msg) => ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(content: Text(msg), duration: const Duration(seconds: 2)),
    );

  /// Switch bank slot, confirming first when there are unsaved edits.
  Future<void> _switchBankSlot(int slot) async {
    final amp = ref.read(ampProvider);
    if (slot == amp.activeBankSlot) return;
    if (amp.unsaved) {
      final discard = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          backgroundColor: BossColors.surfaceDark,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(16),
            side: const BorderSide(color: BossColors.outline),
          ),
          content: const Text(
            'Unsaved changes will be lost. Continue?',
            style: TextStyle(fontSize: 13, color: BossColors.textPrimary),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: const Text(
                'Cancel',
                style: TextStyle(color: BossColors.textSecondary),
              ),
            ),
            TextButton(
              onPressed: () => Navigator.pop(ctx, true),
              child: const Text(
                'Discard',
                style: TextStyle(color: BossColors.meterRed),
              ),
            ),
          ],
        ),
      );
      if (discard != true || !mounted) return;
    }
    ref.read(ampProvider.notifier).selectBankSlot(slot);
  }

  Future<void> _renamePreset(String current) async {
    final name = await showTextEntryDialog(
      context,
      title: 'Rename preset',
      initialValue: current,
      confirmLabel: 'Rename',
      maxLength: 16,
      // Device name field is 16 chars of 7-bit printable ASCII.
      inputFormatters: [FilteringTextInputFormatter.allow(RegExp(r'[ -~]'))],
    );
    if (name == null || !mounted) return;
    ref.read(ampProvider.notifier).renamePreset(name);
  }

  @override
  Widget build(BuildContext context) {
    final ampState = ref.watch(ampProvider);
    final meters = ref.watch(meterLevelsProvider);
    final isConnected = ref.watch(conn_state.isConnectedProvider);

    return BossModule(
      padding: EdgeInsets.zero,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const _FaderCapStrip(),
          AnimatedSize(
            duration: const Duration(milliseconds: 200),
            curve: Curves.easeInOut,
            alignment: Alignment.topCenter,
            child: _isExpanded
                ? _buildExpanded(ampState, meters)
                : _buildCollapsed(ampState, meters, isConnected),
          ),
        ],
      ),
    );
  }

  // ── Header: ‹ tile name+tuner › chevron ──────────────────────────────────

  Widget _buildHeader(AmpState ampState, {required bool compact}) {
    final preset = ampState.currentPreset;
    final activeBankSlot = ampState.activeBankSlot;
    final slotColor = BossColors.bank[activeBankSlot % BossColors.bank.length];
    final tileSize = compact ? 26.0 : 32.0;

    return Row(
      children: [
        _HeaderArrow(
          icon: Icons.chevron_left,
          onTap: () => _switchBankSlot((activeBankSlot - 1 + 7) % 7),
        ),
        const SizedBox(width: 4),
        Container(
          width: tileSize,
          height: tileSize,
          decoration: BoxDecoration(
            color: slotColor,
            borderRadius: BorderRadius.circular(8),
            boxShadow: [
              BoxShadow(
                color: slotColor.withValues(alpha: 0.5),
                blurRadius: 10,
                spreadRadius: 1,
              ),
            ],
          ),
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                children: [
                  Flexible(
                    child: GestureDetector(
                      key: const ValueKey('preset-name'),
                      onTap: () => _renamePreset(preset.name),
                      behavior: HitTestBehavior.opaque,
                      child: Text(
                        preset.name,
                        style: const TextStyle(
                          fontSize: 14,
                          fontWeight: FontWeight.w500,
                          letterSpacing: 0.5,
                          color: BossColors.textPrimary,
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                  ),
                  GestureDetector(
                    key: const ValueKey('tuner-button'),
                    onTap: () => _stub('Tuner — coming soon'),
                    behavior: HitTestBehavior.opaque,
                    child: const Padding(
                      padding: EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                      child: Icon(
                        Icons.tune,
                        size: 15,
                        color: BossColors.textSecondary,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 2),
              Text(
                'BANK A · SLOT ${activeBankSlot + 1}'
                '${ampState.isDirty ? ' · EDITED' : ''}',
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  fontSize: 8,
                  fontWeight: FontWeight.w600,
                  letterSpacing: 1.4,
                  color: BossColors.textDim,
                ),
              ),
            ],
          ),
        ),
        _HeaderArrow(
          icon: Icons.chevron_right,
          onTap: () => _switchBankSlot((activeBankSlot + 1) % 7),
        ),
        GestureDetector(
          key: const ValueKey('top-panel-chevron'),
          onTap: _toggleExpanded,
          behavior: HitTestBehavior.opaque,
          child: Padding(
            padding: const EdgeInsets.all(4),
            child: Container(
              width: 22,
              height: 22,
              decoration: const BoxDecoration(
                color: BossColors.translucentButton,
                shape: BoxShape.circle,
              ),
              alignment: Alignment.center,
              child: Icon(
                _isExpanded
                    ? Icons.keyboard_arrow_up
                    : Icons.keyboard_arrow_down,
                size: 18,
                color: Colors.white,
              ),
            ),
          ),
        ),
      ],
    );
  }

  // ── Collapsed: [OUT] header + compact vol [CPU] ──────────────────────────

  Widget _buildCollapsed(
    AmpState ampState,
    MeterLevels meters,
    bool isConnected,
  ) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(10, 4, 10, 10),
      child: Row(
        children: [
          BossVerticalMeter(
            label: 'OUT',
            value: meters.output,
            connected: isConnected,
          ),
          const SizedBox(width: 8),
          Expanded(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                _buildHeader(ampState, compact: true),
                const SizedBox(height: 6),
                _buildVolFader(ampState.currentPreset, height: 40),
              ],
            ),
          ),
          const SizedBox(width: 8),
          BossVerticalMeter(
            label: 'CPU',
            value: meters.cpu,
            connected: isConnected,
          ),
        ],
      ),
    );
  }

  // ── Expanded body ─────────────────────────────────────────────────────────

  Widget _buildExpanded(AmpState ampState, MeterLevels meters) {
    const divider =
        Divider(color: BossColors.subtleBorder, thickness: 1, height: 1);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(10, 4, 10, 10),
          child: _buildHeader(ampState, compact: false),
        ),
        divider,
        // 1. Patch state pill
        Padding(
          padding: const EdgeInsets.fromLTRB(10, 10, 10, 0),
          child: Align(
            alignment: Alignment.centerLeft,
            child: PatchStatePill(state: ampState.patchState),
          ),
        ),
        // 2. PATCH VOL
        Padding(
          padding: const EdgeInsets.fromLTRB(10, 2, 10, 4),
          child: _buildVolFader(ampState.currentPreset, height: 60),
        ),
        divider,
        // 3. Action buttons
        Padding(
          padding: const EdgeInsets.all(10),
          child: _buildActionButtons(ampState),
        ),
        divider,
        // 4. Bank strip + MATCH LEVELS
        Padding(
          padding: const EdgeInsets.fromLTRB(10, 10, 10, 0),
          child: _buildSlotTiles(ampState.activeBankSlot, meters.bankPeaks),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(10, 8, 10, 10),
          child: Center(
            child: BossActionButton(
              label: 'MATCH LEVELS',
              icon: const Icon(Icons.equalizer, size: 13),
              onTap: () => _stub('Match Levels — coming soon'),
            ),
          ),
        ),
        divider,
        // 5. OUTPUT + CPU meters
        Padding(
          padding: const EdgeInsets.fromLTRB(10, 10, 10, 12),
          child: _buildMeters(meters),
        ),
      ],
    );
  }

  // ── Action buttons grid (2 rows × 4 cols) ─────────────────────────────────

  Widget _buildActionButtons(AmpState ampState) {
    final notifier = ref.read(ampProvider.notifier);
    Widget button(String label, IconData icon, VoidCallback? onTap) =>
        Expanded(
          child: BossActionButton(
            label: label,
            icon: Icon(icon, size: 13),
            onTap: onTap,
          ),
        );
    const gap = SizedBox(width: 6);

    return Column(
      children: [
        Row(
          children: [
            button('AMP', Icons.save_alt,
                () => _stub('Save to Amp — coming soon')),
            gap,
            button('PHONE', Icons.smartphone,
                () => _stub('Save to Phone — coming soon')),
            gap,
            button('SHARE QR', Icons.qr_code,
                () => _stub('Share QR — coming soon')),
            gap,
            button('LOAD QR', Icons.qr_code_scanner,
                () => _stub('Load QR — coming soon')),
          ],
        ),
        const SizedBox(height: 6),
        Row(
          children: [
            button('UNDO', Icons.undo,
                ampState.canUndo ? notifier.undo : null),
            gap,
            button('REDO', Icons.redo,
                ampState.canRedo ? notifier.redo : null),
            gap,
            button('MORE', Icons.more_horiz,
                () => _stub('More — coming soon')),
            gap,
            button('OPTIMIZE', Icons.auto_fix_high, notifier.optimizeChain),
          ],
        ),
      ],
    );
  }

  // ── 7 slot tiles ──────────────────────────────────────────────────────────

  Widget _buildSlotTiles(int activeBankSlot, List<double> peaks) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: List.generate(7, (i) {
        return Expanded(
          child: Padding(
            padding: EdgeInsets.only(left: i > 0 ? 4 : 0),
            child: _SlotTile(
              index: i,
              name: _presetNames[i],
              color: BossColors.bank[i % BossColors.bank.length],
              isActive: i == activeBankSlot,
              peak: i < peaks.length ? peaks[i] : 0,
              onTap: () => _switchBankSlot(i),
            ),
          ),
        );
      }),
    );
  }

  // ── PATCH VOL fader ───────────────────────────────────────────────────────

  Widget _buildVolFader(Preset preset, {required double height}) {
    return BossFader(
      label: 'PATCH VOL',
      value: preset.masterVolume.toDouble(),
      min: 0,
      max: 100,
      height: height,
      labelWidth: 72,
      onChanged: (v) =>
          ref.read(ampProvider.notifier).setMasterVolume(v.round()),
    );
  }

  // ── OUTPUT / CPU meters (mock until NP page 8 is wired) ───────────────────

  Widget _buildMeters(MeterLevels meters) {
    return Row(
      children: [
        Expanded(child: _buildMeterCard('OUTPUT', meters.output)),
        const SizedBox(width: 8),
        Expanded(child: _buildMeterCard('CPU', meters.cpu)),
      ],
    );
  }

  Widget _buildMeterCard(String label, double fill) {
    final clamped = fill.clamp(0.0, 1.0);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
      decoration: BoxDecoration(
        color: BossColors.recess,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: BossColors.subtleBorder),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                label,
                style: const TextStyle(
                  fontSize: 8,
                  fontWeight: FontWeight.w600,
                  letterSpacing: 1.4,
                  color: BossColors.textDim,
                ),
              ),
              Text(
                '${(clamped * 100).round()}%',
                style: const TextStyle(
                  fontFamily: 'ShareTechMono',
                  fontSize: 10,
                  color: BossColors.textPrimary,
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Stack(
            children: [
              Container(
                height: 8,
                decoration: BoxDecoration(
                  color: BossColors.track,
                  borderRadius: BorderRadius.circular(4),
                ),
              ),
              FractionallySizedBox(
                widthFactor: clamped,
                child: Container(
                  height: 8,
                  decoration: BoxDecoration(
                    color: BossColors.led,
                    borderRadius: BorderRadius.circular(4),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _HeaderArrow extends StatelessWidget {
  const _HeaderArrow({required this.icon, required this.onTap});

  final IconData icon;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      behavior: HitTestBehavior.opaque,
      child: Padding(
        padding: const EdgeInsets.all(4),
        child: Icon(icon, color: BossColors.textPrimary, size: 24),
      ),
    );
  }
}

// =============================================================================
// Decorative fader-cap strip across the top of the panel
// =============================================================================

class _FaderCapStrip extends StatelessWidget {
  const _FaderCapStrip();

  @override
  Widget build(BuildContext context) {
    return const Padding(
      padding: EdgeInsets.only(top: 8),
      child: SizedBox(
        height: 20,
        child: CustomPaint(painter: _FaderCapPainter()),
      ),
    );
  }
}

class _FaderCapPainter extends CustomPainter {
  const _FaderCapPainter();

  static const int _count = 5;
  static const double _capWidth = 8;
  static const double _capHeight = 20;

  @override
  void paint(Canvas canvas, Size size) {
    // Evenly spaced: equal gaps between caps and at both edges.
    final gap = (size.width - _count * _capWidth) / (_count + 1);
    for (var i = 0; i < _count; i++) {
      final left = gap + i * (_capWidth + gap);
      final rect = Rect.fromLTWH(left, 0, _capWidth, _capHeight);
      final rrect = RRect.fromRectAndRadius(rect, const Radius.circular(4));
      canvas.drawRRect(
        rrect.shift(const Offset(0, 1.5)),
        Paint()
          ..color = Colors.black.withValues(alpha: 0.45)
          ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 1.5),
      );
      canvas.drawRRect(
        rrect,
        Paint()
          ..shader = const LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [BossColors.faderCapTop, BossColors.faderCapBottom],
          ).createShader(rect),
      );
      canvas.drawLine(
        Offset(left + 2, 2),
        Offset(left + _capWidth - 2, 2),
        Paint()
          ..color = Colors.white.withValues(alpha: 0.35)
          ..strokeWidth = 1,
      );
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

// =============================================================================
// 3. SLOT TILE — 48×56 colour swatch, slot number, peak bar; caption below
// =============================================================================

class _SlotTile extends StatelessWidget {
  const _SlotTile({
    required this.index,
    required this.name,
    required this.color,
    required this.isActive,
    required this.peak,
    required this.onTap,
  });

  final int index;
  final String name;
  final Color color;
  final bool isActive;

  /// Last measured peak level, 0.0–1.0.
  final double peak;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      behavior: HitTestBehavior.opaque,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 48),
              child: Container(
                height: 56,
                clipBehavior: Clip.antiAlias,
                decoration: BoxDecoration(
                  color: isActive ? color : color.withValues(alpha: 0.75),
                  borderRadius: BorderRadius.circular(8),
                ),
                foregroundDecoration: isActive
                    ? BoxDecoration(
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(color: Colors.white, width: 2),
                      )
                    : null,
                child: Stack(
                  children: [
                    Positioned(
                      left: 5,
                      top: 4,
                      child: Text(
                        '${index + 1}',
                        style: TextStyle(
                          fontSize: 8,
                          fontWeight: FontWeight.w700,
                          color: Colors.white.withValues(alpha: 0.8),
                        ),
                      ),
                    ),
                    Positioned(
                      left: 0,
                      right: 0,
                      bottom: 0,
                      height: 3,
                      child: ColoredBox(
                        color: Colors.black.withValues(alpha: 0.35),
                        child: Align(
                          alignment: Alignment.centerLeft,
                          child: FractionallySizedBox(
                            key: ValueKey('bank-peak-$index'),
                            widthFactor: peak.clamp(0.0, 1.0),
                            heightFactor: 1,
                            child: const ColoredBox(color: BossColors.led),
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
          const SizedBox(height: 3),
          Text(
            bankTileShortName(name),
            maxLines: 1,
            overflow: TextOverflow.clip,
            softWrap: false,
            textAlign: TextAlign.center,
            style: const TextStyle(
              fontSize: 9,
              color: Colors.white,
              letterSpacing: 0.1,
            ),
          ),
        ],
      ),
    );
  }
}

// =============================================================================
// 4. SIGNAL CHAIN MODULE — zig-zag chain using the real ChainStrip widget
// =============================================================================

/// BossModule wrapper that places the zig-zag [ChainStrip] in a card with
/// a 'Signal Chain' header, OPTIMIZE and DRY buttons and CPU HIGH warning.
class _SignalChainModule extends ConsumerWidget {
  const _SignalChainModule();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final cpuHigh = ref.watch(meterLevelsProvider).isCpuHigh;
    final isDry = ref.watch(ampProvider.select((s) => s.isDryMode));
    return BossModule(
      title: 'Signal Chain',
      padding: const EdgeInsets.fromLTRB(10, 14, 10, 12),
      trailing: Row(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          if (cpuHigh) ...[
            const _CpuHighBadge(),
            const SizedBox(width: 6),
          ],
          BossActionButton(
            label: 'OPTIMIZE',
            icon: const Icon(Icons.auto_fix_high, size: 12),
            onTap: () => ref.read(ampProvider.notifier).optimizeChain(),
          ),
          const SizedBox(width: 6),
          BossActionButton(
            label: 'DRY',
            activeColor: isDry ? BossColors.ledRed : null,
            icon: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                BossLed(isOn: isDry, isRed: true, size: 6),
                const SizedBox(width: 3),
                const Icon(Icons.do_not_disturb_alt, size: 12),
              ],
            ),
            onTap: () => ref.read(ampProvider.notifier).toggleDryMode(),
          ),
        ],
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (isDry) const _DryBanner(),
          const ChainStrip(),
        ],
      ),
    );
  }
}

class _DryBanner extends StatelessWidget {
  const _DryBanner();

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 4),
      padding: const EdgeInsets.symmetric(vertical: 3),
      color: BossColors.ledRed.withValues(alpha: 0.18),
      alignment: Alignment.center,
      child: const Text(
        'DRY — CHAIN BYPASSED',
        style: TextStyle(
          fontSize: 8,
          letterSpacing: 1.4,
          fontWeight: FontWeight.w600,
          color: BossColors.ledRed,
        ),
      ),
    );
  }
}

class _CpuHighBadge extends StatelessWidget {
  const _CpuHighBadge();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
      decoration: BoxDecoration(
        color: BossColors.ledRed.withValues(alpha: 0.18),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: BossColors.ledRed),
      ),
      child: const Text(
        'CPU HIGH',
        style: TextStyle(
          fontSize: 8,
          fontWeight: FontWeight.w700,
          letterSpacing: 1.2,
          color: BossColors.ledRed,
        ),
      ),
    );
  }
}
