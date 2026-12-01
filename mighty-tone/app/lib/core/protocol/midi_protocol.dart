/// Standard MIDI and NUX SysEx protocol for the Mighty Space.
///
/// Pure Dart — no BLE imports. Builds and parses MIDI CC, Program Change,
/// and SysEx messages using the NUX Plug Pro wire format.
///
/// Bridge helpers ([encodePreset], [decodePreset], [sendCC], [parseSysEx])
/// connect this layer to the [Preset] model in `lib/core/models/`.
library;

import 'dart:typed_data';

import '../models/preset.dart';

// ═══════════════════════════════════════════════════════════════════════════
//  MIDI message values
// ═══════════════════════════════════════════════════════════════════════════

/// Core MIDI status bytes.
abstract final class Midi {
  static const controlChange = 0xB0;
  static const programChange = 0xC0;
  static const sysExStart = 0xF0;
  static const sysExEnd = 0xF7;

  /// BLE MIDI header bytes (timestamp padding).
  static const bleHeader = [0x80, 0x80];
}

// ═══════════════════════════════════════════════════════════════════════════
//  NUX SysEx constants
// ═══════════════════════════════════════════════════════════════════════════

/// NUX manufacturer SysEx prefix: F0 43 58
abstract final class NuxSysEx {
  static const manufacturerId1 = 0x43;
  static const manufacturerId2 = 0x58;
}

/// SysEx privacy / access level.
abstract final class SysExPrivacy {
  static const public_ = 0x00;
  static const publicReply = 0x10;
  static const rdCtrl = 0x20;
  static const irCtrl = 0x30;
  static const private_ = 0x70;
}

/// SysEx message types.
abstract final class SysExMsg {
  static const bpm = 0x03;
  static const swapPreset = 0x06;
  static const irName = 0x09;
  static const preset = 0x0B;
  static const currentPreset = 0x0C;
  static const moduleLink = 0x0D;
  static const midiCC = 0x0F;
  static const cabData = 0x10;
  static const presetName = 0x12;
  static const systemSet = 0x14;
  static const currentState = 0x15;
  static const loop = 0x18;
  static const drum = 0x19;
  static const btSet = 0x1B;
  static const spkSet = 0x1C;
  static const tunerSettings = 0x6F;
  static const specCmd = 0x75;
  static const sendCmd = 0x7E;
}

/// SysEx direction flags.
abstract final class SysExDir {
  static const get_ = 0;
  static const set_ = 1;
  static const req = 2;
  static const ack = 3;
  static const cmd = 4;
}

/// System control commands sent via [SysExMsg.specCmd].
abstract final class SysCtrl {
  static const resetAll = 50;
  static const battery = 66;
  static const auxEqSave = 68;
  static const speakerEqSave = 69;
}

// ═══════════════════════════════════════════════════════════════════════════
//  MIDI CC map — Mighty Space / Plug Pro (CC 0-123)
// ═══════════════════════════════════════════════════════════════════════════

/// All known MIDI CC numbers for the NUX Mighty Plug Pro / Mighty Space.
///
/// Slot header CCs (0-10) select the effect type (lower 6 bits) and
/// enabled state (bit 6). Parameter CCs carry 0-127 values.
abstract final class CC {
  // -- Slot effect-type selectors (CC 0-10) --------------------------------
  static const wahType = 0;
  static const compType = 1;
  static const efxType = 2;
  static const ampType = 3;
  static const eqType = 4;
  static const gateType = 5;
  static const modType = 6;
  static const delayType = 7;
  static const reverbType = 8;
  static const cabType = 9;
  static const srType = 10; // send/return

  // -- Tuner ---------------------------------------------------------------
  static const tunerState = 11;
  static const tunerNote = 12;

  // -- Compressor parameters -----------------------------------------------
  static const compPara1 = 13;
  static const compPara2 = 14;
  static const compPara3 = 15;
  static const compPara4 = 16;

  // -- EFX parameters ------------------------------------------------------
  static const efxPara1 = 17;
  static const efxPara2 = 18;
  static const efxPara3 = 19;
  static const efxPara4 = 20;
  static const efxPara5 = 21;
  static const efxPara6 = 22;

