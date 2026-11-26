/// TONE3000 catalog helpers — NamCapture mapping and CRC32.
///
/// Imported by [Tone3000Client]. Separated so the catalog model logic
/// can be tested independently of the HTTP client.
library;

import '../models/nam_capture.dart';

// ═══════════════════════════════════════════════════════════════════════════
//  Catalog result type
// ═══════════════════════════════════════════════════════════════════════════

/// A page of catalog results returned by [Tone3000Client.searchModels].
///
/// [captures] are pre-mapped [NamCapture] objects with placeholder hashes
/// (prefix `tone3000:<id>`) until the user downloads the actual file.
/// [page] and [totalPages] mirror the API pagination fields.
typedef CatalogPage = ({
  List<NamCapture> captures,
  int page,
  int totalPages,
});

// ═══════════════════════════════════════════════════════════════════════════
//  CRC32 (IEEE 802.3 / PKZIP polynomial)
// ═══════════════════════════════════════════════════════════════════════════

/// CRC32 checksum matching the NAM A2 Lite binary slot header.
///
/// The firmware stores `crc32(slot[32..7516])` at slot offset 20 (LE uint32).
/// Used by the BLE transfer layer to verify slot integrity before upload.
int crc32(List<int> bytes) {
  var crc = 0xffffffff;
  for (final byte in bytes) {
    crc ^= byte;
    for (var bit = 0; bit < 8; bit++) {
      crc = (crc >>> 1) ^ ((crc & 1) != 0 ? 0xedb88320 : 0);
    }
  }
  return (crc ^ 0xffffffff) & 0xffffffff;
}

// ═══════════════════════════════════════════════════════════════════════════
//  TONE3000 → NamCapture mapping helpers
// ═══════════════════════════════════════════════════════════════════════════

/// Map a TONE3000 tone JSON object (from catalog or detail endpoint) to a
/// [NamCapture].
///
/// [model] is the matching model entry from `/api/v1/models` (optional —
/// provided when the user has already selected a specific model variant).
/// [bytes] and [hash] are set only after a successful download; until then
/// [sha256Hash] is a stable placeholder `tone3000:<id>` and [sizeBytes] is 0.
NamCapture toneToCapture(
  Map<String, dynamic> tone, {
  Map<String, dynamic>? model,
  List<int>? bytes,
  String? hash,
}) {
  final id = tone['id'];
  final title = (tone['title'] as String?) ?? 'Unknown';
  final gearRaw = (tone['gear_type'] as String?) ?? '';
  final creator = tone['user'];
  final creatorName =
      creator is Map ? creator['username'] as String? : null;
  final images = tone['images'];
  final firstImage = images is List && images.isNotEmpty
      ? images.first as Map?
      : null;
  final imageUrl = firstImage?['url'] as String?;

  return NamCapture(
    name: title,
    sha256Hash: hash ?? 'tone3000:$id',
    sizeBytes: bytes?.length ?? 0,
    gearType: parseGearType(gearRaw),
    modelType: NamModelType.a2Lite,
    metadata: NamCaptureMetadata(
      tone3000Id: '$id',
      imageUrl: imageUrl,
      creatorName: creatorName,
      downloadCount: (tone['download_count'] as int?) ?? 0,
      description: tone['description'] as String?,
      license: (tone['license'] ?? model?['license']) as String?,
    ),
  );
}

/// Map TONE3000 `gear_type` string to [NamGearType].
///
/// Extended gear types (drive, comp, gate, mod, delay, reverb, eq, multi)
/// are added by the parallel agent working on nam_capture.dart.
NamGearType parseGearType(String raw) => switch (raw) {
      'amp-cab' || 'amp_cab' => NamGearType.ampCab,
      'cab' => NamGearType.cab,
      'drive' || 'overdrive' || 'distortion' => NamGearType.drive,
      'comp' || 'compressor' => NamGearType.comp,
      'gate' || 'noise-gate' || 'noise_gate' => NamGearType.gate,
      'mod' || 'modulation' => NamGearType.mod,
      'delay' => NamGearType.delay,
      'reverb' => NamGearType.reverb,
      'eq' || 'equalizer' => NamGearType.eq,
      'multi' || 'multi-fx' || 'multi_fx' => NamGearType.multi,
      'pedal' => NamGearType.pedal,
      _ => NamGearType.amp,
    };

// ═══════════════════════════════════════════════════════════════════════════
//  Redirect validation
// ═══════════════════════════════════════════════════════════════════════════

/// Throw [ArgumentError] if [next] is not a safe HTTPS redirect target.
///
/// Requirements: https scheme, port 443, non-empty host, no userinfo,
/// no fragment. These rules protect against leaking the bearer token
/// to untrusted origins.
void validateRedirect(Uri next) {
  if (next.scheme != 'https' ||
      next.host.isEmpty ||
      next.userInfo.isNotEmpty ||
      next.hasFragment ||
      next.port != 443) {
    throw ArgumentError('Untrusted model download redirect: $next');
  }
}
