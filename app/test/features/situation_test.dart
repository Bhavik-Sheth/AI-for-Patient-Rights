import 'package:arogyaone/app.dart';
import 'package:arogyaone/data/agent_api.dart';
import 'package:arogyaone/data/case_controller.dart';
import 'package:arogyaone/data/case_store.dart';
import 'package:arogyaone/data/fake_agent_api.dart';
import 'package:arogyaone/data/models.dart';
import 'package:arogyaone/features/emergency/emergency_screen.dart';
import 'package:arogyaone/features/intake/intake_screen.dart';
import 'package:arogyaone/features/situation/situation_screen.dart';
import 'package:arogyaone/platform/notifier.dart';
import 'package:arogyaone/platform/read_aloud.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:speech_to_text_platform_interface/speech_to_text_platform_interface.dart';
import 'package:url_launcher_platform_interface/url_launcher_platform_interface.dart';

import '../data/samples.dart';
import 'desk_card_test.dart' show FakeReadAloud;
import 'fake_notifier.dart';
import 'intake_support.dart';
import 'voice_test.dart' show FakeRecogniser;

const typed = 'They will not let my relative leave until we pay';

late CaseController cases;

FakeAgentApi fake([String? script]) =>
    FakeAgentApi(delay: Duration.zero, script: script);

Future<void> pumpApp(
  WidgetTester tester, {
  AgentApi? api,
  MemoryStore? store,
  String location = '/',
  double textScale = 1,
}) async {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1;
  tester.platformDispatcher.textScaleFactorTestValue = textScale;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
  cases = CaseController(api ?? fake(), store ?? MemoryStore(consent: true));
  addTearDown(cases.dispose);
  await tester.pumpWidget(
    CaseScope(
      controller: cases,
      child: ArogyaApp(initialLocation: location),
    ),
  );
  await tester.pumpAndSettle();
}

/// Lets a turn finish. A stream reports that it is done on the real event loop,
/// which a widget test only turns inside `runAsync`.
Future<void> settle(WidgetTester tester) async {
  for (var i = 0; i < 3; i++) {
    await tester.pump();
    await tester.runAsync(() => Future<void>.delayed(Duration.zero));
  }
  await tester.pumpAndSettle();
}

/// Scrolls the screen's list until [finder] is built and in view.
Future<void> reveal(WidgetTester tester, Finder finder) async {
  if (finder.evaluate().isEmpty) {
    await tester.scrollUntilVisible(
      finder,
      200,
      scrollable: find.byType(Scrollable).first,
    );
  }
  await tester.ensureVisible(finder.first);
  await tester.pumpAndSettle();
}

Future<void> tap(WidgetTester tester, Finder finder) async {
  await reveal(tester, finder);
  await tester.tap(finder.first);
  await settle(tester);
}

final messageBox = find.byKey(const Key('intake-message'));
final followUpBox = find.byKey(const Key('follow-up'));
final send = find.byKey(const Key('send'));

Finder option(String questionId, String value) =>
    find.byKey(Key('option-$questionId-$value'));

String textIn(WidgetTester tester, Finder field) => tester
    .widget<EditableText>(
      find.descendant(of: field, matching: find.byType(EditableText)),
    )
    .controller
    .text;

/// A case already saved on the device.
CaseFile savedCase() => CaseFile.fromJson({
  'case_id': '00000000-0000-0000-0000-000000000001',
  'created_at': '2026-12-31T10:00:00+05:30',
  'title': 'Sample case',
  'facts': {'state_code': 'MH', 'situation': 'discharge_held'},
  'claims': [claim('c1', 'A saved sample right')],
  'plan': [
    {'id': 'p1', 'when': 'now', 'text': text('A saved step for now')},
    {'id': 'p2', 'when': 'today', 'text': text('A saved step for today')},
    {'id': 'p3', 'when': 'this_week', 'text': text('A saved later step')},
  ],
});

Map<String, dynamic> question(
  String id,
  String? field, [
  List<String>? values,
]) => {
  'type': 'question',
  'id': id,
  'field': field,
  'text': text('Made-up question $id?'),
  'options': [
    for (final value in values ?? const <String>[])
      {'value': value, 'label': text('Option $value')},
  ],
};

