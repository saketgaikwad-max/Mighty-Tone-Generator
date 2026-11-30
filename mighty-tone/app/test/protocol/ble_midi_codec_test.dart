import 'dart:math';
import 'dart:typed_data';

import 'package:test/test.dart';
import 'package:space_tones/core/protocol/ble_midi_codec.dart';

void main() {
  // ═════════════════════════════════════════════════════════════════════════
  //  1. pack7 round-trip
  // ═════════════════════════════════════════════════════════════════════════

  group('pack7 / unpack7 round-trip', () {
    for (final len in [0, 1, 7, 8, 9, 15, 16, 32]) {
      test('length $len', () {
        final rng = Random(42 + len);
        final data = List.generate(len, (_) => rng.nextInt(256));
        if (len == 0) {
          expect(pack7(data), isEmpty);
          expect(unpack7(pack7(data)), isEmpty);
        } else {
          final packed = pack7(data);
          // Every packed byte must be ≤ 0x7F (MIDI-safe).
          for (final b in packed) {
            expect(b & 0x80, 0, reason: 'packed byte $b has high bit set');
          }
          // Expected packed length: n + ceil(n/7).
          expect(packed.length, data.length + (data.length + 6) ~/ 7);
          // Round-trip.
          expect(unpack7(packed), data);
        }
      });
    }

    test('all 0xFF bytes', () {
      final data = List.filled(14, 0xFF);
      expect(unpack7(pack7(data)), data);
    });

    test('all 0x00 bytes', () {
      final data = List.filled(7, 0x00);
      expect(unpack7(pack7(data)), data);
    });

    test('mixed high/low bytes', () {
      final data = [0x00, 0x80, 0x7F, 0xFF, 0x01, 0xFE, 0x55];
      expect(unpack7(pack7(data)), data);
    });
  });

  // ═════════════════════════════════════════════════════════════════════════
  //  2. NP read frame
  // ═════════════════════════════════════════════════════════════════════════

  group('NP read frame', () {
    test('buildNpRead(0) has correct prefix and structure', () {
      final frame = buildNpRead(0);
      // Must be a SysEx: F0 ... F7
      expect(frame.first, 0xF0);
      expect(frame.last, 0xF7);
      // Must contain the N-family header + 'P' letter.
      // F0 43 58 70 04 02 4E 50 <page=0> F7
      expect(frame, [0xF0, 0x43, 0x58, 0x70, 0x04, 0x02, 0x4E, 0x50, 0x00, 0xF7]);
      // Verify 04 02 4E 50 prefix is present (command id + N + P).
      expect(frame.sublist(4, 8), [0x04, 0x02, 0x4E, 0x50]);
    });

    test('buildNpRead(5) for model_crc page', () {
      final frame = buildNpRead(5);
      expect(frame, [0xF0, 0x43, 0x58, 0x70, 0x04, 0x02, 0x4E, 0x50, 0x05, 0xF7]);
    });

    test('buildNpRead rejects page > 127', () {
      expect(() => buildNpRead(128), throwsArgumentError);
    });

    test('buildNpRead rejects negative page', () {
      expect(() => buildNpRead(-1), throwsArgumentError);
    });
  });

  // ═════════════════════════════════════════════════════════════════════════
  //  3. NG write validation
  // ═════════════════════════════════════════════════════════════════════════

  group('NG write validation', () {
    test('bass=25 throws AssertionError', () {
      expect(
        () => buildNgWrite(0, 48, 25, 12, 12, 100, 48, 0x12345678),
        throwsA(isA<AssertionError>()),
      );
    });

    test('gain=97 throws AssertionError', () {
      expect(
        () => buildNgWrite(0, 97, 12, 12, 12, 100, 48, 0x12345678),
        throwsA(isA<AssertionError>()),
      );
    });

    test('mid=25 throws AssertionError', () {
      expect(
        () => buildNgWrite(0, 48, 12, 25, 12, 100, 48, 0x12345678),
        throwsA(isA<AssertionError>()),
      );
    });

    test('treble=25 throws AssertionError', () {
      expect(
        () => buildNgWrite(0, 48, 12, 12, 25, 100, 48, 0x12345678),
        throwsA(isA<AssertionError>()),
      );
    });

    test('mix=101 throws AssertionError', () {
      expect(
        () => buildNgWrite(0, 48, 12, 12, 12, 101, 48, 0x12345678),
        throwsA(isA<AssertionError>()),
      );
    });

    test('out=97 throws AssertionError', () {
      expect(
        () => buildNgWrite(0, 48, 12, 12, 12, 100, 97, 0x12345678),
        throwsA(isA<AssertionError>()),
      );
    });

    test('valid values produce correct frame', () {
      final frame = buildNgWrite(0, 48, 12, 12, 12, 100, 48, 0);
      expect(frame.first, 0xF0);
      expect(frame.last, 0xF7);
      // Must contain 04 02 4E 47 prefix (command id + N + G).
      expect(frame.sublist(4, 8), [0x04, 0x02, 0x4E, 0x47]);
      // Verify n is in range 9..329.
      final n = frame.length - 1;
      expect(n, greaterThanOrEqualTo(9));
      expect(n, lessThanOrEqualTo(329));
    });

    test('all maximum values produce valid frame', () {
      final frame = buildNgWrite(6, 96, 24, 24, 24, 100, 96, 0xFFFFFFFF);
      expect(frame.first, 0xF0);
      expect(frame.last, 0xF7);
      // Every byte between F0 and F7 must be ≤ 0x7F.
      for (var i = 1; i < frame.length - 1; i++) {
        expect(frame[i] & 0x80, 0, reason: 'byte $i is ${frame[i]}');
      }
    });
  });

  // ═════════════════════════════════════════════════════════════════════════
  //  4. NR reassembly
  // ═════════════════════════════════════════════════════════════════════════

  group('NR reassembly', () {
    /// Build a fake NR page frame:
    /// F0 43 58 70 04 02 4E 52 01 genL genH idx pages sizeL sizeH <data> F7
    List<int> fakeNrPage(int gen, int idx, int totalPages, int totalSize, List<int> data) {
      return [
        0xF0, 0x43, 0x58, 0x70, 0x04, 0x02, 0x4E, 0x52, 0x01,
        gen & 0x7F, (gen >> 7) & 0x7F,
        idx,
        totalPages,
        totalSize & 0x7F, (totalSize >> 7) & 0x7F,
        ...data,
        0xF7,
      ];
    }

    test('3-page reassembly returns null for first 2, full data for page 3', () {
      final chunk0 = [0x01, 0x02, 0x03];
      final chunk1 = [0x04, 0x05, 0x06];
      final chunk2 = [0x07, 0x08, 0x09];
      final totalSize = 9;
      final gen = 1;

      final reassembler = NrReassembler();

      final r0 = reassembler.addPage(fakeNrPage(gen, 0, 3, totalSize, chunk0));
      expect(r0, isNull, reason: 'page 0 should not complete');

      final r1 = reassembler.addPage(fakeNrPage(gen, 1, 3, totalSize, chunk1));
      expect(r1, isNull, reason: 'page 1 should not complete');

      final r2 = reassembler.addPage(fakeNrPage(gen, 2, 3, totalSize, chunk2));
      expect(r2, isNotNull, reason: 'page 2 should complete the reassembly');

      // Reassembled: F0 + data[0..totalSize) + F7
      expect(r2, [0xF0, ...chunk0, ...chunk1, ...chunk2, 0xF7]);
    });

    test('pages can arrive out of order', () {
      final totalSize = 6;
      final gen = 5;
      final reassembler = NrReassembler();

      expect(reassembler.addPage(fakeNrPage(gen, 2, 3, totalSize, [0x05, 0x06])), isNull);
      expect(reassembler.addPage(fakeNrPage(gen, 0, 3, totalSize, [0x01, 0x02])), isNull);
      final result = reassembler.addPage(fakeNrPage(gen, 1, 3, totalSize, [0x03, 0x04]));
      expect(result, [0xF0, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0xF7]);
    });

    test('new generation resets state', () {
      final reassembler = NrReassembler();
      reassembler.addPage(fakeNrPage(1, 0, 3, 9, [0x01, 0x02, 0x03]));
      // Switch to gen 2 — should reset.
      reassembler.addPage(fakeNrPage(2, 0, 2, 4, [0x0A, 0x0B]));
      final result = reassembler.addPage(fakeNrPage(2, 1, 2, 4, [0x0C, 0x0D]));
      expect(result, [0xF0, 0x0A, 0x0B, 0x0C, 0x0D, 0xF7]);
    });

    test('reset() clears state', () {
      final reassembler = NrReassembler();
      reassembler.addPage(fakeNrPage(1, 0, 2, 4, [0x01, 0x02]));
      reassembler.reset();
      // After reset, need to restart.
      expect(reassembler.addPage(fakeNrPage(1, 0, 2, 4, [0x01, 0x02])), isNull);
      final result = reassembler.addPage(fakeNrPage(1, 1, 2, 4, [0x03, 0x04]));
      expect(result, [0xF0, 0x01, 0x02, 0x03, 0x04, 0xF7]);
    });

    test('totalSize trims excess data', () {
      final reassembler = NrReassembler();
      // totalSize=3 but actual data is 6 bytes.
      reassembler.addPage(fakeNrPage(1, 0, 2, 3, [0x01, 0x02, 0x03]));
      final result = reassembler.addPage(fakeNrPage(1, 1, 2, 3, [0x04, 0x05, 0x06]));
      // Should only take first 3 bytes.
      expect(result, [0xF0, 0x01, 0x02, 0x03, 0xF7]);
    });
  });

  // ═════════════════════════════════════════════════════════════════════════
  //  5. BLE-MIDI RX SysEx reassembly across 3 notifications
  // ═════════════════════════════════════════════════════════════════════════

  group('BLE-MIDI RX SysEx reassembly', () {
    test('SysEx split across 3 BLE notifications reassembles correctly', () {
      // A SysEx message: F0 01 02 03 04 05 06 07 08 09 0A F7
      // Split into 3 BLE-MIDI notifications:
      //   Notification 1: [0x80, 0x80, 0xF0, 0x01, 0x02, 0x03, 0x04]  (header + start)
      //   Notification 2: [0x80, 0x05, 0x06, 0x07]                     (continuation, single header byte)
      //   Notification 3: [0x80, 0x08, 0x09, 0x0A, 0x80, 0xF7]        (final, timestamp before F7)

      final parser = BleMidiRxParser();
      var allMessages = <MidiMessage>[];

      // Notification 1: header(0x80) + timestamp(0x80) + F0 + data
      allMessages.addAll(parser.parse([0x80, 0x80, 0xF0, 0x01, 0x02, 0x03, 0x04]));
      expect(allMessages, isEmpty, reason: 'SysEx not yet complete after notification 1');

      // Notification 2: header(0x80) + continuation data (no F0, no F7)
      allMessages.addAll(parser.parse([0x80, 0x05, 0x06, 0x07]));
      expect(allMessages, isEmpty, reason: 'SysEx not yet complete after notification 2');

      // Notification 3: header(0x80) + data + timestamp(0x80) + F7
      allMessages.addAll(parser.parse([0x80, 0x08, 0x09, 0x0A, 0x80, 0xF7]));
      expect(allMessages, hasLength(1), reason: 'SysEx should be complete after notification 3');

      final sysEx = allMessages.first as MidiSysEx;
      expect(sysEx.data, [0xF0, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0xF7]);
    });

    test('single-notification SysEx', () {
      final parser = BleMidiRxParser();
      final messages = parser.parse([0x80, 0x80, 0xF0, 0x43, 0x58, 0x70, 0x80, 0xF7]);
      expect(messages, hasLength(1));
      final sysEx = messages.first as MidiSysEx;
      expect(sysEx.data, [0xF0, 0x43, 0x58, 0x70, 0xF7]);
    });

    test('CC message', () {
      final parser = BleMidiRxParser();
      // CC on channel 0: B0 23 48
      final messages = parser.parse([0x80, 0x80, 0xB0, 0x23, 0x48]);
      expect(messages, hasLength(1));
      final cc = messages.first as MidiCC;
      expect(cc.channel, 0);
      expect(cc.cc, 0x23);
      expect(cc.value, 0x48);
    });

    test('PC message', () {
      final parser = BleMidiRxParser();
      // PC on channel 0: C0 03
      final messages = parser.parse([0x80, 0x80, 0xC0, 0x03]);
      expect(messages, hasLength(1));
      final pc = messages.first as MidiPC;
      expect(pc.channel, 0);
      expect(pc.program, 3);
    });

    test('reset clears SysEx state', () {
      final parser = BleMidiRxParser();
      // Start a SysEx...
      parser.parse([0x80, 0x80, 0xF0, 0x01, 0x02]);
      // Reset.
      parser.reset();
      // Now send a complete SysEx — should work fresh.
      final messages = parser.parse([0x80, 0x80, 0xF0, 0x0A, 0x80, 0xF7]);
      expect(messages, hasLength(1));
      expect((messages.first as MidiSysEx).data, [0xF0, 0x0A, 0xF7]);
    });
  });

  // ═════════════════════════════════════════════════════════════════════════
  //  6. BLE-MIDI TX packetization
  // ═════════════════════════════════════════════════════════════════════════

  group('BLE-MIDI TX packetization', () {
    test('200-byte SysEx splits correctly at MTU 20', () {
      // Build a 200-byte SysEx: F0 + 198 body bytes + F7.
      final body = List.generate(198, (i) => i & 0x7F);
      final sysEx = [0xF0, ...body, 0xF7];
      expect(sysEx.length, 200);

      final packets = packetize(sysEx, mtu: 20);

      // Verify the first packet starts with [0x80, 0x80, 0xF0, ...].
      expect(packets.first[0], 0x80);
      expect(packets.first[1], 0x80);
      expect(packets.first[2], 0xF0);
      expect(packets.first.length, lessThanOrEqualTo(20));

      // Verify continuation packets start with [0x80, ...] (single header byte).
      for (var i = 1; i < packets.length - 1; i++) {
        expect(packets[i][0], 0x80);
        expect(packets[i].length, lessThanOrEqualTo(20));
      }

      // Verify the last packet ends with [0x80, 0xF7].
      final lastPacket = packets.last;
      expect(lastPacket[lastPacket.length - 1], 0xF7);
      expect(lastPacket[lastPacket.length - 2], 0x80);
      expect(lastPacket.length, lessThanOrEqualTo(20));

      // Every packet respects the MTU.
      for (final p in packets) {
        expect(p.length, lessThanOrEqualTo(20), reason: 'packet exceeds MTU');
      }

      // Reconstruct the original body by stripping headers.
      final reconstructed = <int>[];
      for (var pi = 0; pi < packets.length; pi++) {
        final p = packets[pi];
        if (pi == 0) {
          // First packet: skip [0x80, 0x80, F0], take body bytes.
          reconstructed.addAll(p.sublist(3));
        } else if (pi == packets.length - 1) {
          // Last packet: skip [0x80], take body until [0x80, F7].
          reconstructed.addAll(p.sublist(1, p.length - 2));
        } else {
          // Continuation: skip [0x80], take rest.
          reconstructed.addAll(p.sublist(1));
        }
      }
      expect(reconstructed, body,
          reason: 'reconstructed body must match original');
    });

    test('small SysEx fits in one packet', () {
      final sysEx = [0xF0, 0x43, 0x58, 0x70, 0x04, 0x02, 0x4E, 0x50, 0x00, 0xF7];
      final packets = packetize(sysEx, mtu: 20);
      expect(packets, hasLength(1));
      // Single packet: [0x80, 0x80, F0, body…, 0x80, F7]
      expect(packets.first.first, 0x80);
      expect(packets.first[1], 0x80);
      expect(packets.first[2], 0xF0);
      expect(packets.first.last, 0xF7);
      expect(packets.first[packets.first.length - 2], 0x80);
    });

    test('CC message is a single packet', () {
      final cc = [0xB0, 0x17, 0x60]; // CC 23 = 96
      final packets = packetize(cc, mtu: 20);
      expect(packets, hasLength(1));
      expect(packets.first, Uint8List.fromList([0x80, 0x80, 0xB0, 0x17, 0x60]));
    });

    test('PC message is a single packet', () {
      final pc = [0xC0, 0x03];
      final packets = packetize(pc, mtu: 20);
      expect(packets, hasLength(1));
      expect(packets.first, Uint8List.fromList([0x80, 0x80, 0xC0, 0x03]));
    });

    test('empty message returns nothing', () {
      expect(packetize([], mtu: 20), isEmpty);
    });

    test('mtu < 5 is rejected', () {
      expect(
        () => packetize([0xF0, 0x01, 0xF7], mtu: 4),
        throwsArgumentError,
      );
    });
  });

  // ═════════════════════════════════════════════════════════════════════════
  //  Additional edge-case tests
  // ═════════════════════════════════════════════════════════════════════════

  group('5×7 encoding', () {
    test('round-trip NLK1 magic', () {
      const nlk1 = 0x4E4C4B31;
      expect(decode5x7(encode5x7(nlk1)), nlk1);
    });

    test('round-trip 0xFFFFFFFF', () {
      expect(decode5x7(encode5x7(0xFFFFFFFF)), 0xFFFFFFFF);
    });

    test('round-trip 0', () {
      expect(decode5x7(encode5x7(0)), 0);
    });
  });

  group('CRC-32', () {
    test('known test vector: empty', () {
      expect(crc32([]), 0x00000000);
    });

    test('known test vector: "123456789"', () {
      // The standard CRC-32 of the ASCII string "123456789" is 0xCBF43926.
      final data = '123456789'.codeUnits;
      expect(crc32(data), 0xCBF43926);
    });
  });

  group('NS builders', () {
    test('buildNsOp1 produces valid N-family frame', () {
      final frame = buildNsOp1(0);
      expect(frame.first, 0xF0);
      expect(frame.last, 0xF7);
      // Contains 04 02 4E 53 (N + S).
      expect(frame.sublist(4, 8), [0x04, 0x02, 0x4E, 0x53]);
      // All inner bytes are ≤ 0x7F.
      for (var i = 1; i < frame.length - 1; i++) {
        expect(frame[i] & 0x80, 0, reason: 'byte $i = ${frame[i]}');
      }
    });

    test('buildNsOp1 rejects slot > 6', () {
      expect(() => buildNsOp1(7), throwsArgumentError);
    });

    test('buildNsOp2 produces valid frame', () {
      final preset = List.filled(128, 0x32);
      final frame = buildNsOp2(0, 0x12345678, 16, preset, 'Test Preset');
      expect(frame.first, 0xF0);
      expect(frame.last, 0xF7);
      expect(frame.sublist(4, 8), [0x04, 0x02, 0x4E, 0x53]);
      // All inner bytes are ≤ 0x7F.
      for (var i = 1; i < frame.length - 1; i++) {
        expect(frame[i] & 0x80, 0, reason: 'byte $i = ${frame[i]}');
      }
    });

    test('buildNsOp2 rejects wrong preset length', () {
      expect(
        () => buildNsOp2(0, 0, 16, List.filled(100, 0), 'Test'),
        throwsArgumentError,
      );
    });

    test('buildNsOp2 rejects invalid buffer size', () {
      expect(
        () => buildNsOp2(0, 0, 10, List.filled(128, 0), 'Test'),
        throwsArgumentError,
      );
    });
  });

  group('NF builder', () {
    test('buildNfRead produces valid frame', () {
      final frame = buildNfRead(0);
      expect(frame.first, 0xF0);
      expect(frame.last, 0xF7);
      expect(frame.sublist(4, 8), [0x04, 0x02, 0x4E, 0x46]);
    });

    test('buildNfRead rejects slot > 127', () {
      expect(() => buildNfRead(128), throwsArgumentError);
    });
  });
}
