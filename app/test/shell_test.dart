import 'package:arogyaone/app.dart';
import 'package:arogyaone/data/case_controller.dart';
import 'package:arogyaone/data/fake_agent_api.dart';
import 'package:arogyaone/features/emergency/emergency_screen.dart';
import 'package:arogyaone/features/emergency/helplines.dart';
import 'package:arogyaone/features/intake/intake_screen.dart';
import 'package:arogyaone/features/situation/situation_screen.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:plugin_platform_interface/plugin_platform_interface.dart';
import 'package:url_launcher_platform_interface/link.dart';
import 'package:url_launcher_platform_interface/url_launcher_platform_interface.dart';

import 'features/intake_support.dart';

const routes = [
  '/',
  '/case',
  '/help',
  '/insurance',
  '/emergency',
  '/intake',
  '/situation',
  '/desk-card/abc',
  '/draft/abc',
  '/ladder',
  '/account',
];

class FakeLauncher extends UrlLauncherPlatform with MockPlatformInterfaceMixin {
  final launched = <String>[];
  bool result = true;

  @override
  LinkDelegate? get linkDelegate => null;

  @override
  Future<bool> launchUrl(String url, LaunchOptions options) async {
    launched.add(url);
    return result;
  }
}

Future<void> pumpApp(WidgetTester tester, [String location = '/']) async {
  await tester.pumpWidget(
    CaseScope(
      controller: CaseController(FakeAgentApi(), MemoryStore()),
      child: ArogyaApp(key: UniqueKey(), initialLocation: location),
    ),
  );
  await tester.pumpAndSettle();
}

void usePhone(WidgetTester tester, {double textScale = 1}) {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1;
  tester.platformDispatcher.textScaleFactorTestValue = textScale;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
}

Future<void> scrollTo(WidgetTester tester, Finder finder) async {
  await tester.scrollUntilVisible(
    finder,
    200,
    scrollable: find.byType(Scrollable).first,
  );
  await tester.pumpAndSettle();
}

final emergencyButton = find.byKey(const Key('emergency-button'));

