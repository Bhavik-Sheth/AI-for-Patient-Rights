import 'package:arogyaone/data/apply_event.dart';
import 'package:arogyaone/data/events.dart';
import 'package:arogyaone/data/models.dart';
import 'package:flutter_test/flutter_test.dart';

import 'samples.dart';

final empty = CaseFile(caseId: 'x', createdAt: DateTime.utc(2026, 12, 31));

CaseFile apply(CaseFile file, List<Map<String, dynamic>> events) => events.fold(
  file,
  (file, json) => applyEvent(file, AgentEvent.fromJson(json, language: 'hi')!),
);

void main() {
  test('facts never overwrite a field with null', () {
    final file = apply(empty, [
      {
        'type': 'facts',
        'patch': {'state_code': 'MH', 'hospital_type': 'private'},
      },
      {
        'type': 'facts',
        'patch': {'state_code': null, 'hospital_type': 'unknown'},
      },
    ]);
    expect(file.facts.stateCode, 'MH');
    expect(file.facts.hospitalType, 'unknown');
  });

  test('the same claim ID twice gives one claim, in its old place', () {
    final file = apply(empty, [
      {'type': 'claim', 'claim': claim('c1', 'Old')},
      {'type': 'claim', 'claim': claim('c2')},
      {'type': 'claim', 'claim': claim('c1', 'New')},
    ]);
    expect(file.claims.map((c) => c.id), ['c1', 'c2']);
    expect(file.claims.first.text.en, 'New');
  });

  test('claims_removed also removes cards, drafts and offers citing it', () {
    final file = apply(empty, [
      {'type': 'claim', 'claim': claim('c1')},
      {'type': 'claim', 'claim': claim('c2')},
      {
        'type': 'desk_card',
        'card': card('d1', ['c2', 'c1']),
      },
      {
        'type': 'desk_card',
        'card': card('d2', ['c2']),
      },
      {
        'type': 'draft',
        'draft': draft('f1', ['c1']),
      },
      {
        'type': 'draft',
        'draft': draft('f2', ['c2']),
      },
      {
        'type': 'action',
        'action': action('a1', 'start_timer', {'claim_id': 'c1'}),
      },
      {
        'type': 'action',
        'action': action('a2', 'start_timer', {'claim_id': null}),
      },
      {
        'type': 'action',
        'action': action('a3', 'share_draft', {'draft_id': 'f1'}),
      },
      {
        'type': 'claims_removed',
        'ids': ['c1'],
      },
    ]);
    expect(file.claims.map((c) => c.id), ['c2']);
    expect(file.deskCards.map((c) => c.id), ['d2']);
    expect(file.drafts.map((d) => d.id), ['f2']);
    expect(file.actions.map((a) => a.id), ['a2']);
  });

  test('cards, drafts and offers with the same ID are replaced', () {
    final events = [
      {'type': 'desk_card', 'card': card('d1', [])},
      {'type': 'draft', 'draft': draft('f1', [])},
      {'type': 'action', 'action': action('a1', 'call', {})},
    ];
    final file = apply(empty, [...events, ...events]);
    expect(file.deskCards, hasLength(1));
    expect(file.drafts, hasLength(1));
    expect(file.actions, hasLength(1));
  });

  test('plan and ladder are replaced; messages and steps are appended', () {
    Map<String, dynamic> plan(String id) => {
      'type': 'plan',
      'steps': [
        {'id': id, 'when': 'now', 'text': text('Step')},
      ],
    };
    Map<String, dynamic> ladder(String id) => {
      'type': 'ladder',
      'rungs': [
        {
          'id': id,
          'order': 1,
          'who': text('Who'),
          'how': text('How'),
          'move_up_when': text('When'),
        },
      ],
    };
    const step = {
      'type': 'step',
      'step': {
        'id': 's1',
        'at': '2026-12-31T10:00:00Z',
        'tool': 'check',
        'summary': 'Checked',
        'ok': true,
      },
    };
    const message = {
      'type': 'message',
      'text': {'en': 'Wait', 'hi': 'रुकिए'},
    };
    final file = apply(empty, [
      plan('p1'),
      plan('p2'),
      ladder('r1'),
      ladder('r2'),
      step,
      step,
      message,
    ]);
    expect(file.plan.single.id, 'p2');
    expect(file.ladder.single.id, 'r2');
    expect(file.agentSteps, hasLength(2));
    expect(file.messages.single.role, 'assistant');
    expect(file.messages.single.text, 'रुकिए');
  });

  test('events about the turn leave the case as it was', () {
    final file = apply(empty, [
      {'type': 'status', 'stage': 'searching'},
      {'type': 'question', 'id': 'q1', 'field': null, 'text': text('Why?')},
      {'type': 'unconfirmed', 'topic': text('T'), 'helpline_ids': <Object>[]},
      {'type': 'error', 'code': 'internal'},
      {'type': 'done', 'reason': 'complete'},
    ]);
    expect(file, same(empty));
  });
}
