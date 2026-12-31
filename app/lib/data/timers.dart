/// The timers the user started. They are kept in the case, and time is read
/// from `clock`, so tests can move it.
library;

import 'dart:async';
import 'dart:ui';

import 'package:clock/clock.dart';
import 'package:uuid/uuid.dart';

import '../l10n/app_localizations.dart';
import '../platform/notifier.dart';
import 'case_controller.dart';
import 'models.dart';

/// The hours a `start_timer` action asks for, or null if it cannot run.
num? timerHours(AgentAction action) {
  final hours = action.payload['hours'];
  return action.type == 'start_timer' && hours is num && hours > 0
      ? hours
      : null;
}

/// The timer [actionId] already has, unless it was stopped.
bool hasTimer(CaseFile file, String actionId) =>
    file.timers.any((t) => t.actionId == actionId && t.state != 'stopped');

/// Starts the timer [action] offers from [startedAt], a time the user entered,
/// and logs the approval. Null, and nothing changes, if the time is in the
/// future or the action already has a timer.
CaseTimer? startTimer(
  CaseController cases,
  AgentAction action,
  DateTime startedAt,
) {
  final hours = timerHours(action);
  if (hours == null ||
      startedAt.isAfter(clock.now()) ||
      hasTimer(cases.file, action.id)) {
    return null;
  }
  final then = action.payload['then'];
  final timer = CaseTimer(
    id: const Uuid().v4(),
    actionId: action.id,
    startedAt: startedAt,
    dueAt: startedAt.add(Duration(minutes: (hours * 60).round())),
    // What to do when it runs out; the action may be gone by then.
    text: then is Json ? LText.fromJson(then) : action.label,
  );
  cases.change((file) => file.copyWith(timers: [...file.timers, timer]));
  cases.approve(action);
  if (timer.dueAt.isAfter(clock.now())) {
    _schedule(cases, timer);
  } else {
    runOutTimers(cases);
  }
  return timer;
}

void stopTimer(CaseController cases, String id) {
  cases.change(
    (file) => file.copyWith(
      timers: [
        for (final timer in file.timers)
          timer.id == id ? _as(timer, 'stopped') : timer,
      ],
    ),
  );
  notifier.cancel(id);
}

/// Marks the timers that are due as passed and logs each on the timeline.
void runOutTimers(CaseController cases) {
  final now = clock.now();
  bool due(CaseTimer t) => t.state == 'running' && !t.dueAt.isAfter(now);
  if (!cases.file.timers.any(due)) return;

  final l10n = _strings(cases.language);
  cases.change(
    (file) => file.copyWith(
      timers: [
        for (final timer in file.timers)
          due(timer) ? _as(timer, 'fired') : timer,
      ],
      timeline: [
        ...file.timeline,
        for (final timer in file.timers.where(due))
          TimelineEvent(
            id: const Uuid().v4(),
            at: timer.dueAt,
            type: 'timer',
            text: l10n.timerRanOut(timer.text.of(cases.language)),
          ),
      ],
    ),
  );
}

/// Gives the waiting notices again, in the language now chosen.
void rescheduleTimers(CaseController cases) {
  for (final timer in cases.file.timers) {
    if (timer.state == 'running') _schedule(cases, timer);
  }
}

/// Call when the app opens: passed timers run out, the others get their notice
/// back, and they are watched until the returned function is called.
void Function() watchTimers(CaseController cases) {
  runOutTimers(cases);
  rescheduleTimers(cases);
  final watch = Timer.periodic(
    const Duration(seconds: 1),
    (_) => runOutTimers(cases),
  );
  return watch.cancel;
}

void _schedule(CaseController cases, CaseTimer timer) {
  final l10n = _strings(cases.language);
  notifier.schedule(
    timer.id,
    timer.dueAt,
    l10n.timerUpTitle,
    timer.text.of(cases.language),
    channel: l10n.timerChannel,
  );
}

AppLocalizations _strings(String language) {
  final locale = Locale(language);
  return lookupAppLocalizations(
    AppLocalizations.delegate.isSupported(locale) ? locale : const Locale('en'),
  );
}

CaseTimer _as(CaseTimer timer, String state) => CaseTimer(
  id: timer.id,
  actionId: timer.actionId,
  startedAt: timer.startedAt,
  dueAt: timer.dueAt,
  text: timer.text,
  state: state,
);
