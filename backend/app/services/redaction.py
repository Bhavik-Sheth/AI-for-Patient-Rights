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


_RELATION = (
    r"(?:father|mother|dad|mom|mum|husband|wife|son|daughter|brother|sister|uncle|aunt|cousin|nephew|niece|friend"
    r"|grand(?:father|mother|son|daughter)|(?:father|mother|brother|sister|son|daughter)-in-law)"
)
# Ordinary words that stand where a name could
_NOT_A_NAME = (
    r"(?!(?:is|was|has|had|not|no|and|or|the|a|an|in|at|on|to|for|from|of|he|she|they|we|it|his|her|my|our|who|will|can|cannot"
    r"|unknown|null|hospital|doctor|staff|patient|icu|ward|now|still|very|urgent|emergency|please|after|before|but|because"
    r"|name|held|being|unpaid|discharge|discharged|admitted|rights?|charter|care|safety|welfare|records?|services?)(?![A-Za-z]))"
)
_TYPED_NAME = rf"(?i:{_NOT_A_NAME}[a-z][a-z'’.]{{1,30}})"
_CAPITALISED = rf"(?i:{_NOT_A_NAME})[A-Z][a-z'’]{{1,30}}"
_DEVANAGARI_RELATION = (
    r"(?:पिताजी|पिता|पापा|माताजी|माता|माँ|मां|पति|पत्नी|बेटे|बेटा|बेटी|भाई|बहन|चाचा|चाची|मामा|मामी|दादा|दादी|नाना|नानी"
    r"|ससुर|सास|वडील|आई|मुलगा|मुलगी|मरीज़|मरीज|रुग्ण)"
)
_DEVANAGARI_NAME = (
    rf"(?!(?:को|ने|का|की|के|से|में|पर|है|हैं|था|थी|और|या|जी|तो|भी|नहीं|यह|वह|एक|कल|आज|अभी|बहुत|बिल|घर|अस्पताल|डॉक्टर|स्टाफ़|स्टाफ"
    rf"|आईसीयू|वार्ड|इलाज|छुट्टी|डिस्चार्ज|मरीज़|मरीज|पैसे|पैसा|पुलिस|नर्स|क्या|पता|आहे|नाही|अनजान|मालूम|परिवार|गंभीर|ऑपरेशन)(?![{_DEVANAGARI}]))"
    + _DEVANAGARI_WORD
)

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
    # A landline written as one number, or with its area code in brackets
    ("PHONE", re.compile(
        rf"(?<![A-Za-z0-9_+])(?P<v>0[1-8]\d{{9}}|\(0\d{{2,4}}\)[ -]?\d{{3,4}}{_GAP}\d{{3,4}}){_END}"
    )),
    # A number after a phone label, whatever its form
    ("PHONE", re.compile(
        r"(?:\b(?:phone|telephone|tel|landline|mobile|mob|contact)\b|फ़ोन|फोन|मोबाइल|दूरध्वनी)"
        rf"(?:[ \t]*(?:no|number|नंबर|क्रमांक)\b)?[ \t.:#-]*(?:is[ \t]+)?"
        rf"(?P<v>\+?\d(?:[ -]?\d){{6,13}}){_END}", re.IGNORECASE,
    )),
    # PAN, voter card, and the 14-digit health account
    ("ID", re.compile(
        r"(?<![A-Za-z0-9_])(?P<v>[A-Za-z]{5}\d{4}[A-Za-z]|[A-Z]{3}\d{7}|\d{2}-\d{4}-\d{4}-\d{4})" + _END
    )),
    # Hospital numbers of the patient: admission, in-patient, registration, record
    ("ID", re.compile(
        r"(?:\b(?:admission|IPD?|OPD|MRN?|MRD|CR|registration|regn?|patient|case[ \t]+paper|file|bed|receipt|bill|invoice"
        r"|passport|aadhaar|aadhar|PAN|ABHA)\.?[ \t]*(?:no|number|id|card)\b|\bMRN\b"
        r"|(?:भर्ती|दाखिला|पंजीकरण|नोंदणी|रजिस्ट्रेशन|मरीज़|मरीज|रुग्ण|बिल|आधार)[ \t]*(?:क्रमांक|नंबर|संख्या))"
        r"(?:[ \t]+(?:is|was)\b)?[ \t.:#-]*"
        rf"(?P<v>(?=[A-Z0-9_/.-]{{0,40}}\d)[A-Z0-9][A-Z0-9_/.-]{{0,40}}){_END}", re.IGNORECASE,
    )),
    ("DOB", re.compile(
        r"(?:\b(?:DOB|D\.O\.B\.?|date[ \t]+of[ \t]+birth|birth[ \t]*date|born(?:[ \t]+on)?)(?![A-Za-z])"
        r"|जन्म[ \t]*(?:तिथि|तारीख़|तारीख|दिनांक)|जन्मतिथि)"
        rf"(?:[ \t]+(?:is|was))?[ \t.:-]*(?P<v>{_DATE}|\d{{1,2}}(?:st|nd|rd|th)?[ \t]+[a-z]{{3,9}},?[ \t]+\d{{4}}"
        r"|[a-z]{3,9}[ \t]+\d{1,2}(?:st|nd|rd|th)?,?[ \t]+\d{4}"
        rf"|\d{{1,2}}[ \t]+{_DEVANAGARI_WORD}[ \t]+\d{{4}}){_END}", re.IGNORECASE,
    )),
    # An address after its label, to the end of the line, sentence or JSON string
    ("ADDRESS", re.compile(
        r"(?:\b(?:address|addr)\b(?:[ \t]+is\b|[ \t]*[:-])|\b(?:(?:residing|lives?|living|stays?|staying)[ \t]+at|resident[ \t]+of)\b"
        r"|\br/o\b|(?:पता|पत्ता)[ \t]*(?:[:-]|है))[ \t:-]*"
        r"(?P<v>[^\s\"][^\r\n\"]{2,200}?)(?=[ \t]{2}|[\r\n\"]|(?<=[^\W\d_]{3})\.(?:[ \t]|$)|[।;]|$)", re.IGNORECASE,
    )),
    # A house or street that gives itself away by its PIN code
    ("ADDRESS", re.compile(
        rf"(?i:\bpin(?:[ \t]*code)?|पिन(?:[ \t]*कोड)?)[ \t.:-]*(?P<v>[1-9]\d{{2}}{_GAP}\d{{3}}){_END}"
    )),
    # Names typed in a sentence, which nothing has put on file yet
    ("NAME", re.compile(
        r"(?i:\b(?:name(?:[ \t]+of[ \t]+(?:the[ \t]+)?(?:patient|hospital staff))?|naam)(?:[ \t]+is\b|[ \t]*[:=-])[ \t]*)"
        rf"(?P<v>{_TYPED_NAME}(?:[ \t]+{_TYPED_NAME}){{0,2}})"
    )),
    ("NAME", re.compile(
        rf"(?i:\b(?:my|our|the|his|her)[ \t]+{_RELATION}|\bpatient|\bI[ \t]+am|\bthis[ \t]+is|\bmyself)[ \t]*,?[ \t]*"
        rf"(?P<v>{_CAPITALISED}(?:[ \t]+{_CAPITALISED}){{0,2}})(?![A-Za-z])"
    )),
    ("NAME", re.compile(
        rf"(?:नाम|नाव)[ \t]*[:-]?[ \t]*(?P<v>{_DEVANAGARI_NAME}(?:[ \t]+{_DEVANAGARI_NAME}){{0,2}})"
        rf"(?=[ \t]+(?:है|हैं|आहे)(?![{_DEVANAGARI}])|[ \t]*(?:[,।\r\n\"]|$))"
    )),
    ("NAME", re.compile(
        rf"(?<![{_DEVANAGARI}]){_DEVANAGARI_RELATION}[ \t]+"
        rf"(?P<v>{_DEVANAGARI_NAME}(?:[ \t]+{_DEVANAGARI_NAME})?)(?=[ \t]+(?:को|ने|का|की|के|यांना|यांनी)(?![{_DEVANAGARI}]))"
    )),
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

