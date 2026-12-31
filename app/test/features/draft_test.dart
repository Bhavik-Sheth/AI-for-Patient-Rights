import 'package:arogyaone/app.dart';
import 'package:arogyaone/data/agent_api.dart';
import 'package:arogyaone/data/case_controller.dart';
import 'package:arogyaone/data/case_store.dart';
import 'package:arogyaone/data/events.dart';
import 'package:arogyaone/platform/text_export.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:plugin_platform_interface/plugin_platform_interface.dart';
import 'package:share_plus_platform_interface/share_plus_platform_interface.dart';
import 'package:url_launcher_platform_interface/url_launcher_platform_interface.dart';

import '../data/samples.dart';
import '../shell_test.dart' show FakeLauncher, usePhone;

/// Each turn plays [lines], then `done`.
class TurnApi implements AgentApi {
  List<Map<String, dynamic>> lines = const [];

  @override
  Stream<AgentEvent> send(AgentRequest request) => Stream.fromIterable([
    for (final line in [
      ...lines,
      {'type': 'done', 'reason': 'complete'},
    ])
      AgentEvent.fromJson(line, language: 'en')!,
  ]);
}

class FakeExport extends TextExport {
  bool canShare = true;
  final shared = <String>[];
  final downloads = <String, String>{};

  @override
  Future<bool> share(String text, {required String subject}) async {
    if (canShare) shared.add(text);
    return canShare;
  }

  @override
  Future<void> download(String name, String text) async =>
      downloads[name] = text;
}

class BrokenShare extends SharePlatform with MockPlatformInterfaceMixin {
  ShareParams? params;

  @override
  Future<ShareResult> share(ShareParams params) {
    this.params = params;
    throw Exception('no share sheet');
  }
}

Map<String, dynamic> draftLine([
  String body = 'My relative [blank] is held.',
  List<String> claimIds = const ['c1'],
]) => {
  'type': 'draft',
  'draft': {...draft('f1', claimIds), 'body': body},
};

Map<String, dynamic> rung(
  int order,
  String who, {
  String? phone,
  String? checkedOn,
  String? url,
}) => {
  'id': 'r$order',
  'order': order,
  'who': text(who),
  'how': text('Write to $who'),
  'move_up_when': text('No answer from $who'),
  'phone': phone,
  'url': url,
  'checked_on': checkedOn,
};

final body = find.byKey(const Key('draft-body'));
final share = find.byKey(const Key('draft-share'));
final copy = find.byKey(const Key('draft-copy'));
final download = find.byKey(const Key('draft-download'));
const newVersion = 'A new version of this draft arrived. Yours is shown.';
const withdrawn =
    'A rule your text relied on was withdrawn. Your text may still quote it.';
const removeC1 = {
  'type': 'claims_removed',
  'ids': ['c1'],
};

