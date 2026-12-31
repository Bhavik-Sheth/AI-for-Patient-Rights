import 'dart:async';

import 'package:arogyaone/app.dart';
import 'package:arogyaone/data/agent_api.dart';
import 'package:arogyaone/data/case_controller.dart';
import 'package:arogyaone/data/events.dart';
import 'package:arogyaone/data/models.dart';
import 'package:arogyaone/features/desk_card/desk_card_screen.dart';
import 'package:arogyaone/features/emergency/emergency_screen.dart';
import 'package:arogyaone/platform/read_aloud.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_case_store.dart';

class FailingApi implements AgentApi {
  @override
  Stream<AgentEvent> send(AgentRequest request) =>
      Stream.error(const AgentFailure(AgentFailureKind.offline));
}

class FakeReadAloud implements ReadAloud {
  final spoken = <(String, String)>[];
  var stops = 0;
  var languages = {'en', 'hi'};
  Completer<void>? speaking;

  @override
  Future<bool> supports(String lang) async => languages.contains(lang);

  @override
  Future<void> speak(String text, String lang) {
    spoken.add((text, lang));
    return (speaking = Completer<void>()).future;
  }

  @override
  Future<void> stop() async => stops++;
}

const quote = 'SAMPLE TEXT, not the official wording: a made-up rule.';

DeskCard card({bool hindi = true, List<String>? lines}) => DeskCard(
  id: 'd1',
  title: LText('Please let us go', hindi ? 'कृपया जाने दें' : null),
  lines: [
    for (final line in lines ?? const ['A made-up line.'])
      LText(line, hindi ? 'एक बनावटी पंक्ति।' : null),
  ],
  claimIds: const ['c1'],
  quote: quote,
  source: const Source(
    chunkId: 'k1',
    title: 'Sample source',
    section: '1',
    url: 'https://example.org/sample-source',
    checkedOn: '2026-12-31',
  ),
);

CaseController controller([DeskCard? deskCard]) => CaseController(
  FailingApi(),
  FakeCaseStore(
    CaseFile(
      caseId: 'case-1',
      createdAt: DateTime.utc(2026, 12, 31),
      deskCards: [?deskCard],
    ),
  ),
);

void usePhone(WidgetTester tester, {double textScale = 1}) {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1;
  tester.platformDispatcher.textScaleFactorTestValue = textScale;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
}

Future<void> pump(
  WidgetTester tester,
  CaseController cases, [
  String location = '/desk-card/d1',
]) async {
  await tester.pumpWidget(
    CaseScope(
      controller: cases,
      child: ArogyaApp(key: UniqueKey(), initialLocation: location),
    ),
  );
  await tester.pumpAndSettle();
}

double titleSize(WidgetTester tester) => tester
    .widget<Text>(find.byKey(const Key('desk-card-title')))
    .style!
    .fontSize!;

ScrollPosition textScroll(WidgetTester tester) => tester
    .state<ScrollableState>(
      find.descendant(
        of: find.byKey(const Key('desk-card-text')),
        matching: find.byType(Scrollable),
      ),
    )
    .position;

