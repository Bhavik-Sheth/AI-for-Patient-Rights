// The app in Hindi, on a 390 x 844 phone. All data is made up.
import 'dart:io';

import 'package:arogyaone/app.dart';
import 'package:arogyaone/data/agent_api.dart';
import 'package:arogyaone/data/apply_event.dart';
import 'package:arogyaone/data/auth_service.dart';
import 'package:arogyaone/data/case_controller.dart';
import 'package:arogyaone/data/events.dart';
import 'package:arogyaone/data/fake_agent_api.dart';
import 'package:arogyaone/data/models.dart';
import 'package:arogyaone/features/account/account.dart';
import 'package:arogyaone/platform/notifier.dart';
import 'package:arogyaone/platform/read_aloud.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

import 'desk_card_test.dart' show FakeReadAloud;
import 'fake_notifier.dart';
import 'intake_support.dart';

/// The fake agent, keeping what it was asked.
class RecordingApi implements AgentApi {
  final _fake = FakeAgentApi(delay: Duration.zero);
  final requests = <AgentRequest>[];

  @override
  Stream<AgentEvent> send(AgentRequest request) {
    requests.add(request);
    return _fake.send(request);
  }
}

const routes = [
  '/',
  '/case',
  '/help',
  '/insurance',
  '/emergency',
  '/intake',
  '/situation',
  '/desk-card/d1',
  '/draft/f1',
  '/ladder',
  '/account',
];

late CaseController cases;

/// What may stay in Latin letters on a Hindi screen: names, numbers that are
/// part of a name, and the words of a source, which are never translated.
final _latin = [
  RegExp(r'SAMPLE TEXT[^\n”"]*'),
  RegExp(r'\(?Sample source[^\n]*'),
  RegExp(r'Sample section'),
  RegExp(r'Sample Hospital'),
  RegExp(r'https?://\S+'),
  RegExp(r'[\w-]+(\.[\w-]+)+'),
  RegExp(r'\[blank\]'),
  RegExp(r'ArogyaOne|English|Sarvam|Google|PM-JAY|IRDAI|\bAI\b|\bMB\b'),
  // The Hindi locale writes these in Latin letters.
  RegExp(r'\b[AP]M\b'),
];

/// Fails on English left on the screen.
void expectHindi(WidgetTester tester, String screen) {
  final left = <String>[];
  for (final widget in tester.widgetList<RichText>(find.byType(RichText))) {
    var shown = widget.text.toPlainText();
    for (final allowed in _latin) {
      shown = shown.replaceAll(allowed, '');
    }
    if (RegExp(r'[A-Za-z]{2,}').hasMatch(shown)) left.add(shown);
  }
  expect(left, isEmpty, reason: screen);
}

void usePhone(WidgetTester tester, {double textScale = 1}) {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1;
  tester.platformDispatcher.textScaleFactorTestValue = textScale;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
}

