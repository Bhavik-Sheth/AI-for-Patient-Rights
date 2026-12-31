import 'package:arogyaone/app.dart';
import 'package:arogyaone/data/auth_service.dart';
import 'package:arogyaone/data/case_controller.dart';
import 'package:arogyaone/data/case_store.dart';
import 'package:arogyaone/data/fake_agent_api.dart';
import 'package:arogyaone/features/account/account.dart';
import 'package:arogyaone/features/account/account_screen.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../data/fake_server.dart';
import '../data/sync_service_test.dart' show guestCase;
import 'fake_case_store.dart';

/// Makes the store keep everything in memory, which works in a widget test.
class BrokenKeys extends Fake implements FlutterSecureStorage {}

const notSetUp = 'Sign-in is not set up';

void main() {
  late CaseController cases;
  late Account account;
  late FakeServer server;

  Future<void> pumpApp(
    WidgetTester tester, {
    String location = '/account',
    bool isSetUp = true,
    double textScale = 1,
  }) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = textScale;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);

    final store = await CaseStore.open(path: 'unused', keys: BrokenKeys());
    cases = CaseController(FakeAgentApi(), store);
    server = FakeServer();
    account = Account(
      FakeAuthService(isSetUp: isSetUp),
      cases,
      baseUrl: FakeServer.url,
      client: server.client,
    );
    addTearDown(() async {
      account.dispose();
      cases.dispose();
      await store.close();
    });
    await tester.pumpWidget(
      CaseScope(
        controller: cases,
        child: AccountScope(
          account: account,
          child: ArogyaApp(initialLocation: location),
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  Future<void> signIn(WidgetTester tester) async {
    await tester.tap(find.text('Sign in with Google'));
    await tester.pumpAndSettle();
  }

  testWidgets('without Supabase settings it says sign-in is not set up', (
    tester,
  ) async {
    await pumpApp(tester, isSetUp: false);
    expect(find.textContaining(notSetUp), findsOneWidget);
    expect(find.text('Sign in with Google'), findsNothing);
  });

  testWidgets('with no account at all it says the same', (tester) async {
    await tester.pumpWidget(
      CaseScope(
        controller: CaseController(FakeAgentApi(), FakeCaseStore()),
        child: const ArogyaApp(initialLocation: '/account'),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.textContaining(notSetUp), findsOneWidget);
  });

  testWidgets('sign-in is offered from the Case tab only', (tester) async {
    await pumpApp(tester, location: '/');
    final button = find.byKey(const Key('account-button'));
    for (final tab in ['Home', 'Get help', 'Insurance']) {
      await tester.tap(find.text(tab).last);
      await tester.pumpAndSettle();
      expect(button, findsNothing, reason: tab);
    }
    await tester.tap(find.text('Case').last);
    await tester.pumpAndSettle();
    await tester.tap(button);
    await tester.pumpAndSettle();
    expect(find.byType(AccountScreen), findsOneWidget);
  });

  testWidgets('sign-out asks before removing the local copy', (tester) async {
    await pumpApp(tester);
    cases.put(guestCase(), open: true);
    await signIn(tester);
    expect(find.text('Your case is saved to your account.'), findsOneWidget);

    await tester.tap(find.text('Sign out'));
    await tester.pumpAndSettle();
    expect(find.byType(AlertDialog), findsOneWidget);
    expect(cases.store.list(), hasLength(1));
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(account.signedIn, isTrue);

    await tester.tap(find.text('Sign out'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Keep and sign out'));
    await tester.pumpAndSettle();
    expect(account.signedIn, isFalse);
    expect(cases.store.list(), hasLength(1));
  });

  testWidgets('removing warns about what is not saved yet', (tester) async {
    await pumpApp(tester, textScale: 2);
    cases.put(guestCase(), open: true);
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.text('Sign in with Google'),
      100,
      scrollable: find.byType(Scrollable).first,
    );
    server.offline = true;
    await signIn(tester);

    await tester.scrollUntilVisible(
      find.text('Sign out'),
      100,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(find.text('Sign out'));
    await tester.pumpAndSettle();
    expect(find.textContaining('not saved to your account'), findsOneWidget);
    expect(tester.takeException(), isNull);
    await tester.tap(find.text('Remove and sign out'));
    await tester.pumpAndSettle();
    expect(account.signedIn, isFalse);
    expect(cases.store.list(), isEmpty);
  });

  testWidgets('a conflict is shown, with a badge on the Case tab', (
    tester,
  ) async {
    await pumpApp(tester);
    cases.put(guestCase(note: 'written here'), open: true);
    server.seed(guestCase(note: 'written elsewhere').toJson(), version: 3);
    await signIn(tester);

    expect(find.text('This case was changed in two places'), findsOneWidget);
    await tester.tap(find.byTooltip('Home'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Case').last);
    await tester.pumpAndSettle();
    expect(find.byType(Badge), findsOneWidget);
    await tester.tap(find.byKey(const Key('account-button')));
    await tester.pumpAndSettle();

    await tester.tap(find.text("Keep the account's copy"));
    await tester.pumpAndSettle();
    expect(find.text('This case was changed in two places'), findsNothing);
    expect(cases.file.timeline.single.text, 'written elsewhere');
  });
}
