import 'dart:convert';

import 'package:flutter/services.dart';

import 'agent_api.dart';
import 'events.dart';
import 'models.dart';

/// Plays the recorded streams in `assets/fake/`, with made-up content.
///
/// A case held over a bill, or with no situation yet, gets questions and then,
/// once they are answered, the sample answer. Any other situation is not
/// confirmed. Asked in Hindi, it answers in Hindi.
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
    final events = readEvents(
      _play(recorded, request.language),
      language: request.language,
    );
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

  Stream<List<int>> _play(String recorded, String language) async* {
    for (final line in const LineSplitter().convert(recorded)) {
      if (delay > Duration.zero) await Future<void>.delayed(delay);
      yield utf8.encode('${language == 'hi' ? _inHindi(line) : line}\n');
    }
  }

  /// A step's summary and a draft are plain strings in the contract, so their
  /// Hindi is recorded beside them, in `hi_fields`.
  static String _inHindi(String line) {
    if (!line.contains('"hi_fields"')) return line;
    final json = jsonDecode(line) as Json;
    (json[json['type']] as Json).addAll(json.remove('hi_fields') as Json);
    return jsonEncode(json);
  }
}
