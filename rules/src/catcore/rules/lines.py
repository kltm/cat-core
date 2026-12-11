"""Lines of work on the ledger: what a record came from, the marks on it,
and what is known not to be so.

Three things are kept here, each as the blackboard's replies and nothing
else:

- **Descent.** A Brief names the records that were read to write it. The
  blackboard checks that each is a record of this ledger, leaves out one
  that would close a circle, and states the rest in its reply. A line is a
  record with nothing before it and all that descends from it.
- **Marks.** Heat with its reason, keep, or avoid, on a record or on the
  line from it. A person sets one directly or through cat; cat may set its
  own, which never replaces a person's.
- **What is known not to be so.** A claim refuted, a line of work attempted,
  something to avoid, something looked for and not found: each a closed
  record with its evidence, which the ledger's search finds. One cat records
  by itself is provisional until a person confirms it.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from catcore.blackboard import lines
from catcore.contracts import Failed, identity_failures, markers, model, validate

from .ledger import NoSuchIssue
from .view import View, by_a_person, by_cat_alone

if TYPE_CHECKING:
    from .blackboard import Blackboard

#: The labels of a record of what is known not to be so.
KNOWN_LABEL, PROVISIONAL, WITHDRAWN = "kind:state", "provisional", "withdrawn"
#: The label of a record that joins what several records found.
SYNTHESIS_LABEL = "kind:synthesis"


class Lines:
    """The part of the blackboard that keeps descent, marks, and what is known not to be so."""

    def _view_or_none(self: Blackboard, number: int) -> View | None:
        try:
            return self._view(number)
        except NoSuchIssue:
            return None

    def _descent(self: Blackboard, view: View, named: list[model.IssueRef] | list[int]) -> tuple[list[int], str]:
        """The records a record names as what it came from, checked: each a
        record of this ledger, and none this record itself. One that
        already descends from this record is left out, so that the links
        never close a circle. With them, the check that failed, or none."""
        numbers: list[int] = []
        for one in named:
            if isinstance(one, int):
                numbers.append(one)
            elif one.repository != self.ledger_name:
                return [], "descent.not-a-record-here"
            else:
                numbers.append(one.number)
        if view.number in numbers:
            return [], "descent.names-itself"
        kept: list[int] = []
        for number in sorted(set(numbers)):
            parent = self._view_or_none(number)
            if parent is None or not lines.is_record(parent):
                return [], "descent.not-a-record-here"
            if view.number not in lines.ancestry(number, self._view_or_none):
                kept.append(number)
        return kept, ""

    def _cats_own_line(self: Blackboard, number: int) -> bool:
        """Whether a record is on a line cat started by itself that no person has taken up."""
        return lines.cats_own(number, lines.ancestry(number, self._view_or_none))

    # ------------------------------------------------------------------
    # Marks
    # ------------------------------------------------------------------

    def _mark(self: Blackboard, view: View, answers: str, who: model.Actor, ask: model.Ask) -> None:
        operation = "set_mark"
        if not (by_a_person(who) or by_cat_alone(who)):
            # A runner, or another agent: a mark is a person's, or cat's own.
            self._refuse(view, answers, who, operation, "mark.not-yours-to-set")
            return
        kind = str(_value(ask.mark))
        name = "heat" if kind == "heat" else "decision"
        if kind == "clear":
            mine = [one for one in view.marks.values() if by_a_person(who) or not one.a_persons]
            if not mine:
                self._refuse(view, answers, who, operation,
                             "mark.a-persons-stands" if view.marks else "mark.nothing-to-take-off")
                return
        elif by_cat_alone(who) and name in view.marks and view.marks[name].a_persons:
            self._refuse(view, answers, who, operation, "mark.a-persons-stands")
            return
        note = model.MarkNote(mark=kind, heat=ask.heat, whole_line=ask.whole_line is not False if kind != "clear" else None)
        self._say(view, "mark-set", answers=answers, who=who, operation=operation, mark=note)

    # ------------------------------------------------------------------
    # What is known not to be so
    # ------------------------------------------------------------------

    def _record_known(self: Blackboard, view: View, who: model.Actor, data: dict[str, Any], aside: set[str]) -> None:
        """An issue that carries a record of what is known not to be so:
        checked, labelled, closed, and said to be recorded. The reply comes
        last, so that a stop before it has the whole of it done over."""
        operation, answers = "record_state", view.issue.node_id
        issue = view.issue
        failed = identity_failures({"title": issue.title, "body": markers.without(issue.body)})
        failed += validate(data, kind="Ask").failed
        carried = data.get("known")
        if not failed and carried is None:
            failed = [Failed("state.record-missing", "known")]
        if not failed:
            failed = list(validate(carried, kind="Known").failed)
        failed = self._allowed(failed, aside)
        asked_for = data.get("asked_for") or {}
        if who.actor_class == "cat" and isinstance(asked_for, dict) and asked_for.get("person"):
            who = model.Actor(actor_class="cat", account=who.account, person=asked_for["person"],
                              message=asked_for.get("message"))
        if not failed and not (by_a_person(who) or by_cat_alone(who)):
            failed = [Failed("state.not-yours-to-record")]
        if failed:
            self._refuse(view, answers, who, operation, sorted(set(failed), key=lambda one: (one.check, one.where)))
            return
        known = model.Known.model_validate(carried)
        about, past = self._descent(view, list(known.about or []))
        if past:
            self._refuse(view, answers, who, operation, [Failed(past, "about")])
            return
        kind = str(_value(known.known))
        provisional = by_cat_alone(who)
        self.ledger.set_label(view.number, KNOWN_LABEL, True)
        self.ledger.set_label(view.number, f"known:{kind}", True)
        if provisional:
            self.ledger.set_label(view.number, PROVISIONAL, True)
        if issue.open:
            self.ledger.close(view.number)
        self._say(self._view(view.number), "state-recorded", answers=answers, who=who, operation=operation,
                  known=kind, provisional=True if provisional else None, descends_from=about)

    def _record_synthesis(self: Blackboard, view: View, who: model.Actor, data: dict[str, Any], aside: set[str]) -> None:
        """An issue that carries a record joining what several records
        found: checked, labelled, closed, and said to be recorded."""
        operation, answers = "record_synthesis", view.issue.node_id
        issue = view.issue
        failed = identity_failures({"title": issue.title, "body": markers.without(issue.body)})
        failed += validate(data, kind="Ask").failed
        if not failed:
            failed = list(validate(data.get("synthesis"), kind="Synthesis").failed)
        failed = self._allowed(failed, aside)
        asked_for = data.get("asked_for") or {}
        if who.actor_class == "cat" and isinstance(asked_for, dict) and asked_for.get("person"):
            who = model.Actor(actor_class="cat", account=who.account, person=asked_for["person"],
                              message=asked_for.get("message"))
        if not failed and who.actor_class != "cat":
            failed = [Failed("synthesis.not-from-cat")]
        if failed:
            self._refuse(view, answers, who, operation, sorted(set(failed), key=lambda one: (one.check, one.where)))
            return
        joined, past = self._descent(view, list(model.Synthesis.model_validate(data["synthesis"]).joins))
        if past:
            self._refuse(view, answers, who, operation, [Failed(past, "joins")])
            return
        self.ledger.set_label(view.number, SYNTHESIS_LABEL, True)
        if issue.open:
            self.ledger.close(view.number)
        self._say(self._view(view.number), "synthesis-recorded", answers=answers, who=who, operation=operation,
                  descends_from=joined)

    def _stand(self: Blackboard, view: View, answers: str, who: model.Actor, ask: model.Ask) -> None:
        """A word on a record of what is known not to be so: a person
        confirms one cat recorded by itself; a person withdraws any, and
        cat withdraws only its own that no person has confirmed."""
        operation = "record_state"
        standing = str(_value(ask.standing))
        if not (by_a_person(who) or by_cat_alone(who)):
            self._refuse(view, answers, who, operation, "state.not-yours-to-record")
        elif view.withdrawn:
            self._refuse(view, answers, who, operation, "state.withdrawn")
        elif standing == "confirmed" and not by_a_person(who):
            self._refuse(view, answers, who, operation, "state.a-persons-to-confirm")
        elif standing == "confirmed" and not view.provisional:
            self._refuse(view, answers, who, operation, "state.not-provisional")
        elif standing == "confirmed":
            self.ledger.set_label(view.number, PROVISIONAL, False)
            self._say(view, "state-confirmed", answers=answers, who=who, operation=operation, standing=standing)
        elif by_cat_alone(who) and not (view.provisional and by_cat_alone(view.filed_by)):
            self._refuse(view, answers, who, operation, "state.a-persons-stands")
        else:
            self.ledger.set_label(view.number, WITHDRAWN, True)
            self.ledger.set_label(view.number, PROVISIONAL, False)
            self._say(view, "state-withdrawn", answers=answers, who=who, operation=operation, standing=standing)

    def _known_input(self: Blackboard, view: View, answers: str, who: model.Actor, data: dict[str, Any] | None,
                     aside: set[str]) -> None:
        """A comment on a record of what is known not to be so: a word on
        its standing, or a mark. Anything else asks for nothing here."""
        if data is None:
            return
        failed = self._allowed(validate(data, kind="Ask").failed, aside)
        named = data.get("operation")
        if failed:
            self._refuse(view, answers, who, named if named in ("record_state", "set_mark") else None, failed)
            return
        ask = model.Ask.model_validate(data)
        if who.actor_class == "cat" and ask.asked_for is not None:
            who = model.Actor(actor_class="cat", account=who.account, person=ask.asked_for.person,
                              message=ask.asked_for.message)
        if ask.operation == "record_state" and ask.standing is not None:
            self._stand(view, answers, who, ask)
        elif ask.operation == "set_mark":
            self._mark(view, answers, who, ask)
        else:
            self._refuse(view, answers, who, None, "input.not-asked-this-way")

    def _cohere_synthesis(self: Blackboard, view: View) -> None:
        """A record that joins others: its label, and closed."""
        if SYNTHESIS_LABEL not in view.issue.labels:
            self.ledger.set_label(view.number, SYNTHESIS_LABEL, True)
        if view.issue.open:
            self.ledger.close(view.number)
        self._rule_2(self._view(view.number))

    def _cohere_known(self: Blackboard, view: View) -> None:
        """A record of what is known not to be so: its labels as its replies
        say, and closed. A reply that was edited is put back as on any issue."""
        want = {KNOWN_LABEL: True, f"known:{view.known}": True, PROVISIONAL: view.provisional and not view.withdrawn,
                WITHDRAWN: view.withdrawn}
        for label, there in want.items():
            if (label in view.issue.labels) != there:
                self.ledger.set_label(view.number, label, there)
        for label in view.issue.labels:
            if label.startswith("known:") and label not in want:
                self.ledger.set_label(view.number, label, False)
        if view.issue.open:
            self.ledger.close(view.number)
        self._rule_2(self._view(view.number))


def _value(given: object) -> object:
    return getattr(given, "value", given)
