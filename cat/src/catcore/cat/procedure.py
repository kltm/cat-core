"""The procedures an installation has, and where each comes from.

A procedure is the steps of one piece of a group's business, each with how
to do it and what it rests on. It is for cat, not for a runner: cat keeps
the record and tells a person what is next. Three places hold them, and a
later one wins over an earlier:

1. the built-in ones, which ship with `cat-core`;
2. the group's own, in `procedures/` of its `cat-operations`;
3. cat's drafts, in `procedures/` of its notebook, which are marked as
   drafts and which a person approves by moving them into the group's.

A file that is not a valid `Procedure` is left out, and said to be.
"""
from __future__ import annotations

from dataclasses import dataclass
from importlib import resources

from catcore.blackboard.ledger import Ledger
from catcore.contracts import model, parse, validate

#: Where a group's own procedures and cat's drafts are kept.
DIRECTORY = "procedures"
#: How large one procedure may be.
MAX_BYTES = 200_000


@dataclass(frozen=True)
class Found:
    """One procedure, and where it came from."""

    procedure: model.Procedure
    #: `built-in`, `the group's`, or `cat's draft`.
    whose: str
    #: The repository and commit it was read at. Empty for a built-in one.
    repository: str = ""
    commit: str = ""

    @property
    def draft(self) -> bool:
        return self.whose == "cat's draft"


def built_in() -> list[Found]:
    """The procedures that ship with cat-core, read from this package."""
    out: list[Found] = []
    for path in sorted(resources.files(__package__).joinpath(DIRECTORY).iterdir()):
        if path.name.endswith(".yaml"):
            made = _read(path.read_bytes())
            if made is not None:
                out.append(Found(procedure=made, whose="built-in"))
    return out


def _read(raw: bytes | None) -> model.Procedure | None:
    if raw is None or len(raw) > MAX_BYTES:
        return None
    text = raw.decode("utf-8", errors="replace")
    if not validate(text, kind="Procedure").ok:
        return None
    return parse(text, "Procedure")


def _of(ledger: Ledger, repository: str, whose: str) -> tuple[list[Found], list[str]]:
    """The procedures of one repository, and the files that are not ones."""
    if not ledger.repository_exists(repository):
        return [], []
    commit = ledger.head(repository)
    out: list[Found] = []
    wrong: list[str] = []
    for name in sorted(ledger.files(repository, DIRECTORY, commit)):
        if not name.endswith(".yaml") or "/" in name:
            continue
        made = _read(ledger.read(repository, f"{DIRECTORY}/{name}", commit))
        if made is None:
            wrong.append(f"{DIRECTORY}/{name}")
        elif made.name == name.removesuffix(".yaml"):
            out.append(Found(procedure=made, whose=whose, repository=repository, commit=commit))
        else:
            wrong.append(f"{DIRECTORY}/{name}")
    return out, wrong


def find(ledger: Ledger, organization: str, *, operations: str = "cat-operations",
         notebook: str | None = None) -> tuple[dict[str, Found], list[str]]:
    """Every procedure the installation has, by name, and the files that
    are in a procedure's place and are not ones. A group's own wins over a
    built-in one of the same name, and a draft of cat's over both."""
    found: dict[str, Found] = {one.procedure.name: one for one in built_in()}
    wrong: list[str] = []
    for repository, whose in [(f"{organization}/{operations}", "the group's"),
                              *([(notebook, "cat's draft")] if notebook else [])]:
        theirs, bad = _of(ledger, repository, whose)
        wrong += bad
        for one in theirs:
            found[one.procedure.name] = one
    return found, wrong
