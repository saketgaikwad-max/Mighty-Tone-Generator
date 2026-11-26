/// NAM-specific SysEx protocol and model transfer for NUX Mighty Space.
///
/// Pure Dart — no BLE or Flutter imports. Covers:
/// - V5 "N" family SysEx framing (SPACE-PLATFORM-REFERENCE.md §1.6.4–§1.6.10):
///   NP, NA, NB, NG, NV, NF, NU, NR, NS, NL, plus Plan A NC / NW
/// - NAM tone parameter encode / validate
/// - MPL1 binary transfer protocol (HELLO/BEGIN/DATA/COMMIT/ABORT/STATUS)
/// - CRC32 checksums
///
/// Every builder returns a raw SysEx frame (`F0 … F7`) without the BLE-MIDI
/// header/timestamp bytes; the BLE layer adds those.
library;

import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

// ═══════════════════════════════════════════════════════════════════════════
//  CRC32 (IEEE 802.3)
// ═══════════════════════════════════════════════════════════════════════════

/// CRC32 checksum using the standard IEEE polynomial 0xEDB88320.
int crc32(List<int> bytes) {
  var crc = 0xFFFFFFFF;
  for (final byte in bytes) {
    crc ^= byte;
    for (var bit = 0; bit < 8; bit++) {
      crc = (crc >>> 1) ^ ((crc & 1) != 0 ? 0xEDB88320 : 0);
    }
  }
  return (crc ^ 0xFFFFFFFF) & 0xFFFFFFFF;
}

// ═══════════════════════════════════════════════════════════════════════════
//  pack7 / unpack7 (sysex_codec.cpp §1.6.4)
// ═══════════════════════════════════════════════════════════════════════════

/// Encode [bytes] into 7-bit MIDI-safe format.
///
/// For each group of up to 7 input bytes:
///   - Emit one MSB byte where bit *i* = bit 7 of input[i].
///   - Then emit each input byte with bit 7 cleared.
///
/// Output length = `n + ⌈n/7⌉` bytes.
/// Any byte > 0x7F in the input is correctly encoded.
///
/// Reference: `sysex_codec.cpp pack7` in SPACE-PLATFORM-REFERENCE.md §1.6.4.
List<int> pack7(List<int> bytes) {
  final result = <int>[];
  for (var g = 0; g < bytes.length; g += 7) {
    final end = (g + 7).clamp(0, bytes.length);
    final group = bytes.sublist(g, end);
    var msb = 0;
    for (var i = 0; i < group.length; i++) {
      if ((group[i] & 0x80) != 0) msb |= 1 << i;
    }
    result.add(msb);
    for (final b in group) {
      result.add(b & 0x7F);
    }
  }
  return result;
}

/// Decode a pack7-encoded byte sequence back to raw bytes.
///
/// Input must be in groups: 1 MSB byte followed by 1–7 data bytes.
/// Each data byte's bit 7 is restored from the corresponding MSB bit.
///
/// Inverse of [pack7].
List<int> unpack7(List<int> encoded) {
  final result = <int>[];
  var i = 0;
  while (i < encoded.length) {
    final msb = encoded[i++];
    var bit = 0;
    while (i < encoded.length && bit < 7) {
      result.add(encoded[i++] | (((msb >> bit) & 1) << 7));
      bit++;
    }
  }
  return result;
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
    throw const FormatException('Invalid 5x7-bit value');
  }
  var value = 0;
  for (var i = 0; i < 5; i++) {
    value |= b[i] << (7 * i);
  }
  return value;
}

// ═══════════════════════════════════════════════════════════════════════════
//  N-family framing
// ═══════════════════════════════════════════════════════════════════════════

/// `F0 43 58 70 04 02 'N'` — command id 4 with msg[5] = 2 routes to the V5
/// N-family dispatcher.
const List<int> kNFamilyHeader = [0xF0, 0x43, 0x58, 0x70, 0x04, 0x02, 0x4E];

/// Version byte that follows the letter for L / S / G / V / F / U / R.
const int kNFamilyVersion = 0x01;

/// Letter (second command byte) of each V5 N-family command.
abstract final class NamCmd {
  /// NP — status page read.
  static const page = 0x50; // 'P'

  /// NA — arm / disarm listening.
  static const listen = 0x41; // 'A'

  /// NB — global output buffer size.
  static const buffer = 0x42; // 'B'

  /// NL — MPL1 model transfer.
  static const transfer = 0x4C; // 'L'

  /// NS — persistent preset bank (read / save / recall).
  static const preset = 0x53; // 'S'

  /// NG — NAM tone controls in the live preset.
  static const tone = 0x47; // 'G'

  /// NV — USB record level in the live preset.
  static const recordLevel = 0x56; // 'V'

  /// NF — FX A / FX B blocks.
  static const fx = 0x46; // 'F'

  /// NU — tuner.
  static const tuner = 0x55; // 'U'

  /// NR — BLE reply page fetch.
  static const replyPage = 0x52; // 'R'

  /// NC — Plan A: assign a light DSP algorithm to a slot.
  static const assignAlgo = 0x43; // 'C'

  /// NW — Plan A: set light DSP params for a slot.
  static const lightParams = 0x57; // 'W'
}

/// Builds `kNFamilyHeader + letter + body + F7` and enforces the firmware's
/// `9 ≤ n ≤ 329` length check (n excludes F7) and 7-bit body bytes.
Uint8List _nFrame(int letter, List<int> body) {
  for (final b in body) {
    if (b < 0 || b > 0x7F) {
      throw ArgumentError('N-family body byte $b is not 7-bit');
    }
  }
  final frame = Uint8List.fromList([...kNFamilyHeader, letter, ...body, 0xF7]);
  final n = frame.length - 1;
  if (n < 9 || n > 329) {
    throw ArgumentError('N-family frame length $n outside 9..329');
  }
  return frame;
}

