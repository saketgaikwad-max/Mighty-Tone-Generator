/// BLE-MIDI codec for the Space Tones app.
///
/// Pure Dart (SDK ≥ 3.2.0, no Flutter imports). Covers:
///
/// - **TX**: BLE-MIDI packetization (header bytes, MTU splitting, SysEx
///   continuation packets).
/// - **RX**: BLE-MIDI notification parsing — strips header/timestamp bytes,
///   handles running status, reassembles multi-notification SysEx.
/// - **pack7 / unpack7**: V5 N-family 7-bit encoding
///   (SPACE-PLATFORM-REFERENCE.md §1.6.4).
/// - **N-family message builders**: NP, NS, NG, NF with correct framing
///   (`F0 43 58 70 04 02 4E <letter> …`), nonce, CRC.
/// - **NR page reassembly**: V5 paged replies (§1.6.9).
///
/// Every builder returns a raw SysEx frame (`F0 … F7`); the TX side adds
/// BLE-MIDI header/timestamp bytes and splits by MTU.
library;

import 'dart:convert';
import 'dart:typed_data';

// ═══════════════════════════════════════════════════════════════════════════
//  CRC-32 (IEEE 802.3, poly 0xEDB88320, init/xorout 0xFFFFFFFF)
// ═══════════════════════════════════════════════════════════════════════════

/// Standard CRC-32 used by the V5 firmware for pack integrity checks.
int crc32(List<int> bytes) {
  var crc = 0xFFFFFFFF;
  for (final byte in bytes) {
    crc ^= byte & 0xFF;
    for (var bit = 0; bit < 8; bit++) {
      crc = (crc >>> 1) ^ ((crc & 1) != 0 ? 0xEDB88320 : 0);
    }
  }
  return (crc ^ 0xFFFFFFFF) & 0xFFFFFFFF;
}

// ═══════════════════════════════════════════════════════════════════════════
//  pack7 / unpack7 — sysex_codec.cpp §1.6.4
// ═══════════════════════════════════════════════════════════════════════════

/// Encode [data] into 7-bit MIDI-safe format.
///
/// For each group of up to 7 input bytes:
///   1. Emit one MSB byte where bit *i* carries bit 7 of input[i].
///   2. Emit each input byte with bit 7 cleared.
///
/// Output length = `n + ⌈n/7⌉`.
///
/// Reference: `sysex_codec.cpp pack7` in the V5 firmware source.
List<int> pack7(List<int> data) {
  if (data.isEmpty) return const [];
  final out = <int>[];
  for (var g = 0; g < data.length; g += 7) {
    final end = (g + 7 < data.length) ? g + 7 : data.length;
    var msb = 0;
    for (var i = g; i < end; i++) {
      if ((data[i] & 0x80) != 0) msb |= 1 << (i - g);
    }
    out.add(msb);
    for (var i = g; i < end; i++) {
      out.add(data[i] & 0x7F);
    }
  }
  return out;
}

/// Decode a pack7-encoded byte sequence back to raw bytes.
///
/// Inverse of [pack7]. Validates that all encoded bytes are ≤ 0x7F and that
/// the MSB byte of the last group does not use undefined high bits.
List<int> unpack7(List<int> packed) {
  if (packed.isEmpty) return const [];
  // Validate every byte is 7-bit.
  for (final b in packed) {
    if (b & 0x80 != 0) {
      throw const FormatException('pack7 input contains byte > 0x7F');
    }
  }
  final out = <int>[];
  var i = 0;
  while (i < packed.length) {
    final msb = packed[i++];
    var bit = 0;
    while (i < packed.length && bit < 7) {
      out.add(packed[i] | (((msb >> bit) & 1) << 7));
      i++;
      bit++;
    }
    // Validate: unused high bits in the last MSB byte must be zero.
    if (bit < 7 && (msb >> bit) != 0) {
      throw const FormatException('pack7 MSB byte has undefined high bits');
    }
  }
  return out;
}

// ═══════════════════════════════════════════════════════════════════════════
//  5×7-bit words (§1.6.4)
// ═══════════════════════════════════════════════════════════════════════════

