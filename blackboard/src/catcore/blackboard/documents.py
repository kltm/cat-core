"""The group's own documents, which cat reads as context.

`LAB.md` says who the group is, what it does, and where its things are.
`INTENT.md` says what the group is trying to do overall, and what it values
and weighs in getting there. Both are files at the top of the organization's
`lab-intent` repository, which the group writes and edits. Neither is
required: an installation with no such repository, or with one of the two
files, runs without what is missing.

Each is read at one commit of the repository, so that what cat was given on
a turn can be named exactly.

`SOUL.md`, beside them, is cat's stance: how it approaches working with
people and with other agents. It is short, and it is the group's to change
by a proposal a person accepts — which is a pull request on this repository,
so the accepting is GitHub's review and nothing is built for it. It is kept
here rather than in cat's notebook for one reason: **cat must not be able to
rewrite its own stance**, and the notebook is the one repository cat writes
(design decision 2, settled by kltm 2026-12-15).

`RESOURCES.md`, beside them, says what the group grants cat to do by itself
in autonomous mode. Its front matter (the lines between two lines of `---`
at its top) is what code reads, as a `Resources` record; the rest is for
people and for cat. It has two readers on purpose: cat plans within it, and
the blackboard refuses what goes past it.
"""
from __future__ import annotations

from dataclasses import dataclass

import yaml
from catcore.contracts import CONTRACT_VERSION, model, validate

from .ledger import Ledger

REPOSITORY = "lab-intent"
#: The documents, by the name they are known by, and the file each is.
FILES = {"LAB": "LAB.md", "INTENT": "INTENT.md", "SOUL": "SOUL.md"}
#: What the group grants cat to do by itself.
RESOURCES = "RESOURCES.md"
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


@dataclass(frozen=True)
class Granted:
    """RESOURCES as it was read: the grant, or why there is none."""

    #: The grant, when the file is there and its front matter is valid.
    record: model.Resources | None = None
    #: The commit of `lab-intent` it was read at. Empty when there is no such repository.
    version: str = ""
    #: Why there is no grant: `resources.not-written`, or `resources.not-valid` with what failed.
    check: str = ""
    failed: tuple[str, ...] = ()
    #: The file's text, for cat to read with the grant.
    text: str = ""


def front_matter(text: str) -> dict | None:
    """The data at the top of a document, between two lines of `---`. None
    when there is none, or it is not a mapping."""
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    end = next((at for at, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if end is None:
        return None
    try:
        data = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else None


def resources(ledger: Ledger, organization: str) -> Granted:
    """What the group grants cat to do by itself, read at the newest commit
    of `lab-intent`."""
    repository = f"{organization}/{REPOSITORY}"
    if not ledger.repository_exists(repository):
        return Granted(check="resources.not-written")
    version = ledger.head(repository)
    raw = ledger.read(repository, RESOURCES, version)
    if raw is None:
        return Granted(version=version, check="resources.not-written")
    text = raw.decode("utf-8", errors="replace")
    data = front_matter(text)
    if data is None:
        return Granted(version=version, check="resources.not-valid", failed=("front-matter",), text=text[:LIMIT])
    report = validate({"kind": "Resources", "contract_version": CONTRACT_VERSION, **data}, kind="Resources")
    if not report.ok:
        failed = tuple(sorted({f"{one.check}:{one.where}" if one.where else one.check for one in report.failed}))
        return Granted(version=version, check="resources.not-valid", failed=failed, text=text[:LIMIT])
    record = model.Resources.model_validate({"kind": "Resources", "contract_version": CONTRACT_VERSION, **data})
    return Granted(record=record, version=version, text=text[:LIMIT])