bool _hasPrefix(List<int> raw, List<int> prefix) {
  if (raw.length < prefix.length) return false;
  for (var i = 0; i < prefix.length; i++) {
    if (raw[i] != prefix[i]) return false;
  }
  return true;
}

void _checkNonce14(int nonce) {
  if (nonce < 1 || nonce > 16383) {
    throw ArgumentError.value(nonce, 'nonce', 'must be 1..16383');
  }
}

/// Nonce source for N-family requests.
///
/// G / V / F / U carry a 14-bit nonce (`nL nH`, never both zero) that the
/// amp echoes back; NS carries a non-zero u32.
class NamNonce {
  int _n14;
  int _n32;

  NamNonce({int? seed})
      : _n14 = (seed ?? DateTime.now().millisecondsSinceEpoch) % 16383,
        _n32 = (seed ?? DateTime.now().microsecondsSinceEpoch) & 0x7FFFFFFF;

  /// Next 14-bit nonce, 1..16383.
  int next14() => _n14 = _n14 % 16383 + 1;

  /// Next non-zero 32-bit nonce.
  int next32() {
    _n32 = (_n32 + 1) & 0xFFFFFFFF;
    if (_n32 == 0) _n32 = 1;
    return _n32;
  }
}

// ═══════════════════════════════════════════════════════════════════════════
//  NAM tone parameters
// ═══════════════════════════════════════════════════════════════════════════

/// Inclusive maxima for `[gain, bass, mid, treble, mix, output]`.
const List<int> kNamToneMaxima = [96, 24, 24, 24, 100, 96];

/// Throws if [values] is not 6 in-range NAM tone controls.
///
/// Any out-of-range value makes the firmware revert all six to defaults.
void validateNamTone(List<int> values) {
  if (values.length != 6) {
    throw const FormatException('NAM tone requires 6 values');
  }
  for (var i = 0; i < 6; i++) {
    if (values[i] < 0 || values[i] > kNamToneMaxima[i]) {
      throw FormatException(
          'NAM tone value ${values[i]} at index $i exceeds ${kNamToneMaxima[i]}');
    }
  }
}

/// Tone parameters for the NAM amp slot (NG controls, §1.6.6).
class NamToneParams {
  /// Gain: 0-96.
  int gain;

  /// Bass: -12 to +12 dB, stored as 0-24 (value - 12 = dB).
  int bass;

  /// Mid: -12 to +12 dB, stored as 0-24 (value - 12 = dB).
  int mid;

  /// Treble: -12 to +12 dB, stored as 0-24 (value - 12 = dB).
  int treble;

  /// Dry/wet mix %, 0-100. 100 = full wet; at 50 half the signal is dry DI.
  int mix;

  /// NAM output level: 0-96. Not the preset master volume (p[84]).
  int output;

  NamToneParams({
    this.gain = 48,
    this.bass = 12,
    this.mid = 12,
    this.treble = 12,
    this.mix = 100,
    this.output = 48,
  });

  /// Bass in signed dB.
  double get bassDb => (bass - 12).toDouble();
  set bassDb(double db) => bass = (db + 12).round().clamp(0, 24);

  /// Mid in signed dB.
  double get midDb => (mid - 12).toDouble();
  set midDb(double db) => mid = (db + 12).round().clamp(0, 24);

  /// Treble in signed dB.
  double get trebleDb => (treble - 12).toDouble();
  set trebleDb(double db) => treble = (db + 12).round().clamp(0, 24);

  /// Neutral (flat, full wet) tone settings.
  factory NamToneParams.neutral() => NamToneParams();

  /// Encode as the 6 wire values `[gain, bass, mid, treble, mix, output]`.
  ///
  /// Throws [FormatException] if any value is out of range.
  List<int> encode() {
    final values = [gain, bass, mid, treble, mix, output];
    validateNamTone(values);
    return values;
  }

  /// Decode from 6 wire values. Throws [FormatException] if out of range.
  factory NamToneParams.decode(List<int> data) {
    validateNamTone(data);
    return NamToneParams(
      gain: data[0],
      bass: data[1],
      mid: data[2],
      treble: data[3],
      mix: data[4],
      output: data[5],
    );
  }
}

// ═══════════════════════════════════════════════════════════════════════════
//  NP / NA / NB — single-byte commands (n == 9, raw byte, no pack7)
// ═══════════════════════════════════════════════════════════════════════════

/// NP status page request: `F0 43 58 70 04 02 4E 50 <page> F7`.
///
/// `buildNpRequest(0)` is the V5 probe; the reply value is `0x4E4C4B31`.
Uint8List buildNpRequest(int page) {
  if (page < 0 || page > 127) {
    throw ArgumentError.value(page, 'page', 'must be 0..127');
  }
  return _nFrame(NamCmd.page, [page]);
}

/// Decoded NP reply.
typedef NpReply = ({int page, int error, int value});

/// Decode an NP reply: `F0 43 58 70 04 02 01 <page> <err> v0..v4 F7` (15 B).
///
/// Returns `null` if [raw] is not an NP reply.
NpReply? decodeNpReply(List<int> raw) {
  if (raw.length != 15 ||
      !_hasPrefix(raw, const [0xF0, 0x43, 0x58, 0x70, 0x04, 0x02, 0x01]) ||
      raw.last != 0xF7 ||
      raw.sublist(1, 14).any((v) => v > 0x7F) ||
      raw[13] > 15) {
    return null;
  }
  return (page: raw[7], error: raw[8], value: decode5x7(raw.sublist(9, 14)));
}

/// NA: arm (`true`) or disarm listening. No reply; confirm with NP page 23.
Uint8List buildNaListen(bool enabled) =>
    _nFrame(NamCmd.listen, [enabled ? 1 : 0]);

