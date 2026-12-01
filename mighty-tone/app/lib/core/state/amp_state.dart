import 'dart:typed_data';

import 'package:equatable/equatable.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/chain.dart';
import '../models/effect.dart';
import '../models/nam_capture.dart';
import '../models/peq_model.dart';
import '../models/preset.dart';
import '../protocol/midi_protocol.dart';
import '../protocol/nam_protocol.dart';
import 'connection_state.dart';

// ---------------------------------------------------------------------------
// PatchState — what the patch state pill shows.
// ---------------------------------------------------------------------------

enum PatchState {
  stock,
  modified,
  unsaved,
  savedToAmp,
  savedToPhone;

  String get label => switch (this) {
        stock        => 'STOCK',
        modified     => 'MODIFIED',
        unsaved      => 'UNSAVED',
        savedToAmp   => 'SAVED TO AMP',
        savedToPhone => 'SAVED TO PHONE',
      };
}

// ---------------------------------------------------------------------------
// AmpState — immutable snapshot of the amp editing session.
// ---------------------------------------------------------------------------

class AmpState extends Equatable {
  /// The preset currently being edited.
  final Preset currentPreset;

  /// Which slot index (0–10) is selected for parameter editing.
  final int selectedSlotIndex;

  /// Undo history (previous chain states).
  final List<SignalChain> undoStack;

  /// Redo history (undone chain states).
  final List<SignalChain> redoStack;

  /// Whether unsaved changes exist.
  final bool isDirty;

  /// Set whenever any parameter changes; cleared on save, preset load and
  /// bank slot switch. Drives the discard-changes prompt.
  final bool unsaved;

  /// Which of the 7 firmware NAM preset slots is active (0–6).
  final int activeBankSlot;

  /// DaisySP algorithm IDs assigned to each of the 9 reorderable slots.
  ///
  /// Length is always 9 (slot indices 0–8). Value 0 = Stock (default firmware
  /// effect). Values 1–3 correspond to the Plan A DaisySP algorithms:
  ///   1 = Tremolo, 2 = Phaser, 3 = Auto Wah.
  final List<int> slotAlgoIds;

  /// DRY (bypass-all): every firmware node 1–9 is bypassed on the amp for a
  /// clean DI signal. Local session state only — never written to preset
  /// bytes; the chain keeps the user's on/off states while DRY is active.
  final bool isDryMode;

  const AmpState({
    required this.currentPreset,
    this.selectedSlotIndex = 0,
    this.undoStack = const [],
    this.redoStack = const [],
    this.isDirty = false,
    this.unsaved = false,
    this.activeBankSlot = 0,
    this.slotAlgoIds = const [0, 0, 0, 0, 0, 0, 0, 0, 0],
    this.isDryMode = false,
  });

  factory AmpState.initial() {
    final preset = Preset.empty();
    // Default selection: NAM slot (index 3: wah=0, comp=1, efx=2, nam=3)
    // so the EffectEditor shows NAM tone faders immediately on first launch.
    final namIdx = preset.chain.indexOfType(EffectSlotType.nam);
    return AmpState(
      currentPreset: preset,
      selectedSlotIndex: namIdx >= 0 ? namIdx : 0,
    );
  }

  SignalChain get chain => currentPreset.chain;
  ChainSlot get selectedSlot => chain.slotAt(selectedSlotIndex);

  bool get canUndo => undoStack.isNotEmpty;
  bool get canRedo => redoStack.isNotEmpty;

  /// Whether the NAM slot currently has an amp+cab capture loaded.
  ///
  /// When true the cab IR slot is auto-bypassed; [chain_strip.dart] shows an
  /// 'IN NAM' badge on the cab block so the user understands why it is grey.
  bool get isAmpCabLoaded {
    final namIdx = chain.indexOfType(EffectSlotType.nam);
    if (namIdx < 0) return false;
    return chain.slots[namIdx].loadedCapture?.gearType == NamGearType.ampCab;
  }

  /// STOCK while the preset keeps its default name and nothing has changed;
  /// MODIFIED otherwise. The SAVED states need save tracking (not yet wired).
  PatchState get patchState =>
      currentPreset.name == Preset.defaultName && !unsaved
          ? PatchState.stock
          : PatchState.modified;

