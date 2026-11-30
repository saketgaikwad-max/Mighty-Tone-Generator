import 'dart:async';
import 'dart:typed_data';

import 'package:test/test.dart';
import 'package:space_tones/core/protocol/ble_midi_service.dart';
import 'package:space_tones/core/protocol/ble_midi_codec.dart';

// ═══════════════════════════════════════════════════════════════════════════
//  Fakes — no real BLE hardware needed
// ═══════════════════════════════════════════════════════════════════════════

/// Fake [BleConnection] that records every write and allows injecting
/// inbound notifications from the "amp" side.
class FakeBleConnection implements BleConnection {
  final _dataController = StreamController<Uint8List>.broadcast();
  final _sentPackets = <Uint8List>[];
  final _sendTimes = <DateTime>[];
  final _disconnectCompleter = Completer<void>();
  int _negotiatedMtu = 247;

  @override
  String get deviceId => 'fake-device-001';

  @override
  String get deviceName => 'Fake Mighty Space';

  @override
  Stream<Uint8List> get dataReceived => _dataController.stream;

  @override
  Future<void> send(Uint8List data) async {
    _sentPackets.add(Uint8List.fromList(data));
    _sendTimes.add(DateTime.now());
  }

  @override
  Future<int> requestMtu(int desiredMtu) async => _negotiatedMtu;

  @override
  Future<void> disconnect() async {
    // Explicit disconnect — do NOT complete _disconnectCompleter.
  }

  @override
  Future<void> get onDisconnect => _disconnectCompleter.future;

  // -- Test helpers --------------------------------------------------------

  /// All BLE-MIDI packets that were written.
  List<Uint8List> get sentPackets => List.unmodifiable(_sentPackets);

  /// Timestamps of each [send] call.
  List<DateTime> get sendTimes => List.unmodifiable(_sendTimes);

  /// Set the MTU the fake will report (ATT MTU; payload = this − 3).
  set negotiatedMtu(int value) => _negotiatedMtu = value;

  /// Simulate a remote disconnect (BLE dropped).
  void simulateRemoteDisconnect() {
    if (!_disconnectCompleter.isCompleted) {
      _disconnectCompleter.complete();
    }
  }

  /// Push a raw BLE-MIDI notification as if it arrived from the amp.
  void injectNotification(List<int> data) {
    if (!_dataController.isClosed) {
      _dataController.add(Uint8List.fromList(data));
    }
  }

  Future<void> dispose() async {
    await _dataController.close();
  }
}

/// Fake [BleAdapter] that creates [FakeBleConnection] instances.
class FakeBleAdapter implements BleAdapter {
  FakeBleConnection? _lastConnection;

  @override
  Future<bool> isAvailable() async => true;

  @override
  Stream<BleDeviceInfo> startScan({
    Duration timeout = const Duration(seconds: 10),
  }) =>
      const Stream.empty();

  @override
  Future<void> stopScan() async {}

  @override
  Future<BleConnection> connect(String deviceId) async {
    _lastConnection = FakeBleConnection();
    return _lastConnection!;
  }

  /// The connection created by the last [connect] call.
  FakeBleConnection? get lastConnection => _lastConnection;
}

// ═══════════════════════════════════════════════════════════════════════════
//  Test helpers
// ═══════════════════════════════════════════════════════════════════════════

/// Extract the logical MIDI message from a BLE-MIDI CC packet.
/// Returns `[status, cc, value]` or `null` if [packet] is not a CC.
List<int>? _extractCc(Uint8List packet) {
  // A BLE-MIDI CC packet: [0x80, 0x80, 0xBn, cc, value]
  if (packet.length == 5 &&
      packet[0] == 0x80 &&
      packet[1] == 0x80 &&
      (packet[2] & 0xF0) == 0xB0) {
    return [packet[2], packet[3], packet[4]];
  }
  return null;
}

// ═══════════════════════════════════════════════════════════════════════════
//  Tests
// ═══════════════════════════════════════════════════════════════════════════

