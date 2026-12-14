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
from collections.abc import Mapping
from datetime import datetime
from typing import Any

import yaml
from catcore.contracts import model

from . import compose
from .ledger import Comment, Ledger
from .lines import Line
from .lines import lines as lines_of
from .view import MODE_LABEL, View, mode_of, read, reply_of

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


class ModeNotOpened(Exception):
    """The blackboard has not yet opened the issue that holds the mode."""


class Client:
    def __init__(self, ledger: Ledger, *, blackboard: str) -> None:
        #: The ledger, reached as the caller's own account.
        self.ledger = ledger
        #: The account whose replies are the blackboard's.
        self.blackboard = blackboard
        self._mode_at: int | None = None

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

    # The mode. Each is written on the one issue that holds it.

    def set_mode(self, mode: str, text: str, *, asked_for: Mapping[str, Any] | None = None) -> Comment:
        return self.ask(self._mode_issue(), "set_mode", text, mode=mode, asked_for=asked_for)

    def interrupt(self, text: str = "A meeting is called.", *, asked_for: Mapping[str, Any] | None = None) -> Comment:
        return self.ask(self._mode_issue(), "interrupt", text, asked_for=asked_for)

    def request_report(self, text: str = "A status report is asked for.", *,
                       asked_for: Mapping[str, Any] | None = None) -> Comment:
        return self.ask(self._mode_issue(), "request_report", text, asked_for=asked_for)

    def clear_report(self, text: str = "The meeting's report is cleared.", *,
                     asked_for: Mapping[str, Any] | None = None) -> Comment:
        return self.ask(self._mode_issue(), "clear_report", text, asked_for=asked_for)

    def record_report(self, text: str, *, report_kind: str, meeting_reason: str | None = None) -> Comment:
        """cat's report, as the comment's own text: a status report, the
        call of a meeting with its reason, or the meeting's report."""
        return self.ask(self._mode_issue(), "record_report", text, report_kind=report_kind,
                        meeting_reason=meeting_reason)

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
        runs with their outcomes and pins, the assessments, the incidents."""
        return read(self.ledger.issue(number), self.blackboard)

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

    def records(self, since: datetime) -> dict[int, View]:
        """Every open issue, and every issue changed since a time, as the
        blackboard's replies give each: what the lines of work are reckoned from."""
        numbers = {*self.ledger.open_issues(), *self.ledger.changed(since)}
        return {number: self.read(number) for number in sorted(numbers)}

    def lines(self, since: datetime) -> tuple[list[Line], dict[int, View]]:
        """The lines of work among those records, with the records."""
        views = self.records(since)
        return lines_of(views), views

    def mode_at(self) -> int | None:
        """The issue that holds the installation's mode: the first one the
        blackboard opened as that. None until the blackboard has opened it."""
        if self._mode_at is None:
            for number in sorted(self.ledger.labelled(MODE_LABEL)):
                if mode_of(self.ledger.issue(number), self.blackboard) is not None:
                    self._mode_at = number
                    break
        return self._mode_at

    def mode(self) -> str:
        """The installation's mode now. Event-driven where nothing says otherwise."""
        number = self.mode_at()
        return (self.read(number).mode if number is not None else None) or "event-driven"

    def mode_view(self) -> View | None:
        """The issue that holds the mode, as the blackboard's replies give it."""
        number = self.mode_at()
        return self.read(number) if number is not None else None

    def _mode_issue(self) -> int:
        number = self.mode_at()
        if number is None:
            raise ModeNotOpened
        return number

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
