/// The types of the API contract, as plain objects that go to and from JSON.
///
/// Times are read with any offset and written in UTC; show them with
/// `toLocal()`.
library;

typedef Json = Map<String, dynamic>;

List<T> listOf<T>(Object? json, T Function(Json) read) => [
  for (final item in (json as List?) ?? const []) read(item as Json),
];

List<String> strings(Object? json) =>
    ((json as List?) ?? const []).cast<String>().toList();

DateTime _time(Object? json) => DateTime.parse(json as String);

String _iso(DateTime time) => time.toUtc().toIso8601String();

/// The contract's `Text`.
class LText {
  const LText(this.en, [this.hi]);

  factory LText.fromJson(Json json) =>
      LText(json['en'] as String, json['hi'] as String?);

  final String en;
  final String? hi;

  /// The text in [language] (`en` or `hi`), in English if there is no Hindi.
  String of(String language) => language == 'hi' ? hi ?? en : en;

  Json toJson() => {'en': en, 'hi': hi};
}

/// What is known about the case. Null means not asked; `unknown` means the
/// user does not know.
class Facts {
  const Facts([this._values = const {}]);

  factory Facts.fromJson(Json json) => const Facts().merge(json);

  static const fields = [
    'state_code',
    'city',
    'hospital_name',
    'hospital_type',
    'fit_to_leave',
    'under_treatment',
    'threatened',
    'insurance',
    'situation',
    'patient_name',
    'user_name',
    'relation',
    'bill_amount',
    'incident_at',
  ];

  final Json _values;

  /// The value of a field by its contract name.
  Object? operator [](String field) => _values[field];

  String? get stateCode => _values['state_code'] as String?;
  String? get city => _values['city'] as String?;
  String? get hospitalName => _values['hospital_name'] as String?;
  String? get hospitalType => _values['hospital_type'] as String?;
  String? get fitToLeave => _values['fit_to_leave'] as String?;
  String? get underTreatment => _values['under_treatment'] as String?;
  String? get threatened => _values['threatened'] as String?;
  String? get insurance => _values['insurance'] as String?;
  String? get situation => _values['situation'] as String?;
  String? get patientName => _values['patient_name'] as String?;
  String? get userName => _values['user_name'] as String?;
  String? get relation => _values['relation'] as String?;
  num? get billAmount => _values['bill_amount'] as num?;
  String? get incidentAt => _values['incident_at'] as String?;

  /// These facts with [patch] on top. A null never overwrites, and a bill
  /// amount typed as text becomes a number (or is dropped).
  Facts merge(Json patch) {
    final values = {..._values};
    for (final field in fields) {
      var value = patch[field];
      if (field == 'bill_amount' && value is String) {
        value = num.tryParse(value.replaceAll(',', '').trim());
      }
      if (value != null) values[field] = value;
    }
    return Facts(values);
  }

  Json toJson() => {for (final field in fields) field: _values[field]};
}

class Source {
  const Source({
    required this.chunkId,
    required this.title,
    required this.section,
    required this.url,
    required this.checkedOn,
  });

  factory Source.fromJson(Json json) => Source(
    chunkId: json['chunk_id'] as String,
    title: json['title'] as String,
    section: json['section'] as String?,
    url: json['url'] as String,
    checkedOn: json['checked_on'] as String,
  );

  final String chunkId;
  final String title;
  final String? section;
  final String url;

  /// `yyyy-MM-dd`.
  final String checkedOn;

  Json toJson() => {
    'chunk_id': chunkId,
    'title': title,
    'section': section,
    'url': url,
    'checked_on': checkedOn,
  };
}

/// A checked right, deadline or eligibility statement.
class Claim {
  const Claim({
    required this.id,
    required this.kind,
    required this.text,
    required this.quote,
    required this.source,
    this.hours,
  });

