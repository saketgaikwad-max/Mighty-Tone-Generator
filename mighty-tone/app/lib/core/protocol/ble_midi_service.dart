/// BLE MIDI transport for NUX Mighty Space.
///
/// Provides a write queue with CC coalescing, MTU negotiation,
/// request/reply correlation for N-family commands (with NR page
/// reassembly), and remote disconnect handling.
///
/// Concrete BLE operations are behind [BleAdapter] so the transport
/// can be tested without real BLE hardware.  Only the
/// [ReactiveBleAdapter] at the bottom of this file touches
/// `flutter_reactive_ble`.
///
/// Reference: SPACE-PLATFORM-REFERENCE.md §1.2 (BLE-MIDI), §1.6.9 (NR).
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

import 'ble_midi_codec.dart';

// ═══════════════════════════════════════════════════════════════════════════
//  Constants
// ═══════════════════════════════════════════════════════════════════════════

/// NUX Mighty BLE MIDI service UUID.
const bleMidiServiceUuid = '03B80E5A-EDE8-4B33-A751-6CE34EC4C700';

/// NUX Mighty BLE MIDI characteristic UUID (read/write-without-response/notify).
const bleMidiCharacteristicUuid = '7772E5DB-3868-4112-A1A9-F2669D106BF3';

/// Device name substrings that identify a Mighty Space during scanning.
const mightySpaceNameFilters = ['MIGHTY SPACE', 'NGA-30W'];

/// Prefix of the N-family command-4 reply: `F0 43 58 70 04 02`.
const _kCmd4ReplyPrefix = [0xF0, 0x43, 0x58, 0x70, 0x04, 0x02];

/// Minimum inter-write gap in milliseconds (critical for Android).
const _kWriteGapMs = 10;

// ═══════════════════════════════════════════════════════════════════════════
//  Enums
// ═══════════════════════════════════════════════════════════════════════════

/// Lifecycle states for the BLE transport.
enum BleConnectionState { disconnected, connecting, connected }

// ═══════════════════════════════════════════════════════════════════════════
//  Models
// ═══════════════════════════════════════════════════════════════════════════

/// Lightweight descriptor returned by scanning.
class BleDeviceInfo {
  final String id;
  final String name;
  final int? rssi;

  const BleDeviceInfo({required this.id, required this.name, this.rssi});

  @override
  String toString() => 'BleDeviceInfo($name, $id)';
}

// ═══════════════════════════════════════════════════════════════════════════
//  Exceptions
// ═══════════════════════════════════════════════════════════════════════════

/// Thrown when a pending command is cancelled because the device disconnected.
class DisconnectException implements Exception {
  final String message;
  const DisconnectException([this.message = 'Device disconnected']);
  @override
  String toString() => 'DisconnectException: $message';
}

// ═══════════════════════════════════════════════════════════════════════════
//  BLE adapter abstraction
// ═══════════════════════════════════════════════════════════════════════════

/// Platform-agnostic BLE transport contract.
///
/// Implementations may use `flutter_reactive_ble`, web Bluetooth, or a
/// test stub.  The [BleTransport] layer calls only these methods and
/// never imports a BLE package directly.
abstract class BleAdapter {
  /// Whether Bluetooth is available and powered on.
  Future<bool> isAvailable();

  /// Begin scanning for Mighty Space devices.
  Stream<BleDeviceInfo> startScan({
    Duration timeout = const Duration(seconds: 10),
  });

  /// Stop an active scan.
  Future<void> stopScan();

  /// Connect to the device identified by [deviceId].
  Future<BleConnection> connect(String deviceId);
}

/// Active connection to a single NUX device.
abstract class BleConnection {
  /// Unique device identifier.
  String get deviceId;

  /// Human-readable device name.
  String get deviceName;

  /// Stream of raw bytes received from the MIDI characteristic.
  Stream<Uint8List> get dataReceived;

  /// Write raw bytes to the MIDI characteristic (write-without-response).
  Future<void> send(Uint8List data);