  AmpState copyWith({
    Preset? currentPreset,
    int? selectedSlotIndex,
    List<SignalChain>? undoStack,
    List<SignalChain>? redoStack,
    bool? isDirty,
    bool? unsaved,
    int? activeBankSlot,
    List<int>? slotAlgoIds,
    bool? isDryMode,
  }) {
    return AmpState(
      currentPreset: currentPreset ?? this.currentPreset,
      selectedSlotIndex: selectedSlotIndex ?? this.selectedSlotIndex,
      undoStack: undoStack ?? this.undoStack,
      redoStack: redoStack ?? this.redoStack,
      isDirty: isDirty ?? this.isDirty,
      unsaved: unsaved ?? this.unsaved,
      activeBankSlot: activeBankSlot ?? this.activeBankSlot,
      slotAlgoIds: slotAlgoIds ?? this.slotAlgoIds,
      isDryMode: isDryMode ?? this.isDryMode,
    );
  }

  @override
  List<Object?> get props => [
        currentPreset,
        selectedSlotIndex,
        undoStack.length,
        redoStack.length,
        isDirty,
        unsaved,
        activeBankSlot,
        isDryMode,
        ...slotAlgoIds,
      ];
}

// ---------------------------------------------------------------------------
// MIDI send hook — overrideable in tests to capture outgoing bytes.
// ---------------------------------------------------------------------------

/// Production implementation: guards against disconnected state and routes
/// through [ConnectionNotifier.sendMidi].
///
/// Override in tests to capture outgoing bytes without real BLE:
/// ```dart
/// final sent = <Uint8List>[];
/// final c = ProviderContainer(overrides: [
///   midiSendProvider.overrideWithValue((b) => sent.add(b)),
/// ]);
/// ```
final midiSendProvider = Provider<void Function(Uint8List)>((ref) {
  return (bytes) {
    if (!ref.read(isConnectedProvider)) return;
    // Fire-and-forget: errors handled inside sendMidi.
    ref.read(connectionProvider.notifier).sendMidi(bytes);
  };
});

// ---------------------------------------------------------------------------
// AmpNotifier — manages amp editing state.
// ---------------------------------------------------------------------------

class AmpNotifier extends StateNotifier<AmpState> {
  static const int _maxUndoDepth = 50;

  final Ref _ref;

  /// Slot index → enabled state captured when DRY mode was entered.
  Map<int, bool> _savedSlotStates = {};

  AmpNotifier(this._ref) : super(AmpState.initial());

  // ── BLE MIDI send helper ─────────────────────────────────────────────────

  /// Send [bytes] to the connected device via [midiSendProvider].
  ///
  /// Callers need no connected-state guard; the provider handles it.
  void _sendMidi(Uint8List bytes) {
    _ref.read(midiSendProvider)(bytes);
  }

  /// Header CC value for [type]'s node: `(model & 0x3F) | (bypassed ? 0x40 : 0)`
  /// (SPACE-PLATFORM-REFERENCE §1.7 / §2.4-3 / §3.4).
  ///
  /// The model comes from the current preset's head byte p[node]. Header CCs
  /// must never carry model 0 (node 3 requires low bits ≠ 0), so a missing or
  /// zero model falls back to 1, the stock-template model for every node.
  int _headCcValue(EffectSlotType type, {required bool enabled}) {
    final raw = state.currentPreset.rawBytes;
    final node = type.nodeId;
    var model = (raw != null && node < raw.length) ? raw[node] & 0x3F : 0;
    if (model == 0) model = 1;
    return model | (enabled ? 0x00 : 0x40);
  }

  void _sendHeadCc(EffectSlotType type, {required bool enabled}) {
    _sendMidi(const MidiProtocol()
        .cc(type.nodeId, _headCcValue(type, enabled: enabled)));
  }

  // ---- Slot selection -----------------------------------------------------

  /// Select which slot is being edited (0–10).
  void selectSlot(int index) {
    if (index < 0 || index >= state.chain.slots.length) return;
    state = state.copyWith(selectedSlotIndex: index);
  }

  /// Select slot by type.
  void selectSlotType(EffectSlotType type) {
    final idx = state.chain.indexOfType(type);
    if (idx >= 0) selectSlot(idx);
  }

  // ---- Bank slot selection ------------------------------------------------

