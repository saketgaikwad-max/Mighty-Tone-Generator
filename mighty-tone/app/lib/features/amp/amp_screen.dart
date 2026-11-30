import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/preset.dart';
import '../../core/state/amp_state.dart';
import '../../core/state/connection_state.dart' as conn_state;
import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_action_button.dart';
import '../../widgets/boss_fader.dart';
import '../../widgets/boss_module.dart';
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
                  _PatchHeaderModule(),
                  SizedBox(height: 12),
                  _HorizontalChainModule(),
                  SizedBox(height: 12),
                  EffectEditor(),
                ],
              ),
            ),
            // Fixed preset footswitch strip at the bottom
            const _PresetFootswitchStrip(),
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
                const Text(
                  'SPACE TONES',
                  style: TextStyle(
                    fontSize: 19,
                    fontWeight: FontWeight.w600,
                    letterSpacing: 2.4,
                    color: BossColors.textPrimary,
                  ),
                ),
                const SizedBox(width: 10),
                Text(
                  'NAM amp\ncontroller',
                  style: TextStyle(
                    fontSize: 7,
                    letterSpacing: 1.6,
                    height: 1.25,
                    color: BossColors.textPrimary.withOpacity(0.9),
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
                color: BossColors.led.withOpacity(0.75),
                width: 1.5,
              ),
              boxShadow: [
                BoxShadow(
                  color: BossColors.led.withOpacity(0.55),
                  blurRadius: 10,
                ),
                BoxShadow(
                  color: BossColors.led.withOpacity(0.25),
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
            : BossColors.textPrimary.withOpacity(0.3),
      ),
    );
  }
}

// =============================================================================
// 2. PATCH HEADER MODULE (collapsible)
// =============================================================================

/// Collapsible one-line patch header.
///
/// **Collapsed** (default): slot badge · patch name · STOCK/UNSAVED/SAVED ·
/// mini VOL slider · tuner icon button · expand chevron.
///
/// **Expanded**: adds tappable rename field · SAVE TO AMP · SAVE TO PHONE
/// action buttons · explanatory footer label.
/// Expand/collapse animates with AnimatedSize (~200 ms, easeInOut).
///
/// TODO (Sprint 2): wire SAVE TO AMP to BLE NS op2 save command.
/// TODO (Sprint 2): wire SAVE TO PHONE to Hive persistence.
/// TODO (Sprint 2): replace Slider with compact custom-painted fader.
class _PatchHeaderModule extends ConsumerStatefulWidget {
  const _PatchHeaderModule();

  @override
  ConsumerState<_PatchHeaderModule> createState() =>
      _PatchHeaderModuleState();
}

