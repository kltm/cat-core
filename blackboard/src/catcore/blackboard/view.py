"""A request as the blackboard reads it from its issue.

The service keeps nothing between events. What it knows of a request it
reads from the blackboard's own replies on the issue, each of which ends in
a marker: the state, the current run, whether that run's Result was sent
back, whether the blackboard already started it again by itself, which
comment holds the accepted Brief, and the incidents about items on it.

A reply counts only when the blackboard's own account wrote it. A marker in
anyone else's comment is text. Replies are read in the order of their
numbers, not of their place on the issue, so that one posted again after a
removal or a repair stands where the first one stood.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from catcore.contracts import causes, markers, model, validate

from .ledger import Comment, Issue

__all__ = ["MODE_LABEL", "REPORT_LABEL", "STRETCH_LABEL", "MarkFact", "RunFacts", "View", "after_of", "as_comment",
           "assessor", "by_a_person", "by_cat_alone", "incident_of", "mode_of", "of_replies", "part_of", "read",
           "reply_of", "report_of", "stretch_of", "task_of", "under_containment"]


@dataclass
class RunFacts:
    """What the replies say of one run."""

    launch: model.Pin | None = None
    acceptance: model.Pin | None = None
    #: The run's own report that what it built does not pass its tests, as the blackboard vouches for it.
    report: model.Pin | None = None
    outcome: str | None = None
    #: Why, for a run that failed.
    cause: str | None = None
    #: What the run returned was taken out by a removal.
    removed: bool = False


@dataclass(frozen=True)
class MarkFact:
    """One mark as it stands on a record."""

    #: `heat`, `keep`, or `avoid`.
    mark: str
    #: For heat: what the line's heat is judged to be.
    heat: int | None
    #: On the record and all that descends from it.
    whole_line: bool
    by: model.Actor
    at: datetime
    #: The input that set it, whose own text carries the reason.
    source: str

    @property
    def a_persons(self) -> bool:
        return by_a_person(self.by)


def starts_again(view: View) -> bool:
    """Whether the blackboard is about to start this record's work again by
    itself: its run ended for a cause a second run may not meet, and it has
    not yet had as many runs as that cause allows.

    The blackboard reports the failure and then starts the next run, and
    making a run takes some seconds. A reader in between sees a failed
    record with nothing coming, which is not what it is: on 2026-12-21 cat
    read one in that gap and filed a replacement fourteen seconds before
    the retry was launched, so two runs went out for one question. This is
    the rule the blackboard itself goes by (`_ended`, `_start_again`), for
    a reader to go by too."""
    run = view.runs.get(view.run_id or "")
    if run is None or view.state not in ("failed", "timed-out") or view.brief_source is None:
        return False
    outcome = str(getattr(run.outcome, "value", run.outcome) or view.state)
    cause = getattr(run.cause, "value", run.cause)
    again = (outcome == "failed" and cause in causes.RETRYABLE) or outcome == "timed-out"
    return again and view.launches < causes.LAUNCHES.get(cause or "", causes.LAUNCHES_DEFAULT)


def by_cat_alone(who: model.Actor | None) -> bool:
    """cat acting by itself: its own account, with no person named."""
    return who is not None and who.actor_class == "cat" and not who.person


def by_a_person(who: model.Actor | None) -> bool:
    """A person, directly, or through cat, which then names them."""
    return who is not None and (who.actor_class == "person" or (who.actor_class == "cat" and bool(who.person)))


@dataclass
class View:
    issue: Issue
    #: The blackboard's replies, in the order of their numbers, each with its marker.
    replies: list[tuple[Comment, model.Reply]] = field(default_factory=list)
    #: None until the blackboard has answered the issue at all.
    state: str | None = None
    #: The current run, or the last one.
    run_id: str | None = None
    #: How many runs the issue names.
    launches: int = 0
    #: The current run's Result was sent back once.
    sent_back: bool = False
    #: The blackboard started the current run again by itself.
    automatic: bool = False
    #: The comment or issue that holds the accepted Brief.
    brief_source: str | None = None
    #: The launch of the current run: its pin, once the runner was started.
    launch_pin: model.Pin | None = None
    #: On the issue that holds the installation's mode: the mode, as the newest reply there says.
    mode: str | None = None
    #: There, the issue that is the record of the newest stretch; on that record, itself.
    stretch: int | None = None
    #: On the record of a stretch: the decision records, by cycle, each with the input that carries it.
    decisions: dict[int, str] = field(default_factory=dict)
    #: The inputs that already have a reply.
    answered: set[str] = field(default_factory=set)
    #: The issue holds an item under containment.
    contained: bool = False
    #: Each run the replies name.
    runs: dict[str, RunFacts] = field(default_factory=dict)
    #: The incidents about items on this issue, by the item's key.
    incidents: dict[str, model.IncidentNote] = field(default_factory=dict)
    #: The numbers below the highest at which no reply stands: one was deleted.
    gaps: list[int] = field(default_factory=list)
    #: The number the next reply takes.
    next_seq: int = 1
    #: Each assessor's assessment of each run's result, by run and assessor.
    assessments: dict[tuple[str, str], model.Assessment] = field(default_factory=dict)
    #: The issue is an answer record, and not a request.
    answer: bool = False
    #: The files given with the request, as the blackboard now keeps them.
    kept: model.Kept | None = None
    #: The parts of this request, by number, each as the last reply about a part gave it.
    parts: dict[int, model.PartNote] = field(default_factory=dict)
    #: A go-ahead that is held until the parts this one comes after are done:
    #: the input that gave it, and who.
    held: str | None = None
    held_by: model.Actor | None = None
    #: Who filed the record: the person who asked, cat for a person, or cat by itself.
    filed_by: model.Actor | None = None
    #: The records this one came from, by number, as the blackboard last checked them.
    parents: list[int] = field(default_factory=list)
    #: The marks standing on this record: one of heat (`heat`), and one of keep or avoid (`decision`).
    marks: dict[str, MarkFact] = field(default_factory=dict)
    #: On a record of what is known not to be so: which of the four it is,
    #: whether cat recorded it by itself with no person's confirmation yet,
    #: and whether it was withdrawn.
    known: str | None = None
    provisional: bool = False
    withdrawn: bool = False
    #: The issue is a record that joins what several records found.
    synthesis: bool = False
    #: On the record of work under a procedure: which procedure it is under.
    procedure: str | None = None

    @property
    def number(self) -> int:
        return self.issue.number

    def source(self, node_id: str) -> Issue | Comment | None:
        """The issue itself or one of its comments, by its id."""
        if node_id == self.issue.node_id:
            return self.issue
        return next((c for c in self.issue.comments if c.node_id == node_id), None)


def reply_of(comment: Comment, own_login: str) -> model.Reply | None:
    """The reply a comment carries, when the blackboard wrote it and its
    marker is a valid one."""
    if comment.author != own_login:
        return None
    data = markers.find(markers.REPLY, comment.body)
    if data is None or not validate(data, kind="Reply").ok:
        return None
    return model.Reply.model_validate(data)


#: The label on a report of cat's.
REPORT_LABEL = "kind:report"
#: The label on a task of cat's: something a person gave it to come back to.
TASK_LABEL = "kind:task"
#: No longer put on anything: the issue that held the installation's mode,
#: and the record of a stretch of autonomous mode. Issues already opened
#: carry them, and are found by them.
MODE_LABEL = "kind:mode"
STRETCH_LABEL = "kind:stretch"


def report_of(issue: Issue, cat_login: str | None) -> model.Report | None:
    """The report an issue is, when cat opened it as one. cat writes the
    body and the blackboard does not: a report is an artifact cat creates,
    so the author that counts here is cat's and not the blackboard's."""
    if not cat_login or issue.author != cat_login:
        return None
    data = markers.find(markers.REPORT, issue.body)
    if data is None or not validate(data, kind="Report").ok:
        return None
    return model.Report.model_validate(data)


def task_of(issue: Issue, cat_login: str | None) -> model.Task | None:
    """The task an issue is, when cat opened it as one. Like a report, the
    body is cat's and the author that counts is cat's."""
    if not cat_login or issue.author != cat_login:
        return None
    data = markers.find(markers.TASK, issue.body)
    if data is None or not validate(data, kind="Task").ok:
        return None
    return model.Task.model_validate(data)


def stretch_of(issue: Issue, own_login: str) -> model.Stretch | None:
    """The record an issue carries when the blackboard opened it as the
    record of a stretch of autonomous mode."""
    if issue.author != own_login:
        return None
    data = markers.find(markers.STRETCH, issue.body)
    if data is None or not validate(data, kind="Stretch").ok:
        return None
    return model.Stretch.model_validate(data)


def mode_of(issue: Issue, own_login: str) -> model.Mode | None:
    """The record an issue carries when the blackboard opened it to hold
    the installation's mode."""
    if issue.author != own_login:
        return None
    data = markers.find(markers.MODE, issue.body)
    if data is None or not validate(data, kind="Mode").ok:
        return None
    return model.Mode.model_validate(data)


