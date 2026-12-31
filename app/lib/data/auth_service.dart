/// Signing in with Google, through Supabase.
library;

import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

abstract class AuthService {
  /// False when this build has no Supabase settings.
  bool get isSetUp;

  /// The access token, now and whenever it changes. Null when signed out.
  Stream<String?> get token;

  Future<void> signInWithGoogle();
  Future<void> signOut();
}

/// `--dart-define=SUPABASE_URL=…` and `SUPABASE_KEY=…` (the anon key). Without
/// both, or if Supabase cannot start, sign-in is not set up.
Future<AuthService> createAuthService() async {
  const url = String.fromEnvironment('SUPABASE_URL');
  const key = String.fromEnvironment('SUPABASE_KEY');
  if (url.isNotEmpty && key.isNotEmpty) {
    try {
      await Supabase.initialize(url: url, publishableKey: key);
      return SupabaseAuthService(Supabase.instance.client.auth);
    } catch (e) {
      // The app, and its emergency screen, must start all the same.
      debugPrint('Sign-in could not start: ${e.runtimeType}');
    }
  }
  return FakeAuthService(isSetUp: false);
}

class SupabaseAuthService implements AuthService {
  SupabaseAuthService(this._auth);

  final GoTrueClient _auth;

  @override
  bool get isSetUp => true;

  @override
  Stream<String?> get token => _auth.onAuthStateChange
      // A refresh that fails offline is reported here; the session stays.
      .handleError((Object _) {})
      .map((state) => state.session?.accessToken);

  @override
  Future<void> signInWithGoogle() => _auth.signInWithOAuth(
    OAuthProvider.google,
    redirectTo: kIsWeb ? 'http://localhost:5555' : null,
  );

  @override
  Future<void> signOut() => _auth.signOut();
}

/// For tests, and for a build without Supabase settings.
class FakeAuthService implements AuthService {
  FakeAuthService({this.isSetUp = true});

  @override
  final bool isSetUp;

  final _changes = StreamController<String?>.broadcast();
  String? _token;

  @override
  Stream<String?> get token => Stream.multi((listener) {
    listener.add(_token);
    final changes = _changes.stream.listen(listener.add);
    listener.onCancel = changes.cancel;
  });

  @override
  Future<void> signInWithGoogle() async {
    if (isSetUp) _changes.add(_token = 'test-token');
  }

  @override
  Future<void> signOut() async => _changes.add(_token = null);
}
