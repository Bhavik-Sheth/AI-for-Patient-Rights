import 'package:arogyaone/data/case_controller.dart';
import 'package:arogyaone/data/fake_agent_api.dart';
import 'package:arogyaone/data/models.dart';
import 'package:arogyaone/data/timers.dart';
import 'package:arogyaone/platform/notifier.dart';
import 'package:clock/clock.dart';
import 'package:flutter_test/flutter_test.dart';

import '../features/fake_case_store.dart';
import '../features/fake_notifier.dart';

final noon = DateTime.utc(2026, 12, 31, 12);

AgentAction offer({Object? hours = 24, String id = 'a1'}) => AgentAction(
  id: id,
  type: 'start_timer',
  label: const LText('Start the timer'),
  payload: {
    'basis': 'legal',
    'claim_id': null,
    'hours': ?hours,
    'then': {'en': 'Send it to the next office', 'hi': null},
  },
);

CaseTimer running(DateTime due, {String id = 't1'}) => CaseTimer(
  id: id,
  actionId: 'a1',
  startedAt: due.subtract(const Duration(hours: 1)),
  dueAt: due,
  text: const LText('Send it to the next office'),
);

void main() {
  late FakeNotifier notes;
  late FakeCaseStore store;
  late DateTime now;

  setUp(() {
    notifier = notes = FakeNotifier();
    store = FakeCaseStore();
    now = noon;
  });

  CaseController open() => CaseController(FakeAgentApi(), store);

  /// Runs [body] with a clock the test moves.
  void timed(String name, void Function(CaseController cases) body) {
    test(name, () => withClock(Clock(() => now), () => body(open())));
  }

  timed('due time is the start plus the hours', (cases) {
    final start = noon.subtract(const Duration(hours: 2));
    final timer = startTimer(cases, offer(), start)!;
    expect(timer.startedAt, start);
    expect(timer.dueAt, start.add(const Duration(hours: 24)));
    expect(timer.state, 'running');
    expect(cases.file.timers.single.id, timer.id);
    expect(store.saved!.timers.single.id, timer.id);
  });

  timed('part of an hour counts', (cases) {
    final timer = startTimer(cases, offer(hours: 1.5), noon)!;
    expect(timer.dueAt, noon.add(const Duration(minutes: 90)));
  });

  timed('starting is logged as approved and schedules a notice', (cases) {
    final timer = startTimer(cases, offer(), noon)!;
    expect(cases.file.timeline.single.type, 'approval');
    final (due, title, body) = notes.scheduled[timer.id]!;
    expect(due, timer.dueAt);
    expect(title, 'Time is up');
    expect(body, 'Send it to the next office');
    expect(notes.requests, 0, reason: 'only a tap asks for permission');
  });

  timed('no hours or a start in the future starts nothing', (cases) {
    expect(startTimer(cases, offer(hours: null), noon), isNull);
    expect(startTimer(cases, offer(hours: 0), noon), isNull);
    expect(
      startTimer(cases, offer(), noon.add(const Duration(minutes: 1))),
      isNull,
    );
    expect(cases.file.timers, isEmpty);
    expect(cases.file.timeline, isEmpty);
    expect(notes.scheduled, isEmpty);
  });

  timed('one timer for each action, until it is stopped', (cases) {
    final first = startTimer(cases, offer(), noon)!;
    expect(startTimer(cases, offer(), noon), isNull);
    stopTimer(cases, first.id);
    expect(cases.file.timers.single.state, 'stopped');
    expect(notes.cancelled, [first.id]);
    expect(startTimer(cases, offer(), noon), isNotNull);
  });

  timed('a timer that runs out is logged once', (cases) {
    final timer = startTimer(cases, offer(hours: 1), noon)!;
    now = noon.add(const Duration(minutes: 59));
    runOutTimers(cases);
    expect(cases.file.timers.single.state, 'running');

    now = noon.add(const Duration(hours: 3));
    runOutTimers(cases);
    runOutTimers(cases);
    expect(cases.file.timers.single.state, 'fired');
    final event = cases.file.timeline.where((e) => e.type == 'timer').single;
    expect(event.at, timer.dueAt);
    expect(event.text, 'Time ran out. Next: Send it to the next office');
  });

  timed('a timer started long ago has already passed', (cases) {
    startTimer(cases, offer(hours: 1), noon.subtract(const Duration(days: 1)));
    expect(cases.file.timers.single.state, 'fired');
    expect(notes.scheduled, isEmpty);
  });

  test('on opening, passed timers run out and the rest are rescheduled', () {
    store.saved = CaseFile(
      caseId: 'case-1',
      createdAt: noon,
      timers: [
        running(noon.subtract(const Duration(hours: 1)), id: 'past'),
        running(noon.add(const Duration(hours: 1)), id: 'next'),
      ],
    );
    withClock(Clock(() => now), () {
      final cases = open();
      watchTimers(cases)();
      expect(cases.file.timers.map((t) => t.state), ['fired', 'running']);
      expect(notes.scheduled.keys, ['next']);
    });
  });

  testWidgets('while open, a timer runs out by itself', (tester) async {
    final cases = open();
    final stop = watchTimers(cases);
    startTimer(cases, offer(hours: 1 / 60), clock.now());
    await tester.pump(const Duration(seconds: 58));
    expect(cases.file.timers.single.state, 'running');
    await tester.pump(const Duration(seconds: 3));
    expect(cases.file.timers.single.state, 'fired');
    stop();
  });
}
