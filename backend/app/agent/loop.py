"""One turn of the case agent (AG-1, AG-4 to AG-8).

The model only proposes: code decides which facts must be asked, checks every text the model wrote
before it is shown, and builds the card, ladder, draft and timers.
"""
import asyncio
import json
import logging
import re
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Iterable, Sequence
from datetime import datetime, timezone
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, StringConstraints, TypeAdapter, ValidationError, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import outputs
from app.agent.contract import (
    ActionEvent, AgentRequest, AgentStep, Claim, ClaimEvent, ClaimsRemovedEvent, DeskCardEvent, DoneEvent,
    DraftEvent, ErrorEvent, Event, Facts, FactsEvent, LadderEvent, LText, MessageEvent, PlanEvent, PlanStep,
    QuestionEvent, StatusEvent, StepEvent, UnconfirmedEvent,
)
from app.agent.facts import missing_questions
from app.agent.prompts import NOTHING_FOUND, RETRY, SYSTEM
from app.agent.verify import CheckResult, ProposedClaim, check, still_valid
from app.services.llm_service import LLMUnavailable, llm_service
from app.services.retrieval.retrieval_service import retrieval_service
from app.services.retrieval.triple_path import NOT_CITABLE, ScoredChunk

logger = logging.getLogger(__name__)

MAX_STEPS = 6  # decisions in one turn
TURN_SECONDS = 60  # for all decisions and searches; the final check has its own limit
CALL_SECONDS = 45  # for one of them, so that the app, which gives up after 60 silent seconds, hears of it
CHECK_SECONDS = 40

# Characters of one string that reach the model. Case strings come from the request, with no limit of their own
_LONGEST = 500
_LONGEST_HISTORY = 1000
_LONGEST_PASSAGE = 3000
_LONGEST_QUERY = 300
_LONGEST_CLAIM = 1000  # one longer than this was not written here, so it is dropped

_MOST = 6  # claims, steps or topics taken from one reply


# --- what the model may decide

_NotEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class _Text(LText):
    en: _NotEmpty
    hi: Annotated[_NotEmpty, StringConstraints(pattern="[\u0900-\u097F]")]  # English here would be shown as Hindi


class _FactPatch(Facts):
    state_code: Annotated[str, StringConstraints(pattern="^([A-Z]{2}|other|unknown)$")] | None = None


class UpdateCase(BaseModel):
    action: Literal["update_case"]
    facts: _FactPatch


class AskUser(BaseModel):
    action: Literal["ask_user"]
    text: _Text


class SearchSources(BaseModel):
    action: Literal["search_sources"]
    query: _NotEmpty


class _NewClaim(BaseModel):
    id: str
    kind: Literal["right", "deadline", "eligibility"]
    text: _Text
    passage: int
    quote: str
    hours: int | None = None


class _NewStep(BaseModel):
    when: Literal["now", "today", "this_week"]
    text: _Text
    claims: list[str] = []


class Finish(BaseModel):
    action: Literal["finish"]
    claims: list[_NewClaim] = []
    steps: list[_NewStep] = []
    unconfirmed: list[_Text] = []
    message: _Text

    @field_validator("claims", "steps", "unconfirmed")
    @classmethod
    def _first_few(cls, items: list) -> list:
        return items[:_MOST]


Decision = Annotated[Union[UpdateCase, AskUser, SearchSources, Finish], Field(discriminator="action")]
_DECISION = TypeAdapter(Decision)


class InvalidDecision(Exception):
    """Two replies in a row were not a decision."""


async def decide(messages: list[dict], names: Sequence[str]) -> Decision:
    """The model's next action. The only function that knows how the model picks one."""
    raw = await llm_service.complete(messages, SYSTEM, json_mode=True, max_tokens=4096, names=names)
    try:
        return _DECISION.validate_json(raw)
    except ValidationError as e:
        problems = [f"{'.'.join(map(str, p['loc']))}: {p['msg']}" for p in e.errors()[:5]]
    retry = _data({"error": RETRY, "problems": _cut(problems)})
    raw = await llm_service.complete(
        [*messages, {"role": "assistant", "content": raw[:_LONGEST_HISTORY]}, retry],
        SYSTEM, json_mode=True, max_tokens=4096, names=names,
    )
    try:
        return _DECISION.validate_json(raw)
    except ValidationError:
        raise InvalidDecision from None  # the error repeats the reply


# --- fixed wording

