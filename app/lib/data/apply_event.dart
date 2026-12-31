import 'draft_edit.dart';
import 'events.dart';
import 'models.dart';

/// [file] after [event]. Questions, progress, unconfirmed topics, errors and
/// `done` are about the turn, not the case, and leave it as it was.
CaseFile applyEvent(CaseFile file, AgentEvent event) => switch (event) {
  FactsEvent(:final patch) => file.copyWith(facts: file.facts.merge(patch)),
  ClaimEvent(:final claim) => file.copyWith(
    claims: _put(file.claims, claim, (item) => item.id),
  ),
  ClaimsRemovedEvent(:final ids) => _removeClaims(file, ids.toSet()),
  PlanEvent(:final steps) => file.copyWith(plan: steps),
  DeskCardEvent(:final card) => file.copyWith(
    deskCards: _put(file.deskCards, card, (item) => item.id),
  ),
  LadderEvent(:final rungs) => file.copyWith(ladder: rungs),
  DraftEvent(:final draft) => file.copyWith(
    drafts: _put(file.drafts, draft, (item) => item.id),
  ),
  ActionEvent(:final action) => file.copyWith(
    actions: _put(file.actions, action, (item) => item.id),
  ),
  MessageEvent(:final text, :final language, :final at) => file.copyWith(
    messages: [
      ...file.messages,
      ChatMessage(at: at, role: 'assistant', text: text.of(language)),
    ],
  ),
  StepEvent(:final step) => file.copyWith(
    agentSteps: [...file.agentSteps, step],
  ),
  StatusEvent() ||
  QuestionEvent() ||
  UnconfirmedEvent() ||
  ErrorEvent() ||
  DoneEvent() => file,
};

/// [list] with [item] in the place of the one with its ID, or at the end.
List<T> _put<T>(List<T> list, T item, String Function(T) id) {
  final at = list.indexWhere((other) => id(other) == id(item));
  if (at < 0) return [...list, item];
  return [...list]..[at] = item;
}

CaseFile _removeClaims(CaseFile file, Set<String> ids) {
  final drafts = [
    for (final draft in file.drafts)
      if (!draft.claimIds.any(ids.contains)) draft,
  ];
  final gone = {
    for (final draft in file.drafts)
      if (!drafts.contains(draft)) draft.id,
  };
  return file.copyWith(
    claims: [
      for (final claim in file.claims)
        if (!ids.contains(claim.id)) claim,
    ],
    deskCards: [
      for (final card in file.deskCards)
        if (!card.claimIds.any(ids.contains)) card,
    ],
    drafts: drafts,
    // The user's own copy of a draft stays, marked as relying on these.
    extra: file.withClaimsWithdrawn(ids).extra,
    actions: [
      for (final action in file.actions)
        if (!ids.contains(action.payload['claim_id']) &&
            !gone.contains(action.payload['draft_id']))
          action,
    ],
  );
}
