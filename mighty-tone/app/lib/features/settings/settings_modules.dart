/// Auxiliary settings modules: Audio, App, Loaded Captures, and
/// StockFirmwareWarningCard.
///
/// These are extracted from settings_screen.dart to keep both files
/// under the 400-line limit.
library;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/state/nam_library_state.dart';
import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_footswitch.dart';
import '../../widgets/boss_module.dart';
import '../../widgets/boss_switcher.dart';

// ─────────────────────────────────────────────────────────────────────────────
//  Stock firmware warning card
// ─────────────────────────────────────────────────────────────────────────────

/// Orange warning banner shown when the connected device runs stock NUX
/// firmware rather than the SPCNAM01 custom firmware.
///
/// Visible whenever [ConnectionState.isNamFirmware] is false (default
/// until a V5 device connects and identifies itself).
class StockFirmwareWarningCard extends StatelessWidget {
  const StockFirmwareWarningCard({super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: BossColors.surfaceDarker,
        border: Border.all(
          color: BossColors.bankOrange.withOpacity(0.6),
          width: 1.5,
        ),
        borderRadius: BorderRadius.circular(16),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            Icons.warning_amber_rounded,
            color: BossColors.bankOrange,
            size: 20,
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'STOCK FIRMWARE DETECTED',
                  style: TextStyle(
                    fontSize: 9,
                    fontWeight: FontWeight.w600,
                    letterSpacing: 1.4,
                    color: BossColors.bankOrange,
                  ),
                ),
                const SizedBox(height: 6),
                const Text(
                  'NAM captures and advanced tone features require the '
                  'SPCNAM01 custom firmware. Connect via USB to flash.',
                  style: TextStyle(
                    fontSize: 10,
                    color: BossColors.textSecondary,
                    height: 1.5,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Audio module (delay unit, tuner, speaker EQ, USB routing, buffer size)
// ─────────────────────────────────────────────────────────────────────────────

class SettingsAudioModule extends ConsumerStatefulWidget {
  const SettingsAudioModule({super.key});

  @override
  ConsumerState<SettingsAudioModule> createState() =>
      _SettingsAudioModuleState();
}

class _SettingsAudioModuleState
    extends ConsumerState<SettingsAudioModule> {
  int _delayUnitIndex = 0; // 0 = MS, 1 = BPM
  int _bufferSizeIndex = 1; // 0 = 8, 1 = 16, 2 = 32

  @override
  Widget build(BuildContext context) {
    return BossModule(
      title: 'Audio',
      child: Column(
        children: [
          settingsRow(
            'Tuner',
            trailing: Row(mainAxisSize: MainAxisSize.min, children: const [
              Text('440 Hz',
                  style: TextStyle(
                      fontFamily: 'ShareTechMono',
                      fontSize: 12,
                      color: BossColors.textSecondary)),
              SizedBox(width: 8),
              Text('›',
                  style: TextStyle(
                      fontSize: 16, color: BossColors.textSecondary)),
            ]),
            onTap: () {},
          ),
          settingsRow(
            'Speaker EQ',
            trailing: const Text('›',
                style: TextStyle(
                    fontSize: 16, color: BossColors.textSecondary)),
            onTap: () {},
          ),
          settingsRow(
            'USB Routing',
            trailing: Row(mainAxisSize: MainAxisSize.min, children: const [
              Text('NORMAL',
                  style: TextStyle(
                      fontFamily: 'ShareTechMono',
                      fontSize: 12,
                      color: BossColors.textSecondary)),
              SizedBox(width: 8),
              Text('›',
                  style: TextStyle(
                      fontSize: 16, color: BossColors.textSecondary)),
            ]),
            onTap: () {},
          ),
          settingsRow(
            'Delay Unit',
            trailing: SizedBox(
              width: 130,
              child: BossSwitcher(
                options: const ['MS', 'BPM'],
                selectedIndex: _delayUnitIndex,
                onChanged: (i) => setState(() => _delayUnitIndex = i),
              ),
            ),
          ),
          settingsRow(
            'Buffer Size',
            trailing: SizedBox(
              width: 170,
              child: BossSwitcher(
                options: const ['8', '16', '32'],
                selectedIndex: _bufferSizeIndex,
                onChanged: (i) => setState(() => _bufferSizeIndex = i),
              ),
            ),
            isLast: true,
          ),
        ],
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  App module (keep screen on, MIDI, version, about)
// ─────────────────────────────────────────────────────────────────────────────

class SettingsAppModule extends ConsumerStatefulWidget {
  const SettingsAppModule({super.key});

  @override
  ConsumerState<SettingsAppModule> createState() => _SettingsAppModuleState();
}

class _SettingsAppModuleState extends ConsumerState<SettingsAppModule> {
  bool _keepScreenOn = true;

  @override
  Widget build(BuildContext context) {
    return BossModule(
      title: 'App',
      child: Column(
        children: [
          settingsRow(
            'Keep Screen On',
            trailing: BossFootswitch(
              isOn: _keepScreenOn,
              onToggle: () =>
                  setState(() => _keepScreenOn = !_keepScreenOn),
              isSmall: true,
            ),
          ),
          settingsRow(
            'MIDI Controllers',
            trailing: const Text('›',
                style: TextStyle(
                    fontSize: 16, color: BossColors.textSecondary)),
            onTap: () {},
          ),
          settingsRow(
            'Version',
            trailing: const Text('SPACE TONES 1.0.0',
                style: TextStyle(
                    fontFamily: 'ShareTechMono',
                    fontSize: 12,
                    color: BossColors.textSecondary)),
          ),
          settingsRow(
            'About / Credits',
            trailing: const Text('›',
                style: TextStyle(
                    fontSize: 16, color: BossColors.textSecondary)),
            onTap: () {},
            isLast: true,
          ),
        ],
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Loaded captures module
// ─────────────────────────────────────────────────────────────────────────────

class SettingsCaptureSlots extends ConsumerWidget {
  const SettingsCaptureSlots({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final namLib = ref.watch(namLibraryProvider);
    return BossModule(
      title: 'Loaded Captures',
      child: Column(
        children: List.generate(7, (i) {
          final capture = namLib.deviceCaptures[i];
          final bankColor = BossColors.bank[i % BossColors.bank.length];
          return Container(
            padding: const EdgeInsets.symmetric(vertical: 8),
            decoration: i < 6
                ? const BoxDecoration(
                    border: Border(
                      bottom: BorderSide(
                          color: Color(0x72727A80), width: 1),
                    ),
                  )
                : null,
            child: Row(
              children: [
                SizedBox(
                  width: 18,
                  child: Text(
                    '${i + 1}',
                    textAlign: TextAlign.center,
                    style: const TextStyle(
                      fontFamily: 'ShareTechMono',
                      fontSize: 14,
                      color: BossColors.segLit,
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                Container(
                  width: 10,
                  height: 10,
                  decoration: BoxDecoration(
                      shape: BoxShape.circle, color: bankColor),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    capture?.name ?? 'Empty',
                    style: TextStyle(
                      fontSize: 11,
                      letterSpacing: 0.3,
                      color: capture != null
                          ? BossColors.textPrimary
                          : BossColors.textDim,
                    ),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                if (capture != null)
                  Text(
                    '${(capture.sizeBytes / 1024).ceil()} KB',
                    style: const TextStyle(
                      fontFamily: 'ShareTechMono',
                      fontSize: 10,
                      color: BossColors.textSecondary,
                    ),
                  ),
              ],
            ),
          );
        }),
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Shared helper
// ─────────────────────────────────────────────────────────────────────────────

/// Reusable settings row with optional tap handling and divider.
Widget settingsRow(
  String label, {
  Widget? trailing,
  VoidCallback? onTap,
  bool isLast = false,
}) {
  final row = Container(
    padding: const EdgeInsets.symmetric(vertical: 11),
    decoration: isLast
        ? null
        : const BoxDecoration(
            border: Border(
              bottom: BorderSide(color: Color(0x72727A80), width: 1),
            ),
          ),
    child: Row(
      children: [
        Expanded(
          child: Text(
            label,
            style: const TextStyle(
              fontSize: 9,
              fontWeight: FontWeight.w600,
              letterSpacing: 1.4,
              color: BossColors.textPrimary,
            ),
          ),
        ),
        if (trailing != null) trailing,
      ],
    ),
  );

  if (onTap != null) {
    return GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: onTap,
      child: row,
    );
  }
  return row;
}