/// NB: set the global output buffer to 8, 16 or 32 samples. No reply;
/// confirm with NP page 24.
Uint8List buildNbBuffer(int samples) {
  if (samples != 8 && samples != 16 && samples != 32) {
    throw ArgumentError.value(samples, 'samples', 'must be 8, 16 or 32');
  }
  return _nFrame(NamCmd.buffer, [samples]);
}

// ═══════════════════════════════════════════════════════════════════════════
//  NG / NV / NF — live controls (raw 7-bit, nonce, model CRC as 5×7)
// ═══════════════════════════════════════════════════════════════════════════
//
// Read  (n=13): 4E <L> 01 op slot nL nH
// Write:        4E <L> 01 op activeSlot nL nH 00 crc0..crc4 <values>
// Reply: request bytes 0..12 echoed with [9] = op|0x40, [13] = error,
//        [14] = active slot (127 if none), values, F7.

Uint8List _controlRead(int letter, int op, int slot, int nonce) {
  _checkNonce14(nonce);
  return _nFrame(
      letter, [kNFamilyVersion, op, slot, nonce & 0x7F, nonce >> 7]);
}

Uint8List _controlWrite(
  int letter,
  int activeSlot,
  int modelCrc,
  List<int> values,
  int nonce,
) {
  if (activeSlot < 0 || activeSlot > 6) {
    throw ArgumentError.value(
        activeSlot, 'activeSlot', 'writes require the real active slot 0..6');
  }
  _checkNonce14(nonce);
  return _nFrame(letter, [
    kNFamilyVersion,
    0x01,
    activeSlot,
    nonce & 0x7F,
    nonce >> 7,
    0x00,
    ...encode5x7(modelCrc),
    ...values,
  ]);
}

/// Validates a G / V / F reply against its [request] and returns the value
/// bytes between [14] and F7.
List<int> _decodeControlReply(
    List<int> reply, List<int> request, int length, String what) {
  if (reply.length != length ||
      !_hasPrefix(reply, request.sublist(0, 9)) ||
      reply.last != 0xF7 ||
      reply.sublist(1, length - 1).any((v) => v > 0x7F) ||
      reply[9] != (request[9] | 0x40) ||
      reply[10] != request[10] ||
      reply[11] != request[11] ||
      reply[12] != request[12] ||
      !(reply[14] <= 6 || reply[14] == 127)) {
    throw FormatException('$what reply does not match the request');
  }
  if (reply[13] != 0) {
    throw StateError('$what rejected by the amp (error ${reply[13]})');
  }
  final values = reply.sublist(15, length - 1);
  if (request[9] == 1) {
    final sent = request.sublist(19, request.length - 1);
    if (reply[14] != request[10] || values.join(',') != sent.join(',')) {
      throw FormatException('$what readback did not match');
    }
  }
  return values;
}

/// NG read of the live NAM tone controls.
Uint8List buildNgRead({required int nonce}) =>
    _controlRead(NamCmd.tone, 0, 0, nonce);

/// NG write of the live NAM tone controls (n=25). Not persisted until NS op2.
///
/// [modelCrc] must equal NP page 5; [activeSlot] must equal NP page 25's
/// current slot.
Uint8List buildNgWrite({
  required int activeSlot,
  required int modelCrc,
  required NamToneParams params,
  required int nonce,
}) =>
    _controlWrite(NamCmd.tone, activeSlot, modelCrc, params.encode(), nonce);

/// Decode an NG reply (22 B) to [request].
NamToneParams decodeNgReply(List<int> reply, List<int> request) =>
    NamToneParams.decode(_decodeControlReply(reply, request, 22, 'NG'));

/// NV read of the live USB record level.
Uint8List buildNvRead({required int nonce}) =>
    _controlRead(NamCmd.recordLevel, 0, 0, nonce);

/// NV write of the USB record level 0..96 (n=20). Not persisted until NS op2.
Uint8List buildNvWrite({
  required int activeSlot,
  required int modelCrc,
  required int level,
  required int nonce,
}) {
  if (level < 0 || level > 96) {
    throw ArgumentError.value(level, 'level', 'must be 0..96');
  }
  return _controlWrite(
      NamCmd.recordLevel, activeSlot, modelCrc, [level], nonce);
}

/// Decode an NV reply (17 B) to [request]; returns the record level.
int decodeNvReply(List<int> reply, List<int> request) {
  final level = _decodeControlReply(reply, request, 17, 'NV').single;
  if (level > 96) throw const FormatException('Invalid USB record level');
  return level;
}

/// Throws if [config] is not a valid 32-byte FX A/B config (§1.6.7).
void validateFxConfig(List<int> config) {
  if (config.length != 32 || config[2] == config[18]) {
    throw const FormatException('Invalid FX config');
  }
  for (final i in const [0, 16]) {
    if (config[i] < 1 ||
        config[i] > 7 ||
        config[i + 1] > 1 ||
        config[i + 2] > 10 ||
        config[i + 3] > 24 ||
        config.sublist(i + 4, i + 10).any((v) => v < 0 || v > 100) ||
        config.sublist(i + 10, i + 16).any((v) => v != 0)) {
      throw const FormatException('Invalid FX config');
    }
  }
}

/// NF read. Omit [savedSlot] for the live config (op 0); pass 0..6 to read
/// that slot's saved config (op 2).
Uint8List buildNfRead({required int nonce, int? savedSlot}) {
  if (savedSlot != null && (savedSlot < 0 || savedSlot > 6)) {
    throw ArgumentError.value(savedSlot, 'savedSlot', 'must be 0..6');
  }
  return savedSlot == null
      ? _controlRead(NamCmd.fx, 0, 0, nonce)
      : _controlRead(NamCmd.fx, 2, savedSlot, nonce);
}