Future<void> pumpApp(
  WidgetTester tester,
  MemoryStore store, {
  AgentApi? api,
  String location = '/',
  Account? Function(CaseController)? account,
}) async {
  cases = CaseController(api ?? RecordingApi(), store);
  addTearDown(cases.dispose);
  final signedIn = account?.call(cases);
  final app = ArogyaApp(key: UniqueKey(), initialLocation: location);
  await tester.pumpWidget(
    CaseScope(
      controller: cases,
      child: signedIn == null
          ? app
          : AccountScope(account: signedIn, child: app),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> settle(WidgetTester tester) async {
  for (var i = 0; i < 3; i++) {
    await tester.pump();
    await tester.runAsync(() => Future<void>.delayed(Duration.zero));
  }
  await tester.pumpAndSettle();
}

Future<void> tap(WidgetTester tester, Finder finder) async {
  if (finder.evaluate().isEmpty) {
    await tester.scrollUntilVisible(
      finder,
      200,
      scrollable: find.byType(Scrollable).first,
    );
  }
  await tester.ensureVisible(finder.first);
  await tester.pumpAndSettle();
  await tester.tap(finder.first);
  await settle(tester);
}

/// Lays out the whole screen and checks what it shows. An overflow fails the
/// test by itself.
Future<void> look(WidgetTester tester, String screen) async {
  expectHindi(tester, screen);
  final list = find.byType(Scrollable);
  if (list.evaluate().isNotEmpty) {
    for (var i = 0; i < 12; i++) {
      await tester.drag(list.first, const Offset(0, -600));
      await tester.pumpAndSettle();
      expectHindi(tester, screen);
    }
    await tester.drag(list.first, const Offset(0, 9000));
    await tester.pumpAndSettle();
  }
}

// `pageBack` looks for the English tooltip.
Future<void> back(WidgetTester tester) async {
  await tester.tap(find.byType(BackButton));
  await tester.pumpAndSettle();
}

/// A case as the lead story leaves it, with a running timer and a log.
Future<CaseFile> fullCase(WidgetTester tester) async {
  final events = await tester.runAsync(
    () => FakeAgentApi(delay: Duration.zero)
        .send(
          const AgentRequest(
            language: 'hi',
            consent: true,
            message: 'मदद',
            facts: Facts({
              'situation': 'discharge_held',
              'state_code': 'MH',
              'hospital_name': 'Sample Hospital',
              'hospital_type': 'private',
              'fit_to_leave': 'yes',
              'insurance': 'government_scheme',
            }),
          ),
        )
        .toList(),
  );
  var file = events!.fold(
    CaseFile(
      caseId: 'case-hi',
      createdAt: DateTime(2026, 12, 31, 10),
      facts: const Facts({
        'state_code': 'MH',
        'hospital_name': 'Sample Hospital',
        'incident_at': '2026-12-31T04:30:00.000Z',
      }),
    ),
    applyEvent,
  );
  return file.copyWith(
    timers: [
      CaseTimer(
        id: 't1',
        actionId: 'used',
        startedAt: DateTime.now(),
        dueAt: DateTime.now().add(const Duration(hours: 24)),
        text: const LText('Go up a step', 'अगले कदम पर जाएँ'),
      ),
      CaseTimer(
        id: 't2',
        actionId: 'passed',
        startedAt: DateTime(2026, 12, 31, 10),
        dueAt: DateTime(2026, 12, 31, 11),
        text: const LText('Go up a step', 'अगले कदम पर जाएँ'),
        state: 'fired',
      ),
    ],
    timeline: [
      for (final (i, type) in ['note', 'staff_reply', 'timer'].indexed)
        TimelineEvent(
          id: 'e$i',
          at: DateTime(2026, 12, 31, 10, i),
          type: type,
          text: 'बिल भरने को कहा',
          staffName: type == 'staff_reply' ? 'सीमा' : null,
        ),
    ],
  );
}

MemoryStore hindiStore({CaseFile? saved, bool consent = true}) =>
    MemoryStore(saved: saved, consent: consent)..settings['language'] = 'hi';

void main() {
  late FakeReadAloud voice;
  late FakeNotifier notices;

  // The real Devanagari widths, or the overflow checks would mean little.
  setUpAll(() async {
    final font = File('assets/fonts/NotoSansDevanagari-VF.ttf');
    await (FontLoader('NotoSansDevanagari')
          ..addFont(Future.value(ByteData.sublistView(font.readAsBytesSync()))))
        .load();
  });

  setUp(() {
    readAloud = voice = FakeReadAloud();
    notifier = notices = FakeNotifier();
  });

  testWidgets('Home switches the language and it is remembered', (
    tester,
  ) async {
    usePhone(tester);
    final store = MemoryStore();
    await pumpApp(tester, store);
    expect(find.text('What is happening?'), findsOneWidget);

    await tap(tester, find.text('हिन्दी'));
    expect(find.text('क्या हुआ है?'), findsOneWidget);
    await look(tester, '/');
    expect(cases.language, 'hi');

    // Opened again.
    await pumpApp(tester, store);
    expect(find.text('क्या हुआ है?'), findsOneWidget);

    await tap(tester, find.text('English'));
    expect(find.text('What is happening?'), findsOneWidget);
    expect(store.settings['language'], 'en');
  });

  test('removing the saved data keeps the language', () async {
    final store = hindiStore();
    final cases = CaseController(FakeAgentApi(), store);
    await cases.clear();
    expect(cases.language, 'hi');
    expect(store.settings['language'], 'hi');
  });

  testWidgets('the lead story runs in Hindi', (tester) async {
    usePhone(tester);
    final api = RecordingApi();
    await pumpApp(tester, hindiStore(consent: false), api: api);

    // Intake.
    await tap(tester, find.text('क्या हुआ है?'));
    await look(tester, 'intake');
    await tester.enterText(
      find.byKey(const Key('intake-message')),
      'बिल भरे बिना मेरे पिता को जाने नहीं दे रहे',
    );
    await tap(tester, find.byKey(const Key('send')));
    expectHindi(tester, 'consent');
    await tap(tester, find.text('मैं सहमत हूँ'));
    await look(tester, 'questions');
    await tester.enterText(
      find.byKey(const Key('answer-q-hospital_name')),
      'Sample Hospital',
    );
    for (final (question, value) in [
      ('q-state_code', 'MH'),
      ('q-hospital_type', 'private'),
      ('q-fit_to_leave', 'yes'),
      ('q-insurance', 'none'),
    ]) {
      await tap(tester, find.byKey(Key('option-$question-$value')));
    }
    await tap(tester, find.byKey(const Key('submit-answers')));
    expect(api.requests.map((r) => r.language), ['hi', 'hi']);

    // Situation: the right in Hindi, the words of the source as they are.
    expect(
      find.text('बिल बाकी होने के कारण अस्पताल मरीज़ को रोक कर नहीं रख सकता।'),
      findsOneWidget,
    );
    expect(
      find.textContaining('“SAMPLE TEXT, not the official wording'),
      findsWidgets,
    );
    expect(find.textContaining('31 दिस'), findsWidgets);
    expect(find.textContaining('2026-12-31'), findsNothing);
    await look(tester, 'situation');
    await tap(tester, find.text('मैंने यह कैसे निकाला'));
    await look(tester, 'how it was worked out');

    // Desk card, read aloud.
    await tap(tester, find.text('काउंटर पर दिखाएँ'));
    expect(find.text('कृपया मरीज़ को घर जाने दें'), findsOneWidget);
    expectHindi(tester, 'desk card');
    await tap(tester, find.text('पढ़कर सुनाएँ'));
    expect(voice.spoken.single.$2, 'hi');
    expect(voice.spoken.single.$1, contains('कृपया मरीज़ को घर जाने दें'));
    await back(tester);

    // Timer.
    await tap(tester, find.text('24 घंटे का टाइमर शुरू करें'));
    expect(find.text('आपने लिखित शिकायत कब दी?'), findsOneWidget);
    expectHindi(tester, 'timer question');
    await tap(tester, find.text('अभी-अभी'));
    expect(notices.scheduled.values.single.$2, 'समय पूरा हो गया');

    // Complaint draft.
    await tap(tester, find.text('शिकायत का ड्राफ़्ट पढ़ें'));
    expect(find.text('बिल बाकी होने पर मरीज़ को रोक रखा है'), findsOneWidget);
    await look(tester, 'draft');
    await tap(tester, find.byKey(const Key('draft-copy')));
    expect(find.text('खाली जगहों के साथ भेजें?'), findsOneWidget);
    expectHindi(tester, 'blanks dialog');
    await tap(tester, find.text('वापस जाएँ'));
    await back(tester);

    // Escalation steps.
    await tap(tester, find.text('शिकायत कहाँ करें'));
    expect(find.text('1. अस्पताल का शिकायत कक्ष'), findsOneWidget);
    await look(tester, 'ladder');

    // Emergency.
    await tap(tester, find.byKey(const Key('emergency-button')));
    expect(find.text('एम्बुलेंस'), findsOneWidget);
    await look(tester, 'emergency');
  });

  for (final scale in [1.0, 2.0]) {
    for (final route in routes) {
      testWidgets('$route fits and is in Hindi at text size $scale', (
        tester,
      ) async {
        usePhone(tester, textScale: scale);
        final store = hindiStore(saved: await fullCase(tester));
        await pumpApp(tester, store, location: route);
        await look(tester, route);
      });
    }
  }

  testWidgets('the case tab and its dialogs fit and are in Hindi', (
    tester,
  ) async {
    usePhone(tester, textScale: 2);
    await pumpApp(
      tester,
      hindiStore(saved: await fullCase(tester)),
      location: '/case',
    );
    await tap(tester, find.text('केस की जानकारी'));
    await look(tester, 'case details');

    await tap(tester, find.text('अस्पताल का प्रकार'));
    expectHindi(tester, 'choice dialog');
    await tap(tester, find.text('धर्मार्थ ट्रस्ट').last);

    await tap(tester, find.text('यह कब हुआ'));
    expectHindi(tester, 'when dialog');
    await tap(tester, find.text('तारीख़ और समय चुनें'));
    expectHindi(tester, 'date picker');
    await tester.tapAt(const Offset(2, 2));
    await tester.pumpAndSettle();

    await tap(tester, find.text('स्टाफ़ का जवाब जोड़ें'));
    expectHindi(tester, 'staff reply dialog');
  });

  testWidgets('the signed-in account screen fits and is in Hindi', (
    tester,
  ) async {
    usePhone(tester, textScale: 2);
    final auth = FakeAuthService();
    Account? account;
    await pumpApp(
      tester,
      hindiStore(),
      location: '/account',
      account: (cases) => account = Account(
        auth,
        cases,
        client: MockClient(
          (_) async => http.Response('{"case_files": []}', 200),
        ),
      ),
    );
    addTearDown(() => account!.dispose());
    await look(tester, 'signed out');
    await tap(tester, find.text('Google से साइन इन करें'));
    await look(tester, 'signed in');
    await tap(tester, find.text('साइन आउट करें'));
    expectHindi(tester, 'sign out dialog');
  });
}
