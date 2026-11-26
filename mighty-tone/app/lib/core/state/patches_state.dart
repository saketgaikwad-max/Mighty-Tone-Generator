import 'dart:convert';

import 'package:equatable/equatable.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:hive/hive.dart';

import '../models/preset.dart';
import '../protocol/nam_protocol.dart';
import 'connection_state.dart';

// ─────────────────────────────────────────────────────────────────────────────
//  State
// ─────────────────────────────────────────────────────────────────────────────

/// Immutable snapshot of patch / preset storage.
class PatchesState extends Equatable {
  /// The 7 amp preset slots. Null = slot is empty.
  final List<Preset?> devicePresets;

  /// Presets saved to phone storage (Hive). Unlimited.
  final List<Preset> phonePresets;

  /// Whether Hive is being loaded.
  final bool isLoading;

  /// Whether a BLE preset send is in progress.
  final bool isSending;

  /// Last error message, if any.
  final String? errorMessage;

  const PatchesState({
    this.devicePresets = const [null, null, null, null, null, null, null],
    this.phonePresets = const [],
    this.isLoading = false,
    this.isSending = false,
    this.errorMessage,
  });

  PatchesState copyWith({
    List<Preset?>? devicePresets,
    List<Preset>? phonePresets,
    bool? isLoading,
    bool? isSending,
    String? errorMessage,
    bool clearError = false,
  }) =>
      PatchesState(
        devicePresets: devicePresets ?? this.devicePresets,
        phonePresets: phonePresets ?? this.phonePresets,
        isLoading: isLoading ?? this.isLoading,
        isSending: isSending ?? this.isSending,
        errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
      );

  @override
  List<Object?> get props => [
        devicePresets,
        phonePresets,
        isLoading,
        isSending,
        errorMessage,
      ];
}

// ─────────────────────────────────────────────────────────────────────────────
//  Notifier
// ─────────────────────────────────────────────────────────────────────────────

/// Manages amp preset slots and phone-saved patches.
class PatchesNotifier extends StateNotifier<PatchesState> {
  static const _boxName = 'presets';

  final Ref _ref;
  final _nonces = NamNonce();

  PatchesNotifier(this._ref) : super(const PatchesState()) {
    loadFromHive();
  }

  Box<String>? _box() {
    try {
      return Hive.box<String>(_boxName);
    } catch (_) {
      return null;
    }
  }

  // ---- Phone storage ----

  /// Load all presets from the Hive 'presets' box.
  Future<void> loadFromHive() async {
    state = state.copyWith(isLoading: true, clearError: true);
    final box = _box();
    if (box == null) {
      state = state.copyWith(isLoading: false);
      return;
    }
    final presets = box.values
        .map((json) {
          try {
            return Preset.fromJson(
                jsonDecode(json) as Map<String, dynamic>);
          } catch (_) {
            return null;
          }
        })
        .whereType<Preset>()
        .toList();
    state = state.copyWith(phonePresets: presets, isLoading: false);
  }

  /// Save a preset to Hive. Key = preset name (overwrites on rename).
  Future<void> saveToHive(Preset preset) async {
    final box = _box();
    if (box == null) return;
    await box.put(preset.name, jsonEncode(preset.toJson()));
    await loadFromHive();
  }

  /// Delete a preset from Hive by name.
  Future<void> deleteFromPhone(String presetName) async {
    final box = _box();
    if (box == null) return;
    await box.delete(presetName);
    state = state.copyWith(
      phonePresets:
          state.phonePresets.where((p) => p.name != presetName).toList(),
    );
  }

  // ---- Amp slot management ----

  /// Send a preset to a specific amp slot (1-indexed slotIndex 0-6).
  ///
  /// Updates local device-preset cache; call [saveToAmp] afterwards to
  /// commit the preset to non-volatile storage on the device.
  Future<void> sendToAmp(Preset preset, int slotIndex) async {
    if (slotIndex < 0 || slotIndex > 6) return;
    state = state.copyWith(isSending: true, clearError: true);
    // TODO: Serialize preset.toBytes() and send via NUX SysEx preset-write
    // (0x0B + 128-byte preset blob). Blocked on preset.dart byte-layout fix.
    final updated = List<Preset?>.from(state.devicePresets);
    updated[slotIndex] = preset.copyWith(slotIndex: slotIndex);
    state = state.copyWith(devicePresets: updated, isSending: false);
  }

  /// Persist the amp's active model + live preset + FX A/B to flash
  /// [slotIndex] (0–6) with NS op2.
  ///
  /// [modelCrc] is NP page 5, [livePreset] the 128 bytes just read with
  /// `0x0C`, [bufferSamples] NP page 24 & 0xFF; the amp refuses the save if
  /// any of them is stale.
  Future<void> saveToAmp(
    int slotIndex, {
    required int modelCrc,
    required List<int> livePreset,
    required int bufferSamples,
    required String name,
    List<int>? modelSha256,
  }) async {
    if (slotIndex < 0 || slotIndex > 6) return;
    state = state.copyWith(isSending: true, clearError: true);
    try {
      final saveMsg = buildNsSave(
        slot: slotIndex,
        modelCrc: modelCrc,
        livePreset: livePreset,
        bufferSamples: bufferSamples,
        name: name,
        modelSha256: modelSha256,
        nonce: _nonces.next32(),
      );
      await _ref.read(connectionProvider.notifier).sendMidi(saveMsg);
    } catch (e) {
      state = state.copyWith(errorMessage: e.toString(), isSending: false);
      return;
    }
    state = state.copyWith(isSending: false);
  }

  /// Populate device slots from BLE read (called after connecting).
  void setDevicePresets(List<Preset?> presets) {
    assert(presets.length == 7, 'Must supply exactly 7 slots');
    state = state.copyWith(devicePresets: presets);
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Provider
// ─────────────────────────────────────────────────────────────────────────────

/// Global patches state provider.
final patchesProvider =
    StateNotifierProvider<PatchesNotifier, PatchesState>(
  (ref) => PatchesNotifier(ref),
);