_PARTIAL = LText(
    en="I ran out of time, so this answer is not complete. Please send your message again to go on.",
    hi="समय पूरा हो गया, इसलिए यह जवाब अधूरा है। आगे बढ़ने के लिए अपना संदेश फिर से भेजें।",
)
_LEFT_OUT = LText(
    en="I left out part of my answer because I could not confirm it from an official source.",
    hi="मैंने जवाब का कुछ हिस्सा नहीं दिखाया, क्योंकि सरकारी स्रोत से उसकी पुष्टि नहीं हो सकी।",
)
_TELL_MORE = LText(
    en="Can you tell me a little more about what happened?", hi="क्या आप थोड़ा और बता सकते हैं कि क्या हुआ?"
)
# Named by its kind only: the model's own words for it are what failed the check
_TOPICS = {
    "right": LText(en="What the hospital must do in this situation", hi="इस स्थिति में अस्पताल को क्या करना चाहिए"),
    "deadline": LText(en="How much time the hospital or office has", hi="अस्पताल या दफ़्तर के पास कितना समय है"),
    "eligibility": LText(en="Whether you can get this help", hi="आपको यह मदद मिल सकती है या नहीं"),
}
# Searched for when the user has typed nothing yet
_SITUATION_QUERIES = {
    "discharge_held": "patient not allowed to leave hospital because of an unpaid bill",
    "emergency_refused": "hospital refused emergency treatment",
    "records_refused": "hospital refused to give medical records",
    "overcharging": "hospital bill charges and rates",
    "other": "patient rights and complaints against a hospital",
}
_SUMMARIES = {
    "update_case": LText(en="Noted the facts you gave", hi="आपकी बताई बातें लिख लीं"),
    "ask_user": LText(en="Asked for what is still needed", hi="जो जानकारी बाकी है, वह पूछी"),
    "search_sources": LText(en="Searched the official sources", hi="सरकारी स्रोतों में खोजा"),
    "check": LText(
        en="Checked the answer against the official sources", hi="जवाब को सरकारी स्रोतों से मिलाकर जाँचा"
    ),
    "draft": LText(en="Wrote the complaint", hi="शिकायत लिखी"),
}
# Facts the model may only repeat as the user wrote them: nothing else checks them, and they go on the
# screen and into the complaint. Left out, they are asked for or stay a visible blank
_IN_THE_USERS_WORDS = ("city", "hospital_name", "patient_name", "user_name", "incident_at")
_LONGEST_FACT = 100


# --- the turn


async def run_turn(request: AgentRequest, db: AsyncSession) -> AsyncIterator[Event]:
    try:
        async for event in _Turn(request, db).run():
            yield event
    except LLMUnavailable:
        yield ErrorEvent(code="model_unavailable")
        yield DoneEvent(reason="error")


class _OutOfTime(Exception):
    pass


