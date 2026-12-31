import 'dart:async';
import 'dart:io';

import 'package:arogyaone/data/agent_api.dart';
import 'package:arogyaone/data/case_controller.dart';
import 'package:arogyaone/data/case_store.dart';
import 'package:arogyaone/data/events.dart';
import 'package:arogyaone/data/fake_agent_api.dart';
import 'package:arogyaone/data/models.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'samples.dart';

/// Each turn is a stream the test feeds by hand.
class ScriptedApi implements AgentApi {
  final requests = <AgentRequest>[];
  final turns = <StreamController<AgentEvent>>[];

  @override
  Stream<AgentEvent> send(AgentRequest request) {
    requests.add(request);
    final turn = StreamController<AgentEvent>();
    turns.add(turn);
    return turn.stream;
  }

  Future<void> add(Map<String, dynamic> line) async {
    turns.last.add(AgentEvent.fromJson(line, language: 'en')!);
    await settle();
  }

  Future<void> fail(AgentFailureKind kind) async {
    turns.last.addError(AgentFailure(kind));
    await settle();
  }

  Future<void> done([String reason = 'complete']) async {
    await add({'type': 'done', 'reason': reason});
    unawaited(turns.last.close());
    await settle();
  }
}

/// Stuck before its first line, like a server that answers and says nothing.
class SilentApi implements AgentApi {
  @override
  Stream<AgentEvent> send(AgentRequest request) async* {
    await Completer<void>().future;
  }
}

Future<void> settle() => Future<void>.delayed(Duration.zero);

Map<String, dynamic> claimLine(String id) => {
  'type': 'claim',
  'claim': claim(id),
};

Map<String, dynamic> actionLine(String id) => {
  'type': 'action',
  'action': action(id, 'call', {'phone': '112'}),
};

Map<String, dynamic> questionLine(String id, String? field) => {
  'type': 'question',
  'id': id,
  'field': field,
  'text': text('A made-up question?'),
  'options': <dynamic>[],
};

const messageLine = {
  'type': 'message',
  'text': {'en': 'A sample reply', 'hi': null},
};

const typed = 'They will not let my relative leave';

