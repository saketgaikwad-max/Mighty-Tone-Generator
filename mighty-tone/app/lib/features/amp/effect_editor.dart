import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/models/chain.dart';
import '../../core/models/effect.dart';
import '../../core/models/nam_capture.dart';
import '../../core/models/peq_model.dart';
import '../../core/state/amp_state.dart';
import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_action_button.dart';
import '../../widgets/boss_fader.dart';
import '../../widgets/boss_footswitch.dart';
import '../../widgets/boss_lcd_panel.dart';
import '../../widgets/boss_module.dart';
import '../../widgets/boss_switcher.dart';

// ---------------------------------------------------------------------------
// EffectEditor — inline module in AmpScreen.
//
// Reads from the currently selected ChainSlot in AmpState. If the selected
// slot is the PEQ slot (EffectSlotType.eq), shows the 4-band PEQ editor.
// Otherwise shows dynamic faders driven by the loaded NamCapture.effectParams.
// ---------------------------------------------------------------------------

class EffectEditor extends ConsumerWidget {
  const EffectEditor({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final ampState = ref.watch(ampProvider);
    final notifier = ref.read(ampProvider.notifier);
    final slot = ampState.selectedSlot;
    final slotIndex = ampState.selectedSlotIndex;

    return BossModule(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _buildHeader(slot, slotIndex, notifier, ampState.chain.peq),
          const SizedBox(height: 14),
          _buildBody(
            slot,
            slotIndex,
            notifier,
            ampState.chain.peq,
            ampState.isAmpCabLoaded,
          ),
        ],
      ),
    );
  }

  // ---- Header (badge + name + ON/OFF) ------------------------------------

  Widget _buildHeader(
    ChainSlot slot,
    int slotIndex,
    AmpNotifier notifier,
    ParametricEQ peq,
  ) {
    final isPeq = slot.slotType == EffectSlotType.eq;
    final slotColor =
        BossColors.blockColors[slot.slotType.name] ?? BossColors.textSecondary;

    final displayName = isPeq
        ? 'Parametric EQ'
        : (slot.loadedCapture?.name ?? slot.slotType.displayName);

    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Type badge
              Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 6, vertical: 3),
                decoration: BoxDecoration(
                  border: Border.all(
                    color: slotColor.withOpacity(0.6),
                    width: 1.5,
                  ),
                  borderRadius: BorderRadius.circular(6),
                ),
                child: Text(
                  slot.slotType.displayName.toUpperCase(),
                  style: TextStyle(
                    fontSize: 8,
                    letterSpacing: 1.6,
                    color: slotColor,
                  ),
                ),
              ),
              const SizedBox(height: 6),
              // Capture / slot name
              Text(
                displayName,
                style: const TextStyle(
                  fontSize: 17,
                  fontWeight: FontWeight.w500,
                  letterSpacing: 0.6,
                  color: BossColors.textPrimary,
                ),
              ),
              // Creator (NAM captures)
              if (!isPeq && slot.loadedCapture?.metadata.creatorName != null)
                Padding(
                  padding: const EdgeInsets.only(top: 2),
                  child: Text(
                    slot.loadedCapture!.metadata.creatorName!,
                    style: const TextStyle(
                      fontSize: 9,
                      color: BossColors.textDim,
                      letterSpacing: 0.5,
                    ),
                  ),
                ),
            ],
          ),
        ),
        // ON/OFF footswitch
        if (isPeq)
          BossFootswitch(
            isOn: peq.enabled,
            onToggle: () => notifier.togglePeq(),
            label: 'ON/OFF',
            isSmall: true,
          )
        else if (slot.isNotEmpty)
          BossFootswitch(
            isOn: slot.enabled,
            onToggle: () => notifier.bypassSlot(slotIndex),
            label: 'ON/OFF',
            isSmall: true,
          ),
      ],
    );
  }

  // ---- Body (PEQ / NAM params / empty) -----------------------------------

  Widget _buildBody(
    ChainSlot slot,
    int slotIndex,
    AmpNotifier notifier,
    ParametricEQ peq,
    bool isAmpCabLoaded,
  ) {
    if (slot.slotType == EffectSlotType.eq) {
      return _PeqEditor(peq: peq, notifier: notifier);
    }
    if (slot.isEmpty) {
      return _buildEmptyPlaceholder();
    }
    if (slot.slotType == EffectSlotType.nam) {
      return _NamToneEditor(
        slot: slot,
        slotIndex: slotIndex,
        notifier: notifier,
        isAmpCabLoaded: isAmpCabLoaded,
      );
    }
    if (slot.slotType == EffectSlotType.cab) {
      return _CabEditor(
        slot: slot,
        slotIndex: slotIndex,
        notifier: notifier,
        isAmpCabActive: isAmpCabLoaded,
      );
    }
    return _CaptureParamEditor(slot: slot, slotIndex: slotIndex, notifier: notifier);
  }

  Widget _buildEmptyPlaceholder() {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 32),
      alignment: Alignment.center,
      child: Column(
        children: [
          Icon(
            Icons.add_circle_outline,
            size: 32,
            color: BossColors.textDim.withOpacity(0.5),
          ),
          const SizedBox(height: 10),
          const Text(
            'Tap a capture in the NAM Library to load',
            style: TextStyle(
              fontSize: 12,
              color: BossColors.textDim,
              letterSpacing: 0.5,
            ),
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// PEQ editor — 4 bands, each with Freq / Gain / Q faders + enable toggle
// ---------------------------------------------------------------------------

class _PeqEditor extends StatelessWidget {
  const _PeqEditor({required this.peq, required this.notifier});

  final ParametricEQ peq;
  final AmpNotifier notifier;

  static const _bandFreqLabels = ['100 Hz', '500 Hz', '2 kHz', '8 kHz'];

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (var i = 0; i < peq.bands.length; i++) ...[
          if (i > 0) ...[
            const SizedBox(height: 8),
            Container(
              height: 1,
              color: BossColors.outline.withOpacity(0.25),
            ),
            const SizedBox(height: 8),
          ],
          _PeqBandEditor(
            bandIndex: i,
            band: peq.bands[i],
            freqLabel:
                i < _bandFreqLabels.length ? _bandFreqLabels[i] : 'Band ${i + 1}',
            notifier: notifier,
          ),
        ],
      ],
    );
  }
}

