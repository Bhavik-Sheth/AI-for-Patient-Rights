"""Questions, desk card, ladder, draft and timers. All pure; every source here is made up."""
import uuid
from datetime import date

import pytest

from app.agent.contract import Claim, Facts, LText, Source, TimelineEvent
from app.agent.facts import missing_questions
from app.agent.outputs import desk_card, draft, ladder, timer_actions

SOURCE = Source(
    chunk_id="c-1", title="Made-up Rules", section="1", url="https://example.org/rules.pdf#page=3",
    checked_on=date(2026, 12, 29),
)
QUOTE = "A patient shall not be held back for unpaid made-up dues."


def claim(claim_id="k1", kind="right", hours=None, hi="बिल के लिए रोक नहीं सकते।", quote=QUOTE):
    return Claim(
        id=claim_id, kind=kind, text=LText(en="They cannot keep you for the bill.", hi=hi), quote=quote,
        hours=hours, source=SOURCE,
    )


def lead(**facts):
    return Facts(**{"state_code": "MH", "situation": "discharge_held", **facts})


def asked(facts):
    return [q.field for q in missing_questions(facts)]


# --- required facts ------------------------------------------------------------

def test_the_lead_story_asks_exactly_the_four_facts():
    assert asked(lead()) == ["hospital_name", "hospital_type", "fit_to_leave", "insurance"]


def test_a_fact_already_set_or_not_known_is_not_asked_again():
    facts = lead(hospital_name="Made-up Hospital", hospital_type="unknown", fit_to_leave="unknown")

    assert asked(facts) == ["insurance"]


@pytest.mark.parametrize(
    "situation,fields",
    [
        ("emergency_refused", ["hospital_type"]),
        ("records_refused", ["hospital_name", "hospital_type"]),
        ("overcharging", ["hospital_name", "hospital_type"]),
        ("other", ["hospital_type"]),
        (None, ["hospital_type"]),
    ],
)
def test_each_situation_asks_only_what_changes_the_answer(situation, fields):
    assert asked(Facts(situation=situation)) == ["state_code", *fields]


def test_questions_are_in_both_languages_and_offer_the_contracts_values():
    questions = {q.field: q for q in missing_questions(Facts(situation="discharge_held"))}

    assert all(q.text.en and q.text.hi and q.id == f"q-{q.field}" for q in questions.values())
    assert questions["hospital_name"].options == []  # typed
    values = {field: [o.value for o in q.options] for field, q in questions.items()}
    assert values["state_code"] == ["MH", "other"]
    assert values["hospital_type"] == ["private", "government", "charitable"]  # the app adds "I don't know"
    assert values["fit_to_leave"] == ["yes", "no"]
    assert values["insurance"] == ["none", "private", "employer", "government_scheme"]


# --- desk card -----------------------------------------------------------------

@pytest.mark.parametrize("claims", [[], [claim(kind="deadline", hours=24)], [claim(kind="eligibility")]])
def test_no_checked_right_gives_no_card(claims):
    assert desk_card(lead(), claims) is None


def test_the_card_shows_the_checked_rights_and_says_the_bill_is_still_owed():
    card = desk_card(lead(), [claim("k0", kind="deadline", hours=24), claim("k1")])

    assert [line.en for line in card.lines] == [
        "They cannot keep you for the bill.",
        "The bill is still owed; we will settle it separately.",
    ]
    assert (card.claim_ids, card.quote, card.source) == (["k1"], QUOTE, SOURCE)
    assert card.title.en and card.title.hi


def test_only_a_held_discharge_mentions_the_bill():
    card = desk_card(Facts(situation="records_refused"), [claim()])

    assert len(card.lines) == 1


def test_a_card_line_has_no_hindi_when_its_claim_has_none():
    card = desk_card(lead(), [claim(hi=None)])

    assert card.lines[0].hi is None
    assert card.lines[1].hi  # the fixed line


def test_the_card_keeps_its_id():
    assert desk_card(lead(), [claim("k1")]).id == desk_card(Facts(situation="other"), [claim("k2")]).id


# --- ladder --------------------------------------------------------------------

def who(rungs):
    return [r.who.en for r in rungs]


def test_the_ladder_in_order():
    rungs = ladder(lead(hospital_type="private"))

    assert who(rungs) == [
        "Hospital grievance cell", "Local supervising authority", "Medical council", "Consumer commission",
    ]
    assert [r.order for r in rungs] == [1, 2, 3, 4]
    assert all(r.how.en and r.how.hi and r.move_up_when.en and r.move_up_when.hi for r in rungs)