/// NF write of the live FX A/B config (n=51). Not persisted until NS op2.
Uint8List buildNfWrite({
  required int activeSlot,
  required int modelCrc,
  required List<int> config,
  required int nonce,
}) {
  validateFxConfig(config);
  return _controlWrite(NamCmd.fx, activeSlot, modelCrc, config, nonce);
}

/// Decode an NF reply (48 B) to [request]; returns the 32-byte config.
List<int> decodeNfReply(List<int> reply, List<int> request) {
  final config = _decodeControlReply(reply, request, 48, 'NF');
  validateFxConfig(config);
  return config;
}

// ═══════════════════════════════════════════════════════════════════════════
//  NU — tuner (§1.6.10)
// ═══════════════════════════════════════════════════════════════════════════

/// NU request: `4E 55 01 op page nL nH` (n=13).
///
/// op 0 stop, 1 start, 2 read page 0..15; op 3/4/5 compact start/read/stop
/// (page 0). Returns error 3 while listening is armed.
Uint8List buildNuRequest({required int op, int page = 0, required int nonce}) {
  if (op < 0 || op > 5) throw ArgumentError.value(op, 'op', 'must be 0..5');
  if (page < 0 || page > 15 || (op != 2 && page != 0)) {
    throw ArgumentError.value(page, 'page', 'must be 0..15 for op 2, else 0');
  }
  _checkNonce14(nonce);
  return _nFrame(
      NamCmd.tuner, [kNFamilyVersion, op, page, nonce & 0x7F, nonce >> 7]);
}

// ═══════════════════════════════════════════════════════════════════════════
//  NR — BLE reply paging (§1.6.9)
// ═══════════════════════════════════════════════════════════════════════════

/// One NR page: `4E 52 01 genL genH idx pages sizeL sizeH <≤40 data> F7`.
class NrPage {
  final int generation;
  final int index;
  final int pages;
  final int size;
  final List<int> data;

  const NrPage(this.generation, this.index, this.pages, this.size, this.data);
}

/// Decode an NR page frame. Returns `null` if [raw] is not one.
NrPage? decodeNrPage(List<int> raw) {
  if (raw.length < 16 ||
      !_hasPrefix(raw, [...kNFamilyHeader, NamCmd.replyPage, kNFamilyVersion]) ||
      raw.last != 0xF7 ||
      raw.sublist(1, raw.length - 1).any((v) => v > 0x7F)) {
    return null;
  }
  final data = raw.sublist(15, raw.length - 1);
  final page = NrPage(raw[9] | (raw[10] << 7), raw[11], raw[12],
      raw[13] | (raw[14] << 7), data);
  if (data.length > 40 || page.index >= page.pages) return null;
  return page;
}

/// NR fetch of page [index] for reply [generation] (n=12).
Uint8List buildNrFetch({required int generation, required int index}) {
  if (generation < 1 || generation > 16383) {
    throw ArgumentError.value(generation, 'generation', 'must be 1..16383');
  }
  if (index < 0 || index > 127) {
    throw ArgumentError.value(index, 'index', 'must be 0..127');
  }
  return _nFrame(NamCmd.replyPage,
      [kNFamilyVersion, generation & 0x7F, generation >> 7, index]);
}

/// Reassemble a paged reply as `F0 + concat(data)[0..size) + F7`.
///
/// [pages] must be every page of one generation, in any order.
Uint8List reassembleNrPages(List<NrPage> pages) {
  if (pages.isEmpty) throw const FormatException('No NR pages');
  final first = pages.first;
  final ordered = List<NrPage?>.filled(first.pages, null);
  for (final p in pages) {
    if (p.generation != first.generation ||
        p.pages != first.pages ||
        p.size != first.size) {
      throw const FormatException('Mixed NR generations');
    }
    ordered[p.index] = p;
  }
  if (ordered.any((p) => p == null)) {
    throw const FormatException('Missing NR page');
  }
  final body = [for (final p in ordered) ...p!.data];
  if (body.length < first.size) {
    throw const FormatException('Short NR reply');
  }
  return Uint8List.fromList([0xF0, ...body.sublist(0, first.size), 0xF7]);
}

// ═══════════════════════════════════════════════════════════════════════════
//  NS — persistent preset bank (§1.6.5)
// ═══════════════════════════════════════════════════════════════════════════
//
// Wire: F0 43 58 70 04 02 4E 53 01 pack7(NP01 request) F7
// NP01 request (LE): u32 'NP01' | u8 ver=1 | u8 op | u8 slot | u8 0 |
//                    u32 nonce | u16 len | u16 0 | body[len] | u32 crc32

const int _np01Magic = 0x3031504E; // 'NP01'
const int _npb1Magic = 0x3142504E; // 'NPB1' saved-record header

/// NS operation codes.
abstract final class NsOp {
  static const read = 1;
  static const save = 2;
  static const recall = 3;
}

Uint8List _nsFrame(int op, int slot, int nonce, List<int> body) {
  if (slot < 0 || slot > 6) {
    throw ArgumentError.value(slot, 'slot', 'must be 0..6');
  }
  if (nonce < 1 || nonce > 0xFFFFFFFF) {
    throw ArgumentError.value(nonce, 'nonce', 'must be a non-zero u32');
  }
  final raw = Uint8List(20 + body.length);
  final d = ByteData.sublistView(raw);
  d.setUint32(0, _np01Magic, Endian.little);
  raw[4] = 1;
  raw[5] = op;
  raw[6] = slot;
  d.setUint32(8, nonce, Endian.little);
  d.setUint16(12, body.length, Endian.little);
  raw.setRange(16, 16 + body.length, body);
  d.setUint32(raw.length - 4, crc32(raw.sublist(0, raw.length - 4)),
      Endian.little);
  return _nFrame(NamCmd.preset, [kNFamilyVersion, ...pack7(raw)]);
}