class _Turn:
    def __init__(self, request: AgentRequest, db: AsyncSession):
        self.request = request
        self.db = db
        self.facts = request.case.facts
        self.names = request.case.names()
        self.plan = request.case.plan
        # What the model calls them: "c1" for a claim from an earlier turn, a number for a passage
        self.confirmed: dict[str, Claim] = {}
        self.passages: dict[int, ScoredChunk] = {}
        self.searched = False
        self.messages: list[dict] = []
        self.deadline = time.monotonic() + TURN_SECONDS

    async def run(self) -> AsyncIterator[Event]:
        yield StatusEvent(stage="understanding")
        self.confirmed = {f"c{n}": claim for n, claim in enumerate(self.request.case.claims, 1)}
        async for event in self._drop_outdated_claims():
            yield event
        self.messages = [_data(self._case())]

        try:
            for _ in range(MAX_STEPS):
                await self.db.rollback()  # gives the connection back while the model works
                try:
                    decision = await self._in_time(decide(self.messages, self.names))
                except InvalidDecision:
                    if self.searched:
                        raise LLMUnavailable("No valid decision") from None
                    decision = self._own_search()

                if isinstance(decision, UpdateCase):
                    async for event in self._update(decision):
                        yield event
                # Whatever the model wants next, these come first
                questions = missing_questions(self.facts)
                if questions and not (isinstance(decision, AskUser) and self.facts.situation is None):
                    yield self._step("ask_user")
                    for question in questions:
                        yield QuestionEvent(**question.model_dump())
                    yield DoneEvent(reason="needs_answer")
                    return
                if isinstance(decision, UpdateCase):
                    continue

                if isinstance(decision, AskUser):
                    async for event in self._ask(decision):
                        yield event
                    return

                if isinstance(decision, Finish) and not self.searched and (decision.claims or not self.confirmed):
                    decision = self._own_search()
                if isinstance(decision, SearchSources):
                    yield StatusEvent(stage="searching")
                    yield self._step("search_sources", ok=await self._search(decision))
                    continue

                async for event in self._finish(decision):
                    yield event
                return
        except _OutOfTime:
            pass
        yield MessageEvent(text=_PARTIAL)
        for event in self._built():
            yield event
        yield DoneEvent(reason="step_limit")

    async def _in_time(self, work: Awaitable):
        left = self.deadline - time.monotonic()
        try:
            return await asyncio.wait_for(work, max(0, min(left, CALL_SECONDS)))
        except asyncio.TimeoutError:
            if left <= CALL_SECONDS:
                raise _OutOfTime from None
            raise LLMUnavailable("The model took too long") from None

    # --- facts and earlier claims

    async def _drop_outdated_claims(self) -> AsyncIterator[Event]:
        """Remove the claims that can no longer be cited or do not fit the facts, and the steps built on them."""
        sized = [c for c in self.confirmed.values() if len(c.text.en) + len(c.text.hi or "") <= _LONGEST_CLAIM]
        valid = {claim.id: claim for claim in await still_valid(self.db, sized, self.facts)}
        gone = [ref for ref, claim in self.confirmed.items() if claim.id not in valid]
        self.confirmed = {ref: valid.get(claim.id, claim) for ref, claim in self.confirmed.items()}
        async for event in self._remove(gone):
            yield event

    async def _remove(self, refs: list[str]) -> AsyncIterator[Event]:
        """Take back claims, with the steps of the plan that cite them."""
        gone = [self.confirmed.pop(ref).id for ref in refs]
        if not gone:
            return
        yield ClaimsRemovedEvent(ids=gone)
        kept = [step for step in self.plan if not set(gone) & set(step.claim_ids)]
        if len(kept) < len(self.plan):
            self.plan = kept
            yield PlanEvent(steps=kept)

    async def _update(self, decision: UpdateCase) -> AsyncIterator[Event]:
        known = self.facts.model_dump()
        patch = {
            field: value for field, value in decision.facts.model_dump(exclude_none=True).items()
            # Only the user's own tap may answer a question with "unknown": here it would stop it being asked
            if value not in ("", "unknown", known[field]) and self._may_save(field, value)
        }
        self._remember(decision)
        if patch:
            self.facts = self.facts.model_copy(update=patch)
            # A name learned in this turn is kept from the model from now on
            self.names = [*self.names, *(patch[f] for f in ("patient_name", "user_name") if f in patch)]
            yield FactsEvent(patch=Facts(**patch))
        yield self._step("update_case")
        async for event in self._drop_outdated_claims():
            yield event
        self.messages.append(_data({"facts": self._facts(), "confirmed_claims": self._claims()}))

    def _may_save(self, field: str, value) -> bool:
        if field == "relation":
            return value.strip().lower() in outputs.RELATIONS
        if field not in (*_IN_THE_USERS_WORDS, "bill_amount"):
            return True  # one of a few fixed values
        said = [
            self.request.message, self.request.document_text,
            *(h.text for h in self.request.history if h.role == "user"),
            *(e.text for e in self.request.case.timeline),
        ]
        if field == "bill_amount":
            return any(float(value) in _numbers(text) for text in said if text)
        return len(value) <= _LONGEST_FACT and any(_plain(value) in _plain(text) for text in said if text)

    async def _ask(self, decision: AskUser) -> AsyncIterator[Event]:
        yield StatusEvent(stage="checking")
        result = await self._check([], {"question": decision.text})
        text = decision.text if "question" in result.ok_texts else _TELL_MORE
        yield self._step("ask_user")
        yield QuestionEvent(id="q-more", field=None, text=text)
        yield DoneEvent(reason="needs_answer")

    # --- search

    def _own_search(self) -> SearchSources:
        """A search on what the user said last."""
        said = [self.request.message, *(h.text for h in reversed(self.request.history) if h.role == "user")]
        query = next((text for text in said if text and text.strip()), None)
        return SearchSources(
            action="search_sources", query=query or _SITUATION_QUERIES[self.facts.situation or "other"]
        )

    async def _search(self, decision: SearchSources) -> bool:
        """Show the model what the sources say. False if nothing usable was found."""
        self.searched = True
        query = decision.query[:_LONGEST_QUERY]
        self._remember(SearchSources(action="search_sources", query=query))
        found = await self._in_time(retrieval_service.retrieve_full(
            query, self.facts.state_code, self.db, names=self.names,
            hospital_type=self.facts.hospital_type, allow_web=False, citable_only=True,
        ))
        known = {chunk.chunk_id: number for number, chunk in self.passages.items()}
        shown = []
        for chunk in found.chunks:
            if not _usable(chunk, self.facts):
                continue
            number = known.setdefault(chunk.chunk_id, len(known) + 1)
            self.passages[number] = chunk
            shown.append({
                "passage": number, "title": chunk.source_title, "section": chunk.section_ref,
                "text": (chunk.quote or "")[:_LONGEST_PASSAGE],
            })
        self.messages.append(_data({"passages": shown} if shown else {"passages": [], "note": NOTHING_FOUND}))
        return bool(shown)

    # --- the answer

    async def _finish(self, decision: Finish) -> AsyncIterator[Event]:
        yield StatusEvent(stage="checking")
        # Earlier claims come first, so that they keep their IDs
        used = {ref for step in decision.steps for ref in step.claims}
        earlier = {
            ref: ProposedClaim(
                kind=c.kind, text=c.text, chunk_id=c.source.chunk_id, quote=c.quote, hours=c.hours
            )
            for ref, c in self.confirmed.items()
            # The message does not say what it relies on, so a short list is sent whole
            if ref in used or len(self.confirmed) <= _MOST
        }
        new = {
            claim.id: ProposedClaim(
                kind=claim.kind, text=claim.text, quote=claim.quote, hours=claim.hours,
                chunk_id=self.passages[claim.passage].chunk_id if claim.passage in self.passages else "",
            )
            for claim in decision.claims
        }
        texts = {
            "message": decision.message,
            **{f"step{n}": step.text for n, step in enumerate(decision.steps)},
            **{f"topic{n}": topic for n, topic in enumerate(decision.unconfirmed)},
        }
        result = await self._check([*earlier.values(), *new.values()], texts)

        rejected = [ref for ref, claim in new.items() if any(claim is r for r in result.rejected)]
        yield self._step("check", ok=not rejected)
        if result.judged:  # no verdict at all is not a reason to take back what passed before
            refuted = [ref for ref, claim in earlier.items() if any(claim is r for r in result.rejected)]
            async for event in self._remove(refuted):
                yield event
        refs = {ref: claim.id for ref, claim in self.confirmed.items()}
        again = {_statement(p.chunk_id, p) for p in earlier.values()}
        current = {claim.id: claim for claim in self.confirmed.values()}
        for claim in result.claims:
            statement = _statement(claim.source.chunk_id, claim)
            if statement in again:
                continue  # the user has it already
            refs |= {
                ref: claim.id for ref, p in new.items()
                if ref not in rejected and _statement(p.chunk_id, p) == statement
            }
            current[claim.id] = claim
            yield ClaimEvent(claim=claim)
        self.confirmed = current

        topics = [topic for n, topic in enumerate(decision.unconfirmed) if f"topic{n}" in result.ok_texts]
        kinds = dict.fromkeys(new[ref].kind for ref in rejected)
        if len(topics) < len(decision.unconfirmed):
            kinds.setdefault("right")
        for topic in [*(_TOPICS[kind] for kind in kinds), *topics]:
            yield UnconfirmedEvent(topic=topic, helpline_ids=_helplines(self.facts))

        yield StatusEvent(stage="writing")
        steps = [
            # The claims it was found to rest on too, so that it goes when one of them does
            self._plan_step(step, [
                *(refs[ref] for ref in step.claims if ref in refs), *result.relies_on.get(f"step{n}", ())
            ])
            for n, step in enumerate(decision.steps)
            if f"step{n}" in result.ok_texts and not set(step.claims) & set(rejected)
        ]
        if steps:
            yield PlanEvent(steps=steps)
        yield MessageEvent(text=decision.message if "message" in result.ok_texts else _LEFT_OUT)
        for event in self._built():
            yield event
        yield DoneEvent(reason="complete")

    async def _check(self, claims: list[ProposedClaim], texts: dict[str, LText]) -> CheckResult:
        try:
            return await asyncio.wait_for(check(self.db, claims, texts, self.facts, self.names), CHECK_SECONDS)
        except asyncio.TimeoutError:
            logger.warning("Claim check took too long")
            return CheckResult([], claims, set())

    def _step(self, tool: str, ok: bool = True) -> StepEvent:
        """A line for the case log, in fixed words: a query or a fact could hold a name."""
        text = _SUMMARIES[tool]
        return StepEvent(step=AgentStep(
            id=str(uuid.uuid4()), at=datetime.now(timezone.utc), tool=tool, ok=ok,
            summary=text.hi if self.request.language == "hi" else text.en,
        ))

    def _plan_step(self, step: _NewStep, claim_ids: list[str]) -> PlanStep:
        """A step the plan already had keeps its ID and its tick."""
        old = next((s for s in self.plan if s.text.en == step.text.en), None)
        return PlanStep(
            id=old.id if old else str(uuid.uuid4()), when=step.when, text=step.text,
            claim_ids=list(dict.fromkeys(claim_ids)), done=bool(old and old.done),
        )

    def _built(self) -> Iterable[Event]:
        """What code makes from the facts and the claims that passed."""
        claims = list(self.confirmed.values())
        if card := outputs.desk_card(self.facts, claims):
            yield DeskCardEvent(card=card)
        yield LadderEvent(rungs=outputs.ladder(self.facts))
        yield self._step("draft")
        yield DraftEvent(draft=outputs.draft(
            self.facts, claims, self.request.case.timeline, self.request.language
        ))
        for action in outputs.timer_actions(claims):
            yield ActionEvent(action=action)

    # --- what the model sees

    def _remember(self, decision: BaseModel) -> None:
        self.messages.append({"role": "assistant", "content": decision.model_dump_json(exclude_none=True)})

    def _facts(self) -> dict:
        return _cut(self.facts.model_dump(exclude_none=True))

    def _claims(self) -> list[dict]:
        return [
            {"id": ref, "kind": c.kind, "text": c.text.en, "quote": c.quote[:_LONGEST_PASSAGE], "hours": c.hours}
            for ref, c in self.confirmed.items()
        ]

    def _case(self) -> dict:
        case = self.request.case
        return {
            "language": self.request.language,
            "facts": self._facts(),
            "confirmed_claims": self._claims(),
            "plan": _cut([{"when": s.when, "text": s.text.en, "done": s.done} for s in self.plan]),
            "timeline": _cut([
                e.model_dump(mode="json", include={"at", "type", "text", "staff_name"}, exclude_none=True)
                for e in case.timeline
            ]),
            "history": [{"role": h.role, "text": h.text[:_LONGEST_HISTORY]} for h in self.request.history],
            "document_text": self.request.document_text,
            "message": self.request.message,
        }