/// Encode a u32 as 5 little-endian 7-bit bytes: `b[i] = (v >> 7*i) & 0x7F`.
List<int> encode5x7(int value) {
  if (value < 0 || value > 0xFFFFFFFF) {
    throw ArgumentError.value(value, 'value', 'must be an unsigned 32-bit value');
  }
  return [for (var i = 0; i < 5; i++) (value >> (7 * i)) & 0x7F];
}

/// Decode 5 little-endian 7-bit bytes into a u32. `b[4]` must be ≤ 15.
int decode5x7(List<int> b) {
  if (b.length != 5 || b.any((v) => v < 0 || v > 0x7F) || b[4] > 15) {
    throw const FormatException('Invalid 5×7-bit value');
  }
  var value = 0;
  for (var i = 0; i < 5; i++) {
    value |= b[i] << (7 * i);
  }
  return value;
}

// ═══════════════════════════════════════════════════════════════════════════
//  BLE-MIDI TX — packetization (§1.2)
// ═══════════════════════════════════════════════════════════════════════════
//
// BLE-MIDI framing (app → amp):
//   CC:    [0x80, 0x80, 0xB0, cc, vv]
//   PC:    [0x80, 0x80, 0xC0, pp]
//   SysEx: [0x80, 0x80, 0xF0, body…, 0x80, 0xF7]  (timestamp before F7)
//
// SysEx > MTU-3: split into MTU-sized BLE packets:
//   First packet:        [0x80, 0x80, 0xF0, body…]  (no F7)
//   Continuation packet: [0x80, body…]               (single header byte)
//   Final packet:        [0x80, body…, 0x80, 0xF7]   (timestamp before F7)

/// Default BLE-MIDI MTU payload size (conservative; real MTU may be larger).
const int kDefaultBleMidiMtu = 20;

/// Split a raw MIDI message into BLE-MIDI packets respecting [mtu] bytes max
/// per packet.
///
/// For non-SysEx messages (CC, PC, etc.) the result is a single packet with
/// a 2-byte header `[0x80, 0x80]` prepended.
///
/// For SysEx messages (`F0 … F7`), the BLE-MIDI spec requires:
/// - A `0x80` timestamp byte before the closing `F7`.
/// - If the message exceeds `mtu` bytes (after adding headers), it is split:
///   - First packet: `[0x80, 0x80, F0, body…]` (up to mtu bytes total).
///   - Continuation: `[0x80, body…]` (single header byte, no second 0x80).
///   - Final packet: `[0x80, body…, 0x80, F7]` (timestamp before F7).
List<Uint8List> packetize(List<int> message, {int mtu = kDefaultBleMidiMtu}) {
  if (mtu < 5) throw ArgumentError.value(mtu, 'mtu', 'must be >= 5');
  if (message.isEmpty) return const [];

  final isSysEx = message.first == 0xF0 && message.last == 0xF7;

  if (!isSysEx) {
    // Non-SysEx: single packet with 2-byte header.
    return [Uint8List.fromList([0x80, 0x80, ...message])];
  }

  // SysEx: body is everything between F0 and F7 (exclusive).
  final body = message.sublist(1, message.length - 1);

  // Try to fit in one packet: [0x80, 0x80, F0, body…, 0x80, F7]
  // Total = 2 (header) + 1 (F0) + body.length + 1 (timestamp) + 1 (F7)
  //       = body.length + 5
  final singlePacketSize = body.length + 5;
  if (singlePacketSize <= mtu) {
    return [
      Uint8List.fromList([0x80, 0x80, 0xF0, ...body, 0x80, 0xF7]),
    ];
  }

  // Multi-packet SysEx.
  final packets = <Uint8List>[];
  var offset = 0;

  // First packet: [0x80, 0x80, F0, body…] — 3 header bytes, rest is body.
  final firstBodyCapacity = mtu - 3; // 3 = header(2) + F0(1)
  final firstChunkEnd =
      (offset + firstBodyCapacity < body.length)
          ? offset + firstBodyCapacity
          : body.length;
  packets.add(
    Uint8List.fromList([0x80, 0x80, 0xF0, ...body.sublist(offset, firstChunkEnd)]),
  );
  offset = firstChunkEnd;

  // Middle and final continuation packets.
  while (offset < body.length) {
    final remaining = body.length - offset;
    // Final packet needs: [0x80, body…, 0x80, F7] = 1 + chunk + 2.
    // So final packet body capacity = mtu - 3.
    final isFinal = remaining <= mtu - 3;

    if (isFinal) {
      // Final packet: [0x80, remaining body…, 0x80, F7]
      packets.add(
        Uint8List.fromList([
          0x80,
          ...body.sublist(offset, offset + remaining),
          0x80,
          0xF7,
        ]),
      );
      offset += remaining;
    } else {
      // Continuation: [0x80, body…] — 1 header byte, rest is body.
      final contBodyCapacity = mtu - 1;
      final chunkEnd =
          (offset + contBodyCapacity < body.length)
              ? offset + contBodyCapacity
              : body.length;
      packets.add(
        Uint8List.fromList([0x80, ...body.sublist(offset, chunkEnd)]),
      );
      offset = chunkEnd;
    }
  }

  return packets;
}

