"""How long things take, read from the ledger itself.

Every reply of the blackboard names the input it answers, and GitHub stamps
both, so the time a person waited is on the issue: from a comment to its
reply, from a launch's record to the runner being handed to its runtime,
from there to the runner's first report, from a pushed Result to the
verdict. GitHub's stamps are whole seconds.

What a run cost in Actions time is read from the workflow runs of the
request's repository: how long each ran, and what GitHub bills for it,
which is each job rounded up to a whole minute.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from datetime import datetime

from .ledger import Ledger
from .view import View

#: What a reply to an input measures, by the kind of its event.
_ANSWERED = {
    "request-filed": "a request, to its filing",
    "brief-accepted": "a Brief, to its acceptance",
    "brief-refused": "an input, to its refusal",
    "request-refused": "an input, to its refusal",
    "run-cancelled": "a stop, to the stop",
    "no-change": "an input, to its refusal",
    "incident-opened": "an input, to its containment",
    "incident-dismissed": "an answer to an incident, to its enactment",
    "content-removed": "an answer to an incident, to its enactment",
}
_VERDICTS = ("result-accepted", "result-sent-back", "result-rejected")


@dataclass(frozen=True)
class Job:
    repository: str
    run_id: str
    conclusion: str
    seconds: float
    #: What GitHub bills, in whole minutes; None when it does not say.
    billed_minutes: int | None


def _at(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp)


def steps(ledger: Ledger, view: View) -> list[tuple[str, float]]:
    """Each step on one issue, with the seconds it took."""
    written = {view.issue.node_id: view.issue.created_at}
    written.update({c.node_id: c.edited_at or c.created_at for c in view.issue.comments})
    out: list[tuple[str, float]] = []
    recorded: dict[str, datetime] = {}
    handed: dict[str, datetime] = {}
    for comment, reply in view.replies:
        if reply.removed or reply.repair is not None:
            continue  # posted again, or a repair: its time is not the time of what it restates
        at = _at(comment.created_at)
        kind = reply.event.event_kind
        run = reply.run_id or ""
        source = written.get(reply.answers) or written.get(reply.answers.removeprefix("hazard:"))
        if kind == "launch-recorded" and reply.pin is None:
            recorded[run] = at
            if source:
                out.append(("a go-ahead, to the launch's record", (at - _at(source)).total_seconds()))
        elif kind == "launch-recorded":
            handed[run] = at
            if run in recorded:
                out.append(("a launch's record, to the runner being handed over",
                            (at - recorded[run]).total_seconds()))
        elif kind == "run-started" and run in handed:
            out.append(("the runner handed over, to its first report", (at - handed[run]).total_seconds()))
        elif kind in _VERDICTS and reply.answers.startswith("result:"):
            launch = view.runs[run].launch if run in view.runs else None
            pushed = ledger.commit_time(launch.repository, reply.answers.removeprefix("result:")) if launch else None
            if pushed:
                out.append(("a pushed Result, to its verdict", (at - _at(pushed)).total_seconds()))
        elif kind in _ANSWERED and source:
            out.append((_ANSWERED[kind], (at - _at(source)).total_seconds()))
    return out


def jobs(ledger: Ledger, repository: str) -> list[Job]:
    """The workflow runs of a request's repository that have ended."""
    out = []
    for run in ledger.runs(repository):
        if run.status != "completed":
            continue
        seconds, billed_ms = ledger.run_timing(repository, run.id)
        billed = None if billed_ms is None else math.ceil(billed_ms / 60000)
        out.append(Job(repository, run.name, run.conclusion or "", seconds, billed))
    return out


def table(measured: list[tuple[str, float]]) -> list[tuple[str, int, float, float]]:
    """For each step: how many, the median, and the longest, in seconds."""
    by: dict[str, list[float]] = {}
    for name, seconds in measured:
        by.setdefault(name, []).append(seconds)
    return [(name, len(values), statistics.median(values), max(values)) for name, values in by.items()]