void main() {
  late CaseStore store;
  late TurnApi api;
  late CaseController cases;
  late FakeExport export;
  late FakeLauncher launcher;
  String? copied;

  setUp(() {
    api = TurnApi();
    textExport = export = FakeExport();
    UrlLauncherPlatform.instance = launcher = FakeLauncher();
    copied = null;
  });

  tearDown(() => textExport = const TextExport());

  Future<void> start(WidgetTester tester) async {
    usePhone(tester);
    // No plugins in tests, so this is a store in memory.
    store = (await tester.runAsync(CaseStore.open))!;
    addTearDown(store.close);
    cases = CaseController(api, store);
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      SystemChannels.platform,
      (call) async {
        if (call.method == 'Clipboard.setData') {
          copied = (call.arguments as Map)['text'] as String;
        }
        return null;
      },
    );
  }

  Future<void> turn(
    WidgetTester tester,
    List<Map<String, dynamic>> lines,
  ) async {
    api.lines = lines;
    // A stream only finishes outside the test's fake clock.
    await tester.runAsync(() => cases.send('A made-up problem'));
    await tester.pumpAndSettle();
  }

  Future<void> show(WidgetTester tester, String location) async {
    await tester.pumpWidget(
      CaseScope(
        controller: cases,
        child: ArogyaApp(key: UniqueKey(), initialLocation: location),
      ),
    );
    await tester.pumpAndSettle();
  }

  Future<void> tap(WidgetTester tester, Finder finder) async {
    await tester.ensureVisible(finder);
    await tester.pumpAndSettle();
    await tester.tap(finder);
    await tester.pumpAndSettle();
  }

  String bodyText(WidgetTester tester) =>
      tester.widget<TextField>(body).controller!.text;

  List<String> approvals() => [
    for (final event in cases.file.timeline)
      if (event.type == 'approval') event.text,
  ];

  /// Opens a draft with nothing left blank.
  Future<void> openDraft(
    WidgetTester tester, [
    String text = 'My relative is held.',
  ]) async {
    await start(tester);
    await turn(tester, [draftLine(text)]);
    await show(tester, '/draft/f1');
  }

  testWidgets('a draft that is not in the case says so', (tester) async {
    await start(tester);
    await show(tester, '/draft/nothing');
    expect(find.text('This draft is not in your case.'), findsOneWidget);
    expect(share, findsNothing);
  });

  testWidgets('shows who it is to, the subject and the text', (tester) async {
    await openDraft(tester);
    expect(find.text('Sample Hospital'), findsOneWidget);
    expect(find.text('Subject'), findsWidgets);
    expect(bodyText(tester), 'My relative is held.');
    expect(
      find.text('Written by AI. Information, not legal advice.'),
      findsOneWidget,
    );
  });

  testWidgets('edits are saved', (tester) async {
    await openDraft(tester);
    await tester.enterText(body, 'My own words.');
    await tester.pumpAndSettle();

    cases = CaseController(api, store);
    await show(tester, '/draft/f1');
    expect(bodyText(tester), 'My own words.');
  });

  testWidgets('a new draft replaces one that was not edited', (tester) async {
    await openDraft(tester);
    await turn(tester, [draftLine('A newer text.')]);
    expect(bodyText(tester), 'A newer text.');
    expect(find.text(newVersion), findsNothing);
  });

  testWidgets('a new draft does not replace edits without asking', (
    tester,
  ) async {
    await openDraft(tester);
    await tester.enterText(body, 'My own words.');
    await turn(tester, [draftLine('A newer text.')]);
    expect(bodyText(tester), 'My own words.');
    expect(find.text(newVersion), findsOneWidget);
    expect(find.text(withdrawn), findsNothing);

    // Still asked after more typing and after coming back.
    await tester.enterText(body, 'My own words, again.');
    await show(tester, '/draft/f1');
    expect(bodyText(tester), 'My own words, again.');
    expect(find.text(newVersion), findsOneWidget);

    await tap(tester, find.text('Use the new one'));
    expect(bodyText(tester), 'A newer text.');
    expect(find.text(newVersion), findsNothing);
  });

  testWidgets('"Keep mine" stops asking until the next new draft', (
    tester,
  ) async {
    await openDraft(tester);
    await tester.enterText(body, 'My own words.');
    await turn(tester, [draftLine('A newer text.')]);
    await tap(tester, find.text('Keep mine'));
    expect(bodyText(tester), 'My own words.');
    expect(find.text(newVersion), findsNothing);

    await turn(tester, [draftLine('A newer text.')]);
    expect(find.text(newVersion), findsNothing);
    await turn(tester, [draftLine('A third text.')]);
    expect(find.text(newVersion), findsOneWidget);
  });

  testWidgets('a withdrawn rule keeps the edit and says so on return', (
    tester,
  ) async {
    await openDraft(tester);
    await tester.enterText(body, 'My words and the quoted rule.');
    await turn(tester, [removeC1]);
    expect(find.text('This draft is not in your case.'), findsOneWidget);

    await turn(tester, [draftLine('A text without that rule.', [])]);
    expect(bodyText(tester), 'My words and the quoted rule.');
    expect(find.text(newVersion), findsOneWidget);
    expect(find.text(withdrawn), findsOneWidget);

    await tap(tester, find.text('Use the new one'));
    expect(bodyText(tester), 'A text without that rule.');
    expect(find.text(withdrawn), findsNothing);
  });

  testWidgets('the warning stays until answered, even for the same text', (
    tester,
  ) async {
    await openDraft(tester);
    await tester.enterText(body, 'My words and the quoted rule.');
    await turn(tester, [removeC1]);
    await turn(tester, [draftLine('My relative is held.', [])]);
    await tester.enterText(body, 'My words, the rule and more.');

    cases = CaseController(api, store);
    await show(tester, '/draft/f1');
    expect(bodyText(tester), 'My words, the rule and more.');
    expect(find.text(withdrawn), findsOneWidget);

    await tap(tester, find.text('Keep mine'));
    expect(bodyText(tester), 'My words, the rule and more.');
    expect(find.text(newVersion), findsNothing);
    expect(find.text(withdrawn), findsNothing);
  });

  testWidgets('a rule withdrawn from an older version is said too', (
    tester,
  ) async {
    await openDraft(tester);
    await tester.enterText(body, 'My words and the quoted rule.');
    await turn(tester, [
      draftLine('A newer text.', ['c2']),
    ]);
    expect(find.text(withdrawn), findsNothing);

    await turn(tester, [removeC1]);
    expect(bodyText(tester), 'My words and the quoted rule.');
    expect(find.text(withdrawn), findsOneWidget);
  });

  testWidgets('[blank] parts are highlighted and counted', (tester) async {
    await openDraft(tester, 'On [blank] my relative [blank] was held.');
    final field = find.descendant(
      of: body,
      matching: find.byType(EditableText),
    );
    final span = tester
        .widget<EditableText>(field)
        .controller
        .buildTextSpan(
          context: tester.element(field),
          style: const TextStyle(),
          withComposing: false,
        );
    final highlighted = <String>[];
    span.visitChildren((child) {
      if (child case TextSpan(
        :final text?,
        style: TextStyle(backgroundColor: _?),
      )) {
        highlighted.add(text);
      }
      return true;
    });
    expect(highlighted, ['[blank]', '[blank]']);
    expect(span.toPlainText(), 'On [blank] my relative [blank] was held.');
    expect(find.text('2 parts marked [blank] are not filled in.'), findsOne);

    await tester.enterText(body, 'All filled in.');
    await tester.pumpAndSettle();
    expect(find.textContaining('not filled in'), findsNothing);
  });

  for (final (name, button) in [
    ('Share', share),
    ('Copy', copy),
    ('Download', download),
  ]) {
    testWidgets('$name warns about blanks before anything leaves', (
      tester,
    ) async {
      await openDraft(tester, 'My relative [blank] is held.');
      await tap(tester, button);
      expect(find.text('Send it with blanks?'), findsOneWidget);
      await tap(tester, find.text('Go back'));
      expect(export.shared, isEmpty);
      expect(export.downloads, isEmpty);
      expect(copied, isNull);
      expect(approvals(), isEmpty);

      await tap(tester, button);
      await tap(tester, find.text('Send anyway'));
      expect(approvals(), hasLength(1));
    });
  }

  const outgoing =
      'To: Sample Hospital\nSubject: Subject\n\nMy relative is held.';

  testWidgets('Share sends the text as shown and is on the timeline', (
    tester,
  ) async {
    await openDraft(tester);
    await tap(tester, share);
    expect(export.shared, [outgoing]);
    expect(approvals(), ['Share the complaint']);
    expect(copied, isNull);
  });

  testWidgets('Share copies instead where there is no sharing', (tester) async {
    await openDraft(tester);
    export.canShare = false;
    await tap(tester, share);
    expect(copied, outgoing);
    expect(
      find.text('Sharing is not available here, so the text was copied.'),
      findsOneWidget,
    );
    expect(approvals(), ['Share the complaint']);
  });

  testWidgets('Copy copies and is on the timeline', (tester) async {
    await openDraft(tester);
    await tap(tester, copy);
    expect(copied, outgoing);
    expect(find.text('Copied'), findsOneWidget);
    expect(approvals(), ['Copy the complaint']);
  });

  testWidgets('Download saves a .txt file and is on the timeline', (
    tester,
  ) async {
    await openDraft(tester);
    await tap(tester, download);
    expect(export.downloads, {'complaint.txt': outgoing});
    expect(approvals(), ['Download the complaint']);
  });

  testWidgets('a filled draft does not overflow with large text', (
    tester,
  ) async {
    await openDraft(tester, 'My relative [blank] is held.');
    await tester.enterText(body, 'My own words about [blank].');
    await turn(tester, [draftLine('A newer text.')]);
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    await tester.pumpAndSettle();
    await tester.ensureVisible(download);
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
  });

  test('a browser that cannot share is reported, not sent by email', () async {
    final platform = SharePlatform.instance = BrokenShare();
    expect(await const TextExport().share('Text', subject: 'Subject'), isFalse);
    expect(platform.params!.mailToFallbackEnabled, isFalse);
  });

  testWidgets('each rung shows who, how and when to move up, in order', (
    tester,
  ) async {
    await start(tester);
    await turn(tester, [
      {
        'type': 'ladder',
        'rungs': [rung(2, 'Second office'), rung(1, 'First office')],
      },
    ]);
    await show(tester, '/ladder');
    expect(find.text('1. First office'), findsOneWidget);
    expect(find.text('Write to First office'), findsOneWidget);
    expect(find.text('No answer from First office'), findsOneWidget);
    expect(
      tester.getTopLeft(find.text('1. First office')).dy,
      lessThan(tester.getTopLeft(find.text('2. Second office')).dy),
    );
    expect(find.text('No verified number on file.'), findsNWidgets(2));
  });

  testWidgets('a checked number can be called, after a tap', (tester) async {
    await start(tester);
    await turn(tester, [
      {
        'type': 'ladder',
        'rungs': [
          rung(1, 'Checked office', phone: '000 111', checkedOn: '2026-12-31'),
          rung(2, 'Unchecked office', phone: '000 222'),
        ],
      },
    ]);
    await show(tester, '/ladder');
    expect(launcher.launched, isEmpty);
    expect(find.text('Number checked Dec 31, 2026'), findsOneWidget);
    expect(find.textContaining('000 222'), findsNothing);
    expect(find.text('No verified number on file.'), findsOneWidget);

    await tap(tester, find.text('Call 000 111'));
    expect(launcher.launched, ['tel:000111']);
    expect(approvals(), ['Call 000 111']);
  });

  testWidgets('a link is offered only once it was checked', (tester) async {
    await start(tester);
    await turn(tester, [
      {
        'type': 'ladder',
        'rungs': [
          rung(
            1,
            'Checked office',
            url: 'https://example.org/checked',
            checkedOn: '2026-12-31',
          ),
          rung(2, 'Unchecked office', url: 'https://example.com/unchecked'),
        ],
      },
    ]);
    await show(tester, '/ladder');
    expect(find.text('Open example.com'), findsNothing);
    await tap(tester, find.text('Open example.org'));
    expect(launcher.launched, ['https://example.org/checked']);
    expect(approvals(), ['Open example.org']);
  });

  testWidgets('an empty ladder says so', (tester) async {
    await start(tester);
    await show(tester, '/ladder');
    expect(find.textContaining('No complaint steps yet'), findsOneWidget);
  });

  testWidgets('a filled ladder does not overflow with large text', (
    tester,
  ) async {
    await start(tester);
    await turn(tester, [
      {
        'type': 'ladder',
        'rungs': [
          rung(1, 'A very long office name ' * 4, phone: '1800 000 0000'),
          rung(2, 'Office', phone: '1800 000 0000', checkedOn: '2026-12-31'),
        ],
      },
    ]);
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    await show(tester, '/ladder');
    await tester.drag(find.byType(Scrollable).first, const Offset(0, -2000));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
  });
}
