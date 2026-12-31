/// The open case and the turn in progress, for the screens to draw.
library;

import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/widgets.dart';
import 'package:uuid/uuid.dart';

import 'agent_api.dart';
import 'apply_event.dart';
import 'case_store.dart';
import 'draft_edit.dart';
import 'events.dart';
import 'models.dart';

class CaseController extends ChangeNotifier {
  CaseController(
    this._api,
    this.store, {
    this.idleTimeout = const Duration(seconds: 60),
  }) : _file = store.current() ?? _emptyCase();

  static const _consentKey = 'consent';
  static const _languageKey = 'language';

  final AgentApi _api;
  final CaseStore store;

  /// A turn that sends nothing for this long is given up as cut off.
  final Duration idleTimeout;

  /// `en` or `hi`, sent with each turn. Remembered on the device.
  String get language => store.getSetting(_languageKey) == 'hi' ? 'hi' : 'en';

  set language(String value) {
    _keep(store.setSetting(_languageKey, value));
    notifyListeners();
  }

  CaseFile _file;
  StreamSubscription<AgentEvent>? _turn;
  Completer<void>? _ended;
  String? _stage;
  String? _unsent;
  String? _doneReason;
  AgentFailure? _failure;
  List<Question> _questions = const [];
  List<UnconfirmedEvent> _unconfirmed = const [];
  bool _saveFailed = false;

  CaseFile get file => _file;

  /// A turn is running.
  bool get busy => _turn != null;

  /// The progress of the running turn, once the agent has said.
  String? get stage => _stage;

  List<Question> get questions => _questions;
  List<UnconfirmedEvent> get unconfirmed => _unconfirmed;

  /// How the last turn went wrong, if it did. An `error` line from the agent
  /// counts as `server`.
  AgentFailure? get failure => _failure;

  /// The `done` reason of the last turn, for example `step_limit`.
  String? get doneReason => _doneReason;

  /// The typed message the agent has not answered yet. It stays after a turn
  /// that failed, so it can be sent again.
  String? get unsent => _unsent;

  /// The screens have to say so.
  StoreProblem? get storeProblem =>
      _saveFailed ? StoreProblem.unavailable : store.problem;

  /// The user agreed that the text goes to the model provider.
  bool get consent => store.getSetting(_consentKey) == true;

  void giveConsent() {
    _keep(store.setSetting(_consentKey, true));
    notifyListeners();
  }

  /// Runs a turn with [text]. False if it is empty or a turn is running.
  Future<bool> send(String text) async {
    final message = text.trim();
    if (busy || message.isEmpty) return false;
    await _run(message);
    return true;
  }

  /// Adds [facts] to the case and runs a turn. [message] is the typed answer to
  /// a question that has no field. False if a turn is running.
  Future<bool> answer(Map<String, String> facts, {String? message}) async {
    if (busy) return false;
    _change(_file.copyWith(facts: _file.facts.merge(facts)));
    await _run(message);
    return true;
  }

  /// Names the case, for the list of saved ones. The first name stays.
  void nameCase(String title) {
    if (_file.title.isNotEmpty) return;
    _change(_file.copyWith(title: title));
    notifyListeners();
  }

  void addEvent(TimelineEvent event) =>
      change((file) => file.copyWith(timeline: [...file.timeline, event]));

  /// Changes the case without running a turn, and saves it.
  void change(CaseFile Function(CaseFile file) edit) {
    _change(edit(_file));
    notifyListeners();
  }

  /// The case [caseId] as it is now: the open one, or a saved one.
  CaseFile? load(String caseId) =>
      caseId == _file.caseId ? _file : store.load(caseId);

  /// Saves [file] over the case with its ID. With [open] it becomes the open
  /// case, and what was on screen about the old one is dropped.
  void put(CaseFile file, {bool open = false}) {
    if (open) {
      cancel();
      _reset();
    }
    if (open || file.caseId == _file.caseId) {
      _file = file;
      _keep(store.save(file));
    } else {
      _keep(store.save(file, current: false));
    }
    notifyListeners();
  }

  /// A null [edit] goes back to the agent's draft.
  void saveDraftEdit(String draftId, DraftEdit? edit) {
    _change(_file.withDraftEdit(draftId, edit));
    notifyListeners();
  }

  /// Puts the tap on the timeline. Doing what [action] says is the screen's job.
  void approve(AgentAction action) => addEvent(
    TimelineEvent(
      id: const Uuid().v4(),
      at: DateTime.now(),
      type: 'approval',
      text: action.label.of(language),
    ),
  );