  /// Select one of the 7 firmware NAM preset slots (0–6).
  ///
  /// Updates [AmpState.activeBankSlot]. Exits DRY mode without sending
  /// restore CCs: the program change recalls the slot's own head bytes.
  /// TODO (BLE): send MIDI program change for slot.
  void selectBankSlot(int slot) {
    if (slot < 0 || slot > 6) return;
    _savedSlotStates = {};
    state = state.copyWith(
      activeBankSlot: slot,
      unsaved: false,
      isDryMode: false,
    );
    switchPreset(slot); // sends MIDI program change over BLE
  }

  // ---- Capture management -------------------------------------------------

  /// Load a NAM capture into a slot from TONE3000.
  ///
  /// Side-effects on the cab slot when loading into the NAM slot:
  /// * [NamGearType.ampCab] → cab is auto-bypassed (double-cab would colour
  ///   the tone twice — muffled and wrong).
  /// * Any other gear type → cab is re-enabled if it was previously
  ///   auto-bypassed (i.e. currently disabled).
  void loadCapture(int slotIndex, NamCapture capture) {
    _pushUndo();
    var newChain = state.chain.loadCapture(slotIndex, capture);

    // Auto-bypass cab when an amp+cab capture is loaded into the NAM slot.
    if (capture.gearType == NamGearType.ampCab &&
        slotIndex == state.chain.indexOfType(EffectSlotType.nam)) {
      final cabIndex = state.chain.indexOfType(EffectSlotType.cab);
      if (cabIndex >= 0) {
        newChain = newChain.bypassSlot(cabIndex, enabled: false);
        _sendHeadCc(EffectSlotType.cab, enabled: false); // CC 9
      }
    }

    // Re-enable cab when a non-ampCab capture replaces an amp+cab in the NAM slot.
    if (capture.gearType != NamGearType.ampCab &&
        slotIndex == state.chain.indexOfType(EffectSlotType.nam)) {
      final cabIndex = state.chain.indexOfType(EffectSlotType.cab);
      if (cabIndex >= 0 && !state.chain.slots[cabIndex].enabled) {
        newChain = newChain.bypassSlot(cabIndex, enabled: true);
        _sendHeadCc(EffectSlotType.cab, enabled: true); // CC 9
      }
    }

    _updateChain(newChain);
    // TODO: send NAM protocol load command via N-family SysEx (NL/NG).
  }

  /// Remove capture from a slot (back to blank).
  void removeCapture(int slotIndex) {
    _pushUndo();
    final newChain = state.chain.removeCapture(slotIndex);
    _updateChain(newChain);
  }

  // ---- Chain optimization -------------------------------------------------

  /// Reorder all slots into canonical signal-engineering order:
  /// gate → comp → drive → nam → cab → eq → mod → delay → reverb → fxa → fxb.
  void optimizeChain() {
    if (state.isDryMode) return;
    _pushUndo();
    final optimized = SignalChain.optimized(state.chain);
    _updateChain(optimized);
    _sendChainOrderFor(optimized);
  }

  /// Send SysEx 0x0D (moduleLink write) with the 9 reorderable node ids in
  /// processing order: `F0 43 58 70 0D 01 09 <id×9> F7`
  /// (SPACE-PLATFORM-REFERENCE §1.6.3 / §2.4-4).
  ///
  /// [nodeIds] must be a permutation of 1..9; anything else would shift the
  /// chain and make V5 fall back to stock order (§3.3, §7 rule 7), so it
  /// throws [ArgumentError] without sending. Nothing is sent while
  /// disconnected ([midiSendProvider] guards). The amp mutes for ~200 ms
  /// while it recompiles the chain (§3.3).
  void sendChainOrder(List<int> nodeIds) {
    final isPermutation = nodeIds.length == 9 &&
        nodeIds.toSet().length == 9 &&
        nodeIds.every((id) => id >= 1 && id <= 9);
    if (!isPermutation) {
      throw ArgumentError.value(
        nodeIds,
        'nodeIds',
        '0x0D needs exactly 9 node ids, a permutation of 1..9',
      );
    }
    _sendMidi(const MidiProtocol().setSlotOrder(nodeIds));
  }