def incident_of(issue: Issue, own_login: str) -> model.Incident | None:
    """The incident an issue is, when the blackboard opened it as one."""
    if issue.author != own_login:
        return None
    data = markers.find(markers.INCIDENT, issue.body)
    if data is None or not validate(data, kind="Incident").ok:
        return None
    return model.Incident.model_validate(data)


def part_of(issue: Issue) -> model.IssueRef | None:
    """The request an issue was filed as a part of, when its own text says
    so in a typed request."""
    data = markers.find(markers.ASK, issue.body)
    named = ((data or {}).get("request") or {}).get("part_of") if isinstance(data, dict) else None
    if not isinstance(named, dict) or not validate(data, kind="Ask").ok:
        return None
    return model.IssueRef.model_validate(named)


def after_of(issue: Issue) -> list[int]:
    """The parts a part comes after, by number, when its own text says so
    in a typed request."""
    if part_of(issue) is None:
        return []
    named = (markers.find(markers.ASK, issue.body) or {}).get("request", {}).get("after") or []
    return [number for number in named if isinstance(number, int)]


def assessor(who: model.Actor) -> str:
    """The one name an assessor goes by: the person cat asked for, when cat
    asked for one, and otherwise the account."""
    if who.actor_class == "cat" and who.person:
        return f"person:{who.person}"
    return who.account or who.actor_class


