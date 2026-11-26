import 'dart:async';
import 'dart:typed_data';

import 'package:equatable/equatable.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../protocol/ble_midi_parser.dart';
import '../protocol/ble_midi_service.dart';

/// BLE connection lifecycle states.
enum ConnectionStatus {
  disconnected,
  scanning,
  connecting,
  connected,
  error;

  bool get isConnected => this == connected;
  bool get isDisconnected => this == disconnected;
  bool get isBusy => this == scanning || this == connecting;
}

/// Immutable snapshot of the amp's BLE connection.
class ConnectionState extends Equatable {
  final ConnectionStatus status;
  final String? deviceName;
  final String? deviceId;
  final String? firmwareVersion;
  final int? batteryLevel;

  /// Whether the connected device runs NAM-capable firmware.
  final bool isNamFirmware;

  /// Error message when status == error.
  final String? errorMessage;

  const ConnectionState({
    this.status = ConnectionStatus.disconnected,
    this.deviceName,
    this.deviceId,
    this.firmwareVersion,
    this.batteryLevel,
    this.isNamFirmware = false,
    this.errorMessage,
  });

  const ConnectionState.disconnected()
      : status = ConnectionStatus.disconnected,
        deviceName = null,
        deviceId = null,
        firmwareVersion = null,
        batteryLevel = null,
        isNamFirmware = false,
        errorMessage = null;

  ConnectionState copyWith({
    ConnectionStatus? status,
    String? deviceName,
    String? deviceId,
    String? firmwareVersion,
    int? batteryLevel,
    bool? isNamFirmware,
    String? errorMessage,
  }) {
    return ConnectionState(
      status: status ?? this.status,
      deviceName: deviceName ?? this.deviceName,
      deviceId: deviceId ?? this.deviceId,
      firmwareVersion: firmwareVersion ?? this.firmwareVersion,
      batteryLevel: batteryLevel ?? this.batteryLevel,
      isNamFirmware: isNamFirmware ?? this.isNamFirmware,
      errorMessage: errorMessage ?? this.errorMessage,
    );
  }

  @override
  List<Object?> get props => [
        status,
        deviceName,
        deviceId,
        firmwareVersion,
        batteryLevel,
        isNamFirmware,
        errorMessage,
      ];
}

// ---------------------------------------------------------------------------
// ConnectionNotifier — BLE lifecycle + MIDI transport
// ---------------------------------------------------------------------------

/// Manages BLE connection to the NUX Mighty Space.
///
/// Instantiates [BleMidiService] via [ReactiveBleAdapter] and wires
/// scan / connect / disconnect / send / receive.
class ConnectionNotifier extends StateNotifier<ConnectionState> {
  late final BleMidiService _bleMidiService;
  late final BleMidiParser _parser;

  StreamSubscription<BleDeviceInfo>? _scanSub;
  StreamSubscription<Uint8List>? _rxSub;

  final Ref _ref;

  ConnectionNotifier(this._ref)
      : super(const ConnectionState.disconnected()) {
    _bleMidiService = BleMidiService(ReactiveBleAdapter());
    _parser = BleMidiParser();
  }

  // ── BLE MIDI parser (read-only access for listener wiring) ──────────────
  BleMidiParser get parser => _parser;

  // ── Scan ─────────────────────────────────────────────────────────────────

  /// Begin scanning for Mighty Space devices.
  void startScan() {
    // Reset discovered list.
    _ref.read(discoveredDevicesProvider.notifier).state = [];

    state = state.copyWith(
      status: ConnectionStatus.scanning,
      errorMessage: null,
    );

    _scanSub?.cancel();
    _scanSub = _bleMidiService
        .startScan(timeout: const Duration(seconds: 15))
        .listen(
      (device) {
        // Deduplicate by device ID.
        final current =
            List<BleDeviceInfo>.from(_ref.read(discoveredDevicesProvider));
        if (!current.any((d) => d.id == device.id)) {
          _ref.read(discoveredDevicesProvider.notifier).state = [
            ...current,
            device,
          ];
        }
      },
      onError: (Object e) {
        onBleError(e.toString());
      },
      onDone: () {
        if (state.status == ConnectionStatus.scanning) {
          state = state.copyWith(status: ConnectionStatus.disconnected);
        }
      },
    );
  }