  factory Claim.fromJson(Json json) => Claim(
    id: json['id'] as String,
    kind: json['kind'] as String,
    text: LText.fromJson(json['text'] as Json),
    quote: json['quote'] as String,
    hours: json['hours'] as num?,
    source: Source.fromJson(json['source'] as Json),
  );

  final String id;

  /// `right`, `deadline` or `eligibility`.
  final String kind;
  final LText text;
  final String quote;

  /// Null unless [kind] is `deadline`.
  final num? hours;
  final Source source;

  Json toJson() => {
    'id': id,
    'kind': kind,
    'text': text.toJson(),
    'quote': quote,
    'hours': hours,
    'source': source.toJson(),
  };
}

class PlanStep {
  const PlanStep({
    required this.id,
    required this.when,
    required this.text,
    this.claimIds = const [],
    this.done = false,
  });

  factory PlanStep.fromJson(Json json) => PlanStep(
    id: json['id'] as String,
    when: json['when'] as String,
    text: LText.fromJson(json['text'] as Json),
    claimIds: strings(json['claim_ids']),
    done: json['done'] as bool? ?? false,
  );

  final String id;

  /// `now`, `today` or `this_week`.
  final String when;
  final LText text;
  final List<String> claimIds;
  final bool done;

  Json toJson() => {
    'id': id,
    'when': when,
    'text': text.toJson(),
    'claim_ids': claimIds,
    'done': done,
  };
}

class DeskCard {
  const DeskCard({
    required this.id,
    required this.title,
    required this.lines,
    required this.claimIds,
    required this.quote,
    required this.source,
  });

  factory DeskCard.fromJson(Json json) => DeskCard(
    id: json['id'] as String,
    title: LText.fromJson(json['title'] as Json),
    lines: listOf(json['lines'], LText.fromJson),
    claimIds: strings(json['claim_ids']),
    quote: json['quote'] as String,
    source: Source.fromJson(json['source'] as Json),
  );

  final String id;
  final LText title;
  final List<LText> lines;
  final List<String> claimIds;
  final String quote;
  final Source source;

  Json toJson() => {
    'id': id,
    'title': title.toJson(),
    'lines': [for (final line in lines) line.toJson()],
    'claim_ids': claimIds,
    'quote': quote,
    'source': source.toJson(),
  };
}

/// One step of the escalation ladder.
class Rung {
  const Rung({
    required this.id,
    required this.order,
    required this.who,
    required this.how,
    required this.moveUpWhen,
    this.phone,
    this.url,
    this.checkedOn,
  });

  factory Rung.fromJson(Json json) => Rung(
    id: json['id'] as String,
    order: json['order'] as int,
    who: LText.fromJson(json['who'] as Json),
    how: LText.fromJson(json['how'] as Json),
    moveUpWhen: LText.fromJson(json['move_up_when'] as Json),
    phone: json['phone'] as String?,
    url: json['url'] as String?,
    checkedOn: json['checked_on'] as String?,
  );

  final String id;
  final int order;
  final LText who;
  final LText how;
  final LText moveUpWhen;
  final String? phone;
  final String? url;
  final String? checkedOn;

  Json toJson() => {
    'id': id,
    'order': order,
    'who': who.toJson(),
    'how': how.toJson(),
    'move_up_when': moveUpWhen.toJson(),
    'phone': phone,
    'url': url,
    'checked_on': checkedOn,
  };
}

class Draft {
  const Draft({
    required this.id,
    required this.to,
    required this.subject,
    required this.body,
    this.claimIds = const [],
  });

  factory Draft.fromJson(Json json) => Draft(
    id: json['id'] as String,
    to: json['to'] as String,
    subject: json['subject'] as String,
    body: json['body'] as String,
    claimIds: strings(json['claim_ids']),
  );

  final String id;
  final String to;
  final String subject;
  final String body;
  final List<String> claimIds;

  Json toJson() => {
    'id': id,
    'to': to,
    'subject': subject,
    'body': body,
    'claim_ids': claimIds,
  };
}