Matcher failed(AgentFailureKind kind) =>
    isA<AgentFailure>().having((f) => f.kind, 'kind', kind);

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late Directory dir;
  late CaseStore store;
  late ScriptedApi api;
  late CaseController cases;

  setUp(() async {
    FlutterSecureStorage.setMockInitialValues({});
    dir = await Directory.systemTemp.createTemp('case_controller_test');
    store = await CaseStore.open(path: dir.path);
    api = ScriptedApi();
    cases = CaseController(api, store)..giveConsent();
  });

  tearDown(() async {
    cases.dispose();
    await store.close();
    await dir.delete(recursive: true);
  });

  /// What a restarted app would find.
  Future<CaseFile?> reopened() async {
    await store.close();
    store = await CaseStore.open(path: dir.path);
    return store.current();
  }

  test('each event is saved, so a cut-off keeps what arrived', () async {
    final sent = cases.send(typed);
    expect(cases.busy, isTrue);

    await api.add({'type': 'status', 'stage': 'searching'});
    expect(cases.stage, 'searching');
    expect(store.current()!.messages.single.text, typed);
    await api.add(claimLine('c1'));
    expect(store.current()!.claims.single.id, 'c1');
    await api.add(messageLine);
    expect(store.current()!.messages.map((m) => m.role), ['user', 'assistant']);

    await api.fail(AgentFailureKind.cutOff);
    expect(await sent, isTrue);
    expect(cases.failure, failed(AgentFailureKind.cutOff));
    expect(cases.busy, isFalse);
    expect(cases.stage, isNull);
    // The answer never finished, so it can be asked again.
    expect(cases.unsent, typed);

    final saved = await reopened();
    expect(saved!.claims.single.id, 'c1');
    expect(saved.messages, hasLength(2));
  });

  test('a follow-up sends facts, claims and the last 20 messages', () async {
    unawaited(cases.send('First message'));
    await api.add({
      'type': 'facts',
      'patch': {'state_code': 'MH'},
    });
    await api.add(claimLine('c1'));
    for (var i = 0; i < 25; i++) {
      await api.add(messageLine);
    }
    await api.done();

    cases.language = 'hi';
    unawaited(cases.send('  And now?  '));
    final body = api.requests.last.toJson();
    expect(body['message'], 'And now?');
    expect(body['language'], 'hi');
    expect(body['consent'], isTrue);
    expect(body['case']['facts']['state_code'], 'MH');
    expect(body['case']['claims'].single['id'], 'c1');
    expect(body['history'], hasLength(20));
    expect(body['history'].map((m) => m['text']), isNot(contains('And now?')));
  });

  test('consent is remembered, and is false until given', () async {
    await cases.clear();
    expect(cases.consent, isFalse);
    unawaited(cases.send(typed));
    expect(api.requests.single.consent, isFalse);
    cases.cancel();

    cases.giveConsent();
    await reopened();
    expect(CaseController(api, store).consent, isTrue);
  });

  test('answer sends the facts and no repeated question', () async {
    unawaited(cases.send(typed));
    await api.add(questionLine('q1', 'state_code'));
    await api.add(questionLine('q2', 'insurance'));
    await api.done('needs_answer');
    expect(cases.questions.map((q) => q.id), ['q1', 'q2']);
    expect(cases.doneReason, 'needs_answer');

    unawaited(cases.answer({'state_code': 'MH', 'insurance': 'unknown'}));
    final request = api.requests.last;
    expect(request.message, isNull);
    expect(request.facts.stateCode, 'MH');
    expect(store.current()!.facts.insurance, 'unknown');

    await api.add(questionLine('q1', 'state_code'));
    await api.add(questionLine('q3', 'city'));
    await api.add(questionLine('q3', 'city'));
    await api.add(questionLine('q4', null));
    await api.done('needs_answer');
    expect(cases.questions.map((q) => q.id), ['q3', 'q4']);
  });

  test('a typed answer goes as the message with the facts', () async {
    unawaited(cases.answer({'city': 'Pune'}, message: 'Room 4'));
    expect(api.requests.single.message, 'Room 4');
    expect(api.requests.single.facts.city, 'Pune');
  });

  test('a second send during a turn is refused', () async {
    unawaited(cases.send(typed));
    expect(await cases.send('Again'), isFalse);
    expect(await cases.answer({'city': 'Pune'}), isFalse);
    expect(api.requests, hasLength(1));
    expect(cases.file.facts.city, isNull);
    expect(cases.unsent, typed);
  });

  test('the typed text is kept until it is answered', () async {
    final sent = cases.send(typed);
    await api.add({'type': 'error', 'code': 'model_unavailable'});
    await api.done('error');
    await sent;
    expect(cases.unsent, typed);

    // A turn without a message does not answer it.
    unawaited(cases.answer({'city': 'Pune'}));
    await api.done();
    expect(cases.unsent, typed);

    unawaited(cases.send(typed));
    await api.add(messageLine);
    expect(cases.unsent, typed);
    await api.done();
    expect(cases.unsent, isNull);
  });

  test('an empty message is not sent', () async {
    expect(await cases.send('   '), isFalse);
    expect(api.requests, isEmpty);
  });

  test('offline keeps the typed text, the form and the saved case', () async {
    unawaited(cases.send(typed));
    await api.add(claimLine('c1'));
    await api.add(questionLine('q1', 'city'));
    await api.done('needs_answer');
    final before = store.current()!.toJson();

    final sent = cases.send('Please help');
    await api.fail(AgentFailureKind.offline);
    await sent;

    expect(cases.failure, failed(AgentFailureKind.offline));
    expect(cases.unsent, 'Please help');
    expect(cases.questions.single.id, 'q1');
    expect(cases.file.toJson(), before);
    expect(store.current()!.toJson(), before);

    unawaited(cases.send(cases.unsent!));
    expect(cases.failure, isNull);
    cases.cancel();
    expect((await reopened())!.toJson(), before);
  });

  test('unconfirmed topics and errors belong to their turn', () async {
    unawaited(cases.send(typed));
    await api.add({
      'type': 'unconfirmed',
      'topic': text('A made-up topic'),
      'helpline_ids': ['emergency'],
    });
    await api.add({'type': 'error', 'code': 'model_unavailable'});
    await api.done('error');
    expect(cases.unconfirmed.single.helplineIds, ['emergency']);
    expect(cases.failure, failed(AgentFailureKind.server));
    expect(cases.doneReason, 'error');

    unawaited(cases.send('Again'));
    await api.done('step_limit');
    expect(cases.unconfirmed, isEmpty);
    expect(cases.failure, isNull);
    expect(cases.doneReason, 'step_limit');
  });

  test('new buttons replace the old ones', () async {
    List<String> buttons() => [for (final a in cases.file.actions) a.id];

    unawaited(cases.send(typed));
    await api.add(actionLine('a1'));
    await api.add(actionLine('a2'));
    await api.done();
    expect(buttons(), ['a1', 'a2']);

    // A turn that offers none leaves them.
    unawaited(cases.send('Thank you'));
    await api.add(messageLine);
    await api.done();
    expect(buttons(), ['a1', 'a2']);

    unawaited(cases.send('What next?'));
    await api.add(actionLine('a3'));
    await api.add(actionLine('a4'));
    await api.done();
    expect(buttons(), ['a3', 'a4']);
  });

  test('approve adds an approval event', () async {
    cases.approve(AgentAction.fromJson(action('a1', 'call', {'phone': '112'})));
    final event = (await reopened())!.timeline.single;
    expect(event.type, 'approval');
    expect(event.text, 'Do it');
    expect(event.id, isNotEmpty);
  });

  test('what is added during a turn survives the rest of it', () async {
    unawaited(cases.send(typed));
    await api.add(claimLine('c1'));
    cases.addEvent(
      TimelineEvent(id: 'e1', at: DateTime.utc(2026, 12, 31), type: 'note'),
    );
    await api.add(claimLine('c2'));
    await api.done();
    expect(store.current()!.timeline.single.id, 'e1');
    expect(store.current()!.claims, hasLength(2));
  });

  test('a silent stream is given up after the idle time', () async {
    cases.dispose();
    const idle = Duration(milliseconds: 300);
    cases = CaseController(api, store, idleTimeout: idle);

    final sent = cases.send(typed);
    for (final id in ['c1', 'c2', 'c3']) {
      await Future<void>.delayed(idle ~/ 2);
      await api.add(claimLine(id));
    }
    expect(cases.busy, isTrue, reason: 'each event restarts the wait');

    await sent;
    expect(cases.failure, failed(AgentFailureKind.cutOff));
    expect(cases.busy, isFalse);
    expect(cases.file.claims, hasLength(3));
    expect(api.turns.single.hasListener, isFalse);
  });

  test('cancel stops a turn that has said nothing', () async {
    cases.dispose();
    cases = CaseController(SilentApi(), store);

    final sent = cases.send(typed);
    cases.cancel();
    await sent;
    expect(cases.busy, isFalse);
    expect(cases.failure, isNull);
    expect(cases.unsent, typed);
    unawaited(cases.send(typed));
    expect(cases.busy, isTrue, reason: 'a new turn can start');
  });

  test('a new case starts empty and leaves the old one saved', () async {
    unawaited(cases.send(typed));
    await api.add(claimLine('c1'));
    await api.add(questionLine('q1', 'city'));
    final old = cases.file.caseId;

    cases.newCase();
    expect(api.turns.single.hasListener, isFalse);
    expect(cases.busy, isFalse);
    expect(cases.file.caseId, isNot(old));
    expect(cases.file.claims, isEmpty);
    expect(cases.questions, isEmpty);
    expect(store.list().single.caseId, old);

    cases.addEvent(
      TimelineEvent(id: 'e1', at: DateTime.utc(2026, 12, 31), type: 'note'),
    );
    expect((await reopened())!.caseId, cases.file.caseId);
    expect(store.list(), hasLength(2));
  });

  test('the saved case is there at the next start', () async {
    unawaited(cases.send(typed));
    await api.add(claimLine('c1'));
    final id = cases.file.caseId;
    await reopened();
    expect(CaseController(api, store).file.caseId, id);
  });

  test('clear removes everything', () async {
    unawaited(cases.send(typed));
    await api.add(claimLine('c1'));
    expect(await cases.clear(), isTrue);
    expect(cases.busy, isFalse);
    expect(cases.file.claims, isEmpty);
    expect(store.list(), isEmpty);
  });

  test('a device that cannot keep anything says so', () async {
    expect(cases.storeProblem, isNull);
    final broken = await CaseStore.open(path: dir.path, keys: BrokenKeys());
    final other = CaseController(api, broken);
    expect(other.storeProblem, StoreProblem.unavailable);
    expect(await other.clear(), isFalse);
    other.dispose();
    await broken.close();
  });

  test('a failed save and a failed photo do not break the app', () async {
    await store.close();
    cases.addEvent(
      TimelineEvent(id: 'e1', at: DateTime.utc(2026, 12, 31), type: 'note'),
    );
    await settle();
    expect(cases.storeProblem, StoreProblem.unavailable);
    expect(cases.file.timeline.single.id, 'e1');
    expect(await cases.photo('missing'), isNull);
  });

  test('the lead story reaches a quoted right with the fake', () async {
    cases.dispose();
    cases = CaseController(FakeAgentApi(delay: Duration.zero), store);

    await cases.send(typed);
    expect(cases.questions, hasLength(5));
    await cases.answer({
      'state_code': 'MH',
      'hospital_name': 'Sample Hospital',
      'hospital_type': 'private',
      'fit_to_leave': 'yes',
      'insurance': 'unknown',
    });
    expect(cases.questions, isEmpty);
    expect(cases.file.claims, isNotEmpty);
    expect(cases.doneReason, 'complete');
    expect(cases.failure, isNull);
  });

  testWidgets('CaseScope rebuilds what reads the case', (tester) async {
    await tester.pumpWidget(
      CaseScope(
        controller: cases,
        child: Builder(
          builder: (context) => Text(
            CaseScope.of(context).file.caseId,
            textDirection: TextDirection.ltr,
          ),
        ),
      ),
    );
    final old = cases.file.caseId;
    cases.newCase();
    await tester.pump();
    expect(find.text(old), findsNothing);
    expect(find.text(cases.file.caseId), findsOneWidget);
  });
}

/// Every call fails, like a browser page that is not a secure context.
class BrokenKeys extends Fake implements FlutterSecureStorage {}
