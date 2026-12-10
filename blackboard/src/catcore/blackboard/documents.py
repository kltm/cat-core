"""The group's own documents, which cat reads as context.

`LAB.md` says who the group is, what it does, and where its things are.
`INTENT.md` says what the group is trying to do overall, and what it values
and weighs in getting there. Both are files at the top of the organization's
`lab-intent` repository, which the group writes and edits. Neither is
required: an installation with no such repository, or with one of the two
files, runs without what is missing.

Each is read at one commit of the repository, so that what cat was given on
a turn can be named exactly.
"""
from __future__ import annotations

from dataclasses import dataclass

from .ledger import Ledger

REPOSITORY = "lab-intent"
#: The documents, by the name they are known by, and the file each is.
FILES = {"LAB": "LAB.md", "INTENT": "INTENT.md"}
#: How much of one document is given to cat, in characters.
LIMIT = 24_000


@dataclass(frozen=True)
class Document:
    name: str
    text: str
    #: The commit of `lab-intent` it was read at.
    version: str
    #: The file was longer than the limit, and the text is its beginning.
    cut: bool = False


def load(ledger: Ledger, organization: str) -> dict[str, Document]:
    """The documents the group has written, by name. Empty when it has none."""
    repository = f"{organization}/{REPOSITORY}"
    if not ledger.repository_exists(repository):
        return {}
    version = ledger.head(repository)
    found: dict[str, Document] = {}
    for name, path in FILES.items():
        raw = ledger.read(repository, path, version)
        text = (raw or b"").decode("utf-8", errors="replace").strip()
        if text:
            found[name] = Document(name=name, text=text[:LIMIT].rstrip(), version=version, cut=len(text) > LIMIT)
    return found