/// A button the agent offers. Nothing runs until the user taps.
class AgentAction {
  const AgentAction({
    required this.id,
    required this.type,
    required this.label,
    this.payload = const {},
  });

  factory AgentAction.fromJson(Json json) => AgentAction(
    id: json['id'] as String,
    type: json['type'] as String,
    label: LText.fromJson(json['label'] as Json),
    payload: (json['payload'] as Json?) ?? const {},
  );

  final String id;

  /// `start_timer`, `call`, `open_link` or `share_draft`.
  final String type;
  final LText label;

  /// Depends on [type]; see the API contract.
  final Json payload;

  Json toJson() => {
    'id': id,
    'type': type,
    'label': label.toJson(),
    'payload': payload,
  };
}

/// One line of "How I worked this out".
class AgentStep {
  const AgentStep({
    required this.id,
    required this.at,
    required this.tool,
    required this.summary,
    required this.ok,
  });

  factory AgentStep.fromJson(Json json) => AgentStep(
    id: json['id'] as String,
    at: _time(json['at']),
    tool: json['tool'] as String,
    summary: json['summary'] as String,
    ok: json['ok'] as bool,
  );

  final String id;
  final DateTime at;
  final String tool;
  final String summary;
  final bool ok;

  Json toJson() => {
    'id': id,
    'at': _iso(at),
    'tool': tool,
    'summary': summary,
    'ok': ok,
  };
}

class CaseTimer {
  const CaseTimer({
    required this.id,
    required this.actionId,
    required this.startedAt,
    required this.dueAt,
    required this.text,
    this.state = 'running',
  });

  factory CaseTimer.fromJson(Json json) => CaseTimer(
    id: json['id'] as String,
    actionId: json['action_id'] as String,
    startedAt: _time(json['started_at']),
    dueAt: _time(json['due_at']),
    text: LText.fromJson(json['text'] as Json),
    state: json['state'] as String,
  );

  final String id;
  final String actionId;
  final DateTime startedAt;
  final DateTime dueAt;
  final LText text;

  /// `running`, `fired` or `stopped`.
  final String state;

  Json toJson() => {
    'id': id,
    'action_id': actionId,
    'started_at': _iso(startedAt),
    'due_at': _iso(dueAt),
    'text': text.toJson(),
    'state': state,
  };
}

class TimelineEvent {
  const TimelineEvent({
    required this.id,
    required this.at,
    required this.type,
    this.text = '',
    this.staffName,
    this.photoId,
    this.attachmentId,
  });

  factory TimelineEvent.fromJson(Json json) => TimelineEvent(
    id: json['id'] as String,
    at: _time(json['at']),
    type: json['type'] as String,
    text: json['text'] as String? ?? '',
    staffName: json['staff_name'] as String?,
    photoId: json['photo_id'] as String?,
    attachmentId: json['attachment_id'] as String?,
  );

  final String id;
  final DateTime at;

  /// `note`, `staff_reply`, `photo`, `approval`, `timer` or `system`.
  final String type;
  final String text;
  final String? staffName;
  final String? photoId;
  final String? attachmentId;

  Json toJson() => {
    'id': id,
    'at': _iso(at),
    'type': type,
    'text': text,
    'staff_name': staffName,
    'photo_id': photoId,
    'attachment_id': attachmentId,
  };
}

class ChatMessage {
  const ChatMessage({required this.at, required this.role, required this.text});

  factory ChatMessage.fromJson(Json json) => ChatMessage(
    at: _time(json['at']),
    role: json['role'] as String,
    text: json['text'] as String,
  );

  final DateTime at;

  /// `user` or `assistant`.
  final String role;
  final String text;

  Json toJson() => {'at': _iso(at), 'role': role, 'text': text};
}

/// One case, owned by the app.
class CaseFile {
  const CaseFile({
    required this.caseId,
    required this.createdAt,
    this.title = '',
    this.facts = const Facts(),
    this.claims = const [],
    this.plan = const [],
    this.deskCards = const [],
    this.ladder = const [],
    this.drafts = const [],
    this.actions = const [],
    this.timers = const [],
    this.timeline = const [],
    this.messages = const [],
    this.agentSteps = const [],
    this.extra = const {},
  });

