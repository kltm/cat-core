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

from .view import View, after_of, by_a_person, by_cat_alone, part_of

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

    def _after_failures(self: Blackboard, whole: dict[str, Any], after: list[Any]) -> list[Failed]:
        """Why a part cannot come after the parts it names: each is a
        part of the same request, already filed. So no part comes after
        itself, however long the way round."""
        failed = []
        for index, number in enumerate(after):
            try:
                earlier = self._view(number)
            except Exception:  # noqa: BLE001 -- an issue that is not there
                earlier = None
            named = part_of(earlier.issue) if earlier is not None and earlier.state is not None else None
            if named is None or (named.repository, named.number) != (whole.get("repository"), whole.get("number")):
                failed.append(Failed("request.after-not-a-part", f"request.after[{index}]"))
        return failed

    def _unmet(self: Blackboard, view: View) -> list[int]:
        """The parts this one comes after that are not done."""
        return [number for number in after_of(view.issue) if self._view(number).state != "done"]

    def _their_go_ahead(self: Blackboard, view: View) -> bool:
        """Whether a person's go-ahead already stands over this piece of
        work, so that cat may start it, or start it again, for them.

        A request and its parts are one piece of work, and a person who
        gave the go-ahead anywhere in it asked for the work itself, not
        for that one run: approving a plan once is the whole point of
        filing it in parts. Their word therefore reaches the whole from a
        part, and each part from the whole.

        What it does not reach is a request nobody ever told cat to carry
        out. A request a person filed and left alone has no go-ahead of
        theirs anywhere on it, and cat still may not give one.
        """
        named = part_of(view.issue)
        numbers = [view.number]
        if named is not None and named.repository == self.ledger_name:
            numbers.append(named.number)
            try:
                numbers += list(self._view(named.number).parts)
            except Exception:  # noqa: BLE001, S110 -- a whole that cannot be read now says nothing either way
                pass
        else:
            numbers += list(view.parts)
        for number in dict.fromkeys(numbers):
            try:
                one = view if number == view.number else self._view(number)
            except Exception:  # noqa: BLE001, S112 -- a part that cannot be read now says nothing either way
                continue
            if _a_person_gave_it(one):
                return True
        return False

    def _launch_held(self: Blackboard, number: int) -> None:
        """Enact a go-ahead that was held, once every part this one comes
        after is done and the installation has room for another run: give
        it what each returned, and launch it in the name of the person who
        gave the go-ahead. Safe to repeat."""
        view = self._view(number)
        if view.held is None or view.held_by is None or self._unmet(view):
            return
        brief = self._brief_of(view)
        if states.cell(view.state or "filed", "go").effect != "move" or brief is None:
            return
        others = [n for n in self.ledger.in_progress() if n != number and n not in self._room_freed]
        if len(others) >= self.settings.limits.runs_at_once:
            # As many runs as the settings allow: it is tried again at the next pass.
            self._waiting = True
            self.note("held-launch-waits", request={"repository": self.ledger_name, "number": number})
            return
        held, who = view.held, view.held_by
        granted_at = None
        if by_cat_alone(who):
            # A go-ahead cat gave by itself is enacted as one is given: within RESOURCES as it
            # stands now. Until then it waits. Whether cat is working by itself is cat's own
            # state, which the blackboard does not read: cat asks for nothing while it is not.
            past, granted_at = self._not_granted(view, brief)
            if past is not None:
                self.note("held-launch-waits", request={"repository": self.ledger_name, "number": number},
                          check=past.check)
                return
        given = self._give_results(view, held)
        if given is None or self._kept_contents(given) is None or f"held:{held}" in given.answered:
            return
        self._launch(given, brief, f"held:{held}", who, "approve_launch", automatic=False, granted_at=granted_at)

    def _give_results(self: Blackboard, view: View, go: str) -> View | None:
        """Give a part what each part it comes after returned, before it
        is launched on the go-ahead `go`. The part as it then stands, or
        None when a result could not be kept: nothing is launched then."""
        given = f"given:{go}"
        before = [*after_of(view.issue), *self._attacked(view)]
        if given in view.answered or not before:
            return view
        have = {one.name: one.sha256 for one in (view.kept.files if view.kept is not None else [])}
        files = [one for one in self._results_of(list(dict.fromkeys(before))) if have.get(one.name) != one.sha256]
        if not files:
            return view
        kept = self._keep(view, view.issue, self._who(self.own), "approve_launch", files, set(), answers=given)
        if kept is None:
            return None
        self._say(view, "files-kept", answers=given, who=self._who(self.own), kept=kept)
        return self._view(view.number)

    def _attacked(self: Blackboard, view: View) -> list[int]:
        """For a request whose class tries to break other results: the
        requests its Brief descends from, whose accepted results it is given."""
        brief = self._brief_of(view)
        definition = self.classes.get(brief.runner_class) if brief is not None else None
        if brief is None or definition is None or not definition.attacks:
            return []
        return sorted({ref.number for ref in brief.descends_from or [] if ref.repository == self.ledger_name})

    def _results_of(self: Blackboard, numbers: list[int]) -> list[model.GivenFile]:
        """The accepted result of each part named, as a file to give,
        named where the blackboard vouched for it."""
        files = []
        for number in numbers:
            earlier = self._view(number)
            facts = earlier.runs.get(earlier.run_id or "")
            pin = facts.acceptance if facts is not None and not facts.removed else None
            result = next((one for one in (pin.files if pin is not None else [])
                           if one.path.endswith("/result.yaml")), None)
            if pin is None or pin.lost or result is None:
                continue
            origin = f"https://github.com/{self.ledger_name}/issues/{number}"
            files.append(model.GivenFile(
                name=f"result-of-{number}.yaml", repository=pin.repository, commit=pin.commit, path=result.path,
                sha256=result.sha256, origin=origin, origin_version=earlier.run_id))
            # A result that is a document (an outside service's report) is given as the document too:
            # the part that follows is to work on what was returned, not on the record of it.
            document = next((one for one in pin.files if one is not result and "/runs/" in f"/{one.path}"
                             and not one.path.endswith(("/result.yaml", "/manifest.yaml"))), None)
            if document is not None:
                suffix = document.path.rsplit(".", 1)[-1] if "." in document.path.rsplit("/", 1)[-1] else "txt"
                files.append(model.GivenFile(
                    name=f"document-of-{number}.{suffix}", repository=pin.repository, commit=pin.commit,
                    path=document.path, sha256=document.sha256, origin=origin, origin_version=earlier.run_id))
        return files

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
        if view.state == "done":
            # A part that came after this one may now be all it waited for.
            for other in sorted(set(whole.parts) - {number}):
                self._launch_held(other)

    def _part_note(self: Blackboard, view: View) -> model.PartNote:
        return model.PartNote(number=view.number, state=view.state or "filed", run_id=view.run_id)


def _a_person_gave_it(view: View) -> bool:
    """A go-ahead a person gave on this record, directly or through cat,
    whether it started a run or is held until it can. The blackboard's own
    reply of the same kind names no operation and is the launch written
    down, not anyone's word."""
    return any(reply.enacted and reply.operation is not None and by_a_person(reply.event.asked_by)
               for _, reply in view.replies
               if reply.event.event_kind in ("launch-recorded", "launch-held"))