def _value(given: object) -> Any:
    return getattr(given, "value", given)


def _marked(view: View, reply: model.Reply) -> None:
    """A mark set, or the marks taken off. A person takes off every mark;
    cat, by itself, only its own."""
    note, who = reply.mark, reply.event.asked_by
    kind = _value(note.mark)
    if kind == "clear":
        view.marks = {} if by_a_person(who) else {name: one for name, one in view.marks.items() if one.a_persons}
        return
    fact = MarkFact(mark=kind, heat=note.heat, whole_line=note.whole_line is not False, by=who,
                    at=reply.event.time, source=reply.answers)
    view.marks["heat" if kind == "heat" else "decision"] = fact


def _count(run_id: str) -> int:
    """A run's place among its request's runs: the number its id ends in."""
    tail = run_id.rsplit("-", 1)[-1]
    return int(tail) if tail.isdigit() else 0


def under_containment(note: model.IncidentNote) -> bool:
    """Whether an incident still holds its item under containment. An
    output changed over and over is an incident and holds nothing."""
    return note.status in ("open", "removed") and not note.item.startswith("output:")


def as_comment(reply: model.Reply, node_id: str = "", comment_id: int = 0) -> Comment:
    """A reply from the blackboard's own store, as the comment it was
    written as.

    The fold below reads a comment for when it was written, and a reply's
    own time is that, to within how long the write took; it is written out
    to the second, as GitHub gives it, so that the times of comments and of
    replies still compare. The ids are the comment the store was told the
    reply was written as, kept because the rules that put a reply back or
    take it away reach it by its id. A reply the store holds and the ledger
    does not has no comment at all, which is the point of the store, and
    then both ids are empty. The body is the ledger's and is never kept:
    what a reply means is read from the reply."""
    at = reply.event.time
    at = at.replace(tzinfo=UTC) if at.tzinfo is None else at.astimezone(UTC)
    return Comment(node_id=node_id, id=comment_id, author="", body="",
                   created_at=at.strftime("%Y-%m-%dT%H:%M:%SZ"))


def of_replies(issue: Issue, held: list[tuple[Comment, model.Reply]]) -> View:
    """The request's state from the blackboard's own copy of its replies,
    without reading a comment. The same fold as `read`, so the two cannot
    drift: what a reply means is said once."""
    return _fold(issue, list(held))


def read(issue: Issue, own_login: str) -> View:
    """The request's state, from the blackboard's replies in order."""
    found = [(comment, reply) for comment in issue.comments if (reply := reply_of(comment, own_login))]
    return _fold(issue, found)