// ═══════════════════════════════════════════════════════════════════════════
//  BLE-MIDI RX — notification parsing (§1.2)
// ═══════════════════════════════════════════════════════════════════════════

/// A parsed MIDI message emitted by the RX parser.
sealed class MidiMessage {}

/// Control Change: channel voice status 0xBn.
class MidiCC extends MidiMessage {
  final int channel;
  final int cc;
  final int value;
  MidiCC(this.channel, this.cc, this.value);
}

/// Program Change: channel voice status 0xCn.
class MidiPC extends MidiMessage {
  final int channel;
  final int program;
  MidiPC(this.channel, this.program);
}

/// Complete SysEx message, `F0 … F7` inclusive.
class MidiSysEx extends MidiMessage {
  final List<int> data;
  MidiSysEx(this.data);
}

/// BLE-MIDI RX parser.
///
/// Feed raw BLE notifications via [parse]; complete messages are returned
/// as a list. SysEx messages spanning multiple notifications are reassembled
/// internally.
///
/// Implements the BLE-MIDI 1.0 parsing rules:
/// - Each notification starts with 1 header byte (bit 7 set).
/// - Timestamp bytes have bit 7 set and appear before each new message.
/// - Running status: a data byte following a channel voice status reuses
///   the previous status.
/// - SysEx spans: first notification has F0 without F7; continuations have
///   no F0; the final notification has F7.
class BleMidiRxParser {
  final _sysExBuf = <int>[];
  bool _inSysEx = false;
  int _runningStatus = 0;

