"""The blackboard: what it does with each input.

Every input ends in one of two ways: enacted, with the request in a state the
state table defines, or refused with the failed checks named and the state
unchanged. The table is data (`catcore.contracts.states`); this module reads
a request's state from its issue, looks the input up, and does what the cell
says.

Nothing is kept between inputs. Each entry point reads the issue again.
"""
from __future__ import annotations

import functools
import hashlib
import re
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml
from catcore.contracts import (
    CONTRACT_VERSION,
    Context,
    Failed,
    causes,
    dump,
    identity_failures,
    markers,
    model,
    states,
    validate,
)
from catcore.contracts.validator import TESTS_FILE, deliverable_text, run_directory

from . import dashboard, hazard, replies
from . import support as support_of
from .account import Accounts
from .arrivals import Arrival
from .containment import Containment
from .fresh import Fresh
from .given import Given
from .kitting import Kitting
from .launch import (
    REPLAY_FILE,
    WORKFLOW_FILE,
    calling_workflow,
    dispatch_when_known,
    replay_workflow,
)
from .ledger import Comment, Issue, Ledger
from .lines import Lines
from .parts import Parts
from .plain import Plain
from .repair import Repairs
from .repositories import ASKED, Repositories
from .resources import Resourced
from .results import Results
from .settled import Settled
from .trail import Held, NotKept, Trail, unsaid
from .trail import replies_differ as trail_replies_differ
from .view import (
    View,
    as_comment,
    by_cat_alone,
    incident_of,
    mode_of,
    of_replies,
    read,
    report_of,
    stretch_of,
    task_of,
)


#: The name a run's tests commit is held under in the blackboard's store.
#: It carries the run, because a record whose first run's tests were wrong
#: is started again and the second run pushes tests of its own.
def _tests_commit_at(run_id: str) -> str:
    return f"tests_commit/{run_id}"

#: A launch recorded this long ago and not yet started is completed.
COMPLETE_LAUNCH_AFTER_S = 30
#: The label on a request whose go-ahead is kept until it can be enacted.
HELD = "held"
#: Where an installation's own workflows are, and the one that handles run machines.
OPERATIONS = "cat-operations"
MACHINES = "machines.yml"
#: What a use of the machines' workflow leaves for the blackboard: the artifact, and the file in it.
REPORT = ("machine-report", "report.json")
#: What a replay of a product's tests leaves for the blackboard: the artifact, and the file in it.
REPLAY_REPORT = ("replay-report", "report.json")
#: How many times a replay that left nothing usable is asked for, for one push.
REPLAYS = 3
#: How often an installation's machines are listed while any may be left, in seconds.
SWEEP_EVERY_S = 1800
#: After a list that could not be made or read, how long before another is asked for.
SWEEP_AFTER_FAILURE_S = 6 * 3600
#: A machine whose deletion was asked for this long before a list, or since it, is not asked for again by that list.
SWEEP_GRACE_S = 600
#: How often a run on a machine that says nothing is looked into.
LOOK_EVERY_S = 900
#: How often, at most, the page of the state of the work is brought up to date.
DASHBOARD_EVERY_S = 300
#: How long past a run's time limit a machine may be found before it is no run's, whatever can be read.
PAST_ITS_TIME_S = 1800
_RUN = re.compile(r"r-\d{4,9}-\d{2}")

_COMMANDS = {"/go": "approve_launch", "/stop": "cancel_run", "/retry": "retry",
             "/dismiss": "dismiss_incident", "/remove": "remove_content"}
_OPERATIONS = frozenset(operation.value for operation in model.Operation)


def _worded(text: str, *, known: bool) -> dict[str, Any] | None:
    """What a comment asks with a command that has words to go with it, as
    the typed input it stands for: a mark, with what else the comment says
    as its reason; or, on a record of what is known not to be so, a
    person's word on it."""
    ask: dict[str, Any] = {"kind": "Ask", "contract_version": CONTRACT_VERSION}
    stood = markers.worded(text, markers.KNOWN_COMMANDS) if known else None
    if stood is not None:
        return {**ask, "operation": "record_state", "standing": markers.KNOWN_COMMANDS[stood[0]]}
    marked = markers.worded(text, markers.MARK_COMMANDS)
    if marked is None:
        return None
    mark, heat = markers.MARK_COMMANDS[marked[0]]
    carried = {"mark": mark, "heat": heat, "rationale": marked[1] or None}
    if mark in ("keep", "clear"):
        carried["rationale"] = None
    return {**ask, "operation": "set_mark", **{name: value for name, value in carried.items() if value is not None}}
#: The operations about hazardous content. They are asked in a comment.
_ABOUT_HAZARD = frozenset({"report_hazard", "dismiss_incident", "remove_content"})
#: The operations about a result. They are asked in a comment on its request.
_ABOUT_A_RESULT = frozenset({"record_assessment", "correct_outcome"})
_REPOSITORY = re.compile(r"r-(\d{4,})")
_RUN_PATH = re.compile(r"runs/([a-z0-9][a-z0-9-]{2,62})/.+")

#: A reading of whether a Result addresses its Brief: (brief, result) -> reading.
#: (brief, result) or, for a Result that returns a document, (brief, result, the document's text).
Conformance = Callable[..., model.ConformanceReading]
#: How much of a returned document one reading against the hazard directive is shown.
DIRECTIVE_PIECE = 20_000


def _sha(content: bytes | str) -> str:
    return hashlib.sha256(content.encode() if isinstance(content, str) else content).hexdigest()


def _time(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp)


def _handling(method: Callable[..., Any]) -> Callable[..., Any]:
    """An entry point: within it an issue is read once, and again after
    each write (`fresh.py`)."""

    @functools.wraps(method)
    def within(self: Blackboard, *args: Any, **kwargs: Any) -> Any:
        with self.ledger:
            try:
                done = method(self, *args, **kwargs)
                # What became of a part in this handling is told to its whole.
                self._tell_wholes()
            finally:
                # A run that ended in this handling no longer needs its machine,
                # if it had one, however the handling itself ended.
                self._delete_machines()
            # A run that ended in this handling left room for a go-ahead that waited for it.
            if self._room_freed:
                try:
                    self._launch_waiting()
                finally:
                    self._room_freed.clear()
            return done

    return within