def test_threats_put_112_first():
    rungs = ladder(lead(threatened="yes"))

    assert "112" in rungs[0].who.en
    assert [r.order for r in rungs] == [1, 2, 3, 4, 5]
    assert "112" not in " ".join(who(ladder(lead(threatened="no"))))


def test_a_number_or_link_is_only_given_with_the_day_it_was_checked():
    rungs = ladder(lead(threatened="yes"))

    assert (rungs[0].phone, rungs[0].url, rungs[0].checked_on) == (
        "112", "https://112.gov.in/features", date(2026, 12, 31),
    )
    assert all((r.phone, r.url, r.checked_on) == (None, None, None) for r in rungs[1:])


def test_no_rung_states_a_time_limit():
    for rung in ladder(lead(threatened="yes")):
        words = " ".join([rung.who.en, rung.how.en, rung.move_up_when.en])
        assert not any(unit in words for unit in ("hour", " day", "week", "month", "year"))


@pytest.mark.parametrize(
    "facts",
    [lead(hospital_type="government"), Facts(state_code="other", hospital_type="private")],
    ids=["government hospital", "another state"],
)
def test_the_maharashtra_nursing_home_authority_is_only_listed_where_it_applies(facts):
    assert "Local supervising authority" not in who(ladder(facts))


def test_a_government_hospital_is_not_sent_to_the_consumer_commission():
    rungs = ladder(lead(hospital_type="government"))

    assert who(rungs) == ["Hospital grievance cell", "Medical council"]
    assert rungs[-1].move_up_when.en == "This is the last step on this list"


@pytest.mark.parametrize("hospital_type", ["private", "charitable", "unknown", None])
def test_the_consumer_commission_rung_states_no_rule_about_what_it_takes(hospital_type):
    rung = ladder(lead(hospital_type=hospital_type))[-1]

    assert rung.who.en == "Consumer commission"
    assert "ask whether it takes" in rung.how.en and "does not" not in rung.how.en
    assert "पूछें" in rung.how.hi and "मुफ़्त" not in rung.how.hi


def test_rungs_keep_their_ids_when_the_ladder_changes():
    ids = {r.who.en: r.id for r in ladder(lead())}
    later = {r.who.en: r.id for r in ladder(lead(threatened="yes", hospital_type="government"))}

    assert len(set(later.values())) == len(later)
    assert all(later[name] == ids[name] for name in later if name in ids)


# --- draft ---------------------------------------------------------------------

def staff_reply(text="Pay first.", staff_name="Desk staff", at="2026-12-29T08:35:00Z", kind="staff_reply"):
    return TimelineEvent(id=str(uuid.uuid4()), at=at, type=kind, text=text, staff_name=staff_name)


def test_the_draft_has_hospital_dates_facts_replies_and_the_quoted_rule():
    facts = lead(
        hospital_name="Made-up Hospital", city="Pune", patient_name="Test Patient", user_name="Test Writer",
        relation="daughter", fit_to_leave="yes", bill_amount=1500000.0, incident_at="2026-12-28T04:30:00Z",
        threatened="yes", under_treatment="no",
    )
    timeline = [
        staff_reply("Come tomorrow.", None, "2026-12-30T10:00:00+05:30"),
        staff_reply(),
        staff_reply("A private note.", kind="note"),
    ]

    result = draft(facts, [claim()], timeline)

    assert result.to == "The Medical Superintendent, Made-up Hospital"
    assert result.subject == "Patient held back over an unpaid bill"
    for words in (
        "Made-up Hospital, Pune", "Test Patient", "Test Writer", "daughter", "1500000",
        "28 Dec 2026, 10:00 IST",
        "29 Dec 2026, 14:05 IST, Desk staff: Pay first.",
        "30 Dec 2026, 10:00 IST, [blank]: Come tomorrow.",
        f'"{QUOTE}"', "Made-up Rules", "https://example.org/rules.pdf#page=3", "2026-12-29",
        "A doctor has said the patient can go home: Yes", "threats or force",
    ):
        assert words in result.body
    assert result.body.index("29 Dec") < result.body.index("30 Dec")
    assert "private note" not in result.body
    assert result.claim_ids == ["k1"]


def test_a_missing_fact_is_a_visible_blank():
    result = draft(lead(hospital_name="unknown", user_name="", incident_at="unknown"), [], [])

    assert result.to == "The Medical Superintendent, [blank]"
    for line in (
        "Patient's name: [blank]", "My name: [blank]", "My relation to the patient: [blank]",
        "Hospital: [blank]", "When it happened: [blank]", "Bill amount (rupees): [blank]",
        "A doctor has said the patient can go home: [blank]",
    ):
        assert line in result.body
    assert "unknown" not in result.body


