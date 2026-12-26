"""Inputs in plain words, and the hazard directive at the checkpoint.

A comment with no typed input and no command is read by a model as what it
asks for (`reading.py`). What is read is enacted through the same path a
typed input takes, and the reply says it was read from plain words. An
input that asked for nothing gets no reply: the blackboard marks the comment
as read, so that it is read once.

When the model cannot be asked, nothing is decided. The input waits, and
the timer comes back to it.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from catcore.contracts import CONTRACT_VERSION, Failed, markers, model
from catcore.model import ModelError

from . import reading as reading_module
from .ledger import Comment, Issue
from .view import View, incident_of

if TYPE_CHECKING:
    from .blackboard import Blackboard

#: A comment the model could not read this many times is asked about.
READ_ATTEMPTS = 3
#: How many comments before the one being read the model is shown.
EARLIER = 4


class Plain:
    """The part of the blackboard that reads plain words."""

    def _readable(self: Blackboard, view: View, source: Comment | Issue) -> bool:
        """Whether a plain comment is one the blackboard reads: a person's,
        or another agent's, on a request or on an open incident."""
        if self.reads is None or not isinstance(source, Comment) or source.acknowledged:
            return False
        if source.node_id in view.answered or source.edited_by_another or view.answer:
            return False
        if self._who(source.author).actor_class not in ("person", "other-agent"):
            return False
        incident = incident_of(view.issue, self.own)
        if incident is not None:
            return self._incident_status(view, incident) == "open"
        return view.state is not None

    def _shown(self: Blackboard, view: View, source: Comment) -> tuple[dict[str, Any], dict[str, str]]:
        """What the model is shown of a comment and its issue, and the short
        ids it is given for the comments before it."""
        incident = incident_of(view.issue, self.own)
        before = [c for c in view.issue.comments if c.created_at <= source.created_at and c.node_id != source.node_id]
        ids: dict[str, str] = {}
        earlier = []
        for index, comment in enumerate(before[-EARLIER:], start=1):
            ids[f"c{index}"] = comment.node_id
            own = comment.author == self.own
            earlier.append({
                "id": f"c{index}",
                "by": "the ledger's keeper" if own else "a person",
                "said": (markers.without(comment.body) if own else markers.own_words(comment.body))[:600],
            })
        shown: dict[str, Any] = {
            "where": "an incident" if incident is not None else "a request",
            "earlier_comments": earlier,
            "comment": markers.own_words(markers.without(source.body))[:4000],
            "quoted_in_the_comment": markers.quoted(source.body)[:2000],
            "rule_about_hazardous_content": self.directive.for_blackboard if self.directive is not None else None,
        }
        if incident is None:
            shown["request"] = {
                "state": view.state,
                "has_a_brief": view.brief_source is not None,
                "current_run": view.run_id,
                "runs": [{"run": name, "ended": facts.outcome or "in progress"} for name, facts in view.runs.items()],
            }
        else:
            shown["incident"] = {"about": incident.item.item_kind, "why": incident.reason}
        return shown, ids

    def _plain(self: Blackboard, view: View, source: Comment | Issue) -> None:
        """A comment in plain words: read it, and enact what it asks."""
        if not isinstance(source, Comment) or not self._readable(view, source) or self.reads is None:
            return
        who = self._who(source.author)
        shown, ids = self._shown(view, source)
        try:
            reading, wants_removal = reading_module.unwrap(self.reads(shown, source=source.node_id, comments=ids))
        except ModelError as err:
            tried = self._read_failures[source.node_id] = self._read_failures.get(source.node_id, 0) + 1
            self.note("reading-failed", request={"repository": self.ledger_name, "number": view.number},
                      cause=err.cause, attempt=tried, model_said=err.detail or None)
            if tried < READ_ATTEMPTS:
                self._waiting = True  # the timer comes back to it
                return
            reading, wants_removal = model.Interpretation(
                kind="Interpretation", contract_version=CONTRACT_VERSION, source=source.node_id, sure=False,
                missing=["what-is-asked"], model="none", prompt_version=reading_module.PROMPT_VERSION), False
        self.note("read", request={"repository": self.ledger_name, "number": view.number},
                  read_as=[read.operation for read in reading.read_as or []], sure=reading.sure,
                  hazard=bool(reading.hazard))

        if reading.hazard and self.directive is not None:
            item = model.ItemRef(item_kind="comment", node_id=source.node_id)
            self._contain(view, item, [f"directive.{self.directive.name}"], "hazard-check", self._who(self.own))
            return
        asks = [self._as_typed(read, source) for read in reading.read_as or []]
        if not reading.sure:
            if reading.could_be_a_stop and incident_of(view.issue, self.own) is None:
                # A stop is never held up by a doubt about what was meant.
                asks = [self._as_typed(model.ReadOperation(operation="cancel_run"), source)]
            else:
                self._question(view, source, who, reading)
                return
        self._reading = reading
        try:
            if wants_removal:
                self._refuse(view, source.node_id, who, "remove_content", "incident.confirm-with-the-command")
            elif not asks:
                self.ledger.acknowledge(source.node_id)
            for typed in asks:
                self._asked(self._view(view.number), source, who, typed, None, set())
        finally:
            self._reading = None

    def _as_typed(self: Blackboard, read: model.ReadOperation, source: Comment) -> dict[str, Any]:
        """The typed input a script would have written for one operation of
        a reading. A reason is the writer's own words."""
        typed: dict[str, Any] = {"kind": "Ask", "contract_version": CONTRACT_VERSION, "operation": read.operation}
        for name in ("run_id", "value", "outcome", "item"):
            if getattr(read, name) is not None:
                typed[name] = getattr(read, name)
        if read.operation in ("record_assessment", "correct_outcome"):
            typed["reason"] = markers.own_words(markers.without(source.body)).strip()[:2000]
        return typed

    def _question(self: Blackboard, view: View, source: Comment, who: model.Actor,
                  reading: model.Interpretation) -> None:
        """Ask what was meant, once, in fixed wording, and enact nothing."""
        self._reading = reading
        try:
            missing = [Failed("reading.not-sure", part) for part in reading.missing or ["what-is-asked"]]
            self._refuse(view, source.node_id, who, None, missing, "question-asked")
        finally:
            self._reading = None

    def _directive_holds(self: Blackboard, view: View, texts: Mapping[str, str]) -> bool | None:
        """Whether a text holds what the installation's hazard directive
        names. None when the model could not be asked: nothing is decided."""
        if self.directive is None or self.directive_holds is None:
            return False
        try:
            found = self.directive_holds(self.directive.for_blackboard, texts)
            if found:
                # Said in the log and nowhere on the ledger: which texts were
                # read, and the reader's sentence of why, which quotes nothing.
                self.note("directive-held", request={"repository": self.ledger_name, "number": view.number},
                          directive=self.directive.name, texts=sorted(texts),
                          why=str(getattr(found, "why", "") or "") or None)
            return bool(found)
        except ModelError as err:
            self._waiting = True
            self.note("directive-not-read", request={"repository": self.ledger_name, "number": view.number},
                      cause=err.cause, model_said=err.detail or None)
            return None
