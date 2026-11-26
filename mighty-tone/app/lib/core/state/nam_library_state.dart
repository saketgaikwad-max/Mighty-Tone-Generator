import 'dart:io';

import 'package:crypto/crypto.dart';
import 'package:equatable/equatable.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:hive_flutter/hive_flutter.dart';
import 'package:path_provider/path_provider.dart';

import '../models/nam_capture.dart';
import '../protocol/tone3000_client.dart';
import '../protocol/tone3000_catalog.dart';
import 'tone3000_session.dart';

export 'tone3000_session.dart';

// tone3000AuthProvider is exported via tone3000_session.dart above.

// ─────────────────────────────────────────────────────────────────────────────
//  NAM library state
// ─────────────────────────────────────────────────────────────────────────────

class NamLibraryState extends Equatable {
  /// Device's 7 amp slots. Null = empty.
  final List<NamCapture?> deviceCaptures;

  /// Captures stored locally on the phone.
  final List<NamCapture> localCaptures;

  /// TONE3000 OAuth session (UI state).
  final Tone3000Session tone3000Session;

  final bool isTransferring;
  final double transferProgress;
  final String? transferMessage;

  /// Maximum on-device storage bytes (7 slots × ~52 KB each).
  final int totalStorageBytes;

  /// Captures returned by the last [browseTone3000] call.
  final List<NamCapture> browseCatalog;
  final bool isBrowsing;
  final String? browseError;
  final int browsePage;
  final int browseTotalPages;

  /// TONE3000 tone IDs (metadata.tone3000Id) whose A2-Lite compatibility has
  /// been validated locally (weight count == 1871, strict §4.1 check).
  ///
  /// Once a tone ID appears here, callers know the capture is confirmed
  /// A2-Lite compatible without re-downloading for validation. Populated
  /// by [NamLibraryNotifier.downloadCapture] on successful download.
  final Set<String> compatibleIds;

  const NamLibraryState({
    this.deviceCaptures = const [null, null, null, null, null, null, null],
    this.localCaptures = const [],
    this.tone3000Session = const Tone3000Session.loggedOut(),
    this.isTransferring = false,
    this.transferProgress = 0.0,
    this.transferMessage,
    this.totalStorageBytes = 7 * 52 * 1024,
    this.browseCatalog = const [],
    this.isBrowsing = false,
    this.browseError,
    this.browsePage = 1,
    this.browseTotalPages = 1,
    this.compatibleIds = const <String>{},
  });

  // ---- Computed ----

  int get usedStorageBytes => deviceCaptures
      .where((c) => c != null)
      .fold(0, (s, c) => s + c!.sizeBytes);

  int get deviceSlotCount => deviceCaptures.where((c) => c != null).length;
  int get freeDeviceSlots => 7 - deviceSlotCount;
  bool get hasDeviceSpace => freeDeviceSlots > 0;

  int? get firstEmptySlot {
    for (var i = 0; i < deviceCaptures.length; i++) {
      if (deviceCaptures[i] == null) return i;
    }
    return null;
  }

  NamCapture? findByHash(String hash) {
    for (final c in deviceCaptures) {
      if (c?.sha256Hash == hash) return c;
    }
    for (final c in localCaptures) {
      if (c.sha256Hash == hash) return c;
    }
    return null;
  }

  NamLibraryState copyWith({
    List<NamCapture?>? deviceCaptures,
    List<NamCapture>? localCaptures,
    Tone3000Session? tone3000Session,
    bool? isTransferring,
    double? transferProgress,
    String? transferMessage,
    bool clearTransferMessage = false,
    int? totalStorageBytes,
    List<NamCapture>? browseCatalog,
    bool? isBrowsing,
    String? browseError,
    bool clearBrowseError = false,
    int? browsePage,
    int? browseTotalPages,
    Set<String>? compatibleIds,
  }) =>
      NamLibraryState(
        deviceCaptures: deviceCaptures ?? this.deviceCaptures,
        localCaptures: localCaptures ?? this.localCaptures,
        tone3000Session: tone3000Session ?? this.tone3000Session,
        isTransferring: isTransferring ?? this.isTransferring,
        transferProgress: transferProgress ?? this.transferProgress,
        transferMessage: clearTransferMessage
            ? null
            : (transferMessage ?? this.transferMessage),
        totalStorageBytes: totalStorageBytes ?? this.totalStorageBytes,
        browseCatalog: browseCatalog ?? this.browseCatalog,
        isBrowsing: isBrowsing ?? this.isBrowsing,
        browseError:
            clearBrowseError ? null : (browseError ?? this.browseError),
        browsePage: browsePage ?? this.browsePage,
        browseTotalPages: browseTotalPages ?? this.browseTotalPages,
        compatibleIds: compatibleIds ?? this.compatibleIds,
      );