  /// p[90..98] of the link order — endpoints p[89]=0 and p[99]=10 stay fixed.
  void _sendChainOrderFor(SignalChain chain) {
    sendChainOrder(SignalChain.linkOrderBytes(chain.slots).sublist(1, 10));
  }

  // ---- PEQ ----------------------------------------------------------------

  /// Update a single parametric EQ band.
  void updatePeqBand(int bandIndex, PeqBand band) {
    // For rapid drag updates, only push undo on first touch per gesture.
    if (state.undoStack.isEmpty || state.undoStack.last != state.chain) {
      _pushUndo();
    }
    final newPeq = state.chain.peq.updateBand(bandIndex, band);
    final newChain = state.chain.withPeq(newPeq);
    _updateChain(newChain);
    // TODO: send PEQ band update via MidiProtocol CC range
  }

  /// Toggle the whole PEQ on or off.
  void togglePeq({bool? enabled}) {
    _pushUndo();
    final newPeq = state.chain.peq.copyWith(
      enabled: enabled ?? !state.chain.peq.enabled,
    );
    _updateChain(state.chain.withPeq(newPeq));
  }

  // ---- Slot bypass --------------------------------------------------------

  /// Toggle or force bypass on a slot.
  void toggleSlotBypass(int slotIndex) => bypassSlot(slotIndex);

  /// Toggle or set bypass on a slot.
  ///
  /// Sends header CC n = node id with the node's model bits preserved.
  void bypassSlot(int slotIndex, {bool? enabled}) {
    if (state.isDryMode) return;
    if (slotIndex < 0 || slotIndex >= state.chain.slots.length) return;
    _pushUndo();
    final newChain = state.chain.bypassSlot(slotIndex, enabled: enabled);
    _updateChain(newChain);
    final slot = newChain.slotAt(slotIndex);
    _sendHeadCc(slot.slotType, enabled: slot.enabled);
  }

  /// Toggle a chain slot on/off in local state only (no MIDI is sent).
  void toggleSlotEnabled(int index) {
    if (index < 0 || index >= state.chain.slots.length) return;
    final slot = state.chain.slotAt(index);
    final isOn = slot.slotType == EffectSlotType.eq
        ? state.chain.peq.enabled
        : slot.enabled;
    setSlotEnabled(index, !isOn);
  }

  /// Force a chain slot on/off in local state only (no MIDI is sent).
  ///
  /// The EQ slot maps to the PEQ enable flag. The cab slot stays bypassed
  /// while an amp+cab capture is loaded. Blocked while DRY is active.
  /// Returns whether anything changed.
  bool setSlotEnabled(int index, bool enabled) {
    if (state.isDryMode) return false;
    if (index < 0 || index >= state.chain.slots.length) return false;
    final slot = state.chain.slotAt(index);
    if (slot.slotType == EffectSlotType.eq) {
      if (state.chain.peq.enabled == enabled) return false;
      togglePeq(enabled: enabled);
      return true;
    }
    if (slot.slotType == EffectSlotType.cab && state.isAmpCabLoaded) {
      return false;
    }
    if (slot.enabled == enabled) return false;
    _pushUndo();
    _updateChain(state.chain.bypassSlot(index, enabled: enabled));
    // TODO: when BLE connected, send bypass CC for this slot
    return true;
  }

  // ---- DRY (bypass-all) ---------------------------------------------------

  /// Latch DRY mode on or off.
  ///
  /// Enter: remember every slot's enabled state, then bypass each enabled
  /// firmware node 1–9 with its header CC (model bits preserved). Exit:
  /// restore the remembered states and re-enable those nodes the same way.
  /// The chain itself is not edited while DRY, so saving never captures it.
  ///
  /// Route A: each toggle causes ~200ms mute + NAM reset. Route B (firmware
  /// DRY flag) will fix this later.
  void toggleDryMode() {
    if (state.isDryMode) {
      _exitDryMode();
    } else {
      _enterDryMode();
    }
  }

  void _enterDryMode() {
    final slots = state.chain.slots;
    _savedSlotStates = {
      for (var i = 0; i < slots.length; i++) i: slots[i].enabled,
    };
    state = state.copyWith(isDryMode: true);
    for (final slot in slots) {
      if (!_isFirmwareNode(slot.slotType) || !slot.enabled) continue;
      _sendHeadCc(slot.slotType, enabled: false);
    }
  }

