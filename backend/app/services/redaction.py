"""Swap personal details for placeholders before text goes to a language model, and back again."""
import re
from collections.abc import AsyncIterator, Sequence

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Each pattern's "v" group is the span that gets replaced.
_PATTERNS = [
    ("EMAIL", re.compile(r"(?P<v>[\w.+-]+@[\w-]+(?:\.[\w-]+)+)")),
    # Policy, claim and member numbers. The value must contain a digit.
    ("ID", re.compile(
        r"\b(?:policy|claim|member|UHID|TPA)\s*(?:no|number|id)\b(?:\s+is\b)?[\s.:#-]*"
        r"(?P<v>(?=[\w/.-]*\d)[A-Z0-9](?:[\w/.-]*[A-Z0-9])?)",
        re.IGNORECASE,
    )),
    # Indian mobile numbers
    ("PHONE", re.compile(r"(?<![\w+])(?P<v>(?:(?:\+91|91|0)[\s-]?)?[6-9]\d{4}[\s-]?\d{5})(?!\w)")),
    # Aadhaar
    ("ID", re.compile(r"(?<!\w)(?P<v>\d{4}[\s-]?\d{4}[\s-]?\d{4})(?!\w)")),
    # Names that follow a title
    ("NAME", re.compile(
        r"\b(?i:mr|mrs|ms|miss|master|dr|smt|shri|sri|shrimati|kum|kumari)(?:\.[ \t]*|[ \t]+)"
        r"(?P<v>[A-Z](?:[A-Za-z'’]+|\.)?(?:(?:[ \t]+|(?<=\.))[A-Z](?:[A-Za-z'’]+|\.)?){0,3})"
    )),
]

_PLACEHOLDER = re.compile(r"<(?:PHONE|EMAIL|ID|NAME)_\d+>")
# A tail that could still turn into a placeholder once the next chunk arrives
_PARTIAL_PLACEHOLDER = re.compile(r"<[A-Z]*_?\d*\Z")


def redact(texts: Sequence[str], names: Sequence[str] = ()) -> tuple[list[str], dict[str, str]]:
    """Return the redacted texts and a placeholder -> original mapping shared by all of them."""
    patterns = _PATTERNS + [
        ("NAME", re.compile(
            r"(?<!\w)(?P<v>" + r"\s+".join(map(re.escape, name.split())) + r")(?!\w)",
            re.IGNORECASE,
        ))
        for name in names
        if name.strip()
    ]
    placeholders: dict[str, str] = {}  # original -> placeholder
    counts: dict[str, int] = {}
    redacted = []

    for text in texts:
        # Same length as the original, so match positions carry over
        normalized = text.translate(_DEVANAGARI_DIGITS)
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
