"""Things a person gave cat to come back to.

A task is an artifact cat creates, like a report: cat opens an issue for
it, writes the body in the person's own terms, and the blackboard labels it
and leaves it alone. **Closing the issue cancels the task**, which is how a
person calls one off without needing cat at all, and why nothing here
reopens one.

Two kinds, as the system this replaces had:

- **A time.** When it has passed, cat says what the person asked it to say.
- **The next new record naming a person.** When one is filed, cat says it.

Two rules hold this apart from a general scheduler, and both are kltm's:

- **A task may watch only what is on the blackboard.** Nothing of who spoke
  to cat, or when, is kept for it: the ledger is the menu. The second kind
  watches records of the ledger, which is why it can exist at all.
- **Only the ticker delivers.** A tool makes or cancels a task and never
  says its message; a message arrives from the clock, in the thread the
  person asked in, and nowhere else. Without that a task could be delivered
  twice, once by the tool that made it and once by the clock.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from catcore.contracts import CONTRACT_VERSION, model

#: How many tasks one person may have waiting, so that a misread turn
#: cannot fill the ledger with them.
MOST_A_PERSON = 20


def stamp(at: datetime) -> str:
    return at.strftime("%Y-%m-%dT%H:%M:%SZ")


def record(*, ledger: str, at: datetime, kind: str, channel: str, thread: str,
           asked_by: Mapping[str, Any], says: str, due_at: datetime | None = None,
           about_person: str = "") -> dict[str, Any]:
    """The task's record, as it goes in the body of its issue."""
    made: dict[str, Any] = {
        "kind": "Task", "contract_version": CONTRACT_VERSION, "ledger": ledger,
        "opened_at": stamp(at), "task_kind": kind, "channel": channel,
        "asked_by": dict(asked_by), "says": says,
    }
    if thread:
        made["thread"] = thread
    if due_at is not None:
        made["due_at"] = stamp(due_at)
    if about_person:
        made["about_person"] = about_person
        # Only a record filed after the task was made is the next one: one
        # already on the ledger must not deliver it the moment it is set.
        made["after"] = stamp(at)
    return made


@dataclass(frozen=True)
class Due:
    """A task whose moment has come, and why."""

    number: int
    task: model.Task
    #: For a task watching the ledger: the record that answered it.
    record: int | None = None

    @property
    def says(self) -> str:
        return self.task.says


def _value(given: Any) -> str:
    return str(getattr(given, "value", given) or "")


def _when(given: Any) -> datetime | None:
    return given if isinstance(given, datetime) else None


def due(tasks: Iterable[tuple[int, model.Task]], *, now: datetime,
        filed: Mapping[int, tuple[str, datetime]] | None = None) -> list[Due]:
    """Which tasks are due, by what the ledger and the clock say.

    `filed` is each record of the ledger that names a person, by number,
    with that person's name and when it was filed — the only thing the
    second kind watches.
    """
    out: list[Due] = []
    for number, task in tasks:
        if _when(task.delivered_at) is not None:
            continue
        kind = _value(task.task_kind)
        if kind == "time":
            at = _when(task.due_at)
            if at is not None and now >= at:
                out.append(Due(number=number, task=task))
            continue
        if kind == "person-record":
            whose = (task.about_person or "").strip().lower()
            after = _when(task.after)
            for which, (person, when) in sorted((filed or {}).items()):
                if which == number or not whose or person.strip().lower() != whose:
                    continue
                if after is not None and when <= after:
                    continue
                out.append(Due(number=number, task=task, record=which))
                break
    return out


def delivered(task: model.Task, *, at: datetime) -> dict[str, Any]:
    """The task's record again, saying when its message was said."""
    made = task.model_dump(exclude_none=True, mode="json")
    made["delivered_at"] = stamp(at)
    return made


def words(one: Due, *, address: str = "") -> str:
    """What cat posts when a task is due: the person's own words back, and
    where the record is when a record is what came."""
    said = f"You asked me to come back to this: {one.says}"
    if one.record is not None and address:
        said += f"\n\nThis is about {address}."
    return said


def how_many(tasks: Iterable[tuple[int, model.Task]], person: str) -> int:
    """How many tasks a person already has waiting."""
    whose = person.strip().lower()
    return sum(1 for _, task in tasks
               if (task.asked_by.person or "").strip().lower() == whose
               and _when(task.delivered_at) is None)
