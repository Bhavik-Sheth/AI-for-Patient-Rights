import 'dart:convert';
import 'dart:typed_data';

import 'package:arogyaone/app.dart';
import 'package:arogyaone/data/agent_api.dart';
import 'package:arogyaone/data/case_controller.dart';
import 'package:arogyaone/data/case_store.dart';
import 'package:arogyaone/data/events.dart';
import 'package:arogyaone/data/models.dart';
import 'package:arogyaone/features/intake/intake_screen.dart';
import 'package:arogyaone/features/ladder/ladder_screen.dart';
import 'package:arogyaone/features/situation/situation_screen.dart';
import 'package:arogyaone/platform/notifier.dart';
import 'package:arogyaone/platform/photo_picker.dart';
import 'package:clock/clock.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_case_store.dart';
import 'fake_notifier.dart';
import 'situation_test.dart' show settle;

class RecordingApi implements AgentApi {
  final requests = <AgentRequest>[];

  @override
  Stream<AgentEvent> send(AgentRequest request) {
    requests.add(request);
    return Stream.value(const DoneEvent('complete'));
  }
}

/// A 1 by 1 PNG.
final png = base64Decode(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGA'
  'WjR9awAAAABJRU5ErkJggg==',
);

const complaintTimer = AgentAction(
  id: 'a1',
  type: 'start_timer',
  label: LText('Start the 24-hour timer'),
  payload: {
    'basis': 'legal',
    'claim_id': 'c1',
    'hours': 24,
    'ask_start': {'en': 'When did you give the complaint?', 'hi': null},
    'then': {'en': 'Send it to the next office', 'hi': null},
  },
);

const claim = Claim(
  id: 'c1',
  kind: 'deadline',
  text: LText('A made-up time limit.'),
  quote: 'SAMPLE TEXT, not the official wording: a made-up rule.',
  hours: 24,
  source: Source(
    chunkId: 'k1',
    title: 'Sample source',
    section: '1',
    url: 'https://example.org/sample-source',
    checkedOn: '2026-12-31',
  ),
);

Rung rung(int order, String who) => Rung(
  id: 'r$order',
  order: order,
  who: LText(who),
  how: const LText('Hand in the letter'),
  moveUpWhen: const LText('No answer'),
);

CaseFile file({
  List<TimelineEvent> timeline = const [],
  List<CaseTimer> timers = const [],
  List<AgentAction> actions = const [],
  Facts facts = const Facts(),
}) => CaseFile(
  caseId: 'case-1',
  createdAt: DateTime.utc(2026, 12, 31),
  facts: facts,
  claims: const [claim],
  ladder: [rung(2, 'Sample health officer'), rung(1, 'Sample grievance cell')],
  actions: actions,
  timers: timers,
  timeline: timeline,
);

void usePhone(WidgetTester tester, {double textScale = 1}) {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1;
  tester.platformDispatcher.textScaleFactorTestValue = textScale;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
}

