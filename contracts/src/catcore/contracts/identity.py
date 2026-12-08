"""The identity guard: identity data no record carries.

A passport or licence number, a date of birth, a social security number, or
a home address. Names, institutions, and the dates of a visit are not
identity data and pass. A match is reported by its class and never by its
value.

The patterns are narrow on purpose: each is anchored on the words people use
when they hand such data over, so a Lab address or a hotel's address in a
record does not match.
"""
from __future__ import annotations

import re

_DATE = (
    r"(?:\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}"
    r"|[A-Z][a-z]+\.? \d{1,2},? \d{4}"
    r"|\d{1,2} [A-Z][a-z]+\.? \d{4})"
)
_STREET = (
    r"(?:st|street|ave|avenue|rd|road|blvd|boulevard|dr|drive|ln|lane|way|ct|court"
    r"|pl|place|ter|terrace|cir|circle)"
)

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "passport-or-licence-number",
        re.compile(
            r"\b(?:passport|driver'?s? licen[cs]e|licen[cs]e|national id|id card|visa)\b"
            r"(?:\s*(?:no\.?|number|#|:|is))?[^\n]{0,30}?"
            r"\b(?=[A-Z0-9-]*\d)[A-Z0-9][A-Z0-9-]{5,11}\b",
            re.IGNORECASE,
        ),
    ),
    (
        "date-of-birth",
        re.compile(
            r"\b(?:date of birth|DOB|birth ?date|born(?: on)?)\b(?:\s+(?:is|was|of))?"
            r"\s*[:\-]?\s*" + _DATE,
            re.IGNORECASE,
        ),
    ),
    ("social-security-number", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    # The number must start a street: a capitalized name (123 Main St) or a
    # word with a street suffix (42 elm street). "Report a change of home
    # address within 10 days" is policy text, not an address.
    (
        "home-address",
        re.compile(
            r"\b(?:home|mailing|residential|residence|personal) address\b[^\n]{0,60}?"
            r"\b\d{1,6}\s+(?:(?-i:[A-Z])\w*|\w+\s+" + _STREET + r"\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "home-address",
        re.compile(r"\b(?:lives|living|resides|residing) at\s+\d{1,6}\s+\S", re.IGNORECASE),
    ),
]

CLASSES: tuple[str, ...] = tuple(dict.fromkeys(label for label, _ in PATTERNS))


def find_identity_data(text: str) -> list[str]:
    """The classes of identity data in `text`, in pattern order, each once."""
    found: list[str] = []
    for label, pattern in PATTERNS:
        if label not in found and pattern.search(text or ""):
            found.append(label)
    return found
