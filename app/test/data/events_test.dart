import 'dart:convert';

import 'package:arogyaone/data/agent_api.dart';
import 'package:arogyaone/data/events.dart';
import 'package:flutter_test/flutter_test.dart';

import 'samples.dart';

const done = '{"type":"done","reason":"complete"}\n';

Stream<List<int>> chunks(List<List<int>> parts) => Stream.fromIterable(parts);

Stream<AgentEvent> read(List<List<int>> parts, {String language = 'en'}) =>
    readEvents(chunks(parts), language: language);

Matcher failure(AgentFailureKind kind) =>
    isA<AgentFailure>().having((f) => f.kind, 'kind', kind);

void main() {
  test('a line split across two chunks is read', () async {
    final bytes = utf8.encode('{"type":"status","stage":"searching"}\n$done');
    final events = await read([bytes.sublist(0, 9), bytes.sublist(9)]).toList();
    expect((events.first as StatusEvent).stage, 'searching');
    expect((events.last as DoneEvent).reason, 'complete');
  });

  test('a Hindi character split across chunks is read', () async {
    final bytes = utf8.encode(
      '{"type":"message","text":{"en":"Wait","hi":"रुकिए"}}\n$done',
    );
    // Cut inside the three bytes of the first Hindi letter.
    final cut = bytes.indexWhere((byte) => byte > 127) + 1;
    final events = await read([
      bytes.sublist(0, cut),
      bytes.sublist(cut),
    ], language: 'hi').toList();
    final message = events.first as MessageEvent;
    expect(message.text.hi, 'रुकिए');
    expect(message.language, 'hi');
  });

  test('unknown event types and blank lines are skipped', () async {
    final events = await read([
      utf8.encode('{"type":"from_the_future","x":1}\n\n$done'),
    ]).toList();
    expect(events.single, isA<DoneEvent>());
  });

  test('every contract event type is read', () async {
    final lines = [
      {'type': 'status', 'stage': 'writing'},
      {
        'type': 'facts',
        'patch': {'state_code': 'MH'},
      },
      {
        'type': 'question',
        'id': 'q1',
        'field': null,
        'text': text('Why?'),
        'options': [
          {'value': 'a', 'label': text('A')},
        ],
      },
      {'type': 'claim', 'claim': claim('c1')},
      {
        'type': 'claims_removed',
        'ids': ['c1'],
      },
      {
        'type': 'unconfirmed',
        'topic': text('Topic'),
        'helpline_ids': ['emergency'],
      },
      {'type': 'plan', 'steps': <Object>[]},
      {'type': 'desk_card', 'card': card('d1', [])},
      {'type': 'ladder', 'rungs': <Object>[]},
      {'type': 'draft', 'draft': draft('f1', [])},
      {
        'type': 'action',
        'action': action('a1', 'call', {'phone': '112'}),
      },
      {'type': 'message', 'text': text('Hi')},
      {
        'type': 'step',
        'step': {
          'id': 's1',
          'at': '2026-12-31T10:00:02+05:30',
          'tool': 'check',
          'summary': 'Checked',
          'ok': false,
        },
      },
      {'type': 'error', 'code': 'internal'},
      {'type': 'done', 'reason': 'error'},
    ];
    final events = await read([
      utf8.encode(lines.map((line) => '${jsonEncode(line)}\n').join()),
    ]).toList();
    expect(events.map((e) => e.runtimeType), [
      StatusEvent,
      FactsEvent,
      QuestionEvent,
      ClaimEvent,
      ClaimsRemovedEvent,
      UnconfirmedEvent,
      PlanEvent,
      DeskCardEvent,
      LadderEvent,
      DraftEvent,
      ActionEvent,
      MessageEvent,
      StepEvent,
      ErrorEvent,
      DoneEvent,
    ]);
    final question = (events[2] as QuestionEvent).question;
    expect(question.field, isNull);
    expect(question.options.single.value, 'a');
  });

  for (final (name, tail) in [
    ('after a whole line', ''),
    ('in the middle of a line', '{"type":"cla'),
  ]) {
    test('a stream without done, cut $name, keeps earlier events', () async {
      final events = <AgentEvent>[];
      await expectLater(
        read([utf8.encode('{"type":"status","stage":"searching"}\n$tail')])
            .forEach(events.add),
        throwsA(failure(AgentFailureKind.cutOff)),
      );
      expect(events.single, isA<StatusEvent>());
    });
  }

  test('a stream cut inside a Hindi character gives cutOff', () async {
    final bytes = utf8.encode('{"type":"message","text":{"en":"र');
    await expectLater(
      read([bytes.sublist(0, bytes.length - 1)]).toList(),
      throwsA(failure(AgentFailureKind.cutOff)),
    );
  });

  test('a connection that breaks gives cutOff', () async {
    final events = <AgentEvent>[];
    Stream<List<int>> broken() async* {
      yield utf8.encode('{"type":"status","stage":"searching"}\n');
      throw Exception('connection lost');
    }

    await expectLater(
      readEvents(broken(), language: 'en').forEach(events.add),
      throwsA(failure(AgentFailureKind.cutOff)),
    );
    expect(events, hasLength(1));
  });

  test('a known event with the wrong shape is a server failure', () async {
    await expectLater(
      read([utf8.encode('{"type":"claim"}\n$done')]).toList(),
      throwsA(failure(AgentFailureKind.server)),
    );
  });
}