  factory CaseFile.fromJson(Json json) {
    final file = CaseFile(
      caseId: json['case_id'] as String,
      createdAt: _time(json['created_at']),
      title: json['title'] as String? ?? '',
      facts: Facts.fromJson((json['facts'] as Json?) ?? const {}),
      claims: listOf(json['claims'], Claim.fromJson),
      plan: listOf(json['plan'], PlanStep.fromJson),
      deskCards: listOf(json['desk_cards'], DeskCard.fromJson),
      ladder: listOf(json['ladder'], Rung.fromJson),
      drafts: listOf(json['drafts'], Draft.fromJson),
      actions: listOf(json['actions'], AgentAction.fromJson),
      timers: listOf(json['timers'], CaseTimer.fromJson),
      timeline: listOf(json['timeline'], TimelineEvent.fromJson),
      messages: listOf(json['messages'], ChatMessage.fromJson),
      agentSteps: listOf(json['agent_steps'], AgentStep.fromJson),
    );
    final known = file.toJson().keys.toSet();
    return file.copyWith(
      extra: {
        for (final entry in json.entries)
          if (!known.contains(entry.key)) entry.key: entry.value,
      },
    );
  }

  final String caseId;
  final DateTime createdAt;
  final String title;
  final Facts facts;
  final List<Claim> claims;
  final List<PlanStep> plan;
  final List<DeskCard> deskCards;
  final List<Rung> ladder;
  final List<Draft> drafts;

  /// The buttons the agent offered. Not in the contract's list of fields; it
  /// travels as one of the extra fields that are kept as sent.
  final List<AgentAction> actions;
  final List<CaseTimer> timers;
  final List<TimelineEvent> timeline;
  final List<ChatMessage> messages;
  final List<AgentStep> agentSteps;

  /// Top-level fields this version does not know, kept as they came.
  final Json extra;

  CaseFile copyWith({
    String? title,
    Facts? facts,
    List<Claim>? claims,
    List<PlanStep>? plan,
    List<DeskCard>? deskCards,
    List<Rung>? ladder,
    List<Draft>? drafts,
    List<AgentAction>? actions,
    List<CaseTimer>? timers,
    List<TimelineEvent>? timeline,
    List<ChatMessage>? messages,
    List<AgentStep>? agentSteps,
    Json? extra,
  }) => CaseFile(
    caseId: caseId,
    createdAt: createdAt,
    title: title ?? this.title,
    facts: facts ?? this.facts,
    claims: claims ?? this.claims,
    plan: plan ?? this.plan,
    deskCards: deskCards ?? this.deskCards,
    ladder: ladder ?? this.ladder,
    drafts: drafts ?? this.drafts,
    actions: actions ?? this.actions,
    timers: timers ?? this.timers,
    timeline: timeline ?? this.timeline,
    messages: messages ?? this.messages,
    agentSteps: agentSteps ?? this.agentSteps,
    extra: extra ?? this.extra,
  );

  Json toJson() => {
    ...extra,
    'schema': 1,
    'case_id': caseId,
    'title': title,
    'created_at': _iso(createdAt),
    'facts': facts.toJson(),
    'claims': [for (final item in claims) item.toJson()],
    'plan': [for (final item in plan) item.toJson()],
    'desk_cards': [for (final item in deskCards) item.toJson()],
    'ladder': [for (final item in ladder) item.toJson()],
    'drafts': [for (final item in drafts) item.toJson()],
    'actions': [for (final item in actions) item.toJson()],
    'timers': [for (final item in timers) item.toJson()],
    'timeline': [for (final item in timeline) item.toJson()],
    'messages': [for (final item in messages) item.toJson()],
    'agent_steps': [for (final item in agentSteps) item.toJson()],
  };
}