  /// Stop an active scan.
  void stopScan() {
    if (state.status == ConnectionStatus.scanning) {
      _scanSub?.cancel();
      _scanSub = null;
      _bleMidiService.stopScan(); // fire and forget
      state = state.copyWith(status: ConnectionStatus.disconnected);
    }
  }

  // ── Connect / Disconnect ─────────────────────────────────────────────────

  /// Connect to a discovered device.
  Future<void> connect(String deviceId, String deviceName) async {
    state = state.copyWith(
      status: ConnectionStatus.connecting,
      deviceId: deviceId,
      deviceName: deviceName,
      errorMessage: null,
    );

    try {
      await _bleMidiService.connect(deviceId);

      // Subscribe to incoming MIDI data.
      _rxSub?.cancel();
      _rxSub = _bleMidiService.onMidiReceived.listen(_parser.process);

      if (!mounted) return;
      state = state.copyWith(
        status: ConnectionStatus.connected,
        // Firmware version and battery are set later via SysEx identity reply.
        isNamFirmware: true,
      );
    } catch (e) {
      _rxSub = null;
      if (mounted) onBleError(e.toString());
    }
  }

  /// Called when BLE connection is established and services discovered.
  void onConnected({
    required String firmwareVersion,
    required int batteryLevel,
    required bool isNamFirmware,
  }) {
    state = state.copyWith(
      status: ConnectionStatus.connected,
      firmwareVersion: firmwareVersion,
      batteryLevel: batteryLevel,
      isNamFirmware: isNamFirmware,
    );
  }

  /// Called when battery level updates from the device.
  void updateBattery(int level) {
    state = state.copyWith(batteryLevel: level);
  }

  /// Called on BLE disconnect or error.
  void onDisconnected([String? reason]) {
    _rxSub?.cancel();
    _rxSub = null;
    state = const ConnectionState.disconnected();
  }

  /// Called on BLE error (note: intentionally NOT named `onError` to avoid
  /// conflict with Riverpod `StateNotifier.onError`).
  void onBleError(String message) {
    state = ConnectionState(
      status: ConnectionStatus.error,
      errorMessage: message,
    );
  }

  /// Manual disconnect.
  Future<void> disconnect() async {
    _rxSub?.cancel();
    _rxSub = null;
    await _bleMidiService.disconnect();
    if (mounted) state = const ConnectionState.disconnected();
  }

  // ── MIDI send ─────────────────────────────────────────────────────────────

  /// Send raw MIDI bytes to the connected device.
  ///
  /// Silently returns if no device is connected.
  Future<void> sendMidi(Uint8List bytes) async {
    if (state.status != ConnectionStatus.connected) return;
    try {
      await _bleMidiService.sendMidi(bytes);
    } catch (e) {
      // Connection may have dropped — treat as a disconnect event.
      onBleError(e.toString());
    }
  }

  // ── Lifecycle ─────────────────────────────────────────────────────────────

  @override
  void dispose() {
    _scanSub?.cancel();
    _rxSub?.cancel();
    _parser.dispose();
    unawaited(_bleMidiService.dispose());
    super.dispose();
  }
}

// ---------------------------------------------------------------------------
// Providers
// ---------------------------------------------------------------------------

/// Global connection state provider.
final connectionProvider =
    StateNotifierProvider<ConnectionNotifier, ConnectionState>(
  (ref) => ConnectionNotifier(ref),
);

/// Devices discovered during the last scan session.
///
/// Populated by [ConnectionNotifier.startScan] and cleared on each new scan.
/// Watched by the BLE scan bottom sheet to show available devices.
final discoveredDevicesProvider =
    StateProvider<List<BleDeviceInfo>>((ref) => const []);

/// Convenience: whether the amp is currently connected.
final isConnectedProvider = Provider<bool>(
  (ref) => ref.watch(connectionProvider).status.isConnected,
);

/// Convenience: whether NAM firmware features are available.
final isNamFirmwareProvider = Provider<bool>(
  (ref) => ref.watch(connectionProvider).isNamFirmware,
);
