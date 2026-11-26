/// BLE MIDI connection manager for NUX Mighty Space.
///
/// Abstracts BLE operations behind [BleAdapter] so the transport can be
/// swapped without touching protocol logic. Only this file touches
/// platform BLE — everything else in `core/protocol/` is pure Dart.
///
/// Concrete adapter: [ReactiveBleAdapter] (flutter_reactive_ble).
library;

import 'dart:async';
import 'dart:typed_data';

import 'package:flutter_reactive_ble/flutter_reactive_ble.dart'
    show
        FlutterReactiveBle,
        Uuid,
        QualifiedCharacteristic,
        ScanMode,
        DiscoveredDevice,
        ConnectionStateUpdate,
        DeviceConnectionState;

// ---------------------------------------------------------------------------
// BLE service / characteristic identifiers
// ---------------------------------------------------------------------------

/// NUX Mighty BLE MIDI service UUID.
const bleMidiServiceUuid = '03B80E5A-EDE8-4B33-A751-6CE34EC4C700';

/// NUX Mighty BLE MIDI characteristic UUID (read/write/notify).
const bleMidiCharacteristicUuid = '7772E5DB-3868-4112-A1A9-F2669D106BF3';

/// Device name substrings that identify a Mighty Space during scanning.
const mightySpaceNameFilters = ['MIGHTY SPACE', 'NGA-30W'];

// ---------------------------------------------------------------------------
// Connection state machine
// ---------------------------------------------------------------------------

/// Lifecycle states for the BLE connection.
enum BleConnectionState {
  disconnected,
  scanning,
  connecting,
  connected,
  error,
}

// ---------------------------------------------------------------------------
// Discovered device
// ---------------------------------------------------------------------------

/// Lightweight descriptor returned by scanning.
class BleDeviceInfo {
  final String id;
  final String name;
  final int? rssi;

  const BleDeviceInfo({
    required this.id,
    required this.name,
    this.rssi,
  });

  @override
  String toString() => 'BleDeviceInfo($name, $id)';
}

// ---------------------------------------------------------------------------
// BLE adapter abstraction
// ---------------------------------------------------------------------------

/// Platform-agnostic BLE transport contract.
///
/// Implementations may use `flutter_reactive_ble`, web Bluetooth, or a
/// test stub. The protocol layer calls only these methods and never
/// imports a BLE package directly.
abstract class BleAdapter {
  /// Whether Bluetooth is available and powered on.
  Future<bool> isAvailable();

  /// Begin scanning for Mighty Space devices.
  ///
  /// Emits discovered devices until [stopScan] is called.
  Stream<BleDeviceInfo> startScan({
    Duration timeout = const Duration(seconds: 10),
  });

  /// Stop an active scan.
  Future<void> stopScan();

  /// Connect to the device identified by [deviceId].
  ///
  /// Returns a [BleConnection] on success.
  Future<BleConnection> connect(String deviceId);
}

/// Active connection to a single NUX device.
abstract class BleConnection {
  /// Unique device identifier for this connection.
  String get deviceId;

  /// Human-readable device name.
  String get deviceName;

  /// Stream of raw MIDI bytes received from the device.
  Stream<Uint8List> get dataReceived;

  /// Send raw bytes to the MIDI characteristic.
  Future<void> send(Uint8List data);

  /// Gracefully close this connection.
  Future<void> disconnect();
}

// ---------------------------------------------------------------------------
// BLE MIDI service
// ---------------------------------------------------------------------------

/// High-level BLE MIDI manager built on [BleAdapter].
///
/// Exposes scan, connect, disconnect, send, and receive — nothing else.
/// All NUX / MIDI / SysEx encoding lives in [MidiProtocol] and
/// `nam_protocol.dart`, not here.
class BleMidiService {
  final BleAdapter _adapter;

  BleMidiService(this._adapter);

  // -- State ---------------------------------------------------------------

  final _stateController = StreamController<BleConnectionState>.broadcast();
  BleConnectionState _state = BleConnectionState.disconnected;
  BleConnection? _connection;
  StreamSubscription<BleDeviceInfo>? _scanSub;

