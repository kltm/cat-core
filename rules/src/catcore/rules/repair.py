"""Coherency: the written rules of the ledger, and putting back what departs
from them.

The ledger is the shared record, and the blackboard's outputs on it (its
replies, the status label, the containment label, its pins and tags) say
what the record is. A person with rights in GitHub can change any of them.
Nothing stops that, and the blackboard's state does not come from what was
changed: it reads its own replies as it last wrote them, and puts its
outputs back. Each repair is stated on the issue, with the rule that
required it.

    1  An issue with a recorded state has exactly that state's status label.
    2  A launched run has its pin on the issue, and an ended run has its
       outcome. A reply that was deleted leaves a place that is filled, and
       the input it answered is not enacted a second time.
    3  A pin resolves, or is marked as lost. A deleted tag is made again.
    4  (A correction and an assessment have an author and a reason: with the
       operations that write them, which come later.)
    5  A closed issue has no run in progress: closing is a stop.
    6  A reply reads as the blackboard wrote it.
    7  An issue carries the containment label exactly while an incident
       holds one of its items, and a contained comment is collapsed.

The same output is put back at most once in a set interval. One changed
again and again is raised as one incident for people.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

import yaml
from catcore.contracts import CONTRACT_VERSION, markers, model, states, validate

from . import replies
from .ledger import Comment, Issue
from .view import View, incident_of

if TYPE_CHECKING:
    from .blackboard import Blackboard

#: An output is put back at most once in this long.
REPAIR_INTERVAL_S = 60
#: Put back this many times within this long, an output is raised as an incident.
REPEATED_TIMES = 3
REPEATED_WITHIN_S = 3600
#: An issue's pins are read again at most this often.
CHECK_PINS_EVERY_S = 900

_LABEL = re.compile(r"[a-z][a-z0-9:-]{0,60}")


def _sha(text: str | bytes) -> str:
    return hashlib.sha256(text.encode() if isinstance(text, str) else text).hexdigest()


class Repairs:
    """The part of the blackboard that keeps its outputs as it wrote them."""

    # ------------------------------------------------------------------
    # Rule 6: a reply reads as the blackboard wrote it
    # ------------------------------------------------------------------

    def _own_text(self: Blackboard, node_id: str) -> str | None:
        """The text the blackboard itself last gave one of its comments, or
        its issue's body, from GitHub's history of it."""
        return next((r.text for r in self.ledger.revisions(node_id) if r.editor == self.own), None)

    def _as_written(self: Blackboard, issue: Issue) -> Issue:
        """The issue with each text of the blackboard's as the blackboard
        last wrote it, whatever anyone has edited it into since."""
        comments: list[Comment] = []
        for comment in issue.comments:
            if comment.author == self.own and comment.edited_by_another:
                # With no text of the blackboard's own to go back to, the
                # comment is read as no reply at all, never as edited.
                comment = replace(comment, body=self._own_text(comment.node_id) or "")
            comments.append(comment)
        body = issue.body
        if issue.author == self.own and issue.edited_by_another:
            body = self._own_text(issue.node_id) or body
        return replace(issue, comments=tuple(comments), body=body)

    def _rule_6(self: Blackboard, issue: Issue) -> None:
        for comment in issue.comments:
            if comment.author != self.own or not comment.edited_by_another:
                continue
            own = self._own_text(comment.node_id)
            if own is None or own == comment.body:
                continue
            view = self._view(issue.number)
            if self._paced(view, "reply-edited", comment.node_id):
                continue
            self.ledger.rewrite(comment.id, own)
            self._repaired(view, 6, "reply-edited", comment=comment.node_id, changed_by=comment.edited_by_another)
        if issue.author == self.own and issue.edited_by_another:
            own = self._own_text(issue.node_id)
            view = self._view(issue.number)
            incident = incident_of(view.issue, self.own)
            if own is None or own == issue.body or incident is None:
                return
            if self._paced(view, "reply-edited", issue.node_id):
                return
            self.ledger.edit_issue(issue.number, replies.incident_title(incident), own)
            self._repaired(view, 6, "reply-edited", comment=issue.node_id, changed_by=issue.edited_by_another)

    # ------------------------------------------------------------------
    # Stating a repair, and how often
    # ------------------------------------------------------------------

    def _repairs_of(self: Blackboard, view: View, output: str, comment: str | None = None) -> list[datetime]:
        """When this output was put back within the last while, from the
        repairs stated on the issue."""
        since = self.now() - timedelta(seconds=REPEATED_WITHIN_S)
        return [
            reply.event.time
            for _, reply in view.replies
            if reply.repair is not None
            and reply.repair.output == output
            and (comment is None or reply.repair.comment == comment)
            and reply.event.time >= since
        ]

    def _paced(self: Blackboard, view: View, output: str, comment: str | None = None) -> bool:
        """Whether this output was put back so lately that it waits."""
        before = self._repairs_of(view, output, comment)
        return bool(before) and (self.now() - max(before)).total_seconds() < REPAIR_INTERVAL_S

    def _repaired(
        self: Blackboard,
        view: View,
        rule: int,
        output: str,
        *,
        seq: int | None = None,
        reply: dict[str, Any] | None = None,
        **fields: Any,
    ) -> None:
        """Say on the issue what was put back, and under which rule. An
        output put back again and again is raised once, as an incident."""
        repair = model.Repair(
            kind="Repair",
            contract_version=CONTRACT_VERSION,
            rule=rule,
            output=output,
            seq=seq if output == "reply-deleted" else None,
            **{name: value for name, value in fields.items() if value},
        )
        self._say(view, "repair-made", answers=f"repair:{seq or view.next_seq}", who=self._who(self.own),
                  repair=repair, seq=seq, **(reply or {}))
        self.note("repaired", request={"repository": self.ledger_name, "number": view.number},
                  rule=rule, output=output)
        if output in ("reply-deleted", "launch-pin", "run-outcome", "pin-lost"):
            return
        after = self._view(view.number)
        comment = fields.get("comment")
        if len(self._repairs_of(after, output, comment)) < REPEATED_TIMES:
            return
        item = model.ItemRef(item_kind="output", output=output, node_id=comment)
        key = f"output:{output}" + (f":{comment}" if comment else "")
        note = after.incidents.get(key)
        if note is None or note.status != "open":
            self._contain(after, item, [], "repeated-change", self._who(self.own))

    def _changed_by(self: Blackboard, number: int, names: tuple[str, ...]) -> str:
        """Who last changed one of these labels since the blackboard last
        set one, from GitHub's history of the issue. Empty when nobody did:
        the blackboard's own write was cut short."""
        who = ""
        for change in self.ledger.label_changes(number):
            if not change.name.startswith(names):
                continue
            who = "" if change.actor == self.own else change.actor
        return who

    # ------------------------------------------------------------------
    # The rules, one issue at a time
    # ------------------------------------------------------------------

    def _cohere(self: Blackboard, number: int) -> None:
        """Compare an issue with the rules and put back what departs from
        them."""
        self._rule_6(self.ledger.issue(number))
        view = self._view(number)
        incident = incident_of(view.issue, self.own)
        if incident is not None:
            self._cohere_incident(view, incident)
            return
        if not view.replies:
            return
        for rule in (self._rule_2, self._rule_5, self._rule_1, self._rule_7, self._rule_3):
            if rule(view):
                view = self._view(number)

    def _rule_1(self: Blackboard, view: View) -> bool:
        if view.state is None:
            return False
        want = f"status:{view.state}"
        have = sorted(label for label in view.issue.labels if label.startswith("status:"))
        if have == [want]:
            return False
        who = self._changed_by(view.number, ("status:",))
        if not who:
            self.ledger.set_status(view.number, want)
            return True
        if self._paced(view, "status-label"):
            return False
        self.ledger.set_status(view.number, want)
        found = [label for label in have if _LABEL.fullmatch(label)]
        self._repaired(view, 1, "status-label", found=found, restored=want, changed_by=who)
        return True

    def _rule_2(self: Blackboard, view: View) -> bool:
        wrote = False
        if view.gaps:
            # A reply was deleted. An input older than the newest reply and
            # with no answer is one whose answer is gone: it is not enacted
            # a second time, against a state it was never given in.
            newest = max(comment.created_at for comment, _ in view.replies)
            stale = [
                comment.node_id
                for comment in view.issue.comments
                if comment.author != self.own
                and comment.node_id not in view.answered
                and (comment.edited_at or comment.created_at) < newest
                and (markers.find(markers.ASK, comment.body) is not None or markers.command(comment.body))
            ]
            places: list[int | None] = [*view.gaps, *([None] * max(0, len(stale) - len(view.gaps)))]
            for index, place in enumerate(places):
                self._repaired(self._view(view.number), 2, "reply-deleted", seq=place,
                               not_enacted=stale[index] if index < len(stale) else None)
            wrote = True
            view = self._view(view.number)

        for run_id, facts in view.runs.items():
            if facts.removed:
                continue
            current = run_id == view.run_id
            if current and view.state in states.IN_PROGRESS:
                continue
            if facts.launch is None and run_id not in self._no_launch:
                pin = self._launch_pin_again(view, run_id)
                if pin is None:
                    self._no_launch.add(run_id)
                else:
                    self._repaired(view, 2, "launch-pin", reply={"run_id": run_id, "pin": pin})
                    wrote = True
            if facts.outcome is None and not current:
                outcome, cause, pin = self._outcome_again(view, run_id)
                self._repaired(view, 2, "run-outcome",
                               reply={"run_id": run_id, "outcome": outcome, "cause": cause, "pin": pin})
                wrote = True
        return wrote

    def _launch_pin_again(self: Blackboard, view: View, run_id: str) -> model.Pin | None:
        """A launch's pin, from the commit that put the envelope there."""
        repository = self.repository(view.number)
        paths = [f"brief/{run_id}/brief.yaml", f"brief/{run_id}/envelope.yaml"]
        if not self.ledger.repository_exists(repository):
            return None
        commit = self.ledger.first_commit(repository, paths[1])
        if commit is None:
            return None
        files = []
        for path in paths:
            content = self.ledger.read(repository, path, commit)
            if content is None:
                return None
            files.append(model.FileRef(path=path, sha256=_sha(content)))
        return model.Pin(kind="Pin", contract_version=CONTRACT_VERSION, repository=repository, commit=commit,
                         purpose="launch", run_id=run_id, files=files)

    def _verdict(self: Blackboard, repository: str, run_id: str, ref: str | None = None) -> model.Acceptance | None:
        """The blackboard's verdict on a run, as kept in its repository."""
        raw = self.ledger.read(repository, f"blackboard/{run_id}/acceptance.yaml", ref)
        if raw is None or not validate(raw, kind="Acceptance").ok:
            return None
        return model.Acceptance.model_validate(yaml.safe_load(raw))

    def _acceptance_pin_again(self: Blackboard, repository: str, run_id: str) -> model.Pin | None:
        """An accepted run's pin, from the tag that names its commit."""
        tag = f"accepted/{run_id}"
        commit = self.ledger.tag_commit(repository, tag)
        if commit is None:
            return None
        files = []
        for path in (f"runs/{run_id}/result.yaml", f"runs/{run_id}/manifest.yaml",
                     f"blackboard/{run_id}/acceptance.yaml"):
            content = self.ledger.read(repository, path, commit)
            if content is None:
                return None
            files.append(model.FileRef(path=path, sha256=_sha(content)))
        return model.Pin(kind="Pin", contract_version=CONTRACT_VERSION, repository=repository, commit=commit,
                         tag=tag, purpose="acceptance", run_id=run_id, files=files)

    def _outcome_again(self: Blackboard, view: View, run_id: str) -> tuple[str, str | None, model.Pin | None]:
        """How an earlier run ended, as far as its repository says."""
        repository = self.repository(view.number)
        verdict = self._verdict(repository, run_id) if self.ledger.repository_exists(repository) else None
        if verdict is not None and verdict.verdict == "accepted":
            return "done", None, self._acceptance_pin_again(repository, run_id)
        if verdict is not None and verdict.verdict == "rejected":
            return "failed", verdict.cause or "result-rejected", None
        return "failed", "not-recorded", None

    def _verdict_again(self: Blackboard, view: View, repository: str) -> bool:
        """The current run is in progress by the replies, and its repository
        holds the blackboard's final verdict on it: the reply that said so
        was deleted. It is written again from the repository."""
        run_id = view.run_id or ""
        verdict = self._verdict(repository, run_id)
        if verdict is None or verdict.verdict == "sent-back":
            return False
        answers = f"result:{verdict.result_commit}"
        who = self._who("github-actions[bot]")
        if verdict.verdict == "accepted":
            pin = self._acceptance_pin_again(repository, run_id)
            if pin is None:
                return False
            self._say(view, "result-accepted", answers=answers, who=who, operation="submit_result", state="done",
                      run_id=run_id, outcome="done", pin=pin)
            return True
        failed = [check for check in verdict.checks if not check.passed] or None
        note = None
        if verdict.cause == "contained":
            item = model.ItemRef(item_kind="result", run_id=run_id, commit=verdict.result_commit)
            names = [check.name for check in failed or [] if check.name.startswith("identity.")]
            note = self._open_incident(view, item, names, "hazard-check", self._who(self.own))
        self._say(view, "result-rejected", answers=answers, who=who, operation="submit_result", state="failed",
                  run_id=run_id, outcome="failed", cause=verdict.cause, failed_checks=failed,
                  incident=note, contained=True if note else None)
        return True

    def _rule_3(self: Blackboard, view: View) -> bool:
        last = self._pins_read.get(view.number)
        now = self.now()
        if last is not None and (now - last).total_seconds() < CHECK_PINS_EVERY_S:
            return False
        self._pins_read[view.number] = now
        wrote = False
        there: dict[str, bool] = {}
        for comment, reply in view.replies:
            pin = reply.pin
            if pin is None or pin.lost:
                continue
            if pin.repository not in there:
                there[pin.repository] = self.ledger.repository_exists(pin.repository)
            if not there[pin.repository] or not self.ledger.commit_exists(pin.repository, pin.commit):
                marked = reply.model_copy(update={"pin": pin.model_copy(update={"lost": True})})
                self.ledger.rewrite(comment.id, replies.compose(marked))
                self._repaired(self._view(view.number), 3, "pin-lost", comment=comment.node_id)
                wrote = True
            elif pin.tag and self.ledger.tag_commit(pin.repository, pin.tag) != pin.commit:
                self.ledger.delete_tag(pin.repository, pin.tag)
                self.ledger.tag(pin.repository, pin.tag, pin.commit)
                self._repaired(self._view(view.number), 3, "tag", restored=pin.tag)
                wrote = True
        return wrote

    def _rule_5(self: Blackboard, view: View) -> bool:
        if view.issue.open or view.state is None or view.state in states.FINAL:
            return False
        # Closed while the service was not looking: a stop like any other.
        self._stop(view, f"closed:{view.number}", model.Actor(actor_class="person"), asked=False)
        return True

    def _rule_7(self: Blackboard, view: View) -> bool:
        wrote = False
        have = "contained" in view.issue.labels
        if have != view.contained:
            who = self._changed_by(view.number, ("contained",))
            if not who:
                self.ledger.set_label(view.number, "contained", view.contained)
                wrote = True
            elif not self._paced(view, "containment-label"):
                self.ledger.set_label(view.number, "contained", view.contained)
                self._repaired(view, 7, "containment-label", restored="contained" if view.contained else None,
                               changed_by=who)
                wrote = True
        for note in view.incidents.values():
            if note.item_kind != "comment" or note.status != "open":
                continue
            comment = view.source(note.item)
            if isinstance(comment, Comment) and not comment.hidden:
                if self._paced(view, "comment-collapsed", comment.node_id):
                    continue
                self.ledger.hide(comment.node_id)
                self._repaired(self._view(view.number), 7, "comment-collapsed", comment=comment.node_id)
                wrote = True
        return wrote

    def _cohere_incident(self: Blackboard, view: View, incident: model.Incident) -> None:
        """An incident's own issue: its label, whether it is open, and
        whether the issue that holds the item agrees with it."""
        if "kind:incident" not in view.issue.labels:
            who = self._changed_by(view.number, ("kind:incident",))
            if not who or not self._paced(view, "kind-label"):
                self.ledger.set_label(view.number, "kind:incident", True)
                if who:
                    self._repaired(view, 7, "kind-label", restored="kind:incident", changed_by=who)
                view = self._view(view.number)
        if not view.issue.open:
            # Closed while the service was not looking.
            self._incident_closed(view, incident, model.Actor(actor_class="person"))
        self._settle(self._view(view.number), incident)
