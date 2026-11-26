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

  /// Which of the 7 firmware NAM preset slots is active (0–6).
  final int activeBankSlot;

  /// DaisySP algorithm IDs assigned to each of the 9 reorderable slots.
  ///
  /// Length is always 9 (slot indices 0–8). Value 0 = Stock (default firmware
  /// effect). Values 1–3 correspond to the Plan A DaisySP algorithms:
  ///   1 = Tremolo, 2 = Phaser, 3 = Auto Wah.
  final List<int> slotAlgoIds;

  const AmpState({
    required this.currentPreset,
    this.selectedSlotIndex = 0,
    this.undoStack = const [],
    this.redoStack = const [],
    this.isDirty = false,
    this.activeBankSlot = 0,
    this.slotAlgoIds = const [0, 0, 0, 0, 0, 0, 0, 0, 0],
  });

  factory AmpState.initial() {
    return AmpState(currentPreset: Preset.empty());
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

  AmpState copyWith({
    Preset? currentPreset,
    int? selectedSlotIndex,
    List<SignalChain>? undoStack,
    List<SignalChain>? redoStack,
    bool? isDirty,
    int? activeBankSlot,
    List<int>? slotAlgoIds,
  }) {
    return AmpState(
      currentPreset: currentPreset ?? this.currentPreset,
      selectedSlotIndex: selectedSlotIndex ?? this.selectedSlotIndex,
      undoStack: undoStack ?? this.undoStack,
      redoStack: redoStack ?? this.redoStack,
      isDirty: isDirty ?? this.isDirty,
      activeBankSlot: activeBankSlot ?? this.activeBankSlot,
      slotAlgoIds: slotAlgoIds ?? this.slotAlgoIds,
    );
  }

  @override
  List<Object?> get props => [
        currentPreset,
        selectedSlotIndex,
        undoStack.length,
        redoStack.length,
        isDirty,
        activeBankSlot,
        ...slotAlgoIds,
      ];
}

// ---------------------------------------------------------------------------
// AmpNotifier — manages amp editing state.
// ---------------------------------------------------------------------------

class AmpNotifier extends StateNotifier<AmpState> {
  static const int _maxUndoDepth = 50;

  final Ref _ref;

  AmpNotifier(this._ref) : super(AmpState.initial());

  // ── BLE MIDI send helper ─────────────────────────────────────────────────

  /// Send [bytes] to the connected device.
  ///
  /// No-ops when disconnected so callers need no guard.
  void _sendMidi(Uint8List bytes) {
    if (!_ref.read(isConnectedProvider)) return;
    // Fire-and-forget: errors handled inside sendMidi.
    _ref.read(connectionProvider.notifier).sendMidi(bytes);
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
  /// Updates [AmpState.activeBankSlot].
  /// TODO (BLE): send MIDI program change for slot.
  void selectBankSlot(int slot) {
    if (slot < 0 || slot > 6) return;
    state = state.copyWith(activeBankSlot: slot);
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
        // CC 9 = cab slot header; 0x40 = bypass.
        _sendMidi(const MidiProtocol().cc(EffectSlotType.cab.index, 0x40));
      }
    }

    // Re-enable cab when a non-ampCab capture replaces an amp+cab in the NAM slot.
    if (capture.gearType != NamGearType.ampCab &&
        slotIndex == state.chain.indexOfType(EffectSlotType.nam)) {
      final cabIndex = state.chain.indexOfType(EffectSlotType.cab);
      if (cabIndex >= 0 && !state.chain.slots[cabIndex].enabled) {
        newChain = newChain.bypassSlot(cabIndex, enabled: true);
        // CC 9 = cab slot header; 0x00 = enable.
        _sendMidi(const MidiProtocol().cc(EffectSlotType.cab.index, 0x00));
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
    _pushUndo();
    final optimized = SignalChain.optimized(state.chain);
    _updateChain(optimized);
    // TODO: send new slot order via MidiProtocol.setSlotOrder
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
  void bypassSlot(int slotIndex, {bool? enabled}) {
    _pushUndo();
    final newChain = state.chain.bypassSlot(slotIndex, enabled: enabled);
    _updateChain(newChain);
    // Wire: CC bypass update.
    // slotType.index == firmware CC 0-10 for the slot's header.
    // Bit 6 (0x40) = bypassed; effectIndex in lower 6 bits kept as 0 since
    // the chain does not track the firmware type index (it uses NAM captures).
    if (slotIndex >= 0 && slotIndex < newChain.slots.length) {
      final slot = newChain.slotAt(slotIndex);
      final slotCC = slot.slotType.index;
      _sendMidi(const MidiProtocol().cc(slotCC, slot.enabled ? 0x00 : 0x40));
    }
  }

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

  /// Set a NAM tone parameter (0–5: Gain, Bass, Mid, Treble, Mix, Level).
  ///
  /// CC assignments per SPACE-PLATFORM-REFERENCE §1.7:
  ///   0 Gain   → CC 23 (0–96)
  ///   1 Bass   → CC 25 (0–24)  ← NOT CC 24; out-of-range corrupts all 6
  ///   2 Mid    → CC 26 (0–24)
  ///   3 Treble → CC 27 (0–24)
  ///   4 Mix    → keep at 100, do NOT send
  ///   5 Level  → CC 28 (0–96)
  ///
  /// **Never send CC 29 or CC 30.**
  void setNamTone(int paramIndex, double value) {
    _pushUndo();
    final newChain = state.chain.setNamTone(paramIndex, value);
    _updateChain(newChain);
    // Wire NAM tone CC.
    final v = value.round();
    final midi = const MidiProtocol();
    switch (paramIndex) {
      case 0: // Gain (0–96)
        _sendMidi(midi.cc(CC.ampPara1, v.clamp(0, 96)));
      case 1: // Bass (0–24)
        _sendMidi(midi.cc(CC.ampPara3, v.clamp(0, 24)));
      case 2: // Mid (0–24)
        _sendMidi(midi.cc(CC.ampPara4, v.clamp(0, 24)));
      case 3: // Treble (0–24)
        _sendMidi(midi.cc(CC.ampPara5, v.clamp(0, 24)));
      case 4: // Mix — keep at 100, do NOT send CC 27
        break;
      case 5: // Level/out (0–96)
        _sendMidi(midi.cc(CC.ampPara6, v.clamp(0, 96)));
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
    state = state.copyWith(slotAlgoIds: updated);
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
    if (oldIndex == newIndex) return;
    _pushUndo();
    final newChain = state.chain.reorderSlots(oldIndex, newIndex);
    _updateChain(newChain);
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
    );
  }

  // ---- Preset I/O ---------------------------------------------------------

  /// Load a preset into the editor.
  void loadPreset(Preset preset) {
    state = AmpState(
      currentPreset: preset,
      selectedSlotIndex: 0,
    );
  }

  /// Save current editing state as a preset (clears dirty flag).
  Preset savePreset({String? name}) {
    final saved = state.currentPreset.copyWith(
      name: name ?? state.currentPreset.name,
    );
    state = state.copyWith(currentPreset: saved, isDirty: false);
    // TODO: Serialize to device via BLE + persist to Hive
    return saved;
  }

  /// Rename the current preset.
  void renamePreset(String name) {
    state = state.copyWith(
      currentPreset: state.currentPreset.copyWith(name: name),
      isDirty: true,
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