  /// Parse one raw BLE notification and return all complete messages found.
  List<MidiMessage> parse(List<int> notification) {
    if (notification.length < 2) return const [];
    final messages = <MidiMessage>[];
    var i = 0;

    // Skip the header byte (bit 7 set).
    if (notification[i] & 0x80 != 0) i++;
    if (i >= notification.length) return const [];

    // Optionally skip a timestamp byte (bit 7 set), unless it's a status.
    if (notification[i] & 0x80 != 0 && notification[i] != 0xF0 && notification[i] != 0xF7) {
      // This is either a timestamp byte or a status byte.
      // In BLE-MIDI, timestamps have bit7=1. Status bytes also have bit7=1.
      // If we're not in SysEx and this could be a timestamp before a status/data,
      // consume it as a timestamp.
      if (!_inSysEx) {
        i++; // consume timestamp
      }
    }

    while (i < notification.length) {
      final b = notification[i];

      if (_inSysEx) {
        // Inside a SysEx: collect data bytes, watch for F7 or abort.
        if (b == 0xF7) {
          _sysExBuf.add(0xF7);
          messages.add(MidiSysEx(List<int>.unmodifiable(_sysExBuf)));
          _sysExBuf.clear();
          _inSysEx = false;
          _runningStatus = 0;
          i++;
        } else if (b & 0x80 != 0) {
          // High-bit byte inside SysEx: could be a timestamp byte (0x80) or
          // a real status byte that aborts the SysEx.
          if (b == 0x80) {
            // Timestamp byte — skip it; the next byte might be F7 or data.
            i++;
          } else if (b >= 0x80 && b < 0xF0) {
            // A channel status byte inside SysEx = abort the SysEx.
            _sysExBuf.clear();
            _inSysEx = false;
            // Don't advance i — reprocess this byte as a new message.
            continue;
          } else if (b == 0xF0) {
            // Nested F0: restart the SysEx (shouldn't happen, but be safe).
            _sysExBuf.clear();
            _sysExBuf.add(0xF0);
            i++;
          } else {
            // Other system bytes (0xF1–0xF6, 0xF8–0xFF) — skip.
            i++;
          }
        } else {
          // Data byte (bit 7 clear): accumulate.
          _sysExBuf.add(b);
          i++;
        }
      } else if (b == 0xF0) {
        // Start of SysEx.
        _inSysEx = true;
        _sysExBuf.clear();
        _sysExBuf.add(0xF0);
        _runningStatus = 0;
        i++;
      } else if (b >= 0x80 && b <= 0xEF) {
        // Channel voice/mode status byte.
        final statusType = b & 0xF0;
        if (statusType == 0xB0 && i + 2 < notification.length) {
          // CC: [status, cc, value]
          _runningStatus = b;
          messages.add(MidiCC(b & 0x0F, notification[i + 1], notification[i + 2]));
          i += 3;
        } else if (statusType == 0xC0 && i + 1 < notification.length) {
          // PC: [status, program]
          _runningStatus = b;
          messages.add(MidiPC(b & 0x0F, notification[i + 1]));
          i += 2;
        } else {
          // Other status types — skip the status and expected data bytes.
          _runningStatus = b;
          i++;
        }
      } else if (b & 0x80 != 0) {
        // System common / realtime byte outside SysEx.
        // Could be a timestamp — skip it.
        i++;
      } else {
        // Data byte without a preceding status: running status.
        if (_runningStatus != 0) {
          final statusType = _runningStatus & 0xF0;
          if (statusType == 0xB0 && i + 1 < notification.length) {
            messages.add(
              MidiCC(_runningStatus & 0x0F, notification[i], notification[i + 1]),
            );
            i += 2;
          } else if (statusType == 0xC0) {
            messages.add(MidiPC(_runningStatus & 0x0F, notification[i]));
            i += 1;
          } else {
            i++; // skip unknown running-status data
          }
        } else {
          i++; // orphan data byte — skip
        }
      }
    }

    return messages;
  }

  /// Reset the parser state (e.g., on disconnect).
  void reset() {
    _sysExBuf.clear();
    _inSysEx = false;
    _runningStatus = 0;
  }
}

// ═══════════════════════════════════════════════════════════════════════════
//  N-family framing
// ═══════════════════════════════════════════════════════════════════════════

/// `F0 43 58 70 04 02 4E` — the fixed header for all V5 N-family SysEx.
const List<int> kNFamilyHeader = [0xF0, 0x43, 0x58, 0x70, 0x04, 0x02, 0x4E];

/// Build an N-family frame: `kNFamilyHeader + letter + body + F7`.
///
/// Enforces the firmware's `9 ≤ n ≤ 329` length check (n excludes F7) and
/// validates that every body byte is ≤ 0x7F.
List<int> _nFrame(int letter, List<int> body) {
  for (final b in body) {
    if (b < 0 || b > 0x7F) {
      throw ArgumentError('N-family body byte $b is not 7-bit');
    }
  }
  final frame = [...kNFamilyHeader, letter, ...body, 0xF7];
  final n = frame.length - 1; // length without F7
  if (n < 9 || n > 329) {
    throw ArgumentError('N-family frame length $n outside 9..329');
  }
  return frame;
}

/// Nonce source for N-family requests.
///
/// G / V / F / U carry a 14-bit nonce (`nL nH`, never both zero); NS carries
/// a non-zero u32.
class NamNonce {
  int _n14;
  int _n32;

  NamNonce({int? seed})
      : _n14 = (seed ?? DateTime.now().millisecondsSinceEpoch) % 16383,
        _n32 = (seed ?? DateTime.now().microsecondsSinceEpoch) & 0x7FFFFFFF;

  /// Next 14-bit nonce (1..16383).
  int next14() => _n14 = _n14 % 16383 + 1;

