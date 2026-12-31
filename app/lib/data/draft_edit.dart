/// The user's changes to a complaint draft. They are kept beside the agent's
/// draft, in an extra field of the case, so a new draft cannot overwrite them.
library;

import 'models.dart';

/// The parts of a draft the user can change.
typedef DraftText = ({String to, String subject, String body});

/// [text] is what the user has; [from] is the agent's version it was made from.
/// [claimIds] are the rules the text relies on, and [withdrawn] says that one
/// of them was taken back since the user last chose this text.
typedef DraftEdit = ({
  DraftText text,
  DraftText from,
  List<String> claimIds,
  bool withdrawn,
});

const _field = 'draft_edits';

extension DraftTextOf on Draft {
  DraftText get text => (to: to, subject: subject, body: body);
}

extension DraftEdits on CaseFile {
  Json get _edits => (extra[_field] as Json?) ?? const {};

  DraftEdit? draftEdit(String draftId) {
    final json = _edits[draftId] as Json?;
    if (json == null) return null;
    return (
      text: _read(json),
      from: _read(json['from'] as Json),
      claimIds: strings(json['claim_ids']),
      withdrawn: json['withdrawn'] as bool? ?? false,
    );
  }

  /// A null [edit] removes the saved one.
  CaseFile withDraftEdit(String draftId, DraftEdit? edit) {
    final edits = {..._edits}..remove(draftId);
    if (edit != null) {
      edits[draftId] = <String, dynamic>{
        ..._write(edit.text),
        'from': _write(edit.from),
        'claim_ids': edit.claimIds,
        'withdrawn': edit.withdrawn,
      };
    }
    return _withEdits(edits);
  }

  /// Marks the edits that rely on a claim in [ids]. The text is the user's, so
  /// it is kept, and they are told when they next see it.
  CaseFile withClaimsWithdrawn(Set<String> ids) {
    bool relies(Object? edit) =>
        strings((edit as Json)['claim_ids']).any(ids.contains);
    if (!_edits.values.any(relies)) return this;
    return _withEdits({
      for (final MapEntry(:key, :value) in _edits.entries)
        key: relies(value)
            ? <String, dynamic>{...value as Json, 'withdrawn': true}
            : value,
    });
  }

  CaseFile _withEdits(Json edits) =>
      copyWith(extra: <String, dynamic>{...extra, _field: edits});
}

DraftText _read(Json json) => (
  to: json['to'] as String,
  subject: json['subject'] as String,
  body: json['body'] as String,
);

Json _write(DraftText text) => {
  'to': text.to,
  'subject': text.subject,
  'body': text.body,
};
