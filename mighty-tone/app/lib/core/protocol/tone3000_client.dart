// TONE3000 OAuth PKCE API client.
// See tone3000_auth.dart for auth types, tone3000_catalog.dart for
// NamCapture mapping, and docs/TONE3000-API.md for the API spec.
library;

import 'dart:async';
import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;

import '../models/nam_capture.dart';
import 'tone3000_auth.dart';
import 'tone3000_catalog.dart';

export 'tone3000_auth.dart';
export 'tone3000_catalog.dart' show CatalogPage, crc32;

class Tone3000Client {
  static final origin = Uri.parse('https://www.tone3000.com');

  final String clientId;
  final http.Client httpClient;
  final DateTime Function() now;
  final ToneSessionStore? sessionStore;

  Future<void> _storageWork = Future.value();
  ToneSession? _session;
  Future<void>? _refreshing;
  int _epoch = 0;

  bool get connected => _session != null;

  Tone3000Client(
    this.clientId, {
    http.Client? httpClient,
    DateTime Function()? now,
    this.sessionStore,
  })  : httpClient = httpClient ?? http.Client(),
        now = now ?? DateTime.now {
    if (!clientId.startsWith('t3k_pub_')) {
      throw ArgumentError('Use a TONE3000 publishable client ID (t3k_pub_…)');
    }
  }

  // ── Session persistence ─────────────────────────────────────────────────

  Future<void> _persistSession() {
    final s = _session;
    final value = s == null
        ? null
        : jsonEncode({
            'client_id': clientId,
            'access': s.access,
            'refresh': s.refresh,
            'expires': s.expires.millisecondsSinceEpoch,
          });
    final next = _storageWork.catchError((_) {}).then((_) async {
      if (sessionStore != null) await sessionStore!.write(clientId, value);
    });
    _storageWork = next;
    return next;
  }

  /// Restore a previously persisted session on app launch.
  Future<void> restoreSession() async {
    if (sessionStore == null || _session != null) return;
    final epoch = _epoch;
    await _storageWork.catchError((_) {});
    final text = await sessionStore!.read(clientId);
    if (epoch != _epoch || text == null) return;
    try {
      if (text.length > 16384) throw const FormatException();
      final j = jsonDecode(text);
      if (j is! Map ||
          j['client_id'] != clientId ||
          j['access'] is! String ||
          j['refresh'] is! String ||
          (j['access'] as String).isEmpty ||
          (j['refresh'] as String).isEmpty ||
          j['expires'] is! int) {
        throw const FormatException();
      }
      _session = ToneSession(j['access'], j['refresh'],
          DateTime.fromMillisecondsSinceEpoch(j['expires']));
    } catch (_) {
      await sessionStore!.write(clientId, null);
    }
  }

  // ── OAuth PKCE ──────────────────────────────────────────────────────────

  /// Begin an OAuth PKCE flow. Open [AuthorizationFlow.url] in a WebView;
  /// intercept the redirect and pass its URI to [complete].
  AuthorizationFlow authorize(Uri redirect, {bool selectTone = false}) {
    final rand = Random.secure();
    String rb(int n) => base64Url
        .encode(List.generate(n, (_) => rand.nextInt(256)))
        .replaceAll('=', '');
    final verifier = rb(32), state = rb(32);
    final challenge = base64Url
        .encode(sha256.convert(ascii.encode(verifier)).bytes)
        .replaceAll('=', '');
    return AuthorizationFlow(
      redirect,
      origin.replace(
        path: '/api/v1/oauth/authorize',
        queryParameters: {
          'client_id': clientId,
          'redirect_uri': '$redirect',
          'response_type': 'code',
          'code_challenge': challenge,
          'code_challenge_method': 'S256',
          'state': state,
          'prompt': 'select_tone',
          'architecture': '2',
          'format': 'nam',
          'preview': 'false',
          'menubar': 'true',
        },
      ),
      verifier,
      state,
      needsTone: selectTone,
    );
  }

  /// Shorthand for [authorize] with tone selection enabled.
  AuthorizationFlow select(Uri redirect) =>
      authorize(redirect, selectTone: true);