  /// Next non-zero 32-bit nonce.
  int next32() {
    _n32 = (_n32 + 1) & 0xFFFFFFFF;
    if (_n32 == 0) _n32 = 1;
    return _n32;
  }
}

// ═══════════════════════════════════════════════════════════════════════════
//  NP — status page read (§1.6.8)
// ═══════════════════════════════════════════════════════════════════════════

/// NP status page request: `F0 43 58 70 04 02 4E 50 <page> F7` (n=9).
///
/// `buildNpRead(0)` is the V5 probe; reply value is `0x4E4C4B31` ('NLK1').
List<int> buildNpRead(int page) {
  if (page < 0 || page > 127) {
    throw ArgumentError.value(page, 'page', 'must be 0..127');
  }
  return _nFrame(0x50 /* 'P' */, [page]);
}

// ═══════════════════════════════════════════════════════════════════════════
//  NS — persistent preset bank (§1.6.5)
// ═══════════════════════════════════════════════════════════════════════════
//
// Wire: F0 43 58 70 04 02 4E 53 01 pack7(NP01 request) F7
// NP01 request (LE): u32 'NP01' | u8 ver=1 | u8 op | u8 slot | u8 0 |
//                    u32 nonce | u16 len | u16 0 | body[len] | u32 crc32

const int _np01Magic = 0x3031504E; // 'NP01'

List<int> _nsFrame(int op, int slot, int nonce, List<int> body) {
  if (slot < 0 || slot > 6) {
    throw ArgumentError.value(slot, 'slot', 'must be 0..6');
  }
  if (nonce < 1 || nonce > 0xFFFFFFFF) {
    throw ArgumentError.value(nonce, 'nonce', 'must be a non-zero u32');
  }
  final raw = Uint8List(20 + body.length);
  final d = ByteData.sublistView(raw);
  d.setUint32(0, _np01Magic, Endian.little);
  raw[4] = 1; // version
  raw[5] = op;
  raw[6] = slot;
  // raw[7] = 0 (zero)
  d.setUint32(8, nonce, Endian.little);
  d.setUint16(12, body.length, Endian.little);
  // raw[14..15] = 0 (zero)
  raw.setRange(16, 16 + body.length, body);
  d.setUint32(
    raw.length - 4,
    crc32(raw.sublist(0, raw.length - 4)),
    Endian.little,
  );
  return _nFrame(0x53 /* 'S' */, [0x01, ...pack7(raw)]);
}

/// NS op1 (read slot header+effects): `letter='S', payload=[0x01, slot]`.
///
/// No side effects. Reply is 276 bytes unpacked, arrives NR-paged on BLE.
List<int> buildNsOp1(int slot) {
  return _nsFrame(1, slot, 1, const []);
}

/// NS op2 (save): persist the RAM active model + live preset + live FX A/B
/// into flash [slot].
///
/// [modelCrc]: CRC-32 of the active 8192-byte model slot (NP page 5).
/// [bufSize]: current global buffer samples (NP page 24 & 0xFF): 8, 16, or 32.
/// [presetBytes]: the exact live 128-byte preset (re-read with `0C`).
/// [name]: UTF-8, 1–63 bytes, no control characters.
List<int> buildNsOp2(
  int slot,
  int modelCrc,
  int bufSize,
  List<int> presetBytes,
  String name,
) {
  if (slot < 0 || slot > 6) {
    throw ArgumentError.value(slot, 'slot', 'must be 0..6');
  }
  if (modelCrc < 0 || modelCrc > 0xFFFFFFFF) {
    throw ArgumentError.value(modelCrc, 'modelCrc', 'must be a u32');
  }
  if (presetBytes.length != 128) {
    throw ArgumentError(
      'presetBytes must be 128 bytes, got ${presetBytes.length}',
    );
  }
  if (bufSize != 8 && bufSize != 16 && bufSize != 32) {
    throw ArgumentError.value(bufSize, 'bufSize', 'must be 8, 16 or 32');
  }
  final nameBytes = utf8.encode(name.trim());
  if (nameBytes.isEmpty ||
      nameBytes.length > 63 ||
      nameBytes.any((b) => b < 32 || b == 127)) {
    throw ArgumentError.value(
      name,
      'name',
      'must be 1–63 UTF-8 bytes without control characters',
    );
  }

  // SaveBody: 112 bytes
  //   [0..3]   model_crc (LE u32)
  //   [4..7]   preset_crc (LE u32)
  //   [8..11]  flags: listen-at-boot
  //   [12..15] buffer samples
  //   [16..47] sha256 (zeros — not provided here)
  //   [48..111] name (UTF-8, NUL-padded to 64 bytes)
  final body = Uint8List(112);
  final w = ByteData.sublistView(body);
  w.setUint32(0, modelCrc, Endian.little);
  w.setUint32(4, crc32(presetBytes), Endian.little);
  w.setUint32(8, 1, Endian.little); // listen-at-boot = true
  w.setUint32(12, bufSize, Endian.little);
  // sha256 left as zeros
  body.setRange(48, 48 + nameBytes.length, nameBytes);

  // Use a fresh nonce for saves (non-zero u32).
  final nonce = DateTime.now().microsecondsSinceEpoch & 0x7FFFFFFF;
  return _nsFrame(2, slot, nonce == 0 ? 1 : nonce, body);
}

