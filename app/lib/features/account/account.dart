/// The signed-in state and when to save, for the screens to draw.
library;

import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:http/http.dart' as http;

import '../../data/agent_api.dart';
import '../../data/auth_service.dart';
import '../../data/case_controller.dart';
import '../../data/sync_service.dart';

class Account extends ChangeNotifier {
  Account(
    this.auth,
    this.cases, {
    String baseUrl = apiUrl,
    http.Client? client,
    this.settle = const Duration(seconds: 2),
    this.retryAfter = const Duration(seconds: 30),
  }) : _sync = SyncService(cases, baseUrl: baseUrl, client: client) {
    _tokens = auth.token.listen(_signedInAs);
    cases.addListener(_caseChanged);
  }

  final AuthService auth;
  final CaseController cases;

  /// How long the case must be left alone before it is sent.
  final Duration settle;

  /// How long after a failure to try again.
  final Duration retryAfter;

  final SyncService _sync;
  late final StreamSubscription<String?> _tokens;
  Timer? _next;
  Future<void> _queue = Future.value();
  int _jobs = 0;
  bool _failed = false;
  bool _disposed = false;

  bool get isSetUp => auth.isSetUp;
  bool get signedIn => _sync.token != null;
  bool get saving => _jobs > 0;

  /// The last attempt did not get everything through.
  bool get failed => _failed;

  /// Something on this device is not on the account.
  bool get unsaved => _sync.unsaved;

  /// Cases changed both here and on the account, waiting for a choice.
  List<SyncConflict> get conflicts => _sync.conflicts;

  /// Done when the work started so far is.
  Future<void> get idle => _queue;

  Future<void> signIn() => auth.signInWithGoogle();

  /// Signs out, and with [removeCopy] removes everything saved on this device.
  /// False if it could not be removed.
  Future<bool> signOut({required bool removeCopy}) async {
    // Let a save in progress finish, so it cannot write after the removal.
    _next?.cancel();
    await _queue;
    _forget();
    try {
      await auth.signOut();
    } catch (_) {
      // The session on this device is dropped even if the server was not told.
    }
    return removeCopy ? cases.clear() : true;
  }

  Future<void> keepLocal(SyncConflict conflict) =>
      _run(() => _sync.keepLocal(conflict));

  Future<void> keepSaved(SyncConflict conflict) =>
      _run(() => _sync.keepSaved(conflict));

  @override
  void dispose() {
    _disposed = true;
    _next?.cancel();
    _tokens.cancel();
    cases.removeListener(_caseChanged);
    super.dispose();
  }

  void _signedInAs(String? token) {
    if (token == _sync.token) return;
    if (token == null) {
      _forget();
    } else {
      // A new or refreshed token: look at both sides again.
      _sync.token = token;
      _syncBoth();
    }
  }

  void _forget() {
    _next?.cancel();
    _sync
      ..token = null
      ..forgetConflicts();
    _failed = false;
    notifyListeners();
  }

  void _caseChanged() {
    // A turn changes the case many times; send it once the turn is over.
    if (!signedIn || cases.busy) return;
    // A failed attempt already has its retry waiting.
    if (_failed && (_next?.isActive ?? false)) return;
    _next?.cancel();
    _next = Timer(settle, () => _run(_sync.push));
  }

  Future<void> _syncBoth() => _run(() async {
    try {
      await _sync.pull();
    } finally {
      // What is only here is sent even if something could not be read.
      await _sync.push();
    }
  });

  /// Runs [work] after what is already running.
  Future<void> _run(Future<void> Function() work) {
    _jobs++;
    notifyListeners();
    return _queue = _queue.then((_) async {
      try {
        if (_disposed || !signedIn) return;
        await work();
        _failed = false;
      } catch (e) {
        // The type only: an error's text may quote the case.
        debugPrint('Saving to the account failed: ${e.runtimeType}');
        if (_disposed || !signedIn) return;
        _failed = true;
        _next?.cancel();
        _next = Timer(retryAfter, _syncBoth);
      } finally {
        _jobs--;
        if (!_disposed) notifyListeners();
      }
    });
  }
}

/// Gives the screens the [Account] and rebuilds them when it changes.
class AccountScope extends InheritedNotifier<Account> {
  const AccountScope({
    super.key,
    required Account account,
    required super.child,
  }) : super(notifier: account);

  /// Null where the app runs without one, as in a test of another screen.
  static Account? maybeOf(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<AccountScope>()?.notifier;
}
