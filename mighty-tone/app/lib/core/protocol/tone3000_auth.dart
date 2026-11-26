/// TONE3000 OAuth PKCE supporting types.
///
/// Imported by [Tone3000Client]. These types are separated so that UI code
/// (WebView controller, auth state widgets) can depend only on this file
/// without pulling in the full HTTP client.
library;

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

// ═══════════════════════════════════════════════════════════════════════════
//  Client ID + redirect constants
//
//  Update kTone3000ClientId here — it is referenced in a single place
//  (tone3000_client.dart's tone3000ClientIdProvider). Never hard-code
//  the string anywhere else.
// ═══════════════════════════════════════════════════════════════════════════

/// TONE3000 publishable OAuth client ID for Space Tones.
///
/// Must start with 't3k_pub_'. Never embed a client secret (t3k_cs_).
/// See §7 rule 18: secrets must never be in the app binary.
const String kTone3000ClientId = 't3k_pub_space_tones_v1';

/// Custom URL scheme registered for the OAuth redirect URI.
///
/// **Platform registration required** before OAuth will work:
///
/// Android — add to `android/app/src/main/AndroidManifest.xml`:
/// ```xml
/// <intent-filter android:label="TONE3000 OAuth">
///   <action android:name="android.intent.action.VIEW"/>
///   <category android:name="android.intent.category.DEFAULT"/>
///   <category android:name="android.intent.category.BROWSABLE"/>
///   <data android:scheme="spacetones"/>
/// </intent-filter>
/// ```
///
/// iOS — add to `ios/Runner/Info.plist`:
/// ```xml
/// <key>CFBundleURLTypes</key>
/// <array>
///   <dict>
///     <key>CFBundleURLName</key><string>com.spacetones.app</string>
///     <key>CFBundleURLSchemes</key>
///     <array><string>spacetones</string></array>
///   </dict>
/// </array>
/// ```
const String kTone3000RedirectScheme = 'spacetones';

/// Path component of the redirect URI (combined with [kTone3000RedirectScheme]).
const String kTone3000RedirectPath = '/oauth/callback';

// ═══════════════════════════════════════════════════════════════════════════
//  Exceptions
// ═══════════════════════════════════════════════════════════════════════════

/// API-level error from TONE3000.
///
/// [status] is the HTTP status code when the error came from a network
/// response, or null for validation/flow errors.
class ToneApiException implements Exception {
  final String message;
  final int? status;

  ToneApiException(this.message, [this.status]);

  @override
  String toString() => '$message${status == null ? '' : ' (HTTP $status)'}';
}

// ═══════════════════════════════════════════════════════════════════════════
//  Session storage abstraction
// ═══════════════════════════════════════════════════════════════════════════

/// Platform-agnostic secure session persistence.
///
/// Implementations should use the OS keychain (iOS/macOS) or Android
/// Keystore via `flutter_secure_storage`. Never use Hive, SharedPreferences,
/// or browser localStorage — tokens must live in the hardware-backed store.
abstract class ToneSessionStore {
  /// Read the stored JSON session for [clientId], or null if none exists.
  Future<String?> read(String clientId);

  /// Write (or erase when [value] is null) the session for [clientId].
  Future<void> write(String clientId, String? value);
}

// ═══════════════════════════════════════════════════════════════════════════
//  OAuth PKCE flow state
// ═══════════════════════════════════════════════════════════════════════════

/// In-progress OAuth PKCE authorization flow.
///
/// Open [url] in a WebView; intercept the redirect and pass its URI to
/// [Tone3000Client.complete]. Each instance is **single-use**: [consumed]
/// is set to true after [complete] is called regardless of outcome.
///
/// The [verifier] is kept secret — never send it to the browser or log it.
class AuthorizationFlow {
  /// The redirect URI registered for this flow.
  final Uri redirect;

  /// The full authorization URL to open in the browser/WebView.
  final Uri url;

  /// PKCE code verifier (server-side only; never expose to browser).
  final String verifier;

  /// OAuth `state` parameter — used to prevent CSRF.
  final String state;

  /// Whether this flow expects a tone selection (opened via [Tone3000Client.select]).
  final bool needsTone;

  /// Whether [Tone3000Client.complete] has already consumed this flow.
  bool consumed = false;

  AuthorizationFlow(
    this.redirect,
    this.url,
    this.verifier,
    this.state, {
    this.needsTone = true,
  });
}

// ═══════════════════════════════════════════════════════════════════════════
//  Internal session (package-private)
// ═══════════════════════════════════════════════════════════════════════════

/// Active OAuth session tokens. Not exported outside this library.
class ToneSession {
  final String access;
  final String refresh;
  final DateTime expires;
  ToneSession(this.access, this.refresh, this.expires);
}

// ═══════════════════════════════════════════════════════════════════════════
//  Secure token storage  (flutter_secure_storage implementation)
// ═══════════════════════════════════════════════════════════════════════════

/// [ToneSessionStore] backed by [FlutterSecureStorage].
///
/// On iOS/macOS the token is kept in the Keychain. On Android it is stored
/// in the EncryptedSharedPreferences backed by the Android Keystore. It is
/// never written to Hive, SharedPreferences, or the file system (§7 rule 18).
///
/// Usage — override the Riverpod provider in main():
/// ```dart
/// ProviderScope(
///   overrides: [
///     tone3000SessionStoreProvider.overrideWithValue(SecureSessionStore()),
///   ],
///   ...
/// )
/// ```
class SecureSessionStore implements ToneSessionStore {
  static const _storage = FlutterSecureStorage(
    // Android: encrypt keys with AES-256 / RSA-2048 backed by Android Keystore.
    aOptions: AndroidOptions(encryptedSharedPreferences: true),
    // iOS: store in the Keychain, accessible only while the device is unlocked.
    iOptions: IOSOptions(
      accessibility: KeychainAccessibility.unlocked,
    ),
  );

  /// Storage key prefix — avoids collisions with other packages.
  static const String _prefix = 'spacetones_tone3000_';

  @override
  Future<String?> read(String clientId) =>
      _storage.read(key: '$_prefix$clientId');

  @override
  Future<void> write(String clientId, String? value) => value == null
      ? _storage.delete(key: '$_prefix$clientId')
      : _storage.write(key: '$_prefix$clientId', value: value);
}