// ═══════════════════════════════════════════════════════════════════════════
//  NG — NAM tone controls (§1.6.6)
// ═══════════════════════════════════════════════════════════════════════════

/// Inclusive maxima for `[gain, bass, mid, treble, mix, output]`.
/// gain≤96, bass≤24, mid≤24, treble≤24, mix≤100, out≤96.
const List<int> kNamToneMaxima = [96, 24, 24, 24, 100, 96];

/// NG read (read NAM controls): `letter='G', payload=[0x01, slot]`.
///
/// Reply is 22 bytes.
List<int> buildNgRead(int slot) {
  if (slot < 0 || slot > 127) {
    throw ArgumentError.value(slot, 'slot', 'must be 0..127');
  }
  // NG read: 4E 47 01 00 slot nL nH   (n=13, nonce=1)
  return _nFrame(0x47 /* 'G' */, [0x01, 0x00, slot, 0x01, 0x00]);
}

/// NG write (set NAM controls): 6 tone values + model CRC + active slot.
///
/// **Hard limits (§7 rule 2):** gain≤96, bass≤24, mid≤24, treble≤24,
/// mix≤100, out≤96. Any violation throws an [AssertionError].
///
/// Not persisted until NS op2.
List<int> buildNgWrite(
  int slot,
  int gain,
  int bass,
  int mid,
  int treble,
  int mix,
  int out,
  int modelCrc,
) {
  // Hard-limit assertions — these are non-negotiable firmware constraints.
  assert(gain >= 0 && gain <= 96, 'gain must be 0..96, got $gain');
  assert(bass >= 0 && bass <= 24, 'bass must be 0..24, got $bass');
  assert(mid >= 0 && mid <= 24, 'mid must be 0..24, got $mid');
  assert(treble >= 0 && treble <= 24, 'treble must be 0..24, got $treble');
  assert(mix >= 0 && mix <= 100, 'mix must be 0..100, got $mix');
  assert(out >= 0 && out <= 96, 'out must be 0..96, got $out');

  if (slot < 0 || slot > 6) {
    throw ArgumentError.value(slot, 'slot', 'must be 0..6');
  }
  if (modelCrc < 0 || modelCrc > 0xFFFFFFFF) {
    throw ArgumentError.value(modelCrc, 'modelCrc', 'must be a u32');
  }

  // NG write (n=25):
  //   4E 47 01 01 activeSlot nL nH 00 crc0..crc4 gain bass mid treble mix out
  return _nFrame(0x47 /* 'G' */, [
    0x01,
    0x01,
    slot,
    0x01,
    0x00,
    0x00,
    ...encode5x7(modelCrc),
    gain,
    bass,
    mid,
    treble,
    mix,
    out,
  ]);
}

// ═══════════════════════════════════════════════════════════════════════════
//  NF — FX A/B (§1.6.7)
// ═══════════════════════════════════════════════════════════════════════════

