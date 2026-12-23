"""What has happened on a ledger, as data for a page its people read.

A second rendering of the records, beside the dashboard file: every run
with its class, when it started and ended, and how; every reply the
blackboard wrote, by when and for whom; and every record with what it came
from. It is rebuilt from the records whenever it is wanted and nothing
reads it back as fact.

Nothing here is written with an intent. The two sentences a run is shown
with are the request's own title and the first sentence of the summary the
run gave of itself, as the blackboard quoted it when it accepted the
result: each is on the ledger already and passed the hazard checkpoint
there. A title is not shown at all where the record holds an item under
containment or the title matches the identity guard.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from catcore.contracts import markers, states
from catcore.contracts.identity import find_identity_data

from . import lines as lines_of
from .view import View, by_cat_alone, report_of

#: How much of a title, and of a result's first sentence, is shown.
TITLE, SENTENCE = 140, 280
NOT_SHOWN = "(not shown)"
_SUMMARY = re.compile(r"The run's own summary:\s*\n((?:[ \t]*>.*(?:\n|$))+)")
_SENTENCE = re.compile(r"(?<=[.!?])\s")


def _value(given: Any) -> Any:
    return getattr(given, "value", given)


def _at(given: Any) -> str:
    return given.isoformat() if isinstance(given, datetime) else str(given or "")


def who(actor: Any) -> str:
    """Who an act on the ledger was by, as the page names them."""
    kind = _value(getattr(actor, "actor_class", None))
    if kind == "person":
        return "a person"
    if kind == "cat":
        return "cat, by itself" if by_cat_alone(actor) else "cat, for a person"
    return {"runner": "a runner", "blackboard": "the blackboard"}.get(kind, "another program")


def title(view: View) -> str:
    """A record's title as the page shows it: one line, or not at all."""
    if view.contained or find_identity_data(view.issue.title):
        return NOT_SHOWN
    text = " ".join((view.issue.title or "").split())
    return text if len(text) <= TITLE else text[: TITLE - 1].rstrip() + "…"


def sentence(text: str) -> str:
    """The first sentence of a text, no longer than a line or two."""
    first = _SENTENCE.split(" ".join((text or "").split()), maxsplit=1)[0]
    return first if len(first) <= SENTENCE else first[: SENTENCE - 1].rstrip() + "…"


def said_of_itself(body: str) -> str:
    """The first sentence of the summary a run gave of itself, from the
    blackboard's own words accepting its result. Empty where it quotes none."""
    found = _SUMMARY.search(markers.without(body or ""))
    if found is None:
        return ""
    quoted = " ".join(line.strip().lstrip(">").strip() for line in found.group(1).splitlines())
    return sentence(quoted)


def _named(given: Any, name: str) -> Any:
    """The first value under a name, anywhere in what a marker carries."""
    if isinstance(given, dict):
        if name in given:
            return given[name]
        return next((found for one in given.values() if (found := _named(one, name)) is not None), None)
    if isinstance(given, list):
        return next((found for one in given if (found := _named(one, name)) is not None), None)
    return None


def runner_class(view: View) -> str:
    """The class the record's Brief names. Empty where it has no Brief."""
    source = view.source(view.brief_source) if view.brief_source else None
    named = _named(markers.find(markers.ASK, source.body), "runner_class") if source is not None else None
    return str(named or "")


def kind(view: View, cat: str = "") -> str:
    """What a record is, in a word; empty for an issue that is none."""
    if view.known:
        return "known not to be so"
    if view.synthesis:
        return "synthesis"
    if view.answer:
        return "answer"
    if view.state is not None:
        return "request"
    return "report" if report_of(view.issue, cat) is not None else ""


def standing(view: View) -> str:
    """Where a record stands, as one of a few words a page can colour by."""
    if view.contained:
        return "waiting on a person"
    if view.state in states.IN_PROGRESS:
        return "in progress"
    if view.state == "done":
        return "done"
    if view.state in states.FINAL:
        return "ended with no result"
    if view.state is not None and view.issue.open:
        return "waiting on a person"
    return "recorded"


def runs(view: View) -> list[dict[str, Any]]:
    """Each run a record names: its class, when it was launched and ended,
    how it ended, who started it, and what it said of itself."""
    found: dict[str, dict[str, Any]] = {}
    named = runner_class(view)
    for comment, reply in view.replies:
        if not reply.run_id or not reply.enacted:
            continue
        run = found.setdefault(reply.run_id, {
            "id": reply.run_id, "record": view.number, "class": named, "started": None, "ended": None,
            "outcome": None, "cause": None, "by": None, "again": False, "said": ""})
        event = _value(reply.event.event_kind)
        if event == "launch-recorded":
            run["started"] = run["started"] or _at(reply.event.time)
            run["by"] = run["by"] or who(reply.event.asked_by)
            run["again"] = run["again"] or bool(reply.automatic)
        if reply.outcome is not None:
            run["ended"], run["outcome"] = _at(reply.event.time), _value(reply.outcome)
            run["cause"] = _value(reply.cause)
        if event == "result-accepted" and not reply.removed and not view.contained:
            run["said"] = said_of_itself(comment.body)
    return [run for run in found.values() if run["started"]]


def of(views: Mapping[int, View], *, cat: str = "") -> dict[str, Any]:
    """The ledger's activity: its records, its runs, and its traffic."""
    lines = {number: line.root for line in lines_of.lines(views) for number in line.members}
    records, ran, traffic = [], [], []
    for number in sorted(views):
        view = views[number]
        what = kind(view, cat)
        if not what:
            continue
        heat = view.marks.get("heat")
        decision = view.marks.get("decision")
        touched = max([_at(reply.event.time) for _, reply in view.replies] or [view.issue.created_at or ""])
        records.append({
            "number": number, "title": title(view), "kind": what, "state": view.state, "standing": standing(view),
            "filed_by": who(view.filed_by) if view.filed_by is not None else "",
            "created": view.issue.created_at or "", "touched": touched,
            "came_from": [parent for parent in lines_of.parents_of(view) if parent in views],
            "line": lines.get(number, number), "class": runner_class(view),
            "heat": heat.heat if heat is not None else None,
            "decision": decision.mark if decision is not None else None})
        ran += runs(view)
        traffic += [{"at": _at(reply.event.time), "record": number, "what": _value(reply.event.event_kind),
                     "who": who(reply.event.asked_by), "enacted": bool(reply.enacted)}
                    for _, reply in view.replies]
    return {"records": records, "runs": sorted(ran, key=lambda run: run["started"]),
            "traffic": sorted(traffic, key=lambda one: one["at"])}