/// NS op1: read slot header, name and effects (no side effects).
Uint8List buildNsRead(int slot, {required int nonce}) =>
    _nsFrame(NsOp.read, slot, nonce, const []);

/// NS op3: recall a slot synchronously. An empty slot makes the amp silent.
Uint8List buildNsRecall(int slot, {required int nonce}) =>
    _nsFrame(NsOp.recall, slot, nonce, const []);

/// NS op2: persist the RAM active model + live preset + live FX A/B into
/// flash [slot]. This is the only save V5 recall reads back.
///
/// The firmware silently refuses the save unless:
/// - [modelCrc] == CRC32 of the active 8192-byte model slot (NP page 5),
/// - [livePreset] is the exact live 128-byte preset (read with `0x0C`),
/// - [bufferSamples] == the current global buffer (NP page 24 & 0xFF).
///
/// [name] is UTF-8, 1–63 bytes, no control characters. [modelSha256] is the
/// SHA-256 of the source `.nam` file (stored, not validated; zeros if null).
/// Audio gaps briefly while flash is erased and programmed.
Uint8List buildNsSave({
  required int slot,
  required int modelCrc,
  required List<int> livePreset,
  required int bufferSamples,
  required String name,
  required int nonce,
  List<int>? modelSha256,
  bool listenAtBoot = true,
}) {
  if (modelCrc < 0 || modelCrc > 0xFFFFFFFF) {
    throw ArgumentError.value(modelCrc, 'modelCrc', 'must be a u32');
  }
  if (livePreset.length != 128) {
    throw ArgumentError('livePreset must be 128 bytes, got ${livePreset.length}');
  }
  if (bufferSamples != 8 && bufferSamples != 16 && bufferSamples != 32) {
    throw ArgumentError.value(
        bufferSamples, 'bufferSamples', 'must be 8, 16 or 32');
  }
  if (modelSha256 != null && modelSha256.length != 32) {
    throw ArgumentError('modelSha256 must be 32 bytes');
  }
  final nameBytes = utf8.encode(name.trim());
  if (nameBytes.isEmpty ||
      nameBytes.length > 63 ||
      nameBytes.any((b) => b < 32 || b == 127)) {
    throw ArgumentError.value(
        name, 'name', 'must be 1–63 UTF-8 bytes without control characters');
  }

  final body = Uint8List(112);
  final w = ByteData.sublistView(body);
  w.setUint32(0, modelCrc, Endian.little);
  w.setUint32(4, crc32(livePreset), Endian.little);
  w.setUint32(8, listenAtBoot ? 1 : 0, Endian.little);
  w.setUint32(12, bufferSamples, Endian.little);
  if (modelSha256 != null) body.setRange(16, 48, modelSha256);
  body.setRange(48, 48 + nameBytes.length, nameBytes);
  return _nsFrame(NsOp.save, slot, nonce, body);
}

/// Decoded NS reply (276 B unpacked).
class NsReply {
  final int op;
  final int slot;

  /// 0 ok, 1 empty, 2 invalid, 3 io_error, 4 exhausted.
  final int error;

  /// Current slot, 255 = none.
  final int current;
  final int occupiedMask;

  /// Record bytes 0..255: NPB1 header (0..127) + 128-byte effects block.
  final Uint8List recordHeader;

  const NsReply(this.op, this.slot, this.error, this.current,
      this.occupiedMask, this.recordHeader);

  bool get occupied => (occupiedMask & (1 << slot)) != 0;

  /// The saved 128-byte preset, or `null` if the slot is empty.
  Uint8List? get effects => occupied ? recordHeader.sublist(128, 256) : null;

  /// The saved name, or `null` if the slot is empty or malformed.
  String? get name {
    if (!occupied ||
        ByteData.sublistView(recordHeader).getUint32(0, Endian.little) !=
            _npb1Magic) {
      return null;
    }
    final field = recordHeader.sublist(64, 128);
    final end = field.indexOf(0);
    if (end <= 0) return null;
    return utf8.decode(field.sublist(0, end), allowMalformed: true);
  }
}

/// Decode an NS reply frame (326 B, already reassembled from NR pages on BLE)
/// to a request sent with [op], [slot] and [nonce].
NsReply decodeNsReply(
  List<int> wire, {
  required int op,
  required int slot,
  required int nonce,
}) {
  if (wire.length != 326 ||
      !_hasPrefix(wire, [...kNFamilyHeader, NamCmd.preset, kNFamilyVersion]) ||
      wire.last != 0xF7 ||
      wire.sublist(9, wire.length - 1).any((v) => v > 0x7F)) {
    throw const FormatException('Not an NS reply');
  }
  final raw = Uint8List.fromList(unpack7(wire.sublist(9, wire.length - 1)));
  final r = ByteData.sublistView(raw);
  if (raw.length != 276 ||
      r.getUint32(0, Endian.little) != _np01Magic ||
      raw[4] != 1 ||
      raw[5] != (op | 0x80) ||
      raw[6] != slot ||
      r.getUint32(8, Endian.little) != nonce ||
      r.getUint16(12, Endian.little) != 256 ||
      !(raw[14] < 7 || raw[14] == 255) ||
      raw[15] > 127 ||
      r.getUint32(272, Endian.little) != crc32(raw.sublist(0, 272))) {
    throw const FormatException('NS reply does not match the request');
  }
  return NsReply(
      raw[5] & 0x7F, raw[6], raw[7], raw[14], raw[15], raw.sublist(16, 272));
}

// ═══════════════════════════════════════════════════════════════════════════
//  NL — MPL1 model transfer framing (§4.3)
// ═══════════════════════════════════════════════════════════════════════════

