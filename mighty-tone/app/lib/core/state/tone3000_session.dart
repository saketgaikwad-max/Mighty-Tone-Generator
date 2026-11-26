/// UI-facing TONE3000 OAuth session state and auth notifier.
///
/// [Tone3000Session] is distinct from [ToneSession] in tone3000_auth.dart,
/// which holds raw tokens for the HTTP client. This class surfaces auth
/// status to the UI layer.
///
/// [Tone3000AuthNotifier] owns the PKCE sign-in / sign-out / restore cycle.
/// Wire it in main() by overriding [tone3000SessionStoreProvider] with a
/// [SecureSessionStore] instance.
library;

import 'dart:async';

import 'package:equatable/equatable.dart';
import 'package:flutter/services.dart' show PlatformException;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_web_auth_2/flutter_web_auth_2.dart';

import '../protocol/tone3000_auth.dart';
import '../protocol/tone3000_client.dart';

enum Tone3000SessionStatus {
  loggedOut,
  authenticating,
  authenticated,
  error;

  bool get isAuthenticated => this == authenticated;
}

class Tone3000Session extends Equatable {
  final Tone3000SessionStatus status;
  final String? accessToken;
  final String? refreshToken;
  final DateTime? expiresAt;
  final String? userName;
  final String? errorMessage;

  const Tone3000Session({
    this.status = Tone3000SessionStatus.loggedOut,
    this.accessToken,
    this.refreshToken,
    this.expiresAt,
    this.userName,
    this.errorMessage,
  });

  const Tone3000Session.loggedOut()
      : status = Tone3000SessionStatus.loggedOut,
        accessToken = null,
        refreshToken = null,
        expiresAt = null,
        userName = null,
        errorMessage = null;

  bool get isExpired =>
      expiresAt != null && DateTime.now().isAfter(expiresAt!);

  Tone3000Session copyWith({
    Tone3000SessionStatus? status,
    String? accessToken,
    String? refreshToken,
    DateTime? expiresAt,
    String? userName,
    String? errorMessage,
  }) =>
      Tone3000Session(
        status: status ?? this.status,
        accessToken: accessToken ?? this.accessToken,
        refreshToken: refreshToken ?? this.refreshToken,
        expiresAt: expiresAt ?? this.expiresAt,
        userName: userName ?? this.userName,
        errorMessage: errorMessage ?? this.errorMessage,
      );

  @override
  List<Object?> get props => [status, accessToken, userName];
}

// ═══════════════════════════════════════════════════════════════════════════
//  Auth notifier
// ═══════════════════════════════════════════════════════════════════════════

/// Owns the TONE3000 PKCE sign-in / sign-out / session-restore lifecycle.
///
/// Created once by [tone3000AuthProvider]. The UI should:
///   - Watch [tone3000AuthProvider] to react to auth state changes.
///   - Call [tone3000AuthProvider.notifier.signIn()] to start the flow.
///   - Call [tone3000AuthProvider.notifier.signOut()] to clear the session.
///
/// Token storage and refresh are handled internally by [Tone3000Client] via
/// the [ToneSessionStore] injected through [tone3000SessionStoreProvider].
class Tone3000AuthNotifier extends StateNotifier<Tone3000Session> {
  final Tone3000Client _client;

  Tone3000AuthNotifier(this._client) : super(const Tone3000Session.loggedOut()) {
    // Silently restore any persisted session at startup. If none exists the
    // state stays loggedOut; if one exists it jumps to authenticated.
    // Uses unawaited so the constructor is synchronous.
    unawaited(_restoreOnStartup());
  }

  // ── Session restore ───────────────────────────────────────────────────────

  /// Read a stored session from [SecureSessionStore] and activate it if valid.
  ///
  /// Called automatically at startup. No loading UI — the latency is
  /// typically < 50 ms and there is nothing to show before the check.
  Future<void> _restoreOnStartup() async {
    try {
      await _client.restoreSession();
    } catch (_) {
      // Storage unavailable or corrupt — stay logged out gracefully.
      return;
    }
    if (!mounted) return;
    if (_client.connected) {
      state = const Tone3000Session(
        status: Tone3000SessionStatus.authenticated,
      );
    }
  }

