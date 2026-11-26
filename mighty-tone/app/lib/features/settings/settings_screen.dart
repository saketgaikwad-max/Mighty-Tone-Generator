import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/protocol/ble_midi_service.dart' show BleDeviceInfo;
import '../../core/state/connection_state.dart' as conn_state;
import '../../core/state/nam_library_state.dart';
import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_action_button.dart';
import '../../widgets/boss_lcd_panel.dart';
import '../../widgets/boss_led.dart';
import '../../widgets/boss_module.dart';
import 'settings_modules.dart';

// Firmware version displayed in device module.
// TODO: read from SysEx identity reply (NUX Device Inquiry response).
const _kFirmwareVersion = 'SPCNAM01 v1.0';

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final conn = ref.watch(conn_state.connectionProvider);
    final namLib = ref.watch(namLibraryProvider);

    return SingleChildScrollView(
      padding: const EdgeInsets.symmetric(horizontal: 12),
      child: Column(
        children: [
          const SizedBox(height: 12),
          // Show warning card when stock firmware is detected (not SPCNAM01)
          if (!conn.isNamFirmware) ...[
            const StockFirmwareWarningCard(),
            const SizedBox(height: 12),
          ],
          _FirmwareBanner(conn: conn, namLib: namLib),
          const SizedBox(height: 12),
          _DeviceModule(conn: conn),
          const SizedBox(height: 12),
          const SettingsAudioModule(),
          const SizedBox(height: 12),
          const SettingsAppModule(),
          const SizedBox(height: 12),
          const SettingsCaptureSlots(),
          const SizedBox(height: 12),
        ],
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Firmware banner
// ─────────────────────────────────────────────────────────────────────────────

class _FirmwareBanner extends StatelessWidget {
  const _FirmwareBanner({required this.conn, required this.namLib});
  final conn_state.ConnectionState conn;
  final NamLibraryState namLib;

  @override
  Widget build(BuildContext context) {
    // TODO: read firmware version from SysEx identity reply.
    final fwVersion = conn.firmwareVersion ?? _kFirmwareVersion;
    final captureCount = namLib.deviceSlotCount;

    return BossModule(
      child: BossLcdPanel(
        padding: const EdgeInsets.all(14),
        child: Row(
          children: [
            BossLed(
              isOn: conn.status.isConnected,
              isBig: true,
              pulse: conn.status == conn_state.ConnectionStatus.scanning,
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    fwVersion,
                    style: const TextStyle(
                      fontFamily: 'ShareTechMono',
                      fontSize: 18,
                      color: BossColors.segLit,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    conn.status.isConnected
                        ? 'NAM FIRMWARE ACTIVE · $captureCount CAPTURES'
                        : 'NOT CONNECTED',
                    style: TextStyle(
                      fontFamily: 'ShareTechMono',
                      fontSize: 10,
                      letterSpacing: 0.5,
                      color: BossColors.segLit.withOpacity(0.7),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Device module with live BLE connection wiring
// ─────────────────────────────────────────────────────────────────────────────

class _DeviceModule extends ConsumerWidget {
  const _DeviceModule({required this.conn});
  final conn_state.ConnectionState conn;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final isConnected = conn.status.isConnected;
    final isScanning = conn.status == conn_state.ConnectionStatus.scanning;
    final isConnecting =
        conn.status == conn_state.ConnectionStatus.connecting;
    final battery = conn.batteryLevel ?? 0;

    return BossModule(
      title: 'Device',
      kicker: 'Mighty\nSpace',
      child: Column(
        children: [
          // ── Connection status ──────────────────────────────────────────
          settingsRow(
            'Connection',
            trailing: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                BossLed(
                  isOn: isConnected,
                  pulse: isScanning,
                  size: 7,
                ),
                const SizedBox(width: 8),
                Text(
                  isConnected
                      ? 'CONNECTED'
                      : isScanning
                          ? 'SCANNING...'
                          : isConnecting
                              ? 'CONNECTING...'
                              : 'DISCONNECTED',
                  style: TextStyle(
                    fontFamily: 'ShareTechMono',
                    fontSize: 11,
                    letterSpacing: 0.5,
                    color: isConnected
                        ? BossColors.led
                        : isScanning || isConnecting
                            ? BossColors.textSecondary
                            : BossColors.textDim,
                  ),
                ),
              ],
            ),
          ),
          // ── Device name ────────────────────────────────────────────────
          settingsRow(
            'Device',
            trailing: Text(
              ref
                      .watch(conn_state.connectionProvider
                          .select((s) => s.deviceName))
                      ?.toUpperCase() ??
                  '—',
              style: const TextStyle(
                fontFamily: 'ShareTechMono',
                fontSize: 12,
                color: BossColors.textSecondary,
              ),
            ),
          ),
          // ── Firmware ───────────────────────────────────────────────────
          settingsRow(
            'Firmware',
            // TODO: read firmware version from SysEx identity reply.
            trailing: Text(
              conn.firmwareVersion ?? _kFirmwareVersion,
              style: const TextStyle(
                fontFamily: 'ShareTechMono',
                fontSize: 12,
                color: BossColors.textSecondary,
              ),
            ),
          ),
          // ── Battery ────────────────────────────────────────────────────
          settingsRow(
            'Battery',
            trailing: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                _BatteryBar(level: battery),
                const SizedBox(width: 8),
                Text(
                  isConnected ? '$battery%' : '—',
                  style: const TextStyle(
                    fontFamily: 'ShareTechMono',
                    fontSize: 12,
                    color: BossColors.textSecondary,
                  ),
                ),
              ],
            ),
          ),
          // ── NAM FW ─────────────────────────────────────────────────────
          settingsRow(
            'NAM FW',
            trailing: const Text(
              'NAMLNK29',
              style: TextStyle(
                fontFamily: 'ShareTechMono',
                fontSize: 12,
                color: BossColors.textSecondary,
              ),
            ),
          ),
          // ── Connect / Disconnect / Scan ────────────────────────────────
          settingsRow(
            isConnected ? 'BLE' : 'BLE',
            trailing: isConnected
                ? BossActionButton(
                    label: 'DISCONNECT',
                    onTap: () => ref
                        .read(conn_state.connectionProvider.notifier)
                        .disconnect(),
                  )
                : BossActionButton(
                    label: 'SCAN FOR AMP',
                    onTap: () => _showBleScanSheet(context, ref),
                  ),
            isLast: true,
          ),
        ],
      ),
    );
  }

  // ── BLE scan sheet ─────────────────────────────────────────────────────────

  void _showBleScanSheet(BuildContext context, WidgetRef ref) {
    final notifier =
        ref.read(conn_state.connectionProvider.notifier);
    notifier.startScan();

    showModalBottomSheet(
      context: context,
      backgroundColor: BossColors.surfaceDark,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) => _BleScanSheet(
        onDeviceSelected: (id, name) {
          Navigator.pop(ctx);
          notifier.connect(id, name);
        },
      ),
    ).then((_) => notifier.stopScan());
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Battery bar widget
// ─────────────────────────────────────────────────────────────────────────────

class _BatteryBar extends StatelessWidget {
  const _BatteryBar({required this.level});
  final int level;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: BossColors.lcd,
        borderRadius: BorderRadius.circular(8),
        boxShadow: const [
          BoxShadow(
            color: Color(0xCC000000),
            offset: Offset(0, 2),
            blurRadius: 8,
            blurStyle: BlurStyle.inner,
          ),
        ],
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: List.generate(14, (i) {
          final lit = level > 0 && i / 14 < level / 100;
          return Container(
            width: 3,
            height: 12,
            margin: const EdgeInsets.symmetric(horizontal: 0.5),
            decoration: BoxDecoration(
              color: lit ? BossColors.lcdLit : BossColors.lcdDim,
              borderRadius: BorderRadius.circular(1),
            ),
          );
        }),
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  BLE scan bottom sheet
// ─────────────────────────────────────────────────────────────────────────────

class _BleScanSheet extends ConsumerWidget {
  const _BleScanSheet({required this.onDeviceSelected});
  final void Function(String deviceId, String deviceName) onDeviceSelected;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final conn = ref.watch(conn_state.connectionProvider);
    final devices = ref.watch(conn_state.discoveredDevicesProvider);
    final isScanning = conn.status == conn_state.ConnectionStatus.scanning;

    return Padding(
      padding: const EdgeInsets.fromLTRB(24, 24, 24, 32),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // ── Header ────────────────────────────────────────────────────
          Row(
            children: [
              const Expanded(
                child: Text(
                  'SCAN FOR MIGHTY SPACE',
                  style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                    letterSpacing: 1,
                    color: BossColors.textPrimary,
                  ),
                ),
              ),
              if (isScanning)
                const SizedBox(
                  width: 16,
                  height: 16,
                  child: CircularProgressIndicator(
                    valueColor: AlwaysStoppedAnimation(BossColors.led),
                    strokeWidth: 2,
                  ),
                ),
            ],
          ),
          const SizedBox(height: 20),

          // ── Device list / empty state ──────────────────────────────────
          if (devices.isEmpty)
            Center(
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 24),
                child: Column(
                  children: [
                    BossLed(isOn: isScanning, pulse: isScanning, isBig: true),
                    const SizedBox(height: 12),
                    Text(
                      isScanning
                          ? 'Searching for Mighty Space devices...'
                          : 'No devices found.',
                      style: const TextStyle(
                        fontSize: 10,
                        letterSpacing: 1,
                        color: BossColors.textSecondary,
                      ),
                    ),
                    const SizedBox(height: 6),
                    const Text(
                      'Make sure your amp is on and BLE is enabled.',
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        fontSize: 9,
                        color: BossColors.textDim,
                      ),
                    ),
                  ],
                ),
              ),
            )
          else
            // List of discovered devices.
            ListView.builder(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: devices.length,
              itemBuilder: (_, i) => _DeviceRow(
                device: devices[i],
                onTap: () =>
                    onDeviceSelected(devices[i].id, devices[i].name),
              ),
            ),
        ],
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Discovered-device row
// ─────────────────────────────────────────────────────────────────────────────

class _DeviceRow extends StatelessWidget {
  const _DeviceRow({required this.device, required this.onTap});
  final BleDeviceInfo device;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 12),
        decoration: const BoxDecoration(
          border: Border(
            bottom: BorderSide(color: Color(0x40727A80), width: 1),
          ),
        ),
        child: Row(
          children: [
            const BossLed(isOn: true, size: 6),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                device.name.toUpperCase(),
                style: const TextStyle(
                  fontFamily: 'ShareTechMono',
                  fontSize: 13,
                  letterSpacing: 0.6,
                  color: BossColors.textPrimary,
                ),
              ),
            ),
            if (device.rssi != null) ...[
              Text(
                '${device.rssi} dBm',
                style: const TextStyle(
                  fontFamily: 'ShareTechMono',
                  fontSize: 10,
                  color: BossColors.textSecondary,
                ),
              ),
              const SizedBox(width: 8),
            ],
            const Icon(
              Icons.chevron_right,
              color: BossColors.textDim,
              size: 18,
            ),
          ],
        ),
      ),
    );
  }
}
