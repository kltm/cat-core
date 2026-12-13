"""Hazardous content: report, contain, and a person's answer.

When the hazard checkpoint matches, or a person reports an item, the item is
contained at once by steps that can be undone: the issue is labelled, a
comment is collapsed, and an incident is opened as an issue of its own. The
incident names the check and where the item is, never what it says.
Containment keeps an item from being acted on and from spreading; it does
not hide it from the group.

Only a person's answer on the incident's issue changes that. `/dismiss` says
the item is not hazardous: containment is lifted and the item is handled as
if it had just arrived, without the checks that person set aside. `/remove`
confirms the removal: the content is cleared from each place code can reach,
a stub says that something was removed, and what code cannot clear is listed
for a person. The blackboard destroys nothing by itself.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

import yaml
from catcore.contracts import (
    CONTRACT_VERSION,
    Failed,
    identity_failures,
    item_key,
    model,
    states,
    validate,
)

from . import hazard, replies
from .ledger import Comment, Issue
from .view import View, incident_of, under_containment

if TYPE_CHECKING:
    from .blackboard import Blackboard

_ANSWERS = {"dismiss_incident", "remove_content"}


class Containment:
    """The part of the blackboard that contains an item and enacts a
    person's answer to its incident."""

    # ------------------------------------------------------------------
    # The checkpoint, for an input
    # ------------------------------------------------------------------

    def _set_aside(self: Blackboard, view: View, node_id: str | None) -> set[str]:
        """The checks a person set aside for an item, by dismissing its incident."""
        note = view.incidents.get(node_id or "")
        return set(note.checks or []) if note is not None and note.status == "dismissed" else set()

    def _allowed(self: Blackboard, failed: list[Failed], aside: set[str]) -> list[Failed]:
        return [f for f in failed if f.check not in aside]

    def _hazards(self: Blackboard, view: View, source: Issue | Comment, data: dict[str, Any] | None) -> list[str]:
        """The hazard checks an input matches and no person has set aside.
        Empty for an item an incident already holds."""
        note = view.incidents.get(source.node_id)
        if note is not None and note.status != "dismissed":
            return []
        texts = {"body": source.body}
        if isinstance(source, Issue):
            texts["title"] = source.title
        found = set(hazard.check(texts))
        if data is not None:
            found |= set(hazard.among(identity_failures(data)))
        return sorted(found - self._set_aside(view, source.node_id))

    def _checkpoint(self: Blackboard, view: View, source: Issue | Comment, data: dict[str, Any] | None) -> bool:
        """Whether an input may be handled. One that matches is contained."""
        note = view.incidents.get(source.node_id)
        if note is not None and note.status != "dismissed":
            return False
        found = self._hazards(view, source, data)
        if not found:
            return True
        kind = "issue" if isinstance(source, Issue) else "comment"
        item = model.ItemRef(item_kind=kind, node_id=source.node_id)
        self._contain(view, item, found, "hazard-check", self._who(self.own))
        return False

    # ------------------------------------------------------------------
    # Containing
    # ------------------------------------------------------------------

    def _incident_issue(self: Blackboard, record: model.IssueRef, key: str) -> int | None:
        """The open incident about this item, when there is one already."""
        for number in self.ledger.incidents():
            incident = incident_of(self._as_written(self.ledger.issue(number)), self.own)
            if incident is not None and incident.record == record and item_key(incident.item) == key:
                return number
        return None

    def _open_incident(
        self: Blackboard,
        view: View,
        item: model.ItemRef,
        checks: list[str],
        reason: str,
        who: model.Actor,
        reported_in: str | None = None,
    ) -> model.IncidentNote:
        """Open the incident's issue, unless one is open for the same item."""
        key = item_key(item) or ""
        record = model.IssueRef(repository=self.ledger_name, number=view.number)
        number = self._incident_issue(record, key)
        if number is None:
            incident = model.Incident(
                kind="Incident",
                contract_version=CONTRACT_VERSION,
                record=record,
                item=item,
                reason=reason,
                checks=checks or None,
                reported_by=who,
                reported_in=reported_in,
                opened_at=self.now(),
            )
            number = self.ledger.open_issue(
                replies.incident_title(incident), replies.incident_body(incident), ["kind:incident"]
            )
            self.note("incident-opened", request={"repository": self.ledger_name, "number": view.number},
                      incident=number, reason=reason, checks=checks)
        return model.IncidentNote(issue=number, item=key, item_kind=item.item_kind, run_id=item.run_id,
                                  reason=reason, status="open", checks=checks or None)

    def _contain(
        self: Blackboard,
        view: View,
        item: model.ItemRef,
        checks: list[str],
        reason: str,
        who: model.Actor,
        *,
        reported_in: str | None = None,
    ) -> None:
        """Contain an item by steps that can be undone, and say so."""
        note = self._open_incident(view, item, checks, reason, who, reported_in)
        holds = reason != "repeated-change"
        if holds and item.item_kind == "comment" and item.node_id:
            self.ledger.hide(item.node_id)
        if holds:
            self.ledger.set_label(view.number, "contained", True)
        self._say(view, "incident-opened", answers=reported_in or f"hazard:{note.item}", who=who,
                  operation="report_hazard" if holds else None, incident=note,
                  contained=True if holds else None)

    def _report(self: Blackboard, view: View, source: Comment | Issue, who: model.Actor, ask: model.Ask) -> None:
        """A person, or cat, names an item on this issue as hazardous."""
        if who.actor_class == "runner":
            self._refuse(view, source.node_id, who, "report_hazard", "hazard.not-for-a-runner")
            return
        if ask.run_id:
            facts = view.runs.get(ask.run_id)
            if facts is None or facts.removed:
                self._refuse(view, source.node_id, who, "report_hazard", "hazard.no-such-item")
                return
            pin = facts.acceptance or facts.launch
            item = model.ItemRef(item_kind="result", run_id=ask.run_id, commit=pin.commit if pin else None)
        elif ask.item:
            named = view.source(ask.item)
            if not isinstance(named, Comment):
                self._refuse(view, source.node_id, who, "report_hazard", "hazard.no-such-item")
                return
            if named.author == self.own:
                self._refuse(view, source.node_id, who, "report_hazard", "hazard.report-the-run")
                return
            item = model.ItemRef(item_kind="comment", node_id=named.node_id)
        else:
            item = model.ItemRef(item_kind="issue", node_id=view.issue.node_id)
        held = view.incidents.get(item_key(item) or "")
        if held is not None and under_containment(held):
            self._refuse(view, source.node_id, who, "report_hazard", "hazard.already-contained")
            return
        self._contain(view, item, [], "reported", who, reported_in=source.node_id)

    # ------------------------------------------------------------------
    # A person's answer, on the incident's own issue
    # ------------------------------------------------------------------

    def _incident_status(self: Blackboard, view: View, incident: model.Incident) -> str:
        note = view.incidents.get(item_key(incident.item) or "")
        return note.status if note is not None else "open"

    def _note(self: Blackboard, view: View, incident: model.Incident, status: str) -> model.IncidentNote:
        item = incident.item
        return model.IncidentNote(issue=view.number, item=item_key(item) or "", item_kind=item.item_kind,
                                  run_id=item.run_id, reason=incident.reason, status=status,
                                  checks=incident.checks or None)

    def _answer_incident(
        self: Blackboard, view: View, incident: model.Incident, source: Comment | Issue, who: model.Actor,
        operation: str | None,
    ) -> None:
        if operation not in _ANSWERS:
            self._refuse(view, source.node_id, who, None, "input.not-asked-this-way")
        elif who.actor_class != "person":
            self._refuse(view, source.node_id, who, operation, "incident.not-a-person")
        elif self._incident_status(view, incident) != "open":
            self._refuse(view, source.node_id, who, operation, "incident.already-answered")
        elif operation == "dismiss_incident":
            self._say(view, "incident-dismissed", answers=source.node_id, who=who, operation=operation,
                      incident=self._note(view, incident, "dismissed"))
            self.ledger.close(view.number)
            self._settle(self._view(view.number), incident)
        elif incident.reason == "repeated-change":
            self._refuse(view, source.node_id, who, operation, "incident.nothing-to-remove")
        elif (
            (incident.item.item_kind == "result" or self._gave(self._view(incident.record.number), incident.item))
            and self._view(incident.record.number).state in states.IN_PROGRESS
        ):
            # Removing a result, or a file a run was given, rewrites the
            # repository a runner is working in.
            self._refuse(view, source.node_id, who, operation, "incident.run-in-progress")
        else:
            self._remove(view, incident, source.node_id, who)

    def _incident_closed(self: Blackboard, view: View, incident: model.Incident, who: model.Actor) -> None:
        """A person closed an incident's issue. After a removal that means
        the steps left for a person are done. Before an answer it means
        nothing: the item stays contained, and the issue is opened again."""
        status = self._incident_status(view, incident)
        if status == "removed":
            self._say(view, "incident-closed", answers=f"closed:{view.number}", who=who,
                      incident=self._note(view, incident, "closed"))
            self._settle(self._view(view.number), incident)
        elif status == "open" and not self._paced(view, "incident-reopened"):
            self.ledger.reopen(view.number)
            self._repaired(view, 7, "incident-reopened", changed_by=who.account)

    def _settle(self: Blackboard, mine: View, incident: model.Incident) -> None:
        """Make the issue that holds the item agree with its incident. Safe
        to repeat: it writes only what the issue does not yet say."""
        key = item_key(incident.item) or ""
        note = mine.incidents.get(key)
        if note is None or note.status == "open":
            return
        origin = self._view(incident.record.number)
        theirs = origin.incidents.get(key)
        if theirs is not None and (theirs.issue != mine.number or theirs.status == note.status):
            return
        said = next((reply for _, reply in reversed(mine.replies)
                     if reply.incident is not None and reply.incident.status == note.status), None)
        if said is None:
            return
        output = incident.reason == "repeated-change"
        item = incident.item
        dismissed = note.status == "dismissed" and not output
        # What a dismissal undoes comes before the reply that says so, so
        # that a stop between the two leaves this to be done over.
        if dismissed and item.item_kind == "comment" and item.node_id:
            self.ledger.show(item.node_id)
        if dismissed and item.item_kind == "result":
            self._check_again(origin.number, incident)
            origin = self._view(origin.number)
        others = any(under_containment(n) for k, n in origin.incidents.items() if k != key)
        holds = others or under_containment(note)
        kind = {"dismissed": "incident-dismissed", "closed": "incident-closed"}.get(note.status, "content-removed")
        if note.status == "closed" and (theirs is None or theirs.status == "open"):
            kind = "content-removed"  # removed with nothing left for a person
        self._say(origin, kind, answers=f"incident:{mine.number}:{note.status}", who=said.event.asked_by,
                  operation=said.operation, incident=note,
                  removal=said.removal if kind == "content-removed" else None,
                  contained=None if output else holds)
        if output:
            return
        self.ledger.set_label(origin.number, "contained", holds)
        # The item is handled as if it had just arrived. Cut short here, the
        # timer finds it: an input with no answer and no incident holding it.
        if dismissed and item.item_kind == "comment" and item.node_id:
            self.input(origin.number, item.node_id)
        elif dismissed and item.item_kind == "issue":
            self.input(origin.number)

    def _check_again(self: Blackboard, number: int, incident: model.Incident) -> None:
        """A contained Result, after its incident was dismissed: checked
        again as if pushed now, without the checks that were set aside. The
        run has ended, so nothing is sent back."""
        item = incident.item
        view = self._view(number)
        ended = [reply for _, reply in view.replies if reply.run_id == item.run_id and reply.outcome]
        if (
            item.commit is None
            or view.run_id != item.run_id
            or view.state != "failed"
            or not ended
            or ended[-1].cause != "contained"
        ):
            return
        self._check(view, self.repository(number), item.commit, f"again:{item.commit}",
                    self._who("github-actions[bot]"), aside=set(incident.checks or []), ended=True)

    # ------------------------------------------------------------------
    # Removal
    # ------------------------------------------------------------------

    def _remove(self: Blackboard, mine: View, incident: model.Incident, answers: str, who: model.Actor) -> None:
        """Clear a contained item from each place code can reach. Every step
        can be repeated, so a removal that was cut short is done again from
        the start by the same input."""
        origin = self._view(incident.record.number)
        item = incident.item
        cleared: list[str] = []
        left: list[str] = []
        replaced: dict[str, str] = {}
        if item.item_kind == "comment":
            comment = origin.source(item.node_id or "")
            if isinstance(comment, Comment):
                self.ledger.delete_comment(comment.id)
            cleared.append("comment-deleted")
            left.append("notification-emails")
        elif item.item_kind == "issue":
            self.ledger.edit_issue(origin.number, replies.REMOVED_TITLE, replies.REMOVED_BODY)
            cleared.append("issue-text-replaced")
            left += ["issue-edit-history", "notification-emails"]
        elif item.item_kind == "result":
            cleared, replaced = self._remove_result(origin, mine, incident, who)
            left += ["old-commits", "model-provider"] if replaced else ["model-provider"]
        gave = self._gave(origin, item)
        begun = any(reply.event.event_kind == "removal-started" for _, reply in mine.replies)
        if item.item_kind in ("issue", "comment") and (gave or begun):
            # The item gave files: their copies go, and with them what each
            # run that was given one returned, which holds its text.
            given = {(one.path, one.sha256) for one in gave}
            runs = [run for run, facts in origin.runs.items() if facts.launch is not None
                    and any((file.path, file.sha256) in given for file in facts.launch.files)]
            more, replaced = self._take_out(origin, mine, incident, who, runs=runs,
                                            paths=sorted({one.path for one in gave}))
            cleared += ["kept-copies-removed", *more]
            left += ["old-commits", "given-files-elsewhere"]
        if item.node_id and self.forget(item.node_id):
            cleared.append("log-lines-cleared")
        removal = self._removal(mine, incident, who, replaced, cleared=cleared or None, left_for_a_person=left or None)
        status = "removed" if left else "closed"
        self._say(self._view(mine.number), "content-removed", answers=answers, who=who, operation="remove_content",
                  incident=self._note(mine, incident, status), removal=removal)
        self.note("removed", request={"repository": self.ledger_name, "number": origin.number},
                  incident=mine.number, cleared=cleared, left=left)
        if not left:
            self.ledger.close(mine.number)
        self._settle(self._view(mine.number), incident)

    def _removal(
        self: Blackboard, mine: View, incident: model.Incident, who: model.Actor, replaced: dict[str, str],
        **fields: Any,
    ) -> model.Removal:
        return model.Removal(
            kind="Removal",
            contract_version=CONTRACT_VERSION,
            incident=model.IssueRef(repository=self.ledger_name, number=mine.number),
            record=incident.record,
            item=incident.item,
            confirmed_by=who,
            removed_at=self.now(),
            checks=incident.checks or None,
            replaced=[model.Replaced(old=old, new=new) for old, new in replaced.items()] or None,
            **fields,
        )

    def _gave(self: Blackboard, origin: View, item: model.ItemRef) -> list[model.KeptFile]:
        """The files an issue or a comment gave, as the reply that answered
        it kept them: those the request did not keep, as they are, before."""
        before: dict[str, str] = {}
        for _, reply in origin.replies:
            if reply.kept is None:
                continue
            if item.node_id and reply.answers == item.node_id:
                return [one for one in reply.kept.files if before.get(one.name) != one.sha256]
            before = {one.name: one.sha256 for one in reply.kept.files}
        return []

    def _remove_result(
        self: Blackboard, origin: View, mine: View, incident: model.Incident, who: model.Actor
    ) -> tuple[list[str], dict[str, str]]:
        """Take a run's files out of its repository's history."""
        return self._take_out(origin, mine, incident, who, runs=[incident.item.run_id or ""], paths=[])

    def _take_out(
        self: Blackboard, origin: View, mine: View, incident: model.Incident, who: model.Actor, *,
        runs: list[str], paths: list[str],
    ) -> tuple[list[str], dict[str, str]]:
        """Take runs' files, and kept files, out of a request's repository's
        history, and bring what named the replaced commits up to date: tags,
        and replies. A kept file goes by its path, in every form it had.

        Which commit replaces which, and what is taken out, is written on
        the incident's issue before the branch is moved. A removal done over
        reads it from there: a runner can write to its repository and
        cannot write that."""
        repository = self.repository(origin.number)
        cleared: list[str] = []
        if not self.ledger.repository_exists(repository):
            return cleared, {}
        started = next((reply.removal for _, reply in mine.replies
                        if reply.event.event_kind == "removal-started" and reply.removal is not None), None)
        if started is not None:
            replaced = {pair.old: pair.new for pair in started.replaced or []}
            runs, paths = list(started.runs or runs), list(started.paths or paths)
        else:
            prefixes = [*paths, *(prefix for run in runs for prefix in (f"runs/{run}/", f"blackboard/{run}/"))]
            replaced = self.ledger.plan_rewrite(repository, prefixes) if prefixes else {}
            if replaced:
                self._say(mine, "removal-started", answers=f"removal:{mine.number}", who=who,
                          operation="remove_content",
                          removal=self._removal(mine, incident, who, replaced, runs=runs or None,
                                                paths=paths or None))
        if replaced:
            head = self.ledger.head(repository)
            if head in replaced:
                self.ledger.move_branch(repository, replaced[head])
            cleared.append("repository-history-rewritten")
        tagged = False
        for name, facts in origin.runs.items():
            pin = facts.acceptance
            if pin is None or not pin.tag or (pin.commit not in replaced and name not in runs):
                continue
            self.ledger.delete_tag(repository, pin.tag)
            if name not in runs:
                self.ledger.tag(repository, pin.tag, replaced[pin.commit])
            tagged = True
        new = set(replaced.values())
        if tagged or any(f.acceptance is not None and f.acceptance.commit in new for f in origin.runs.values()):
            cleared.append("tags-made-again")
        for comment, reply in origin.replies:
            quotes = reply.run_id in runs and reply.event.event_kind == "result-accepted" and not reply.removed
            again = reply
            if quotes:
                again = again.model_copy(update={"removed": True, "pin": None})
            elif reply.pin is not None and (reply.pin.commit in replaced
                                            or any(file.path in paths for file in reply.pin.files)):
                again = again.model_copy(update={"pin": reply.pin.model_copy(update={
                    "commit": replaced.get(reply.pin.commit, reply.pin.commit),
                    "files": [file for file in reply.pin.files if file.path not in paths]})})
            if reply.kept is not None and (reply.kept.commit in replaced
                                           or any(one.path in paths for one in reply.kept.files)):
                still = [one for one in reply.kept.files if one.path not in paths]
                # A reply that kept only what is taken out keeps nothing, and says so.
                again = again.model_copy(update={
                    "removed": True if len(still) < len(reply.kept.files) else again.removed,
                    "kept": reply.kept.model_copy(update={
                        "commit": replaced.get(reply.kept.commit, reply.kept.commit), "files": still})
                    if still else None})
            if again is reply:
                continue
            # Posted again and then deleted, not edited: an edited comment
            # keeps its earlier text, and with it the old commit's id. The
            # new one first, so that a stop between the two loses no reply;
            # done over, the new one is found and only the old one goes.
            if not any(other.event.id == again.event.id and other.removed == again.removed
                       and other.pin == again.pin and other.kept == again.kept for _, other in origin.replies):
                said = self.ledger.reply(origin.number, replies.compose(again, **self._quoted(again)))
                # The copy follows the comment: the reply now stands under
                # the new one, and the old one is about to go.
                self.trail.append(origin.number, said, again)
            if comment.id:
                self.ledger.delete_comment(comment.id)
        after = self._view(origin.number)
        if any(reply.removed or (reply.pin is not None and reply.pin.commit in new) for _, reply in after.replies):
            cleared.append("replies-posted-again")
        had_logs = False
        for run_id in runs:
            had_logs = had_logs or any(run.name == run_id for run in self.ledger.runs(repository))
            self.ledger.delete_logs(repository, run_id)
        if had_logs:
            cleared.append("workflow-logs-deleted")
        return cleared, replaced

    def _quoted(self: Blackboard, reply: model.Reply) -> dict[str, Any]:
        """What an accepted run's reply quotes from its pinned files."""
        pin = reply.pin
        if pin is None or pin.lost or reply.removed or reply.event.event_kind != "result-accepted":
            return {}
        return self._quoted_at(pin, reply.run_id or "")

    def _quoted_at(self: Blackboard, pin: model.Pin, run_id: str) -> dict[str, Any]:
        result = self.ledger.read(pin.repository, f"runs/{run_id}/result.yaml", pin.commit)
        verdict = self.ledger.read(pin.repository, f"blackboard/{run_id}/acceptance.yaml", pin.commit)
        out: dict[str, Any] = {}
        if result is not None and validate(result, kind="Result").ok:
            out["summary"] = model.Result.model_validate(yaml.safe_load(result)).summary
        if verdict is not None and validate(verdict, kind="Acceptance").ok:
            out["acceptance"] = model.Acceptance.model_validate(yaml.safe_load(verdict))
        return out