  /// Request a new ATT MTU.  Returns the negotiated value.
  Future<int> requestMtu(int desiredMtu);

  /// Gracefully close this connection.
  Future<void> disconnect();

  /// Completes when the remote device disconnects unexpectedly.
  /// Does **not** complete on explicit [disconnect] calls.
  Future<void> get onDisconnect;
}

// ═══════════════════════════════════════════════════════════════════════════
//  BleTransport — abstract interface
// ═══════════════════════════════════════════════════════════════════════════

/// High-level BLE transport for N-family command/reply protocol.
///
/// Wraps a [BleAdapter] and adds:
/// - Single in-flight write queue with ≥10 ms gap and CC coalescing
/// - MTU negotiation (request 247, fall back to 20)
/// - Request/reply correlator with NR page reassembly and 1 s timeout
/// - Remote disconnect detection
abstract class BleTransport {
  /// Connect to a device by id.  Throws on failure.
  Future<void> connect(String deviceId);

  /// Disconnect the active device.
  Future<void> disconnect();

  /// Send a raw MIDI message (CC, PC, or SysEx).  Enqueued.
  void send(List<int> message);

  /// Send an N-family command and await the reply.
  ///
  /// Returns the reassembled SysEx payload bytes (`F0 … F7`).
  /// For paged replies (NS, NU) the NR pages are fetched and
  /// reassembled automatically.
  ///
  /// Throws [TimeoutException] if no reply arrives within [timeout],
  /// [DisconnectException] if the device drops, or [StateError] if
  /// another command is already pending.
  Future<List<int>> sendAndReceive(
    List<int> nFamilyMessage, {
    Duration timeout = const Duration(seconds: 1),
  });

  /// Stream of unsolicited messages (CC, PC, unsolicited SysEx).
  ///
  /// Each element is the raw MIDI bytes:
  /// - CC: `[0xBn, cc, value]`
  /// - PC: `[0xCn, program]`
  /// - SysEx: `[0xF0, …, 0xF7]`
  Stream<List<int>> get incomingMessages;

  /// Stream of connection state changes.
  Stream<BleConnectionState> get connectionState;

  /// Current negotiated MTU payload size (max bytes per BLE write).
  int get mtuPayload;

  /// Release all resources.
  Future<void> dispose();
}

// ═══════════════════════════════════════════════════════════════════════════
//  Internal helpers
// ═══════════════════════════════════════════════════════════════════════════

class _QueueEntry {
  List<int> message;
  final int? ccNumber;
  _QueueEntry(this.message, {this.ccNumber});
}

class _PendingCommand {
  final Completer<List<int>> completer = Completer<List<int>>();
  final NrReassembler reassembler = NrReassembler();
  bool fetchesSent = false;
}

/// Extract the CC number from a raw CC message, or `null` if not a CC.
int? _extractCcNumber(List<int> msg) {
  if (msg.length == 3 && (msg[0] & 0xF0) == 0xB0) return msg[1];
  return null;
}

/// True if [data] is a command-4 reply: `F0 43 58 70 04 02 …`.
bool _isCommand4Reply(List<int> data) {
  if (data.length < 7) return false;
  for (var i = 0; i < _kCmd4ReplyPrefix.length; i++) {
    if (data[i] != _kCmd4ReplyPrefix[i]) return false;
  }
  return true;
}

/// True if [data] is an NR page: `F0 43 58 70 04 02 4E 52 01 …`.
bool _isNrPage(List<int> data) {
  return data.length >= 16 &&
      _isCommand4Reply(data) &&
      data[6] == 0x4E &&
      data[7] == 0x52 &&
      data[8] == 0x01;
}

/// Build an NR page fetch request (§1.6.9):
/// `F0 43 58 70 04 02 4E 52 01 genL genH idx F7` (n=12).
List<int> _buildNrFetch(int generation, int pageIndex) {
  return [
    0xF0, 0x43, 0x58, 0x70, 0x04, 0x02,
    0x4E, 0x52, 0x01,
    generation & 0x7F, (generation >> 7) & 0x7F,
    pageIndex,
    0xF7,
  ];
}