/// NF read (read live FX A/B config): `letter='F', payload=[0x01, slot]`.
///
/// Reply is 48 bytes.
List<int> buildNfRead(int slot) {
  if (slot < 0 || slot > 127) {
    throw ArgumentError.value(slot, 'slot', 'must be 0..127');
  }
  // NF read: 4E 46 01 00 slot nL nH   (n=13, nonce=1)
  return _nFrame(0x46 /* 'F' */, [0x01, 0x00, slot, 0x01, 0x00]);
}

// ═══════════════════════════════════════════════════════════════════════════
//  NR — BLE reply page reassembly (§1.6.9)
// ═══════════════════════════════════════════════════════════════════════════
//
// V5 replies > 64 bytes arrive as paged NR notifications:
//   F0 43 58 70 04 02 4E 52 01 genL genH idx pages sizeL sizeH <≤40 data> F7
//   (FF = 0xFF, inner = msg[9] .. msg[len-2])
//
// Reassembled payload = F0 + concat(data[0..pages-1])[0..size) + F7.

/// NR page frame prefix: `F0 43 58 70 04 02 4E 52 01` (the 'R' letter).
const List<int> _kNrPrefix = [0xF0, 0x43, 0x58, 0x70, 0x04, 0x02, 0x4E, 0x52, 0x01];

/// A single NR page parsed from a notification.
class _NrPage {
  final int generation;
  final int index;
  final int totalPages;
  final int totalSize;
  final List<int> data;
  _NrPage(this.generation, this.index, this.totalPages, this.totalSize, this.data);
}

/// Try to parse [frame] as an NR page. Returns null if it's not one.
_NrPage? _parseNrPage(List<int> frame) {
  if (frame.length < 16) return null;
  if (frame.last != 0xF7) return null;
  for (var i = 0; i < _kNrPrefix.length; i++) {
    if (frame[i] != _kNrPrefix[i]) return null;
  }
  // Validate 7-bit body bytes.
  for (var i = 1; i < frame.length - 1; i++) {
    if (frame[i] > 0x7F) return null;
  }

  final genL = frame[9];
  final genH = frame[10];
  final idx = frame[11];
  final pages = frame[12];
  final sizeL = frame[13];
  final sizeH = frame[14];
  final data = frame.sublist(15, frame.length - 1);

  if (data.length > 40 || idx >= pages || pages == 0) return null;

  return _NrPage(
    genL | (genH << 7),
    idx,
    pages,
    sizeL | (sizeH << 7),
    data,
  );
}

/// Reassembles multi-page NR replies.
///
/// Feed each received NR page frame via [addPage]. When all pages of a
/// generation arrive, the reassembled inner bytes are returned as the
/// original SysEx reply (`F0 + concat(data)[0..size) + F7`). Otherwise
/// returns `null`.
class NrReassembler {
  int? _generation;
  int? _totalPages;
  int? _totalSize;
  final Map<int, List<int>> _pages = {};

  /// Add a received NR page notification [nrFrame].
  ///
  /// Returns the complete reassembled bytes when all pages arrive, or `null`
  /// if still waiting for more pages.
  List<int>? addPage(List<int> nrFrame) {
    final page = _parseNrPage(nrFrame);
    if (page == null) return null;

    // If this is from a new generation, reset.
    if (_generation != null && page.generation != _generation) {
      reset();
    }

    _generation = page.generation;
    _totalPages = page.totalPages;
    _totalSize = page.totalSize;
    _pages[page.index] = page.data;

    if (_pages.length == _totalPages) {
      // All pages received — reassemble.
      final body = <int>[];
      for (var i = 0; i < _totalPages!; i++) {
        final chunk = _pages[i];
        if (chunk == null) {
          // Shouldn't happen since we checked length, but be safe.
          return null;
        }
        body.addAll(chunk);
      }
      // Trim to totalSize and wrap in F0…F7.
      final trimmed = body.length > _totalSize! ? body.sublist(0, _totalSize!) : body;
      final result = [0xF0, ...trimmed, 0xF7];
      reset();
      return result;
    }

    return null;
  }

  /// Reset the reassembler state.
  void reset() {
    _generation = null;
    _totalPages = null;
    _totalSize = null;
    _pages.clear();
  }
}
