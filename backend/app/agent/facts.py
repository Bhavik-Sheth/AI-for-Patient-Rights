"""The facts the server insists on, whatever the model thinks (AG-1). The wording is fixed."""
from app.agent.contract import Facts, LText, Option, Question

# Besides the state, which every rule depends on
_REQUIRED = {
    "discharge_held": ("hospital_name", "hospital_type", "fit_to_leave", "insurance"),
    "emergency_refused": ("hospital_type",),
    "records_refused": ("hospital_name", "hospital_type"),
    "overcharging": ("hospital_name", "hospital_type"),
    "other": ("hospital_type",),
}


def _question(field: str, en: str, hi: str, *options: tuple[str, str, str]) -> Question:
    return Question(
        id=f"q-{field}",
        field=field,
        text=LText(en=en, hi=hi),
        options=[Option(value=value, label=LText(en=en, hi=hi)) for value, en, hi in options],
    )


# The app adds its own "I don't know" to every question
_QUESTIONS = {q.field: q for q in (
    _question(
        "state_code", "Which state is the hospital in?", "अस्पताल किस राज्य में है?",
        ("MH", "Maharashtra", "महाराष्ट्र"), ("other", "Another state", "कोई और राज्य"),
    ),
    _question("hospital_name", "What is the hospital called?", "अस्पताल का नाम क्या है?"),
    _question(
        "hospital_type", "What kind of hospital is it?", "यह किस तरह का अस्पताल है?",
        ("private", "Private", "निजी"), ("government", "Government", "सरकारी"),
        ("charitable", "Charitable trust", "धर्मार्थ ट्रस्ट"),
    ),
    _question(
        "fit_to_leave", "Has the doctor said the patient can go home?",
        "क्या डॉक्टर ने कहा है कि मरीज़ घर जा सकता है?",
        ("yes", "Yes", "हाँ"), ("no", "No", "नहीं"),
    ),
    _question(
        "insurance", "Is there any health insurance?", "क्या कोई स्वास्थ्य बीमा है?",
        ("none", "No insurance", "बीमा नहीं"), ("private", "Private policy", "निजी पॉलिसी"),
        ("employer", "Through work", "नौकरी की तरफ़ से"),
        ("government_scheme", "Government scheme", "सरकारी योजना"),
    ),
)}


def missing_questions(facts: Facts) -> list[Question]:
    """What still has to be asked. "unknown" is an answer, so it is not asked again."""
    fields = ("state_code", *_REQUIRED[facts.situation or "other"])
    return [_QUESTIONS[field] for field in fields if not getattr(facts, field)]
