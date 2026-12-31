"""Swap personal details for placeholders before text goes to a language model, and back again."""
import re
from collections.abc import AsyncIterator, Sequence
from contextvars import ContextVar

# Names to redact from every model call made while one request is being answered,
# on top of the names the caller passes
request_names: ContextVar[tuple[str, ...]] = ContextVar("request_names", default=())

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Numbers never join across lines
_GAP = r"[ \t\xa0-]?"
# Marathi attaches suffixes to numbers and names ("9876543210ला"), so only ASCII ends them
_END = r"(?![A-Za-z0-9_])"
# Devanagari letters and vowel signs, without the full stop (danda) or digits
_DEVANAGARI = r"\u0900-\u0963\u0971-\u097F"
_DEVANAGARI_WORD = rf"[{_DEVANAGARI}\u200c\u200d]+"
# A capitalised word or an initial, but not a currency
_LATIN_WORD = r"(?!(?:Rs|INR)(?![A-Za-z]))[A-Z](?:[A-Za-z'’]+|\.)?"

_DATE = (
    r"(?:\d{1,2}[-/.]\d{1,2}[-/.](?:\d{4}|\d{2})|\d{4}[-/.]\d{1,2}[-/.]\d{1,2}"
    r"|\d{1,2}[-/. ]?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[-/. ]?(?:\d{4}|\d{2}))"
)
# The lookahead also covers a range such as 01/04/2026-31/03/2027
_NOT_AMOUNT_OR_DATE = (
    r"(?!(?:Rs|INR)(?![A-Za-z]))(?!\d{1,3},\d{2,3})"
    rf"(?!{_DATE}(?:[-–]{_DATE})?(?![A-Z0-9/-]))"
)
# Letters before a space, as in "MH 88231"
_SPACED_PREFIX = r"(?-i:[A-Z]{1,4})[ \t]+"
_ID_TOKEN = r"[A-Z0-9](?:[A-Z0-9_/.-]*[A-Z0-9])?"
_TOKEN_END = r"(?![A-Z0-9_]|[/.-][A-Z0-9])"
# A bare label also precedes amounts with paise and policy years such as 2026-27
_NOT_PAISE_OR_YEARS = rf"(?!(?:\d+\.\d{{1,2}}|(?:19|20)\d\d[-/](?:19|20)?\d\d){_TOKEN_END})"
# A number followed by one of these is a fact the model needs, not an ID
_UNITS = (
    r"(?:days?|hours?|hrs?|weeks?|months?|years?|yrs?|percent|%|rupees?|rs|inr|lakhs?|lacs?|crores?|cr|thousand)"
    r"(?![A-Za-z])"
    r"|(?:दिन|दिवस|तास|घंटे|महीने|महिने|साल|वर्ष|रुपये|रुपए|रुपया|लाख|हजार|करोड़|कोटी)"
    r"(?:(?:ां|ा|ं)?(?:त|नी|ने|चा|ची|चे|च्या|साठी|पर्यंत|नंतर)|ां|ों)?"
    rf"(?![{_DEVANAGARI}])"
)
# Only a quantity can take a unit: digits with no letters and at most one "/"
_QUANTITY = rf"[0-9_.-]*(?:/[0-9_.-]*)?(?<=[0-9]){_TOKEN_END}"
_ID_LENGTH = r"(?:[/.-]*\d){6}"
# A unit followed by a figure ("Rs 50000", "Days: 5") starts the next fact
_NOT_A_QUANTITY_WITH_UNIT = (
    rf"(?!(?!{_ID_LENGTH}){_QUANTITY}[ \t]*(?:{_UNITS}))"
    rf"(?!{_QUANTITY}[ \t]*(?:{_UNITS})(?![ \t.:]*\d))"
)

_LABEL = r"(?:\b(?:policy|claim|member|TPA)|पॉलिसी|क्लेम)"
_NUMBER_WORD = r"(?:(?:no|number|id)\b|क्रमांक|नंबर|संख्या)"
# "150000rupees", "FY2026-27" and "Dec-2026" have letters and digits but are not IDs
_NOT_JOINED_UNIT_OR_YEAR = (
    rf"(?![0-9.]+(?:{_UNITS}){_TOKEN_END})"
    r"(?!(?:FY|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[-/.]?(?:19|20)\d\d"
    rf"(?:[-/](?:19|20)?\d\d)?{_TOKEN_END})"
)

_TITLE = r"(?i:mr|mrs|ms|miss|master|dr|smt|shri|sri|shrimati|kum|kumari)"
_DEVANAGARI_TITLE = r"(?:श्रीमती|श्री|डॉ|सौ|कु)"
_LINE_BREAK = r"[ \t]*\r?\n[ \t]*"


