import 'dart:async';
import 'dart:typed_data';

import 'package:equatable/equatable.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../protocol/ble_midi_service.dart';

/// BLE connection lifecycle states.
enum ConnectionStatus {
  disconnected,
  scanning,
  connecting,
  connected,
  error,

  /// Scan completed within the timeout window and no Mighty Space was found.
  /// The connection pill shows "Amp not found — tap to scan" and the user
  /// can tap to retry.
  scanTimeout;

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
/// Scans via [ReactiveBleAdapter] and routes connect / disconnect / send /
/// receive through [BleTransportImpl].
class ConnectionNotifier extends StateNotifier<ConnectionState> {
  late final ReactiveBleAdapter _adapter;
  late final BleTransportImpl _transport;

  StreamSubscription<BleDeviceInfo>? _scanSub;
  StreamSubscription<BleConnectionState>? _linkSub;

  final Ref _ref;

  ConnectionNotifier(this._ref)
      : super(const ConnectionState.disconnected()) {
    _adapter = ReactiveBleAdapter();
    _transport = BleTransportImpl(_adapter);
    _linkSub = _transport.connectionState.listen((link) {
      if (link == BleConnectionState.disconnected &&
          mounted &&
          state.status == ConnectionStatus.connected) {
        onDisconnected('Device disconnected');
      }
    });
    // Auto-start BLE scan immediately on creation so the app scans on launch
    // without any user interaction.
    Future.microtask(() {
      if (mounted) startScan();
    });
  }

  // ── Incoming MIDI (CC / PC / unsolicited SysEx, already BLE-decoded) ────
  Stream<List<int>> get incomingMessages => _transport.incomingMessages;

  // ── Scan ─────────────────────────────────────────────────────────────────

  /// Begin scanning for Mighty Space devices.
  ///
  /// Scans for 10 seconds. The first device found is auto-connected — no user
  /// confirmation needed. If nothing is found within 10 s, status becomes
  /// [ConnectionStatus.scanTimeout] and the connection pill lets the user retry.
  void startScan() {
    // Reset discovered list.
    _ref.read(discoveredDevicesProvider.notifier).state = [];

    state = state.copyWith(
      status: ConnectionStatus.scanning,
      errorMessage: null,
    );

    _scanSub?.cancel();
    _scanSub = _adapter
        .startScan(timeout: const Duration(seconds: 10))
        .listen(
      (device) {
        // Auto-connect to the first device found — stop scanning immediately.
        if (state.status == ConnectionStatus.scanning) {
          _scanSub?.cancel();
          _scanSub = null;
          unawaited(_adapter.stopScan());
          unawaited(connect(device.id, device.name));
        }
      },
      onError: (Object e) {
        onBleError(e.toString());
      },
      onDone: () {
        // Scan stream closed: either timed out OR we cancelled it after finding
        // a device.  Only treat as "not found" when still scanning.
        if (mounted && state.status == ConnectionStatus.scanning) {
          state = state.copyWith(status: ConnectionStatus.scanTimeout);
        }
      },
    );
  }

  /// Stop an active scan (or clear the scan-timeout state).
  void stopScan() {
    if (state.status == ConnectionStatus.scanning ||
        state.status == ConnectionStatus.scanTimeout) {
      _scanSub?.cancel();
      _scanSub = null;
      unawaited(_adapter.stopScan());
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
      await _transport.connect(deviceId);

      if (!mounted) return;
      state = state.copyWith(
        status: ConnectionStatus.connected,
        // Firmware version and battery are set later via SysEx identity reply.
        isNamFirmware: true,
      );
    } catch (e) {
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
    await _transport.disconnect();
    if (mounted) state = const ConnectionState.disconnected();
  }

  // ── MIDI send ─────────────────────────────────────────────────────────────

  /// Enqueue raw MIDI bytes on the transport write queue.
  ///
  /// Silently returns if no device is connected. Write failures surface as a
  /// transport disconnect, handled by the connection-state listener.
  Future<void> sendMidi(Uint8List bytes) async {
    if (state.status != ConnectionStatus.connected) return;
    _transport.send(bytes);
  }

  // ── Lifecycle ─────────────────────────────────────────────────────────────

  @override
  void dispose() {
    _scanSub?.cancel();
    _linkSub?.cancel();
    unawaited(_adapter.stopScan());
    unawaited(_transport.dispose());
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