  @override
  List<Object?> get props => [
        deviceCaptures,
        localCaptures,
        tone3000Session,
        isTransferring,
        transferProgress,
        browseCatalog,
        isBrowsing,
        browseError,
        compatibleIds,
      ];
}

// ─────────────────────────────────────────────────────────────────────────────
//  Notifier
// ─────────────────────────────────────────────────────────────────────────────

class NamLibraryNotifier extends StateNotifier<NamLibraryState> {
  final Tone3000Client _client;
  final Ref _ref;

  NamLibraryNotifier(this._client, this._ref) : super(_loadInitialState()) {
    // Schedule background cleanup of Hive entries whose on-disk files are gone.
    Future.microtask(_cleanupStaleHiveEntries);
  }

  // ── Hive bootstrap ───────────────────────────────────────────────────────

  /// Synchronously loads persisted [localCaptures] from the already-open Hive
  /// box so the UI shows the library immediately on first build.
  ///
  /// Any entry whose stored `filePath` no longer exists on disk is silently
  /// skipped (the background [_cleanupStaleHiveEntries] removes it from Hive).
  /// Corrupt / unreadable entries are skipped without crashing.
  static NamLibraryState _loadInitialState() {
    final captures = <NamCapture>[];
    try {
      final box = Hive.box<Map>('nam_captures');
      for (final raw in box.values) {
        try {
          final m = Map<String, dynamic>.from(raw);
          final filePath = m['filePath'] as String?;
          if (filePath != null && !File(filePath).existsSync()) continue;
          captures.add(NamCapture.fromMap(m));
        } catch (_) {
          // Corrupt entry — skip silently.
        }
      }
    } catch (_) {
      // Box not yet open or other Hive error — start with an empty list.
    }
    return NamLibraryState(localCaptures: captures);
  }

  /// Removes Hive entries whose `filePath` no longer exists on disk.
  /// Runs asynchronously in the background; never updates UI state.
  Future<void> _cleanupStaleHiveEntries() async {
    try {
      final box = Hive.box<Map>('nam_captures');
      final staleKeys = <dynamic>[];
      for (final entry in box.toMap().entries) {
        try {
          final m = Map<String, dynamic>.from(entry.value as Map);
          final filePath = m['filePath'] as String?;
          if (filePath != null && !File(filePath).existsSync()) {
            staleKeys.add(entry.key);
          }
        } catch (_) {
          staleKeys.add(entry.key); // Corrupt entry — delete it.
        }
      }
      for (final key in staleKeys) {
        await box.delete(key);
      }
    } catch (_) {
      // ignore
    }
  }

  // ---- Device ----

  Future<void> loadFromDevice() async {
    // TODO: Send NAM SysEx query (NA command) and parse response.
  }

  // ---- TONE3000 session ----

  /// Delegate to [Tone3000AuthNotifier.signIn] for the full PKCE OAuth flow.
  ///
  /// The UI should prefer calling `ref.read(tone3000AuthProvider.notifier).signIn()`
  /// directly; this wrapper exists for callers that already hold a reference
  /// to this notifier.
  Future<void> loginToTone3000() =>
      _ref.read(tone3000AuthProvider.notifier).signIn();

  /// Delegate to [Tone3000AuthNotifier.signOut].
  Future<void> logoutTone3000() =>
      _ref.read(tone3000AuthProvider.notifier).signOut();

  // ---- TONE3000 catalog browse ----

  Future<void> browseTone3000(
    String query,
    NamGearType? gearType,
    int page,
  ) async {
    state = state.copyWith(isBrowsing: true, clearBrowseError: true);
    try {
      final gearStr = gearType != null ? _gearTypeToApiString(gearType) : '';
      final result = await _client.searchModels(
        query: query,
        page: page,
        gearType: gearStr,
      );
      state = state.copyWith(
        browseCatalog: result.captures,
        browsePage: result.page,
        browseTotalPages: result.totalPages,
        isBrowsing: false,
      );
    } catch (e) {
      state =
          state.copyWith(isBrowsing: false, browseError: e.toString());
    }
  }

  // ---- Downloads ----