class _PeqBandEditor extends StatelessWidget {
  const _PeqBandEditor({
    required this.bandIndex,
    required this.band,
    required this.freqLabel,
    required this.notifier,
  });

  final int bandIndex;
  final PeqBand band;
  final String freqLabel;
  final AmpNotifier notifier;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Band label + enable toggle
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(
              'BAND ${bandIndex + 1} · $freqLabel',
              style: const TextStyle(
                fontSize: 8,
                letterSpacing: 1.3,
                color: BossColors.bankTeal,
                fontWeight: FontWeight.w600,
              ),
            ),
            BossFootswitch(
              isOn: band.enabled,
              onToggle: () => notifier.updatePeqBand(
                bandIndex,
                band.copyWith(enabled: !band.enabled),
              ),
              label: 'ON',
              isSmall: true,
            ),
          ],
        ),
        const SizedBox(height: 6),
        // Freq fader: 20–20000 Hz
        BossFader(
          label: 'Freq',
          value: band.centerFreqHz,
          min: 20,
          max: 20000,
          onChanged: (v) => notifier.updatePeqBand(
            bandIndex,
            band.copyWith(centerFreqHz: v),
          ),
        ),
        const SizedBox(height: 4),
        // Gain fader: -18 to +18 dB
        BossFader(
          label: 'Gain dB',
          value: band.gainDb,
          min: -18,
          max: 18,
          onChanged: (v) => notifier.updatePeqBand(
            bandIndex,
            band.copyWith(gainDb: v),
          ),
        ),
        const SizedBox(height: 4),
        // Q fader: 0.3–10.0
        BossFader(
          label: 'Q',
          value: band.q,
          min: 0.3,
          max: 10.0,
          onChanged: (v) => notifier.updatePeqBand(
            bandIndex,
            band.copyWith(q: v),
          ),
        ),
      ],
    );
  }
}

// ---------------------------------------------------------------------------
// NAM tone editor — capture header + 6 fixed tone knobs
// ---------------------------------------------------------------------------

class _NamToneEditor extends StatelessWidget {
  const _NamToneEditor({
    required this.slot,
    required this.slotIndex,
    required this.notifier,
    this.isAmpCabLoaded = false,
  });

  final ChainSlot slot;
  final int slotIndex;
  final AmpNotifier notifier;

  /// When true, the loaded NAM capture includes its own cab IR — show banner.
  final bool isAmpCabLoaded;