  // -- Amp parameters (stock amp names → V5 NAM names) ---------------------
  // SPACE-PLATFORM-REFERENCE §1.7 is authoritative for both stock and NAM.
  static const ampPara1 = 23; // stock: gain       · V5 NAM: input gain (0–96)
  static const ampPara2 = 24; // stock: level/mstr · V5 NAM: bass (0–100, 50=flat on r24+)
  static const ampPara3 = 25; // stock: bass       · V5 NAM: mid  (0–100)
  static const ampPara4 = 26; // stock: mid        · V5 NAM: treble (0–100)
  static const ampPara5 = 27; // stock: treble     · V5 NAM: mix % (keep 100; NEVER send from faders)
  static const ampPara6 = 28; // stock: presence   · V5 NAM: output (0–96)
  static const ampPara7 = 29; // stock: master     · V5 NAM: NEVER SEND (corrupts preset round-trip)
  static const ampPara8 = 30; // stock: bright     · V5 NAM: NEVER SEND

  // -- EQ parameters -------------------------------------------------------
  static const eqPara1 = 31;
  static const eqPara2 = 32;
  static const eqPara3 = 33;
  static const eqPara4 = 34;
  static const eqPara5 = 35;
  static const eqPara6 = 36;
  static const eqPara7 = 37;
  static const eqPara8 = 38;
  static const eqPara9 = 39;
  static const eqPara10 = 40;
  static const eqPara11 = 41;
  static const eqPara12 = 42;

  // -- Noise Gate parameters -----------------------------------------------
  static const gatePara1 = 43;
  static const gatePara2 = 44;
  static const gatePara3 = 45;
  static const gatePara4 = 46;

  // -- Modulation parameters -----------------------------------------------
  static const modPara1 = 47;
  static const modPara2 = 48;
  static const modPara3 = 49;
  static const modPara4 = 50;
  static const modPara5 = 51;
  static const modPara6 = 52;

  // -- Delay parameters ----------------------------------------------------
  static const delayPara1 = 53;
  static const delayPara2 = 54;
  static const delayPara3 = 55;
  static const delayPara4 = 56;
  static const delayPara5 = 57;
  static const delayPara6 = 58;
  static const delayPara7 = 59;
  static const delayPara8 = 60;

  // -- Reverb parameters ---------------------------------------------------
  static const reverbPara1 = 61;
  static const reverbPara2 = 62;
  static const reverbPara3 = 63;
  static const reverbPara4 = 64;

  // -- Cabinet parameters --------------------------------------------------
  static const cabPara1 = 65;
  static const cabPara2 = 66;
  static const cabPara3 = 67;
  static const cabPara4 = 68;
  static const cabPara5 = 69;
  static const cabPara6 = 70;

  // -- Tuner (cont.) -------------------------------------------------------
  static const tunerString = 71;
  static const tunerCent = 72;

  // -- Global --------------------------------------------------------------
  static const master = 73; // patch output level
  static const mSelect = 74;
  static const pedal = 75;
  static const scene = 76;

  // -- Drums ---------------------------------------------------------------
  static const drumEnable = 77;
  static const drumType = 78;
  static const drumLevel = 79;

  // -- Looper --------------------------------------------------------------
  static const loopLevel = 80;
  static const loopState = 81;

  // -- Bluetooth EQ --------------------------------------------------------
  static const auxEqEnable = 82;
  static const presetRange = 83; // active-channel bitfield

  // -- Mic -----------------------------------------------------------------
  static const micVolume = 84;
  static const micMute = 85;

  // -- USB routing ---------------------------------------------------------
  static const usbRecLevel = 86;
  static const usbPlayback = 87;
  static const usbAudioMode = 88;
  static const usbDryWet = 89;

  // -- Aux / Bluetooth -----------------------------------------------------
  static const auxMute = 90;
  static const auxPhase = 91;
  static const auxBand1 = 92;
  static const auxBand2 = 93;
  static const auxBand3 = 94;
  static const auxBand4 = 95;
  static const auxBand5 = 96;
  static const auxBand6 = 97;
  static const auxBand7 = 98;
  static const auxBand8 = 99;
  static const auxBand9 = 100;
  static const auxBand10 = 101;
  static const auxBand11 = 102;
  static const auxBand12 = 103;

  // -- Drum EQ -------------------------------------------------------------
  static const drumBass = 104;
  static const drumMiddle = 105;
  static const drumTreble = 106;

  // -- Looper (cont.) ------------------------------------------------------
  static const loopAutoRecord = 107;

  // -- Mic noise reduction -------------------------------------------------
  static const nrEnable = 108;
  static const nrSens = 109;
  static const nrDecay = 110;