Future<void> tap(WidgetTester tester, String text) async {
  final finder = find.text(text);
  if (finder.evaluate().isEmpty) {
    await tester.scrollUntilVisible(
      finder,
      200,
      scrollable: find.byType(Scrollable).first,
    );
  }
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

void main() {
  late FakeNotifier notes;
  late FakeCaseStore store;
  late RecordingApi api;
  late CaseController cases;

  setUp(() {
    notifier = notes = FakeNotifier();
    store = FakeCaseStore();
    api = RecordingApi();
  });

  Future<void> open(WidgetTester tester, [CaseFile? saved]) async {
    usePhone(tester);
    store.saved = saved ?? file();
    cases = CaseController(api, store);
    await tester.pumpWidget(
      CaseScope(
        controller: cases,
        child: ArogyaApp(key: UniqueKey(), initialLocation: '/case'),
      ),
    );
    await tester.pumpAndSettle();
  }

  group('timeline', () {
    testWidgets('a staff reply appears with name and time', (tester) async {
      await open(tester);
      await tap(tester, 'Add staff reply');
      await tester.enterText(
        find.byKey(const Key('event-name')),
        'Sample Name',
      );
      await tester.enterText(
        find.byKey(const Key('event-text')),
        'Pay first, they said',
      );
      await tap(tester, 'Save');

      final event = cases.file.timeline.single;
      expect(event.type, 'staff_reply');
      expect(event.staffName, 'Sample Name');
      expect(store.saved!.timeline.single.id, event.id);
      expect(find.text('Staff reply from Sample Name'), findsOneWidget);
      expect(find.text('Pay first, they said'), findsOneWidget);
      final time = TimeOfDay.fromDateTime(event.at.toLocal());
      final context = tester.element(find.text('Pay first, they said'));
      expect(find.textContaining(time.format(context)), findsOneWidget);
    });

    testWidgets('a note is added, an empty one is not', (tester) async {
      await open(tester);
      await tap(tester, 'Add note');
      await tap(tester, 'Save');
      expect(cases.file.timeline, isEmpty);
      await tester.enterText(find.byKey(const Key('event-text')), 'A note');
      await tap(tester, 'Save');
      expect(cases.file.timeline.single.type, 'note');
      expect(find.text('A note'), findsOneWidget);
    });

    testWidgets('a photo event shows its picture', (tester) async {
      store.photos['p1'] = png;
      await open(
        tester,
        file(
          timeline: [
            TimelineEvent(
              id: 'e1',
              at: DateTime.utc(2026, 12, 31),
              type: 'photo',
              photoId: 'p1',
            ),
          ],
        ),
      );
      final image = tester.widget<Image>(find.byType(Image));
      expect((image.image as MemoryImage).bytes, png);
    });

    testWidgets('a photo that cannot be read says so', (tester) async {
      store.photoFails = true;
      await open(
        tester,
        file(
          timeline: [
            TimelineEvent(
              id: 'e1',
              at: DateTime.utc(2026, 12, 31),
              type: 'photo',
              photoId: 'p1',
            ),
          ],
        ),
      );
      expect(find.text('This photo could not be read.'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('a chosen photo is saved and logged', (tester) async {
      pickPhoto = () async => png;
      await open(tester);
      await tap(tester, 'Add photo');
      expect(cases.file.timeline.single.photoId, 'photo-1');
      expect(store.photos['photo-1'], png);
      expect(find.byType(Image), findsOneWidget);
    });

    testWidgets('a photo over 10 MB is refused', (tester) async {
      pickPhoto = () async => Uint8List(CaseStore.maxPhotoBytes + 1);
      await open(tester);
      await tap(tester, 'Add photo');
      expect(cases.file.timeline, isEmpty);
      expect(find.text('That photo is over 10 MB.'), findsOneWidget);
    });
  });

  group('timers', () {
    Future<void> offered(WidgetTester tester) =>
        open(tester, file(actions: const [complaintTimer]));

    testWidgets('the offer shows what it rests on and asks nothing yet', (
      tester,
    ) async {
      await offered(tester);
      expect(find.text('Start the 24-hour timer'), findsOneWidget);
      expect(find.textContaining('SAMPLE TEXT'), findsOneWidget);
      expect(find.text('Legal time limit'), findsOneWidget);
      expect(find.text('Start timer'), findsOneWidget);
      expect(notes.requests, 0);
      expect(cases.file.timers, isEmpty);
    });

    testWidgets('a source address that cannot be read does not break it', (
      tester,
    ) async {
      final saved = file(actions: const [complaintTimer]).toJson();
      (saved['claims'] as List).single['source']['url'] = 'https://[bad';
      await open(tester, CaseFile.fromJson(saved));
      expect(tester.takeException(), isNull);
      expect(find.text('Start timer'), findsOneWidget);
    });

    testWidgets('no "Legal time limit" without the claim it rests on', (
      tester,
    ) async {
      AgentAction offer(String id, String? claimId) => AgentAction(
        id: id,
        type: 'start_timer',
        label: const LText('A made-up timer'),
        payload: {'basis': 'legal', 'claim_id': claimId, 'hours': 24},
      );
      await open(
        tester,
        file(actions: [offer('a1', 'gone'), offer('a2', null)]),
      );
      expect(find.text('Start timer'), findsNWidgets(2));
      expect(find.text('Legal time limit'), findsNothing);
      expect(find.text('Promised time'), findsNothing);
    });

    testWidgets('closing the question starts no timer', (tester) async {
      await offered(tester);
      await tap(tester, 'Start timer');
      expect(notes.requests, 1);
      expect(find.text('When did you give the complaint?'), findsOneWidget);
      await tester.tapAt(const Offset(5, 5));
      await tester.pumpAndSettle();
      expect(cases.file.timers, isEmpty);
      expect(cases.file.timeline, isEmpty);
      expect(notes.scheduled, isEmpty);
    });

    testWidgets('"I don\'t know" starts none and says whom to ask', (
      tester,
    ) async {
      await offered(tester);
      await tap(tester, 'Start timer');
      await tap(tester, "I don't know");
      expect(
        find.text(
          'No timer was started. Ask Sample grievance cell for the time, '
          'then tap Start timer.',
        ),
        findsOneWidget,
      );
      expect(cases.file.timers, isEmpty);
      expect(notes.scheduled, isEmpty);
    });

    testWidgets('"Just now" starts a countdown', (tester) async {
      await offered(tester);
      final before = clock.now();
      await tap(tester, 'Start timer');
      await tap(tester, 'Just now');
      final timer = cases.file.timers.single;
      expect(timer.startedAt.isBefore(before), isFalse);
      expect(timer.dueAt.difference(timer.startedAt).inHours, 24);
      expect(
        find.textContaining(RegExp(r'^(24:00:00|23:59:\d\d) left$')),
        findsOneWidget,
      );
      expect(find.text('Start timer'), findsNothing);
      expect(notes.scheduled.keys, [timer.id]);
    });

    testWidgets('the date and time the user picks is the start', (
      tester,
    ) async {
      await offered(tester);
      final before = clock.now();
      await tap(tester, 'Start timer');
      await tap(tester, 'Choose date and time');
      expect(cases.file.timers, isEmpty);
      await tap(tester, 'OK');
      expect(cases.file.timers, isEmpty);
      await tap(tester, 'OK');
      final start = cases.file.timers.single.startedAt;
      expect(before.difference(start).inMinutes, 0);
      expect(start.second, 0);
    });

    testWidgets('cancelling the date starts no timer', (tester) async {
      await offered(tester);
      await tap(tester, 'Start timer');
      await tap(tester, 'Choose date and time');
      await tap(tester, 'Cancel');
      expect(cases.file.timers, isEmpty);
    });

    testWidgets('refused notifications still leave the countdown', (
      tester,
    ) async {
      notes.granted = false;
      await offered(tester);
      await tap(tester, 'Start timer');
      await tap(tester, 'Just now');
      expect(cases.file.timers.single.state, 'running');
      expect(find.textContaining(' left'), findsOneWidget);
      expect(
        find.text('Notifications are off. The countdown is still here.'),
        findsOneWidget,
      );
    });

    testWidgets('a timer can be stopped', (tester) async {
      await offered(tester);
      await tap(tester, 'Start timer');
      await tap(tester, 'Just now');
      await tap(tester, 'Stop timer');
      expect(cases.file.timers.single.state, 'stopped');
      expect(find.textContaining(' left'), findsNothing);
      expect(find.text('Start timer'), findsOneWidget);
    });

    testWidgets('one that ran out while the app was closed shows as passed', (
      tester,
    ) async {
      final due = clock.now().subtract(const Duration(hours: 1));
      await open(
        tester,
        file(
          timers: [
            CaseTimer(
              id: 't1',
              actionId: 'a1',
              startedAt: due.subtract(const Duration(hours: 24)),
              dueAt: due,
              text: const LText('Send it to the next office'),
            ),
          ],
        ),
      );
      expect(find.text('Time has passed'), findsOneWidget);
      expect(cases.file.timers.single.state, 'fired');
      expect(
        find.text('Next step: Sample health officer. Hand in the letter'),
        findsOneWidget,
      );
      expect(
        find.text('Time ran out. Next: Send it to the next office'),
        findsOneWidget,
      );
      expect(notes.requests, 0);
      // The timer's own button, not the link further down.
      final next = find.widgetWithText(FilledButton, 'Where to complain');
      await tester.ensureVisible(next);
      await tester.pumpAndSettle();
      await tester.tap(next);
      await tester.pumpAndSettle();
      expect(cases.file.timers.single.state, 'fired');
    });

    testWidgets('one that runs out while open says so', (tester) async {
      final due = clock.now().add(const Duration(seconds: 30));
      await open(
        tester,
        file(
          timers: [
            CaseTimer(
              id: 't1',
              actionId: 'a1',
              startedAt: due.subtract(const Duration(hours: 1)),
              dueAt: due,
              text: const LText('Send it to the next office'),
            ),
          ],
        ),
      );
      expect(find.text('Time has passed'), findsNothing);
      await tester.pump(const Duration(seconds: 31));
      await tester.pumpAndSettle();
      expect(find.text('Time has passed'), findsOneWidget);
    });
  });

  group('case details', () {
    testWidgets('a changed fact offers to update the plan', (tester) async {
      await open(tester, file(facts: const Facts({'city': 'Pune'})));
      cases.giveConsent();
      expect(find.text('Update my plan'), findsNothing);
      await tap(tester, 'Case details');
      await tap(tester, 'Hospital name');
      await tester.enterText(
        find.byKey(const Key('fact-field')),
        'Sample Hospital',
      );
      await tap(tester, 'Save');
      expect(cases.file.facts.hospitalName, 'Sample Hospital');
      expect(store.saved!.facts.hospitalName, 'Sample Hospital');
      expect(api.requests, isEmpty);

      await tester.ensureVisible(find.text('Update my plan'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Update my plan'));
      // A turn does not end under pumpAndSettle alone.
      await settle(tester);
      expect(api.requests.single.message, isNull);
      expect(api.requests.single.facts.hospitalName, 'Sample Hospital');
      expect(find.byType(SituationScreen), findsOneWidget);
    });

    testWidgets('without consent, updating goes to intake first', (
      tester,
    ) async {
      await open(tester);
      await tap(tester, 'Case details');
      await tap(tester, 'Type of hospital');
      await tap(tester, 'Private');
      expect(cases.file.facts.hospitalType, 'private');
      await tap(tester, 'Update my plan');
      expect(api.requests, isEmpty);
      expect(find.byType(IntakeScreen), findsOneWidget);
    });

    testWidgets('an emptied fact is removed, the same one changes nothing', (
      tester,
    ) async {
      await open(tester, file(facts: const Facts({'city': 'Pune'})));
      await tap(tester, 'Case details');
      await tap(tester, 'City');
      await tap(tester, 'Save');
      expect(find.text('Update my plan'), findsNothing);
      await tap(tester, 'City');
      await tester.enterText(find.byKey(const Key('fact-field')), '');
      await tap(tester, 'Save');
      expect(cases.file.facts.city, isNull);
      expect(find.text('Update my plan'), findsOneWidget);
    });

    testWidgets('when it happened is picked and saved with its offset', (
      tester,
    ) async {
      await open(tester);
      await tap(tester, 'Case details');
      await tap(tester, 'When it happened');
      expect(find.byType(TextField), findsNothing);
      await tap(tester, 'Choose date and time');
      await tap(tester, 'OK');
      await tap(tester, 'OK');

      final saved = cases.file.facts.incidentAt!;
      expect(
        saved,
        matches(
          r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$',
        ),
      );
      expect(DateTime.parse(saved).isAfter(clock.now()), isFalse);
      expect(find.text(saved), findsNothing, reason: 'shown as a date');
      expect(find.text('Update my plan'), findsOneWidget);

      await tap(tester, 'When it happened');
      await tap(tester, 'Choose date and time');
      await tap(tester, 'Cancel');
      expect(cases.file.facts.incidentAt, saved);

      await tap(tester, 'When it happened');
      await tester.tap(find.widgetWithText(SimpleDialogOption, 'Not set'));
      await tester.pumpAndSettle();
      expect(cases.file.facts.incidentAt, isNull);
    });

    testWidgets('the bill amount must be a number', (tester) async {
      await open(tester);
      await tap(tester, 'Case details');
      await tap(tester, 'Bill amount (rupees)');
      await tester.enterText(find.byKey(const Key('fact-field')), 'a lot');
      await tap(tester, 'Save');
      expect(cases.file.facts.billAmount, isNull);
      expect(find.text('Type the amount in numbers.'), findsOneWidget);
      await tester.enterText(find.byKey(const Key('fact-field')), '12,500');
      await tap(tester, 'Save');
      expect(cases.file.facts.billAmount, 12500);
    });
  });

  testWidgets('links the escalation steps with no timer run out', (
    tester,
  ) async {
    await open(tester);
    await tap(tester, 'Where to complain');
    expect(find.byType(LadderScreen), findsOneWidget);
  });

  testWidgets('lists the documents of the case', (tester) async {
    await open(
      tester,
      file().copyWith(
        drafts: const [
          Draft(id: 'f1', to: 'Sample Hospital', subject: 'Sample', body: 'B'),
        ],
      ),
    );
    await tap(tester, 'Draft: Sample');
    expect(find.text('Draft'), findsOneWidget);
  });

  testWidgets('says so when nothing can be saved', (tester) async {
    store.problem = StoreProblem.unavailable;
    await open(tester);
    expect(find.textContaining('This device cannot save'), findsOneWidget);
  });

  testWidgets('a full case fits at large text', (tester) async {
    final now = clock.now();
    store.photos['p1'] = png;
    await open(
      tester,
      file(
        actions: const [complaintTimer],
        facts: const Facts({'hospital_name': 'A long made-up hospital name'}),
        timers: [
          CaseTimer(
            id: 't1',
            actionId: 'other',
            startedAt: now,
            dueAt: now.add(const Duration(hours: 2)),
            text: const LText('Send it to the next office'),
          ),
        ],
        timeline: [
          TimelineEvent(
            id: 'e1',
            at: now,
            type: 'staff_reply',
            staffName: 'A long made-up staff name',
            text: 'A long made-up reply. ' * 5,
          ),
          TimelineEvent(id: 'e2', at: now, type: 'photo', photoId: 'p1'),
        ],
      ),
    );
    usePhone(tester, textScale: 2);
    await tester.pumpAndSettle();
    await tap(tester, 'Case details');
    for (var i = 0; i < 30; i++) {
      await tester.drag(find.byType(Scrollable).first, const Offset(0, -500));
      await tester.pumpAndSettle();
    }
    expect(tester.takeException(), isNull);
  });
}
