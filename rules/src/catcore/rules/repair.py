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
       the input it answered is not enacted a second time. A reply whose
       comment was deleted is said again from the copy.
    3  A pin resolves, or is marked as lost. A deleted tag is made again.
    4  A correction and an assessment have an author and a reason. A label
       put on by hand that reads as one is not one, and is said not to be.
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
from catcore.contracts import CONTRACT_VERSION, Failed, markers, model, states, validate

from . import hazard, replies
from .ledger import Comment, Issue
from .view import (
    REPORT_LABEL,
    TASK_LABEL,
    View,
    incident_of,
    mode_of,
    report_of,
    stretch_of,
    task_of,
)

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

#: The line a reply carries when it is said again after its comment was
#: deleted. It is the last thing in the comment, under the marker, so that
#: a reader who scrolls to the reply sees why it is at the end of the issue.
SAID_AGAIN = (
    "_This reply was written again: its comment was deleted, and the blackboard keeps its own copy "
    "of every reply. It therefore stands here rather than in its place above, and anything it had "
    "quoted from elsewhere \u2014 the words of a result or of an acceptance \u2014 is not in it, because the "
    "copy keeps a reply and not its words. What the record says is unchanged._"
)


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
        own = [r for r in self.ledger.revisions(node_id) if r.editor == self.own]
        return max(own, key=lambda r: r.edited_at).text if own else None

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
        mine = self._last_repair.get((view.number, output, comment))
        if mine is not None:
            before.append(mine)
        waits = bool(before) and (self.now() - max(before)).total_seconds() < REPAIR_INTERVAL_S
        self._waiting = self._waiting or waits
        return waits

    def _pins_due(self: Blackboard, number: int) -> bool:
        """Whether the issue's pins are to be read again (rule 3)."""
        last = self._pins_read.get(number)
        return last is None or (self.now() - last).total_seconds() >= CHECK_PINS_EVERY_S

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
        view = self._view(view.number)  # the next number is read at the moment of writing
        paced_by = fields.get("comment") or (reply or {}).get("run_id") or (str(seq) if seq else None)
        self._last_repair[(view.number, output, paced_by)] = self.now()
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

    def _changed_by(self: Blackboard, view: View, name: str) -> str:
        """Who last changed this label (or, for `status:`, any status
        label) since the blackboard's newest reply, from GitHub's history
        of the issue. Empty when nobody did: the label and the reply were
        to be written together, and the blackboard's own write was cut
        short."""
        since = max((comment.created_at for comment, _ in view.replies), default="")
        who = ""
        for change in self.ledger.label_changes(view.number):
            matches = change.name.startswith(name) if name.endswith(":") else change.name == name
            if matches and change.at >= since:
                who = "" if change.actor == self.own else change.actor
        return who

    # ------------------------------------------------------------------
    # The rules, one issue at a time
    # ------------------------------------------------------------------

    def _cohere(self: Blackboard, number: int) -> None:
        """Compare an issue with the rules and put back what departs from
        them."""
        with self.ledger:
            self._cohere_within(number)

    def _cohere_within(self: Blackboard, number: int) -> None:
        self._rule_6(self.ledger.issue(number))
        view = self._view(number)
        incident = incident_of(view.issue, self.own)
        if incident is not None:
            self._cohere_incident(view, incident)
            return
        if report_of(view.issue, self._cat_login) is not None:
            self._cohere_report(view)
            return
        if task_of(view.issue, self._cat_login) is not None:
            self._cohere_task(view)
            return
        if mode_of(view.issue, self.own) is not None or stretch_of(view.issue, self.own) is not None:
            # An issue an earlier release opened for the mode or for a
            # stretch. The mode is cat's own state and a stretch has no
            # record; one already written is left exactly as it stands,
            # closed or open as its last pass left it.
            return
        if view.known is not None:
            self._cohere_known(view)
            return
        if view.synthesis:
            self._cohere_synthesis(view)
            return
        if view.procedure is not None:
            self._cohere_procedure(view)
            return
        if not view.replies:
            return
        for rule in (self._said_again, self._rule_2, self._rule_5, self._rule_1, self._rule_4,
                     self._rule_7, self._rule_3):
            if rule(view):
                view = self._view(number)
        # The account is part of a record's coherency, not only of a reply:
        # a record that was answered before this release gains one when the
        # blackboard next looks at it.
        self._write_account(number)

    def _rule_1(self: Blackboard, view: View) -> bool:
        if view.state is None:
            return False
        want = f"status:{view.state}"
        have = sorted(label for label in view.issue.labels if label.startswith("status:"))
        if have == [want]:
            return False
        who = self._changed_by(view, "status:")
        if not who:
            self.ledger.set_status(view.number, want)
            return True
        if self._paced(view, "status-label"):
            return False
        self.ledger.set_status(view.number, want)
        found = [label for label in have if _LABEL.fullmatch(label)]
        self._repaired(view, 1, "status-label", found=found, restored=want, changed_by=who)
        return True

    def _stale(self: Blackboard, view: View) -> list[str]:
        """The inputs whose answer was deleted: when a reply is missing, an
        input written before the newest reply and with no answer. Such an
        input is not enacted a second time, against a state it was never
        given in. When it was written is what counts, not when it was last
        edited."""
        if not view.gaps:
            return []
        newest = max(comment.created_at for comment, _ in view.replies)
        sources: list[Issue | Comment] = [view.issue, *view.issue.comments]
        return [
            source.node_id
            for source in sources
            if source.author != self.own
            and source.node_id not in view.answered
            and source.created_at < newest
            and (source is view.issue or markers.find(markers.ASK, source.body) is not None
                 or markers.command(source.body) is not None)
        ]

    def _rule_2(self: Blackboard, view: View) -> bool:
        wrote = False
        # A place with no reply in it, and an input left unanswered by it.
        # Since step 5 a number with nothing at it no longer means a reply
        # was deleted: a record read back from a copy that has been lost is
        # rebuilt from the comments, which hold no progress, so every
        # launch handed over and every run that started leaves a number
        # empty. Those answered nobody, and there is nothing to protect. So
        # the place is filled where it left an input unanswered, and
        # nowhere else; a gap with no such input is in the journal
        # (`trail-comment-gone`) and not on the ledger, because saying a
        # reply was deleted there would as often be wrong.
        for index, unanswered in enumerate(self._stale(view)):
            place = view.gaps[index] if index < len(view.gaps) else None
            if self._paced(view, "reply-deleted", str(place) if place else None):
                continue
            self._repaired(view, 2, "reply-deleted", seq=place, not_enacted=unanswered)
            wrote = True
        if wrote:
            view = self._view(view.number)

        for run_id, facts in view.runs.items():
            if facts.removed:
                continue
            current = run_id == view.run_id
            if current and view.state in states.IN_PROGRESS:
                continue
            if facts.launch is None and run_id not in self._no_launch and not self._paced(view, "launch-pin", run_id):
                pin = self._launch_pin_again(view, run_id)
                if pin is None:
                    self._no_launch.add(run_id)
                else:
                    self._repaired(view, 2, "launch-pin", reply={"run_id": run_id, "pin": pin})
                    wrote = True
            if facts.outcome is None and not current and not self._paced(view, "run-outcome", run_id):
                outcome, cause, pin = self._outcome_again(view, run_id)
                self._repaired(view, 2, "run-outcome",
                               reply={"run_id": run_id, "outcome": outcome, "cause": cause, "pin": pin})
                wrote = True
        return wrote

    def _said_again(self: Blackboard, view: View) -> bool:
        """A reply of the blackboard's whose comment someone deleted, said
        again on the issue from the copy.

        Since step 5 the copy is where a reply is kept and a comment is
        only how it was said, so a deleted comment costs the record
        nothing: the state stands, the input stays answered, and rule 2
        fills no place for it. What the ledger loses is the line a reader
        would have read, and that is what comes back here.

        It comes back shorter. The copy keeps a reply and never its words,
        so anything the reply quoted from outside itself \u2014 a result's
        summary, the words of an acceptance \u2014 is not in it to write again;
        and it is written now, at the end of the issue, not where it was.
        Both are said in the comment, so that nobody reads the shorter line
        as the whole of what stood there. Nothing paces this: the copy
        learns the new comment's id, after which the reply is said again
        and the rule is quiet."""
        held = self.trail.replies(view.number)
        there = {comment.node_id for comment in view.issue.comments}
        gone = [(said, reply) for said, reply in held if said.node_id and said.node_id not in there]
        if not gone:
            return False
        where = {"repository": self.ledger_name, "number": view.number}
        whole = {reply.event.seq: (said, reply) for said, reply in held}
        for said, reply in gone:
            text = replies.compose(reply) + "\n\n" + SAID_AGAIN
            made = self.ledger.reply(view.number, text)
            whole[reply.event.seq] = (made, reply)
            self.note("trail-said-again", request=where, event=reply.event.event_kind,
                      seq=reply.event.seq, run_id=reply.run_id)
        self.trail.write(view.number, [whole[place] for place in sorted(whole)])
        self._kept(view.number, where)
        return True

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
            # The tag was deleted too: the verdict's own commit is the newest
            # that wrote the verdict's file, and the tag is made again there.
            commit = self.ledger.last_commit(repository, f"blackboard/{run_id}/acceptance.yaml")
            if commit is None:
                return None
            self.ledger.tag(repository, tag, commit)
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
        holds a verdict of the blackboard's that no reply states: the reply
        was deleted. It is written again from the repository."""
        run_id = view.run_id or ""
        verdict = self._verdict(repository, run_id)
        if verdict is None or (verdict.verdict == "sent-back" and view.sent_back):
            return False
        answers = f"result:{verdict.result_commit}"
        who = self._who("github-actions[bot]")
        failed = [check for check in verdict.checks if not check.passed] or None
        if verdict.verdict == "accepted":
            pin = self._acceptance_pin_again(repository, run_id)
            if pin is None:
                return False
            self._say(view, "result-accepted", answers=answers, who=who, operation="submit_result", state="done",
                      run_id=run_id, outcome="done", pin=pin, **self._quoted_at(pin, run_id))
        elif verdict.verdict == "sent-back":
            self._say(view, "result-sent-back", answers=answers, who=who, operation="submit_result",
                      state="running", run_id=run_id, sent_back=True, failed_checks=failed)
        else:
            note = None
            if verdict.cause == "contained":
                item = model.ItemRef(item_kind="result", run_id=run_id, commit=verdict.result_commit)
                names = hazard.among(Failed(check.name) for check in failed or [])
                note = self._open_incident(view, item, names, "hazard-check", self._who(self.own))
            self._say(view, "result-rejected", answers=answers, who=who, operation="submit_result", state="failed",
                      run_id=run_id, outcome="failed", cause=verdict.cause, failed_checks=failed,
                      incident=note, contained=True if note else None)
        return True

    def _rule_3(self: Blackboard, view: View) -> bool:
        if not self._pins_due(view.number):
            return False
        self._pins_read[view.number] = self.now()
        wrote = False
        there: dict[str, bool] = {}
        for comment, reply in view.replies:
            pin = reply.pin
            if pin is None or pin.lost:
                continue
            if pin.repository not in there:
                there[pin.repository] = self.ledger.repository_exists(pin.repository)
            if not there[pin.repository] or not self.ledger.commit_exists(pin.repository, pin.commit):
                if not comment.id:
                    continue  # a reply with no comment of its own: nothing to rewrite
                marked = reply.model_copy(update={"pin": pin.model_copy(update={"lost": True})})
                self.ledger.rewrite(comment.id, replies.compose(marked))
                # The copy is what the reply is read back from, so a reply
                # the blackboard rewrites is rewritten there too.
                self.trail.append(view.number, comment, marked)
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
            who = self._changed_by(view, "contained")
            if not who:
                self.ledger.set_label(view.number, "contained", view.contained)
                wrote = True
            elif not self._paced(view, "containment-label"):
                self.ledger.set_label(view.number, "contained", view.contained)
                self._repaired(view, 7, "containment-label", restored="contained" if view.contained else None,
                               changed_by=who)
                wrote = True
        for note in view.incidents.values():
            comment = view.source(note.item) if note.item_kind == "comment" else None
            if not isinstance(comment, Comment):
                continue
            if note.status == "dismissed" and comment.hidden:
                self.ledger.show(comment.node_id)  # a dismissal that was cut short
                wrote = True
            if note.status != "open":
                continue
            if not comment.hidden:
                if self._paced(view, "comment-collapsed", comment.node_id):
                    continue
                self.ledger.hide(comment.node_id)
                self._repaired(self._view(view.number), 7, "comment-collapsed", comment=comment.node_id)
                wrote = True
        return wrote

    def _cohere_report(self: Blackboard, view: View) -> None:
        """A report cat wrote: its label, and no more. The words are cat's,
        written with an intent behind them, so the blackboard does not
        repair them, does not write an account into the body, and does not
        close or reopen the issue. Labelling it is form, which is the
        blackboard's; what it says is content, which is cat's."""
        if REPORT_LABEL not in view.issue.labels:
            self.ledger.set_label(view.number, REPORT_LABEL, True)

    def _cohere_task(self: Blackboard, view: View) -> None:
        """A task cat opened: its label, and no more.

        The same hands-off as a report, and for the same reason — the body
        is cat's, written for the person who asked. One thing more is
        deliberate: the blackboard does not reopen a task a person closed,
        because closing it is how a person calls a task off without needing
        cat at all.
        """
        if TASK_LABEL not in view.issue.labels:
            self.ledger.set_label(view.number, TASK_LABEL, True)

    def _cohere_incident(self: Blackboard, view: View, incident: model.Incident) -> None:
        """An incident's own issue: its label, whether it is open, and
        whether the issue that holds the item agrees with it."""
        if "kind:incident" not in view.issue.labels:
            who = self._changed_by(view, "kind:incident")
            if not who or not self._paced(view, "kind-label"):
                self.ledger.set_label(view.number, "kind:incident", True)
                if who:
                    self._repaired(view, 7, "kind-label", restored="kind:incident", changed_by=who)
                view = self._view(view.number)
        status = self._incident_status(view, incident)
        if not view.issue.open:
            # Closed while the service was not looking.
            self._incident_closed(view, incident, model.Actor(actor_class="person"))
        elif status in ("dismissed", "closed"):
            self.ledger.close(view.number)  # answered, and the service stopped before it closed the issue
        self._settle(self._view(view.number), incident)
