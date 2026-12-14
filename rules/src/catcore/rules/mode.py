"""The mode of an installation, and what changes it.

There is one mode for the whole installation. Event-driven handling is
always on; in autonomous mode cat also starts work by itself. A meeting
suspends only what cat starts by itself, until a person clears its report.

The mode is kept on the ledger like everything else: on one issue the
blackboard opens, where each change of mode, each call of a meeting, each
report, and each clearance is said and answered. The newest answer there
says what the mode is. Nothing is kept anywhere else, and a person changes
the mode with a comment and no tool.

Who may ask what: a person turns autonomous mode on and off, calls a
meeting, asks for a report, and clears one, directly or through cat, which
then names the person. cat acting by itself may only report. A runner, or
another agent, may ask none of it.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from catcore.contracts import CONTRACT_VERSION, Failed, markers, model, validate

from . import replies
from .ledger import Comment
from .view import MODE_LABEL, View, mode_of

if TYPE_CHECKING:
    from .blackboard import Blackboard

#: The states in which cat starts nothing by itself though autonomous mode is on.
SUSPENDED = frozenset({"meeting", "awaiting-clearance"})


class Modes:
    """The part of the blackboard that keeps the installation's mode."""

    def mode_number(self: Blackboard, *, open_it: bool = False) -> int | None:
        """The issue that holds the mode: the first one the blackboard
        opened as that. With `open_it`, it is opened when there is none."""
        if self._mode_at is not None:
            return self._mode_at
        for number in sorted(self.ledger.labelled(MODE_LABEL)):
            if mode_of(self.ledger.issue(number), self.own) is not None:
                self._mode_at = number
                return number
        if not open_it:
            return None
        record = model.Mode(kind="Mode", contract_version=CONTRACT_VERSION, ledger=self.ledger_name,
                            opened_at=self.now())
        number = self.ledger.open_issue(replies.MODE_TITLE, replies.mode_body(record), [MODE_LABEL])
        self._mode_at = number
        self._say(self._view(number), "mode-opened", answers=f"opened:{number}", who=self._who(self.own),
                  mode="event-driven")
        self.note("mode-opened", issue=number)
        return number

    def mode(self: Blackboard) -> str:
        """The installation's mode now. Event-driven where nothing says otherwise."""
        number = self.mode_number()
        if number is None:
            return "event-driven"
        return self._view(number).mode or "event-driven"

    def _mode_input(self: Blackboard, view: View, source: Comment) -> None:
        """A comment on the mode's issue: a typed input, a command of that
        issue on a line by itself, or plain words. Plain words from a
        person, while a clearance is awaited, are the clearance: a go-ahead
        or a change of direction, in the person's own words, which stay in
        their comment."""
        answers = source.node_id
        who = self._who(source.author)
        now = view.mode or "event-driven"
        if source.edited_by_another:
            self._refuse(view, answers, who, None, "input.edited-by-another")
            return
        data = markers.find(markers.ASK, source.body)
        wanted = kind = reason = None
        if data is not None:
            failed = validate(data, kind="Ask").failed
            if failed:
                self._refuse(view, answers, who, data.get("operation") if isinstance(data.get("operation"), str)
                             and data.get("operation") in {o.value for o in model.Operation} else None, failed)
                return
            ask = model.Ask.model_validate(data)
            operation = str(_value(ask.operation))
            wanted, kind, reason = _value(ask.mode), _value(ask.report_kind), _value(ask.meeting_reason)
            if who.actor_class == "cat" and ask.asked_for is not None:
                # cat asks for a person: who that is, and where they said so.
                who = model.Actor(actor_class="cat", account=who.account, person=ask.asked_for.person,
                                  message=ask.asked_for.message)
        else:
            word = markers.mode_command(source.body)
            if word is not None:
                operation, wanted = markers.MODE_COMMANDS[word]
            elif who.actor_class == "person" and now == "awaiting-clearance":
                operation = "clear_report"
            else:
                # Words that ask for nothing here: said once what can be asked, and nothing is changed.
                self._refuse(view, answers, who, None, "mode.nothing-asked", kind="mode-unchanged")
                return

        a_person = who.actor_class == "person" or (who.actor_class == "cat" and who.person is not None)
        if operation == "record_report":
            if who.actor_class != "cat":
                self._refuse(view, answers, who, operation, "report.not-from-cat")
                return
        elif operation in ("set_mode", "interrupt", "request_report", "clear_report"):
            if not a_person:
                # cat acting by itself, a runner, or another agent: these are a person's.
                self._refuse(view, answers, who, operation, "mode.a-persons-to-ask")
                return
        else:
            self._refuse(view, answers, who, operation, "input.not-asked-this-way")
            return

        def say(event: str, mode: str, **more: object) -> None:
            self._say(view, event, answers=answers, who=who, operation=operation, mode=mode, **more)
            if mode != now:
                self.note("mode", was=now, now=mode, by=who.actor_class, operation=operation)

        if operation == "set_mode" and wanted == "autonomous" and now != "autonomous":
            # cat starts work by itself only within what RESOURCES grants: with none, there is nothing to turn on.
            granted = self.resources()
            if granted.record is None:
                self._refuse(view, answers, who, operation, [Failed(granted.check, ", ".join(granted.failed))])
                return
            say("mode-set", "autonomous", resources_version=granted.version)
        elif operation == "set_mode":
            say("mode-set" if wanted != now else "mode-unchanged", str(wanted))
        elif operation == "interrupt":
            say("meeting-called", "meeting") if now == "autonomous" else say("mode-unchanged", now)
        elif operation == "request_report":
            say("report-requested", now)
        elif operation == "clear_report":
            say("meeting-cleared", "autonomous") if now == "awaiting-clearance" else say("mode-unchanged", now)
        elif kind == "status":
            say("report-recorded", now, report_kind=kind)
        elif kind == "meeting-call":
            if now == "autonomous":
                say("meeting-called", "meeting", report_kind=kind, meeting_reason=reason)
            else:
                say("mode-unchanged", now, report_kind=kind)
        else:
            # The meeting's own report. One recorded with no call before it is the call as well.
            after = "awaiting-clearance" if now in ("meeting", "autonomous") else now
            say("report-recorded", after, report_kind=kind)

    # ------------------------------------------------------------------
    # What a cycle of autonomous mode chose, on the work it chose
    # ------------------------------------------------------------------

    def _choice(self: Blackboard, view: View, answers: str, who: model.Actor, ask: model.Ask) -> None:
        """Why a cycle gave this line of work its attention, in cat's own
        words, placed in the account of that work.

        A stretch is cat's own concept and has no record on the ledger: what
        a cycle read, wrote and spent stays with cat, and only the sentence
        that explains a choice is written here, where a reader of the work
        will look for it. Every cycle that chose this line is kept beside the
        others, unlike cat's reading of a record, where the newest replaces
        the one before: attention over time is what a meeting reviews.
        """
        operation = "record_choice"
        lead = ask.lead
        if who.actor_class != "cat":
            self._refuse(view, answers, who, operation, "choice.not-from-cat")
        elif lead is None or not lead.why.strip() or ask.cycle is None:
            self._refuse(view, answers, who, operation, "choice.says-nothing")
        elif not self._has_an_account(view):
            # The mode, an incident, work under a procedure: a text the
            # blackboard writes whole, with no account to put a reading in.
            self._refuse(view, answers, who, operation, "choice.no-account")
        else:
            self._say(view, "line-chosen", answers=answers, who=who, operation=operation,
                      cycle=ask.cycle, lead=lead)

    def _cohere_mode(self: Blackboard, view: View) -> None:
        """The mode's own issue: its label, and that it is open. A reply
        that was edited is put back before this, as on any issue."""
        if MODE_LABEL not in view.issue.labels:
            self.ledger.set_label(view.number, MODE_LABEL, True)
        if not view.issue.open:
            # Closing it asks for nothing: the mode is changed by saying so on it.
            self.ledger.reopen(view.number)
        self._rule_2(self._view(view.number))


def _value(given: object) -> object:
    return getattr(given, "value", given)