// ═══════════════════════════════════════════════════════════════════════════
//  BleTransportImpl
// ═══════════════════════════════════════════════════════════════════════════

/// Concrete [BleTransport] backed by any [BleAdapter].
///
/// **Write queue** — single in-flight write; ≥10 ms gap; CC coalescing
/// replaces a queued CC with the same number (the in-flight one is
/// never dropped).
///
/// **Correlator** — one pending N-family command at a time.  NR-paged
/// replies are reassembled via [NrReassembler]; remaining pages are
/// fetched through the write queue.
///
/// **Disconnect** — remote disconnects cancel the correlator with
/// [DisconnectException], clear the queue, and emit
/// [BleConnectionState.disconnected].  No auto-reconnect.
class BleTransportImpl implements BleTransport {
  final BleAdapter _adapter;

  BleTransportImpl(this._adapter);

  // -- State ---------------------------------------------------------------

  final _stateController = StreamController<BleConnectionState>.broadcast();
  final _unsolicitedController = StreamController<List<int>>.broadcast();
  BleConnectionState _state = BleConnectionState.disconnected;
  BleConnection? _connection;
  StreamSubscription<Uint8List>? _rxSub;
  final BleMidiRxParser _rxParser = BleMidiRxParser();
  int _mtuPayload = kDefaultBleMidiMtu;
  bool _connected = false;

  // -- Write queue ---------------------------------------------------------

  final List<_QueueEntry> _queue = [];
  bool _draining = false;

  // -- Correlator ----------------------------------------------------------

  _PendingCommand? _pendingCommand;

  // -- BleTransport interface ----------------------------------------------

  @override
  int get mtuPayload => _mtuPayload;

  @override
  Stream<BleConnectionState> get connectionState => _stateController.stream;

  @override
  Stream<List<int>> get incomingMessages => _unsolicitedController.stream;

  @override
  Future<void> connect(String deviceId) async {
    if (_connected) await disconnect();

    _setState(BleConnectionState.connecting);
    try {
      _connection = await _adapter.connect(deviceId);

      // Negotiate MTU: request 247 (max BLE), accept whatever we get.
      try {
        final negotiated = await _connection!.requestMtu(247);
        _mtuPayload = negotiated >= 23 ? negotiated - 3 : kDefaultBleMidiMtu;
      } catch (_) {
        _mtuPayload = kDefaultBleMidiMtu;
      }

      // Subscribe to notifications from the MIDI characteristic.
      _rxSub = _connection!.dataReceived.listen(_onNotification);

      // Monitor for remote disconnects (BLE dropped).
      _connection!.onDisconnect.then((_) {
        if (_connected) _handleRemoteDisconnect();
      });

      _connected = true;
      _setState(BleConnectionState.connected);
    } catch (e) {
      _connection = null;
      _connected = false;
      _setState(BleConnectionState.disconnected);
      rethrow;
    }
  }

  @override
  Future<void> disconnect() async {
    if (!_connected && _connection == null) return;

    // ---- synchronous cleanup (stops the drain loop immediately) ----
    _connected = false;

    final pending = _pendingCommand;
    if (pending != null && !pending.completer.isCompleted) {
      pending.completer.completeError(const DisconnectException());
    }
    _pendingCommand = null;

    _queue.clear();

    // ---- async cleanup ----
    await _rxSub?.cancel();
    _rxSub = null;
    _rxParser.reset();

    try {
      await _connection?.disconnect();
    } catch (_) {
      // Ignore errors during teardown.
    }
    _connection = null;

    _setState(BleConnectionState.disconnected);
  }