  /// Complete the OAuth flow after the WebView lands on the redirect URI.
  /// Returns the selected tone ID, or null if canceled / needsTone is false.
  Future<int?> complete(AuthorizationFlow flow, Uri callback) async {
    if (flow.consumed ||
        callback.replace(query: '', fragment: '') !=
            flow.redirect.replace(query: '', fragment: '') ||
        callback.hasFragment ||
        callback.queryParametersAll.values.any((v) => v.length != 1) ||
        callback.queryParameters['state'] != flow.state) {
      throw ToneApiException('Unexpected sign-in callback');
    }
    flow.consumed = true;
    final p = callback.queryParameters;
    if (p.containsKey('error')) {
      throw ToneApiException('TONE3000 sign-in was declined or failed');
    }
    final code = p['code'];
    if (code != null && code.isNotEmpty) {
      final epoch = ++_epoch;
      _session = null;
      final s = await _token({
        'grant_type': 'authorization_code',
        'code': code,
        'code_verifier': flow.verifier,
        'redirect_uri': '${flow.redirect}',
        'client_id': clientId,
      });
      if (epoch != _epoch) throw ToneApiException('Sign-in was superseded');
      _session = s;
      await _persistSession();
    } else if (p['canceled'] != 'true') {
      throw ToneApiException('Missing sign-in code');
    }
    if (p['canceled'] == 'true') return null;
    if (!flow.needsTone) return null;
    final tone = int.tryParse(p['tone_id'] ?? '');
    if (tone == null || tone <= 0) throw ToneApiException('No tone selected');
    return tone;
  }

  Future<void> signOut() { _epoch++; _session = null; return _persistSession(); }
  void disconnect() => unawaited(signOut().catchError((_) {}));
  void close() { _epoch++; _session = null; httpClient.close(); }

  // ── Catalog API ─────────────────────────────────────────────────────────

  /// Browse raw tone catalog JSON.
  /// [collection] ∈ {trending, latest, favorited, downloaded, created}.
  /// trending/latest are single-page feeds.
  Future<Map<String, dynamic>> browseTones({
    String collection = 'latest',
    String gear = '',
    int page = 1,
  }) async {
    if (!['trending', 'latest', 'favorited', 'downloaded', 'created']
        .contains(collection)) {
      throw ArgumentError('Invalid collection: $collection');
    }
    if (page < 1 || page > 100) throw ArgumentError('Page must be 1-100');
    final bounded = collection == 'trending' || collection == 'latest';
    if (bounded && page != 1) throw ArgumentError('Feed is bounded to page 1');
    return _object(await _get(origin.replace(
      path: '/api/v1/tones/$collection',
      queryParameters: {
        if (!bounded) 'page': '$page',
        if (!bounded) 'page_size': '20',
        if (gear.isNotEmpty && collection != 'latest') 'gear': gear,
      },
    )));
  }

  /// Browse the catalog and map results to [NamCapture] objects.
  ///
  /// When [query] is non-empty, delegates to [searchTones] for server-side
  /// text search. When empty, returns the [collection] feed (trending/latest)
  /// or a paginated personal collection filtered by [gearType].
  Future<CatalogPage> searchModels({
    String query = '',
    int page = 1,
    String gearType = '',
    String collection = 'latest',
  }) async {
    // Route text queries through the real server-side search endpoint.
    if (query.isNotEmpty) {
      return searchTones(query: query, gears: gearType, page: page);
    }
    final raw = await browseTones(
        collection: collection, gear: gearType, page: page);
    final data = raw['data'];
    final captures = <NamCapture>[];
    if (data is List) {
      for (final item in data) {
        if (item is Map<String, dynamic>) captures.add(toneToCapture(item));
      }
    }
    return (
      captures: captures,
      page: (raw['page'] as int?) ?? page,
      totalPages: (raw['total_pages'] as int?) ?? 1,
    );
  }

