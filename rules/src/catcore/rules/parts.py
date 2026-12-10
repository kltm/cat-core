"""A request in several parts: each part a request of its own.

A piece of work that takes several runs is one request (a brief's, say),
and each run's work is a request of its own that names it (`part_of`). A
part goes through the state table like any request: it has its own Brief,
its own go-ahead, its own repository and result, and is stopped, run again,
and assessed where it is. The whole's issue is told when a part is filed
and when one ends, in a reply that lists every part and where each stands,
so that the whole says where it stands without anyone adding it up.

The whole is an ordinary request too. It may have a run of its own (one
that draws the parts together, given their results as files), or none.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from catcore.contracts import Failed, model, states

from .view import View, part_of

if TYPE_CHECKING:
    from .blackboard import Blackboard


class Parts:
    def _part_failures(self: Blackboard, view: View, named: dict[str, Any]) -> list[Failed]:
        """Why a request cannot be filed as a part of the one it names."""
        where = "request.part_of"
        number = named.get("number")
        if named.get("repository") != self.ledger_name or not isinstance(number, int):
            return [Failed("request.part-of-another-ledger", where)]
        try:
            whole = self._view(number)
        except Exception:  # noqa: BLE001 -- an issue that is not there, however the store says so
            return [Failed("request.part-of-nothing", where)]
        if whole.state is None:
            # Only a filed request has a state: an answer record, an incident,
            # and this request itself, which is not filed yet, have none.
            return [Failed("request.part-of-nothing", where)]
        if part_of(whole.issue) is not None:
            return [Failed("request.part-of-a-part", where)]
        return []

    def _tell_wholes(self: Blackboard) -> None:
        """Tell each whole of what became of its parts in this handling."""
        while self._parts_changed:
            number = self._parts_changed.pop()
            try:
                self._tell_whole(number)
            except Exception as err:  # noqa: BLE001 -- a whole that is not told now is told by the next sweep
                self.note("whole-not-told", issue=number, error=type(err).__name__)

    def _tell_whole(self: Blackboard, number: int) -> None:
        """Say on a whole's issue that this part was filed, and, once it has
        ended, how. Each is said once: a part run again and ended again is
        another ending. A part started again by the blackboard itself has
        not ended."""
        view = self._view(number)
        named = part_of(view.issue)
        if named is None or view.state is None or named.repository != self.ledger_name:
            return
        whole = self._view(named.number)
        if whole.state is None or whole.answer:
            return
        said = [("part-filed", f"part:{number}:filed")]
        if view.state in states.FINAL:
            said.append(("part-ended", f"part:{number}:{view.run_id or 'none'}:{view.state}"))
        for kind, answers in said:
            if answers in whole.answered:
                continue
            others = sorted(set(whole.parts) - {number})
            notes = [self._part_note(self._view(other)) for other in others] + [self._part_note(view)]
            self._say(whole, kind, answers=answers, who=self._who(self.own), part=number,
                      parts=sorted(notes, key=lambda note: note.number))
            whole = self._view(named.number)

    def _part_note(self: Blackboard, view: View) -> model.PartNote:
        return model.PartNote(number=view.number, state=view.state or "filed", run_id=view.run_id)