  Future<void> downloadCapture(String toneId) async {
    final id = int.tryParse(toneId);
    if (id == null) return;
    state = state.copyWith(
      isTransferring: true,
      transferProgress: 0.0,
      transferMessage: 'Downloading from TONE3000...',
    );
    try {
      // Tone3000Client.downloadCapture validates weight count == 1871 (§4.1)
      // before returning. If validation fails it throws ToneApiException.
      final capture = await _client.downloadCapture(
        id,
        onProgress: (p) => updateTransferProgress(p, 'Downloading...'),
      );
      await addLocalCapture(capture.copyWith(isOnDevice: true));
      // Record the tone as validated so future auditions skip the weight check.
      final t3kId = capture.metadata.tone3000Id;
      state = state.copyWith(
        isTransferring: false,
        transferProgress: 1.0,
        clearTransferMessage: true,
        compatibleIds: t3kId != null
            ? {...state.compatibleIds, t3kId}
            : state.compatibleIds,
      );
    } catch (e) {
      state = state.copyWith(
        isTransferring: false,
        browseError: e.toString(),
        clearTransferMessage: true,
      );
    }
  }

  // ---- Device transfers ----

  Future<void> transferToDevice(NamCapture capture, int slotIndex) async {
    if (slotIndex < 0 || slotIndex > 6) return;
    state = state.copyWith(
      isTransferring: true,
      transferProgress: 0.0,
      transferMessage:
          'Uploading ${capture.name} to slot ${slotIndex + 1}...',
    );
    // TODO: Send NAM SysEx upload (NU command) via BLE.
    final updated = List<NamCapture?>.from(state.deviceCaptures);
    updated[slotIndex] = capture.copyWith(ampSlotIndex: slotIndex);
    state = state.copyWith(
      deviceCaptures: updated,
      isTransferring: false,
      transferProgress: 1.0,
      clearTransferMessage: true,
    );
  }

  /// Alias for [transferToDevice].
  Future<void> loadCaptureToAmp(NamCapture capture, int slotIndex) =>
      transferToDevice(capture, slotIndex);

  Future<void> offloadFromDevice(int slotIndex) async {
    if (slotIndex < 0 || slotIndex > 6) return;
    final capture = state.deviceCaptures[slotIndex];
    if (capture == null) return;
    // TODO: Send NAM SysEx delete command via BLE.
    final updated = List<NamCapture?>.from(state.deviceCaptures);
    updated[slotIndex] = null;
    var local = List<NamCapture>.from(state.localCaptures);
    if (!local.any((c) => c.sha256Hash == capture.sha256Hash)) {
      final localCapture = capture.copyWith(clearAmpSlot: true);
      local.add(localCapture);
      // Persist the offloaded capture so it survives app restarts.
      try {
        await Hive.box<Map>('nam_captures')
            .put(capture.sha256Hash, localCapture.toMap());
      } catch (_) {
        // ignore
      }
    }
    state = state.copyWith(deviceCaptures: updated, localCaptures: local);
  }

  // ---- Local library ----

  /// Adds [capture] to [localCaptures] and persists it to the Hive box.
  ///
  /// Pass [filePath] for locally-imported `.nam` files so that the
  /// file-existence check in [_loadInitialState] works on future startups.
  /// TONE3000-downloaded captures may omit [filePath].
  Future<void> addLocalCapture(NamCapture capture, {String? filePath}) async {
    if (state.localCaptures.any((c) => c.sha256Hash == capture.sha256Hash)) {
      return;
    }
    state = state.copyWith(
        localCaptures: [...state.localCaptures, capture]);
    // Persist to Hive so the capture survives app restarts.
    try {
      final box = Hive.box<Map>('nam_captures');
      final map = Map<String, dynamic>.from(capture.toMap());
      if (filePath != null) map['filePath'] = filePath;
      await box.put(capture.sha256Hash, map);
    } catch (_) {
      // Non-fatal: capture is in memory even if Hive write fails.
    }
  }

  Future<void> removeLocalCapture(String sha256Hash) async {
    state = state.copyWith(
      localCaptures: state.localCaptures
          .where((c) => c.sha256Hash != sha256Hash)
          .toList(),
    );
    try {
      await Hive.box<Map>('nam_captures').delete(sha256Hash);
    } catch (_) {
      // ignore
    }
  }