  /// Search the TONE3000 catalog using the real server-side search endpoint.
  ///
  /// Always sends `architecture=2` so only A2 / A2 Lite captures are returned.
  /// When no filter parameters are provided, falls back to [searchModels] with
  /// the default `latest` collection so the browse screen shows something
  /// useful on first load.
  ///
  /// Rate-limited — retries automatically up to 2 times when the server
  /// returns 429, honouring the `Retry-After` header.
  ///
  /// Parameters:
  /// - [query]  Free-text search (title, creator, tags).
  /// - [makes]  Comma-separated canonical make slugs, e.g. `"marshall,fender"`.
  /// - [tags]   Comma-separated tag slugs, e.g. `"clean,crunch"`.
  /// - [gears]  Underscore-separated gear-type strings, e.g. `"amp_amp-cab"`.
  /// - [sort]   Sort order. Defaults to `downloads-all-time`.
  /// - [page]   1-indexed page number (1–100).
  ///
  /// Throws [ToneApiException] with status 401 when the user is not signed in.
  Future<CatalogPage> searchTones({
    String query = '',
    String makes = '',
    String tags = '',
    String gears = '',
    String sort = 'downloads-all-time',
    int page = 1,
  }) async {
    if (_session == null) {
      throw ToneApiException(
          'Sign in to TONE3000 to search amp captures', 401);
    }
    if (page < 1 || page > 100) throw ArgumentError('Page must be 1–100');

    // No filters → trending/latest fallback (avoids hitting the search path).
    final hasFilters = query.isNotEmpty ||
        makes.isNotEmpty ||
        tags.isNotEmpty ||
        gears.isNotEmpty;
    if (!hasFilters) {
      return searchModels(page: page);
    }

    final raw = _object(await _rateLimitedGet(origin.replace(
      path: '/api/v1/tones/search',
      queryParameters: {
        if (query.isNotEmpty) 'query': query,
        if (makes.isNotEmpty) 'makes': makes,
        if (tags.isNotEmpty) 'tags': tags,
        if (gears.isNotEmpty) 'gears': gears,
        'architecture': '2',
        'sort': sort,
        'page': '$page',
      },
    )));

    final data = raw['data'];
    final captures = <NamCapture>[];
    if (data is List) {
      for (final item in data) {
        if (item is Map<String, dynamic>) captures.add(toneToCapture(item));
      }
    }
    return (
      captures: captures,
      page: (raw['page'] as int?) ?? page,
      totalPages: (raw['total_pages'] as int?) ?? 1,
    );
  }

  /// Resolve make names for the AI planning step.
  ///
  /// Pass a partial name (e.g. `"dumble"`) to find the canonical make slug
  /// before constructing a [searchTones] `makes=` filter. The returned list
  /// typically contains objects like `{id, name, slug}`.
  ///
  /// Rate-limited — retries automatically up to 2 times on 429.
  ///
  /// Throws [ToneApiException] with status 401 when not signed in.
  Future<List<Map<String, dynamic>>> makeSearch(String query) async {
    if (_session == null) {
      throw ToneApiException(
          'Sign in to TONE3000 to resolve make names', 401);
    }
    final r = await _rateLimitedGet(origin.replace(
      path: '/api/v1/makes',
      queryParameters: {if (query.isNotEmpty) 'query': query},
    ));
    final obj = _object(r);
    final data = obj['data'];
    if (data is List) {
      return data.whereType<Map<String, dynamic>>().toList();
    }
    return [];
  }

  /// Resolve tag names for the AI planning step.
  ///
  /// Pass a partial name (e.g. `"crunch"`) to find canonical tag slugs
  /// before constructing a [searchTones] `tags=` filter. The returned list
  /// typically contains objects like `{id, name, slug}`.
  ///
  /// Rate-limited — retries automatically up to 2 times on 429.
  ///
  /// Throws [ToneApiException] with status 401 when not signed in.
  Future<List<Map<String, dynamic>>> tagSearch(String query) async {
    if (_session == null) {
      throw ToneApiException('Sign in to TONE3000 to resolve tags', 401);
    }
    final r = await _rateLimitedGet(origin.replace(
      path: '/api/v1/tags',
      queryParameters: {if (query.isNotEmpty) 'query': query},
    ));
    final obj = _object(r);
    final data = obj['data'];
    if (data is List) {
      return data.whereType<Map<String, dynamic>>().toList();
    }
    return [];
  }

  /// Get detail JSON for a specific tone.
  Future<Map<String, dynamic>> getToneDetail(int id) async {
    if (id <= 0) throw ArgumentError('Invalid tone ID');
    return _object(await _get(origin.replace(
        path: '/api/v1/tones/$id', queryParameters: {'architecture': '2'})));
  }

  /// List model variants for a tone. Response: `{data[], total_pages}`.
  Future<Map<String, dynamic>> getModels(int toneId, {int page = 1}) async {
    if (toneId <= 0 || page < 1) throw ArgumentError('Invalid model page');
    return _object(await _get(origin.replace(
        path: '/api/v1/models',
        queryParameters: {
          'tone_id': '$toneId',
          'page': '$page',
          'page_size': '25',
          'architecture': '2',
        })));
  }