  void _exitDryMode() {
    var chain = state.chain;
    for (final MapEntry(key: i, value: wasEnabled) in _savedSlotStates.entries) {
      if (i >= chain.slots.length) continue;
      if (chain.slots[i].enabled != wasEnabled) {
        chain = chain.bypassSlot(i, enabled: wasEnabled);
      }
    }
    if (chain != state.chain) {
      state = state.copyWith(
        currentPreset: state.currentPreset.copyWith(chain: chain),
      );
    }
    for (final slot in chain.slots) {
      if (!_isFirmwareNode(slot.slotType) || !slot.enabled) continue;
      _sendHeadCc(slot.slotType, enabled: true);
    }
    state = state.copyWith(isDryMode: false);
    _savedSlotStates = {};
  }

  /// Reorderable firmware nodes 1–9 (WAH 0 and SR 10 are fixed endpoints).
  static bool _isFirmwareNode(EffectSlotType type) =>
      type.nodeId >= 1 && type.nodeId <= 9;

  // ---- Parameters ---------------------------------------------------------

  /// Set a parameter value on a slot's loaded capture.
  void setParameter(int slotIndex, String paramName, double value) {
    if (state.undoStack.isEmpty || state.undoStack.last != state.chain) {
      _pushUndo();
    }
    final newChain = state.chain.setParameter(slotIndex, paramName, value);
    _updateChain(newChain);
    // TODO: send CC parameter update via MidiProtocol
  }

  /// Set all five user-facing NAM tone parameters in a single atomic update.
  ///
  /// CC assignments per SPACE-PLATFORM-REFERENCE §1.7:
  ///   gain   → CC 23 (`ampPara1`, 0–96)
  ///   bass   → CC 24 (`ampPara2`, 0–100, r24+: 50 = flat)
  ///   mid    → CC 25 (`ampPara3`, 0–100)
  ///   treble → CC 26 (`ampPara4`, 0–100)
  ///   Mix    → CC 27 — **never sent**; firmware keeps it at 100 (full wet)
  ///   output → CC 28 (`ampPara6`, 0–96)
  ///
  /// **Never send CC 27 (mix), CC 29, or CC 30.**
  void setNamTone({
    required double gain,
    required double bass,
    required double mid,
    required double treble,
    required double output,
  }) {
    _pushUndo();
    // Update chain atomically (index 4 = mix: skip, always 100).
    var chain = state.chain;
    chain = chain.setNamTone(0, gain);
    chain = chain.setNamTone(1, bass);
    chain = chain.setNamTone(2, mid);
    chain = chain.setNamTone(3, treble);
    chain = chain.setNamTone(5, output);
    _updateChain(chain);
    // Wire NAM tone CCs — per SPACE-PLATFORM-REFERENCE §1.7.
    const midi = MidiProtocol();
    _sendMidi(midi.cc(CC.ampPara1, gain.round().clamp(0, 96)));    // CC 23
    _sendMidi(midi.cc(CC.ampPara2, bass.round().clamp(0, 100)));   // CC 24
    _sendMidi(midi.cc(CC.ampPara3, mid.round().clamp(0, 100)));    // CC 25
    _sendMidi(midi.cc(CC.ampPara4, treble.round().clamp(0, 100))); // CC 26
    // CC 27 (mix / ampPara5): intentionally never sent — firmware keeps at 100.
    _sendMidi(midi.cc(CC.ampPara6, output.round().clamp(0, 96)));  // CC 28
    // NEVER send CC 29 (ampPara7) or CC 30 (ampPara8).
  }

