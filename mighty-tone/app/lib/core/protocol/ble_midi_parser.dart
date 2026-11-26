/// BLE MIDI packet parser — strips header/timestamp bytes and reassembles
/// multi-packet SysEx messages.
///
/// A BLE MIDI packet: [header 0x80][timestamp 0x80][MIDI bytes…]
/// SysEx can span multiple packets (F0 … F7).
library;

import 'dart:async';
import 'dart:typed_data';

/// Strips BLE MIDI header/timestamp bytes and reassembles multi-packet SysEx.
///
/// A BLE MIDI packet: [header 0x80][timestamp 0x80][MIDI bytes...]
/// SysEx can span multiple packets (F0 ... F7).
class BleMidiParser {
  final _sysExBuffer = <int>[];
  bool _inSysEx = false;

  /// Stream of parsed (cc, value) pairs from Control Change messages.
  final onCC = StreamController<(int, int)>.broadcast();

  /// Stream of complete SysEx byte lists (F0 … F7 inclusive).
  final onSysEx = StreamController<List<int>>.broadcast();

  /// Stream of program numbers from Program Change messages.
  final onProgramChange = StreamController<int>.broadcast();

  /// Process one raw BLE MIDI packet.
  ///
  /// Strips the leading BLE-MIDI header byte (0x80) and optional timestamp
  /// byte (bit-7 set, bit-6 set) then dispatches recognised MIDI events to
  /// the appropriate stream.
  void process(Uint8List rawBle) {
    int i = 0;

    // Skip header byte (bit7=1, bit6=1).
    if (i < rawBle.length && (rawBle[i] & 0x80) != 0) i++;
    // Skip timestamp byte if present (also has bit7=1).
    if (i < rawBle.length && (rawBle[i] & 0x80) != 0) i++;

    while (i < rawBle.length) {
      final b = rawBle[i];

      if (_inSysEx) {
        if (b == 0xF7) {
          // End of SysEx.
          _sysExBuffer.add(0xF7);
          onSysEx.add(List.unmodifiable(_sysExBuffer));
          _sysExBuffer.clear();
          _inSysEx = false;
        } else if ((b & 0x80) == 0 || b == 0x80) {
          // SysEx continuation data byte or BLE inter-packet timestamp byte.
          if (b != 0x80) _sysExBuffer.add(b);
        } else {
          // Unexpected status byte — abandon incomplete SysEx.
          _sysExBuffer.clear();
          _inSysEx = false;
          // Fall through to process b as a new message on the next iteration.
          // (Don't increment i — reprocess this byte.)
          continue;
        }
      } else if (b == 0xF0) {
        // Start of SysEx.
        _inSysEx = true;
        _sysExBuffer.clear();
        _sysExBuffer.add(0xF0);
      } else if ((b & 0xF0) == 0xB0 && i + 2 < rawBle.length) {
        // Control Change: [0xB0 | ch][cc][value]
        onCC.add((rawBle[i + 1], rawBle[i + 2]));
        i += 2;
      } else if ((b & 0xF0) == 0xC0 && i + 1 < rawBle.length) {
        // Program Change: [0xC0 | ch][program]
        onProgramChange.add(rawBle[i + 1]);
        i += 1;
      }
      // All other status bytes and unrecognised messages are silently skipped.

      i++;
    }
  }

  /// Close all event streams and release resources.
  void dispose() {
    onCC.close();
    onSysEx.close();
    onProgramChange.close();
  }
}