void main() {
  testWidgets('a long screen title is not cut off', (tester) async {
    usePhone(tester);
    await pumpApp(tester, '/ladder');
    final title = tester.renderObject<RenderParagraph>(
      find.text('Where to complain'),
    );
    expect(title.didExceedMaxLines, isFalse);
  });

  late FakeLauncher launcher;

  setUp(() => UrlLauncherPlatform.instance = launcher = FakeLauncher());

  for (final route in routes) {
    testWidgets('$route: Emergency button opens the screen in one tap', (
      tester,
    ) async {
      usePhone(tester);
      await pumpApp(tester, route);
      expect(emergencyButton, findsOneWidget);
      await tester.tap(emergencyButton);
      await tester.pumpAndSettle();
      expect(find.byType(EmergencyScreen), findsOneWidget);
    });

    testWidgets('$route: says the data is sample data', (tester) async {
      await pumpApp(tester, route);
      expect(find.text('Sample data'), findsOneWidget);
    });

    testWidgets('$route: large text does not overflow', (tester) async {
      usePhone(tester, textScale: 2);
      await pumpApp(tester, route);
      // Drag to the end so every lazy list item gets laid out.
      final list = find.byType(Scrollable);
      if (list.evaluate().isNotEmpty) {
        for (var i = 0; i < 15; i++) {
          await tester.drag(list.first, const Offset(0, -500));
          await tester.pumpAndSettle();
        }
      }
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('a second tap does not stack emergency screens', (tester) async {
    await pumpApp(tester);
    await tester.tap(emergencyButton);
    await tester.pumpAndSettle();
    await tester.tap(emergencyButton);
    await tester.pumpAndSettle();
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.byType(EmergencyScreen), findsNothing);
  });

  test('helpline IDs are the contract IDs, with 112 and 108 first', () {
    expect(helplines.map((h) => h.id), [
      'emergency',
      'ambulance',
      'charity_beds',
      'pmjay',
      'consumer',
      'insurance',
    ]);
    expect(helplines[0].number, '112');
    expect(helplines[1].number, '108');
  });

  test('each helpline has a source and the date it was checked', () {
    for (final helpline in helplines) {
      expect(
        Uri.parse(helpline.sourceUrl).scheme,
        'https',
        reason: helpline.id,
      );
      expect(
        helpline.checkedOn,
        matches(r'^\d{4}-\d{2}-\d{2}$'),
        reason: helpline.id,
      );
    }
  });

  testWidgets('the screen lists 112 then 108, each with source and date', (
    tester,
  ) async {
    usePhone(tester);
    await pumpApp(tester, '/emergency');
    final first = tester.getTopLeft(find.text('112')).dy;
    final second = tester.getTopLeft(find.text('108')).dy;
    expect(first, lessThan(second));
    for (final helpline in helplines) {
      final source = find.text(
        'Source: ${Uri.parse(helpline.sourceUrl).host}, '
        'checked ${helpline.checkedOn}',
      );
      await scrollTo(tester, source);
      expect(source, findsOneWidget);
    }
  });

  testWidgets('tapping a number calls it with tel:', (tester) async {
    usePhone(tester);
    await pumpApp(tester, '/emergency');
    await tester.tap(find.text('112'));
    await scrollTo(tester, find.text('Call 1800 123 2211'));
    await tester.tap(find.text('Call 1800 123 2211'));
    expect(launcher.launched, ['tel:112', 'tel:18001232211']);
  });

  testWidgets('a number can be copied', (tester) async {
    String? copied;
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      SystemChannels.platform,
      (call) async {
        if (call.method == 'Clipboard.setData') {
          copied = (call.arguments as Map)['text'] as String;
        }
        return null;
      },
    );
    await pumpApp(tester, '/emergency');
    await tester.tap(find.text('Copy number').first);
    await tester.pumpAndSettle();
    expect(copied, '112');
    expect(find.text('Copied 112'), findsOneWidget);
  });

  testWidgets('says so when a call cannot be opened', (tester) async {
    launcher.result = false;
    await pumpApp(tester, '/emergency');
    await tester.tap(find.text('Call 112'));
    await tester.pumpAndSettle();
    expect(
      find.text('This device could not open it. Dial the number yourself.'),
      findsOneWidget,
    );
  });

  testWidgets('a helpline without a number opens its website', (tester) async {
    usePhone(tester);
    await pumpApp(tester, '/emergency');
    final insurance = helplines.singleWhere((h) => h.id == 'insurance');
    final button = find.byKey(const Key('open-insurance'));
    await scrollTo(tester, button);
    await tester.tap(button);
    expect(launcher.launched, [insurance.sourceUrl]);
  });

  testWidgets('Home opens intake and the three doors', (tester) async {
    usePhone(tester);
    await pumpApp(tester);
    await tester.tap(find.text('What is happening?'));
    await tester.pumpAndSettle();
    expect(find.byType(IntakeScreen), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('door-rights')));
    await tester.pumpAndSettle();
    expect(find.byType(SituationScreen), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('door-help')));
    await tester.pumpAndSettle();
    expect(find.textContaining('Coming soon'), findsOneWidget);
    await tester.tap(find.text('Home'));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('door-insurance')));
    await tester.pumpAndSettle();
    expect(find.textContaining('Coming soon'), findsOneWidget);
  });

  testWidgets('the bottom tabs switch screens', (tester) async {
    await pumpApp(tester);
    final bar = find.byType(NavigationBar);
    for (final (index, tab) in [
      'Home',
      'Case',
      'Get help',
      'Insurance',
    ].indexed) {
      await tester.tap(find.descendant(of: bar, matching: find.text(tab)));
      await tester.pumpAndSettle();
      expect(tester.widget<NavigationBar>(bar).selectedIndex, index);
    }
  });

  testWidgets('a screen opened by its address can still get home', (
    tester,
  ) async {
    await pumpApp(tester, '/situation');
    await tester.tap(find.byTooltip('Home'));
    await tester.pumpAndSettle();
    expect(find.text('What is happening?'), findsOneWidget);
  });
}