/// Wrap an encoded MPL1 packet: `F0 43 58 70 04 02 4E 4C 01 pack7(pkt) F7`.
///
/// A 256-byte DATA packet becomes the 330-byte V5 maximum frame.
Uint8List buildNlFrame(Uint8List mpl1Packet) =>
    _nFrame(NamCmd.transfer, [kNFamilyVersion, ...pack7(mpl1Packet)]);

/// Unwrap a 65-byte NL reply frame to its 48-byte MPL1 packet.
///
/// NL replies are never NR-paged.
Uint8List decodeNlReply(List<int> wire) {
  if (wire.length != 65 ||
      !_hasPrefix(wire, [...kNFamilyHeader, NamCmd.transfer, kNFamilyVersion]) ||
      wire.last != 0xF7 ||
      wire.sublist(9, 64).any((v) => v > 0x7F)) {
    throw const FormatException('Not an NL reply');
  }
  final raw = unpack7(wire.sublist(9, 64));
  if (raw.length != 48) throw const FormatException('Bad NL reply length');
  return Uint8List.fromList(raw);
}

/// [ModelTransport] that carries MPL1 packets inside NL SysEx frames.
///
/// [exchangeFrame] sends one raw SysEx frame and resolves with the reply
/// frame (BLE-MIDI header already stripped).
class NlSysExTransport implements ModelTransport {
  final Future<Uint8List> Function(Uint8List frame) exchangeFrame;

  NlSysExTransport(this.exchangeFrame);

  @override
  Future<Uint8List> exchange(Uint8List request) async =>
      decodeNlReply(await exchangeFrame(buildNlFrame(request)));
}

// ═══════════════════════════════════════════════════════════════════════════
//  NS op NC — assign DaisySP algorithm to a slot (Plan A firmware)
// ═══════════════════════════════════════════════════════════════════════════

/// Build an NS op NC SysEx to assign DaisySP algorithm [algoId] to [slotIndex].
///
/// [slotIndex] is 0–8 (the 9 reorderable amp slots).
/// [algoId] is the DaisySP algorithm ID:
///   0 = Stock (restore default), 1 = Tremolo, 2 = Phaser, 3 = AutoWah.
///
/// Firmware ACKs with: `F0 43 58 70 FF 4E 43 <slot> <algo> F7`
///
/// Wire (raw SysEx, no BLE-MIDI header), n=11:
/// ```
/// F0 43 58 70 04 02 4E 43 <pack7([slotIndex, algoId])> F7
/// ```
/// No version byte, nonce or CRC: `stock_chain_firmware.cpp` unpacks from
/// p[8] and silently drops slot > 8 or algo > 3, so both are range-checked.
Uint8List buildNsNc(int slotIndex, int algoId) {
  if (slotIndex < 0 || slotIndex > 8) {
    throw ArgumentError.value(slotIndex, 'slotIndex', 'must be 0..8');
  }
  if (algoId < 0 || algoId > 3) {
    throw ArgumentError.value(algoId, 'algoId', 'must be 0..3');
  }
  return _nFrame(NamCmd.assignAlgo, pack7([slotIndex, algoId]));
}

// ═══════════════════════════════════════════════════════════════════════════
//  NS op NW — set light DSP params for a slot (Plan A firmware)
// ═══════════════════════════════════════════════════════════════════════════

/// Build an NS op NW SysEx to set both DaisySP params for [slotIndex].
///
/// [slotIndex] is 0–8 (the 9 reorderable amp slots).
/// [p0Raw] and [p1Raw] are 7-bit values (0–127):
///   - Tremolo: p0=rate (×20/127 Hz), p1=depth (/127)
///   - Phaser:  p0=rate (×5/127 Hz),  p1=not used (send 0)
///   - AutoWah: p0=sensitivity (/127), p1=not used (send 0)
///
/// Wire (raw SysEx, no BLE-MIDI header):
/// ```
/// F0 43 58 70 04 02 4E 57 <pack7([slotIndex, p0Raw, p1Raw])> F7
/// ```
/// For values ≤ 0x7F, pack7([slot, p0, p1]) → `[0x00, slot, p0, p1]` (4 bytes),
/// giving a 13-byte total message (n=12). The firmware drops slot > 8.
Uint8List buildNsNw(int slotIndex, int p0Raw, int p1Raw) {
  if (slotIndex < 0 || slotIndex > 8) {
    throw ArgumentError.value(slotIndex, 'slotIndex', 'must be 0..8');
  }
  if (p0Raw < 0 || p0Raw > 127 || p1Raw < 0 || p1Raw > 127) {
    throw ArgumentError('NW params must be 0..127, got $p0Raw, $p1Raw');
  }
  return _nFrame(NamCmd.lightParams, pack7([slotIndex, p0Raw, p1Raw]));
}

// ═══════════════════════════════════════════════════════════════════════════
//  MPL1 binary transfer protocol
// ═══════════════════════════════════════════════════════════════════════════

/// MPL1 wire protocol operation codes.
abstract final class TransferOp {
  static const hello = 1;
  static const begin = 2;
  static const data = 3;
  static const commit = 4;
  static const abort = 5;
  static const status = 6;

  /// Reply flag: op | 0x80.
  static const replyMask = 0x80;
}

/// One MPL1 protocol packet.
///
/// Wire format (little-endian):
/// ```
/// [0..3]   magic   0x314C504D ("MPL1")
/// [4]      version 1
/// [5]      op
/// [6..7]   payload length (LE u16)
/// [8..11]  session id (LE u32)
/// [12..15] offset (LE u32)
/// [16..19] payload CRC32 (LE u32)
/// [20..23] header CRC32 (LE u32, over bytes 0-19)
/// [24..]   payload bytes
/// ```
class TransferPacket {
  static const _magic = 0x314C504D; // "MPL1" little-endian
  static const _headerSize = 24;
  static const _maxPayload = 256;