def _second_title(title: str) -> str:
    """The bracketed title in "Dr. (Mrs.) Sunita Patil"."""
    return rf"\.?[ \t]*\({title}\.?\)"


# Each pattern's "v" group is the span that gets replaced.
_PATTERNS = [
    ("EMAIL", re.compile(r"(?P<v>[\w.+-]{1,64}@[\w-]+(?:\.[\w-]+)+)", re.ASCII)),
    # Policy, claim and member numbers after an explicit label ("claim no", "UHID")
    ("ID", re.compile(
        r"(?:\b(?:policy|claim|member|TPA)[ \t]*(?:no|number|id)\b"
        r"|\bUHID(?:[ \t]*(?:no|number|id))?(?![A-Za-z])"
        r"|(?:पॉलिसी|क्लेम)[ \t]*(?:क्रमांक|नंबर|संख्या))"
        r"(?:\s+(?:is|was)\b)?[\s.:#-]*"
        rf"(?P<v>(?=[A-Z0-9]){_NOT_AMOUNT_OR_DATE}(?:{_SPACED_PREFIX})?(?=[A-Z0-9_/.-]{{0,40}}\d){_ID_TOKEN})",
        re.IGNORECASE,
    )),
    # A bare "claim:" is often followed by ordinary facts, so the value must look like an ID
    # (a letter before a digit, a "/", or 6+ digits) and be on the same line. The same goes for a
    # label with other words before the "no", as in "Policy HDFC-ERGO no. 2828100456"
    ("ID", re.compile(
        rf"{_LABEL}(?:[ \t]*[:#]|(?:[ \t]+\S{{1,30}}){{1,2}}[ \t]+{_NUMBER_WORD}(?:[ \t]+is\b)?)[ \t.:#-]*"
        rf"(?P<v>(?=[A-Z0-9]){_NOT_AMOUNT_OR_DATE}{_NOT_PAISE_OR_YEARS}{_NOT_A_QUANTITY_WITH_UNIT}"
        rf"(?:{_SPACED_PREFIX}(?=(?:[/.-]*\d){{4}})"
        r"|(?=[0-9_/.-]*[A-Z][A-Z_/.-]*\d|[A-Z0-9_.-]*/[A-Z0-9_/.-]*?\d|(?:[A-Z_/.-]*\d){6}))"
        rf"{_ID_TOKEN})"
        rf"{_TOKEN_END}(?![ \t]*/-)",
        re.IGNORECASE,
    )),
    # With only a space after the label, the value must clearly be an ID: letters and 4+ digits,
    # two or more slashes, or 8+ digits
    ("ID", re.compile(
        rf"{_LABEL}[ \t]+"
        rf"(?P<v>(?=[A-Z0-9]){_NOT_AMOUNT_OR_DATE}{_NOT_PAISE_OR_YEARS}{_NOT_A_QUANTITY_WITH_UNIT}"
        rf"{_NOT_JOINED_UNIT_OR_YEAR}"
        r"(?:(?=[0-9_/.-]*[A-Z])(?=(?:[A-Z_/.-]*\d){4})"
        r"|(?=(?:[A-Z0-9_.-]*/){2}[A-Z0-9_/.-]*\d)|(?=(?:[/.-]*\d){8}))"
        rf"{_ID_TOKEN})"
        rf"{_TOKEN_END}(?![ \t]*/-)",
        re.IGNORECASE,
    )),
    # Indian mobile numbers, as 5-5 or 3-3-4
    ("PHONE", re.compile(
        rf"(?<![A-Za-z0-9_+])(?P<v>(?:(?:\+91|91|0){_GAP})?[6-9]"
        rf"(?:\d{{4}}{_GAP}\d{{5}}|\d{{2}}{_GAP}\d{{3}}{_GAP}\d{{4}})){_END}"
    )),
    # Landlines: an area code of 2 to 4 digits, a separator, and 10 digits in all
    ("PHONE", re.compile(
        rf"(?<![A-Za-z0-9_+])(?P<v>(?:\+91{_GAP}|0)"
        rf"(?:\d{{2}}[ -]\d{{4}}{_GAP}\d{{4}}|\d{{3}}[ -]\d{{3}}{_GAP}\d{{4}}|\d{{4}}[ -]\d{{3}}{_GAP}\d{{3}})){_END}"
    )),
    # Aadhaar
    ("ID", re.compile(rf"(?<![A-Za-z0-9_])(?P<v>\d{{4}}{_GAP}\d{{4}}{_GAP}\d{{4}}){_END}")),
    # Names that follow a title, on the same line or the next. These are lookaheads so that every
    # title is tried, even one inside another match: "Dr. Mrs. Sunita Patil", "MS\nDr. Anil Sharma"
    *(("NAME", re.compile(
        rf"(?=\b{_TITLE}{gap}(?P<v>{_LATIN_WORD}(?:(?:[ \t]+|(?<=\.)){_LATIN_WORD}){{0,3}}))"
    )) for gap in (
        rf"(?:(?:\.|{_second_title(_TITLE)})[ \t]*|[ \t]+)",
        rf"(?:\.|{_second_title(_TITLE)})?{_LINE_BREAK}",
    )),
    # "सौ" and "कु" need their dot: "सौ" alone means a hundred
    *(("NAME", re.compile(
        rf"(?=(?<![{_DEVANAGARI}]){title}(?P<v>{_DEVANAGARI_WORD}(?:[ \t]+{_DEVANAGARI_WORD})?))"
    )) for title in (
        rf"(?:{_DEVANAGARI_TITLE}(?:\.|{_second_title(_DEVANAGARI_TITLE)})[ \t]*|(?:श्रीमती|श्री|डॉ)[ \t]+)",
        rf"(?:{_DEVANAGARI_TITLE}(?:\.|{_second_title(_DEVANAGARI_TITLE)})|(?:श्रीमती|श्री|डॉ)){_LINE_BREAK}",
    )),
]