def test_a_time_typed_in_words_is_kept_as_typed():
    assert "When it happened: last Tuesday night" in draft(lead(incident_at="last Tuesday night"), [], []).body


def test_a_patient_not_fit_to_leave_is_not_asked_to_be_let_go_today():
    facts = lead(fit_to_leave="no")

    result = draft(facts, [claim()], [])
    card = desk_card(facts, [claim()])

    assert "today" not in result.body
    assert "Please allow the patient to leave" not in result.body
    assert "A doctor has said the patient can go home: No" in result.body
    assert "go home" not in card.title.en
    assert card.lines[-1].en == "The bill is still owed; we will settle it separately."


def test_a_patient_who_may_be_fit_is_still_asked_to_be_let_go():
    facts = lead(fit_to_leave="yes")

    assert "Please allow the patient to leave today." in draft(facts, [], []).body
    assert desk_card(facts, [claim()]).title.en == "Please let the patient go home"


def test_without_a_claim_the_draft_quotes_no_rule():
    result = draft(lead(), [], [])

    assert result.claim_ids == []
    assert "rule" not in result.body.lower()


def test_a_draft_keeps_its_id_from_turn_to_turn():
    first = draft(Facts(), [], [])
    later = draft(lead(hospital_name="Made-up Hospital"), [claim()], [staff_reply()])

    assert first.id == later.id
    uuid.UUID(first.id)


@pytest.mark.parametrize(
    "situation", ["discharge_held", "emergency_refused", "records_refused", "overcharging", "other", None]
)
def test_every_situation_has_a_draft(situation):
    result = draft(Facts(situation=situation), [], [])

    assert result.subject and "Please reply in writing." in result.body
    assert desk_card(Facts(situation=situation), [claim()]).title.en


# --- timers --------------------------------------------------------------------

def test_each_deadline_offers_one_timer():
    [action] = timer_actions([claim("k1"), claim("k2", kind="deadline", hours=24)])

    assert action.type == "start_timer"
    assert action.label.en == "Start the 24-hour timer"
    assert action.payload["ask_start"]["en"] and action.payload["ask_start"]["hi"]
    assert action.payload["then"]["en"] and action.payload["then"]["hi"]
    assert {k: action.payload[k] for k in ("basis", "claim_id", "hours")} == {
        "basis": "legal", "claim_id": "k2", "hours": 24,
    }


def test_a_long_limit_is_named_in_days():
    [action] = timer_actions([claim(kind="deadline", hours=720)])

    assert action.label.en == "Start the 30-day timer"


@pytest.mark.parametrize("hours", [721, 8760, 17520])
def test_a_limit_counted_from_an_earlier_event_offers_no_timer(hours):
    assert timer_actions([claim(kind="deadline", hours=hours)]) == []


@pytest.mark.parametrize(
    "claims", [[claim()], [claim(kind="eligibility")], [claim(kind="right", hours=24)], [claim(kind="deadline")]]
)
def test_no_timer_without_a_deadline_in_hours(claims):
    assert timer_actions(claims) == []


def test_a_timer_offer_keeps_its_id_so_it_cannot_be_started_twice():
    deadline = claim(kind="deadline", hours=24)

    assert timer_actions([deadline])[0].id == timer_actions([deadline])[0].id


# --- Hindi ---------------------------------------------------------------------

@pytest.mark.parametrize("situation", ["discharge_held", "emergency_refused", "records_refused", "overcharging", "other"])
@pytest.mark.parametrize("fit", ["yes", "no", "unknown", None])
def test_a_hindi_draft_has_no_english_but_names_and_the_source(situation, fit):
    facts = Facts(situation=situation, fit_to_leave=fit, threatened="yes", under_treatment="yes", relation="Son")

    result = draft(facts, [claim()], [staff_reply()], "hi")

    text = " ".join([result.to, result.subject, result.body])
    for part in (QUOTE, SOURCE.title, SOURCE.url, "[blank]", staff_reply().text, staff_reply().staff_name):
        text = text.replace(part, "")
    assert not any("a" <= c.lower() <= "z" for c in text), text
    assert "बेटा" in result.body and "29 दिसंबर 2026 को जाँचा गया" in result.body


def test_the_hindi_draft_replaces_the_english_one_and_has_the_same_blanks():
    english, hindi = draft(lead(), [claim()], []), draft(lead(), [claim()], [], "hi")

    assert hindi.id == english.id and hindi.claim_ids == english.claim_ids
    assert hindi.body.count("[blank]") == english.body.count("[blank]")