  Future<void> deleteCapture(String sha256) async {
    final deviceIdx = state.deviceCaptures
        .indexWhere((c) => c?.sha256Hash == sha256);
    if (deviceIdx >= 0) await offloadFromDevice(deviceIdx);
    await removeLocalCapture(sha256);
  }

  void updateTransferProgress(double progress, [String? message]) {
    state = state.copyWith(
      transferProgress: progress.clamp(0.0, 1.0),
      transferMessage: message,
    );
  }

  // ---- Local file import ----

  /// Import a .nam file from the phone filesystem into the local library.
  ///
  /// Steps:
  ///   1. Read bytes → compute SHA-256 (deduplicates identical files)
  ///   2. Copy file to <appDocuments>/nam_captures/<hash>.nam
  ///   3. Create a [NamCapture] record and add it to [localCaptures]
  ///
  /// Throws if the file cannot be read or copied.
  Future<void> importFromPath(String filePath, String fileName) async {
    // 1. Read bytes and compute SHA-256
    final sourceFile = File(filePath);
    final bytes = await sourceFile.readAsBytes();
    final hash = sha256.convert(bytes).toString();

    // 2. Skip silently if the same file is already in the library
    if (state.localCaptures.any((c) => c.sha256Hash == hash)) return;

    // 3. Copy to <appDocuments>/nam_captures/<hash>.nam
    final appDir = await getApplicationDocumentsDirectory();
    final destDir = Directory('${appDir.path}/nam_captures');
    if (!await destDir.exists()) {
      await destDir.create(recursive: true);
    }
    final destFile = File('${destDir.path}/$hash.nam');
    await sourceFile.copy(destFile.path);

    // 4. Derive a human-readable display name from the filename
    final displayName = fileName
        .replaceAll(RegExp(r'\.nam$', caseSensitive: false), '')
        .replaceAll(RegExp(r'[-_]+'), ' ')
        .trim();

    // 5. Build the NamCapture record and add to local library
    //
    // Field mapping from task spec → actual model:
    //   id             → sha256Hash (SHA-256 of bytes is the unique key)
    //   author         → metadata.creatorName
    //   filePath       → not modelled; file stored at destFile.path by hash
    //   isOnPhone      → isOnDevice: true
    //   isOnAmp        → ampSlotIndex: null (default)
    //   NamCaptureType → NamGearType.amp (default; user can reclassify later)
    final capture = NamCapture(
      name: displayName.isEmpty ? fileName : displayName,
      sha256Hash: hash,
      sizeBytes: bytes.length,
      gearType: NamGearType.amp, // default; TODO: infer from filename or header
      modelType: NamModelType.a2Lite,
      metadata: const NamCaptureMetadata(creatorName: 'LOCAL IMPORT'),
      isOnDevice: true,
    );

    await addLocalCapture(capture, filePath: destFile.path);
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Helpers + providers
// ─────────────────────────────────────────────────────────────────────────────

/// Convert [NamGearType] to the TONE3000 API gear string.
/// Extended types (drive, comp, gate, mod, delay, reverb, eq, multi) are
/// added by the parallel agent on nam_capture.dart; the wildcard branch
/// uses the enum variant name as a safe fallback.
String _gearTypeToApiString(NamGearType type) => switch (type) {
      NamGearType.amp => 'amp',
      NamGearType.ampCab => 'amp-cab',
      NamGearType.cab => 'cab',
      NamGearType.pedal => 'pedal',
      _ => type.name.toLowerCase(),
    };

final namLibraryProvider =
    StateNotifierProvider<NamLibraryNotifier, NamLibraryState>(
  (ref) => NamLibraryNotifier(ref.watch(tone3000ClientProvider), ref),
);

final deviceCapturesProvider = Provider<List<NamCapture?>>(
  (ref) => ref.watch(namLibraryProvider).deviceCaptures,
);

final localCapturesProvider = Provider<List<NamCapture>>(
  (ref) => ref.watch(namLibraryProvider).localCaptures,
);

/// Auth session for the TONE3000 UI.
///
/// Reads directly from [tone3000AuthProvider] so that the browse sheet and
/// settings screen react to sign-in / sign-out changes from [Tone3000AuthNotifier].
/// (The [NamLibraryState.tone3000Session] field is kept for backward
/// compatibility but is no longer the source of truth for auth status.)
final tone3000SessionProvider = Provider<Tone3000Session>(
  (ref) => ref.watch(tone3000AuthProvider),
);

final isTransferringProvider = Provider<bool>(
  (ref) => ref.watch(namLibraryProvider).isTransferring,
);
