"""cat's index of the records: what each is about, as a vector.

A projection and never a source of truth. Every unit in it is one record of
the ledger, and the text embedded is the account the blackboard keeps true
in that record's issue — what the work is, how it went, and cat's own
reading of it. Lose the file and it is built again from the ledger; nothing
reads it back as fact.

Why it exists: cat has spent whole cycles reading earlier records one at a
time to re-establish what a line of work already found (C-BRAIN, 2026-12-15,
where request 101 joined six). A question put to the records is one call.

Three properties it keeps, each learned from the system this replaces:

- **Only what changed is embedded again.** Each unit carries the hash of the
  text it was made from; a pass over the ledger embeds the records whose
  account has changed and leaves the rest. A record's account is rewritten
  whenever anything happens to it, so this is the difference between a few
  embeddings a pass and all of them.
- **The space is stamped by the deployment**, not by what a library reports
  as the model: the old system's library named `text-embedding-ada-002`
  whatever deployment was in use, so a swap would not have forced a rebuild.
  A file written by another deployment is discarded, not read.
- **Nothing waits on it.** A pass is paced, saves as it goes, and can be
  interrupted; a search of an index that is empty or behind says so rather
  than blocking a turn to catch up.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any

#: How many units are embedded in one request.
BATCH = 24
#: The form the file is in. A file in an older form is built again.
FORM = 1


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass
class Unit:
    """One record, as the index holds it."""

    #: The record's number on the ledger.
    number: int
    #: The hash of the text this was embedded from.
    hash: str
    vector: list[float] = field(default_factory=list)
    #: What a reader is shown of it: the record's title.
    title: str = ""
    #: What the record is, in the state table's word, where it has one.
    state: str = ""


def _unit(data: Mapping[str, Any]) -> Unit | None:
    try:
        number = int(data["number"])
        vector = [float(one) for one in data["vector"]]
    except (KeyError, TypeError, ValueError):
        return None
    if not vector:
        return None
    return Unit(number=number, hash=str(data.get("hash") or ""), vector=vector,
                title=str(data.get("title") or ""), state=str(data.get("state") or ""))


@dataclass
class Index:
    """The index as it stands, and the file it is kept in."""

    path: str
    #: The deployment the vectors were made by. A file made by another is
    #: discarded: two deployments' vectors cannot be compared.
    deployment: str = ""
    units: dict[int, Unit] = field(default_factory=dict)

    @classmethod
    def read(cls, path: str, deployment: str) -> Index:
        """What is kept, or an empty index where nothing usable is."""
        made = cls(path=path, deployment=deployment)
        try:
            with open(path, encoding="utf-8") as kept:
                data = json.load(kept)
        except (OSError, ValueError):
            return made
        if not isinstance(data, dict) or int(data.get("form") or 0) != FORM:
            return made
        if str(data.get("deployment") or "") != deployment:
            return made
        for one in data.get("units") or []:
            if isinstance(one, dict) and (unit := _unit(one)) is not None:
                made.units[unit.number] = unit
        return made

    def write(self) -> None:
        """Keep it, by writing beside and renaming: an interrupted pass
        leaves the file it had, not half of one."""
        data = {"form": FORM, "deployment": self.deployment,
                "units": [{"number": one.number, "hash": one.hash, "vector": one.vector,
                           "title": one.title, "state": one.state}
                          for one in sorted(self.units.values(), key=lambda one: one.number)]}
        directory = os.path.dirname(self.path) or "."
        os.makedirs(directory, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=directory, prefix=".index-", suffix=".json")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as out:
                json.dump(data, out)
            os.replace(temporary, self.path)
        except BaseException:
            with suppress(OSError):
                os.unlink(temporary)
            raise


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        return 0.0
    top = sum(x * y for x, y in zip(a, b, strict=True))
    left = math.sqrt(sum(x * x for x in a))
    right = math.sqrt(sum(y * y for y in b))
    return top / (left * right) if left and right else 0.0


@dataclass(frozen=True)
class Found:
    number: int
    title: str
    state: str
    #: How near the record is to what was asked, between nought and one.
    nearness: float


def search(index: Index, vector: Sequence[float], *, most: int = 8,
           at_least: float = 0.2) -> list[Found]:
    """The records nearest what was asked, nearest first. An index with
    nothing in it returns nothing, and says so by being empty."""
    near = [(one, _cosine(vector, one.vector)) for one in index.units.values()]
    near = [(one, score) for one, score in near if score >= at_least]
    near.sort(key=lambda pair: (-pair[1], pair[0].number))
    return [Found(number=one.number, title=one.title, state=one.state, nearness=round(score, 4))
            for one, score in near[:most]]


@dataclass(frozen=True)
class Pass:
    """What one pass over the records did."""

    embedded: int = 0
    unchanged: int = 0
    pruned: int = 0
    #: Records a pass could not embed, by number, with why.
    failed: dict[int, str] = field(default_factory=dict)


def refresh(index: Index, records: Mapping[int, tuple[str, str, str]],
            vectors: Callable[[Sequence[str]], list[list[float]]],
            *, batch: int = BATCH, keep: Callable[[], None] | None = None) -> Pass:
    """Bring the index up to the records given: each is its number against
    its text, title and state.

    Only a record whose text has changed is embedded again, and one no
    longer among them is taken out. The index is written after every batch
    where a `keep` is given, so a pass that is interrupted keeps what it
    did.
    """
    embedded = unchanged = 0
    failed: dict[int, str] = {}
    todo: list[tuple[int, str, str, str]] = []
    for number, (text, title, state) in sorted(records.items()):
        held = index.units.get(number)
        made = digest(text)
        if held is not None and held.hash == made:
            if (held.title, held.state) != (title, state):
                index.units[number] = Unit(number=number, hash=made, vector=held.vector,
                                           title=title, state=state)
            unchanged += 1
            continue
        todo.append((number, text, title, state))

    pruned = 0
    for number in [one for one in index.units if one not in records]:
        del index.units[number]
        pruned += 1

    for at in range(0, len(todo), max(1, batch)):
        run = todo[at:at + max(1, batch)]
        try:
            made = vectors([one[1] for one in run])
        except Exception as err:  # noqa: BLE001 -- the next pass tries them again
            for number, _, _, _ in run:
                failed[number] = type(err).__name__
            continue
        for (number, text, title, state), vector in zip(run, made, strict=False):
            index.units[number] = Unit(number=number, hash=digest(text), vector=list(vector),
                                       title=title, state=state)
            embedded += 1
        if keep is not None:
            keep()
    if (embedded or pruned) and keep is not None:
        keep()
    return Pass(embedded=embedded, unchanged=unchanged, pruned=pruned, failed=failed)


def text_of(title: str, body: str, *, most: int = 6000) -> str:
    """What a record is embedded from: its title and the account kept in its
    body, with the hidden markers taken out — they are the same words on
    every record and say nothing about this one."""
    from catcore.contracts import markers

    plain = markers.without(body or "")
    lines: Iterable[str] = (one.rstrip() for one in plain.splitlines())
    kept = "\n".join(one for one in lines if one.strip())
    return f"{title.strip()}\n\n{kept}".strip()[:most]