  @override
  void send(List<int> message) {
    if (!_connected) return;

    final ccNum = _extractCcNumber(message);

    if (ccNum != null) {
      // CC coalescing: if a CC with the same number is already queued
      // (not yet sent), replace its value.  Never drop the in-flight one.
      for (var i = 0; i < _queue.length; i++) {
        if (_queue[i].ccNumber == ccNum) {
          _queue[i] = _QueueEntry(message, ccNumber: ccNum);
          return; // drain already scheduled
        }
      }
    }

    _queue.add(_QueueEntry(message, ccNumber: ccNum));
    _scheduleDrain();
  }

  @override
  Future<List<int>> sendAndReceive(
    List<int> nFamilyMessage, {
    Duration timeout = const Duration(seconds: 1),
  }) {
    if (!_connected) {
      throw StateError('Not connected');
    }
    if (_pendingCommand != null) {
      throw StateError(
        'A command is already pending — commands must be sequential',
      );
    }

    final pending = _PendingCommand();
    _pendingCommand = pending;

    // Enqueue the command for transmission.
    _queue.add(_QueueEntry(nFamilyMessage));
    _scheduleDrain();

    return pending.completer.future.timeout(
      timeout,
      onTimeout: () {
        if (_pendingCommand == pending) {
          _pendingCommand?.reassembler.reset();
          _pendingCommand = null;
        }
        throw TimeoutException(
          'No reply within ${timeout.inMilliseconds} ms',
          timeout,
        );
      },
    );
  }

  @override
  Future<void> dispose() async {
    await disconnect();
    await _stateController.close();
    await _unsolicitedController.close();
  }

  // -- Write queue drain ---------------------------------------------------

  void _scheduleDrain() {
    if (!_draining && _connected) {
      _drainQueue();
    }
  }

  Future<void> _drainQueue() async {
    if (_draining || !_connected) return;
    _draining = true;
    try {
      while (_queue.isNotEmpty && _connected) {
        final entry = _queue.removeAt(0);
        final packets = packetize(entry.message, mtu: _mtuPayload);
        for (final packet in packets) {
          if (!_connected) return;
          try {
            await _connection!.send(Uint8List.fromList(packet));
          } catch (_) {
            if (_connected) _handleRemoteDisconnect();
            return;
          }
        }
        // ≥10 ms gap between consecutive messages (§1.2).
        if (_queue.isNotEmpty && _connected) {
          await Future.delayed(const Duration(milliseconds: _kWriteGapMs));
        }
      }
    } finally {
      _draining = false;
    }
  }

  // -- RX handling ---------------------------------------------------------

  void _onNotification(Uint8List data) {
    final messages = _rxParser.parse(data);
    for (final msg in messages) {
      switch (msg) {
        case MidiSysEx(:final data):
          _handleSysEx(data);
        case MidiCC(:final channel, :final cc, :final value):
          if (!_unsolicitedController.isClosed) {
            _unsolicitedController.add([0xB0 | channel, cc, value]);
          }
        case MidiPC(:final channel, :final program):
          if (!_unsolicitedController.isClosed) {
            _unsolicitedController.add([0xC0 | channel, program]);
          }
      }
    }
  }

  void _handleSysEx(List<int> data) {
    final pending = _pendingCommand;

    // Route command-4 replies to the correlator if one is pending.
    if (pending != null &&
        !pending.completer.isCompleted &&
        _isCommand4Reply(data)) {
      if (_isNrPage(data)) {
        // NR paged reply — feed to the reassembler.
        final result = pending.reassembler.addPage(data);

        if (result != null) {
          // All pages received — deliver the reassembled SysEx.
          pending.completer.complete(result);
          _pendingCommand = null;
        } else if (!pending.fetchesSent && data.length >= 16) {
          // First NR page received (page 0 is auto-pushed by the amp).
          // Fetch remaining pages through the write queue.
          final gen = data[9] | (data[10] << 7);
          final totalPages = data[12];
          if (totalPages > 1) {
            pending.fetchesSent = true;
            for (var i = 1; i < totalPages; i++) {
              _queue.add(_QueueEntry(_buildNrFetch(gen, i)));
            }
            _scheduleDrain();
          }
        }
      } else {
        // Direct (non-paged) reply — deliver immediately.
        pending.completer.complete(data);
        _pendingCommand = null;
      }
      return;
    }

    // Unsolicited SysEx (version reply, 7E notify, etc.).
    if (!_unsolicitedController.isClosed) {
      _unsolicitedController.add(data);
    }
  }