  // -- Speaker EQ ----------------------------------------------------------
  static const spkEqGroup = 111;
  static const spkEqVol = 112;
  static const spkEq1 = 113;
  static const spkEq2 = 114;
  static const spkEq3 = 115;
  static const spkEq4 = 116;
  static const spkEq5 = 117;
  static const spkEq6 = 118;
  static const spkEq7 = 119;
  static const spkEq8 = 120;
  static const spkEq9 = 121;
  static const spkEq10 = 122;
  static const spkEq11 = 123;
}

// ═══════════════════════════════════════════════════════════════════════════
//  125-byte preset data indices (Plug Pro / Mighty Space format)
// ═══════════════════════════════════════════════════════════════════════════

/// Byte positions inside the 125-byte preset blob received over SysEx.
abstract final class PresetIndex {
  // Slot headers (effect type + enable bits)
  static const wahHead = 0;
  static const compHead = 1;
  static const efxHead = 2;
  static const ampHead = 3;
  static const eqHead = 4;
  static const gateHead = 5;
  static const modHead = 6;
  static const delayHead = 7;
  static const reverbHead = 8;
  static const cabHead = 9;
  static const srHead = 10;

  // Wah
  static const wahCount = 11;
  static const wahPara1 = 12;
  static const wahPara2 = 13;

  // Compressor
  static const compCount = 14;
  static const compPara1 = 15;
  static const compPara2 = 16;
  static const compPara3 = 17;
  static const compPara4 = 18;

  // EFX
  static const efxCount = 19;
  static const efxPara1 = 20;
  static const efxPara2 = 21;
  static const efxPara3 = 22;
  static const efxPara4 = 23;
  static const efxPara5 = 24;
  static const efxPara6 = 25;

  // Amp
  static const ampCount = 26;
  static const ampPara1 = 27;
  static const ampPara2 = 28;
  static const ampPara3 = 29;
  static const ampPara4 = 30;
  static const ampPara5 = 31;
  static const ampPara6 = 32;
  static const ampPara7 = 33;
  static const ampPara8 = 34;

  // EQ
  static const eqCount = 35;
  static const eqPara1 = 36;
  static const eqPara2 = 37;
  static const eqPara3 = 38;
  static const eqPara4 = 39;
  static const eqPara5 = 40;
  static const eqPara6 = 41;
  static const eqPara7 = 42;
  static const eqPara8 = 43;
  static const eqPara9 = 44;
  static const eqPara10 = 45;
  static const eqPara11 = 46;
  static const eqPara12 = 47;

  // Noise Gate
  static const gateCount = 48;
  static const gatePara1 = 49;
  static const gatePara2 = 50;
  static const gatePara3 = 51;
  static const gatePara4 = 52;

  // Modulation
  static const modCount = 53;
  static const modPara1 = 54;
  static const modPara2 = 55;
  static const modPara3 = 56;
  static const modPara4 = 57;
  static const modPara5 = 58;
  static const modPara6 = 59;

  // Delay
  static const delayCount = 60;
  static const delayPara1 = 61;
  static const delayPara2 = 62;
  static const delayPara3 = 63;
  static const delayPara4 = 64;
  static const delayPara5 = 65;
  static const delayPara6 = 66;
  static const delayPara7 = 67;
  static const delayPara8 = 68;

  // Reverb
  static const reverbCount = 69;
  static const reverbPara1 = 70;
  static const reverbPara2 = 71;
  static const reverbPara3 = 72;
  static const reverbPara4 = 73;

  // Cabinet
  static const cabCount = 74;
  static const cabPara1 = 75;
  static const cabPara2 = 76;
  static const cabPara3 = 77;
  static const cabPara4 = 78;
  static const cabPara5 = 79;
  static const cabPara6 = 80;

  // Send/Return
  static const srCount = 81;
  static const srPara1 = 82;
  static const srPara2 = 83;

  // Global
  static const masterVolume = 84;
  static const delayTimeFlag = 85;
  static const bpmHigh = 86;
  static const bpmLow = 87;
  static const bitCtrl = 88;

  // Slot ordering (9 slots)
  static const link1 = 89;
  static const link2 = 90;
  static const link3 = 91;
  static const link4 = 92;
  static const link5 = 93;
  static const link6 = 94;
  static const link7 = 95;
  static const link8 = 96;
  static const link9 = 97;
  static const link10 = 98;
  static const link11 = 99;

  // User-defined preset name (16 chars, 7-bit ASCII encoded)
  static const userName1 = 100;
  static const userName16 = 115;