  final int op;
  final int session;
  final int offset;
  final Uint8List payload;

  TransferPacket(this.op, this.session, this.offset, List<int> payload)
      : payload = Uint8List.fromList(payload);

  /// Encode to wire bytes.
  Uint8List encode() {
    if (payload.length > _maxPayload) {
      throw const FormatException('Packet payload exceeds 256 bytes');
    }
    final bytes = Uint8List(_headerSize + payload.length);
    final header = ByteData.sublistView(bytes, 0, _headerSize);
    header.setUint32(0, _magic, Endian.little);
    header.setUint8(4, 1); // version
    header.setUint8(5, op);
    header.setUint16(6, payload.length, Endian.little);
    header.setUint32(8, session, Endian.little);
    header.setUint32(12, offset, Endian.little);
    header.setUint32(16, crc32(payload), Endian.little);
    header.setUint32(
        20, crc32(bytes.sublist(0, 20)), Endian.little);
    bytes.setAll(_headerSize, payload);
    return bytes;
  }

  /// Decode from wire bytes.
  factory TransferPacket.decode(Uint8List bytes) {
    if (bytes.length < _headerSize || bytes.length > _headerSize + _maxPayload) {
      throw const FormatException('Bad packet size');
    }
    final b = ByteData.sublistView(bytes);
    final length = b.getUint16(6, Endian.little);

    if (b.getUint32(0, Endian.little) != _magic ||
        b.getUint8(4) != 1 ||
        bytes.length != _headerSize + length ||
        b.getUint32(20, Endian.little) != crc32(bytes.sublist(0, 20)) ||
        b.getUint32(16, Endian.little) != crc32(bytes.sublist(_headerSize))) {
      throw const FormatException('Bad protocol header or checksum');
    }

    return TransferPacket(
      b.getUint8(5),
      b.getUint32(8, Endian.little),
      b.getUint32(12, Endian.little),
      bytes.sublist(_headerSize),
    );
  }
}

/// Helper: encode a list of uint32 values as little-endian bytes.
Uint8List wordsToBytes(List<int> values) {
  final b = ByteData(values.length * 4);
  for (var i = 0; i < values.length; i++) {
    b.setUint32(i * 4, values[i], Endian.little);
  }
  return b.buffer.asUint8List();
}

// ═══════════════════════════════════════════════════════════════════════════
//  Model transfer abstraction
// ═══════════════════════════════════════════════════════════════════════════

/// Transport contract for the MPL1 binary transfer protocol.
///
/// Implementations send a packet and receive the reply over whatever
/// physical channel is available (BLE SysEx, USB HID, simulator, etc.).
abstract interface class ModelTransport {
  Future<Uint8List> exchange(Uint8List request);
}

/// Progress callback: (bytesTransferred, totalBytes).
typedef TransferProgress = void Function(int sent, int total);

/// Cancellation check: return `true` to abort the transfer.
typedef TransferCanceled = bool Function();

/// NAM model slot configuration.
abstract final class ModelSlot {
  /// Expected slot size in bytes.
  static const slotBytes = 8192;

  /// Maximum chunk size per DATA packet.
  static const chunkSize = 256;

  /// Number of model weight entries.
  static const weightCount = 1871;
}

/// Client for the MPL1 chunked model transfer protocol.
///
/// Ported from mighty-nam `protocol.dart`. Uploads a model slot
/// (8192 bytes) to the device using HELLO/BEGIN/DATA/COMMIT with
/// CRC32 verification at each step.
class ModelTransferClient {
  final ModelTransport transport;

  ModelTransferClient(this.transport);

  /// Exchange a packet with bounded retries.
  ///
  /// BEGIN, identical DATA, and COMMIT are idempotent, so retries are
  /// safe for transient transport failures.
  Future<TransferPacket> _request(TransferPacket packet) async {
    for (var attempt = 0;; attempt++) {
      try {
        final reply = TransferPacket.decode(
          await transport
              .exchange(packet.encode())
              .timeout(const Duration(seconds: 2)),
        );
        if (reply.op != (packet.op | TransferOp.replyMask) ||
            reply.session != packet.session ||
            reply.payload.length != 24) {
          throw const FormatException('Wrong transfer reply');
        }
        final status = ByteData.sublistView(reply.payload)
            .getUint32(0, Endian.little);
        if (status != 0) {
          throw StateError('Receiver rejected transfer (status $status)');
        }
        return reply;
      } on FormatException {
        rethrow;
      } on StateError {
        rethrow;
      } catch (_) {
        if (attempt >= 2) rethrow;
      }
    }
  }