def _fold(issue: Issue, found: list[tuple[Comment, model.Reply]]) -> View:
    view = View(issue=issue)
    found = sorted(found, key=lambda pair: pair[1].event.seq)  # stable: equal numbers keep their place
    seqs = {reply.event.seq for _, reply in found}
    top = max(seqs, default=0)
    view.next_seq = top + 1
    view.gaps = [n for n in range(1, top) if n not in seqs]
    flagged: bool | None = None

    for comment, reply in found:
        view.replies.append((comment, reply))
        view.answered.add(reply.answers)
        if reply.repair is not None and reply.repair.not_enacted:
            view.answered.add(reply.repair.not_enacted)
        if reply.incident is not None:
            view.incidents[reply.incident.item] = reply.incident
        if reply.contained is not None:
            flagged = reply.contained
        if not reply.enacted:
            continue
        if reply.event.event_kind == "answer-recorded":
            view.answer = True
        if (reply.event.event_kind in ("request-filed", "answer-recorded", "state-recorded", "synthesis-recorded",
                                       "procedure-started") and view.filed_by is None):
            view.filed_by = reply.event.asked_by
        if reply.event.event_kind == "synthesis-recorded":
            view.synthesis = True
        if reply.procedure is not None:
            view.procedure = reply.procedure
        if reply.event.event_kind in ("brief-accepted", "state-recorded", "synthesis-recorded"):
            # What the record came from is what the newest Brief, or the record itself, was checked to name.
            view.parents = list(reply.descends_from or [])
        if reply.event.event_kind == "state-recorded":
            view.known, view.provisional = _value(reply.known), bool(reply.provisional)
        elif reply.event.event_kind == "state-confirmed":
            view.provisional = False
        elif reply.event.event_kind == "state-withdrawn":
            view.withdrawn = True
        if reply.mark is not None:
            _marked(view, reply)
        if reply.assessment is not None:
            given = reply.assessment
            if given.withdrawn:
                view.assessments.pop((given.run_id, assessor(given.assessed_by)), None)
            else:
                view.assessments[(given.run_id, assessor(given.assessed_by))] = given
        if reply.mode is not None:
            # On the issue that holds the installation's mode: what the mode is as of this reply.
            view.mode = getattr(reply.mode, "value", reply.mode)
        if reply.stretch is not None:
            view.stretch = reply.stretch
        if reply.event.event_kind == "decision-recorded" and reply.cycle is not None:
            view.decisions[reply.cycle] = reply.answers
        if reply.brief_source:
            view.brief_source = reply.brief_source
        if reply.kept is not None:
            view.kept = reply.kept
        for note in reply.parts or []:
            view.parts[note.number] = note
        if reply.event.event_kind == "launch-held":
            view.held, view.held_by = reply.answers, reply.event.asked_by
        elif reply.event.event_kind in ("launch-recorded", "brief-accepted", "run-cancelled"):
            # Launched, or no longer what the person agreed to.
            view.held = view.held_by = None
        kind = reply.event.event_kind
        if reply.run_id:
            if reply.run_id not in view.runs:
                view.runs[reply.run_id] = RunFacts()
                if view.run_id is None or _count(reply.run_id) > _count(view.run_id):
                    # A new run: what was true of the last one no longer is.
                    view.run_id = reply.run_id
                    view.sent_back = False
                    view.launch_pin = None
                    view.automatic = False
            facts = view.runs[reply.run_id]
            current = reply.run_id == view.run_id
            if reply.pin is not None and reply.pin.purpose == "launch":
                facts.launch = reply.pin
                if current:
                    view.launch_pin = reply.pin
            elif reply.pin is not None and reply.pin.purpose == "failure-report":
                # What the run returned with its report of failure: vouched for, and no result.
                facts.report = reply.pin
            elif reply.pin is not None:
                # An acceptance, or a correction to `done`: either vouches for the Result.
                facts.acceptance = reply.pin
            if reply.outcome:
                facts.outcome = reply.outcome
                facts.cause = reply.cause
            if reply.removed:
                facts.removed = True
            if current and kind == "launch-recorded" and reply.pin is None:
                view.automatic = bool(reply.automatic)
            if current and kind == "result-sent-back":
                view.sent_back = True
        if reply.state:
            view.state = reply.state

    view.launches = len(view.runs)
    if view.incidents:
        view.contained = any(under_containment(note) for note in view.incidents.values())
    else:
        view.contained = bool(flagged)
    return view