  // -- Remote disconnect handling ------------------------------------------

  void _handleRemoteDisconnect() {
    _connected = false;

    // Cancel pending correlator.
    final pending = _pendingCommand;
    if (pending != null && !pending.completer.isCompleted) {
      pending.completer.completeError(
        const DisconnectException(
          'Device disconnected while waiting for reply',
        ),
      );
    }
    _pendingCommand = null;

    // Clear the write queue — no sends after disconnect.
    _queue.clear();

    // Clean up RX.
    _rxSub?.cancel();
    _rxSub = null;
    _rxParser.reset();
    _connection = null;

    _setState(BleConnectionState.disconnected);
  }

  // -- Internal helpers ----------------------------------------------------

  void _setState(BleConnectionState next) {
    if (_state == next) return;
    _state = next;
    if (!_stateController.isClosed) {
      _stateController.add(next);
    }
  }
}

// ═══════════════════════════════════════════════════════════════════════════
//  flutter_reactive_ble concrete adapter
// ═══════════════════════════════════════════════════════════════════════════

/// [BleAdapter] backed by `flutter_reactive_ble`.
///
/// Scans only for the NUX BLE MIDI service UUID so unrelated peripherals
/// are filtered at the hardware level.  One [ReactiveBleAdapter] should be
/// shared for the lifetime of the app (singleton via Riverpod provider).
class ReactiveBleAdapter implements BleAdapter {
  static final _serviceId = Uuid.parse(bleMidiServiceUuid);
  static final _charId = Uuid.parse(bleMidiCharacteristicUuid);

  final FlutterReactiveBle _ble;
  StreamSubscription<DiscoveredDevice>? _scanSub;

  ReactiveBleAdapter({FlutterReactiveBle? ble})
      : _ble = ble ?? FlutterReactiveBle();

  /// Stream of BLE adapter status changes (powered-on, off, unauthorized…).
  Stream<Object> get statusStream => _ble.statusStream;

  @override
  Future<bool> isAvailable() async => true;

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
        .where((d) => mightySpaceNameFilters.any(
              (f) => d.name.toUpperCase().contains(f),
            ))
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
                break;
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
      deviceName: deviceId,
      char: char,
      ble: _ble,
      connSub: connSub,
    );
  }
}

/// Active BLE MIDI connection backed by `flutter_reactive_ble`.
class _ReactiveBleConnection implements BleConnection {
  final QualifiedCharacteristic _char;
  final FlutterReactiveBle _ble;
  final StreamSubscription<ConnectionStateUpdate> _connSub;
  final Completer<void> _disconnectCompleter = Completer<void>();
  bool _disposed = false;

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
        _connSub = connSub {
    // Replace the initial-connect handler with a remote-disconnect detector.
    _connSub.onData((update) {
      if (!_disposed &&
          update.connectionState == DeviceConnectionState.disconnected &&
          !_disconnectCompleter.isCompleted) {
        _disconnectCompleter.complete();
      }
    });
  }

  @override
  Stream<Uint8List> get dataReceived =>
      _ble.subscribeToCharacteristic(_char).map(Uint8List.fromList);

  @override
  Future<void> send(Uint8List data) =>
      _ble.writeCharacteristicWithoutResponse(_char, value: data);

  @override
  Future<int> requestMtu(int desiredMtu) async {
    try {
      return await _ble.requestMtu(deviceId: deviceId, mtu: desiredMtu);
    } catch (_) {
      // Fall back to the BLE default (23 ATT → 20 payload).
      return 23;
    }
  }

  @override
  Future<void> disconnect() async {
    _disposed = true;
    await _connSub.cancel();
  }

  @override
  Future<void> get onDisconnect => _disconnectCompleter.future;
}
