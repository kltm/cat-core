"""The blackboard's API as a caller uses it: cat, or a script.

Everything asked of the blackboard is written on the ledger, as the caller's
own account. `Client` writes each typed input (checked before it is
written), and reads what the blackboard answered: a request's state from the
blackboard's replies, and the events those replies carry.

    client = Client(ledger, blackboard="example-blackboard[bot]")
    number = client.submit_request("Which pathways does crotamine act on?", "Asked in #lab by Ana.")
    asked = client.file_brief(number, brief)
    client.answer_to(number, asked.node_id)      # the blackboard's reply, once it is there

A reply counts only when the blackboard's own account wrote it, so the
client is told which account that is.
"""
from __future__ import annotations

import hashlib
import re
import threading
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import yaml
from catcore.contracts import CONTRACT_VERSION, markers, model, validate

from . import NotValid, compose
from .ledger import Comment, Ledger
from .lines import Line
from .lines import lines as lines_of
from .view import REPORT_LABEL, TASK_LABEL, View, read, reply_of, task_of

_SLACK_ID = re.compile(r"<[@#!][A-Z0-9][^>\s]*>|\b[UWCG][A-Z0-9]{8,11}\b")
_MENTION = re.compile(r"(?<![A-Za-z0-9`])@(?=[A-Za-z0-9])")


def kept_name(path: str) -> str:
    """The name a file is kept under: its own, in the characters a kept
    name may have."""
    name = re.sub(r"[^A-Za-z0-9._-]", "-", path.rsplit("/", 1)[-1]).lstrip("._-")[:100]
    return name or "file"


def tidy(text: str) -> str:
    """Text as it may go onto the ledger from a model: no `@` that would
    notify an account, and no Slack id."""
    return _MENTION.sub("", _SLACK_ID.sub("", text or "")).strip()


def _stamp(at: datetime) -> str:
    """A time as a record carries it."""
    return at.replace(microsecond=0).isoformat().replace("+00:00", "Z")


#: The states a `status:` label may name. A label naming anything else is
#: not one of the blackboard's and counts for nothing.
_STATES = frozenset(one.value for one in model.RequestState)


def _state_label(view: View) -> str | None:
    """Where the issue's own labels say the record stands, when exactly one
    of them says so and names a state."""
    said = [one[len("status:"):] for one in view.issue.labels if one.startswith("status:")]
    return said[0] if len(said) == 1 and said[0] in _STATES else None


#: How fresh a record's last change may be and a reading of it still not be
#: kept. The ledger stamps a change to the second, so a reading made in the
#: second of one change may miss another that shares it.
SETTLED_S = 5
#: How long between readings of every record whatever its stamp says, which
#: is the check that the picture kept has not drifted from the ledger.
CHECK_EVERY_S = 3600


def _settled(stamp: str, at: datetime) -> bool:
    """Whether a record's last change is old enough for a reading to be kept."""
    try:
        changed = datetime.fromisoformat(stamp)
    except ValueError:
        return True   # a stamp that is not a time changes with every change
    if changed.tzinfo is None:
        changed = changed.replace(tzinfo=UTC)
    return (at - changed).total_seconds() >= SETTLED_S


