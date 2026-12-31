"""The types of the agent API contract, shared with the app (docs/superpowers/plans, M3 agent backend).

Unknown fields are ignored, except at the top level of a CaseFile, where they are kept as sent.
"""
from datetime import date
from typing import Annotated, Any, Literal, Union

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_serializer, model_validator

Role = Literal["user", "assistant"]

MAX_NAME = 200  # characters; every name becomes a pattern that each model call is searched with


class LText(BaseModel):
    """The contract's `Text`."""

    en: str
    hi: str | None = None


class Facts(BaseModel):
    """What is known about the case. None means not asked; "unknown" means the user does not know."""

    state_code: str | None = None
    city: str | None = None
    hospital_name: str | None = None
    hospital_type: Literal["private", "government", "charitable", "unknown"] | None = None
    fit_to_leave: Literal["yes", "no", "unknown"] | None = None
    under_treatment: Literal["yes", "no", "unknown"] | None = None
    threatened: Literal["yes", "no"] | None = None
    insurance: Literal["none", "private", "employer", "government_scheme", "unknown"] | None = None
    situation: (
        Literal["discharge_held", "emergency_refused", "records_refused", "overcharging", "other"] | None
    ) = None
    patient_name: str | None = None
    user_name: str | None = None
    relation: str | None = None
    bill_amount: int | float | None = None  # rupees
    incident_at: str | None = None  # may be typed by the user, so not parsed


class Source(BaseModel):
    chunk_id: str
    title: str
    section: str | None = None
    url: str
    checked_on: date


class Claim(BaseModel):
    id: str
    kind: Literal["right", "deadline", "eligibility"]
    text: LText
    quote: str
    hours: int | None = None  # only for a deadline
    source: Source


class PlanStep(BaseModel):
    id: str
    when: Literal["now", "today", "this_week"]
    text: LText
    claim_ids: list[str] = []
    done: bool = False


class DeskCard(BaseModel):
    id: str
    title: LText
    lines: list[LText]
    claim_ids: list[str] = []
    quote: str
    source: Source


class Rung(BaseModel):
    """One step of the escalation ladder."""

    id: str
    order: int
    who: LText
    how: LText
    move_up_when: LText
    phone: str | None = None
    url: str | None = None
    checked_on: date | None = None


class Draft(BaseModel):
    id: str
    to: str
    subject: str
    body: str
    claim_ids: list[str] = []


class Action(BaseModel):
    """A button the agent offers. Nothing runs until the user taps."""

    id: str
    type: Literal["start_timer", "call", "open_link", "share_draft"]
    label: LText
    payload: dict[str, Any] = {}  # depends on type


class AgentStep(BaseModel):
    """One line of the log shown on the case. The summary holds no source text or names."""

    id: str
    at: AwareDatetime
    tool: Literal["search_sources", "ask_user", "update_case", "check", "draft"]
    summary: str
    ok: bool


class Timer(BaseModel):
    id: str
    action_id: str
    started_at: AwareDatetime
    due_at: AwareDatetime
    text: LText
    state: Literal["running", "fired", "stopped"]


class TimelineEvent(BaseModel):
    id: str
    at: AwareDatetime
    type: Literal["note", "staff_reply", "photo", "approval", "timer", "system"]
    text: str = ""
    staff_name: str | None = None
    photo_id: str | None = None
    attachment_id: str | None = None


class Message(BaseModel):
    at: AwareDatetime
    role: Role
    text: str


class CaseFile(BaseModel):
    """One case, owned by the app."""

    model_config = ConfigDict(extra="allow", serialize_by_alias=True)

    schema_version: int = Field(1, alias="schema")
    case_id: str
    title: str = ""
    created_at: AwareDatetime
    facts: Facts = Facts()
    claims: list[Claim] = []
    plan: list[PlanStep] = []
    desk_cards: list[DeskCard] = []
    ladder: list[Rung] = []
    drafts: list[Draft] = []
    timers: list[Timer] = []
    timeline: list[TimelineEvent] = []
    messages: list[Message] = []
    agent_steps: list[AgentStep] = []