  // Footswitch / pedal assignments
  static const swSel1 = 116;
  static const swSel2 = 117;
  static const swSel3 = 118;
  static const pdSel1 = 119;
  static const pdSel2 = 120;

  // Firmware version tag
  static const version = 121;

  // Scene data
  static const scene1 = 122;
  static const scene2 = 123;
  static const scene3 = 124;

  /// Total byte count for one preset blob.
  static const byteCount = 125;
}

// ═══════════════════════════════════════════════════════════════════════════
//  Parsed preset
// ═══════════════════════════════════════════════════════════════════════════

/// One effect slot parsed from a 125-byte preset.
class SlotData {
  /// Slot identifier (e.g. 'comp', 'amp', 'delay').
  final String slot;

  /// Effect type index (lower 6 bits of the header byte).
  int effectIndex;

  /// Whether the slot is enabled (bit 6 of the header byte = 0).
  bool enabled;

  /// Parameter values for this slot.
  final List<int> parameters;

  SlotData({
    required this.slot,
    required this.effectIndex,
    required this.enabled,
    required this.parameters,
  });
}

/// Structured representation of one 125-byte NUX preset.
class ParsedPreset {
  final Map<String, SlotData> slots;
  int masterVolume;
  int bpm;
  final List<int> slotOrder;
  String presetName;
  int version;

  ParsedPreset({
    required this.slots,
    required this.masterVolume,
    required this.bpm,
    required this.slotOrder,
    required this.presetName,
    required this.version,
  });

  /// Parse a 125-byte preset blob into a structured [ParsedPreset].
  factory ParsedPreset.fromBytes(List<int> data) {
    if (data.length < PresetIndex.byteCount) {
      throw FormatException(
        'Preset data must be ${PresetIndex.byteCount} bytes, '
        'got ${data.length}',
      );
    }

    SlotData parseSlot(String name, int headIdx, int countIdx, int paraStart) {
      final head = data[headIdx];
      final count = data[countIdx];
      final params = <int>[];
      for (var i = 0; i < count; i++) {
        params.add(data[paraStart + i]);
      }
      return SlotData(
        slot: name,
        effectIndex: head & 0x3F,
        enabled: (head & 0x40) == 0,
        parameters: params,
      );
    }

    final slots = <String, SlotData>{
      'wah': parseSlot('wah', 0, 11, 12),
      'comp': parseSlot('comp', 1, 14, 15),
      'efx': parseSlot('efx', 2, 19, 20),
      'amp': parseSlot('amp', 3, 26, 27),
      'eq': parseSlot('eq', 4, 35, 36),
      'gate': parseSlot('gate', 5, 48, 49),
      'mod': parseSlot('mod', 6, 53, 54),
      'delay': parseSlot('delay', 7, 60, 61),
      'reverb': parseSlot('reverb', 8, 69, 70),
      'cab': parseSlot('cab', 9, 74, 75),
    };

    // Extract preset name from bytes 100-115 (7-bit ASCII).
    final nameBytes = data.sublist(PresetIndex.userName1, PresetIndex.userName16 + 1);
    final name = String.fromCharCodes(
      nameBytes.takeWhile((b) => b > 0 && b < 128),
    ).trim();

    return ParsedPreset(
      slots: slots,
      masterVolume: data[PresetIndex.masterVolume],
      bpm: (data[PresetIndex.bpmHigh] << 7) | data[PresetIndex.bpmLow],
      slotOrder: data.sublist(PresetIndex.link1, PresetIndex.link11 + 1),
      presetName: name,
      version: data[PresetIndex.version],
    );
  }

