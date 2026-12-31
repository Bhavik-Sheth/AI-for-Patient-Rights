import 'package:arogyaone/data/agent_api.dart';
import 'package:arogyaone/data/apply_event.dart';
import 'package:arogyaone/data/events.dart';
import 'package:arogyaone/data/fake_agent_api.dart';
import 'package:arogyaone/data/models.dart';
import 'package:flutter_test/flutter_test.dart';

const filled = {
  'situation': 'discharge_held',
  'state_code': 'MH',
  'hospital_name': 'Sample Hospital',
  'hospital_type': 'private',
  'fit_to_leave': 'yes',
  'insurance': 'unknown',
};

final empty = CaseFile(caseId: 'x', createdAt: DateTime.utc(2026, 12, 31));

Future<List<AgentEvent>> send({
  Map<String, dynamic> facts = const {},
  String? script,
}) => FakeAgentApi(delay: Duration.zero, script: script)
    .send(
      AgentRequest(
        language: 'en',
        consent: true,
        message: 'Help',
        facts: Facts(facts),
      ),
    )
    .toList();

List<String?> asked(List<AgentEvent> events) => [
  for (final event in events.whereType<QuestionEvent>()) event.question.field,
];

String reason(List<AgentEvent> events) => (events.last as DoneEvent).reason;

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('asked in Hindi, the draft and the steps are in Hindi', () async {
    final events = await FakeAgentApi(delay: Duration.zero)
        .send(
          const AgentRequest(
            language: 'hi',
            consent: true,
            message: 'मदद',
            facts: Facts(filled),
          ),
        )
        .toList();
    final hindi = RegExp(r'[ऀ-ॿ]');
    final draft = events.whereType<DraftEvent>().single.draft;
    for (final part in [draft.to, draft.subject, draft.body]) {
      expect(part, contains(hindi));
    }
    for (final step in events.whereType<StepEvent>()) {
      expect(step.step.summary, contains(hindi));
    }
    // The rule is quoted in the words of the source.
    final claim = events.whereType<ClaimEvent>().first.claim;
    expect(claim.quote, isNot(contains(hindi)));
    expect(draft.body, contains(claim.quote));
  });

  test('the first message gets questions', () async {
    final events = await send();
    expect(asked(events), [
      'state_code',
      'hospital_name',
      'hospital_type',
      'fit_to_leave',
      'insurance',
    ]);
    expect(reason(events), 'needs_answer');
    expect(events.whereType<ClaimEvent>(), isEmpty);
  });

  test('an answered question is not asked again', () async {
    final events = await send(facts: {'state_code': 'MH'});
    expect(asked(events), isNot(contains('state_code')));
    expect(asked(events), hasLength(4));
  });

  test('filled facts get the sample answer', () async {
    final events = await send(facts: filled);
    final file = events.fold(empty, applyEvent);
    expect(reason(events), 'complete');
    expect(file.claims.map((c) => c.kind), containsAll(['right', 'deadline']));
    expect(file.plan.map((p) => p.when), ['now', 'today', 'this_week']);
    expect(file.deskCards, hasLength(1));
    expect(file.ladder, isNotEmpty);
    expect(file.drafts.single.body, contains('[blank]'));
    expect(file.actions.map((a) => a.type), ['start_timer', 'share_draft']);
    expect(file.messages, hasLength(1));
  });

  test('sample quotes cannot pass for real ones, and cites resolve', () async {
    final file = (await send(facts: filled)).fold(empty, applyEvent);
    final ids = file.claims.map((c) => c.id).toSet();
    for (final (quote, source) in [
      for (final claim in file.claims) (claim.quote, claim.source),
      for (final card in file.deskCards) (card.quote, card.source),
    ]) {
      expect(quote, startsWith('SAMPLE TEXT, not the official wording'));
      expect(Uri.parse(source.url).host, 'example.org');
    }
    for (final cited in [
      for (final step in file.plan) ...step.claimIds,
      for (final card in file.deskCards) ...card.claimIds,
      for (final draft in file.drafts) ...draft.claimIds,
    ]) {
      expect(ids, contains(cited));
    }
  });

  test('another situation is not confirmed', () async {
    final events = await send(facts: {'situation': 'records_refused'});
    final unconfirmed = events.whereType<UnconfirmedEvent>().single;
    expect(unconfirmed.helplineIds, contains('emergency'));
    expect(events.whereType<ClaimEvent>(), isEmpty);
    expect(reason(events), 'complete');
  });

  test('the model-down script ends with an error', () async {
    final events = await send(script: 'model_down');
    expect(events.whereType<ErrorEvent>().single.code, 'model_unavailable');
    expect(reason(events), 'error');
  });

  test('the cut-off script keeps what arrived, then fails', () async {
    final events = <AgentEvent>[];
    await expectLater(
      FakeAgentApi(delay: Duration.zero, script: 'cut_off')
          .send(const AgentRequest(language: 'en', consent: true))
          .forEach(events.add),
      throwsA(
        isA<AgentFailure>().having(
          (f) => f.kind,
          'kind',
          AgentFailureKind.cutOff,
        ),
      ),
    );
    expect(events.whereType<ClaimEvent>(), hasLength(1));
  });

  test('without consent nothing is answered', () async {
    await expectLater(
      FakeAgentApi(delay: Duration.zero)
          .send(const AgentRequest(language: 'en', consent: false))
          .toList(),
      throwsA(
        isA<AgentFailure>().having(
          (f) => f.kind,
          'kind',
          AgentFailureKind.consentRequired,
        ),
      ),
    );
  });
}
