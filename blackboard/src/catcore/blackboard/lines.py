"""Lines of work, reckoned from the ledger's records.

Every record says what it came from: a Brief names the records that were
read to write it, a part names its whole, and a record of what is known not
to be so names what it is about. The blackboard checks those links when it
accepts them and states them in its reply, so nothing here is taken from a
model's word.

A line is a record with nothing before it, and everything that descends
from it. A record with several parents drew on several things, and is in
each of their lines. The marks, heat, and attention attach to lines.

Whose a line is: a person's when a person started it, directly or through
cat, or when a person has marked it; cat's own when cat started it by itself
and no person has. People's lines come first.

These are pure functions over views. Nothing is stored: the graph is a view
of the records, made when it is asked for.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime

from .view import MarkFact, View, by_a_person, by_cat_alone, part_of

#: How many records one walk up the links reads before it stops.
WALK = 200


def is_record(view: View) -> bool:
    """A record that can be in a line: a request, an answer that was
    recorded, a record of what is known not to be so, or one that joins
    what others found."""
    return view.state is not None or view.known is not None or view.answer or view.synthesis


def parents_of(view: View) -> list[int]:
    """The records a record came from: what the blackboard stated, and the
    whole it is a part of."""
    whole = part_of(view.issue)
    named = list(view.parents)
    if whole is not None and whole.number not in named:
        named.append(whole.number)
    return [number for number in named if number != view.number]


def ancestry(number: int, view_of: Callable[[int], View | None]) -> dict[int, View]:
    """A record and everything it descends from, read by walking up the
    links: each record once, and no more than `WALK` of them."""
    found: dict[int, View] = {}
    todo = [number]
    while todo and len(found) < WALK:
        at = todo.pop(0)
        if at in found:
            continue
        view = view_of(at)
        if view is None or not (is_record(view) or at == number):
            continue
        found[at] = view
        todo += parents_of(view)
    return found


def roots_of(number: int, views: Mapping[int, View]) -> list[int]:
    """The records with nothing before them that a record descends from.
    A record with no parent among the views is its own root."""
    seen: set[int] = set()
    roots: set[int] = set()
    todo = [number]
    while todo:
        at = todo.pop()
        if at in seen or at not in views:
            continue
        seen.add(at)
        before = [parent for parent in parents_of(views[at]) if parent in views]
        if before:
            todo += before
        else:
            roots.add(at)
    return sorted(roots)


def marks_on(number: int, views: Mapping[int, View]) -> dict[str, MarkFact]:
    """The marks that hold for a record: its own, and those put on a whole
    line above it. Of two of a kind, the nearer counts; at the same
    distance, a person's."""
    found: dict[str, MarkFact] = {}
    seen: set[int] = set()
    level = [number]
    first = True
    while level:
        here: dict[str, MarkFact] = {}
        above: list[int] = []
        for at in level:
            if at in seen or at not in views:
                continue
            seen.add(at)
            for name, mark in views[at].marks.items():
                if not first and not mark.whole_line:
                    continue
                if name not in here or (mark.a_persons and not here[name].a_persons):
                    here[name] = mark
            above += parents_of(views[at])
        for name, mark in here.items():
            found.setdefault(name, mark)
        level, first = above, False
    return found


def cats_own(number: int, views: Mapping[int, View]) -> bool:
    """Whether a record is on a line that is cat's own: cat started every
    line it is in by itself, and no person's mark holds for it."""
    roots = roots_of(number, views)
    if not roots or any(by_a_person(views[root].filed_by) or views[root].filed_by is None for root in roots):
        return False
    return not any(mark.a_persons for mark in marks_on(number, views).values())


@dataclass
class Line:
    """One line of work: its first record, and what descends from it."""

    root: int
    #: The root and everything that descends from it, by number.
    members: list[int] = field(default_factory=list)
    #: cat started it by itself, and no person has marked it.
    cats_own: bool = False
    #: The marks on the line as a whole: those standing on its root.
    marks: dict[str, MarkFact] = field(default_factory=dict)
    #: Its members that are records of what is known not to be so, and stand.
    known: list[int] = field(default_factory=list)
    #: Its members with a run in progress, and those that have not ended.
    running: list[int] = field(default_factory=list)
    open: list[int] = field(default_factory=list)


def lines(views: Mapping[int, View]) -> list[Line]:
    """Every line among the records given, by its root's number."""
    records = {number: view for number, view in views.items() if is_record(view)}
    children: dict[int, list[int]] = {}
    for number, view in records.items():
        for parent in parents_of(view):
            if parent in records:
                children.setdefault(parent, []).append(number)
    out: list[Line] = []
    for root in sorted(number for number in records if roots_of(number, records) == [number]):
        members: list[int] = []
        todo = [root]
        while todo:
            at = todo.pop(0)
            if at in members:
                continue
            members.append(at)
            todo += sorted(children.get(at, []))
        members = [root, *sorted(set(members) - {root})]
        of = [records[number] for number in members]
        out.append(Line(
            root=root, members=members, cats_own=cats_own(root, records),
            marks={name: mark for name, mark in records[root].marks.items() if mark.whole_line},
            known=[view.number for view in of if view.known is not None and not view.withdrawn],
            running=[view.number for view in of if view.state in ("launching", "running")],
            open=[view.number for view in of if view.state in ("filed", "briefed", "launching", "running")],
        ))
    return out


@dataclass(frozen=True)
class Drawn:
    """What cat has started by itself, against what it is granted."""

    #: Runs cat started by itself since the stretch began.
    started: int = 0
    #: Of cat's own, those out now or kept to be started.
    out: int = 0
    #: Of the first, those on lines cat itself started that no person has taken up.
    on_its_own_lines: int = 0


def drawn(numbers: Iterable[int], view_of: Callable[[int], View | None], since: datetime,
          but: int | None = None) -> Drawn:
    """What cat started by itself among some records, read from the
    blackboard's replies: a launch counts when cat gave its go-ahead with no
    person named and the blackboard did not start it again by itself. The
    record `but` is left out of what is out: it is the one being decided."""
    started = out = own = 0
    for number in numbers:
        view = view_of(number)
        if view is None:
            continue
        mine = [reply for _, reply in view.replies
                if reply.enacted and reply.event.event_kind == "launch-recorded" and reply.operation is not None
                and by_cat_alone(reply.event.asked_by) and not reply.automatic]
        here = sum(1 for reply in mine if reply.event.time >= since)
        started += here
        if here and cats_own(number, ancestry(number, view_of)):
            own += here
        if number == but:
            continue
        running = view.state in ("launching", "running") and any(reply.run_id == view.run_id for reply in mine)
        if running or (view.held is not None and by_cat_alone(view.held_by)):
            out += 1
    return Drawn(started=started, out=out, on_its_own_lines=own)


def read_all(numbers: Iterable[int], view_of: Callable[[int], View | None]) -> dict[int, View]:
    """The views of some records, for the functions above. One that cannot be read is left out."""
    found: dict[int, View] = {}
    for number in numbers:
        view = view_of(number)
        if view is not None:
            found[number] = view
    return found