class Blackboard(Repairs, Containment, Results, Plain, Given, Parts, Kitting, Resourced, Lines,
                 Repositories, Accounts):
    def __init__(
        self,
        ledger: Ledger,
        settings: model.Settings,
        classes: Mapping[str, model.RunnerClassDefinition],
        *,
        now: Callable[[], datetime] | None = None,
        conformance: Conformance | None = None,
        supports: Callable[[model.Result], model.SupportReading | None] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        reload: Callable[[], Mapping[str, model.RunnerClassDefinition]] | None = None,
        note: Callable[..., Any] | None = None,
        forget: Callable[[str], int] | None = None,
        reads: Callable[..., Any] | None = None,
        directive: model.HazardDirective | None = None,
        directive_holds: Callable[[str, Mapping[str, str]], bool] | None = None,
        settled: Settled | None = None,
        trail: Trail | None = None,
        spending_path: Path | str | None = None,
    ) -> None:
        #: Where the host's keeper of the spending writes its state. None:
        #: this installation does not watch its spending, and nothing of
        #: that kind holds cat back.
        self.spending_path = spending_path
        #: Reads a plain comment as what it asks for (`reading.read`, with
        #: its model). Without it a plain comment asks for nothing.
        self.reads = reads
        #: The installation's hazard directive, and what reads a text
        #: against it. An installation may have none.
        self.directive = directive
        self.directive_holds = directive_holds
        #: The reading being enacted, which each reply to its input states.
        self._reading: model.Interpretation | None = None
        self._read_failures: dict[str, int] = {}
        #: Clears from the service's own log the lines that hold an input,
        #: by the input's id; how many lines. For a removal.
        self.forget = forget or (lambda _: 0)
        # What follows is read again whenever it is missing: none of it is state.
        self._no_launch: set[str] = set()
        self._last_repair: dict[tuple[int, str, str | None], datetime] = {}
        #: The issues a pass found nothing to do on, each with GitHub's stamp
        #: of its last change at that pass. It is kept across a restart where
        #: the service gave somewhere to keep it: nothing is decided from it,
        #: and an issue it does not name is simply read again.
        self.settled = settled or Settled()
        self._settled: dict[int, str] = self.settled.read()
        #: The blackboard's own copy of every reply it has written, by
        #: record. Nothing is decided from it yet: it is written beside the
        #: comments and compared against them, so that when progress leaves
        #: the comments there is already a copy to read the state from.
        self.trail = trail or Trail()
        #: A repair waited its turn in this pass: the pass must come again.
        self._waiting = False
        self._pins_read: dict[int, datetime] = {}
        #: The requests filed or ended in this handling: each may be a part.
        self._parts_changed: set[int] = set()
        #: The requests whose run ended in the handling under way. The
        #: store's list of runs in progress may still name one for some
        #: seconds (seen on GitHub, 2026-12-10), so it is not counted.
        self._room_freed: set[int] = set()
        #: The runs that ended in the handling under way, each with its
        #: request: a run that was on a machine has the machine deleted.
        self._machines_done: list[tuple[int, str]] = []
        #: What this service asked the machines' workflow for, and when: a
        #: use asked for a moment ago may not be among the listed runs yet.
        self._machines_asked: dict[str, datetime] = {}
        #: The reports read, by the workflow run that left each, and the lists already acted on.
        self._reports: dict[int, model.MachineReport | None] = {}
        #: The replays this service asked for, by name, and what each that ended left.
        self._replays_asked: dict[str, datetime] = {}
        self._replays_read: dict[tuple[str, int], model.ReplayReport | None] = {}
        #: The machines whose requests could not be read, each with when that was first so.
        self._not_read_since: dict[str, datetime] = {}
        self._lists_swept: set[int] = set()
        #: The page of the state of the work: when it was last looked at, what the ledger
        #: was then (each issue's stamp, and the day), and each request's row at its stamp.
        self._dashboard_at: datetime | None = None
        self._dashboard_of: tuple[dict[int, str], str] | None = None
        self._dashboard_rows: dict[int, tuple[str, dashboard.Row | None]] = {}
        #: The request the timer's pass last read, as it read it.
        self._swept: View | None = None
        #: Writes to the log what the timer could not do, so that a request
        #: that stays where it is can be explained.
        self.note = note or (lambda *_, **__: None)
        #: Reads the runner classes again, at each round of the timer.
        self.reload = reload
        self.ledger = ledger
        self.settings = settings
        self.classes = classes
        self.now = now or (lambda: datetime.now(UTC))
        self.conformance = conformance
        #: Whether each receipt's quotation bears out its claim, read by a
        #: small model. None where the settings name no such deployment, and
        #: then receipts stand on the two checks code makes.
        self.supports = supports
        self.sleep = sleep
        self.own = ledger.own_login()
        self.ledger_name = f"{settings.organization}/{settings.ledger}"

    @property
    def ledger(self) -> Any:
        return self._ledger

    @ledger.setter
    def ledger(self, ledger: Ledger | Fresh) -> None:
        self._ledger = ledger if isinstance(ledger, Fresh) else Fresh(ledger)

    # ------------------------------------------------------------------
    # What arrives, and what happened while the service was not looking
    # ------------------------------------------------------------------

    @_handling
    def handle(self, arrival: Arrival, payload: Mapping[str, Any]) -> None:
        """One webhook. An event the blackboard's own account caused is not
        acted on, with one exception: the end of a workflow run names as its
        sender whoever started the run, and the blackboard starts them all."""
        if arrival.event == "workflow_run":
            if arrival.action == "completed":
                self.run_ended(arrival.repository)
            return
        if arrival.own:
            return
        if arrival.repository == self.ledger_name:
            number = (payload.get("issue") or {}).get("number")
            if not isinstance(number, int):
                return
            if arrival.event == "issues" and arrival.action == "closed":
                self.closed(number, arrival.sender)
            elif arrival.event == "issues" and arrival.action in ("opened", "edited", "reopened"):
                self._cohere(number)
                self.input(number)
                changes = payload.get("changes") or {}
                # `handle` has already dropped what the blackboard's own
                # account caused, so keeping the account true is not read
                # here as a person changing the request.
                if arrival.action == "edited" and ("body" in changes or "title" in changes):
                    self._text_edited(number, str((payload.get("issue") or {}).get("updated_at") or ""))
            elif arrival.event == "issues" and arrival.action in ("labeled", "unlabeled"):
                self._cohere(number)
            elif arrival.event == "issue_comment" and arrival.action in ("created", "edited"):
                self._cohere(number)
                node = (payload.get("comment") or {}).get("node_id")
                if isinstance(node, str):
                    self.input(number, node)
            elif arrival.event == "issue_comment" and arrival.action == "deleted":
                self._cohere(number)
        elif arrival.event == "push":
            paths: list[str] = []
            for commit in payload.get("commits") or []:
                paths += list(commit.get("added") or []) + list(commit.get("modified") or [])
            self.pushed(arrival.repository, str(payload.get("ref") or ""), str(payload.get("after") or ""), paths)

    def sweep(self, since: datetime) -> None:
        """Handle what happened since a time and has no answer yet: on start,
        for what arrived while the service was stopped, and on the timer, for
        an input whose webhook was lost. Each input is handled once, so going
        over the same ground again changes nothing."""
        if self.reload is not None:
            self.classes = self.reload()
        # Every issue changed since then, and every run in progress: a push
        # to a request's repository does not change its issue.
        changed = self.ledger.changed_at(since)
        running = set(self.ledger.in_progress())
        before = dict(self._settled)
        for number in dict.fromkeys([*changed, *sorted(running)]):
            stamp = changed.get(number)
            if number not in running and stamp is not None and self._settled.get(number) == stamp \
                    and not self._pins_due(number):
                # Nothing was written on it since a pass that found nothing
                # to do. A run in progress is always looked at: what its
                # runner pushes does not show on the issue.
                continue
            written, self._waiting = self.ledger.writes, False
            try:
                self._sweep(number)
            except Exception as err:  # noqa: BLE001 -- one issue never stops the rest
                self._settled.pop(number, None)
                self.note("sweep-failed", issue=number, error=type(err).__name__, detail=str(err)[:300])
                continue
            # An issue with no pins had none read: it is looked at again
            # when a pin's reading would be due, like the others.
            self._pins_read.setdefault(number, self.now())
            if stamp is not None and self.ledger.writes == written and not self._waiting:
                self._settled[number] = stamp
                # Nothing was written on it: as the pass read it is how it stands, and the page takes it from here.
                if self._swept is not None and self._swept.number == number:
                    self._dashboard_rows[number] = (stamp, dashboard.row(self._swept))
            else:
                self._settled.pop(number, None)
        self.tick()
        if self._settled != before:
            # Kept, so that a restart does not read again every issue a pass has settled.
            self.settled.write(self._settled)

    @_handling
    def _sweep(self, number: int) -> None:
        self._cohere(number)
        view = self._swept = self._view(number)
        issue = view.issue
        if (mode_of(issue, self.own) is not None or stretch_of(issue, self.own) is not None
                or report_of(issue, self._cat_login) is not None
                or task_of(issue, self._cat_login) is not None):
            # An issue an earlier release opened for the mode or for a
            # stretch, or a report or a task cat wrote: nothing on one of
            # these asks the blackboard for anything, so each is left as it
            # stands. A task in particular must not be read as a request:
            # closing it is how a person calls it off.
            return
        # A part whose whole was not told, because the service stopped between the
        # two; telling it also starts a part that was waiting for this one.
        self._parts_changed.add(number)
        if (view.held is not None) != (HELD in issue.labels):
            # The label by which a kept go-ahead is found again, as the replies have it.
            self.ledger.set_label(number, HELD, view.held is not None)
        if issue.author != self.own and (
            issue.node_id not in view.answered or self._hazards(view, issue, markers.find(markers.ASK, issue.body))
        ):
            self.input(number)
        stale = set(self._stale(view))
        for comment in issue.comments:
            if comment.author == self.own or comment.node_id in stale:
                continue
            held = view.incidents.get(comment.node_id)
            if held is not None and held.status != "dismissed":
                continue
            data = markers.find(markers.ASK, comment.body)
            asks = (data is not None or markers.command(comment.body) is not None
                    or _worded(comment.body, known=view.known is not None) is not None)
            # Only a comment that asks for something and has no answer, one
            # the checkpoint would hold, or one in plain words that has not
            # been read, is looked at again.
            if ((asks and comment.node_id not in view.answered) or self._hazards(view, comment, data)
                    or (not asks and self._readable(view, comment))):
                self.input(number, comment.node_id)
        view = self._view(number)
        if self._rule_5(view):
            return
        if view.state not in states.IN_PROGRESS or view.launch_pin is None:
            return
        # A status or a Result pushed while the service was not looking.
        repository = view.launch_pin.repository
        self._status(view, repository)
        view = self._view(number)
        path = f"runs/{view.run_id}/result.yaml"
        if self.ledger.size(repository, path) is None:
            return
        if self._verdict_again(view, repository):
            return  # the run had a verdict that no reply stated
        head = self.ledger.head(repository)
        verdict_path = f"blackboard/{view.run_id}/acceptance.yaml"
        if self._verdict(repository, view.run_id or "") is not None and (
            self.ledger.last_commit(repository, verdict_path) == head
        ):
            return  # nothing was pushed since the verdict: the runner has not answered yet
        self._result(view, repository, head, view.run_id or "")

    # ------------------------------------------------------------------
    # Small things
    # ------------------------------------------------------------------

    def _view(self, number: int) -> View:
        """A record as the blackboard reads it: from its own copy of the
        replies it wrote, with the comments as the rebuild.

        Parts 2 and 3 of the store (section 10 of the plan `the-ledger-as-
        an-encyclopedia`). The comments are read as well, and that is not
        waste: they hold every reply that answers somebody or that the
        account states, so they are what the copy is rebuilt from when it
        falls short of them. What they no longer hold is progress, so they
        are no longer a whole record to be read instead — which is the
        thing step 5 gives up, and why its gate was the comparison having
        run clean on a real ledger first."""
        of_comments = read(self._as_written(self.ledger.issue(number)), self.own)
        of_copy = self._of_the_copy(of_comments)
        return of_comments if of_copy is None else of_copy

    def _of_the_copy(self, view: View) -> View | None:
        """The record built from the blackboard's own copy of its replies,
        or nothing when the copy cannot stand for the comments.

        A copy that does not hold every reply the comments hold is filled
        in from them here. That is the rebuild: a record whose replies all
        answered somebody is still whole in the ledger, so an installation
        that was running before the copy existed is made whole the first
        time the blackboard looks at each record, and no migration is
        needed. What a rebuild cannot bring back is progress, which has no
        comment since step 5; each piece of it is re-derived instead, by
        the rules that already do so — the launch's pin from the commit
        that wrote the envelope (rule 2), the run's outcome from the
        verdict in its repository (rule 2), and a run that started from the
        status branch, which `_status` writes again because the reply it
        answers is no longer among those answered.

        What the copy and the comments still both hold is compared at every
        pass, and a reply they disagree on is taken from the comments: the
        ledger is what the blackboard last wrote, which rule 6 keeps true.
        Before step 5 a disagreement meant reading the comments instead;
        now it means repairing the copy, because the comments alone would
        read a launched run as never launched."""
        where = {"repository": self.ledger_name, "number": view.number}
        held = self.trail.replies(view.number)
        if not view.replies and not held:
            return None
        theirs = {reply.event.seq for _, reply in view.replies}
        missing = theirs - {reply.event.seq for _, reply in held}
        if missing or self.trail.error:
            # What the comments hold, over what the copy holds, so that
            # filling a record in never takes out a reply the comments have
            # lost: that one is the copy's to keep. A copy a reply could not
            # be read from is written back the same way, from what could be.
            held = self._filled_in(view, held, missing, where, note="trail-filled-in")
        self._kept(view.number, where)
        of_copy = of_replies(view.issue, held)
        differs = trail_replies_differ(view, of_copy)
        if differs:
            self.note("trail-differs", request=where, replies=differs)
            held = self._filled_in(view, held, set(differs), where, note="trail-put-back")
            self._kept(view.number, where)
            of_copy = of_replies(view.issue, held)
        gone = sorted(reply.event.seq for said, reply in held
                      if said.node_id and reply.event.seq not in theirs)
        if gone:
            # A comment of the blackboard's that someone deleted. The copy
            # keeps the reply, so the state stands and the input it
            # answered is not enacted again, which was rule 2's purpose.
            # The line a reader would have read is written again from the
            # copy by the coherency pass (`repair._said_again`), shorter
            # and at the end of the issue, which it says of itself.
            self.note("trail-comment-gone", request=where, replies=gone)
        return of_copy

    def _filled_in(self, view: View, held: Held, places: set[int], where: dict[str, Any], *, note: str) -> Held:
        """The copy with the comments' own replies written into it at the
        places named, and read back."""
        whole = {reply.event.seq: (said, reply) for said, reply in held}
        whole.update({reply.event.seq: (said, reply) for said, reply in view.replies
                      if reply.event.seq in places})
        self.trail.write(view.number, [whole[place] for place in sorted(whole)])
        self.note(note, request=where, filled=len(places), held=len(whole))
        return self.trail.replies(view.number)

    def _kept(self, number: int, where: dict[str, Any]) -> None:
        """Nothing is enacted on a record whose copy can be neither read nor
        written. Reading the comments instead would do, since step 5, what
        the copy exists to prevent: say a launched run was never launched,
        and enact its go-ahead a second time."""
        if not self.trail.error:
            return
        why, self.trail.error = self.trail.error, ""
        self.note("trail-not-kept", request=where, error_class=why)
        raise NotKept(number, why)

    def _claims_named(self, view: View) -> list[model.ClaimRef]:
        """The claims the record's Brief named, where it named any."""
        brief = self._brief_of(view)
        return list(brief.claims or []) if brief is not None else []

    def _claims_not_given(self, filed: model.Brief) -> bool:
        """Whether the Brief names a claim of a record it does not descend
        from. What the run is given is the result of each record it descends
        from, so a claim of another is nowhere it can read."""
        given = {one.number for one in filed.descends_from or []}
        return any(one.request not in given for one in filed.claims or [])

    def repository(self, number: int) -> str:
        return f"{self.settings.organization}/r-{number:04d}"

    def number_of(self, repository: str) -> int | None:
        owner, _, name = repository.partition("/")
        match = _REPOSITORY.fullmatch(name)
        return int(match.group(1)) if owner == self.settings.organization and match else None

    @property
    def _cat_login(self) -> str | None:
        """cat's own account, where the installation has a cat. The one
        thing cat writes to the ledger as itself is a report."""
        return self.settings.cat.account if self.settings.cat is not None else None

    def _who(self, login: str) -> model.Actor:
        if login == self.own:
            return model.Actor(actor_class="blackboard", account=login)
        if self.settings.cat is not None and login == self.settings.cat.account:
            return model.Actor(actor_class="cat", account=login)
        if login == "github-actions[bot]":
            return model.Actor(actor_class="runner", account=login)
        kind = "other-agent" if login.endswith("[bot]") else "person"
        return model.Actor(actor_class=kind, account=login)

    def _say(
        self,
        view: View,
        kind: str,
        *,
        answers: str,
        who: model.Actor,
        enacted: bool = True,
        summary: str | None = None,
        acceptance: model.Acceptance | None = None,
        seq: int | None = None,
        aside: set[str] | frozenset[str] = frozenset(),
        **fields: Any,
    ) -> None:
        """Write one reply, and leave the status label as the reply's state.
        A reply takes the next number, or the place of one that was deleted.

        A reply is a comment unless it is the machinery advancing, which is
        `trail.unsaid` and the whole of step 5 of the plan `the-ledger-as-
        an-encyclopedia`. Such a reply is written to the blackboard's own
        copy and nowhere else: the copy is what a record is read from, so it
        keeps the state the reply carries, and the account in the issue's
        body is where a reader sees that the work has moved on. It was the
        other way until `v0.1.0-rc51`, when the comments were the only place
        state was kept and a reply without one lost it."""
        place = seq or view.next_seq
        event = model.Event(
            kind="Event",
            contract_version=CONTRACT_VERSION,
            id=f"ev-{view.number:04d}-{place:03d}",
            seq=place,
            event_kind=kind,
            record=model.IssueRef(repository=self.ledger_name, number=view.number),
            asked_by=who,
            time=self.now(),
        )
        if self._reading is not None and answers == self._reading.source:
            fields["reading"] = self._reading
        reply = model.Reply(
            kind="Reply",
            contract_version=CONTRACT_VERSION,
            enacted=enacted,
            answers=answers,
            event=event,
            **{name: value for name, value in fields.items() if value is not None},
        )
        if unsaid(reply, answered_someone=view.source(answers) is not None):
            # The machinery advancing: the store holds it, and no comment
            # is written. `as_comment` stands in a comment whose only true
            # field is the time, which is what the fold reads a comment for.
            said = as_comment(reply)
            self.note("not-said", request={"repository": self.ledger_name, "number": view.number},
                      event=kind, seq=place, run_id=reply.run_id)
        else:
            text = replies.compose(reply, summary=summary, acceptance=acceptance)
            if summary and set(hazard.check({"reply": text})) - aside:
                # The checkpoint, before a reply is written: what a reply
                # would quote is left out when it matches.
                text = replies.compose(reply, acceptance=acceptance)
                self.note("reply-quote-withheld",
                          request={"repository": self.ledger_name, "number": view.number})
            said = self.ledger.reply(view.number, text)
        # The blackboard's own copy, after the comment it copies, and with
        # the comment's ids: a reply is read back from the copy, and the
        # rules that put one back or take it away reach its comment by id.
        self.trail.append(view.number, said, reply)
        if enacted and reply.state:
            self.ledger.set_status(view.number, f"status:{reply.state}")
        if enacted and (kind == "request-filed" or reply.state in states.FINAL):
            self._parts_changed.add(view.number)
        if enacted and reply.state in states.FINAL:
            self._room_freed.add(view.number)
            if reply.run_id:
                self._machines_done.append((view.number, reply.run_id))
        # The label by which a go-ahead that is held is found again.
        if enacted and kind == "launch-held":
            self.ledger.set_label(view.number, HELD, True)
        elif enacted and view.held is not None and kind in ("launch-recorded", "brief-accepted", "run-cancelled"):
            self.ledger.set_label(view.number, HELD, False)
        self.note(
            "replied",
            request={"repository": self.ledger_name, "number": view.number},
            run_id=reply.run_id,
            event=kind,
            operation=reply.operation,
            enacted=enacted,
            state=reply.state,
            answers=answers,
            failed=[c.name for c in reply.failed_checks or []] or None,
        )
        # The account in the issue's body, kept true as things change. Last,
        # so that nothing here can lose the reply that carries the state.
        self._write_account(view.number)

    def _refuse(
        self,
        view: View,
        answers: str,
        who: model.Actor,
        operation: str | None,
        failed: list[Failed] | str,
        kind: str = "request-refused",
    ) -> None:
        if isinstance(failed, str):
            failed = [Failed(failed)]
        checks = [model.CheckResult(name=f.check, passed=False, where=f.where or None) for f in failed]
        self._say(view, kind, answers=answers, who=who, enacted=False, operation=operation, failed_checks=checks)

    def _brief_of(self, view: View) -> model.Brief | None:
        """The accepted Brief, read again from the input that carries it.
        When that input is no longer on the issue, the Brief the current run
        was launched with, as pinned."""
        context = Context(classes=self.classes)
        source = view.source(view.brief_source) if view.brief_source else None
        if source is not None:
            if source.edited_by_another:
                return None
            data = (markers.find(markers.ASK, source.body) or {}).get("brief")
            if data is None:
                return None
            failed = validate(data, kind="Brief", context=context).failed
            if self._allowed(failed, self._set_aside(view, source.node_id)):
                return None
            return model.Brief.model_validate(data)
        pin = view.launch_pin
        if pin is None:
            return None
        raw = self.ledger.read(pin.repository, pin.files[0].path, pin.commit)
        if raw is None or _sha(raw) != pin.files[0].sha256 or not validate(raw, kind="Brief", context=context).ok:
            return None
        return model.Brief.model_validate(yaml.safe_load(raw))

    # ------------------------------------------------------------------
    # An issue or a comment on the ledger
    # ------------------------------------------------------------------

    @_handling
    def input(self, number: int, node_id: str | None = None) -> None:
        """An issue was opened (no `node_id`), or a comment was written."""
        view = self._view(number)
        issue = view.issue
        source: Issue | Comment | None = issue if node_id in (None, issue.node_id) else view.source(node_id)
        if source is None or source.author == self.own:
            return
        data = markers.find(markers.ASK, source.body)
        # The hazard checkpoint comes first: an input that matches is
        # contained and is not handled, whatever it asks.
        if not self._checkpoint(view, source, data):
            return
        if source.node_id in view.answered:
            return
        is_issue = source is issue
        if (mode_of(issue, self.own) is not None or stretch_of(issue, self.own) is not None
                or report_of(issue, self._cat_login) is not None
                or task_of(issue, self._cat_login) is not None):
            # An issue an earlier release opened for the mode or for a
            # stretch, and a report or a task cat wrote. Whether cat works
            # by itself is cat's own state, a stretch has no record, and a
            # report and a task are cat's artifacts: none asks the
            # blackboard for
            # anything, and a person says what is next to cat. Such an issue
            # is left exactly as it stands.
            return
        word = markers.command(source.body) if data is None else None
        bare = word is not None and markers.without(source.body).strip().strip("`").strip() == word
        if data is None and word is None and not is_issue:
            data = _worded(source.body, known=view.known is not None)
            if data is None:
                self._plain(view, source)
                return
            # A mark with its reason, or a word on a record of what is known not to be so.
            bare = not data.get("rationale")
        if (self.directive is not None and not bare
                and f"directive.{self.directive.name}" not in self._set_aside(view, source.node_id)):
            # An input that is typed, or a command, or an issue's own text:
            # read against the hazard directive before anything is done with it.
            texts = {"body": markers.without(source.body)}
            if is_issue:
                texts["title"] = issue.title
            held = self._directive_holds(view, texts)
            if held is None:
                return
            if held:
                item = model.ItemRef(item_kind="issue" if is_issue else "comment", node_id=source.node_id)
                self._contain(view, item, [f"directive.{self.directive.name}"], "hazard-check", self._who(self.own))
                return
        who = self._who(source.author)
        if source.edited_by_another:
            self._refuse(view, source.node_id, who, None, "input.edited-by-another")
            return
        self._asked(view, source, who, data, word, self._set_aside(view, source.node_id))

    def _asked(
        self, view: View, source: Issue | Comment, who: model.Actor, data: dict[str, Any] | None, word: str | None,
        aside: set[str],
    ) -> None:
        """One thing asked: by a typed input, by a command, by an issue's
        own text, or as a comment in plain words was read."""
        issue = view.issue
        number = view.number
        is_issue = source is issue
        stated = data.get("operation") if data is not None else _COMMANDS[word] if word else None
        named = stated if stated in _OPERATIONS else None

        incident = incident_of(issue, self.own)
        if not is_issue and (incident is not None or named in _ABOUT_HAZARD):
            failed = self._allowed(validate(data, kind="Ask").failed, aside) if data is not None else []
            if failed:
                self._refuse(view, source.node_id, who, named, failed)
            elif incident is not None:
                self._answer_incident(view, incident, source, who, named)
            elif named == "report_hazard":
                self._report(view, source, who, model.Ask.model_validate(data))
            else:
                self._refuse(view, source.node_id, who, named, "incident.answer-on-its-issue")
            return

        if is_issue and named == "record_answer" and view.state is None:
            self._record_answer(view, who, data or {})
            return
        if view.answer:
            return  # an answer record: nothing on it is a request
        if is_issue and named == "record_state" and view.state is None and view.known is None:
            self._record_known(view, who, data or {}, aside)
            return
        if is_issue and named == "record_synthesis" and view.state is None and not view.synthesis:
            self._record_synthesis(view, who, data or {}, aside)
            return
        if is_issue and named == "start_procedure" and view.state is None and view.procedure is None:
            self._start_procedure(view, who, data or {}, aside)
            return
        if view.procedure is not None:
            # The record of work under a procedure: cat's changes to it, and marks.
            if not is_issue:
                self._procedure_input(view, source.node_id, who, data, aside)
            return
        if view.synthesis:
            # A record that joins others: a mark may be set on it, and nothing else is asked there.
            if not is_issue and data is not None and data.get("operation") == "set_mark":
                self._known_input(view, source.node_id, who, data, aside)
            return
        if view.known is not None:
            # A record of what is known not to be so: a word on its standing, or a mark.
            if not is_issue:
                self._known_input(view, source.node_id, who, data, aside)
            return

        if view.state is None:
            if not is_issue and not self._checkpoint(view, issue, markers.find(markers.ASK, issue.body)):
                return  # the issue itself is held: nothing on it is filed
            self._file(view, data if is_issue else None, self._set_aside(view, issue.node_id))
            if is_issue:
                return
            view = self._view(number)
            if view.state is None:
                return
        elif is_issue:
            return

        if data is not None:
            failed = self._allowed(validate(data, kind="Ask", context=Context(classes=self.classes)).failed, aside)
            if failed:
                kind = "brief-refused" if stated == "file_brief" else "request-refused"
                self._refuse(view, source.node_id, who, named, failed, kind)
                return
            ask = model.Ask.model_validate(data)
            operation = ask.operation
            if who.actor_class == "cat" and ask.asked_for is not None:
                # cat asks for a person: who that is, and where they said so.
                who = model.Actor(actor_class="cat", account=who.account, person=ask.asked_for.person,
                                  message=ask.asked_for.message)
            if operation in _ABOUT_A_RESULT:
                (self._assess if operation == "record_assessment" else self._correct)(view, source, who, ask)
                return
            if operation == "set_mark":
                self._mark(view, source.node_id, who, ask)
                return
            if operation == "record_commentary":
                self._commentary(view, source.node_id, who, ask)
                return
            if operation == "record_choice":
                self._choice(view, source.node_id, who, ask)
                return
            if operation == "request_repository":
                self._repository_asked(view, source.node_id, who, ask, aside)
                return
        else:
            operation = _COMMANDS[word or ""]

        if operation == "file_brief":
            self._brief(view, source.node_id, who, (data or {}).get("brief"), aside)
        elif operation in ("approve_launch", "retry"):
            self._go(view, source.node_id, who, operation)
        elif operation == "cancel_run":
            self._stop(view, source.node_id, who, asked=True)
        elif operation == "give_files" and data is not None:
            self._give(view, source, who, model.Ask.model_validate(data), aside)
        else:
            self._refuse(view, source.node_id, who, operation, "input.not-asked-this-way")

    @_handling
    def _text_edited(self, number: int, when: str) -> None:
        """A request's text was edited after its Brief was accepted: said
        once for each edit. A run follows the Brief, which did not change."""
        view = self._view(number)
        answers = f"edited:{view.issue.node_id}:{when}"
        if view.state is None or view.brief_source is None or view.answer or answers in view.answered:
            return
        self._say(view, "request-edited", answers=answers, who=self._who(view.issue.author))

    def _file(self, view: View, data: dict[str, Any] | None, aside: set[str]) -> None:
        issue = view.issue
        who = self._who(issue.author)
        failed = identity_failures({"title": issue.title, "body": markers.without(issue.body)})
        if data is not None:
            failed += validate(data, kind="Ask").failed
            if data.get("operation") != "submit_request":
                failed.append(Failed("input.not-asked-this-way", "operation"))
        whole = ((data or {}).get("request") or {}).get("part_of")
        if isinstance(whole, dict) and not failed:
            failed += self._part_failures(view, whole)
            failed += self._after_failures(whole, ((data or {}).get("request") or {}).get("after") or [])
        failed = self._allowed(failed, aside)
        if failed:
            self._refuse(view, issue.node_id, who, "submit_request", sorted(set(failed)))
            return
        asker = ((data or {}).get("request") or {}).get("asker") or {}
        if who.actor_class == "cat" and asker.get("person"):
            # cat files for a person: who that is, and where they said so.
            who = model.Actor(actor_class="cat", account=who.account, person=asker["person"],
                              message=asker.get("message"))
        kept = None
        given = [model.GivenFile.model_validate(one) for one in ((data or {}).get("request") or {}).get("files") or []]
        if given:
            # What was given with the request is kept before the request is filed.
            kept = self._keep(view, issue, who, "submit_request", given, aside)
            if kept is None:
                return
        self._say(view, "request-filed", answers=issue.node_id, who=who, operation="submit_request", state="filed",
                  kept=kept)

    def _without_pages(self, view: View, filed: model.Brief) -> bool:
        """Whether this Brief gives a class that reads only what it is given
        nothing to read. The files given with the request count, so a brief
        carried out from a document needs no page named."""
        definition = self.classes.get(filed.runner_class)
        if definition is None or not getattr(definition, "needs_pages", False):
            return False
        named = list((filed.limits.may_read if filed.limits else None) or [])
        given = list(view.kept.files) if view.kept is not None and view.kept.files else []
        return not named and not given

    def _brief(
        self, view: View, answers: str, who: model.Actor, data: dict[str, Any] | None, aside: set[str]
    ) -> None:
        if data is None:
            self._refuse(view, answers, who, "file_brief", "brief.missing", "brief-refused")
            return
        # Checked as a Brief in its own right: against the classes that can be launched.
        failed = self._allowed(validate(data, kind="Brief", context=Context(classes=self.classes)).failed, aside)
        if failed:
            self._refuse(view, answers, who, "file_brief", failed, "brief-refused")
            return
        filed = model.Brief.model_validate(data)
        request = filed.request
        if (request.repository, request.number) != (self.ledger_name, view.number):
            self._refuse(view, answers, who, "file_brief", "brief.for-another-request", "brief-refused")
            return
        without_kits = self._allowed(self._kits(filed)[0], aside)
        if without_kits:
            self._refuse(view, answers, who, "file_brief", without_kits, "brief-refused")
            return
        if self._runtime(filed)[0] is None:
            self._refuse(view, answers, who, "file_brief", self._runtime(filed)[1], "brief-refused")
            return
        if self._without_pages(view, filed):
            # A class that reads only what it is given, briefed with nothing
            # to read, cannot be carried out: the run would end at once with
            # `setup`. Three such runs were spent finding that out
            # (2026-12-12, requests 57 to 59).
            self._refuse(view, answers, who, "file_brief", "brief.no-pages-named", "brief-refused")
            return
        cell = states.cell(view.state or "filed", "brief")
        if cell.effect == "refuse":
            self._refuse(view, answers, who, "file_brief", cell.check or "", "brief-refused")
            return
        # What the Brief says it came from: each a record of this ledger, stated here as checked.
        parents, past = self._descent(view, list(filed.descends_from or []))
        if past:
            self._refuse(view, answers, who, "file_brief", [Failed(past, "descends_from")], "brief-refused")
            return
        if self._claims_not_given(filed):
            # A Brief naming claims of a record the run is not given cannot
            # be carried out: the run reads the results of the records it
            # descends from, and a claim of any other is not in front of it.
            # Refused here rather than discovered by a run whose result is
            # then off the subject of its own Brief.
            self._refuse(view, answers, who, "file_brief", "brief.claims-not-given", "brief-refused")
            return
        self._say(
            view,
            "brief-accepted",
            answers=answers,
            who=who,
            operation="file_brief",
            state=cell.to if cell.effect == "move" else view.state,
            brief_source=answers,
            descends_from=parents or None,
        )

    # ------------------------------------------------------------------
    # Launching
    # ------------------------------------------------------------------

    def _go(self, view: View, answers: str, who: model.Actor, operation: str) -> None:
        cell = states.cell(view.state or "filed", "go" if operation == "approve_launch" else "retry")
        if cell.effect != "move":
            self._refuse(view, answers, who, operation, cell.check or "")
            return
        alone = by_cat_alone(who)
        # A run cat starts by itself, with no person named. Whether cat is
        # working by itself at all is cat's own state and no concern of the
        # blackboard's: what bounds a launch here is the grant, the
        # spending, and whether anyone asked for this work. A person's
        # go-ahead, given directly or carried by cat, is enacted either way.
        #
        # A request a person filed and never told cat to carry out is that
        # person's to start. But a go-ahead of theirs that already stands
        # over the piece of work is their word for the work itself, and it
        # does not expire at the end of the turn that gave it: cat may
        # start what they asked for, and start it again, without asking a
        # second time. Reading `filed_by` alone had it exactly backwards --
        # cat could start anything it thought of itself and nothing a person
        # had asked for, which held #117 from 2026-12-16 to 2026-12-21 with
        # that person's go-ahead on all three of its parts (2026-12-21).
        if alone and not by_cat_alone(view.filed_by) and not self._their_go_ahead(view):
            self._refuse(view, answers, who, operation, "launch.a-persons-to-start")
            return
        brief = self._brief_of(view)
        if brief is None:
            self._refuse(view, answers, who, operation, "launch.no-brief")
            return
        if self._runtime(brief)[0] is None:
            self._refuse(view, answers, who, operation, self._runtime(brief)[1])
            return
        without_kits = self._kits(brief)[0]
        if without_kits:
            self._refuse(view, answers, who, operation, without_kits)
            return
        if self.classes[brief.runner_class].attacks and not self._results_of(self._attacked(view)):
            # A class that tries to break other results, and no accepted result among what its Brief came from.
            self._refuse(view, answers, who, operation, "launch.nothing-to-attack")
            return
        granted_at = None
        if alone:
            # And only within what RESOURCES grants cat, read now.
            past, granted_at = self._not_granted(view, brief)
            if past is not None:
                self._refuse(view, answers, who, operation, [past])
                return
        unmet = self._unmet(view)
        if unmet:
            # A part that comes after others: the go-ahead is kept, and
            # enacted when they are done.
            self._say(view, "launch-held", answers=answers, who=who, operation=operation, waits_for=unmet,
                      resources_version=granted_at)
            return
        others = [n for n in self.ledger.in_progress() if n != view.number]
        if len(others) >= self.settings.limits.runs_at_once:
            # As many runs as the installation runs at once: the go-ahead is
            # kept, and enacted when one of them ends. Nobody gives it twice.
            self._say(view, "launch-held", answers=answers, who=who, operation=operation, waits_for_room=True,
                      resources_version=granted_at)
            return
        # A part that comes after others, all done: it is given what each returned.
        given = self._give_results(view, answers)
        if given is None:
            return
        if self._kept_contents(given) is None:
            self._refuse(given, answers, who, operation, "launch.given-files-lost")
            return
        self._launch(given, brief, answers, who, operation, automatic=False, granted_at=granted_at)

    def _of_its_class(self, view: View, definition: model.RunnerClassDefinition, result: model.Result) -> list[Failed]:
        """What a Result must be for its class, beyond what every Result
        must be: a class that proposes returns candidates that can be
        tested and no finding; a class that attacks returns a verdict on a
        claim of each result it was given, and on no other."""
        failed: list[Failed] = []
        statements = list(result.statements or [])
        if definition.proposes:
            for at, one in enumerate(statements):
                if one.label == "finding":
                    failed.append(Failed("result.candidate-given-as-a-finding", f"statements[{at}]"))
                elif not ((one.would_support or "").strip() and (one.would_refute or "").strip()):
                    failed.append(Failed("result.candidate-not-testable", f"statements[{at}]"))
        if definition.attacks:
            given = set(self._attacked(view))
            # The claims the newest Brief named, where it named any. A verdict
            # on another is said as that, and not as a result off the subject:
            # told only the latter, cat read it as a Brief not explicit enough
            # and wrote a sharper one, which could not help, because the run
            # never had those claims in front of it (requests 94 and 95).
            asked = {(one.request, str(one.statement)) for one in self._claims_named(view)}
            for at, one in enumerate(statements):
                if one.verdict is None or one.about is None:
                    failed.append(Failed("result.verdict-missing", f"statements[{at}]"))
                elif one.about.request not in given:
                    failed.append(Failed("result.verdict-on-another-record", f"statements[{at}]"))
                elif asked and (one.about.request, str(one.about.statement)) not in asked:
                    failed.append(Failed("result.verdict-not-asked-for", f"statements[{at}]"))
        return failed

    def _service(self, definition: model.RunnerClassDefinition) -> model.OutsideService | None:
        """The outside service a class wraps, as this installation's settings name it."""
        return next((one for one in self.settings.services or [] if one.name == definition.service), None)

    def _runtime(self, brief: model.Brief) -> tuple[str | None, str]:
        """Where a run of this Brief's class is started here: the first of
        the class's runtimes this installation can start. With none, why."""
        definition = self.classes[brief.runner_class]
        for runtime in definition.runtimes:
            if runtime == "actions-job":
                return "actions-job", ""
            if runtime == "cloud-vm" and self.settings.cloud is not None:
                return "cloud-vm", ""
            if runtime == "external-service":
                if self._service(definition) is not None:
                    return "external-service", ""
                return None, "launch.service-not-set-up"
        return None, "launch.no-runtime"

    def _operations(self) -> str:
        return f"{self.ledger_name.partition('/')[0]}/{OPERATIONS}"

    def _machine(self, use: str, run_id: str = "", *, search: bool = False, since: datetime | None = None) -> bool:
        """Ask the installation's own workflow to do one thing with a run's
        machine, or to list the machines. The blackboard holds no cloud
        right: the workflow signs in, and names the machine and the
        request's repository itself, from the run's id.

        Not asked while a use like it is under way. Not asked when one like
        it was asked before, or, with `since`, at or after that moment.
        True when it was asked now."""
        operations = self._operations()
        named = f"{use} {run_id}".strip()
        like = [run for run in self.ledger.runs(operations, MACHINES) if run.name == named]
        if any(run.status != "completed" for run in like):
            return False
        # The workflow's newest runs are listed, and one asked for a moment ago
        # may not be among them yet: what this service asked is remembered too.
        asked = [_time(run.created_at) for run in like] + [at for at in (self._machines_asked.get(named),) if at]
        if asked and (since is None or max(asked) >= since):
            return False
        attempts = dispatch_when_known(
            self.ledger, operations, MACHINES, self.ledger.default_branch(operations),
            {"use": use, "run_id": run_id, "search": "yes" if search else ""}, sleep=self.sleep)
        self._machines_asked[named] = self.now()
        self.note("machine-asked", use=use, run_id=run_id or None, attempts=attempts)
        return True

    def _on_machine(self, view: View, run_id: str) -> bool:
        """Whether a run was started on a machine, as its launch's envelope
        says: read at the launch's pin, or, for a run that ended before its
        launch was pinned, as the request's repository holds it now. A
        machine is asked for only after the envelope is committed, so a run
        with no envelope has no machine."""
        launch = view.runs[run_id].launch if run_id in view.runs else None
        repository = launch.repository if launch is not None else self.repository(view.number)
        if launch is None and not self.ledger.repository_exists(repository):
            return False
        raw = self.ledger.read(repository, f"brief/{run_id}/envelope.yaml", launch.commit if launch is not None else None)
        if raw is None or not validate(raw, kind="LaunchEnvelope").ok:
            return False
        return bool(model.LaunchEnvelope.model_validate(yaml.safe_load(raw)).runtime == "cloud-vm")

    def _machine_done(self, number: int, run_id: str) -> None:
        """A run has ended: if it was on a machine, the machine is deleted.
        The handshake is over by then, whichever way the run ended."""
        if self.settings.cloud is not None and self._on_machine(self._view(number), run_id):
            self._machine("delete", run_id)

    def _delete_machines(self) -> None:
        """Ask for the deletion of the machine of each run that ended in
        this handling. One that cannot be asked for is noted, and the sweep
        deletes it."""
        while self._machines_done:
            number, run_id = self._machines_done.pop(0)
            try:
                self._machine_done(number, run_id)
            except Exception as err:  # noqa: BLE001 -- the sweep deletes a machine this could not
                self.note("machine-not-deleted", issue=number, run_id=run_id, error=type(err).__name__)

    def _machine_report(self, run: int, use: str, run_id: str | None = None) -> model.MachineReport | None:
        """What a use of the machines' workflow left when it ended, when
        that is a report of this use and, where one is named, of this run."""
        if run not in self._reports:
            # A run that has ended leaves nothing more: what it left, or that it left nothing, is read once.
            raw = self.ledger.left_by(self._operations(), run, *REPORT)
            self._reports[run] = (model.MachineReport.model_validate(yaml.safe_load(raw))
                                  if raw is not None and validate(raw, kind="MachineReport").ok else None)
        report = self._reports[run]
        if report is None or report.use != use or (run_id is not None and report.run_id != run_id):
            return None
        return report

    @_handling
    def _sweep_machines(self) -> None:
        """Have each machine deleted that no run in progress accounts for.

        The installation's machines are listed by its workflow, and the
        newest list is acted on once. Another is asked for only while there
        is reason: a machine was asked for or deleted since the last list,
        the last list named a machine, or it could not be read. An
        installation whose runs are not on machines is never listed."""
        if self.settings.cloud is None:
            return
        runs = self.ledger.runs(self._operations(), MACHINES)
        newest = next((run for run in runs if run.name == "list" and run.status == "completed"), None)
        left: int | None = None
        if newest is not None and newest.conclusion == "success":
            try:
                report = self._machine_report(newest.id, "list")
            except Exception as err:  # noqa: BLE001 -- a list that cannot be fetched is one that could not be read
                self.note("list-not-read", error=type(err).__name__, detail=str(err)[:300])
                report = None
            if report is not None:
                left = len(report.machines or [])
                if newest.id not in self._lists_swept:
                    self._machines_listed(report, _time(newest.created_at))
                    self._lists_swept.add(newest.id)
        acted = [_time(run.created_at) for run in runs if run.name.startswith(("create ", "delete "))]
        acted += [at for named, at in self._machines_asked.items() if named.startswith(("create ", "delete "))]
        if newest is None:
            reason, every = bool(acted), SWEEP_EVERY_S
        elif left is None:
            reason, every = True, SWEEP_AFTER_FAILURE_S
        else:
            reason, every = left > 0 or any(at >= _time(newest.created_at) for at in acted), SWEEP_EVERY_S
        if reason:
            self._machine("list", since=self.now() - timedelta(seconds=every))

    def _machines_listed(self, report: model.MachineReport, listed_at: datetime) -> None:
        """Ask for the deletion of each listed machine that no run accounts for."""
        for note in report.machines or []:
            run_id = note.run_id or ""
            if not _RUN.fullmatch(run_id) or not note.name.endswith(f"-{run_id}"):
                continue
            # Its deletion may have been asked for as its run ended, moments before it was listed.
            since = listed_at - timedelta(seconds=SWEEP_GRACE_S)
            try:
                accounted = self._accounted_for(run_id, note.created_at)
                self._not_read_since.pop(run_id, None)
                if not accounted and self._machine("delete", run_id, since=since):
                    self.note("machine-swept", run_id=run_id)
            except Exception as err:  # noqa: BLE001 -- one machine never stops the rest; the next list names it again
                # Its request could not be read. That is given as long as a run may take, counted from the
                # first time, so that a machine whose own age is not known is not kept for ever either.
                first = self._not_read_since.setdefault(run_id, self.now())
                waited = (self.now() - first).total_seconds()
                if waited > self.settings.limits.run_time_s + PAST_ITS_TIME_S and self._machine("delete", run_id, since=since):
                    self.note("machine-swept", run_id=run_id, not_read=type(err).__name__)
                else:
                    self.note("machine-not-swept", run_id=run_id, error=type(err).__name__)

    def _accounted_for(self, run_id: str, made_at: datetime | None) -> bool:
        """Whether a machine is some run's: its run is the one in progress
        on its request. A machine made longer ago than any run may take is
        no run's, whatever can be read of its request."""
        if made_at is not None:
            if made_at.tzinfo is None:
                made_at = made_at.replace(tzinfo=UTC)
            if (self.now() - made_at).total_seconds() > self.settings.limits.run_time_s + PAST_ITS_TIME_S:
                return False
        repository = f"{self.settings.organization}/{run_id.rpartition('-')[0]}"
        number = self.number_of(repository)
        if number is None or not self.ledger.repository_exists(repository):
            return False
        try:
            view = self._view(number)
        except LookupError:
            # The ledger has no such request: nothing accounts for the machine.
            return False
        return view.run_id == run_id and view.state in states.IN_PROGRESS

    def _looked(self, view: View, since: datetime) -> str | None:
        """What the newest look inside this run's machine says, when it
        was made after `since`: `gone` (the machine is not there, is
        stopped, or has done starting and holds no process of the run),
        `there` (the run's process is alive, or the machine is still
        starting), or None when no such look says either. A look that
        could not see inside, or whose report cannot be read, says
        neither."""
        run_id = view.run_id or ""
        looked = next((run for run in self.ledger.runs(self._operations(), MACHINES)
                       if run.name == f"look {run_id}" and run.status == "completed" and _time(run.created_at) > since),
                      None)
        if looked is None or looked.conclusion != "success":
            return None
        try:
            report = self._machine_report(looked.id, "look", run_id)
        except Exception as err:  # noqa: BLE001 -- a report that cannot be fetched never stops the watch of a run
            self.note("look-not-read", run_id=run_id, error=type(err).__name__)
            return None
        if report is None:
            return None
        if report.found is False or report.power in ("stopped", "deallocated"):
            said: str | None = "gone"
        elif report.why:
            # The machine's own start script says why it could not start the
            # run. Nothing is coming, whatever else the machine looks like:
            # it is up only because it waits to be asked (`machine.WHYS`).
            # Without this the run hung - on 2026-12-21, r-0142-01 sat in
            # `launching` for an hour with `why: cloud-addresses-not-closed`,
            # because the two lines below read it as healthy.
            said = "gone"
        elif report.script_alive is True:
            said = "there"
        elif report.script_alive is False:
            # `start_state` is cloud-init's, and our own script runs from
            # `runcmd`: while it waits to be asked, cloud-init stays
            # `running`. So this says "still starting" only when the script
            # has said nothing of itself.
            said = "there" if report.start_state == "running" else "gone"
        else:
            said = None
        if said == "gone":
            self.note("machine-without-its-run", run_id=run_id, found=report.found,
                      power=str(report.power) if report.power else None, script_alive=report.script_alive,
                      start_state=report.start_state or None, why=report.why or None)
        return said

    def _look(self, view: View, last_at: datetime, silent_after: float) -> None:
        """A run on a machine that has said nothing for a while: ask for a
        look inside, and end the run when a look made since its last word
        found the machine gone. A run that is started again for this gets
        a machine of its own."""
        run_id = view.run_id or ""
        now = self.now()
        word = max(last_at, self._status_at(view) or last_at)
        if (now - word).total_seconds() <= silent_after:
            return
        if self._looked(view, word) == "gone":
            self._ended(view, "failed", "not-recorded", f"silent:{run_id}", self._who(self.own))
            return
        self._machine("look", run_id, since=now - timedelta(seconds=LOOK_EVERY_S))

    def _status_at(self, view: View) -> datetime | None:
        """When the run's own status was last written, as the status says."""
        if view.launch_pin is None:
            return None
        raw = self.ledger.read(view.launch_pin.repository, f"status/{view.run_id}.json", "run-status")
        if raw is None or not validate(raw, kind="StatusRecord").ok:
            return None
        record = model.StatusRecord.model_validate(yaml.safe_load(raw))
        if record.run_id != view.run_id:
            return None
        self._kept_tests_commit(view, record)
        at = record.updated_at
        return at if at.tzinfo is not None else at.replace(tzinfo=UTC)

    def _kept_tests_commit(self, view: View, record: model.StatusRecord) -> None:
        """Hold the commit a run says it pushed its tests in, the first time
        it says so.

        The harness reports it before it builds anything, which is before
        the agent that builds exists, and the store keeps the first value
        it is given. So a later status saying something else changes
        nothing, and neither does rewriting the repository's history."""
        said = getattr(record, "tests_commit", None)
        if said:
            self.trail.remember(view.number, _tests_commit_at(record.run_id), str(said))

    def _launch(
        self, view: View, brief: model.Brief, answers: str, who: model.Actor, operation: str, *, automatic: bool,
        granted_at: str | None = None,
    ) -> None:
        """Record the launch, then start the runner. The record comes first,
        so that a stop between the two leaves a launch to complete."""
        run_id = f"r-{view.number:04d}-{view.launches + 1:02d}"
        if not view.issue.open:
            self.ledger.reopen(view.number)
        self._say(
            view,
            "launch-recorded",
            answers=answers,
            who=who,
            operation=operation,
            state="launching",
            run_id=run_id,
            automatic=True if automatic else None,
            resources_version=granted_at or None,
        )
        self._start(self._view(view.number), brief)

    def _start(self, view: View, brief: model.Brief) -> None:
        """Start the recorded launch: the repository, one commit, the
        dispatch, and the pin. Safe to repeat: it writes only what is not
        there, and dispatches only when no run carries this run's name."""
        run_id = view.run_id or ""
        repository = self.repository(view.number)
        definition = self.classes[brief.runner_class]
        runtime = self._runtime(brief)[0]
        if runtime is None:
            # The class lost its runtime since the go-ahead (its service is
            # no longer in the settings): the launch cannot be completed.
            self._ended(view, "failed", "setup", f"launch:{run_id}", self._who(self.own))
            return
        outside = self._service(definition) if runtime == "external-service" else None
        core = self.settings.core
        brief_path, envelope_path = f"brief/{run_id}/brief.yaml", f"brief/{run_id}/envelope.yaml"
        brief_text = dump(brief)
        earlier = self._earlier(view, run_id, _sha(brief_text), outside.name if outside is not None else None)
        earlier_path, earlier_text = f"brief/{run_id}/earlier.yaml", dump(earlier) if earlier is not None else ""
        limits = brief.limits or definition.default_limits or model.Limits()
        # A Brief that names no time has its class's: a class knows how long its work takes.
        time_s = (limits.time_s or (definition.default_limits.time_s if definition.default_limits else None)
                  or self.settings.limits.run_time_s)
        kit_files, kits = self._render(run_id, self._kits(brief)[1])
        envelope = model.LaunchEnvelope(
            kind="LaunchEnvelope",
            contract_version=CONTRACT_VERSION,
            run_id=run_id,
            request=model.IssueRef(repository=self.ledger_name, number=view.number),
            brief=model.FileRef(path=brief_path, sha256=_sha(brief_text)),
            runner_class=definition.name,
            class_version=definition.version,
            engine=definition.engine,
            image_digest=core.image_digest,
            runtime=runtime,
            service=model.ServiceAt(name=outside.name, address=outside.address, client_name=outside.client_name)
            if outside is not None else None,
            results_policy=self.settings.results_policy,
            limits=model.Limits(
                time_s=min(time_s, self.settings.limits.run_time_s),
                spend_usd=limits.spend_usd,
            ),
            paths=model.ReportPaths(
                status_branch="run-status",
                status=f"status/{run_id}.json",
                result=f"runs/{run_id}/result.yaml",
                manifest=f"runs/{run_id}/manifest.yaml",
                verdict=f"blackboard/{run_id}/acceptance.yaml",
            ),
            earlier=model.FileRef(path=earlier_path, sha256=_sha(earlier_text)) if earlier is not None else None,
            given=list(view.kept.files) if view.kept is not None and view.kept.files else None,
            kits=kits or None,
        )
        envelope_text = dump(envelope)
        image = f"ghcr.io/{core.owner}/{core.repository}-runner".lower() + f"@{core.image_digest}"
        files: dict[str, str | bytes] = {
            # What was given with the request, put back as it was kept if it
            # is no longer that. One that is lost is left: the runner reads
            # only what the envelope names, and ends when it is not there.
            **(self._kept_contents(view) or {}),
            **kit_files,
            brief_path: brief_text,
            envelope_path: envelope_text,
        }
        if runtime != "cloud-vm":
            # A run on a machine is started by the installation's own workflow, and needs no lines here.
            files[f".github/workflows/{WORKFLOW_FILE}"] = calling_workflow(
                owner=core.owner, repository=core.repository, ref=core.tag, image=image,
                model=self.settings.model, service_key=outside.key_secret if outside is not None else None,
                search=self.settings.web_search if definition.searches_the_web else None,
            )
        if definition.builds:
            # What a run of the class returns is checked by running its tests again, in a job of this repository.
            files[f".github/workflows/{REPLAY_FILE}"] = replay_workflow(
                owner=core.owner, repository=core.repository, ref=core.tag, image=image)
        if earlier is not None:
            files[earlier_path] = earlier_text
        if not self.ledger.repository_exists(repository):
            self.ledger.create_repository(repository.partition("/")[2])
        changed = {path: content for path, content in files.items()
                   if self.ledger.read(repository, path) != (content.encode() if isinstance(content, str) else content)}
        commit = self.ledger.commit(repository, changed, f"Launch {run_id}") if changed else self.ledger.head(repository)
        if runtime == "cloud-vm":
            self._machine("create", run_id, search=bool(definition.searches_the_web))
        elif not any(run.name == run_id for run in self.ledger.runs(repository)):
            branch = self.ledger.default_branch(repository)
            attempts = dispatch_when_known(
                self.ledger, repository, WORKFLOW_FILE, branch, {"run_id": run_id}, sleep=self.sleep
            )
            self.note(
                "dispatched",
                request={"repository": self.ledger_name, "number": view.number},
                run_id=run_id,
                commit=commit,
                attempts=attempts,
            )
        pin = model.Pin(
            kind="Pin",
            contract_version=CONTRACT_VERSION,
            repository=repository,
            commit=commit,
            purpose="launch",
            run_id=run_id,
            files=[
                model.FileRef(path=brief_path, sha256=_sha(brief_text)),
                model.FileRef(path=envelope_path, sha256=_sha(envelope_text)),
                *([model.FileRef(path=earlier_path, sha256=_sha(earlier_text))] if earlier is not None else []),
                *(model.FileRef(path=one.path, sha256=one.sha256) for one in (envelope.given or [])),
                *(file for kit in kits for file in kit.files),
            ],
        )
        self._say(
            view,
            "launch-recorded",
            answers=f"launch:{run_id}",
            who=self._who(self.own),
            state="launching",
            run_id=run_id,
            pin=pin,
        )

    # ------------------------------------------------------------------
    # Stopping
    # ------------------------------------------------------------------

    @_handling
    def closed(self, number: int, actor: str) -> None:
        """An issue was closed. Closing a request is a stop. Closing an
        incident is not an answer to it."""
        if actor == self.own:
            return
        view = self._view(number)
        incident = incident_of(view.issue, self.own)
        if incident is not None:
            self._incident_closed(view, incident, self._who(actor))
        elif view.state is not None:
            # Only a request is stopped by closing it: an issue the blackboard
            # never filed, or an answer record, has nothing to stop.
            self._stop(view, f"closed:{number}", self._who(actor), asked=False)

    def _stop(self, view: View, answers: str, who: model.Actor, *, asked: bool) -> None:
        cell = states.cell(view.state or "filed", "stop")
        if cell.effect != "move":
            if asked:
                self._say(view, "no-change", answers=answers, who=who, operation="cancel_run")
            return
        running = view.state in states.IN_PROGRESS
        self._say(
            view,
            "run-cancelled",
            answers=answers,
            who=who,
            operation="cancel_run",
            state="cancelled",
            run_id=view.run_id if running else None,
            outcome="cancelled" if running else None,
        )
        if running:
            self._say_stopped(view)
            self._end_runner(view)

    def _say_stopped(self, view: View) -> None:
        """Say in the run's repository that a person stopped the run,
        before its job is ended: a run whose work is done at an outside
        service tells the service to stop only when it finds this. A run
        ended for any other reason leaves its outside job for the run that
        follows."""
        brief = self._brief_of(view)
        definition = self.classes.get(brief.runner_class) if brief is not None else None
        repository = self.repository(view.number)
        if definition is None or definition.service is None or not view.run_id:
            return
        if self.ledger.repository_exists(repository):
            self.ledger.commit(repository, {f"blackboard/{view.run_id}/stopped": f"{view.run_id}\n"},
                               f"Stopped {view.run_id}")

    def _end_runner(self, view: View) -> None:
        repository = self.repository(view.number)
        if not self.ledger.repository_exists(repository):
            return
        for run in self.ledger.runs(repository):
            # The run's own job, and a replay of its tests that is under way.
            mine = run.name == view.run_id or run.name.startswith(f"replay {view.run_id} ")
            if mine and run.status != "completed":
                self.ledger.cancel(repository, run.id)

    # ------------------------------------------------------------------
    # A push to a request's repository
    # ------------------------------------------------------------------

    @_handling
    def pushed(self, repository: str, ref: str, commit: str, paths: list[str]) -> None:
        number = self.number_of(repository)
        if number is None:
            return
        view = self._view(number)
        if ref == "refs/heads/run-status":
            self._status(view, repository)
            return
        asked = [path for path in paths if path.startswith(f"{ASKED}/")]
        if asked:
            # A run asks for a repository by a file of its own repository.
            self._runner_asked(view, repository, asked)
        # A runner's push to its run's directory: the Result, or its answer
        # to one that was sent back, which need not change the Result's file.
        named = dict.fromkeys(m.group(1) for path in paths if (m := _RUN_PATH.fullmatch(path)))
        for run_id in named:
            self._result(self._view(number), repository, commit, run_id)

    def _status(self, view: View, repository: str) -> None:
        raw = self.ledger.read(repository, f"status/{view.run_id}.json", "run-status")
        if raw is None or not validate(raw, kind="StatusRecord").ok:
            return
        said = yaml.safe_load(raw)
        if said["run_id"] != view.run_id:
            return
        # Every status push is read for the tests' commit, and not only the
        # first. The run says it when it has pushed the tests and before it
        # builds, which is after the state has moved to `running` and the
        # early return below has started firing.
        self._kept_tests_commit(view, model.StatusRecord.model_validate(said))
        if view.state is None or states.cell(view.state, "status").effect != "move":
            return
        self._say(
            view,
            "run-started",
            answers=f"status:{view.run_id}",
            who=self._who("github-actions[bot]"),
            state="running",
            run_id=view.run_id,
        )

    def _result(self, view: View, repository: str, commit: str, run_id: str) -> None:
        answers = f"result:{commit}"
        if answers in view.answered or view.state is None:
            return
        who = self._who("github-actions[bot]")
        cell = states.cell(view.state, "result")
        if cell.effect == "ignore":
            self._refuse(view, answers, who, "submit_result", "result.no-run")
        elif cell.effect == "refuse":
            self._refuse(view, answers, who, "submit_result", cell.check or "")
        elif run_id != view.run_id:
            self._refuse(view, answers, who, "submit_result", "result.for-another-run")
        else:
            self._check(view, repository, commit, answers, who)

    def _check(
        self,
        view: View,
        repository: str,
        commit: str,
        answers: str,
        who: model.Actor,
        *,
        aside: set[str] | frozenset[str] = frozenset(),
        ended: bool = False,
    ) -> None:
        """Check a pushed Result. `aside` holds the hazard checks a person
        set aside by dismissing its incident; `ended` says the runner is no
        longer there to answer."""
        run_id = view.run_id or ""
        path, manifest_path = f"runs/{run_id}/result.yaml", f"runs/{run_id}/manifest.yaml"
        size = self.ledger.size(repository, path, commit)
        if size is None:
            return
        if size > self.settings.limits.result_max_bytes:
            # Refused unread.
            self._refuse(view, answers, who, "submit_result", "result.too-large")
            return
        raw = self.ledger.read(repository, path, commit)
        if raw is None:
            return

        def at_commit(name: str) -> bytes | None:
            return self.ledger.read(repository, name, commit)

        pinned = view.launch_pin.files[0] if view.launch_pin else None
        context = Context(classes=self.classes, brief=pinned, read_file=at_commit)
        report = validate(raw, kind="Result", context=context)
        failed = [f for f in report.failed if f.check not in aside]
        result = model.Result.model_validate(yaml.safe_load(raw)) if not _form(failed) else None
        if result is not None and result.run_id != run_id:
            failed.append(Failed("result.for-another-run", "run_id"))
        if result is not None and self._kits_differ(view, repository, run_id, result):
            failed.append(Failed("result.kits-differ", "kits"))
        raw_manifest = at_commit(manifest_path)
        if raw_manifest is None:
            failed.append(Failed("manifest.missing"))
        else:
            manifest_report = validate(raw_manifest, kind="Manifest", context=context)
            failed += [f for f in manifest_report.failed if f.check not in aside]
            if not _form(manifest_report.failed):
                listed = {entry["path"] for entry in yaml.safe_load(raw_manifest)["files"]}
                if path not in listed:
                    failed.append(Failed("manifest.result-not-listed"))
                # What a Result returns is among the files its manifest lists, so that each is there as named.
                returned = [(f"artifacts[{i}]", one.path) for i, one in enumerate(result.artifacts or [])
                            ] if result is not None else []
                if result is not None and result.deliverable is not None:
                    returned.append(("deliverable", result.deliverable.path))
                failed += [Failed("manifest.returned-file-not-listed", where)
                           for where, name in returned if name not in listed]
        definition = self.classes.get(result.runner_class) if result is not None else None
        if (result is not None and definition is not None and definition.service is not None
                and result.deliverable is None and result.failure is None):
            # A class that wraps an outside service returns that service's document.
            failed.append(Failed("result.deliverable-missing", "deliverable"))
        document = None
        if result is not None and result.deliverable is not None and not failed:
            document = deliverable_text(at_commit(result.deliverable.path) or b"")

        if (result is not None and result.outside_job is not None and definition is not None
                and result.outside_job.service != definition.service):
            failed.append(Failed("result.outside-job-of-another-service", "outside_job"))
        if result is not None and definition is not None and result.failure is None and not failed:
            failed += self._of_its_class(view, definition, result)
        tests, replay, not_passed = None, None, False
        if (result is not None and definition is not None and definition.builds and result.tests is not None
                and not failed):
            # A product with its tests, or a report that it does not pass them. Neither is taken on
            # the run's word: the tests are held to be the ones pushed before the building, and are run again.
            answering = view.sent_back or bool((earlier_verdict := self._verdict(repository, run_id, commit))
                                               and earlier_verdict.verdict == "sent-back")
            tests, changed = self._tests_as_pushed(repository, commit, run_id, may_add=answering,
                                                   first=self.trail.facts(view.number).get(_tests_commit_at(run_id)))
            failed += changed
            if tests is not None and not failed:
                replay = self._replayed(repository, commit, run_id, result.tests)
                if replay is None:
                    return  # asked for, or under way: decided when it has ended
                if replay is False:
                    failed.append(Failed("builder.replay-not-made"))
            if tests is not None and not failed and replay:
                again = {one.id: one.passed for one in replay.ran or []} if replay.prepared else {}
                failing = [one.id for one in tests.tests if not again.get(one.id)]
                # A report of failure is right when the tests, run again, do not all pass: whether one
                # fails, or nothing could be prepared to run them (a product whose packages cannot
                # be installed has failed in just that way).
                if result.failure is not None and failing:
                    not_passed = True
                    failed += [Failed("builder.test-fails-when-run-again", f"tests[{name}]") for name in failing]
                elif result.failure is not None:
                    failed.append(Failed("builder.failure-not-found", "failure"))
                elif not replay.prepared:
                    failed.append(Failed("builder.not-prepared"))
                else:
                    failed += [Failed("builder.test-fails-when-run-again", f"tests[{name}]") for name in failing]
        if result is not None and result.failure is not None and not failed:
            # The runner says it could not finish, with a cause from the list.
            self._ended(view, "failed", result.failure.cause, answers, who, outside_job=result.outside_job)
            return

        named = f"directive.{self.directive.name}" if self.directive is not None else ""
        if not failed and result is not None and self.directive is not None and named not in aside:
            held = self._directive_holds(view, {
                "summary": result.summary or "",
                "statements": "\n".join(" ".join(part for part in (s.text, s.would_support, s.would_refute, s.ran)
                                                  if part) for s in result.statements or []),
                "quotations": "\n".join(r.quote for s in result.statements or [] for r in s.receipts or []),
            })
            # A document returned is read whole, a piece at a time: a reading is shown so much of a text.
            pieces = [document[at:at + DIRECTIVE_PIECE] for at in range(0, len(document or ""), DIRECTIVE_PIECE)]
            while held is False and pieces:
                held = self._directive_holds(view, {"document": pieces.pop(0)})
            if held is None:
                return  # the model could not be asked: nothing is decided
            if held:
                failed.append(Failed(named))

        # The third tier of a receipt: the first two ask whether the
        # quotation is in its source, which cannot catch a real quotation
        # that does not bear out its claim. Asked before conformance, so
        # that a result whose evidence does not hold is not also read for
        # whether it addressed the Brief.
        support_read = None
        if not failed and self.supports is not None and result is not None:
            try:
                support_read = self.supports(result)
            except Exception:  # noqa: BLE001 -- the model could not be asked: nothing is decided
                return
            for statement, at, why in support_of.failed(support_read):
                failed.append(Failed(support_of.CHECK, f"statements[{statement}].receipts[{at}]"))
                self.note("receipt-not-supported", request={"repository": self.ledger_name, "number": view.number},
                          run_id=run_id, statement=statement, receipt=at, why=why[:300] or None)

        reading = None
        brief = self._brief_of(view)
        if not failed and self.conformance is not None and result is not None and brief is not None:
            reading = (self.conformance(brief, result, document) if document is not None
                       else self.conformance(brief, result, tests=tests) if tests is not None
                       else self.conformance(brief, result))
            if not reading.passes:
                failed.append(Failed("conformance"))

        can_answer = bool(definition and definition.can_answer_sent_back) and not ended
        # Sent back before, by the replies or by the verdict the runner's
        # commit was made on top of.
        before = self._verdict(repository, run_id, commit)
        sent_before = view.sent_back or (before is not None and before.verdict == "sent-back")
        matched = hazard.among(failed)
        if matched:
            which = "hazard"
        elif not_passed:
            # The run's report that its product does not pass is right: that is how the run ended.
            # Where the run says a test was itself wrong, it is started again, with tests written afresh.
            which = "unsound" if result is not None and result.failure is not None \
                and result.failure.cause == "tests-unsound" else "not-passed"
        elif not failed:
            which = "passes"
        else:
            which = "fails-first" if can_answer and not sent_before else "fails-again"
        after = states.CHECKED[which]

        failed = sorted(set(failed))
        checks = [model.CheckResult(name=f.check, passed=False, where=f.where or None) for f in failed]
        checks += [model.CheckResult(name=name, passed=True) for name in _passed(failed, reading, tests is not None)
                   if not (aside and name.startswith("hazard."))]
        verdict = {"passes": "accepted", "fails-first": "sent-back"}.get(which, "rejected")
        outcome = {"accepted": "done", "sent-back": None}.get(verdict, "failed")
        acceptance = model.Acceptance(
            kind="Acceptance",
            contract_version=CONTRACT_VERSION,
            run_id=run_id,
            verdict=verdict,
            result=model.FileRef(path=path, sha256=_sha(raw)),
            result_commit=commit,
            checks=checks,
            conformance=reading,
            support=support_read,
            sent_back_before=True if sent_before else None,
            outcome=outcome,
            cause=after.cause,
            decided_at=self.now(),
        )
        verdict_path = f"blackboard/{run_id}/acceptance.yaml"
        files: dict[str, str | bytes] = {verdict_path: dump(acceptance)}
        if which == "passes" and view.launch_pin is not None:
            # A runner can write anywhere in its repository: what the launch
            # pinned is put back if it was changed.
            for entry in view.launch_pin.files:
                now_there = at_commit(entry.path)
                if now_there is None or _sha(now_there) != entry.sha256:
                    original = self.ledger.read(repository, entry.path, view.launch_pin.commit)
                    if original is not None:
                        files[entry.path] = original
        verdict_commit = self.ledger.commit(repository, files, f"Verdict on {run_id}: {verdict}")
        self.note(
            "checked",
            request={"repository": self.ledger_name, "number": view.number},
            run_id=run_id,
            verdict=verdict,
            passed=[c.name for c in checks if c.passed],
            failed=[c.name for c in checks if not c.passed],
            result_commit=commit,
            verdict_commit=verdict_commit,
        )

        failed_checks = [c for c in checks if not c.passed] or None
        if which == "passes":
            self.ledger.tag(repository, f"accepted/{run_id}", verdict_commit)
            pin = model.Pin(
                kind="Pin",
                contract_version=CONTRACT_VERSION,
                repository=repository,
                commit=verdict_commit,
                tag=f"accepted/{run_id}",
                purpose="acceptance",
                run_id=run_id,
                files=[
                    model.FileRef(path=path, sha256=_sha(raw)),
                    model.FileRef(path=manifest_path, sha256=_sha(raw_manifest or b"")),
                    model.FileRef(path=verdict_path, sha256=_sha(files[verdict_path])),
                    *([result.deliverable] if result is not None and result.deliverable is not None else []),
                    *([result.tests] if result is not None and result.tests is not None else []),
                    *([result.picture] if result is not None and result.picture is not None else []),
                ],
            )
            self._say(view, "result-accepted", answers=answers, who=who, operation="submit_result",
                      state="done", run_id=run_id, outcome="done", pin=pin,
                      outside_job=result.outside_job if result else None,
                      summary=result.summary if result else None, acceptance=acceptance, aside=aside)
        elif which == "fails-first":
            self._say(view, "result-sent-back", answers=answers, who=who, operation="submit_result",
                      state="running", run_id=run_id, sent_back=True, failed_checks=failed_checks)
        else:
            note = None
            if which == "hazard":
                # Contained: the incident is opened first, so that the reply
                # can name it.
                item = model.ItemRef(item_kind="result", run_id=run_id, commit=commit)
                note = self._open_incident(view, item, matched, "hazard-check", self._who(self.own))
                self.ledger.set_label(view.number, "contained", True)
            reported = None
            if which in ("not-passed", "unsound") and result is not None and result.tests is not None:
                # The run's report of failure is right. What it returned is vouched for as that: a caller
                # may read what was tried and what would be needed, as this commit holds it.
                reported = model.Pin(
                    kind="Pin", contract_version=CONTRACT_VERSION, repository=repository, commit=verdict_commit,
                    purpose="failure-report", run_id=run_id,
                    files=[model.FileRef(path=path, sha256=_sha(raw)),
                           model.FileRef(path=manifest_path, sha256=_sha(raw_manifest or b"")),
                           model.FileRef(path=verdict_path, sha256=_sha(files[verdict_path])),
                           result.tests])
            self._say(view, "result-rejected", answers=answers, who=who, operation="submit_result",
                      state="failed", run_id=run_id, outcome="failed", cause=after.cause,
                      failed_checks=failed_checks, incident=note, contained=True if note else None, pin=reported)
            if after.cause in causes.RETRYABLE:
                self._start_again(view, after.cause)

    # ------------------------------------------------------------------
    # A product and its tests
    # ------------------------------------------------------------------

    def _tests_as_pushed(self, repository: str, commit: str, run_id: str, *,
                         may_add: bool = False,
                         first: str | None = None) -> tuple[model.Tests | None, list[Failed]]:
        """The tests a Result names, as they are at its commit, held to be
        the ones the run pushed before it built anything: first pushed in
        a commit that held no Result yet, and every test of that first push
        still there, unchanged, first, and in its order. Tests may have
        been added after them with an answer to a Result that was sent
        back (`may_add`), and at no other time; none may have been changed
        or left out.

        `first` is the commit the harness reported the tests in, as the
        blackboard kept it when it was told, before the building began.
        Where it is held that is the first push, full stop. Asking the
        repository instead — `ledger.first_commit` — asks the one party
        that can rewrite the answer: the run's token reaches that
        repository, and the agent that builds is given its machine. The
        repository is still asked where nothing was kept, which is every
        run started by a release that did not report it."""
        path = f"{run_directory(run_id)}/{TESTS_FILE}"
        raw = self.ledger.read(repository, path, commit)
        if raw is None or not validate(raw, kind="Tests").ok:
            return None, [Failed("tests.missing", "tests")]
        now = model.Tests.model_validate(yaml.safe_load(raw))
        kept = first
        first = first or self.ledger.first_commit(repository, path)
        if (first is None or first == commit
                or self.ledger.read(repository, f"{run_directory(run_id)}/result.yaml", first) is not None):
            return now, [Failed("builder.tests-not-pushed-before", "tests")]
        raw_first = self.ledger.read(repository, path, first)
        if raw_first is None or not validate(raw_first, kind="Tests").ok:
            # Where the commit is the one the run reported, a commit that does
            # not hold the tests is a push that did not happen rather than
            # tests that changed. Where it came from the repository it is the
            # repository's own answer, and the older reading stands.
            return now, [Failed("builder.tests-not-pushed-before" if kept else "builder.tests-changed", "tests")]
        before = model.Tests.model_validate(yaml.safe_load(raw_first))
        files = {(one.path, one.sha256) for one in now.files or []}
        if (list(now.tests[:len(before.tests)]) != list(before.tests)
                or any((one.path, one.sha256) not in files for one in before.files or [])):
            return now, [Failed("builder.tests-changed", "tests")]
        added = len(now.tests) > len(before.tests) or len(now.files or []) > len(before.files or [])
        if added and not may_add:
            return now, [Failed("builder.tests-added-unasked", "tests")]
        return now, []

    def _replayed(self, repository: str, commit: str, run_id: str,
                  tests: model.FileRef) -> model.ReplayReport | None | bool:
        """What running the product's tests again found, for the push at
        this commit. None while that is not known: a replay is asked for,
        once, and when one has ended and left nothing usable, again, a few
        times in all. False when that many ended and none left anything
        usable: the Result then fails a check of its own, and is not left
        to the run's time. The blackboard runs nothing a run built: the
        replay is a job of the request's repository, which holds no key."""
        named = f"replay {run_id} {commit}"
        runs = [run for run in self.ledger.runs(repository, REPLAY_FILE) if run.name == named]
        for run in runs:
            if run.status != "completed":
                return None
            key = (repository, run.id)
            if key not in self._replays_read:
                raw = self.ledger.left_by(repository, run.id, *REPLAY_REPORT) if run.conclusion == "success" else None
                report = (model.ReplayReport.model_validate(yaml.safe_load(raw))
                          if raw is not None and validate(raw, kind="ReplayReport").ok else None)
                self._replays_read[key] = report
            report = self._replays_read[key]
            if (report is not None and report.run_id == run_id and report.commit == commit
                    and (report.tests.path, report.tests.sha256) == (tests.path, tests.sha256)):
                return report
        if len(runs) >= REPLAYS:
            # Asked as often as it is, and each ended with nothing usable left.
            self.note("replay-not-made", run_id=run_id, commit=commit, asked=len(runs))
            return False
        asked = self._replays_asked.get(named)
        if asked is not None and not runs and (self.now() - asked).total_seconds() < 300:
            return None  # asked a moment ago, and not listed yet
        attempts = dispatch_when_known(self.ledger, repository, REPLAY_FILE, self.ledger.default_branch(repository),
                                       {"run_id": run_id, "commit": commit}, sleep=self.sleep)
        self._replays_asked[named] = self.now()
        self.note("replay-asked", run_id=run_id, commit=commit, attempts=attempts)
        return None

    def _result_waiting(self, number: int) -> None:
        """A run in progress whose pushed Result has no verdict yet: check
        it. A Result that waited for its tests to be run again is decided
        here, when the replay has ended."""
        view = self._view(number)
        if view.state not in states.IN_PROGRESS or view.launch_pin is None or not view.run_id:
            return
        repository = view.launch_pin.repository
        if self.ledger.size(repository, f"runs/{view.run_id}/result.yaml") is None:
            return
        head = self.ledger.head(repository)
        verdict_path = f"blackboard/{view.run_id}/acceptance.yaml"
        if self._verdict(repository, view.run_id) is not None and self.ledger.last_commit(repository, verdict_path) == head:
            return  # nothing was pushed since the verdict
        self._result(view, repository, head, view.run_id)

    # ------------------------------------------------------------------
    # A run that ended with no accepted result
    # ------------------------------------------------------------------

    def _ended(self, view: View, outcome: str, cause: str | None, answers: str, who: model.Actor, *,
               outside_job: model.OutsideJob | None = None) -> None:
        """Record how the run ended. For a cause that starting again can
        fix, start it again, once."""
        self._say(view, "run-ended-without-result", answers=answers, who=who,
                  state=outcome, run_id=view.run_id, outcome=outcome, cause=cause, outside_job=outside_job)
        # A run that reached its time is started again like one that failed for a cause a second run may not meet.
        if (outcome == "failed" and cause in causes.RETRYABLE) or outcome == "timed-out":
            self._start_again(view, cause)

    def _start_again(self, view: View, cause: str | None = None) -> None:
        """Start the run that just ended again, up to the number of launches
        this cause allows.

        For most causes that is two: the launch somebody asked for and one of
        the blackboard's own. For a run that was launched and never reported,
        it is more, because nothing about the work is what ended it and
        nobody can do anything about it by hand (`causes.LAUNCHES`)."""
        if view.launches >= causes.LAUNCHES.get(cause or "", causes.LAUNCHES_DEFAULT):
            return
        after = self._view(view.number)
        brief = self._brief_of(after)
        if after.state in ("failed", "timed-out") and brief is not None:
            # The machine of the run that ended is asked to be deleted before the next run gets its own.
            self._delete_machines()
            self._launch(after, brief, f"retry:{view.run_id}", self._who(self.own), "retry", automatic=True)

    def run_ended(self, repository: str) -> None:
        """A workflow run in a request's repository completed."""
        number = self.number_of(repository)
        if number is not None:
            # A replay of a product's tests is a workflow run too: a Result that waited for it is decided now.
            try:
                self._result_waiting(number)
            except Exception as err:  # noqa: BLE001 -- what could not be decided now is decided at the timer's pass
                self.note("result-not-decided", issue=number, error=type(err).__name__, detail=str(err)[:300])
            self._watch(number)

    def tick(self) -> None:
        """The timer: look at each run in progress, and then at each
        go-ahead that is kept until it can be enacted."""
        for number in self.ledger.in_progress():
            try:
                self._watch(number)
            except Exception as err:  # noqa: BLE001 -- nothing is decided from what could not be read
                self.note("watch-failed", issue=number, error=type(err).__name__, detail=str(err)[:300])
        try:
            self._held_pass()
        except Exception as err:  # noqa: BLE001 -- a pass that could not be made is made at the next tick
            self.note("held-pass-failed", error=type(err).__name__, detail=str(err)[:300])
        try:
            self._sweep_machines()
        except Exception as err:  # noqa: BLE001 -- a sweep that could not be made is made at the next tick
            self.note("sweep-failed", error=type(err).__name__, detail=str(err)[:300])
        try:
            self._dashboard()
        except Exception as err:  # noqa: BLE001 -- a page that could not be written is written at a later tick
            self.note("dashboard-failed", error=type(err).__name__, detail=str(err)[:300])

    def _dashboard(self) -> None:
        """Bring the page of the state of the work up to date: one file in
        the ledger's repository, built from the records alone, and written
        only when it would differ. A request is read again only when
        something about it changed."""
        now = self.now()
        if self._dashboard_at is not None and (now - self._dashboard_at).total_seconds() < DASHBOARD_EVERY_S:
            return
        self._dashboard_at = now
        with self.ledger:
            # Every open issue, however old, and every issue changed of late; the stamp is GitHub's of its last change.
            stamps = {**dict.fromkeys(self.ledger.open_issues(), ""),
                      **self.ledger.changed_at(now - timedelta(days=dashboard.RECENT_DAYS))}
            if self._dashboard_of == (stamps, now.strftime("%Y-%m-%d")):
                return
            rows: list[dashboard.Row] = []
            for number, stamp in sorted(stamps.items()):
                kept = self._dashboard_rows.get(number)
                if kept is None or kept[0] != stamp:
                    kept = (stamp, dashboard.row(self._view(number)))
                    self._dashboard_rows[number] = kept
                if kept[1] is not None:
                    rows.append(kept[1])
            page = dashboard.render(rows, ledger=self.ledger_name, incidents=self.ledger.incidents(), now=now)
            if self.ledger.read(self.ledger_name, dashboard.PATH) != page.encode():
                self.ledger.commit(self.ledger_name, {dashboard.PATH: page}, "The state of the work")
                self.note("dashboard-written", requests=len(rows))
            self._dashboard_of = (stamps, now.strftime("%Y-%m-%d"))

    @_handling
    def _held_pass(self) -> None:
        self._launch_waiting()

    def _launch_waiting(self) -> None:
        """Enact each go-ahead that is kept and can now be enacted, the
        oldest request first. One that still waits is left as it is."""
        for number in sorted(self.ledger.held()):
            try:
                self._launch_held(number)
            except Exception as err:  # noqa: BLE001 -- one request never stops the rest
                self.note("held-launch-failed", issue=number, error=type(err).__name__, detail=str(err)[:300])

    @_handling
    def _watch(self, number: int) -> None:
        view = self._view(number)
        if view.state not in states.IN_PROGRESS or view.run_id is None:
            return
        own = self._who(self.own)
        limits = self.settings.limits
        now = self.now()
        of_run = [(c, r) for c, r in view.replies if r.run_id == view.run_id and r.enacted]
        recorded_at = _time(of_run[0][0].created_at)
        last_at = _time(of_run[-1][0].created_at)

        if view.launch_pin is None:
            # Recorded and not started: the service stopped between the two.
            brief = self._brief_of(view)
            if brief is not None and (now - recorded_at).total_seconds() >= COMPLETE_LAUNCH_AFTER_S:
                self._start(view, brief)
            return

        repository = view.launch_pin.repository
        jobs = [run for run in self.ledger.runs(repository) if run.name == view.run_id]
        silent_after = limits.silent_after_s or 600

        if (now - recorded_at).total_seconds() > limits.run_time_s:
            self._end_runner(view)
            self._ended(view, "timed-out", None, f"silent:{view.run_id}", own)
        elif view.state == "launching":
            silent = (now - last_at).total_seconds()
            if silent > silent_after:
                # A machine takes minutes to start. One that a look finds still starting is given time; one
                # that cannot be looked into is given the silence twice over; one that is gone is given none.
                said = (self._looked(view, last_at)
                        if self.settings.cloud is not None and self._on_machine(view, view.run_id) else "gone")
                if said == "there" or (said is None and silent <= 2 * silent_after):
                    self._machine("look", view.run_id, since=now - timedelta(seconds=LOOK_EVERY_S))
                    return
                cell = states.cell("launching", "silent")
                self._end_runner(view)
                self._ended(view, cell.to or "failed", cell.cause, f"silent:{view.run_id}", own)
        elif view.sent_back and (now - last_at).total_seconds() > silent_after:
            after = states.CHECKED["no-answer"]
            self._end_runner(view)
            self._ended(view, after.to, after.cause, f"silent:{view.run_id}", own)
        elif jobs and all(run.status == "completed" for run in jobs):
            # The job is over and no result was accepted: find why, as far
            # as it can be read.
            conclusion = jobs[0].conclusion
            if conclusion == "timed_out":
                self._ended(view, "timed-out", None, f"silent:{view.run_id}", own)
            else:
                cause = {"cancelled": "killed", "success": "no-output"}.get(conclusion or "", "not-recorded")
                self._ended(view, "failed", cause, f"silent:{view.run_id}", own)
        elif not jobs and self.settings.cloud is not None and self._on_machine(view, view.run_id):
            # No job to watch: a machine that died says nothing, and is found by looking inside.
            self._look(view, last_at, silent_after)


def _form(failed: list[Failed]) -> bool:
    return any(f.check.startswith("form.") for f in failed)


def _passed(failed: list[Failed], reading: model.ConformanceReading | None, built: bool = False) -> list[str]:
    """The groups of checks that were run and had no failure."""
    groups = {
        "form": ("form.",),
        "receipts": ("receipt.", "result.finding-without-receipt"),
        "manifest": ("manifest.", "path."),
        "hazard.identity": ("identity.",),
    }
    if built:
        # The product's tests, as pushed before it was built, and run again.
        groups["tests"] = ("tests.", "builder.", "result.test", "result.product")
    out = [name for name, prefixes in groups.items() if not any(f.check.startswith(prefixes) for f in failed)]
    if reading is not None and reading.passes:
        out.append("conformance")
    return out