  // ── Sign in ───────────────────────────────────────────────────────────────

  /// Launch the TONE3000 PKCE OAuth flow in the system browser.
  ///
  /// Flow:
  ///   1. Build the authorization URL via [Tone3000Client.authorize].
  ///   2. Open it with [FlutterWebAuth2.authenticate] (system browser / ASWebAuthentication).
  ///   3. Capture the redirect URI (custom scheme [kTone3000RedirectScheme]).
  ///   4. Exchange the code for tokens via [Tone3000Client.complete].
  ///   5. [Tone3000Client] persists the session through [ToneSessionStore].
  ///
  /// Platform prerequisite: register [kTone3000RedirectScheme] in
  ///   Android: AndroidManifest.xml intent-filter
  ///   iOS: Info.plist CFBundleURLSchemes
  /// (See documentation in [kTone3000RedirectScheme].)
  Future<void> signIn() async {
    if (state.status == Tone3000SessionStatus.authenticated) return;
    if (state.status == Tone3000SessionStatus.authenticating) return;

    // Build a fresh state (not copyWith) so the previous errorMessage is cleared.
    state = const Tone3000Session(
      status: Tone3000SessionStatus.authenticating,
    );

    try {
      final redirect = Uri(
        scheme: kTone3000RedirectScheme,
        path: kTone3000RedirectPath,
      );
      final flow = _client.authorize(redirect);

      // Open the authorization URL in the system browser and wait for the
      // redirect to be intercepted by the custom URL scheme handler.
      final raw = await FlutterWebAuth2.authenticate(
        url: flow.url.toString(),
        callbackUrlScheme: kTone3000RedirectScheme,
        options: const FlutterWebAuth2Options(
          preferEphemeral: true, // Incognito/private mode where supported.
        ),
      );

      // Exchange code for tokens; Tone3000Client persists them automatically.
      await _client.complete(flow, Uri.parse(raw));

      if (!mounted) return;
      state = const Tone3000Session(
        status: Tone3000SessionStatus.authenticated,
      );
    } on PlatformException catch (e) {
      if (!mounted) return;
      // Treat user-cancel (ASWebAuthenticationSession / Custom Tabs dismiss)
      // as a soft failure — go back to loggedOut without an error banner.
      final code = e.code.toLowerCase();
      final cancelled = code.contains('cancel') ||
          code.contains('dismiss') ||
          code.contains('usercancel');
      state = cancelled
          ? const Tone3000Session.loggedOut()
          : Tone3000Session(
              status: Tone3000SessionStatus.error,
              errorMessage: e.message ?? 'Sign-in failed',
            );
    } on ToneApiException catch (e) {
      if (!mounted) return;
      state = Tone3000Session(
        status: Tone3000SessionStatus.error,
        errorMessage: e.toString(),
      );
    } catch (e) {
      if (!mounted) return;
      state = Tone3000Session(
        status: Tone3000SessionStatus.error,
        errorMessage: 'Sign-in failed: $e',
      );
    }
  }

  // ── Sign out ──────────────────────────────────────────────────────────────

  /// Sign out and erase the persisted session from [SecureSessionStore].
  Future<void> signOut() async {
    await _client.signOut(); // increments epoch, clears _session, persists null
    if (!mounted) return;
    state = const Tone3000Session.loggedOut();
  }
}

// ═══════════════════════════════════════════════════════════════════════════
//  Provider
// ═══════════════════════════════════════════════════════════════════════════

/// Global [Tone3000AuthNotifier] provider.
///
/// Wire a real [SecureSessionStore] in main():
/// ```dart
/// ProviderScope(
///   overrides: [
///     tone3000SessionStoreProvider.overrideWithValue(SecureSessionStore()),
///   ],
///   ...
/// )
/// ```
final tone3000AuthProvider =
    StateNotifierProvider<Tone3000AuthNotifier, Tone3000Session>(
  (ref) => Tone3000AuthNotifier(ref.watch(tone3000ClientProvider)),
);