  @override
  Widget build(BuildContext context) {
    final capture = slot.loadedCapture;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // ── AMP + CAB banner ───────────────────────────────────────────────
        if (isAmpCabLoaded)
          _AmpCabBanner(),

        // ── Capture header row (name + CHANGE button) ──────────────────────
        _NamCaptureHeader(
          capture: capture,
          onChangeTap: () => context.go('/library'),
        ),
        const SizedBox(height: 10),
        Container(height: 1, color: BossColors.outline.withOpacity(0.3)),
        const SizedBox(height: 10),

        // ── NAM TONE label ─────────────────────────────────────────────────
        const Text(
          'NAM TONE',
          style: TextStyle(
            fontSize: 8,
            letterSpacing: 1.5,
            fontWeight: FontWeight.w600,
            color: BossColors.textDim,
          ),
        ),
        const SizedBox(height: 8),

        // ── 6 tone faders ─────────────────────────────────────────────────
        Consumer(
          builder: (context, ref, _) {
            final namTone = ref.watch(ampProvider).chain.namTone;
            return Column(
              children: [
                for (var i = 0; i < namToneParameters.length; i++)
                  // Hide Mix (index 4) — always 100, not user-facing.
                  if (i != 4)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 4),
                      child: BossFader(
                        label: namToneParameters[i].name,
                        value: namTone[i],
                        min: namToneParameters[i].minValue,
                        max: namToneParameters[i].maxValue,
                        onChanged: (v) => notifier.setNamTone(i, v),
                      ),
                    ),
              ],
            );
          },
        ),
      ],
    );
  }
}