  /// Upload a model slot to the device.
  ///
  /// [slotBytes] must be exactly [ModelSlot.slotBytes] (8192) bytes.
  /// [checksum] is the expected CRC32 of the slot.
  ///
  /// Returns the CRC32 of the committed slot on success.
  ///
  /// Throws [StateError] if the device rejects the transfer or the
  /// committed checksum does not match.
  Future<int> upload(
    Uint8List slotBytes,
    int checksum, {
    TransferProgress? progress,
    TransferCanceled? canceled,
    int? sessionId,
  }) async {
    if (slotBytes.length != ModelSlot.slotBytes) {
      throw ArgumentError(
        'Slot must be ${ModelSlot.slotBytes} bytes, '
        'got ${slotBytes.length}',
      );
    }

    // 1. HELLO — verify device capabilities.
    final info = await _request(TransferPacket(TransferOp.hello, 0, 0, []));
    final caps = ByteData.sublistView(info.payload);
    if (caps.getUint32(12, Endian.little) != ModelSlot.slotBytes ||
        caps.getUint32(16, Endian.little) != ModelSlot.chunkSize ||
        caps.getUint32(20, Endian.little) != 3) {
      throw StateError('Requires custom A2 Lite RAM receiver v1');
    }

    // 2. Generate session ID.
    final session =
        sessionId ?? Random.secure().nextInt(0x7FFFFFFE) + 1;
    if (session <= 0 || session > 0xFFFFFFFF) {
      throw ArgumentError('Nonzero session required');
    }

    bool didBegin = false;
    try {
      // 3. BEGIN — declare transfer size and expected checksum.
      await _request(TransferPacket(
        TransferOp.begin,
        session,
        0,
        wordsToBytes([ModelSlot.slotBytes, checksum]),
      ));
      didBegin = true;

      // 4. DATA — send chunks of up to 256 bytes.
      for (var offset = 0; offset < slotBytes.length; offset += ModelSlot.chunkSize) {
        if (canceled?.call() ?? false) {
          throw StateError('Transfer canceled');
        }
        final end = min(offset + ModelSlot.chunkSize, slotBytes.length);
        final reply = await _request(TransferPacket(
          TransferOp.data,
          session,
          offset,
          slotBytes.sublist(offset, end),
        ));
        final acked = ByteData.sublistView(reply.payload)
            .getUint32(4, Endian.little);
        if (acked != end) {
          throw StateError('Unexpected transfer offset');
        }
        progress?.call(end, slotBytes.length);
      }

      // 5. COMMIT — finalize and verify.
      if (canceled?.call() ?? false) {
        throw StateError('Transfer canceled');
      }
      final reply = await _request(
        TransferPacket(TransferOp.commit, session, 0, []),
      );
      final committed = ByteData.sublistView(reply.payload)
          .getUint32(8, Endian.little);
      if (committed != checksum) {
        throw StateError('Committed checksum differs');
      }

      return committed;
    } catch (_) {
      // On any failure, attempt to ABORT the session.
      if (didBegin) {
        try {
          await _request(
            TransferPacket(TransferOp.abort, session, 0, []),
          );
        } catch (_) {
          // Preserve the original failure.
        }
      }
      rethrow;
    }
  }
}

// ═══════════════════════════════════════════════════════════════════════════
//  Simulated transport (for testing)
// ═══════════════════════════════════════════════════════════════════════════

/// In-memory simulated plug that validates the MPL1 protocol.
///
/// Useful for testing the transfer client without a physical device.
/// Ported from mighty-nam `SimulatedPlug`.
class SimulatedTransport implements ModelTransport {
  Uint8List? _active;
  Uint8List? _staging;
  int _session = 0;
  int _received = 0;
  int _expected = 0;
  int _committed = 0;

  /// The currently active (committed) model slot, or null.
  Uint8List? get activeSlot =>
      _active == null ? null : Uint8List.fromList(_active!);

  /// Reset all state.
  void reset() {
    _active = _staging = null;
    _session = _received = _expected = _committed = 0;
  }

  @override
  Future<Uint8List> exchange(Uint8List bytes) async {
    final p = TransferPacket.decode(bytes);
    var result = 0;

    switch (p.op) {
      case TransferOp.hello:
        if (p.session != 0 || p.offset != 0 || p.payload.isNotEmpty) result = 1;
      case TransferOp.begin:
        if (p.payload.length != 8 || p.offset != 0 || p.session == 0) {
          result = 1;
          break;
        }
        final b = ByteData.sublistView(p.payload);
        if (b.getUint32(0, Endian.little) != ModelSlot.slotBytes) {
          result = 3;
          break;
        }
        if (_staging != null) {
          if (_session != p.session ||
              _expected != b.getUint32(4, Endian.little)) {
            result = 4;
          }
        } else if (p.session == _committed) {
          result = 4;
        } else {
          _session = p.session;
          _received = 0;
          _expected = b.getUint32(4, Endian.little);
          _staging = Uint8List(ModelSlot.slotBytes);
        }
      case TransferOp.data:
        if (_staging == null || p.session != _session) {
          result = 2;
          break;
        }
        if (p.payload.isEmpty ||
            p.offset > ModelSlot.slotBytes ||
            p.payload.length > ModelSlot.slotBytes - p.offset) {
          result = 3;
          break;
        }
        if (p.offset < _received) {
          // Retransmitted chunk — verify identity.
          if (p.offset + p.payload.length > _received) {
            result = 4;
            break;
          }
          for (var i = 0; i < p.payload.length; i++) {
            if (_staging![p.offset + i] != p.payload[i]) result = 4;
          }
        } else if (p.offset != _received) {
          result = 4;
        } else {
          _staging!.setRange(p.offset, p.offset + p.payload.length, p.payload);
          _received += p.payload.length;
        }
      case TransferOp.commit:
        if (p.payload.isNotEmpty || p.offset != 0 || p.session == 0) {
          result = 1;
          break;
        }
        if (_staging == null && _committed == p.session) break;
        if (_staging == null || p.session != _session) {
          result = 2;
          break;
        }
        if (_received != ModelSlot.slotBytes) {
          result = 6;
          break;
        }
        if (crc32(_staging!) != _expected) {
          result = 5;
          break;
        }
        _active = _staging;
        _staging = null;
        _committed = p.session;
      case TransferOp.abort:
        if (p.payload.isNotEmpty || p.offset != 0 || p.session == 0) {
          result = 1;
          break;
        }
        if (p.session != _session) {
          result = 2;
          break;
        }
        _staging = null;
        _received = 0;
      case TransferOp.status:
        if (p.payload.isNotEmpty || p.offset != 0 || p.session != _session) {
          result = 2;
        }
    }

    return TransferPacket(
      p.op | TransferOp.replyMask,
      p.session,
      0,
      wordsToBytes([
        result,
        _received,
        _active == null ? 0 : crc32(_active!),
        ModelSlot.slotBytes,
        ModelSlot.chunkSize,
        3,
      ]),
    ).encode();
  }
}