  /// Set a single NAM tone parameter by index (0–5: Gain, Bass, Mid, Treble,
  /// Mix, Output).
  ///
  /// Used by per-fader drag events in [EffectEditor]. Prefer [setNamTone]
  /// when updating all parameters together.
  ///
  /// CC assignments per SPACE-PLATFORM-REFERENCE §1.7:
  ///   0 Gain   → CC 23 (0–96)
  ///   1 Bass   → CC 24 (0–100, r24+: 50 = flat)
  ///   2 Mid    → CC 25 (0–100)
  ///   3 Treble → CC 26 (0–100)
  ///   4 Mix    → CC 27, **never sent** — firmware keeps at 100
  ///   5 Output → CC 28 (0–96)
  ///
  /// **Never send CC 29 or CC 30.**
  void setNamToneParam(int paramIndex, double value) {
    _pushUndo();
    final newChain = state.chain.setNamTone(paramIndex, value);
    _updateChain(newChain);
    // Wire NAM tone CC — per SPACE-PLATFORM-REFERENCE §1.7.
    final v = value.round();
    const midi = MidiProtocol();
    switch (paramIndex) {
      case 0: // Gain (0–96)
        _sendMidi(midi.cc(CC.ampPara1, v.clamp(0, 96)));   // CC 23
      case 1: // Bass (0–100)
        _sendMidi(midi.cc(CC.ampPara2, v.clamp(0, 100)));  // CC 24
      case 2: // Mid (0–100)
        _sendMidi(midi.cc(CC.ampPara3, v.clamp(0, 100)));  // CC 25
      case 3: // Treble (0–100)
        _sendMidi(midi.cc(CC.ampPara4, v.clamp(0, 100)));  // CC 26
      case 4: // Mix — CC 27; keep at 100, do NOT send from faders
        break;
      case 5: // Output (0–96)
        _sendMidi(midi.cc(CC.ampPara6, v.clamp(0, 96)));   // CC 28
    }
    // NEVER send CC 29 (ampPara7) or CC 30 (ampPara8).
  }

  // ---- DaisySP slot assignment (Plan A firmware) --------------------------

  /// Assign a DaisySP algorithm to one of the 9 reorderable slots.
  ///
  /// [slotIndex] is 0–8. [algoId] is 0=Stock (restore default),
  /// 1=Tremolo, 2=Phaser, 3=AutoWah.
  ///
  /// Updates [AmpState.slotAlgoIds] and immediately sends the firmware
  /// NS op NC SysEx command over BLE.
  ///
  /// **Never send CC 29 or CC 30.**
  void assignSlotAlgo(int slotIndex, int algoId) {
    if (slotIndex < 0 || slotIndex > 8) return;
    final updated = List<int>.from(state.slotAlgoIds);
    updated[slotIndex] = algoId & 0x7F;
    state = state.copyWith(slotAlgoIds: updated, unsaved: true);
    _sendMidi(buildNsNc(slotIndex, algoId & 0x7F));
  }

  /// Send both DSP params for a slot in one NW message.
  ///
  /// [slotIndex] is 0–8. [p0] and [p1] are normalised 0.0–1.0.
  ///
  /// Sends NS op NW SysEx:
  /// `F0 43 58 70 04 02 4E 57 <pack7([slot, p0Raw, p1Raw])> F7`
  ///
  /// **Never sends CC 29, CC 30, CC 90, CC 91, or CC 92.**
  void setSlotParam(int slotIndex, double p0, double p1) {
    final p0Raw = (p0 * 127).round().clamp(0, 127);
    final p1Raw = (p1 * 127).round().clamp(0, 127);
    _sendMidi(buildNsNw(slotIndex, p0Raw, p1Raw));
  }

  /// Reorder slots in the chain (manual drag-to-reorder).
  void reorderSlots(int oldIndex, int newIndex) {
    if (state.isDryMode) return;
    if (oldIndex == newIndex) return;
    _pushUndo();
    final newChain = state.chain.reorderSlots(oldIndex, newIndex);
    _updateChain(newChain);
    _sendChainOrderFor(newChain);
  }

  // ---- Preset controls ----------------------------------------------------

  /// Set master output volume (0–100).
  ///
  /// Sends CC 73 (patch master volume) to the device.
  void setMasterVolume(int volume) {
    final clamped = volume.clamp(0, 100);
    state = state.copyWith(
      currentPreset: state.currentPreset.copyWith(
        masterVolume: clamped,
      ),
      isDirty: true,
      unsaved: true,
    );
    _sendMidi(const MidiProtocol().cc(CC.master, clamped.clamp(0, 127)));
  }

  /// Set BPM for tempo-synced effects.
  void setBpm(int bpm) {
    state = state.copyWith(
      currentPreset: state.currentPreset.copyWith(
        bpm: bpm.clamp(40, 300),
      ),
      isDirty: true,
      unsaved: true,
    );
  }