class _PatchHeaderModuleState extends ConsumerState<_PatchHeaderModule>
    with SingleTickerProviderStateMixin {
  bool _isExpanded = false;

  /// Drives both the chevron rotation (0→0.5 turns = 0°→180°) and the
  /// AnimatedSize reveal of the expanded body.
  late final AnimationController _chevronCtrl;
  late final Animation<double> _chevronTurns;

  @override
  void initState() {
    super.initState();
    _chevronCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 200),
    );
    _chevronTurns = Tween<double>(begin: 0.0, end: 0.5).animate(
      CurvedAnimation(parent: _chevronCtrl, curve: Curves.easeInOut),
    );
  }

  @override
  void dispose() {
    _chevronCtrl.dispose();
    super.dispose();
  }

  void _toggleExpanded() {
    setState(() => _isExpanded = !_isExpanded);
    _isExpanded ? _chevronCtrl.forward() : _chevronCtrl.reverse();
  }

  @override
  Widget build(BuildContext context) {
    final ampState = ref.watch(ampProvider);
    final preset = ampState.currentPreset;
    final notifier = ref.read(ampProvider.notifier);

    // ── Patch save-state label & colour ──────────────────────────────────
    final String patchStateLabel;
    final Color patchStateColor;
    if (ampState.isDirty) {
      patchStateLabel = 'UNSAVED';
      patchStateColor = BossColors.bankOrange;
    } else if (preset.rawBytes != null) {
      patchStateLabel = 'SAVED';
      patchStateColor = BossColors.led;
    } else {
      patchStateLabel = 'STOCK';
      patchStateColor = BossColors.textDim;
    }

    // Slot badge colour — sky-blue NAM block colour, fallback to same value.
    final slotBadgeColor =
        BossColors.blockColors['nam'] ?? const Color(0xFF7BDDF3);

    return BossModule(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // ── Collapsed bar (always visible) ──────────────────────────
          GestureDetector(
            onTap: _toggleExpanded,
            behavior: HitTestBehavior.opaque,
            child: Row(
              children: [
                // Slot badge — small sky-blue circle with slot number 1–7.
                Container(
                  width: 22,
                  height: 22,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: slotBadgeColor,
                  ),
                  alignment: Alignment.center,
                  child: Text(
                    '${(preset.slotIndex % 7) + 1}',
                    style: const TextStyle(
                      fontSize: 10,
                      fontWeight: FontWeight.w700,
                      color: BossColors.recess,
                      letterSpacing: 0,
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                // Patch name — Archivo 14px, truncated with ellipsis.
                Expanded(
                  child: Text(
                    preset.name,
                    style: const TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w500,
                      letterSpacing: 0.5,
                      color: BossColors.textPrimary,
                    ),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                const SizedBox(width: 6),
                // STOCK / UNSAVED / SAVED label.
                Text(
                  patchStateLabel,
                  style: TextStyle(
                    fontSize: 8,
                    fontWeight: FontWeight.w600,
                    letterSpacing: 1.4,
                    color: patchStateColor,
                  ),
                ),
                const SizedBox(width: 8),
                // Mini VOL slider (compact inline — fits in one line).
                SizedBox(
                  width: 76,
                  child: Row(
                    children: [
                      const Text(
                        'VOL',
                        style: TextStyle(
                          fontSize: 7,
                          fontWeight: FontWeight.w600,
                          letterSpacing: 1.4,
                          color: BossColors.textDim,
                        ),
                      ),
                      const SizedBox(width: 4),
                      Expanded(
                        child: SliderTheme(
                          data: SliderTheme.of(context).copyWith(
                            trackHeight: 2.0,
                            thumbShape: const RoundSliderThumbShape(
                                enabledThumbRadius: 5.0),
                            activeTrackColor: BossColors.led,
                            inactiveTrackColor: BossColors.track,
                            thumbColor: BossColors.textPrimary,
                            overlayShape: const RoundSliderOverlayShape(
                                overlayRadius: 0),
                          ),
                          child: Slider(
                            value: preset.masterVolume.toDouble(),
                            min: 0,
                            max: 100,
                            onChanged: (v) =>
                                notifier.setMasterVolume(v.round()),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                // Tuner icon — inactive (textDim). Tap → "coming soon" SnackBar.
                GestureDetector(
                  onTap: () =>
                      ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(
                      content: Text('Tuner — coming soon'),
                      duration: Duration(seconds: 2),
                    ),
                  ),
                  behavior: HitTestBehavior.opaque,
                  child: Padding(
                    padding: const EdgeInsets.symmetric(
                        horizontal: 4, vertical: 2),
                    child: const Icon(
                      Icons.graphic_eq,
                      size: 18,
                      color: BossColors.textDim,
                    ),
                  ),
                ),
                // Expand/collapse chevron (rotates 180° when expanded).
                RotationTransition(
                  turns: _chevronTurns,
                  child: const Icon(
                    Icons.keyboard_arrow_down,
                    size: 18,
                    color: BossColors.textDim,
                  ),
                ),
              ],
            ),
          ),
          // ── Expanded body (AnimatedSize height transition) ───────────
          AnimatedSize(
            duration: const Duration(milliseconds: 200),
            curve: Curves.easeInOut,
            alignment: Alignment.topCenter,
            child: _isExpanded
                ? _buildExpandedBody(context, preset, notifier)
                : const SizedBox.shrink(),
          ),
        ],
      ),
    );
  }

  Widget _buildExpandedBody(
    BuildContext context,
    Preset preset,
    AmpNotifier notifier,
  ) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SizedBox(height: 12),
        // Full patch name as tappable rename field.
        GestureDetector(
          onTap: () => _showRenameDialog(context, preset, notifier),
          child: Container(
            padding:
                const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
            decoration: BoxDecoration(
              color: BossColors.recess,
              borderRadius: BorderRadius.circular(8),
              border: Border.all(color: BossColors.subtleBorder),
            ),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    preset.name,
                    style: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w500,
                      letterSpacing: 0.5,
                      color: BossColors.textPrimary,
                    ),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                const Icon(
                  Icons.edit,
                  size: 13,
                  color: BossColors.textDim,
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 10),
        // SAVE TO AMP + SAVE TO PHONE side by side.
        // TODO (Sprint 2): SAVE TO AMP → BLE NS op2 save command.
        // TODO (Sprint 2): SAVE TO PHONE → Hive persistence.
        Row(
          children: [
            Expanded(
              child: BossActionButton(
                label: 'SAVE TO AMP',
                icon: const Icon(Icons.upload, size: 13),
                onTap: () =>
                    ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(
                    content: Text('Saving to amp…'),
                    duration: Duration(seconds: 2),
                  ),
                ),
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: BossActionButton(
                label: 'SAVE TO PHONE',
                icon: const Icon(Icons.smartphone, size: 13),
                onTap: () =>
                    ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(
                    content: Text('Saved to phone'),
                    duration: Duration(seconds: 2),
                  ),
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 6),
        // Explanatory footer — 9 px, letterSpacing 1.4, BossColors.textDim.
        const Text(
          'SAVE TO AMP PUSHES CHANGES TO THE HARDWARE. SAVE TO PHONE STORES A LOCAL COPY.',
          style: TextStyle(
            fontSize: 9,
            fontWeight: FontWeight.w600,
            letterSpacing: 1.4,
            color: BossColors.textDim,
          ),
        ),
        const SizedBox(height: 4),
      ],
    );
  }

  void _showRenameDialog(
    BuildContext context,
    Preset preset,
    AmpNotifier notifier,
  ) {
    final controller = TextEditingController(text: preset.name);
    showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: BossColors.surfaceDarker,
        title: const Text(
          'RENAME PRESET',
          style: TextStyle(
            fontSize: 13,
            fontWeight: FontWeight.w600,
            letterSpacing: 1.4,
            color: BossColors.textPrimary,
          ),
        ),
        content: TextField(
          controller: controller,
          autofocus: true,
          maxLength: 16,
          style: const TextStyle(color: BossColors.textPrimary),
          decoration: const InputDecoration(
            hintText: 'Preset name (max 16 chars)',
            hintStyle: TextStyle(color: BossColors.textDim),
            enabledBorder: UnderlineInputBorder(
              borderSide: BorderSide(color: BossColors.subtleBorder),
            ),
            focusedBorder: UnderlineInputBorder(
              borderSide: BorderSide(color: BossColors.led),
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text(
              'CANCEL',
              style: TextStyle(
                fontSize: 9,
                letterSpacing: 1.4,
                color: BossColors.textDim,
              ),
            ),
          ),
          TextButton(
            onPressed: () {
              final newName = controller.text.trim();
              if (newName.isNotEmpty) {
                notifier.renamePreset(newName);
              }
              Navigator.of(ctx).pop();
            },
            child: const Text(
              'RENAME',
              style: TextStyle(
                fontSize: 9,
                letterSpacing: 1.4,
                color: BossColors.led,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

// =============================================================================
// 5. HORIZONTAL CHAIN MODULE — scrollable signal chain (mock data)
// =============================================================================

/// Data class for a mock signal chain block.
class _MockBlock {
  final String label;
  final String subLabel;
  final bool enabled;
  final String colorKey;

  const _MockBlock({
    required this.label,
    required this.subLabel,
    required this.enabled,
    required this.colorKey,
  });
}

/// Horizontal, scrollable signal chain strip using mock preset data.
///
/// The blocks shown depend on [AmpState.activeBankSlot]:
///   • Electric presets (slots 0–3, 6): EQ active, RVB bypassed, CAB active.
///   • Acoustic presets (slots 4–5): EQ bypassed, RVB='Room', CAB bypassed.
///
/// Tapping any block opens a bottom sheet with mock BossFader controls.
class _HorizontalChainModule extends ConsumerWidget {
  const _HorizontalChainModule();

  static const _presetNames = [
    'Twin Reverb 73',
    'Dumble SSS',
    'Dumble ODS',
    'Marshall JTM45',
    'Hotone OMNI AC',
    'HB CLP5 Parlor',
    'Vox AC30',
  ];

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final activeBankSlot = ref.watch(ampProvider).activeBankSlot;
    final blocks = _buildBlocks(activeBankSlot);

    return BossModule(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Header
          Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              const Expanded(
                child: Text(
                  'Signal Chain',
                  style: TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.w500,
                    letterSpacing: 1,
                    color: BossColors.textPrimary,
                  ),
                ),
              ),
              const Text(
                'Tap: edit',
                textAlign: TextAlign.right,
                style: TextStyle(
                  fontSize: 8,
                  letterSpacing: 2,
                  height: 1.3,
                  color: BossColors.textDim,
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          // Horizontal scrollable chain
          SizedBox(
            height: 90,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: blocks.length,
              separatorBuilder: (_, __) => const _ChainArrow(),
              itemBuilder: (ctx, i) => _ChainBlockTile(
                block: blocks[i],
                onTap: () => _showBlockSheet(ctx, blocks[i]),
              ),
            ),
          ),
        ],
      ),
    );
  }

  List<_MockBlock> _buildBlocks(int slot) {
    final isAcoustic = slot == 4 || slot == 5;
    final captureName = _presetNames[slot.clamp(0, 6)];
    final cabName = isAcoustic ? 'Parlor 1×12' : 'JTM45 1×12';

    return [
      const _MockBlock(
          label: 'GATE', subLabel: 'Noise Gate', enabled: false, colorKey: 'gate'),
      const _MockBlock(
          label: 'COMP', subLabel: 'Compressor', enabled: false, colorKey: 'comp'),
      const _MockBlock(
          label: 'EFX', subLabel: 'Effects', enabled: false, colorKey: 'efx'),
      _MockBlock(
          label: 'NAM', subLabel: captureName, enabled: true, colorKey: 'nam'),
      _MockBlock(
          label: 'EQ',
          subLabel: '10-band',
          enabled: !isAcoustic,
          colorKey: 'eq'),
      const _MockBlock(
          label: 'MOD', subLabel: 'Modulation', enabled: false, colorKey: 'mod'),
      const _MockBlock(
          label: 'DLY', subLabel: 'Delay', enabled: false, colorKey: 'delay'),
      _MockBlock(
          label: 'RVB',
          subLabel: isAcoustic ? 'Room' : 'Reverb',
          enabled: isAcoustic,
          colorKey: 'reverb'),
      _MockBlock(
          label: 'CAB',
          subLabel: cabName,
          enabled: !isAcoustic,
          colorKey: 'cab'),
    ];
  }

  void _showBlockSheet(BuildContext context, _MockBlock block) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => _BlockParamSheet(block: block),
    );
  }
}

// ---------------------------------------------------------------------------
// Chain arrow connector
// ---------------------------------------------------------------------------

class _ChainArrow extends StatelessWidget {
  const _ChainArrow();

  @override
  Widget build(BuildContext context) {
    return const SizedBox(
      width: 10,
      child: Center(
        child: Icon(
          Icons.chevron_right,
          size: 12,
          color: BossColors.chromeDark,
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Individual chain block tile
// ---------------------------------------------------------------------------

class _ChainBlockTile extends StatelessWidget {
  const _ChainBlockTile({required this.block, this.onTap});
  final _MockBlock block;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final accentColor =
        BossColors.blockColors[block.colorKey] ?? BossColors.textDim;

    return GestureDetector(
      onTap: onTap,
      child: Opacity(
        opacity: block.enabled ? 1.0 : 0.5,
        child: Container(
          width: 72,
          height: 90,
          decoration: BoxDecoration(
            color: BossColors.recess,
            borderRadius: BorderRadius.circular(12),
            border: Border.all(
              color: block.enabled
                  ? BossColors.led.withOpacity(0.65)
                  : BossColors.outline,
              width: block.enabled ? 1.5 : 1.0,
            ),
            boxShadow: block.enabled
                ? [
                    BoxShadow(
                      color: BossColors.led.withOpacity(0.1),
                      blurRadius: 10,
                    ),
                  ]
                : null,
          ),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 6),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                // Label row: type label + power LED
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  crossAxisAlignment: CrossAxisAlignment.center,
                  children: [
                    Text(
                      block.label,
                      style: TextStyle(
                        fontSize: 8,
                        fontWeight: FontWeight.w700,
                        letterSpacing: 1.2,
                        color: block.enabled
                            ? accentColor
                            : BossColors.textDim,
                      ),
                    ),
                    Container(
                      width: 7,
                      height: 7,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: block.enabled ? BossColors.led : BossColors.ledOff,
                        boxShadow: block.enabled
                            ? [
                                BoxShadow(
                                  color: BossColors.led.withOpacity(0.7),
                                  blurRadius: 5,
                                ),
                              ]
                            : null,
                      ),
                    ),
                  ],
                ),
                // Mini icon area (accent circle or bar)
                Container(
                  width: 40,
                  height: 26,
                  decoration: BoxDecoration(
                    color: BossColors.surfaceDarker,
                    borderRadius: BorderRadius.circular(5),
                    border: Border.all(
                      color: block.enabled
                          ? accentColor.withOpacity(0.3)
                          : BossColors.outline.withOpacity(0.3),
                      width: 1,
                    ),
                  ),
                  child: Center(
                    child: Text(
                      block.enabled ? '■' : '□',
                      style: TextStyle(
                        fontSize: 11,
                        color: block.enabled
                            ? accentColor.withOpacity(0.7)
                            : BossColors.textDim.withOpacity(0.35),
                      ),
                    ),
                  ),
                ),
                // Sub-label
                Text(
                  block.subLabel,
                  style: const TextStyle(
                    fontSize: 7,
                    letterSpacing: 0.2,
                    height: 1.2,
                    color: BossColors.textSecondary,
                  ),
                  textAlign: TextAlign.center,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Block parameter bottom sheet
// ---------------------------------------------------------------------------

class _BlockParamSheet extends StatefulWidget {
  const _BlockParamSheet({required this.block});
  final _MockBlock block;

  @override
  State<_BlockParamSheet> createState() => _BlockParamSheetState();
}

class _BlockParamSheetState extends State<_BlockParamSheet> {
  // Local mock state for all faders — changes are NOT sent to the amp here.
  double _gain = 48;
  double _bass = 50;
  double _mid = 50;
  double _treble = 50;
  double _mix = 100;
  double _out = 48;
  double _param1 = 50;
  double _param2 = 50;

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: const BoxDecoration(
        color: BossColors.surfaceDarker,
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
        border: Border(top: BorderSide(color: BossColors.subtleBorder, width: 1)),
      ),
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // Handle bar
            Center(
              child: Container(
                width: 36,
                height: 4,
                decoration: BoxDecoration(
                  color: BossColors.outline,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
            ),
            const SizedBox(height: 14),
            _buildHeader(),
            const SizedBox(height: 14),
            _buildParams(),
            const SizedBox(height: 10),
            _buildOfflineNotice(context),
          ],
        ),
      ),
    );
  }

  Widget _buildHeader() {
    final accentColor =
        BossColors.blockColors[widget.block.colorKey] ?? BossColors.textDim;
    return Row(
      children: [
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
          decoration: BoxDecoration(
            border: Border.all(
                color: accentColor.withOpacity(0.6), width: 1.5),
            borderRadius: BorderRadius.circular(6),
          ),
          child: Text(
            widget.block.label,
            style: TextStyle(
              fontSize: 9,
              fontWeight: FontWeight.w600,
              letterSpacing: 1.6,
              color: accentColor,
            ),
          ),
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Text(
            widget.block.subLabel,
            style: const TextStyle(
              fontSize: 15,
              fontWeight: FontWeight.w500,
              letterSpacing: 0.5,
              color: BossColors.textPrimary,
            ),
            overflow: TextOverflow.ellipsis,
          ),
        ),
        // Active LED
        Container(
          width: 10,
          height: 10,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: widget.block.enabled ? BossColors.led : BossColors.ledOff,
            boxShadow: widget.block.enabled
                ? [
                    BoxShadow(
                      color: BossColors.led.withOpacity(0.6),
                      blurRadius: 8,
                    ),
                  ]
                : null,
          ),
        ),
      ],
    );
  }

  Widget _buildParams() {
    if (widget.block.label == 'NAM') return _buildNamParams();
    if (!widget.block.enabled) return _buildBypassedPlaceholder();
    return _buildGenericParams();
  }

  /// NAM block: 6 faders — Gain, Bass, Mid, Treble, Mix, Out.
  Widget _buildNamParams() {
    return Column(
      children: [
        BossFader(
          label: 'Gain',
          value: _gain,
          min: 0,
          max: 96,
          onChanged: (v) => setState(() => _gain = v),
        ),
        const SizedBox(height: 4),
        BossFader(
          label: 'Bass',
          value: _bass,
          min: 0,
          max: 100,
          onChanged: (v) => setState(() => _bass = v),
        ),
        const SizedBox(height: 4),
        BossFader(
          label: 'Mid',
          value: _mid,
          min: 0,
          max: 100,
          onChanged: (v) => setState(() => _mid = v),
        ),
        const SizedBox(height: 4),
        BossFader(
          label: 'Treble',
          value: _treble,
          min: 0,
          max: 100,
          onChanged: (v) => setState(() => _treble = v),
        ),
        const SizedBox(height: 4),
        BossFader(
          label: 'Mix',
          value: _mix,
          min: 0,
          max: 100,
          onChanged: (v) => setState(() => _mix = v),
        ),
        const SizedBox(height: 4),
        BossFader(
          label: 'Out',
          value: _out,
          min: 0,
          max: 96,
          onChanged: (v) => setState(() => _out = v),
        ),
      ],
    );
  }

  /// Bypassed blocks: simple placeholder.
  Widget _buildBypassedPlaceholder() {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 24),
      alignment: Alignment.center,
      child: Column(
        children: [
          Icon(
            Icons.block_outlined,
            size: 28,
            color: BossColors.textDim.withOpacity(0.45),
          ),
          const SizedBox(height: 8),
          const Text(
            'Block bypassed',
            style: TextStyle(
              fontSize: 12,
              letterSpacing: 0.5,
              color: BossColors.textDim,
            ),
          ),
          const SizedBox(height: 4),
          const Text(
            'Tap the power LED on the block to enable.',
            style: TextStyle(
              fontSize: 9,
              letterSpacing: 0.3,
              color: BossColors.textDim,
            ),
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }

  /// Generic active blocks: 2 mock faders.
  Widget _buildGenericParams() {
    return Column(
      children: [
        BossFader(
          label: 'Level',
          value: _param1,
          min: 0,
          max: 100,
          onChanged: (v) => setState(() => _param1 = v),
        ),
        const SizedBox(height: 4),
        BossFader(
          label: 'Mix',
          value: _param2,
          min: 0,
          max: 100,
          onChanged: (v) => setState(() => _param2 = v),
        ),
      ],
    );
  }

  Widget _buildOfflineNotice(BuildContext context) {
    return Consumer(
      builder: (_, ref, __) {
        final isConnected = ref.watch(conn_state.isConnectedProvider);
        if (isConnected) return const SizedBox.shrink();
        return Container(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
          decoration: BoxDecoration(
            color: BossColors.bankOrange.withOpacity(0.1),
            borderRadius: BorderRadius.circular(8),
            border: Border.all(
              color: BossColors.bankOrange.withOpacity(0.4),
              width: 1,
            ),
          ),
          child: const Row(
            children: [
              Icon(
                Icons.wifi_off_rounded,
                size: 13,
                color: BossColors.bankOrange,
              ),
              SizedBox(width: 7),
              Expanded(
                child: Text(
                  'OFFLINE — changes stored locally. Connect amp to send.',
                  style: TextStyle(
                    fontSize: 8,
                    letterSpacing: 0.9,
                    fontWeight: FontWeight.w500,
                    color: BossColors.bankOrange,
                  ),
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}

// =============================================================================
// 6. PRESET FOOTSWITCH STRIP — 7 tappable preset buttons at the bottom
// =============================================================================

/// Compact 7-button strip pinned to the bottom of the AMP screen.
///
/// Numbers 1–7 are shown above each button.  The active slot is highlighted
/// with a teal accent.  Tapping changes [AmpState.activeBankSlot] locally;
/// when connected the MIDI program change is also sent via [AmpNotifier].
class _PresetFootswitchStrip extends ConsumerWidget {
  const _PresetFootswitchStrip();

  static const _presetNames = [
    'Twin Reverb 73',
    'Dumble SSS',
    'Dumble ODS',
    'Marshall JTM45',
    'Hotone OMNI AC',
    'HB CLP5 Parlor',
    'Vox AC30',
  ];

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final activeBankSlot = ref.watch(ampProvider).activeBankSlot;
    final notifier = ref.read(ampProvider.notifier);

    return Container(
      height: 80,
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 6),
      decoration: const BoxDecoration(
        color: BossColors.surfaceDarker,
        border: Border(
          top: BorderSide(color: BossColors.subtleBorder, width: 1),
        ),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceAround,
        children: List.generate(7, (i) {
          final isActive = i == activeBankSlot;
          final name = _presetNames[i];
          return Expanded(
            child: GestureDetector(
              onTap: () => notifier.selectBankSlot(i),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 2),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    // Slot number above the button
                    Text(
                      '${i + 1}',
                      style: TextStyle(
                        fontSize: 8,
                        fontWeight: FontWeight.w700,
                        letterSpacing: 0.5,
                        color: isActive ? BossColors.led : BossColors.textDim,
                      ),
                    ),
                    const SizedBox(height: 2),
                    // Preset button
                    Container(
                      height: 46,
                      decoration: BoxDecoration(
                        color: isActive
                            ? BossColors.led.withOpacity(0.12)
                            : BossColors.recess,
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(
                          color:
                              isActive ? BossColors.led : BossColors.outline,
                          width: isActive ? 1.5 : 1.0,
                        ),
                        boxShadow: isActive
                            ? [
                                BoxShadow(
                                  color: BossColors.led.withOpacity(0.22),
                                  blurRadius: 10,
                                ),
                              ]
                            : null,
                      ),
                      alignment: Alignment.center,
                      child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 3),
                        child: Text(
                          name,
                          style: TextStyle(
                            fontSize: 7,
                            fontWeight: isActive
                                ? FontWeight.w600
                                : FontWeight.w400,
                            letterSpacing: 0.2,
                            height: 1.2,
                            color: isActive
                                ? BossColors.led
                                : BossColors.textSecondary,
                          ),
                          textAlign: TextAlign.center,
                          maxLines: 3,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          );
        }),
      ),
    );
  }
}