  // ── Download with progress ───────────────────────────────────────────────

  /// Download the best compatible NAM A2 model for [toneId] and return a
  /// fully populated [NamCapture]. [onProgress] receives 0.0 → 1.0.
  Future<NamCapture> downloadCapture(
    int toneId, {
    void Function(double)? onProgress,
  }) async {
    final detail = await getToneDetail(toneId);
    if (detail['format'] != 'nam') throw ToneApiException('Select a NAM tone');
    Map<String, dynamic>? model;
    for (var pg = 1; pg <= 4 && model == null; pg++) {
      final result = await getModels(toneId, page: pg);
      final data = result['data'];
      if (data is! List) throw ToneApiException('Unexpected model list');
      for (final row in data) {
        if (row is Map<String, dynamic> && isCompatible(row)) {
          model = row;
          break;
        }
      }
      final total = result['total_pages'];
      if (total is int && pg >= total) break;
    }
    if (model == null) throw ToneApiException('No compatible NAM A2 model found');
    final modelUrl = model['model_url'];
    if (modelUrl is! String || modelUrl.isEmpty) {
      throw ToneApiException('Model has no download URL');
    }
    final bytes = await _streamGet(Uri.parse(modelUrl), onProgress: onProgress);
    // Strict A2-Lite validation: NAM file must carry exactly 1871 weights (§4.1).
    if (!_a2LiteWeightCount(bytes)) {
      throw ToneApiException(
          'Downloaded model is not A2-Lite compatible (wrong weight count)');
    }
    final hash = sha256.convert(bytes).toString();
    return toneToCapture(detail, model: model, bytes: bytes, hash: hash);
  }

  /// Whether the catalog [model] entry is a candidate for A2-Lite download.
  ///
  /// This is a quick pre-filter on the architecture field. The definitive
  /// compatibility check (1871 weights) runs after the binary is downloaded
  /// via [_a2LiteWeightCount]. The `/tones/search` endpoint already passes
  /// `architecture=2`, so this guard is a safety net for direct model-list
  /// calls.
  static bool isCompatible(Map<String, dynamic> model) =>
      '${model['architecture_version']}' == '2';

  // ── HTTP plumbing ───────────────────────────────────────────────────────

  Future<ToneSession> _token(Map<String, String> form) async {
    final j = _object(await _send(origin.resolve('/api/v1/oauth/token'),
        form: form, limit: 16384));
    if (j['access_token'] is! String ||
        (j['access_token'] as String).isEmpty ||
        j['refresh_token'] is! String ||
        (j['refresh_token'] as String).isEmpty ||
        j['expires_in'] is! int || j['expires_in'] <= 0 ||
        (j['token_type'] as String?)?.toLowerCase() != 'bearer') {
      throw ToneApiException('Invalid token response');
    }
    return ToneSession(j['access_token'], j['refresh_token'],
        now().add(Duration(seconds: j['expires_in'] as int)));
  }

  Future<void> _refresh() async {
    if (_refreshing != null) return _refreshing!;
    final prev = _session;
    if (prev == null) throw ToneApiException('Connect TONE3000 first');
    final epoch = _epoch;
    final work = () async {
      try {
        final next = await _token({
          'grant_type': 'refresh_token',
          'refresh_token': prev.refresh,
          'client_id': clientId,
        });
        if (_epoch == epoch) { _session = next; await _persistSession(); }
      } on ToneApiException catch (e) {
        if (_epoch == epoch && (e.status == 400 || e.status == 401)) disconnect();
        rethrow;
      }
    }();
    _refreshing = work;
    try { await work; } finally {
      if (identical(_refreshing, work)) _refreshing = null;
    }
  }