  /// Current connection lifecycle state.
  BleConnectionState get state => _state;

  /// Reactive stream of connection state changes.
  Stream<BleConnectionState> get stateStream => _stateController.stream;

  /// The active connection, or `null` when disconnected.
  BleConnection? get connection => _connection;

  /// Whether a device is currently connected.
  bool get isConnected => _state == BleConnectionState.connected;

  // -- Scan ----------------------------------------------------------------

  /// Start scanning for NUX Mighty Space devices.
  ///
  /// Returns a stream of discovered [BleDeviceInfo]. Scan stops after
  /// [timeout] or when [stopScan] is called.
  Stream<BleDeviceInfo> startScan({
    Duration timeout = const Duration(seconds: 10),
  }) {
    _setState(BleConnectionState.scanning);

    final controller = StreamController<BleDeviceInfo>.broadcast();

    _scanSub = _adapter
        .startScan(timeout: timeout)
        .where((d) => mightySpaceNameFilters.any(
              (f) => d.name.toUpperCase().contains(f),
            ))
        .listen(
          controller.add,
          onError: (Object e) {
            _setState(BleConnectionState.error);
            controller.addError(e);
          },
          onDone: () {
            if (_state == BleConnectionState.scanning) {
              _setState(BleConnectionState.disconnected);
            }
            controller.close();
          },
        );

    return controller.stream;
  }

  /// Stop any active scan.
  Future<void> stopScan() async {
    await _scanSub?.cancel();
    _scanSub = null;
    await _adapter.stopScan();
    if (_state == BleConnectionState.scanning) {
      _setState(BleConnectionState.disconnected);
    }
  }

  // -- Connect / Disconnect ------------------------------------------------

  /// Connect to the device with [deviceId].
  ///
  /// Transitions through `connecting` -> `connected` on success, or to
  /// `error` on failure.
  Future<void> connect(String deviceId) async {
    await stopScan();
    _setState(BleConnectionState.connecting);
    try {
      _connection = await _adapter.connect(deviceId);
      _setState(BleConnectionState.connected);
    } catch (_) {
      _connection = null;
      _setState(BleConnectionState.error);
      rethrow;
    }
  }

  /// Disconnect the active device, if any.
  Future<void> disconnect() async {
    try {
      await _connection?.disconnect();
    } finally {
      _connection = null;
      _setState(BleConnectionState.disconnected);
    }
  }

  // -- Data ----------------------------------------------------------------

  /// Send raw MIDI bytes over BLE.
  ///
  /// Throws if not connected.
  Future<void> sendMidi(Uint8List bytes) async {
    final conn = _connection;
    if (conn == null) {
      throw StateError('Cannot send — no device connected');
    }
    await conn.send(bytes);
  }

  /// Stream of raw MIDI bytes received from the connected device.
  ///
  /// Returns an empty stream when not connected.
  Stream<Uint8List> get onMidiReceived {
    return _connection?.dataReceived ?? const Stream.empty();
  }

  // -- Lifecycle -----------------------------------------------------------

  /// Release all resources.
  Future<void> dispose() async {
    await disconnect();
    await _stateController.close();
  }

  // -- Internal ------------------------------------------------------------

  void _setState(BleConnectionState next) {
    if (_state == next) return;
    _state = next;
    _stateController.add(next);
  }
}

// ---------------------------------------------------------------------------
// flutter_reactive_ble concrete adapter
// ---------------------------------------------------------------------------

/// [BleAdapter] backed by `flutter_reactive_ble`.
///
/// Scans only for the NUX BLE MIDI service UUID so unrelated peripherals
/// are filtered at the hardware level.  One [ReactiveBleAdapter] should be
/// shared for the lifetime of the app (singleton via Riverpod provider).
///
/// Usage:
/// ```dart
/// final adapter = ReactiveBleAdapter();
/// final service = BleMidiService(adapter);
/// ```
class ReactiveBleAdapter implements BleAdapter {
  static final _serviceId = Uuid.parse(bleMidiServiceUuid);
  static final _charId = Uuid.parse(bleMidiCharacteristicUuid);

  final FlutterReactiveBle _ble;
  StreamSubscription<DiscoveredDevice>? _scanSub;

