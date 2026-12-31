import 'dart:convert';

import 'package:flutter/services.dart';

import 'agent_api.dart';
import 'events.dart';

/// Plays the recorded streams in `assets/fake/`, with made-up content.
///
/// A case held over a bill, or with no situation yet, gets questions and then,
/// once they are answered, the sample answer. Any other situation is not
/// confirmed.
class FakeAgentApi implements AgentApi {
  FakeAgentApi({
    this.delay = const Duration(milliseconds: 300),
    this.script,
    AssetBundle? bundle,
  }) : _bundle = bundle ?? rootBundle;

  /// The wait before each line.
  final Duration delay;

  /// Always play this one, for example `model_down` or `cut_off`.
  final String? script;
  final AssetBundle _bundle;

  static const _asked = [
    'state_code',
    'hospital_name',
    'hospital_type',
    'fit_to_leave',
    'insurance',
  ];

  String _pick(AgentRequest request) {
    final situation = request.facts.situation;
    if (situation != null && situation != 'discharge_held') {
      return 'unconfirmed';
    }
    return _asked.any((field) => request.facts[field] == null)
        ? 'discharge_1'
        : 'discharge_2';
  }

  @override
  Stream<AgentEvent> send(AgentRequest request) async* {
    if (!request.consent) {
      throw const AgentFailure(AgentFailureKind.consentRequired);
    }
    final recorded = await _bundle.loadString(
      'assets/fake/${script ?? _pick(request)}.ndjson',
      cache: false,
    );
    final events = readEvents(_play(recorded), language: request.language);
    await for (final event in events) {
      // As the server does, do not ask what is already known.
      if (event is QuestionEvent &&
          event.question.field != null &&
          request.facts[event.question.field!] != null) {
        continue;
      }
      yield event;
    }
  }

  Stream<List<int>> _play(String recorded) async* {
    for (final line in const LineSplitter().convert(recorded)) {
      if (delay > Duration.zero) await Future<void>.delayed(delay);
      yield utf8.encode('$line\n');
    }
  }
}