# --- POST /agent


class CaseContext(BaseModel):
    facts: Facts = Facts()
    claims: list[Claim] = Field([], max_length=30)
    plan: list[PlanStep] = Field([], max_length=30)
    timeline: list[TimelineEvent] = Field([], max_length=20)

    def names(self) -> list[str]:
        """The names on file: the patient, the user and staff. They are kept from the model."""
        names = (self.facts.patient_name, self.facts.user_name, *(e.staff_name for e in self.timeline))
        return [name for name in names if name]

    @model_validator(mode="after")
    def _names_are_short(self):
        if any(len(name) > MAX_NAME for name in self.names()):
            raise ValueError(f"A name is over {MAX_NAME} characters")
        return self


class HistoryItem(BaseModel):
    role: Role
    text: str = Field(max_length=4000)


class AgentRequest(BaseModel):
    language: Literal["en", "hi"]
    consent: bool = False  # the route refuses a turn without it
    message: str | None = Field(None, max_length=4000)
    document_text: str | None = Field(None, max_length=8000)
    case: CaseContext = CaseContext()
    history: list[HistoryItem] = Field([], max_length=20)


# --- The stream: one event per line


class StatusEvent(BaseModel):
    type: Literal["status"] = "status"
    stage: Literal["understanding", "searching", "checking", "writing"]


class FactsEvent(BaseModel):
    type: Literal["facts"] = "facts"
    patch: Facts

    @field_serializer("patch")
    def _changed_only(self, patch: Facts) -> dict:
        return patch.model_dump(exclude_none=True)


class Option(BaseModel):
    value: str
    label: LText


class Question(BaseModel):
    id: str
    field: str | None  # the Facts field the answer goes into; None: the answer is the next message
    text: LText
    options: list[Option] = []  # empty: the answer is typed


class QuestionEvent(Question):
    type: Literal["question"] = "question"


class ClaimEvent(BaseModel):
    type: Literal["claim"] = "claim"
    claim: Claim


class ClaimsRemovedEvent(BaseModel):
    type: Literal["claims_removed"] = "claims_removed"
    ids: list[str]


class UnconfirmedEvent(BaseModel):
    type: Literal["unconfirmed"] = "unconfirmed"
    topic: LText
    helpline_ids: list[Literal["emergency", "ambulance", "charity_beds", "pmjay", "consumer", "insurance"]]


class PlanEvent(BaseModel):
    type: Literal["plan"] = "plan"
    steps: list[PlanStep]


class DeskCardEvent(BaseModel):
    type: Literal["desk_card"] = "desk_card"
    card: DeskCard


class LadderEvent(BaseModel):
    type: Literal["ladder"] = "ladder"
    rungs: list[Rung]


class DraftEvent(BaseModel):
    type: Literal["draft"] = "draft"
    draft: Draft


class ActionEvent(BaseModel):
    type: Literal["action"] = "action"
    action: Action


class MessageEvent(BaseModel):
    type: Literal["message"] = "message"
    text: LText


class StepEvent(BaseModel):
    type: Literal["step"] = "step"
    step: AgentStep


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    code: Literal["model_unavailable", "internal"]


class DoneEvent(BaseModel):
    type: Literal["done"] = "done"
    reason: Literal["complete", "needs_answer", "step_limit", "error"]


Event = Annotated[
    Union[
        StatusEvent, FactsEvent, QuestionEvent, ClaimEvent, ClaimsRemovedEvent, UnconfirmedEvent, PlanEvent,
        DeskCardEvent, LadderEvent, DraftEvent, ActionEvent, MessageEvent, StepEvent, ErrorEvent, DoneEvent,
    ],
    Field(discriminator="type"),
]


def to_line(event: Event) -> bytes:
    """The event as one NDJSON line."""
    return event.model_dump_json().encode() + b"\n"
