"""Desk card, escalation ladder, complaint draft and timers, built from facts and checked claims.

No model writes any of it. The only rights and time limits here are those in the claims passed in.
"""
import uuid
from datetime import date, datetime, timedelta, timezone

from app.agent.contract import Action, Claim, DeskCard, Draft, Facts, LText, Rung, TimelineEvent

BLANK = "[blank]"  # the app highlights it and warns before the draft is shared
_IST = timezone(timedelta(hours=5, minutes=30))


def _id(*parts: str) -> str:
    """The same thing keeps its ID from turn to turn, so the app replaces it."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, ":".join(("arogyaone", *parts))))


# --- desk card

_BILL_STILL_OWED = LText(
    en="The bill is still owed; we will settle it separately.",
    hi="बिल अभी बाकी है; हम उसे अलग से चुकाएँगे।",
)
# A request, not a statement of any right
_CARD_TITLES = {
    "discharge_held": LText(en="Please let the patient go home", hi="कृपया मरीज़ को घर जाने दें"),
    "emergency_refused": LText(en="Please give emergency care now", hi="कृपया तुरंत आपातकालीन इलाज करें"),
    "records_refused": LText(en="Please give us the medical records", hi="कृपया हमें मेडिकल रिकॉर्ड दें"),
    "overcharging": LText(en="Please explain the charges in the bill", hi="कृपया बिल के शुल्क समझाएँ"),
    "other": LText(en="Please read this", hi="कृपया इसे पढ़ें"),
}


def desk_card(facts: Facts, claims: list[Claim]) -> DeskCard | None:
    """The card to show at the desk. None without a checked right."""
    rights = [c for c in claims if c.kind == "right"]
    if not rights:
        return None
    situation = facts.situation or "other"
    bill = [_BILL_STILL_OWED] if situation == "discharge_held" else []
    # No asking to go home while the doctor says the patient is not fit to
    stays = situation == "discharge_held" and facts.fit_to_leave == "no"
    return DeskCard(
        id=_id("desk_card"),
        title=_CARD_TITLES["other" if stays else situation],
        lines=[c.text for c in rights] + bill,
        claim_ids=[c.id for c in rights],
        quote=rights[0].quote,
        source=rights[0].source,
    )


# --- escalation ladder

def _rung(key: str, who: tuple[str, str], how: tuple[str, str], move_up: tuple[str, str], **contact) -> dict:
    texts = {name: LText(en=en, hi=hi) for name, (en, hi) in
             (("who", who), ("how", how), ("move_up_when", move_up))}
    return {"id": _id("rung", key), **texts, **contact}


_EMERGENCY = _rung(
    "emergency",
    ("Emergency helpline 112", "आपातकालीन हेल्पलाइन 112"),
    ("Call 112 and say that staff are using threats or force",
     "112 पर फ़ोन करें और बताएँ कि स्टाफ़ धमकी या ज़बरदस्ती कर रहा है"),
    ("Once everyone is safe, take the complaint to the next step",
     "जब सब सुरक्षित हों, तब शिकायत अगले कदम पर ले जाएँ"),
    # As in the app's helpline list
    phone="112", url="https://112.gov.in/features", checked_on=date(2026, 12, 31),
)
_HOSPITAL_CELL = _rung(
    "hospital",
    ("Hospital grievance cell", "अस्पताल का शिकायत कक्ष"),
    ("Hand in a written complaint and ask for a signed copy", "लिखित शिकायत दें और हस्ताक्षर वाली कॉपी माँगें"),
    ("No answer, or the answer does not solve it", "जवाब न मिले, या जवाब से समस्या हल न हो"),
)
_SUPERVISING_AUTHORITY = _rung(
    "supervising_authority",
    ("Local supervising authority", "स्थानीय निगरानी प्राधिकरण"),
    ("Send the same complaint to the municipal or district health officer",
     "वही शिकायत नगर या ज़िला स्वास्थ्य अधिकारी को भेजें"),
    ("The problem is still not solved", "समस्या अब भी हल न हो"),
)
_MEDICAL_COUNCIL = _rung(
    "medical_council",
    ("Medical council", "मेडिकल काउंसिल"),
    ("If it is about a doctor's conduct, complain in writing", "अगर बात डॉक्टर के व्यवहार की है, तो लिखित शिकायत करें"),
    ("You also want money back or compensation", "आप पैसे वापस या मुआवज़ा भी चाहते हैं"),
)
_LAST_STEP = ("This is the last step on this list", "यह इस सूची का आख़िरी कदम है")
_CONSUMER_COMMISSION = _rung(
    "consumer_commission",
    ("Consumer commission", "उपभोक्ता आयोग"),
    ("Take the bills and written replies and ask about filing a complaint. "
     "It does not take complaints about services given free of charge",
     "बिल और लिखित जवाब लेकर जाएँ और शिकायत दर्ज करने के बारे में पूछें। "
     "यह मुफ़्त दी गई सेवाओं की शिकायत नहीं लेता"),
    _LAST_STEP,
)


def ladder(facts: Facts) -> list[Rung]:
    """Who to complain to, lowest step first. No time limits: those come only from claims."""
    # The authority is the one for Maharashtra nursing homes, whose Act leaves out government hospitals
    government = facts.hospital_type == "government"
    supervised = facts.state_code in (None, "MH") and not government
    # Government hospitals are not sent to the consumer commission, so the council is their last step
    council = _MEDICAL_COUNCIL
    if government:
        council = {**council, "move_up_when": LText(en=_LAST_STEP[0], hi=_LAST_STEP[1])}
    rungs = [
        *([_EMERGENCY] if facts.threatened == "yes" else []),
        _HOSPITAL_CELL,
        *([_SUPERVISING_AUTHORITY] if supervised else []),
        council,
        *([] if government else [_CONSUMER_COMMISSION]),
    ]
    return [Rung(order=order, **rung) for order, rung in enumerate(rungs, 1)]


# --- complaint draft

# Subject, what happened, what is asked for
_DRAFTS = {
    "discharge_held": (
        "Patient held back over an unpaid bill",
        "The hospital has not let the patient leave because the bill is unpaid.",
        "Please allow the patient to leave today. The bill is still owed and we will settle it separately.",
    ),
    "emergency_refused": (
        "Emergency care refused",
        "Emergency care was refused to the patient.",
        "Please give the emergency care the patient needs without delay.",
    ),
    "records_refused": (
        "Medical records not given",
        "My request for the patient's medical records was refused.",
        "Please give us copies of the patient's medical records.",
    ),
    "overcharging": (
        "Disputed charges in a hospital bill",
        "I dispute the charges in the patient's bill.",
        "Please explain each charge in the bill.",
    ),
    "other": (
        "Complaint about a patient's treatment",
        f"What happened: {BLANK}",
        "Please look into this.",
    ),
}


# Instead of asking to leave today, while the doctor says the patient is not fit to
_NOT_FIT_REQUEST = (
    "When the doctor says the patient can go home, please do not hold them back over the bill. "
    "The bill is still owed and we will settle it separately."
)


def _known(value: str | None) -> str:
    return value if value and value != "unknown" else BLANK


def _time(at: datetime) -> str:
    return at.astimezone(_IST).strftime("%d %b %Y, %H:%M IST")


def _incident_time(value: str | None) -> str:
    """A time with its offset is shown in Indian time; anything else stays as the user typed it."""
    try:
        at = datetime.fromisoformat(value or "")
    except ValueError:
        return _known(value)
    return _time(at) if at.tzinfo else value


def _fact_lines(facts: Facts, situation: str) -> list[str]:
    hospital = _known(facts.hospital_name)
    if _known(facts.city) != BLANK:
        hospital = f"{hospital}, {facts.city}"
    lines = [
        f"Patient's name: {_known(facts.patient_name)}",
        f"My name: {_known(facts.user_name)}",
        f"My relation to the patient: {_known(facts.relation)}",
        f"Hospital: {hospital}",
        f"When it happened: {_incident_time(facts.incident_at)}",
    ]
    if situation in ("discharge_held", "overcharging"):
        amount = facts.bill_amount
        if amount is not None and amount == int(amount):
            amount = int(amount)
        lines.append(f"Bill amount (rupees): {BLANK if amount is None else amount}")
    if situation == "discharge_held":
        fit = {"yes": "Yes", "no": "No"}.get(facts.fit_to_leave, BLANK)
        lines.append(f"A doctor has said the patient can go home: {fit}")
    if facts.threatened == "yes":
        lines.append("Hospital staff used threats or force.")
    if facts.under_treatment == "yes":
        lines.append("The patient is still under treatment.")
    return lines


def draft(facts: Facts, claims: list[Claim], timeline: list[TimelineEvent]) -> Draft:
    """A complaint to the hospital. A missing fact is a visible blank, never a guess."""
    situation = facts.situation or "other"
    subject, happened, request = _DRAFTS[situation]
    if situation == "discharge_held" and facts.fit_to_leave == "no":
        request = _NOT_FIT_REQUEST
    hospital = _known(facts.hospital_name)

    sections = [
        "To the Medical Superintendent,",
        happened,
        "\n".join(_fact_lines(facts, situation)),
    ]
    replies = sorted((e for e in timeline if e.type == "staff_reply"), key=lambda e: e.at)
    if replies:
        said = [f"- {_time(e.at)}, {_known(e.staff_name)}: {e.text or BLANK}" for e in replies]
        sections.append("\n".join(["What staff have said:", *said]))
    if claims:
        quoted = dict.fromkeys(  # one passage may back several claims
            f'"{c.quote}"\n({", ".join(filter(None, [c.source.title, c.source.section, c.source.url]))}, '
            f"checked on {c.source.checked_on})"
            for c in claims
        )
        sections.append("\n\n".join(["The rule I rely on:", *quoted]))
    sections += [f"{request} Please reply in writing.", f"{_known(facts.user_name)}\nDate: {BLANK}"]

    return Draft(
        id=_id("draft"),
        to=f"The Medical Superintendent, {hospital}",
        subject=subject,
        body="\n\n".join(sections),
        claim_ids=[c.id for c in claims],
    )


# --- timers

# 30 days. A longer limit runs from some earlier event, so a timer started now would end too late
_LONGEST_TIMER = 720
_ASK_START = LText(
    en="When did you make the complaint or request?", hi="आपने शिकायत या अनुरोध कब किया था?"
)
_WHEN_IT_ENDS = LText(
    en="Check for a reply. If there is none, go to the next step on the complaint list",
    hi="जवाब देखें। जवाब न मिले तो शिकायत सूची के अगले कदम पर जाएँ",
)


def timer_actions(claims: list[Claim]) -> list[Action]:
    """One timer offer for each checked deadline of 30 days or less."""
    actions = []
    for claim in claims:
        if claim.kind != "deadline" or not claim.hours or claim.hours > _LONGEST_TIMER:
            continue
        hours = claim.hours
        length, unit, unit_hi = (
            (hours // 24, "day", "दिन") if hours >= 48 and hours % 24 == 0 else (hours, "hour", "घंटे")
        )
        actions.append(Action(
            id=_id("start_timer", claim.id),
            type="start_timer",
            label=LText(en=f"Start the {length}-{unit} timer", hi=f"{length} {unit_hi} का टाइमर शुरू करें"),
            payload={
                "basis": "legal", "claim_id": claim.id, "hours": hours,
                "ask_start": _ASK_START.model_dump(), "then": _WHEN_IT_ENDS.model_dump(),
            },
        ))
    return actions