_PLACEHOLDER = re.compile(r"<(?:PHONE|EMAIL|ID|NAME|DOB|ADDRESS)_\d+>")
# A tail that could still turn into a placeholder once the next chunk arrives
_PARTIAL_PLACEHOLDER = re.compile(r"<[A-Z]*_?\d*\Z")


class _KnownNames:
    """Finds the names on file, and each part of them long enough to stand alone.

    Names come from the request, so a pattern for each would let one request hold up the server.
    Here they are looked up instead: the cost hardly grows with their number.
    """

    _KEY = 3  # characters by which names are filed, and the shortest part tried alone

    def __init__(self, names: Sequence[str]):
        self.filed: dict[str, dict[int, set[str]]] = {}  # first characters -> length -> names
        self.tiny: set[str] = set()  # a whole name of one or two characters
        for name in names:
            parts = _lower(name).split()
            for known in (" ".join(parts), *(part for part in parts if len(part) >= self._KEY)):
                if len(known) >= self._KEY:
                    self.filed.setdefault(known[:self._KEY], {}).setdefault(len(known), set()).add(known)
                elif known:
                    self.tiny.add(known)

    def spans(self, text: str) -> list[tuple[int, int]]:
        if not self.filed and not self.tiny:
            return []
        # Any run of spaces counts as one; origin leads back to the place in text
        flat, origin = [], []
        for index, char in enumerate(_lower(text)):
            if char.isspace():
                if flat and flat[-1] == " ":
                    continue
                char = " "
            flat.append(char)
            origin.append(index)
        flat = "".join(flat)

        found = []
        for start in range(len(flat)):
            if start and _WORD_CHARACTER(flat[start - 1]):
                continue
            by_length = self.filed.get(flat[start:start + self._KEY], {})
            ends = [start + n for n, names in by_length.items() if flat[start:start + n] in names]
            ends += [start + n for n in (1, 2) if flat[start:start + n] in self.tiny]
            ends = [end for end in ends if _NAME_END(flat, end)]
            if ends:
                found.append((origin[start], origin[max(ends) - 1] + 1))
        return found


_WORD_CHARACTER = re.compile(r"\w").match
_NAME_END = re.compile(_END).match


def _lower(text: str) -> str:
    """Lower case, one character for one, so that positions carry over."""
    lowered = text.lower()
    if len(lowered) == len(text):
        return lowered
    return "".join(low if len(low := char.lower()) == 1 else char for char in text)


def redact(texts: Sequence[str], names: Sequence[str] = ()) -> tuple[list[str], dict[str, str]]:
    """Return the redacted texts and a placeholder -> original mapping shared by all of them."""
    known = _KnownNames(names)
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
            for kind, pattern in _PATTERNS
            for match in pattern.finditer(normalized)
        ] + [(start, end, "NAME") for start, end in known.spans(normalized)]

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