  /// GET with automatic retry on 429 responses, honouring the `Retry-After`
  /// response header. Used for search, makes, and tags endpoints which are
  /// more tightly rate-limited than the catalog feed (100 req/min overall;
  /// search path is tighter still).
  ///
  /// Retries up to [maxRetries] times. Caps the delay at 30 s to avoid
  /// blocking the UI for unreasonably long. If retries are exhausted, the
  /// final 429 response is returned so [_object] can surface the error.
  Future<http.Response> _rateLimitedGet(
    Uri uri, {
    int limit = 1024 * 1024,
    int maxRetries = 2,
  }) async {
    for (var attempt = 0; attempt <= maxRetries; attempt++) {
      final r = await _get(uri, limit: limit);
      if (r.statusCode != 429) return r;
      if (attempt >= maxRetries) return r;
      final retryAfterRaw = r.headers['retry-after'];
      final delaySec =
          (int.tryParse(retryAfterRaw ?? '') ?? 5).clamp(1, 30);
      await Future.delayed(Duration(seconds: delaySec));
    }
    // Unreachable — satisfies Dart's control-flow analysis.
    throw ToneApiException('TONE3000 rate limit — try again later', 429);
  }

  Future<http.Response> _get(Uri uri,
      {int limit = 1024 * 1024, bool modelDownload = false}) async {
    if (_session == null) throw ToneApiException('Connect TONE3000 first');
    if (!_session!.expires.isAfter(now().add(const Duration(seconds: 60)))) {
      await _refresh();
    }
    if (_session == null) throw ToneApiException('Reconnect TONE3000');
    final tok = _session!.access;
    var r = await _send(uri,
        headers: {'Authorization': 'Bearer $tok'}, limit: limit,
        modelDownload: modelDownload);
    if (r.statusCode == 401) {
      if (_session?.access == tok) await _refresh();
      if (_session == null) throw ToneApiException('Reconnect TONE3000');
      r = await _send(uri,
          headers: {'Authorization': 'Bearer ${_session!.access}'}, limit: limit,
          modelDownload: modelDownload);
      if (r.statusCode == 401) disconnect();
    }
    return r;
  }

  /// Low-level send with redirect support and size cap. Used for all catalog
  /// calls and the token endpoint. For model downloads with progress use [_streamGet].
  Future<http.Response> _send(
    Uri uri, {
    Map<String, String> headers = const {},
    Map<String, String>? form,
    int limit = 1024 * 1024,
    bool modelDownload = false,
  }) async {
    _assertOrigin(uri);
    if (modelDownload &&
        (form != null ||
            !RegExp(r'^/api/v1/models/[1-9][0-9]*/download(?:/[^/]+)?$')
                .hasMatch(uri.path))) {
      throw ToneApiException('Invalid model download route');
    }
    var target = uri;
    var hdrs = Map<String, String>.from(headers);
    final visited = <Uri>{};
    for (var hop = 0;; hop++) {
      if (!visited.add(target)) throw ToneApiException('Redirect loop');
      final req = http.Request(form == null ? 'GET' : 'POST', target)
        ..followRedirects = false;
      req.headers.addAll(hdrs);
      if (form != null) req.bodyFields = form;
      final res = await httpClient.send(req).timeout(const Duration(seconds: 20));
      if (modelDownload && [301, 302, 303, 307, 308].contains(res.statusCode)) {
        await res.stream.listen((_) {}).cancel();
        final loc = res.headers['location'];
        if (hop >= 4 || loc == null || loc.isEmpty) {
          throw ToneApiException('Invalid model download redirect');
        }
        final next = target.resolve(loc);
        validateRedirect(next);
        if (next.origin != target.origin) hdrs = {};
        target = next; continue;
      }
      if (res.contentLength != null && res.contentLength! > limit) {
        await res.stream.listen((_) {}).cancel();
        throw ToneApiException('Response exceeds size limit');
      }
      final buf = BytesBuilder();
      await for (final chunk in res.stream.timeout(const Duration(seconds: 20))) {
        if (buf.length + chunk.length > limit) throw ToneApiException('Response exceeds size limit');
        buf.add(chunk);
      }
      return http.Response.bytes(buf.takeBytes(), res.statusCode, headers: res.headers);
    }
  }

