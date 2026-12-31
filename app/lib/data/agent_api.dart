/// Talking to the case agent: the interface, the request and the failures.
library;

import 'events.dart';
import 'fake_agent_api.dart';
import 'http_agent_api.dart';
import 'models.dart';

/// One turn. The stream ends after [DoneEvent] and throws [AgentFailure].
abstract class AgentApi {
  Stream<AgentEvent> send(AgentRequest request);
}

/// Where the backend is: `--dart-define=API_URL`.
const apiUrl = String.fromEnvironment(
  'API_URL',
  defaultValue: 'http://localhost:8000/api/v1',
);

/// `--dart-define=AGENT=fake|http` and `API_URL`.
AgentApi createAgentApi() {
  const agent = String.fromEnvironment('AGENT', defaultValue: 'fake');
  return agent == 'fake' ? FakeAgentApi() : HttpAgentApi(apiUrl);
}

enum AgentFailureKind { offline, rateLimited, consentRequired, cutOff, server }

class AgentFailure implements Exception {
  const AgentFailure(this.kind, {this.retryAfter});

  final AgentFailureKind kind;

  /// How long to wait, if a `rateLimited` answer said.
  final Duration? retryAfter;

  @override
  String toString() => 'AgentFailure(${kind.name})';
}

/// The body of `POST /agent`, cut to the contract's list limits.
class AgentRequest {
  const AgentRequest({
    required this.language,
    required this.consent,
    this.message,
    this.documentText,
    this.facts = const Facts(),
    this.claims = const [],
    this.plan = const [],
    this.timeline = const [],
    this.history = const [],
  });

  /// The request for [file]. Build it before adding [message] to the file's
  /// messages, so it is not sent twice.
  factory AgentRequest.fromCase(
    CaseFile file, {
    required String language,
    required bool consent,
    String? message,
    String? documentText,
  }) => AgentRequest(
    language: language,
    consent: consent,
    message: message,
    documentText: documentText,
    facts: file.facts,
    claims: file.claims,
    plan: file.plan,
    timeline: file.timeline,
    history: file.messages,
  );

  /// `en` or `hi`.
  final String language;

  /// The user agreed that the text goes to the model provider.
  final bool consent;

  /// Null when only facts changed. At most 4000 characters.
  final String? message;

  /// The text of one letter or bill, at most 8000 characters.
  final String? documentText;

  final Facts facts;
  final List<Claim> claims;
  final List<PlanStep> plan;
  final List<TimelineEvent> timeline;
  final List<ChatMessage> history;

  Json toJson() => {
    'language': language,
    'consent': consent,
    'message': message,
    'document_text': documentText,
    'case': {
      'facts': facts.toJson(),
      'claims': [for (final claim in _last(claims, 30)) claim.toJson()],
      'plan': [for (final step in plan.take(30)) step.toJson()],
      'timeline': [for (final event in _last(timeline, 20)) event.toJson()],
    },
    'history': [
      for (final message in _last(history, 20))
        {
          'role': message.role,
          'text': message.text.length > 4000
              ? message.text.substring(0, 4000)
              : message.text,
        },
    ],
  };
}

Iterable<T> _last<T>(List<T> list, int count) =>
    list.skip(list.length > count ? list.length - count : 0);