class Client:
    def __init__(self, ledger: Ledger, *, blackboard: str) -> None:
        #: The ledger, reached as the caller's own account.
        self.ledger = ledger
        #: The account whose replies are the blackboard's.
        self.blackboard = blackboard
        #: The picture of the ledger this caller keeps between readings: each
        #: record as it was last read, with the ledger's stamp of its last
        #: change then. It holds nothing the ledger does not, and is thrown
        #: away with the process: the ledger is where the records are.
        self._kept: dict[int, tuple[str, View]] = {}
        self._checked: datetime | None = None
        self._reading = threading.Lock()
        #: What the last `records` did: how many records there were, how
        #: many it read, whether it was a check, and which kept ones the
        #: check found changed under a stamp that had not.
        self.picture: dict[str, Any] = {}

    # ------------------------------------------------------------------
    # Asking
    # ------------------------------------------------------------------

    def ask(self, number: int, operation: str, text: str, **carried: Any) -> Comment:
        """Write one typed input as a comment on an issue. Raises `NotValid`,
        and writes nothing, when the input fails a check of its form."""
        return self.ledger.reply(number, compose(operation, tidy(text), **carried))

    def submit_request(self, title: str, text: str, *, request: Mapping[str, Any] | None = None) -> int:
        """Open a request: an issue, with the request's structure when the
        caller has one. Its number."""
        body = compose("submit_request", tidy(text), request=request) if request is not None else tidy(text)
        return self.ledger.open_issue(tidy(title), body, [])

    def file_brief(self, number: int, brief: Mapping[str, Any], text: str = "A Brief for this request.") -> Comment:
        return self.ask(number, "file_brief", text, brief=brief)

    def approve_launch(self, number: int, text: str = "A go-ahead.", *, asked_for: Mapping[str, Any] | None = None
                       ) -> Comment:
        return self.ask(number, "approve_launch", text, asked_for=asked_for)

    def cancel_run(self, number: int, text: str = "A stop.", *, asked_for: Mapping[str, Any] | None = None) -> Comment:
        return self.ask(number, "cancel_run", text, asked_for=asked_for)

    def retry(self, number: int, text: str = "Run it again.", *, asked_for: Mapping[str, Any] | None = None) -> Comment:
        return self.ask(number, "retry", text, asked_for=asked_for)

    def record_assessment(self, number: int, text: str, *, value: str | None = None, reason: str | None = None,
                          run_id: str | None = None, withdraw: bool | None = None,
                          asked_for: Mapping[str, Any] | None = None) -> Comment:
        return self.ask(number, "record_assessment", text, value=value, reason=reason, run_id=run_id,
                        withdraw=withdraw, asked_for=asked_for)

    def correct_outcome(self, number: int, text: str, *, outcome: str, reason: str, run_id: str | None = None,
                        asked_for: Mapping[str, Any] | None = None) -> Comment:
        return self.ask(number, "correct_outcome", text, outcome=outcome, reason=reason, run_id=run_id,
                        asked_for=asked_for)

    def report_hazard(self, number: int, text: str, *, item: str | None = None, run_id: str | None = None,
                      asked_for: Mapping[str, Any] | None = None) -> Comment:
        return self.ask(number, "report_hazard", text, item=item, run_id=run_id, asked_for=asked_for)

    def give_files(self, number: int, files: list[Mapping[str, Any]], text: str = "Files for this request.", *,
                   asked_for: Mapping[str, Any] | None = None) -> Comment:
        """Give files to a request already filed. The blackboard copies each
        into the request's repository, in place of any of the same name."""
        return self.ask(number, "give_files", text, files=[dict(one) for one in files], asked_for=asked_for)

    def name_file(self, repository: str, path: str, *, name: str | None = None) -> dict[str, Any] | None:
        """A file in a repository of the organization, named exactly as a
        request gives it: at the repository's newest commit, with what it
        contains. None when it is not there."""
        if not self.ledger.repository_exists(repository):
            return None
        commit = self.ledger.head(repository)
        content = self.ledger.read(repository, path, commit)
        if content is None:
            return None
        return {"name": name or kept_name(path), "repository": repository, "commit": commit, "path": path,
                "sha256": hashlib.sha256(content).hexdigest(),
                "origin": f"https://github.com/{repository}/blob/{commit}/{path}", "origin_version": commit}

    # Lines of work: a mark on a record, and what is known not to be so.

    def set_mark(self, number: int, mark: str, text: str, *, heat: int | None = None, rationale: str | None = None,
                 whole_line: bool | None = None, asked_for: Mapping[str, Any] | None = None) -> Comment:
        return self.ask(number, "set_mark", text, mark=mark, heat=heat, rationale=rationale, whole_line=whole_line,
                        asked_for=asked_for)

    def record_state(self, title: str, known: Mapping[str, Any], text: str, *,
                     asked_for: Mapping[str, Any] | None = None) -> int:
        """Open a record of what is known not to be so: an issue that carries it. Its number."""
        body = compose("record_state", tidy(text), known=known, asked_for=asked_for)
        return self.ledger.open_issue(tidy(title), body, [])

    def start_procedure(self, title: str, running: Mapping[str, Any], text: str, *,
                        asked_for: Mapping[str, Any] | None = None) -> int:
        """Open the record of one piece of work under a procedure. Its number."""
        body = compose("start_procedure", tidy(text), running=running, asked_for=asked_for)
        return self.ledger.open_issue(tidy(title), body, [])

    def update_procedure(self, number: int, change: Mapping[str, Any], text: str, *,
                         asked_for: Mapping[str, Any] | None = None) -> Comment:
        return self.ask(number, "update_procedure", text, change=change, asked_for=asked_for)

    def request_repository(self, number: int, repository: Mapping[str, Any], text: str) -> Comment:
        """Ask for a repository on a record: the blackboard makes it."""
        return self.ask(number, "request_repository", text, repository=repository)

    def record_synthesis(self, title: str, synthesis: Mapping[str, Any], text: str, *,
                         asked_for: Mapping[str, Any] | None = None) -> int:
        """Open a record that joins what several records found. Its number."""
        body = compose("record_synthesis", tidy(text), synthesis=synthesis, asked_for=asked_for)
        return self.ledger.open_issue(tidy(title), body, [])

    def record_commentary(self, number: int, commentary: Mapping[str, Any],
                          text: str = "A reading of this record.") -> Comment:
        """cat's reading of a record: why the work matters, which of its acts
        are the points of interest, and what else bears on it. The blackboard
        places it in the record's account, beside what it renders itself."""
        return self.ask(number, "record_commentary", text, commentary=commentary)

    def stand(self, number: int, standing: str, text: str, *, asked_for: Mapping[str, Any] | None = None) -> Comment:
        """A word on a record of what is known not to be so: confirmed, or withdrawn."""
        return self.ask(number, "record_state", text, standing=standing, asked_for=asked_for)

    def record_choice(self, number: int, cycle: int, lead: Mapping[str, Any], text: str) -> Comment:
        """Why a cycle gave a line of work its attention, on the first record
        of that line. The blackboard places it in that record's account,
        under cat's name. What else the cycle did stays with cat: a stretch
        is cat's own concept and has no record on the ledger."""
        return self.ask(number, "record_choice", text, cycle=cycle, lead=lead)

    def open_report(self, title: str, text: str, *, ledger: str, at: datetime, report_kind: str,
                    began_at: datetime | None = None, cycles: int | None = None,
                    meeting_reason: str | None = None) -> int:
        """Open an issue for a report of cat's: its number.

        A report is an artifact cat creates, so cat opens the issue and
        writes its body. The blackboard asks nothing of it and writes
        nothing in it; it labels it and leaves it as cat wrote it. A person
        reads it and says what is next to cat."""
        record: dict[str, Any] = {
            "kind": "Report", "contract_version": CONTRACT_VERSION, "ledger": ledger,
            "opened_at": _stamp(at), "report_kind": report_kind,
        }
        if began_at is not None:
            record["began_at"] = _stamp(began_at)
        if cycles is not None:
            record["cycles"] = cycles
        if meeting_reason is not None:
            record["meeting_reason"] = meeting_reason
        failed = validate(record, kind="Report").failed
        if failed:
            raise NotValid(sorted(set(failed)))
        body = f"{tidy(text)}\n\n{markers.encode(markers.REPORT, record)}"
        return self.ledger.open_issue(tidy(title), body, [REPORT_LABEL])

    def close_report(self, number: int) -> None:
        """Close the issue a report was opened as, once a person has read it
        and said what is next.

        A report is cat's artifact, so closing it is cat's too. Nothing
        closed them before, and C-BRAIN's ledger carried every report ever
        written as open work. The words stay: closing an issue hides none of
        it, and the record is read back from the issue either way."""
        self.ledger.close(number)

    def open_task(self, title: str, text: str, record: Mapping[str, Any]) -> int:
        """Open an issue for a task of cat's: its number.

        Like a report, a task is an artifact cat creates: cat opens the
        issue and writes its body, and the blackboard labels it and leaves
        it alone. Closing the issue cancels the task, which is how a person
        calls one off without needing cat."""
        failed = validate(dict(record), kind="Task").failed
        if failed:
            raise NotValid(sorted(set(failed)))
        body = f"{tidy(text)}\n\n{markers.encode(markers.TASK, dict(record))}"
        return self.ledger.open_issue(tidy(title), body, [TASK_LABEL])

    def tasks(self, cat_login: str) -> list[tuple[int, model.Task]]:
        """Every task still open, by the number of its issue. A task a
        person closed is not here, which is how closing cancels it.

        cat's own account is given rather than read from the adapter: the
        adapter's own login is whoever is acting, and for cat's client that
        is cat only by coincidence of who built it. The author check is what
        keeps a task from being forged, so it names the account it means."""
        out = []
        for number in self.ledger.labelled(TASK_LABEL):
            issue = self.ledger.issue(number)
            if not issue.open:
                continue
            made = task_of(issue, cat_login)
            if made is not None:
                out.append((number, made))
        return sorted(out)

    def task_done(self, number: int, record: Mapping[str, Any]) -> None:
        """A task said its message: its record is written again, now saying
        when, and the issue is closed.

        The record is written before the issue is closed, so a close that
        fails leaves a task that knows it was delivered rather than one that
        says it again. A task says its message once."""
        issue = self.ledger.issue(number)
        failed = validate(dict(record), kind="Task").failed
        if failed:
            raise NotValid(sorted(set(failed)))
        words = markers.without(issue.body).strip()
        self.ledger.edit_issue(number, issue.title,
                               f"{words}\n\n{markers.encode(markers.TASK, dict(record))}")
        self.ledger.close(number)

    def record_answer(self, title: str, answer: Mapping[str, Any], text: str) -> int:
        """Open an answer record: an issue that carries the answer. Its number."""
        return self.ledger.open_issue(tidy(title), compose("record_answer", tidy(text), answer=answer), [])

    def add_comment(self, number: int, text: str) -> Comment:
        """A comment that asks for nothing."""
        return self.ledger.reply(number, tidy(text))

    # ------------------------------------------------------------------
    # Reading
    # ------------------------------------------------------------------

    def read(self, number: int) -> View:
        """A request as the blackboard's replies give it: its state, its
        runs with their outcomes and pins, the assessments, the incidents.

        The state comes from the issue's own `status:` label where it has
        one. Since step 5 of the plan `the-ledger-as-an-encyclopedia` the
        replies a caller can read hold every act and not the machinery
        advancing, so they say a run was launched and not that it has
        started; the label is the blackboard's published statement of where
        the record stands, which it keeps true (coherency rule 1), and it
        is on the issue this already reads. A label somebody sets by hand
        is read until that rule puts it back, which is the same window a
        person reading the issue sees."""
        view = read(self.ledger.issue(number), self.blackboard)
        if view.state is not None:
            view.state = _state_label(view) or view.state
        return view

    def result(self, number: int, run_id: str | None = None) -> dict[str, Any] | None:
        """A run's Result as the blackboard accepted it: the file its pin
        vouches for, read at the pinned commit. None when the run has no
        accepted Result, when what it returned was removed, and when the
        file is not what the pin names."""
        view = self.read(number)
        facts = view.runs.get(run_id or view.run_id or "")
        pin = facts.acceptance if facts is not None and not facts.removed else None
        named = next((one for one in (pin.files if pin is not None else []) if one.path.endswith("/result.yaml")),
                     None)
        if pin is None or named is None:
            return None
        content = self.ledger.read(pin.repository, named.path, pin.commit)
        if content is None or hashlib.sha256(content).hexdigest() != named.sha256:
            return None
        made = yaml.safe_load(content)
        return made if isinstance(made, dict) else None

    def product(self, number: int, run_id: str | None = None) -> dict[str, Any] | None:
        """The product a run's accepted Result returns: where its files
        are, their names, and what each of its tests checks, read from the
        tests' file the acceptance pin vouches for. None when the Result
        returns no product, and whenever `result` is None."""
        found = self.result(number, run_id)
        named = found.get("tests") if found is not None else None
        if found is None or not isinstance(named, dict):
            return None
        view = self.read(number)
        facts = view.runs.get(run_id or view.run_id or "")
        pin = facts.acceptance if facts is not None else None
        if pin is None:
            return None
        directory = f"runs/{found.get('run_id')}/product"
        tests: list[dict[str, Any]] = []
        if any((one.path, one.sha256) == (named.get("path"), named.get("sha256")) for one in pin.files):
            raw = self.ledger.read(pin.repository, str(named.get("path")), pin.commit)
            if raw is not None and hashlib.sha256(raw).hexdigest() == named.get("sha256"):
                record = yaml.safe_load(raw)
                listed = record.get("tests") if isinstance(record, dict) else None
                tests = [one for one in listed or [] if isinstance(one, dict)]
        picture = found.get("picture") if isinstance(found.get("picture"), dict) else None
        pictured = picture is not None and any((one.path, one.sha256) == (picture.get("path"), picture.get("sha256"))
                                               for one in pin.files)
        return {
            "repository": pin.repository, "commit": pin.commit, "directory": directory,
            "files": [str(one.get("path") or "").removeprefix(f"{directory}/")
                      for one in found.get("artifacts") or [] if isinstance(one, dict)],
            "tests": [{"id": one.get("id"), "checks": one.get("checks"), "command": one.get("command")} for one in tests],
            # A picture of the product's page, where the run took one and the pin vouches for it.
            "picture": str(picture["path"]) if pictured and picture is not None else None,
        }

    def failure_report(self, number: int, run_id: str | None = None) -> dict[str, Any] | None:
        """What a run returned with its report that what it built does not
        pass its tests: the Result as the blackboard vouches for it, with
        where the product as it stands is and what its tests check. None
        when the run left no such report, or the file is not what the pin
        names."""
        view = self.read(number)
        facts = view.runs.get(run_id or view.run_id or "")
        pin = facts.report if facts is not None and not facts.removed else None
        named = next((one for one in (pin.files if pin is not None else []) if one.path.endswith("/result.yaml")), None)
        if pin is None or named is None:
            return None
        content = self.ledger.read(pin.repository, named.path, pin.commit)
        if content is None or hashlib.sha256(content).hexdigest() != named.sha256:
            return None
        found = yaml.safe_load(content)
        if not isinstance(found, dict) or not isinstance(found.get("failure"), dict):
            return None
        tests: list[dict[str, Any]] = []
        vouched = next((one for one in pin.files if one.path.endswith("/tests/tests.yaml")), None)
        if vouched is not None:
            raw = self.ledger.read(pin.repository, vouched.path, pin.commit)
            if raw is not None and hashlib.sha256(raw).hexdigest() == vouched.sha256:
                record = yaml.safe_load(raw)
                tests = [one for one in (record.get("tests") if isinstance(record, dict) else None) or []
                         if isinstance(one, dict)]
        ended = {str(one.get("id")): bool(one.get("passed")) for one in found.get("tested") or [] if isinstance(one, dict)}
        directory = f"runs/{found.get('run_id')}/product"
        return {
            "run": found.get("run_id"), "repository": pin.repository, "commit": pin.commit, "directory": directory,
            "cause": facts.cause if facts is not None else None, "failure": found["failure"],
            "files": [str(one.get("path") or "").removeprefix(f"{directory}/")
                      for one in found.get("artifacts") or [] if isinstance(one, dict)],
            "tests": [{"id": one.get("id"), "checks": one.get("checks"), "passed": ended.get(str(one.get("id")), False)}
                      for one in tests],
        }

    def returned_document(self, number: int, run_id: str | None = None) -> str | None:
        """The document a run's accepted Result returns, as text: the file
        the acceptance pin vouches for, read at the pinned commit. None
        when the Result returns no document, and whenever `result` is None."""
        found = self.result(number, run_id)
        named = found.get("deliverable") if found is not None else None
        if not isinstance(named, dict):
            return None
        # The Result is the one its pin vouches for, and names its document by checksum.
        view = self.read(number)
        pin = view.runs[run_id or view.run_id or ""].acceptance
        content = self.ledger.read(pin.repository, str(named.get("path")), pin.commit)
        if content is None or hashlib.sha256(content).hexdigest() != named.get("sha256"):
            return None
        try:
            return content.decode("utf-8")
        except UnicodeDecodeError:
            return None

    def records(self, since: datetime, *, now: datetime | None = None,
                may_check: bool = True) -> dict[int, View]:
        """Every open issue, and every issue changed since a time, as the
        blackboard's replies give each: what the lines of work are reckoned from.

        The picture is kept between readings. A record is read again only
        when the ledger's stamp of its last change is not the one it was
        read at, so a caller that looks every few minutes reads what
        changed and not the whole ledger: until 2026-12-21 cat read every
        open record and every one changed in thirty days, with all its
        comments, at each cycle and each tick of its clock, about three
        minutes of an installation with a hundred and fifty records.

        Three things keep a kept picture honest. A reading made within a few
        seconds of a record's last change is not kept, since another change
        may share that second. Every record is read whatever its stamp says
        once in a while, and one found changed under an unchanged stamp is
        named in `picture`: that is the check for drift, and a difference
        is a fault to look into. And a record with no stamp, an open one
        nothing has touched since `since`, is read each time.

        `may_check` is whether this reading may be the one that reads every
        record again. A reading made for a person who is waiting passes
        False: the check takes minutes on a ledger of any size, and it is
        the clock's to pay for, not theirs. A picture nothing has been kept
        in yet is read in full whoever asks, and that reading is the check."""
        at = now or datetime.now(UTC)
        with self._reading:
            stamps = self.ledger.changed_at(since)
            numbers = sorted({*self.ledger.open_issues(), *stamps})
            check = self._checked is None or (may_check
                                              and (at - self._checked).total_seconds() >= CHECK_EVERY_S)
            out: dict[int, View] = {}
            read_now, differed = 0, []
            for number in numbers:
                stamp, kept = stamps.get(number), self._kept.get(number)
                if not check and stamp is not None and kept is not None and kept[0] == stamp:
                    out[number] = kept[1]
                    continue
                view = self.read(number)
                read_now += 1
                if check and kept is not None and kept[0] == stamp and view != kept[1]:
                    differed.append(number)
                if stamp is not None and _settled(stamp, at):
                    self._kept[number] = (stamp, view)
                else:
                    self._kept.pop(number, None)
                out[number] = view
            if check:
                self._checked = at
            self.picture = {"records": len(numbers), "read": read_now, "checked": check, "differed": differed}
            return out

    def lines(self, since: datetime) -> tuple[list[Line], dict[int, View]]:
        """The lines of work among those records, with the records."""
        views = self.records(since)
        return lines_of(views), views

    def answer_to(self, number: int, node_id: str) -> model.Reply | None:
        """The blackboard's answer to one input, by the input's id: enacted,
        or refused with its failed checks. None while there is none."""
        found = [reply for _, reply in self.read(number).replies if reply.answers == node_id]
        return found[-1] if found else None

    def events(self, number: int, after: int = 0) -> list[model.Reply]:
        """What the blackboard said on one issue, in order, past a number."""
        return [reply for _, reply in self.read(number).replies if reply.event.seq > after]

    def list_events(self, since: datetime) -> list[tuple[int, model.Reply]]:
        """What the blackboard said on the ledger since a time, oldest
        first: for a caller that was not running when it was said."""
        out: list[tuple[int, model.Reply]] = []
        for number in self.ledger.changed(since):
            out += [(number, reply) for reply in self.events(number) if reply.event.time >= since]
        return sorted(out, key=lambda pair: pair[1].event.time)

    def event_of(self, payload: Mapping[str, Any]) -> tuple[int, model.Reply] | None:
        """The event a webhook brings, when it is a new comment by the
        blackboard that carries a reply. Anything else brings none."""
        comment = payload.get("comment") or {}
        issue = payload.get("issue") or {}
        if payload.get("action") != "created" or not isinstance(issue.get("number"), int):
            return None
        made = Comment(node_id=str(comment.get("node_id") or ""), id=int(comment.get("id") or 0),
                       author=str((comment.get("user") or {}).get("login") or ""),
                       body=str(comment.get("body") or ""), created_at=str(comment.get("created_at") or ""))
        reply = reply_of(made, self.blackboard)
        return (issue["number"], reply) if reply is not None else None

    def search(self, query: str) -> list[int]:
        """The ledger's issues that match a query, best first."""
        return self.ledger.search(query)

    def classes(self, organization: str) -> dict[str, model.RunnerClassDefinition]:
        """The runner classes a Brief may name here, by name."""
        from .classes import load

        return load(self.ledger, organization)

    def resources(self, organization: str) -> Any:
        """What the group grants cat to do by itself, as the blackboard
        reads it: the grant at a commit, or why there is none."""
        from .documents import resources

        return resources(self.ledger, organization)

    def documents(self, organization: str) -> dict[str, Any]:
        """The group's LAB and INTENT, as it wrote them, each at the commit
        it was read at. Empty when the group has written none."""
        from .documents import load

        return load(self.ledger, organization)