  // ---- Preset switching ---------------------------------------------------

  /// Switch to a device preset slot by index (0-based).
  ///
  /// Sends MIDI Program Change so the amp activates the slot immediately.
  /// The app should follow up by reading the preset from the device (NF/NP).
  void switchPreset(int slotIndex) {
    _sendMidi(const MidiProtocol().programChange(slotIndex & 0x7F));
  }

  // ---- Undo / Redo --------------------------------------------------------

  void undo() {
    if (!state.canUndo) return;
    final previousChain = state.undoStack.last;
    final newUndoStack = List<SignalChain>.from(state.undoStack)..removeLast();
    final newRedoStack = List<SignalChain>.from(state.redoStack)
      ..add(state.chain);
    state = state.copyWith(
      currentPreset: state.currentPreset.copyWith(chain: previousChain),
      undoStack: newUndoStack,
      redoStack: newRedoStack,
      isDirty: true,
      unsaved: true,
    );
  }

  void redo() {
    if (!state.canRedo) return;
    final nextChain = state.redoStack.last;
    final newRedoStack = List<SignalChain>.from(state.redoStack)..removeLast();
    final newUndoStack = List<SignalChain>.from(state.undoStack)
      ..add(state.chain);
    state = state.copyWith(
      currentPreset: state.currentPreset.copyWith(chain: nextChain),
      undoStack: newUndoStack,
      redoStack: newRedoStack,
      isDirty: true,
      unsaved: true,
    );
  }

  // ---- Preset I/O ---------------------------------------------------------

  /// Load a preset into the editor. Exits DRY mode (the fresh state starts
  /// with [AmpState.isDryMode] false); the new preset's head bytes apply.
  void loadPreset(Preset preset) {
    _savedSlotStates = {};
    final namIdx = preset.chain.indexOfType(EffectSlotType.nam);
    state = AmpState(
      currentPreset: preset,
      selectedSlotIndex: namIdx >= 0 ? namIdx : 0,
    );
  }

  /// Save current editing state as a preset (clears dirty flag).
  Preset savePreset({String? name}) {
    final saved = state.currentPreset.copyWith(
      name: name ?? state.currentPreset.name,
    );
    state = state.copyWith(
      currentPreset: saved,
      isDirty: false,
      unsaved: false,
    );
    // TODO: Serialize to device via BLE + persist to Hive
    return saved;
  }

  /// Rename the current preset.
  void renamePreset(String name) {
    final trimmed = name.trim();
    if (trimmed.isEmpty || trimmed == state.currentPreset.name) return;
    state = state.copyWith(
      currentPreset: state.currentPreset.copyWith(name: trimmed),
      isDirty: true,
      unsaved: true,
    );
  }

  // ---- Internals ----------------------------------------------------------

  void _pushUndo() {
    var stack = List<SignalChain>.from(state.undoStack)..add(state.chain);
    if (stack.length > _maxUndoDepth) {
      stack = stack.sublist(stack.length - _maxUndoDepth);
    }
    state = state.copyWith(
      undoStack: stack,
      redoStack: const [], // Clear redo on new action
    );
  }

  void _updateChain(SignalChain newChain) {
    state = state.copyWith(
      currentPreset: state.currentPreset.copyWith(chain: newChain),
      isDirty: true,
      unsaved: true,
    );
  }
}

// ---------------------------------------------------------------------------
// Providers
// ---------------------------------------------------------------------------

/// Global amp state provider.
final ampProvider = StateNotifierProvider<AmpNotifier, AmpState>(
  (ref) => AmpNotifier(ref),
);

/// Alias used in feature screens.
final ampStateProvider = ampProvider;

/// Convenience: the currently selected chain slot.
final selectedSlotProvider = Provider<ChainSlot>(
  (ref) => ref.watch(ampProvider).selectedSlot,
);

/// Convenience: the current signal chain.
final chainProvider = Provider<SignalChain>(
  (ref) => ref.watch(ampProvider).chain,
);

/// Convenience: whether undo is available.
final canUndoProvider = Provider<bool>(
  (ref) => ref.watch(ampProvider).canUndo,
);

/// Convenience: whether redo is available.
final canRedoProvider = Provider<bool>(
  (ref) => ref.watch(ampProvider).canRedo,
);
