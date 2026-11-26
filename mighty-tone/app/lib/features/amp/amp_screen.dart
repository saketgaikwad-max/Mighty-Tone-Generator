import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/preset.dart';
import '../../core/state/amp_state.dart';
import '../../core/state/connection_state.dart' as conn_state;
import '../../core/state/patches_state.dart';
import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_action_button.dart';
import '../../widgets/boss_led.dart';
import '../../widgets/boss_module.dart';
import 'chain_strip.dart';
import 'effect_editor.dart';

class AmpScreen extends ConsumerWidget {
  const AmpScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Column(
      children: [
        // Custom app bar
        const _AmpAppBar(),
        // Scrollable content
        Expanded(
          child: ListView(
            padding: const EdgeInsets.fromLTRB(12, 0, 12, 16),
            children: const [
              _PatchHeaderModule(),
              SizedBox(height: 12),
              _SignalChainModule(),
              SizedBox(height: 12),
              EffectEditor(),
              SizedBox(height: 12),
              _BankStripModule(),
            ],
          ),
        ),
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
// 3. SIGNAL CHAIN MODULE
// =============================================================================

class _SignalChainModule extends ConsumerStatefulWidget {
  const _SignalChainModule();

  @override
  ConsumerState<_SignalChainModule> createState() =>
      _SignalChainModuleState();
}

class _SignalChainModuleState extends ConsumerState<_SignalChainModule> {
  @override
  Widget build(BuildContext context) {
    return BossModule(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Header: title + kicker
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
                'Tap: edit\nHold: DSP',
                textAlign: TextAlign.right,
                style: TextStyle(
                  fontSize: 8,
                  letterSpacing: 2,
                  height: 1.3,
                  color: BossColors.textPrimary,
                ),
              ),
            ],
          ),
          // Chain strip
          const ChainStrip(),
        ],
      ),
    );
  }
}

// =============================================================================
// 4. BANK STRIP MODULE
// =============================================================================

/// Horizontal bank strip showing all 7 firmware NAM preset slots plus the
/// MATCH LEVELS utility action.
///
/// **Active slot pill**: filled [BossColors.led] (teal), number in
/// [BossColors.recess] (dark).
/// **Inactive slot pills**: outlined [BossColors.outline] only, number in
/// [BossColors.textDim].
///
/// Tapping a slot calls [AmpNotifier.selectBankSlot].
/// MATCH LEVELS is a stub (shows a [SnackBar]).
class _BankStripModule extends ConsumerWidget {
  const _BankStripModule();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final activeBankSlot = ref.watch(ampProvider).activeBankSlot;
    final notifier = ref.read(ampProvider.notifier);

    return BossModule(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      child: Row(
        children: [
          // ── Slot pills 1–7 ────────────────────────────────────────────────
          ...List.generate(7, (i) {
            final isActive = i == activeBankSlot;
            return Padding(
              padding: EdgeInsets.only(right: i < 6 ? 6 : 0),
              child: GestureDetector(
                onTap: () => notifier.selectBankSlot(i),
                child: Container(
                  width: 32,
                  height: 26,
                  decoration: BoxDecoration(
                    color: isActive ? BossColors.led : Colors.transparent,
                    borderRadius: BorderRadius.circular(13),
                    border: Border.all(
                      color: isActive ? BossColors.led : BossColors.outline,
                      width: 1.5,
                    ),
                  ),
                  alignment: Alignment.center,
                  child: Text(
                    '${i + 1}',
                    style: TextStyle(
                      fontFamily: 'ShareTechMono',
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      letterSpacing: 0,
                      color: isActive ? BossColors.recess : BossColors.textDim,
                    ),
                  ),
                ),
              ),
            );
          }),
          const Spacer(),
          // ── MATCH LEVELS button ───────────────────────────────────────────
          BossActionButton(
            label: 'MATCH LEVELS',
            icon: const Icon(Icons.tune, size: 13),
            onTap: () => ScaffoldMessenger.of(context).showSnackBar(
              const SnackBar(
                content: Text('Match levels — coming soon'),
                duration: Duration(seconds: 2),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