  /// Serialize back to a 125-byte preset blob.
  Uint8List toBytes() {
    final out = Uint8List(PresetIndex.byteCount);

    void writeSlot(
      int headIdx, int countIdx, int paraStart, SlotData slot,
    ) {
      out[headIdx] = slot.effectIndex | (slot.enabled ? 0x00 : 0x40);
      out[countIdx] = slot.parameters.length;
      for (var i = 0; i < slot.parameters.length; i++) {
        out[paraStart + i] = slot.parameters[i] & 0x7F;
      }
    }

    // Slot headers live at fixed positions.
    final layout = <String, (int, int, int)>{
      'wah': (0, 11, 12),
      'comp': (1, 14, 15),
      'efx': (2, 19, 20),
      'amp': (3, 26, 27),
      'eq': (4, 35, 36),
      'gate': (5, 48, 49),
      'mod': (6, 53, 54),
      'delay': (7, 60, 61),
      'reverb': (8, 69, 70),
      'cab': (9, 74, 75),
    };

    for (final entry in layout.entries) {
      final slot = slots[entry.key];
      if (slot != null) {
        final (headIdx, countIdx, paraStart) = entry.value;
        writeSlot(headIdx, countIdx, paraStart, slot);
      }
    }

    out[PresetIndex.masterVolume] = masterVolume & 0x7F;
    out[PresetIndex.bpmHigh] = (bpm >> 7) & 0x7F;
    out[PresetIndex.bpmLow] = bpm & 0x7F;

    // Slot ordering.
    for (var i = 0; i < slotOrder.length && i < 11; i++) {
      out[PresetIndex.link1 + i] = slotOrder[i];
    }

    // Preset name (7-bit ASCII, padded with zeros).
    final nameCodeUnits = presetName.codeUnits;
    for (var i = 0; i < 16; i++) {
      out[PresetIndex.userName1 + i] =
          i < nameCodeUnits.length ? (nameCodeUnits[i] & 0x7F) : 0;
    }

    out[PresetIndex.version] = version;
    return out;
  }
}

// ═══════════════════════════════════════════════════════════════════════════
//  Message builders
// ═══════════════════════════════════════════════════════════════════════════

/// Pure-Dart MIDI message factory for NUX Mighty Space communication.
///
/// Every method returns a complete BLE MIDI packet (with 0x80 0x80 header).
class MidiProtocol {
  const MidiProtocol();

  // -- Control Change ------------------------------------------------------

  /// Build a MIDI CC message: [0x80, 0x80, 0xB0, cc, value].
  Uint8List cc(int ccNumber, int value) {
    assert(ccNumber >= 0 && ccNumber <= 127);
    assert(value >= 0 && value <= 127);
    return Uint8List.fromList([
      ...Midi.bleHeader,
      Midi.controlChange,
      ccNumber & 0x7F,
      value & 0x7F,
    ]);
  }

  // -- Program Change ------------------------------------------------------

  /// Build a MIDI Program Change message to select a preset channel.
  Uint8List programChange(int program) {
    assert(program >= 0 && program <= 127);
    return Uint8List.fromList([
      ...Midi.bleHeader,
      Midi.programChange,
      program & 0x7F,
    ]);
  }

  // -- SysEx ---------------------------------------------------------------

  /// Build a NUX SysEx message (Plug Pro / Mighty Space format).
  ///
  /// Wire layout: `80 80 F0 43 58 <privacy> <msgType> <dir> <data...> 80 F7`
  Uint8List sysEx(
    int privacy,
    int msgType,
    int direction,
    List<int> data,
  ) {
    return Uint8List.fromList([
      ...Midi.bleHeader,
      Midi.sysExStart,
      NuxSysEx.manufacturerId1,
      NuxSysEx.manufacturerId2,
      privacy,
      msgType,
      direction,
      ...data,
      0x80,
      Midi.sysExEnd,
    ]);
  }

  /// Request firmware version (public SysEx).
  Uint8List requestFirmware() {
    return sysEx(SysExPrivacy.public_, 0x00, 0x00, []);
  }

  /// Request preset by index.
  Uint8List requestPreset(int index) {
    return sysEx(SysExPrivacy.private_, SysExMsg.preset, SysExDir.req, [index]);
  }

  /// Request the currently active channel.
  Uint8List requestCurrentChannel() {
    return sysEx(
      SysExPrivacy.private_,
      SysExMsg.currentPreset,
      SysExDir.req,
      [],
    );
  }

  /// Send slot effect type and enabled state.
  ///
  /// Lower 6 bits of [midiValue] = effect index.
  /// Bit 6 = disabled (0x40) / enabled (0x00).
  Uint8List slotState(int slotCc, int effectIndex, {required bool enabled}) {
    return cc(slotCc, effectIndex | (enabled ? 0x00 : 0x40));
  }

  /// Request battery status.
  Uint8List requestBattery() {
    return sysEx(
      SysExPrivacy.private_,
      SysExMsg.specCmd,
      SysExDir.req,
      [SysCtrl.battery, 0, 0, 0, 0],
    );
  }

  /// Send slot ordering (module link).
  Uint8List setSlotOrder(List<int> order) {
    return sysEx(
      SysExPrivacy.private_,
      SysExMsg.moduleLink,
      SysExDir.set_,
      [order.length, ...order],
    );
  }