  /// Streaming download with hop-by-hop redirect following and progress callbacks.
  /// Strips credentials when crossing origins (signed S3 URLs).
  Future<Uint8List> _streamGet(Uri uri,
      {void Function(double)? onProgress, int limit = 4 * 1024 * 1024}) async {
    if (_session == null) throw ToneApiException('Connect TONE3000 first');
    if (!_session!.expires.isAfter(now().add(const Duration(seconds: 60)))) {
      await _refresh();
    }
    if (_session == null) throw ToneApiException('Reconnect TONE3000');
    var target = uri;
    var hdrs = <String, String>{'Authorization': 'Bearer ${_session!.access}'};
    final visited = <Uri>{};
    for (var hop = 0;; hop++) {
      if (!visited.add(target)) throw ToneApiException('Redirect loop');
      final req = http.Request('GET', target)..followRedirects = false;
      req.headers.addAll(hdrs);
      final res = await httpClient.send(req).timeout(const Duration(seconds: 20));
      if ([301, 302, 303, 307, 308].contains(res.statusCode)) {
        await res.stream.listen((_) {}).cancel();
        final loc = res.headers['location'];
        if (hop >= 4 || loc == null || loc.isEmpty) {
          throw ToneApiException('Invalid model download redirect');
        }
        final next = target.resolve(loc);
        validateRedirect(next);
        if (next.origin != target.origin) hdrs = {};
        target = next; continue;
      }
      if (res.statusCode != 200) {
        await res.stream.listen((_) {}).cancel();
        throw ToneApiException('Model download failed', res.statusCode);
      }
      final cl = res.contentLength;
      if (cl != null && cl > limit) {
        await res.stream.listen((_) {}).cancel();
        throw ToneApiException('Model exceeds 4 MB size limit');
      }
      onProgress?.call(0.0);
      final buf = BytesBuilder();
      await for (final chunk in res.stream.timeout(const Duration(seconds: 60))) {
        buf.add(chunk);
        if (buf.length > limit) throw ToneApiException('Model exceeds 4 MB');
        if (onProgress != null && cl != null && cl > 0) onProgress(buf.length / cl);
      }
      onProgress?.call(1.0);
      return buf.takeBytes();
    }
  }

  /// Returns true if [bytes] is a valid NAM JSON file carrying exactly 1871
  /// weights — the strict A2-Lite requirement (§4.1 of the slot spec).
  ///
  /// Handles both a direct WaveNet model and a SlimmableContainer wrapper.
  /// Any parse error (malformed JSON, wrong type, etc.) returns false so
  /// we treat the download as incompatible rather than crashing.
  static bool _a2LiteWeightCount(Uint8List bytes) {
    try {
      final dynamic j = jsonDecode(utf8.decode(bytes));
      if (j is! Map) return false;
      if (j['architecture'] == 'SlimmableContainer') {
        final subs = j['config']?['submodels'];
        if (subs is! List) return false;
        // Accept if any submodel carries the A2-Lite weight count.
        return subs.any((sub) {
          final m = sub is Map ? sub['model'] : null;
          final w = m is Map ? m['weights'] : null;
          return w is List && w.length == 1871;
        });
      }
      final w = j['weights'];
      return w is List && w.length == 1871;
    } catch (_) {
      return false;
    }
  }

  Map<String, dynamic> _object(http.Response r) {
    if (r.statusCode != 200) {
      throw ToneApiException(
          r.statusCode == 429 ? 'TONE3000 rate limit — try again later'
                              : 'TONE3000 request failed',
          r.statusCode);
    }
    final dynamic data;
    try { data = jsonDecode(r.body); } on FormatException {
      throw ToneApiException('Unexpected TONE3000 response');
    }
    if (data is! Map<String, dynamic>) {
      throw ToneApiException('Unexpected TONE3000 response');
    }
    return data;
  }

  static void _assertOrigin(Uri uri) {
    if (uri.origin != origin.origin || uri.userInfo.isNotEmpty || uri.hasFragment) {
      throw ToneApiException('Untrusted request address');
    }
  }
}

// ═══════════════════════════════════════════════════════════════════════════
//  Riverpod providers
// ═══════════════════════════════════════════════════════════════════════════

/// TONE3000 publishable client ID.
/// Update [kTone3000ClientId] in tone3000_auth.dart — do not change this provider.
final tone3000ClientIdProvider = Provider<String>((_) => kTone3000ClientId);

/// Supply a [ToneSessionStore] implementation (e.g. flutter_secure_storage).
final tone3000SessionStoreProvider = Provider<ToneSessionStore?>((_) => null);

/// Global [Tone3000Client]. Closed when the provider scope is disposed.
final tone3000ClientProvider = Provider<Tone3000Client>((ref) {
  final client = Tone3000Client(
    ref.watch(tone3000ClientIdProvider),
    sessionStore: ref.watch(tone3000SessionStoreProvider),
  );
  ref.onDispose(client.close);
  return client;
});