const complete = {'type': 'done', 'reason': 'complete'};
const needsAnswer = {'type': 'done', 'reason': 'needs_answer'};

void main() {
  late RecordingLauncher launcher;

  setUp(() => UrlLauncherPlatform.instance = launcher = RecordingLauncher());
  // The plugin starts once in a test run, so one stand-in serves every test.
  final recogniser = FakeRecogniser();

  testWidgets('the lead story reaches the quoted right in 7 taps', (
    tester,
  ) async {
    final store = MemoryStore();
    await pumpApp(tester, store: store);
    await tap(tester, find.text('What is happening?'));
    await tester.enterText(messageBox, typed);

    var taps = 0;
    Future<void> count(Finder finder) async {
      taps++;
      await tap(tester, finder);
    }

    await count(send);
    await count(find.text('I agree'));
    // The hospital's name field has the focus, so typing needs no tap.
    final name = find.byKey(const Key('answer-q-hospital_name'));
    expect(
      tester
          .widget<EditableText>(
            find.descendant(of: name, matching: find.byType(EditableText)),
          )
          .focusNode
          .hasFocus,
      isTrue,
    );
    await tester.enterText(name, 'Sample Hospital');
    await count(option('q-state_code', 'MH'));
    // In a browser, a field that keeps the focus after this tap cannot be typed
    // in again.
    expect(
      tester
          .widget<EditableText>(
            find.descendant(of: name, matching: find.byType(EditableText)),
          )
          .focusNode
          .hasFocus,
      isFalse,
    );
    await count(option('q-hospital_type', 'private'));
    await count(option('q-fit_to_leave', 'yes'));
    await count(option('q-insurance', 'none'));
    await count(find.byKey(const Key('submit-answers')));

    expect(taps, 7);
    expect(find.byType(SituationScreen), findsOneWidget);
    expect(
      find.textContaining('a patient shall not be detained'),
      findsWidgets,
    );
    expect(cases.file.facts.hospitalName, 'Sample Hospital');
    expect(cases.file.title, typed);
    expect(
      find.text('Written by AI. Information, not legal advice.'),
      findsOneWidget,
    );
  });

  testWidgets('a claim shows its quote, section, link and checked date', (
    tester,
  ) async {
    await pumpApp(
      tester,
      store: MemoryStore(saved: savedCase()),
      location: '/situation',
    );
    expect(find.text('A saved sample right'), findsOneWidget);
    expect(
      find.text('“SAMPLE TEXT, not the official wording: a made-up rule.”'),
      findsOneWidget,
    );
    expect(find.text('Sample source, section 1'), findsOneWidget);
    expect(find.text('Checked Dec 31, 2026'), findsOneWidget);
    await tap(tester, find.text('https://example.org/sample-source'));
    expect(launcher.launched, ['https://example.org/sample-source']);
  });

  testWidgets('the plan is listed by now, today and this week', (tester) async {
    await pumpApp(
      tester,
      store: MemoryStore(saved: savedCase()),
      location: '/situation',
    );
    await reveal(tester, find.text('A saved later step'));
    final order = [
      for (final label in [
        'Now',
        'A saved step for now',
        'Today',
        'A saved step for today',
        'This week',
        'A saved later step',
      ])
        tester.getTopLeft(find.text(label)).dy,
    ];
    expect(order, [...order]..sort());
  });

  testWidgets('unconfirmed says so, with a helpline to tap', (tester) async {
    await pumpApp(tester, location: '/intake');
    await tap(tester, find.text('Records refused'));

    expect(find.byType(SituationScreen), findsOneWidget);
    expect(cases.file.facts.situation, 'records_refused');
    expect(cases.file.title, 'Records refused');
    expect(find.text('I could not confirm this'), findsOneWidget);
    await tap(tester, find.text('Emergency: 112'));
    expect(launcher.launched, ['tel:112']);
  });

  testWidgets('a typed incident time is sent with its offset', (tester) async {
    for (final (words, sent) in [
      ('2026-12-31 10:30', DateTime(2026, 12, 31, 10, 30)),
      ('2026-12-31T10:30:00+05:30', DateTime.utc(2026, 12, 31, 5)),
      // No time of day was given, so none is made up.
      ('2026-12-31', null),
    ]) {
      final api = LinesApi([
        [question('when', 'incident_at'), needsAnswer],
        [complete],
      ]);
      await tester.pumpWidget(const SizedBox());
      await pumpApp(tester, api: api, location: '/intake');
      await tester.enterText(messageBox, typed);
      await tap(tester, send);
      await tester.enterText(find.byKey(const Key('answer-when')), words);
      await tap(tester, find.byKey(const Key('submit-answers')));

      final request = api.requests.last;
      expect(
        request.facts.incidentAt,
        sent?.toUtc().toIso8601String(),
        reason: words,
      );
      if (sent == null) expect(request.message, contains(words));
    }
  });

  testWidgets('each quick button sets its situation', (tester) async {
    for (final (label, situation) in [
      ('Held over a bill', 'discharge_held'),
      ('Emergency care refused', 'emergency_refused'),
      ('Records refused', 'records_refused'),
      ('Overcharged', 'overcharging'),
    ]) {
      final api = LinesApi([
        [complete],
      ]);
      await tester.pumpWidget(const SizedBox());
      await pumpApp(tester, api: api, location: '/intake');
      await tap(tester, find.text(label));
      expect(api.requests.single.facts.situation, situation, reason: label);
      expect(api.requests.single.message, isNull, reason: label);
    }
  });

  testWidgets('an error keeps the saved plan and shows helplines', (
    tester,
  ) async {
    await pumpApp(
      tester,
      api: fake('model_down'),
      store: MemoryStore(saved: savedCase(), consent: true),
      location: '/situation',
    );
    await reveal(tester, followUpBox);
    await tester.enterText(followUpBox, 'What now?');
    await tap(tester, find.byKey(const Key('send-follow-up')));

    // The text stays, to be sent again.
    expect(textIn(tester, followUpBox), 'What now?');
    await tester.drag(find.byType(Scrollable).first, const Offset(0, 5000));
    await tester.pumpAndSettle();
    expect(
      find.text(
        'The assistant could not answer. There is no new advice. '
        'What was saved before is kept.',
      ),
      findsOneWidget,
    );
    await tap(tester, find.text('Emergency: 112'));
    expect(launcher.launched, ['tel:112']);
    await reveal(tester, find.text('A saved step for now'));
    expect(cases.file.claims, hasLength(1));
    expect(cases.file.plan, hasLength(3));
  });

  testWidgets('a failed first send keeps the typed text on intake', (
    tester,
  ) async {
    await pumpApp(tester, api: fake('model_down'), location: '/intake');
    await tester.enterText(messageBox, typed);
    await tap(tester, send);
    expect(find.byType(IntakeScreen), findsOneWidget);
    expect(textIn(tester, messageBox), typed);
    expect(find.textContaining('There is no new advice'), findsOneWidget);
    await reveal(tester, find.text('Emergency: 112'));
  });

  testWidgets('each failure says what happened', (tester) async {
    for (final (failure, words) in [
      (const AgentFailure(AgentFailureKind.offline), 'You are offline'),
      (
        const AgentFailure(
          AgentFailureKind.rateLimited,
          retryAfter: Duration(seconds: 30),
        ),
        'Try again in 30 seconds',
      ),
      (const AgentFailure(AgentFailureKind.cutOff), 'stopped part way'),
    ]) {
      await tester.pumpWidget(const SizedBox());
      await pumpApp(
        tester,
        api: LinesApi([
          [failure],
        ]),
        location: '/intake',
      );
      await tester.enterText(messageBox, typed);
      await tap(tester, send);
      expect(find.textContaining(words), findsOneWidget, reason: words);
      expect(textIn(tester, messageBox), typed);
    }
  });

  testWidgets('step_limit says the answer is partial', (tester) async {
    await pumpApp(
      tester,
      api: LinesApi([
        [
          {'type': 'claim', 'claim': claim('c1')},
          {'type': 'done', 'reason': 'step_limit'},
        ],
      ]),
      location: '/intake',
    );
    await tester.enterText(messageBox, typed);
    await tap(tester, send);
    expect(find.byType(SituationScreen), findsOneWidget);
    expect(find.textContaining('This answer is partial'), findsOneWidget);
  });

  testWidgets('consent is asked once; refusing sends nothing', (tester) async {
    final api = LinesApi([
      [complete],
    ]);
    await pumpApp(
      tester,
      api: api,
      store: MemoryStore(saved: savedCase()),
      location: '/intake',
    );
    await tester.enterText(messageBox, typed);
    await tap(tester, send);
    expect(find.textContaining('Sarvam'), findsOneWidget);
    expect(find.textContaining('may still be sent'), findsOneWidget);
    expect(find.textContaining('speech service'), findsOneWidget);
    await tap(tester, find.text('Not now'));

    expect(api.requests, isEmpty);
    expect(cases.consent, isFalse);
    expect(textIn(tester, messageBox), typed);
    expect(find.textContaining('Nothing was sent'), findsOneWidget);

    // Emergency and the saved case still work.
    await tap(tester, find.byKey(const Key('emergency-button')));
    expect(find.byType(EmergencyScreen), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tap(tester, find.text('See your situation'));
    expect(find.text('A saved sample right'), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();

    await tap(tester, send);
    await tap(tester, find.text('I agree'));
    expect(api.requests, hasLength(1));
    expect(cases.consent, isTrue);

    await reveal(tester, followUpBox);
    await tester.enterText(followUpBox, 'And then?');
    await tap(tester, find.byKey(const Key('send-follow-up')));
    expect(find.text('I agree'), findsNothing);
    expect(api.requests, hasLength(2));
    expect(api.requests.last.message, 'And then?');
    expect(textIn(tester, followUpBox), isEmpty);
  });

  testWidgets('refusing consent on a question answers nothing', (tester) async {
    final api = LinesApi([
      [complete],
    ]);
    await pumpApp(
      tester,
      api: api,
      store: MemoryStore(saved: savedCase()),
      location: '/situation',
    );
    await tap(tester, find.text('Another state'));
    await tap(tester, find.text('Not now'));
    expect(api.requests, isEmpty);
    expect(cases.file.facts.stateCode, 'MH');
  });

  testWidgets('the state is shown and can be changed', (tester) async {
    final api = LinesApi([
      [complete],
    ]);
    await pumpApp(
      tester,
      api: api,
      store: MemoryStore(saved: savedCase(), consent: true),
      location: '/situation',
    );
    ChoiceChip chip(String label) =>
        tester.widget(find.widgetWithText(ChoiceChip, label));
    expect(chip('Maharashtra').selected, isTrue);
    await tap(tester, find.text('Another state'));
    expect(api.requests.single.facts.stateCode, 'other');
    expect(api.requests.single.message, isNull);
    expect(chip('Another state').selected, isTrue);
  });

  testWidgets('I don\'t know is never sent for threats or situation', (
    tester,
  ) async {
    final api = LinesApi([
      [
        question('q1', 'hospital_type', ['private', 'unknown']),
        question('q2', 'threatened', ['yes', 'no']),
        question('q3', 'situation', ['other']),
        question('q4', 'bill_amount'),
        question('q5', null),
        needsAnswer,
      ],
      [complete],
    ]);
    await pumpApp(tester, api: api, location: '/intake');
    await tester.enterText(messageBox, typed);
    await tap(tester, send);

    // One "I don't know" each, and the server's own is not repeated.
    expect(option('q1', 'unknown'), findsNothing);
    for (final id in ['q1', 'q2', 'q3', 'q4', 'q5']) {
      await tap(tester, find.byKey(Key('unknown-$id')));
    }
    await tap(tester, find.byKey(const Key('submit-answers')));

    final sent = api.requests.last;
    expect(sent.facts.hospitalType, 'unknown');
    expect(sent.facts.threatened, isNull);
    expect(sent.facts.situation, isNull);
    expect(sent.facts.billAmount, isNull);
    expect(
      sent.message,
      "Made-up question q2? I don't know\n"
      "Made-up question q3? I don't know\n"
      "Made-up question q4? I don't know\n"
      "I don't know",
    );
  });

  testWidgets('a bill amount in rupees becomes a number', (tester) async {
    for (final (answer, amount, message) in [
      ('₹ 1,20,000', 120000, null),
      ('Rs. 5000/-', 5000, null),
      ('about two lakh', null, 'Made-up question q4? about two lakh'),
      ('Infinity', null, 'Made-up question q4? Infinity'),
    ]) {
      final api = LinesApi([
        [question('q4', 'bill_amount'), needsAnswer],
        [complete],
      ]);
      await tester.pumpWidget(const SizedBox());
      await pumpApp(tester, api: api, location: '/intake');
      await tester.enterText(messageBox, typed);
      await tap(tester, send);
      await tester.enterText(find.byKey(const Key('answer-q4')), answer);
      await tester.pump();
      await tap(tester, find.byKey(const Key('submit-answers')));
      expect(api.requests.last.facts.billAmount, amount, reason: answer);
      expect(api.requests.last.message, message, reason: answer);
    }
  });

  testWidgets('a form that could not be sent keeps its answers', (
    tester,
  ) async {
    final api = LinesApi([
      [
        question('q1', 'hospital_name'),
        question('q2', 'fit_to_leave', ['yes', 'no']),
        needsAnswer,
      ],
      [const AgentFailure(AgentFailureKind.offline)],
      [complete],
    ]);
    await pumpApp(tester, api: api, location: '/intake');
    await tester.enterText(messageBox, typed);
    await tap(tester, send);
    final submit = find.byKey(const Key('submit-answers'));
    expect(tester.widget<FilledButton>(submit).onPressed, isNull);
    await tester.enterText(
      find.byKey(const Key('answer-q1')),
      'Sample Hospital',
    );
    await tap(tester, option('q2', 'yes'));
    await tap(tester, submit);
    await reveal(tester, find.textContaining('You are offline'));
    await tap(tester, submit);
    expect(api.requests.last.facts.hospitalName, 'Sample Hospital');
    expect(api.requests.last.facts.fitToLeave, 'yes');
    expect(find.byType(SituationScreen), findsOneWidget);
  });

  testWidgets('the form on the situation screen keeps its answers too', (
    tester,
  ) async {
    final api = LinesApi([
      [
        question('q1', 'state_code', ['MH', 'other']),
        question('q2', 'hospital_name'),
        needsAnswer,
      ],
      [const AgentFailure(AgentFailureKind.offline)],
      [complete],
    ]);
    await pumpApp(
      tester,
      api: api,
      store: MemoryStore(
        saved: savedCase().copyWith(facts: const Facts()),
        consent: true,
      ),
      location: '/situation',
    );
    await reveal(tester, followUpBox);
    await tester.enterText(followUpBox, 'What now?');
    await tap(tester, find.byKey(const Key('send-follow-up')));
    await tap(tester, option('q1', 'MH'));
    await tester.enterText(
      find.byKey(const Key('answer-q2')),
      'Sample Hospital',
    );
    await tester.pump();
    final submit = find.byKey(const Key('submit-answers'));
    await tap(tester, submit);
    expect(cases.failure?.kind, AgentFailureKind.offline);
    expect(textIn(tester, find.byKey(const Key('answer-q2'))), isNotEmpty);
    await tap(tester, submit);
    expect(api.requests.last.facts.hospitalName, 'Sample Hospital');
    expect(api.requests.last.facts.stateCode, 'MH');
  });

  testWidgets('another state code is shown as it is', (tester) async {
    await pumpApp(
      tester,
      store: MemoryStore(
        saved: savedCase().copyWith(
          facts: const Facts().merge({'state_code': 'KA'}),
        ),
      ),
      location: '/situation',
    );
    expect(find.text('State of the hospital: KA'), findsOneWidget);
  });

  testWidgets('typed text is still there after leaving a failed turn', (
    tester,
  ) async {
    final api = LinesApi([
      [
        {'type': 'status', 'stage': 'understanding'},
        {'type': 'error', 'code': 'model_unavailable'},
        {'type': 'done', 'reason': 'error'},
      ],
      [const AgentFailure(AgentFailureKind.cutOff)],
      [complete],
    ]);
    await pumpApp(tester, api: api);
    await tap(tester, find.text('What is happening?'));
    await tester.enterText(messageBox, typed);
    await tap(tester, send);
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tap(tester, find.text('What is happening?'));
    expect(textIn(tester, messageBox), typed);

    // The follow-up box of the other screen has it too, and is emptied once
    // the message has been answered.
    await tap(tester, find.text('See your situation'));
    await reveal(tester, followUpBox);
    expect(textIn(tester, followUpBox), typed);
    await tap(tester, find.byKey(const Key('send-follow-up')));
    expect(textIn(tester, followUpBox), typed);
    await tap(tester, find.byKey(const Key('send-follow-up')));
    expect(textIn(tester, followUpBox), isEmpty);
    expect(api.requests, hasLength(3));

    // So is the box on the screen left underneath.
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(textIn(tester, messageBox), isEmpty);
  });

  testWidgets('intake scrolls up to say that a form was not sent', (
    tester,
  ) async {
    await pumpApp(
      tester,
      api: LinesApi([
        [
          for (var i = 1; i <= 6; i++) question('q$i', 'city', ['yes', 'no']),
          needsAnswer,
        ],
        [const AgentFailure(AgentFailureKind.offline)],
      ]),
      location: '/intake',
    );
    await tester.enterText(messageBox, typed);
    await tap(tester, send);
    await tap(tester, option('q6', 'yes'));
    await tap(tester, find.byKey(const Key('submit-answers')));
    final notice = tester.getRect(find.textContaining('You are offline'));
    expect(notice.top, greaterThan(0));
    expect(notice.bottom, lessThan(844));
  });

  testWidgets('the picked state can be tapped to try a failed change again', (
    tester,
  ) async {
    final api = LinesApi([
      [const AgentFailure(AgentFailureKind.offline)],
      [complete],
    ]);
    await pumpApp(
      tester,
      api: api,
      store: MemoryStore(saved: savedCase(), consent: true),
      location: '/situation',
    );
    await tap(tester, find.text('Maharashtra'));
    expect(api.requests, isEmpty);
    await tap(tester, find.text('Another state'));
    await tap(tester, find.text('Another state'));
    expect(api.requests, hasLength(2));
    expect(api.requests.last.facts.stateCode, 'other');
    await tap(tester, find.text('Another state'));
    expect(api.requests, hasLength(2));
  });

  testWidgets('the mic on intake writes into the message box', (tester) async {
    SpeechToTextPlatform.instance = recogniser;
    recogniser.localeId = null;
    await pumpApp(tester, location: '/intake');
    await tap(tester, find.byTooltip('Speak'));
    recogniser.hear('a made-up bill', last: true);
    await settle(tester);
    expect(textIn(tester, messageBox), 'a made-up bill');
    await tap(tester, find.byTooltip('Stop listening'));
    // Lets the recogniser's own timers run out.
    await tester.pump(const Duration(seconds: 10));
    // Speaking sends nothing.
    expect(cases.file.messages, isEmpty);
  });

  testWidgets('the mic hears nothing before consent', (tester) async {
    SpeechToTextPlatform.instance = recogniser;
    recogniser.localeId = null;
    await pumpApp(tester, store: MemoryStore(), location: '/intake');
    await tap(tester, find.byTooltip('Speak'));
    expect(find.textContaining('speech service'), findsOneWidget);
    await tap(tester, find.text('Not now'));
    expect(recogniser.localeId, isNull);
    expect(cases.consent, isFalse);

    await tap(tester, find.byTooltip('Speak'));
    expect(recogniser.localeId, isNull);
    await tap(tester, find.text('I agree'));
    expect(recogniser.localeId, 'en-IN');
    expect(cases.consent, isTrue);
    await tap(tester, find.byTooltip('Stop listening'));
    // Lets the recogniser's own timers run out.
    await tester.pump(const Duration(seconds: 10));
  });

  testWidgets('a long message is cut to 4000 characters', (tester) async {
    final api = LinesApi([
      [complete],
    ]);
    await pumpApp(tester, api: api, location: '/intake');
    await tester.enterText(messageBox, 'क' * 4100);
    await tap(tester, send);
    expect(api.requests.single.message!.runes.length, 4000);
    expect(cases.file.title.runes.length, lessThanOrEqualTo(60));
  });

  testWidgets('the screens say when nothing can be saved', (tester) async {
    for (final (problem, words) in [
      (StoreProblem.unavailable, 'cannot save'),
      (StoreProblem.unreadable, 'could not be read'),
    ]) {
      for (final location in ['/intake', '/situation']) {
        await tester.pumpWidget(const SizedBox());
        await pumpApp(
          tester,
          store: MemoryStore(problem: problem),
          location: location,
        );
        expect(find.textContaining(words), findsOneWidget, reason: location);
      }
    }
  });

  testWidgets('an empty case points to intake', (tester) async {
    await pumpApp(tester, location: '/situation');
    await tap(tester, find.text('Tell us what is happening'));
    expect(find.byType(IntakeScreen), findsOneWidget);
  });

  testWidgets('the answer offers the card, timer, draft, ladder and steps', (
    tester,
  ) async {
    readAloud = FakeReadAloud();
    final store = MemoryStore(consent: true);
    final api = FakeAgentApi(delay: Duration.zero);
    await pumpApp(tester, api: api, store: store, location: '/situation');
    cases.answer({
      'state_code': 'MH',
      'hospital_name': 'Sample Hospital',
      'hospital_type': 'private',
      'fit_to_leave': 'yes',
      'insurance': 'none',
    });
    await settle(tester);

    for (final (label, location) in [
      ('Show at the desk', '/desk-card/d1'),
      ('Read the complaint draft', '/draft/f1'),
      ('Where to complain', '/ladder'),
    ]) {
      final router = GoRouter.of(tester.element(find.byType(Scaffold).first));
      await tap(tester, find.text(label));
      expect(
        router.routerDelegate.currentConfiguration.last.matchedLocation,
        location,
      );
      router.go('/situation');
      await tester.pumpAndSettle();
    }
    // Looking is not approving.
    expect(cases.file.timeline, isEmpty);
    expect(cases.file.timers, isEmpty);

    // The timer asks when to start, starts once and logs one approval.
    notifier = FakeNotifier();
    await tap(tester, find.text('Start the 24-hour timer'));
    expect(cases.file.timers, isEmpty);
    await tap(tester, find.text('Just now'));
    expect(cases.file.timers.single.state, 'running');
    expect(cases.file.timeline.single.type, 'approval');
    expect(find.text('Start the 24-hour timer'), findsNothing);
    await tap(tester, find.text('Timers'));
    expect(find.text('Stop timer'), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();

    await tap(tester, find.text('How I worked this out'));
    await reveal(
      tester,
      find.text(
        'Checked 2 statements against the sample '
        'source',
      ),
    );
    expect(
      find.textContaining('Show the desk card at the billing desk first'),
      findsOneWidget,
    );
  });

  testWidgets('a call button calls and puts the tap on the timeline', (
    tester,
  ) async {
    await pumpApp(
      tester,
      api: LinesApi([
        [
          {
            'type': 'action',
            'action': action('a1', 'call', {'phone': '1800 123 2211'}),
          },
          complete,
        ],
      ]),
      location: '/intake',
    );
    await tester.enterText(messageBox, typed);
    await tap(tester, send);
    expect(launcher.launched, isEmpty);
    await tap(tester, find.text('Do it'));
    expect(launcher.launched, ['tel:18001232211']);
    expect(cases.file.timeline.single.type, 'approval');
  });

  testWidgets('large text fits the sheet, the form and the answer', (
    tester,
  ) async {
    await pumpApp(
      tester,
      store: MemoryStore(),
      location: '/intake',
      textScale: 2,
    );
    Future<void> toTheEnd() async {
      for (var i = 0; i < 25; i++) {
        await tester.drag(find.byType(Scrollable).first, const Offset(0, -500));
        await tester.pumpAndSettle();
      }
      expect(tester.takeException(), isNull);
    }

    await tester.enterText(messageBox, typed);
    await tap(tester, send);
    expect(tester.takeException(), isNull);
    await tap(tester, find.text('I agree'));
    await toTheEnd();

    cases.answer({
      'state_code': 'MH',
      'hospital_name': 'Sample Hospital',
      'hospital_type': 'private',
      'fit_to_leave': 'yes',
      'insurance': 'none',
    });
    await settle(tester);
    await tester.pumpWidget(const SizedBox());
    await pumpApp(
      tester,
      store: MemoryStore(saved: cases.file),
      location: '/situation',
      textScale: 2,
    );
    await toTheEnd();
  });
}