_MAX_NAME_PARTS = 8  # of each known name, tried on their own

_PLACEHOLDER = re.compile(r"<(?:PHONE|EMAIL|ID|NAME)_\d+>")
# A tail that could still turn into a placeholder once the next chunk arrives
_PARTIAL_PLACEHOLDER = re.compile(r"<[A-Z]*_?\d*\Z")


def redact(texts: Sequence[str], names: Sequence[str] = ()) -> tuple[list[str], dict[str, str]]:
    """Return the redacted texts and a placeholder -> original mapping shared by all of them."""
    # Each known name, and each part of it that is long enough to stand alone. Every one is a search
    # of the whole text, and names come from the request, so none is tried twice and parts are capped
    known = {}
    for name in names:
        parts = name.split()
        if parts:
            known.setdefault(" ".join(parts).lower(), r"\s+".join(map(re.escape, parts)))
        for part in [part for part in parts if len(part) >= 3][:_MAX_NAME_PARTS]:
            known.setdefault(part.lower(), re.escape(part))
    patterns = _PATTERNS + [
        ("NAME", re.compile(rf"(?<!\w)(?P<v>{name}){_END}", re.IGNORECASE))
        for name in known.values()
    ]
    placeholders: dict[str, str] = {}  # original -> placeholder
    counts: dict[str, int] = {}
    redacted = []

    for text in texts:
        # Same length as the original, so match positions carry over
        normalized = text.translate(_DEVANAGARI_DIGITS)
        # Non-breaking and thin spaces count as ordinary ones
        normalized = re.sub(r"[^\S\r\n]", " ", normalized)
        # Inside JSON a line break or tab is written \n, \r or \t, whose letter would hide what follows
        normalized = re.sub(r"\\[nrt]", "  ", normalized)
        spans = [
            (*match.span("v"), kind)
            for kind, pattern in patterns
            for match in pattern.finditer(normalized)
        ]

        # Merge overlaps so that no part of either match is left behind
        merged: list[list] = []
        for start, end, kind in sorted(spans, key=lambda s: (s[0], -s[1])):
            if merged and start < merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end, kind])

        parts, last = [], 0
        for start, end, kind in merged:
            original = text[start:end]
            if original not in placeholders:
                counts[kind] = counts.get(kind, 0) + 1
                placeholders[original] = f"<{kind}_{counts[kind]}>"
            parts += [text[last:start], placeholders[original]]
            last = end
        redacted.append("".join(parts) + text[last:])

    return redacted, {placeholder: original for original, placeholder in placeholders.items()}


def restore(text: str, mapping: dict[str, str]) -> str:
    return _PLACEHOLDER.sub(lambda m: mapping.get(m[0], m[0]), text)


async def restore_stream(chunks: AsyncIterator[str], mapping: dict[str, str]) -> AsyncIterator[str]:
    """Restore a streamed reply, holding back a placeholder that is split across chunks."""
    buffer = ""
    async for chunk in chunks:
        buffer += chunk
        partial = _PARTIAL_PLACEHOLDER.search(buffer)
        cut = partial.start() if partial else len(buffer)
        if cut:
            yield restore(buffer[:cut], mapping)
            buffer = buffer[cut:]
    if buffer:
        yield buffer
