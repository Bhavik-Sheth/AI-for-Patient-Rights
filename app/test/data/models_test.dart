import 'package:arogyaone/data/agent_api.dart';
import 'package:arogyaone/data/models.dart';
import 'package:flutter_test/flutter_test.dart';

import 'samples.dart';

Map<String, dynamic> fullCase() => {
  'schema': 1,
  'case_id': '00000000-0000-4000-8000-000000000001',
  'title': 'Sample case',
  'created_at': '2026-12-31T10:00:00.000Z',
  'facts': {
    'state_code': 'MH',
    'city': null,
    'hospital_name': 'Sample Hospital',
    'hospital_type': 'private',
    'fit_to_leave': 'yes',
    'under_treatment': null,
    'threatened': 'no',
    'insurance': 'none',
    'situation': 'discharge_held',
    'patient_name': 'Test Patient',
    'user_name': null,
    'relation': 'father',
    'bill_amount': 1000,
    'incident_at': null,
  },
  'claims': [claim('c1')],
  'plan': [
    {
      'id': 'p1',
      'when': 'now',
      'text': text('Step'),
      'claim_ids': ['c1'],
      'done': true,
    },
  ],
  'desk_cards': [
    card('d1', ['c1']),
  ],
  'ladder': [
    {
      'id': 'r1',
      'order': 1,
      'who': text('Who'),
      'how': text('How'),
      'move_up_when': text('When'),
      'phone': null,
      'url': null,
      'checked_on': null,
    },
  ],
  'drafts': [
    draft('f1', ['c1']),
  ],
  'actions': [
    action('a1', 'share_draft', {'draft_id': 'f1'}),
  ],
  'timers': [
    {
      'id': 't1',
      'action_id': 'a1',
      'started_at': '2026-12-31T10:00:00.000Z',
      'due_at': '2027-01-01T10:00:00.000Z',
      'text': text('Timer'),
      'state': 'running',
    },
  ],
  'timeline': [
    {
      'id': 'e1',
      'at': '2026-12-31T10:00:00.000Z',
      'type': 'staff_reply',
      'text': 'They said wait',
      'staff_name': 'Test Clerk',
      'photo_id': null,
      'attachment_id': null,
    },
  ],
  'messages': [
    {'at': '2026-12-31T10:00:00.000Z', 'role': 'user', 'text': 'Help'},
  ],
  'agent_steps': [
    {
      'id': 's1',
      'at': '2026-12-31T10:00:00.000Z',
      'tool': 'check',
      'summary': 'Checked',
      'ok': true,
    },
  ],
};

void main() {
  test('a case file goes through JSON unchanged', () {
    expect(CaseFile.fromJson(fullCase()).toJson(), fullCase());
  });

  test('unknown top-level fields are kept, also after a change', () {
    final json = fullCase()..['later_field'] = {'x': 1};
    final file = CaseFile.fromJson(json).copyWith(title: 'New');
    expect(file.toJson()['later_field'], {'x': 1});
    expect(file.toJson()['title'], 'New');
  });

  test('a case with only an ID and a date can be read', () {
    final file = CaseFile.fromJson({
      'case_id': 'x',
      'created_at': '2026-12-31T15:30:00+05:30',
    });
    expect(file.claims, isEmpty);
    expect(file.facts.stateCode, isNull);
    expect(file.toJson()['created_at'], '2026-12-31T10:00:00.000Z');
  });

  test('a local time is written with its offset', () {
    final file = CaseFile(caseId: 'x', createdAt: DateTime(2026, 12, 31, 10));
    expect(file.toJson()['created_at'], endsWith('Z'));
  });

  test('a typed bill amount becomes a number', () {
    const facts = Facts();
    expect(facts.merge({'bill_amount': '1,200'}).billAmount, 1200);
    expect(facts.merge({'bill_amount': 'a lot'}).billAmount, isNull);
  });

  test('a request carries the case, cut to the contract limits', () {
    final json = fullCase()
      ..['claims'] = [for (var i = 0; i < 35; i++) claim('c$i')]
      ..['timeline'] = [
        for (var i = 0; i < 25; i++)
          {'id': 'e$i', 'at': '2026-12-31T10:00:00Z', 'type': 'note'},
      ]
      ..['messages'] = [
        for (var i = 0; i < 25; i++)
          {'at': '2026-12-31T10:00:00Z', 'role': 'user', 'text': 'm$i'},
      ];
    final body = AgentRequest.fromCase(
      CaseFile.fromJson(json),
      language: 'hi',
      consent: true,
      message: 'Help',
    ).toJson();
    final sent = body['case'] as Map<String, dynamic>;
    expect(body.keys, [
      'language',
      'consent',
      'message',
      'document_text',
      'case',
      'history',
    ]);
    expect(sent.keys, ['facts', 'claims', 'plan', 'timeline']);
    expect(sent['claims'], hasLength(30));
    expect((sent['claims'] as List).last['id'], 'c34');
    expect(sent['timeline'], hasLength(20));
    expect((sent['timeline'] as List).first['id'], 'e5');
    expect(body['history'], hasLength(20));
    expect((body['history'] as List).first, {'role': 'user', 'text': 'm5'});
  });
}