  /// Factory reset all presets.
  Uint8List resetAll() {
    return sysEx(
      SysExPrivacy.private_,
      SysExMsg.specCmd,
      SysExDir.set_,
      [SysCtrl.resetAll],
    );
  }

  // -- SysEx parsing -------------------------------------------------------

  /// Returns `true` if [data] is a NUX SysEx message (starts with F0 43 58).
  static bool isSysEx(List<int> data) {
    if (data.length < 6) return false;
    return data[2] == Midi.sysExStart &&
        data[3] == NuxSysEx.manufacturerId1 &&
        data[4] == NuxSysEx.manufacturerId2;
  }

  /// Returns `true` if [data] is a MIDI CC message.
  static bool isCC(List<int> data) {
    return data.length >= 5 && data[2] == Midi.controlChange;
  }

  /// Extract CC number and value from a CC message.
  static (int cc, int value) parseCC(List<int> data) {
    assert(isCC(data));
    return (data[3], data[4]);
  }

  /// Extract the SysEx privacy byte from a NUX SysEx message.
  static int sysExPrivacy(List<int> data) {
    assert(isSysEx(data));
    return data[5];
  }

  /// Extract the SysEx message type from a NUX SysEx message.
  static int sysExType(List<int> data) {
    assert(isSysEx(data));
    return data[6];
  }

  /// Extract the SysEx payload (after header, before trailer).
  static List<int> sysExPayload(List<int> data) {
    assert(isSysEx(data));
    // Skip: 80 80 F0 43 58 <privacy> <msg> <dir>
    // End: 80 F7
    final end = data.length - 2;
    return data.sublist(7, end > 7 ? end : 7);
  }
}

// ═══════════════════════════════════════════════════════════════════════════
//  Top-level bridge helpers
// ═══════════════════════════════════════════════════════════════════════════
//  These functions bridge the wire protocol to/from the Preset domain model.
//  They are intentionally thin wrappers so callers can stay layer-agnostic.

/// Build a MIDI CC message as a plain [List<int>].
///
/// Returns `[0x80, 0x80, 0xB0, cc, value]` — identical to
/// [MidiProtocol.cc] but callable without an instance.
List<int> sendCC(int cc, int value) => [
      ...Midi.bleHeader,
      Midi.controlChange,
      cc & 0x7F,
      value & 0x7F,
    ];

/// Encode a [Preset] to the 125-byte NUX binary format.
///
/// Delegates to [Preset.toBytes] which already carries the full chain
/// serialization, NAM tone marker, and master volume field.
Uint8List encodePreset(Preset preset) => preset.toBytes();

/// Decode a 128-byte NUX binary blob into a [Preset].
///
/// Optional NAM extension fields ([namModelHash] etc.) are attached when
/// a companion metadata record is available (e.g. from Hive storage).
///
/// [presetName] is an optional override. When null (the default) the name
/// is read from p[100..115] of [bytes] by [Preset.fromBytes].
///
/// Throws [FormatException] if [bytes] is shorter than 128 bytes.
Preset decodePreset(
  Uint8List bytes, {
  String? presetName,
  int slotIndex = 0,
  String? namModelHash,
  String? namModelName,
  String? tone3000Id,
  String? tone3000ImageUrl,
}) =>
    Preset.fromBytes(
      bytes,
      slotIndex: slotIndex,
      presetName: presetName,
      namModelHash: namModelHash,
      namModelName: namModelName,
      tone3000Id: tone3000Id,
      tone3000ImageUrl: tone3000ImageUrl,
    );

/// Parse a raw NUX SysEx message into a structured map.
///
/// Returns keys:
/// - `privacy`   — [SysExPrivacy] byte (0x00 / 0x70 / …)
/// - `msgType`   — [SysExMsg] byte
/// - `direction` — [SysExDir] byte (get=0, set=1, req=2, ack=3)
/// - `payload`   — [List<int>] after the direction byte, before trailer
///
/// Returns `null` when [data] is not a valid NUX SysEx message.
/// TODO: wire to real device — call from the BLE data handler in connection_state.dart
Map<String, dynamic>? parseSysEx(List<int> data) {
  if (!MidiProtocol.isSysEx(data)) return null;
  return {
    'privacy': MidiProtocol.sysExPrivacy(data),
    'msgType': MidiProtocol.sysExType(data),
    'direction': data.length > 7 ? data[7] : -1,
    'payload': MidiProtocol.sysExPayload(data),
  };
}