def _data(content: dict) -> dict:
    """A user message. JSON keeps what people and documents wrote apart from what we say."""
    return {"role": "user", "content": json.dumps(content, ensure_ascii=False)}


def _cut(value):
    """The same structure with every long string cut."""
    if isinstance(value, str):
        return value[:_LONGEST]
    if isinstance(value, list):
        return [_cut(item) for item in value]
    if isinstance(value, dict):
        return {key: _cut(item) for key, item in value.items()}
    return value


def _statement(chunk_id: str, claim: Claim | ProposedClaim) -> tuple:
    return chunk_id, claim.kind, claim.hours if claim.kind == "deadline" else None, claim.text.en


def _usable(chunk: ScoredChunk, facts: Facts) -> bool:
    """Whether a claim could cite it. A rule for another kind of hospital is not even shown to the model."""
    return bool(
        chunk.in_force
        and chunk.document_type not in NOT_CITABLE
        and chunk.state_code in ("ALL", facts.state_code)
        and (chunk.applies_to is None or facts.hospital_type in chunk.applies_to)
    )


def _plain(text: str) -> str:
    return " ".join(text.casefold().split())


def _numbers(text: str) -> set[float]:
    """Every number in it, "84,000" and "८४०००" included."""
    return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d)", "", text))}


def _helplines(facts: Facts) -> list[str]:
    """Who can answer what the sources did not."""
    ids = []
    if facts.threatened == "yes" or facts.situation == "emergency_refused":
        ids.append("emergency")
    if facts.situation == "emergency_refused":
        ids.append("ambulance")
    if facts.hospital_type == "charitable" and facts.state_code == "MH":
        ids.append("charity_beds")
    if facts.insurance == "government_scheme":
        ids.append("pmjay")
    if facts.insurance in ("private", "employer"):
        ids.append("insurance")
    if facts.hospital_type != "government":  # as in the ladder
        ids.append("consumer")
    return ids