  /// Stops the running turn and keeps what it has brought.
  void cancel() {
    if (busy) _end();
  }

  /// The old case stays saved. The new one is saved once something is in it.
  void newCase() {
    cancel();
    _reset();
    notifyListeners();
  }

  /// Removes everything saved. False if the saved files could not be reached.
  Future<bool> clear() async {
    cancel();
    final chosen = language;
    try {
      await store.clear();
      return true;
    } on StoreUnavailable {
      return false;
    } finally {
      _reset();
      // Not part of the case, so it stays.
      language = chosen;
    }
  }

  /// Null if the photo is missing or cannot be read.
  Future<Uint8List?> photo(String id) async {
    try {
      return await store.photo(id);
    } catch (_) {
      return null;
    }
  }

  @override
  void dispose() {
    _turn?.cancel().ignore();
    _turn = null;
    _ended?.complete();
    super.dispose();
  }

  static CaseFile _emptyCase() =>
      CaseFile(caseId: const Uuid().v4(), createdAt: DateTime.now());

  void _reset() {
    _file = _emptyCase();
    _questions = const [];
    _unconfirmed = const [];
    _failure = null;
    _doneReason = null;
    _unsent = null;
  }

  Future<void> _run(String? message) {
    // Built before the message joins the case, so it is not sent twice.
    final request = AgentRequest.fromCase(
      _file,
      language: language,
      consent: consent,
      message: message,
    );
    final sentAt = DateTime.now();
    final ended = _ended = Completer<void>();
    var delivered = false;
    var offered = false;
    // A turn without a message leaves the last one waiting.
    _unsent = message ?? _unsent;
    _failure = null;

    _turn = _api
        .send(request)
        .timeout(idleTimeout)
        .listen(
          (event) {
            // Only now is the last turn's form out of date: a turn that never
            // got through leaves the screen and the case as they were.
            if (!delivered) {
              delivered = true;
              _questions = const [];
              _unconfirmed = const [];
              _doneReason = null;
              if (message != null) {
                final said = ChatMessage(
                  at: sentAt,
                  role: 'user',
                  text: message,
                );
                _change(_file.copyWith(messages: [..._file.messages, said]));
              }
            }
            // The first button of a turn replaces the earlier turn's buttons.
            if (event is ActionEvent && !offered) {
              offered = true;
              _change(_file.copyWith(actions: const []));
            }
            _take(event);
            _change(applyEvent(_file, event));
            notifyListeners();
          },
          onError: (Object error) {
            _failure = switch (error) {
              AgentFailure() => error,
              TimeoutException() => const AgentFailure(AgentFailureKind.cutOff),
              _ => const AgentFailure(AgentFailureKind.server),
            };
            _end();
          },
          onDone: () {
            if (message != null && _failure == null) _unsent = null;
            _end();
          },
        );
    notifyListeners();
    return ended.future;
  }

  /// What an event says about the turn rather than the case.
  void _take(AgentEvent event) {
    switch (event) {
      case StatusEvent(:final stage):
        _stage = stage;
      case QuestionEvent(:final question):
        final field = question.field;
        final known = field != null && _file.facts[field] != null;
        if (!known && !_questions.any((other) => other.id == question.id)) {
          _questions = [..._questions, question];
        }
      case UnconfirmedEvent():
        _unconfirmed = [..._unconfirmed, event];
      case ErrorEvent():
        _failure = const AgentFailure(AgentFailureKind.server);
      case DoneEvent(:final reason):
        _doneReason = reason;
      default:
        break;
    }
  }

  void _end() {
    // Not awaited: a stream stuck waiting for the server never finishes it.
    _turn?.cancel().ignore();
    _turn = null;
    _stage = null;
    final ended = _ended;
    _ended = null;
    notifyListeners();
    ended?.complete();
  }

  void _change(CaseFile next) {
    if (identical(next, _file)) return;
    _file = next;
    _keep(store.save(next));
  }

  void _keep(Future<void> write) {
    write.catchError((Object _) {
      _saveFailed = true;
      notifyListeners();
    });
  }
}

/// Gives the screens the [CaseController] and rebuilds them when it changes.
class CaseScope extends InheritedNotifier<CaseController> {
  const CaseScope({
    super.key,
    required CaseController controller,
    required super.child,
  }) : super(notifier: controller);

  static CaseController of(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<CaseScope>()!.notifier!;
}