void main() {
  late FakeBleAdapter adapter;
  late BleTransportImpl transport;

  setUp(() {
    adapter = FakeBleAdapter();
    transport = BleTransportImpl(adapter);
  });

  tearDown(() async {
    await transport.dispose();
  });

  // ─────────────────────────────────────────────────────────────────────
  //  1. CC coalescing
  // ─────────────────────────────────────────────────────────────────────

  group('CC coalescing', () {
    test('replaces a queued CC with the same number before it is sent',
        () async {
      await transport.connect('test');
      final conn = adapter.lastConnection!;

      // Send a SysEx first to occupy the drain loop so CCs queue up.
      final sysex = [0xF0, ...List.filled(10, 0x01), 0xF7];
      transport.send(sysex);

      // Enqueue CC 73 = 50, then CC 73 = 80 before the first one sends.
      transport.send([0xB0, 73, 50]);
      transport.send([0xB0, 73, 80]);

      // Let the queue drain completely.
      await Future.delayed(const Duration(milliseconds: 200));

      // Only one CC 73 packet should have been sent, with value 80.
      final cc73Packets = conn.sentPackets
          .map(_extractCc)
          .where((cc) => cc != null && cc[1] == 73)
          .toList();

      expect(cc73Packets, hasLength(1),
          reason: 'CC 73 should be coalesced to a single send');
      expect(cc73Packets.first![2], 80,
          reason: 'The sent value should be the latest (80), not the first (50)');
    });

    test('does NOT coalesce CCs with different numbers', () async {
      await transport.connect('test');
      final conn = adapter.lastConnection!;

      final sysex = [0xF0, ...List.filled(10, 0x01), 0xF7];
      transport.send(sysex);

      transport.send([0xB0, 23, 48]);
      transport.send([0xB0, 24, 12]);

      await Future.delayed(const Duration(milliseconds: 200));

      final ccPackets = conn.sentPackets.map(_extractCc).whereType<List<int>>();
      final cc23 = ccPackets.where((cc) => cc[1] == 23).toList();
      final cc24 = ccPackets.where((cc) => cc[1] == 24).toList();

      expect(cc23, hasLength(1));
      expect(cc24, hasLength(1));
      expect(cc23.first[2], 48);
      expect(cc24.first[2], 12);
    });
  });

  // ─────────────────────────────────────────────────────────────────────
  //  2. 10 ms inter-write gap
  // ─────────────────────────────────────────────────────────────────────

  group('10 ms write gap', () {
    test('consecutive messages are sent with ≥10 ms between each', () async {
      await transport.connect('test');
      final conn = adapter.lastConnection!;

      // Three CCs with different numbers (no coalescing).
      transport.send([0xB0, 1, 10]);
      transport.send([0xB0, 2, 20]);
      transport.send([0xB0, 3, 30]);

      // Wait for all to drain.
      await Future.delayed(const Duration(milliseconds: 200));

      expect(conn.sentPackets, hasLength(3),
          reason: 'All 3 CCs should have been sent');

      for (var i = 1; i < conn.sendTimes.length; i++) {
        final gap = conn.sendTimes[i].difference(conn.sendTimes[i - 1]);
        expect(gap.inMilliseconds, greaterThanOrEqualTo(10),
            reason:
                'Gap between send ${i - 1} and $i was ${gap.inMilliseconds} ms');
      }
    });
  });

  // ─────────────────────────────────────────────────────────────────────
  //  3. Correlator timeout
  // ─────────────────────────────────────────────────────────────────────

  group('Correlator', () {
    test('times out with TimeoutException after 1 s when no reply arrives',
        () async {
      await transport.connect('test');

      // Send NP page 0 and never inject a reply.
      final future = transport.sendAndReceive(buildNpRead(0));

      await expectLater(future, throwsA(isA<TimeoutException>()));
    }, timeout: Timeout(const Duration(seconds: 5)));

    test('completes when a matching direct reply arrives', () async {
      await transport.connect('test');
      final conn = adapter.lastConnection!;

      // Send NP page 0 and schedule a reply after a small delay.
      final future = transport.sendAndReceive(buildNpRead(0));

      // Simulate the amp replying with an NP page-0 value (NLK1 = 0x4E4C4B31).
      // Reply: F0 43 58 70 04 02 01 00 00 v0 v1 v2 v3 v4 F7
      // 0x4E4C4B31 as 5×7: encode5x7(0x4E4C4B31)
      final v = encode5x7(0x4E4C4B31);
      final reply = [
        0xF0, 0x43, 0x58, 0x70, 0x04, 0x02,
        0x01, 0x00, 0x00, // page=0, err=0
        ...v,
        0xF7,
      ];

      // Inject it as a BLE-MIDI notification: [header, timestamp, F0, body…, timestamp, F7]
      final notification = [0x80, 0x80, 0xF0, ...reply.sublist(1, reply.length - 1), 0x80, 0xF7];

      // Give the command time to be sent, then inject the reply.
      await Future.delayed(const Duration(milliseconds: 50));
      conn.injectNotification(notification);

      final result = await future;
      expect(result.first, 0xF0);
      expect(result.last, 0xF7);
    }, timeout: Timeout(const Duration(seconds: 5)));

    test('completes with DisconnectException on remote disconnect', () async {
      await transport.connect('test');
      final conn = adapter.lastConnection!;

      final future = transport.sendAndReceive(buildNpRead(0));

      // Simulate a remote disconnect before the reply arrives.
      await Future.delayed(const Duration(milliseconds: 50));
      conn.simulateRemoteDisconnect();

      await expectLater(future, throwsA(isA<DisconnectException>()));
    }, timeout: Timeout(const Duration(seconds: 5)));
  });

  // ─────────────────────────────────────────────────────────────────────
  //  4. Queue clears on disconnect
  // ─────────────────────────────────────────────────────────────────────

  group('Disconnect cleanup', () {
    test('pending messages are not sent after disconnect', () async {
      await transport.connect('test');
      final conn = adapter.lastConnection!;

      // Enqueue 5 messages rapidly.
      for (var i = 0; i < 5; i++) {
        transport.send([0xB0, i, i * 10]);
      }

      // Disconnect immediately — the synchronous part of disconnect()
      // clears the queue before the drain loop can process more entries.
      await transport.disconnect();

      // Allow any straggling microtasks to settle.
      await Future.delayed(const Duration(milliseconds: 100));

      // At most 1 message should have been sent: the first one was
      // dequeued synchronously by the drain loop before its first await.
      expect(conn.sentPackets.length, lessThanOrEqualTo(1),
          reason:
              'Only the in-flight message (if any) should have been sent');
    });

    test('connectionState emits disconnected on remote disconnect', () async {
      await transport.connect('test');
      final conn = adapter.lastConnection!;

      final states = <BleConnectionState>[];
      transport.connectionState.listen(states.add);

      conn.simulateRemoteDisconnect();

      // Let the disconnect propagate.
      await Future.delayed(const Duration(milliseconds: 50));

      expect(states, contains(BleConnectionState.disconnected));
    });
  });

  // ─────────────────────────────────────────────────────────────────────
  //  5. MTU negotiation
  // ─────────────────────────────────────────────────────────────────────

  group('MTU negotiation', () {
    test('uses negotiated MTU for packetization', () async {
      await transport.connect('test');

      // FakeBleConnection returns 247 by default → payload = 244.
      expect(transport.mtuPayload, 247 - 3);
    });

    test('falls back to 20 when MTU request fails', () async {
      // Create an adapter whose connection throws on requestMtu.
      final failAdapter = _FailMtuAdapter();
      final failTransport = BleTransportImpl(failAdapter);

      await failTransport.connect('test');
      expect(failTransport.mtuPayload, kDefaultBleMidiMtu);

      await failTransport.dispose();
    });
  });

  // ─────────────────────────────────────────────────────────────────────
  //  6. Unsolicited message delivery
  // ─────────────────────────────────────────────────────────────────────

  group('Unsolicited messages', () {
    test('CC and PC messages are delivered to incomingMessages', () async {
      await transport.connect('test');
      final conn = adapter.lastConnection!;

      final received = <List<int>>[];
      transport.incomingMessages.listen(received.add);

      // Inject a CC notification: [header, timestamp, B0, 73, 50]
      conn.injectNotification([0x80, 0x80, 0xB0, 73, 50]);

      // Inject a PC notification: [header, timestamp, C0, 03]
      conn.injectNotification([0x80, 0x80, 0xC0, 0x03]);

      await Future.delayed(const Duration(milliseconds: 50));

      expect(received, hasLength(2));
      expect(received[0], [0xB0, 73, 50]); // CC ch0, cc73, val50
      expect(received[1], [0xC0, 0x03]); // PC ch0, program 3
    });

    test('non-command-4 SysEx goes to incomingMessages (not correlator)',
        () async {
      await transport.connect('test');
      final conn = adapter.lastConnection!;

      final received = <List<int>>[];
      transport.incomingMessages.listen(received.add);

      // Inject a version reply (F0 43 58 10 … F7) — not command id 4.
      final versionReply = [
        0xF0, 0x43, 0x58, 0x10,
        0x01, 0x02, 0x03, 0x04,
        0xF7,
      ];
      final notification = [
        0x80, 0x80, 0xF0,
        ...versionReply.sublist(1, versionReply.length - 1),
        0x80, 0xF7,
      ];
      conn.injectNotification(notification);

      await Future.delayed(const Duration(milliseconds: 50));

      expect(received, hasLength(1));
      expect(received.first.first, 0xF0);
      expect(received.first[3], 0x10); // version reply id
    });
  });

  // ─────────────────────────────────────────────────────────────────────
  //  7. NR page reassembly via correlator
  // ─────────────────────────────────────────────────────────────────────

  group('NR page reassembly', () {
    test('reassembles a 3-page reply and completes the correlator', () async {
      await transport.connect('test');
      final conn = adapter.lastConnection!;

      // Send a command that would get a paged reply.
      final future = transport.sendAndReceive(buildNsOp1(0));

      // Give the command time to be sent.
      await Future.delayed(const Duration(milliseconds: 50));

      // Simulate the amp pushing 3 NR pages.
      // Page 0 is auto-pushed; pages 1–2 arrive as replies to fetch requests.
      final gen = 1;
      final totalSize = 9;
      final totalPages = 3;

      List<int> nrPageNotification(int idx, List<int> data) {
        final frame = [
          0xF0, 0x43, 0x58, 0x70, 0x04, 0x02,
          0x4E, 0x52, 0x01,
          gen & 0x7F, (gen >> 7) & 0x7F,
          idx,
          totalPages,
          totalSize & 0x7F, (totalSize >> 7) & 0x7F,
          ...data,
          0xF7,
        ];
        return [0x80, 0x80, 0xF0, ...frame.sublist(1, frame.length - 1), 0x80, 0xF7];
      }

      // Page 0 (auto-pushed).
      conn.injectNotification(nrPageNotification(0, [0x01, 0x02, 0x03]));
      // Let NR fetch requests be queued and sent.
      await Future.delayed(const Duration(milliseconds: 100));

      // Page 1 (reply to fetch).
      conn.injectNotification(nrPageNotification(1, [0x04, 0x05, 0x06]));
      await Future.delayed(const Duration(milliseconds: 50));

      // Page 2 (reply to fetch).
      conn.injectNotification(nrPageNotification(2, [0x07, 0x08, 0x09]));

      final result = await future;

      // Reassembled: F0 + concat(data) + F7
      expect(result, [0xF0, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0xF7]);
    }, timeout: Timeout(const Duration(seconds: 5)));
  });
}

// ═══════════════════════════════════════════════════════════════════════════
//  Additional fake adapters for edge-case tests
// ═══════════════════════════════════════════════════════════════════════════

/// Adapter whose connection always fails [requestMtu].
class _FailMtuAdapter implements BleAdapter {
  @override
  Future<bool> isAvailable() async => true;

  @override
  Stream<BleDeviceInfo> startScan({Duration timeout = const Duration(seconds: 10)}) =>
      const Stream.empty();

  @override
  Future<void> stopScan() async {}

  @override
  Future<BleConnection> connect(String deviceId) async =>
      _FailMtuConnection();
}

class _FailMtuConnection implements BleConnection {
  final _dataController = StreamController<Uint8List>.broadcast();
  final _disconnectCompleter = Completer<void>();

  @override
  String get deviceId => 'fail-mtu-device';

  @override
  String get deviceName => 'Fail MTU Device';

  @override
  Stream<Uint8List> get dataReceived => _dataController.stream;

  @override
  Future<void> send(Uint8List data) async {}

  @override
  Future<int> requestMtu(int desiredMtu) async =>
      throw Exception('MTU negotiation not supported');

  @override
  Future<void> disconnect() async {}

  @override
  Future<void> get onDisconnect => _disconnectCompleter.future;
}