void main() {
  late FakeReadAloud voice;

  setUp(() => readAloud = voice = FakeReadAloud());

  testWidgets('opens from the store when the agent cannot be reached', (
    tester,
  ) async {
    usePhone(tester);
    await pump(tester, controller(card()));
    expect(find.text('Please let us go'), findsOneWidget);
    expect(find.text('A made-up line.'), findsOneWidget);
  });

  testWidgets('shows the quote and the source', (tester) async {
    usePhone(tester);
    await pump(tester, controller(card()));
    expect(find.text('“$quote”').hitTestable(), findsOneWidget);
    expect(find.text('Sample source, section 1').hitTestable(), findsOneWidget);
    expect(
      find.text('Source: example.org, checked Dec 31, 2026').hitTestable(),
      findsOneWidget,
    );
  });

  testWidgets('the language switch changes the card, not the screen', (
    tester,
  ) async {
    usePhone(tester);
    await pump(tester, controller(card()));
    final screen = tester.state(find.byType(Navigator).first);

    await tester.tap(find.text('हिन्दी'));
    await tester.pumpAndSettle();
    expect(find.text('कृपया जाने दें'), findsOneWidget);
    expect(find.text('एक बनावटी पंक्ति।'), findsOneWidget);
    expect(find.text('Please let us go'), findsNothing);
    expect(find.byType(DeskCardScreen), findsOneWidget);
    expect(tester.state(find.byType(Navigator).first), same(screen));

    await tester.tap(find.text('English'));
    await tester.pumpAndSettle();
    expect(find.text('Please let us go'), findsOneWidget);
  });

  testWidgets('no Hindi on the card, no Hindi switch', (tester) async {
    await pump(tester, controller(card(hindi: false)));
    expect(find.text('Please let us go'), findsOneWidget);
    expect(find.text('हिन्दी'), findsNothing);
  });

  testWidgets('reads the card aloud in the language shown, and stops', (
    tester,
  ) async {
    usePhone(tester);
    await pump(tester, controller(card()));
    await tester.tap(find.text('हिन्दी'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Read aloud'));
    await tester.pumpAndSettle();
    expect(voice.spoken, [('कृपया जाने दें\nएक बनावटी पंक्ति।', 'hi')]);

    final before = voice.stops;
    await tester.tap(find.text('Stop'));
    await tester.pumpAndSettle();
    expect(voice.stops, greaterThan(before));
    expect(find.text('Read aloud'), findsOneWidget);
  });

  testWidgets('the button comes back when the voice finishes', (tester) async {
    await pump(tester, controller(card()));
    await tester.tap(find.text('Read aloud'));
    await tester.pumpAndSettle();
    voice.speaking!.complete();
    await tester.pumpAndSettle();
    expect(find.text('Read aloud'), findsOneWidget);
  });

  testWidgets('no voice for the language, no read-aloud button', (
    tester,
  ) async {
    voice.languages = {'en'};
    await pump(tester, controller(card()));
    expect(find.text('Read aloud'), findsOneWidget);
    await tester.tap(find.text('हिन्दी'));
    await tester.pumpAndSettle();
    expect(find.text('Read aloud'), findsNothing);
  });

  testWidgets('switching language stops the voice', (tester) async {
    await pump(tester, controller(card()));
    await tester.tap(find.text('Read aloud'));
    await tester.pumpAndSettle();
    final before = voice.stops;
    await tester.tap(find.text('हिन्दी'));
    await tester.pumpAndSettle();
    expect(voice.stops, greaterThan(before));
  });

  testWidgets('another screen on top stops the voice', (tester) async {
    await pump(tester, controller(card()));
    await tester.tap(find.text('Read aloud'));
    await tester.pumpAndSettle();
    final before = voice.stops;
    await tester.tap(find.byKey(const Key('emergency-button')));
    await tester.pumpAndSettle();
    expect(voice.stops, greaterThan(before));
  });

  testWidgets('leaving the screen stops the voice', (tester) async {
    await pump(tester, controller(card()));
    await tester.tap(find.text('Read aloud'));
    await tester.pumpAndSettle();
    final before = voice.stops;
    await tester.tap(find.byTooltip('Home'));
    await tester.pumpAndSettle();
    expect(find.byType(DeskCardScreen), findsNothing);
    expect(voice.stops, greaterThan(before));
  });

  testWidgets('the text is as large as fits, in English and Hindi', (
    tester,
  ) async {
    usePhone(tester);
    await pump(tester, controller(card()));
    final short = titleSize(tester);
    expect(short, greaterThan(34));
    expect(textScroll(tester).maxScrollExtent, 0);

    await tester.tap(find.text('हिन्दी'));
    await tester.pumpAndSettle();
    expect(titleSize(tester), greaterThan(34));
    expect(textScroll(tester).maxScrollExtent, 0);

    await pump(
      tester,
      controller(card(lines: List.filled(4, 'A longer made-up line. ' * 2))),
    );
    expect(titleSize(tester), lessThan(short));
    expect(textScroll(tester).maxScrollExtent, 0);
  });

  testWidgets('a card too long to fit scrolls instead of overflowing', (
    tester,
  ) async {
    usePhone(tester, textScale: 2);
    await pump(
      tester,
      controller(card(lines: List.filled(12, 'A longer made-up line. ' * 4))),
    );
    expect(textScroll(tester).maxScrollExtent, greaterThan(0));
    expect(tester.takeException(), isNull);
    await tester.tap(find.text('हिन्दी'));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
  });

  testWidgets('an address with no saved card says so', (tester) async {
    await pump(tester, controller(), '/desk-card/nothing');
    expect(find.text('This desk card is not saved here.'), findsOneWidget);
  });

  testWidgets('Emergency links to the saved desk card', (tester) async {
    usePhone(tester);
    await pump(tester, controller(card()), '/emergency');
    await tester.tap(find.text('Desk card: Please let us go'));
    await tester.pumpAndSettle();
    expect(find.byType(DeskCardScreen), findsOneWidget);
    expect(find.byType(EmergencyScreen), findsNothing);
  });

  testWidgets('Emergency has no card link when none is saved', (tester) async {
    await pump(tester, controller(), '/emergency');
    expect(find.textContaining('Desk card:'), findsNothing);
    expect(find.text('112'), findsOneWidget);
  });
}