/// AMP+CAB banner — teal notice shown when the loaded capture includes cab IR.
class _AmpCabBanner extends StatelessWidget {
  const _AmpCabBanner();

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
      decoration: BoxDecoration(
        color: BossColors.bankTeal.withOpacity(0.10),
        borderRadius: BorderRadius.circular(8),
        border: Border.all(
          color: BossColors.bankTeal.withOpacity(0.45),
          width: 1,
        ),
      ),
      child: Row(
        children: [
          Icon(
            Icons.info_outline,
            size: 13,
            color: BossColors.bankTeal.withOpacity(0.85),
          ),
          const SizedBox(width: 7),
          const Expanded(
            child: Text(
              'AMP + CAB — cab slot disabled',
              style: TextStyle(
                fontSize: 9,
                letterSpacing: 1.1,
                fontWeight: FontWeight.w600,
                color: BossColors.bankTeal,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Capture name + CHANGE button row for the NAM slot editor.
class _NamCaptureHeader extends StatelessWidget {
  const _NamCaptureHeader({
    required this.capture,
    required this.onChangeTap,
  });

  final NamCapture? capture;
  final VoidCallback onChangeTap;

  @override
  Widget build(BuildContext context) {
    return BossLcdPanel(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
      borderRadius: 10,
      child: Row(
        children: [
          // Label
          const Text(
            'NAM CAPTURE',
            style: TextStyle(
              fontSize: 8,
              letterSpacing: 1.4,
              fontWeight: FontWeight.w600,
              color: BossColors.textDim,
            ),
          ),
          const SizedBox(width: 8),
          // Capture name
          Expanded(
            child: Text(
              capture?.name ?? '— empty —',
              style: TextStyle(
                fontFamily: 'ShareTechMono',
                fontSize: 11,
                color: capture != null
                    ? BossColors.textPrimary
                    : BossColors.textDim,
                letterSpacing: 0.4,
              ),
              overflow: TextOverflow.ellipsis,
            ),
          ),
          const SizedBox(width: 8),
          // CHANGE button
          BossActionButton(
            label: 'CHANGE',
            icon: const Icon(Icons.swap_horiz, size: 12),
            onTap: onChangeTap,
          ),
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// CAB editor — shows IR name or the AMP+CAB locked state
// ---------------------------------------------------------------------------

class _CabEditor extends StatelessWidget {
  const _CabEditor({
    required this.slot,
    required this.slotIndex,
    required this.notifier,
    this.isAmpCabActive = false,
  });

  final ChainSlot slot;
  final int slotIndex;
  final AmpNotifier notifier;
  final bool isAmpCabActive;

  @override
  Widget build(BuildContext context) {
    if (isAmpCabActive) {
      // CAB is locked because the NAM capture includes a cab model.
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 14),
            decoration: BoxDecoration(
              color: BossColors.recess,
              borderRadius: BorderRadius.circular(10),
              border: Border.all(
                color: BossColors.subtleBorder,
                width: 1,
              ),
            ),
            child: Column(
              children: [
                Icon(
                  Icons.lock_outline,
                  size: 24,
                  color: BossColors.textDim.withOpacity(0.5),
                ),
                const SizedBox(height: 8),
                const Text(
                  'CAB SLOT DISABLED',
                  style: TextStyle(
                    fontSize: 9,
                    letterSpacing: 1.4,
                    fontWeight: FontWeight.w600,
                    color: BossColors.textDim,
                  ),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 6),
                Text(
                  'The loaded NAM capture includes an amp + cab model.\n'
                  'A separate cab IR would double-process the signal.',
                  style: TextStyle(
                    fontSize: 9,
                    letterSpacing: 0.4,
                    color: BossColors.textDim.withOpacity(0.7),
                    height: 1.5,
                  ),
                  textAlign: TextAlign.center,
                ),
              ],
            ),
          ),
        ],
      );
    }

    // Normal CAB editor — capture params + change button.
    final capture = slot.loadedCapture;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _NamCaptureHeader(
          capture: capture,
          onChangeTap: () => context.go('/library'),
        ),
        if (capture != null) ...[
          const SizedBox(height: 12),
          _CaptureParamEditor(
            slot: slot,
            slotIndex: slotIndex,
            notifier: notifier,
          ),
        ],
      ],
    );
  }
}

// ---------------------------------------------------------------------------
// Generic capture param editor — for non-NAM slots (gate, comp, drive, etc.)
// ---------------------------------------------------------------------------

class _CaptureParamEditor extends StatelessWidget {
  const _CaptureParamEditor({
    required this.slot,
    required this.slotIndex,
    required this.notifier,
  });

  final ChainSlot slot;
  final int slotIndex;
  final AmpNotifier notifier;

  @override
  Widget build(BuildContext context) {
    final capture = slot.loadedCapture!;
    final params = capture.effectParams;

    if (params.isEmpty) {
      return const Padding(
        padding: EdgeInsets.symmetric(vertical: 16),
        child: Text(
          'No adjustable parameters',
          style: TextStyle(fontSize: 11, color: BossColors.textDim),
          textAlign: TextAlign.center,
        ),
      );
    }

    final faderParams =
        params.where((p) => p.paramType == ParamType.continuous).toList();
    final otherParams =
        params.where((p) => p.paramType != ParamType.continuous).toList();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final param in faderParams)
          Padding(
            padding: const EdgeInsets.only(bottom: 4),
            child: BossFader(
              label: param.name,
              value: slot.parameters[param.name] ?? param.defaultValue,
              min: param.minValue,
              max: param.maxValue,
              onChanged: (v) =>
                  notifier.setParameter(slotIndex, param.name, v),
            ),
          ),
        if (otherParams.isNotEmpty) ...[
          const SizedBox(height: 14),
          Container(height: 1, color: BossColors.outline.withOpacity(0.3)),
          const SizedBox(height: 12),
          const Text(
            'EXTRA PARAMETERS',
            style: TextStyle(
              fontSize: 8,
              letterSpacing: 1.5,
              color: BossColors.textDim,
            ),
          ),
          const SizedBox(height: 10),
          Wrap(
            spacing: 16,
            runSpacing: 12,
            children: [
              for (final param in otherParams)
                if (param.paramType == ParamType.toggle)
                  _buildToggle(param)
                else if (param.paramType == ParamType.selector)
                  _buildSelector(param),
            ],
          ),
        ],
      ],
    );
  }

  Widget _buildToggle(EffectParameter param) {
    final val = slot.parameters[param.name] ?? param.defaultValue;
    final isOn = val > 0.5;
    return BossFootswitch(
      isOn: isOn,
      onToggle: () =>
          notifier.setParameter(slotIndex, param.name, isOn ? 0 : 1),
      label: param.name.toUpperCase(),
      isSmall: true,
    );
  }

  Widget _buildSelector(EffectParameter param) {
    final val = (slot.parameters[param.name] ?? param.defaultValue).round();
    return SizedBox(
      width: double.infinity,
      child: BossSwitcher(
        label: param.name.toUpperCase(),
        options: param.options.isNotEmpty
            ? param.options
            : List.generate(
                (param.maxValue - param.minValue + 1).round(),
                (i) => '${(param.minValue + i).round()}',
              ),
        selectedIndex:
            (val - param.minValue.round()).clamp(0, (param.maxValue - param.minValue).round()),
        onChanged: (i) =>
            notifier.setParameter(slotIndex, param.name, param.minValue + i),
      ),
    );
  }
}
