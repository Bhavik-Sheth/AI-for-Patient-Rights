/// The lines of the agent stream, and the reader for them.
library;

import 'dart:convert';

import 'agent_api.dart';
import 'models.dart';

class Question {
  const Question({
    required this.id,
    required this.field,
    required this.text,
    this.options = const [],
  });

  factory Question.fromJson(Json json) => Question(
    id: json['id'] as String,
    field: json['field'] as String?,
    text: LText.fromJson(json['text'] as Json),
    options: listOf(
      json['options'],
      (option) => QuestionOption(
        option['value'] as String,
        LText.fromJson(option['label'] as Json),
      ),
    ),
  );

  final String id;

  /// The `Facts` field the answer goes into. Null: send it as the message.
  final String? field;
  final LText text;

  /// Empty means the answer is typed.
  final List<QuestionOption> options;
}

class QuestionOption {
  const QuestionOption(this.value, this.label);

  final String value;
  final LText label;
}

sealed class AgentEvent {
  const AgentEvent();

  /// Null for a type this version does not know. [language] is the request's.
  static AgentEvent? fromJson(Json json, {required String language}) =>
      switch (json['type']) {
        'status' => StatusEvent(json['stage'] as String),
        'facts' => FactsEvent(json['patch'] as Json),
        'question' => QuestionEvent(Question.fromJson(json)),
        'claim' => ClaimEvent(Claim.fromJson(json['claim'] as Json)),
        'claims_removed' => ClaimsRemovedEvent(strings(json['ids'])),
        'unconfirmed' => UnconfirmedEvent(
          LText.fromJson(json['topic'] as Json),
          strings(json['helpline_ids']),
        ),
        'plan' => PlanEvent(listOf(json['steps'], PlanStep.fromJson)),
        'desk_card' => DeskCardEvent(DeskCard.fromJson(json['card'] as Json)),
        'ladder' => LadderEvent(listOf(json['rungs'], Rung.fromJson)),
        'draft' => DraftEvent(Draft.fromJson(json['draft'] as Json)),
        'action' => ActionEvent(AgentAction.fromJson(json['action'] as Json)),
        'message' => MessageEvent(
          LText.fromJson(json['text'] as Json),
          language: language,
          at: DateTime.now(),
        ),
        'step' => StepEvent(AgentStep.fromJson(json['step'] as Json)),
        'error' => ErrorEvent(json['code'] as String),
        'done' => DoneEvent(json['reason'] as String),
        _ => null,
      };
}

class StatusEvent extends AgentEvent {
  const StatusEvent(this.stage);

  /// `understanding`, `searching`, `checking` or `writing`.
  final String stage;
}

class FactsEvent extends AgentEvent {
  const FactsEvent(this.patch);
  final Json patch;
}

class QuestionEvent extends AgentEvent {
  const QuestionEvent(this.question);
  final Question question;
}

class ClaimEvent extends AgentEvent {
  const ClaimEvent(this.claim);
  final Claim claim;
}

class ClaimsRemovedEvent extends AgentEvent {
  const ClaimsRemovedEvent(this.ids);
  final List<String> ids;
}

class UnconfirmedEvent extends AgentEvent {
  const UnconfirmedEvent(this.topic, this.helplineIds);
  final LText topic;
  final List<String> helplineIds;
}

class PlanEvent extends AgentEvent {
  const PlanEvent(this.steps);
  final List<PlanStep> steps;
}

class DeskCardEvent extends AgentEvent {
  const DeskCardEvent(this.card);
  final DeskCard card;
}

class LadderEvent extends AgentEvent {
  const LadderEvent(this.rungs);
  final List<Rung> rungs;
}

class DraftEvent extends AgentEvent {
  const DraftEvent(this.draft);
  final Draft draft;
}

class ActionEvent extends AgentEvent {
  const ActionEvent(this.action);
  final AgentAction action;
}

class MessageEvent extends AgentEvent {
  const MessageEvent(this.text, {required this.language, required this.at});
  final LText text;
  final String language;

  /// When it was read, so that applying it stays pure.
  final DateTime at;
}

class StepEvent extends AgentEvent {
  const StepEvent(this.step);
  final AgentStep step;
}

class ErrorEvent extends AgentEvent {
  const ErrorEvent(this.code);

  /// `model_unavailable` or `internal`.
  final String code;
}

class DoneEvent extends AgentEvent {
  const DoneEvent(this.reason);

  /// `complete`, `needs_answer`, `step_limit` or `error`.
  final String reason;
}

/// Reads NDJSON bytes, cut into chunks anywhere, up to the `done` line. A
/// stream that stops before it throws `cutOff` after the events that arrived.
Stream<AgentEvent> readEvents(
  Stream<List<int>> bytes, {
  required String language,
}) async* {
  const cutOff = AgentFailure(AgentFailureKind.cutOff);
  try {
    final lines = const LineSplitter().bind(utf8.decoder.bind(bytes));
    await for (final line in lines) {
      if (line.trim().isEmpty) continue;
      final json = jsonDecode(line);
      final AgentEvent? event;
      try {
        event = AgentEvent.fromJson(json as Json, language: language);
      } on TypeError {
        throw const AgentFailure(AgentFailureKind.server);
      }
      if (event == null) continue;
      yield event;
      if (event is DoneEvent) return;
    }
  } on AgentFailure {
    rethrow;
  } on Exception {
    // The connection broke, or the last line is only half there.
    throw cutOff;
  }
  throw cutOff;
}