  ReactiveBleAdapter({FlutterReactiveBle? ble})
      : _ble = ble ?? FlutterReactiveBle();

  /// Stream of BLE adapter status changes (powered-on, off, unauthorized…).
  ///
  /// Wire this to the UI to show a "Bluetooth is off" banner.
  /// TODO: wire to real device — subscribe in connection_state.dart notifier.
  Stream<Object> get statusStream => _ble.statusStream;

  @override
  Future<bool> isAvailable() async {
    // flutter_reactive_ble exposes status asynchronously via statusStream.
    // For a one-shot check we return true and rely on the stream for errors.
    // TODO: wire to real device — await first status event == BleStatus.ready
    return true;
  }

  @override
  Stream<BleDeviceInfo> startScan({
    Duration timeout = const Duration(seconds: 10),
  }) {
    final controller = StreamController<BleDeviceInfo>.broadcast();

    _scanSub = _ble
        .scanForDevices(
          withServices: [_serviceId],
          scanMode: ScanMode.balanced,
        )
        .timeout(timeout, onTimeout: (sink) => sink.close())
        .listen(
          (d) => controller.add(
            BleDeviceInfo(id: d.id, name: d.name, rssi: d.rssi),
          ),
          onError: controller.addError,
          onDone: controller.close,
          cancelOnError: false,
        );

    return controller.stream;
  }

  @override
  Future<void> stopScan() async {
    await _scanSub?.cancel();
    _scanSub = null;
  }

  @override
  Future<BleConnection> connect(String deviceId) async {
    final char = QualifiedCharacteristic(
      serviceId: _serviceId,
      characteristicId: _charId,
      deviceId: deviceId,
    );

    final completer = Completer<void>();
    late StreamSubscription<ConnectionStateUpdate> connSub;

    connSub = _ble
        .connectToDevice(
          id: deviceId,
          connectionTimeout: const Duration(seconds: 10),
        )
        .listen(
          (update) {
            switch (update.connectionState) {
              case DeviceConnectionState.connected:
                if (!completer.isCompleted) completer.complete();
              case DeviceConnectionState.disconnected:
                if (update.failure != null && !completer.isCompleted) {
                  completer.completeError(
                    StateError('BLE connect failed: ${update.failure}'),
                  );
                }
              default:
                break; // connecting / disconnecting — keep waiting
            }
          },
          onError: (Object e) {
            if (!completer.isCompleted) completer.completeError(e);
          },
        );

    try {
      await completer.future;
    } catch (_) {
      await connSub.cancel();
      rethrow;
    }

    return _ReactiveBleConnection(
      deviceId: deviceId,
      // TODO: wire to real device — pass name captured during scan
      deviceName: deviceId,
      char: char,
      ble: _ble,
      connSub: connSub,
    );
  }
}

/// Active BLE MIDI connection backed by `flutter_reactive_ble`.
///
/// [dataReceived] subscribes to the MIDI characteristic on first listen.
/// [disconnect] cancels the connection subscription, which triggers BLE
/// disconnection inside the flutter_reactive_ble stack.
class _ReactiveBleConnection implements BleConnection {
  final QualifiedCharacteristic _char;
  final FlutterReactiveBle _ble;
  final StreamSubscription<ConnectionStateUpdate> _connSub;

  @override
  final String deviceId;

  @override
  final String deviceName;

  _ReactiveBleConnection({
    required this.deviceId,
    required this.deviceName,
    required QualifiedCharacteristic char,
    required FlutterReactiveBle ble,
    required StreamSubscription<ConnectionStateUpdate> connSub,
  })  : _char = char,
        _ble = ble,
        _connSub = connSub;

  @override
  Stream<Uint8List> get dataReceived =>
      _ble.subscribeToCharacteristic(_char).map(Uint8List.fromList);

  @override
  Future<void> send(Uint8List data) =>
      _ble.writeCharacteristicWithoutResponse(_char, value: data);

  @override
  Future<void> disconnect() async {
    // Canceling the connection subscription signals flutter_reactive_ble
    // to drop the BLE connection.
    await _connSub.cancel();
  }
}
