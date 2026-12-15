"""The blackboard's own copy of the replies it has written: the trail.

Today a request's state is read back from the comments on its issue, and a
reply with no comment loses the state it carries (`blackboard.view`). That
is what keeps progress on the ledger: a launch, a handoff, a run started are
each a comment because nothing else remembers them.

So the blackboard keeps its own copy. Every reply it writes is appended
here, under the record it belongs to, in the order it was written. From that
list alone the same `View` can be built, without reading a single comment,
which is what lets progress leave the comments (step 5 of the plan
`the-ledger-as-an-encyclopedia`).

**It is what a record is read from** (part 2 of section 10 of that plan).
The comments are what it is rebuilt from when it holds a record short,
because they still hold every reply that answers somebody or that the
account states. So a copy that has gone bad, or that an older release
wrote, or that a record is missing from, costs a rebuild and never a wrong
answer for any of those.

**Progress is here and nowhere else** (part 3, step 5). A reply that is the
machinery advancing — a launch handed to its runtime, a run's report that
it started, a part of some other request ending — is written to this copy
and gets no comment. `PROGRESS` names the kinds, and `unsaid` the test,
which is why neither lives in `blackboard.py`: what the store alone holds
is the store's to say. The ledger therefore no longer holds every reply,
and the comments are no longer a whole record to fall back on. What is
lost with the copy is re-derivable, which is what made progress the thing
that could leave: a launch's pin from the commit that wrote the envelope,
a run's outcome from the verdict in its repository, a run that started
from the status branch (rules 2 and 3 of `repair.py` already do each of
these), and the state from the label on the issue.

**One writer.** Two blackboards against one ledger was nearly safe while the
ledger was the truth, because each re-read what the other wrote. A store in
a file is not re-read, so the host runs one service per installation and
`claim` says so plainly rather than leaving it to chance.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from typing import Any

from catcore.blackboard.ledger import Comment
from catcore.blackboard.view import as_comment
from catcore.contracts import model, validate

#: One record's replies, each with the comment it was written as: the shape
#: a `View` holds them in, so that what the store gives and what the
#: comments give are the same thing.
Held = list[tuple[Comment, model.Reply]]


class NotKept(RuntimeError):
    """The copy of a record's replies can be neither read nor written.

    Since step 5 the comments are not a whole record, so reading them
    instead would say a launched run was never launched and enact its
    go-ahead a second time. Nothing is enacted on such a record until the
    copy can be kept; the handling ends here and the journal says why."""

    def __init__(self, number: int, why: str) -> None:
        super().__init__(f"the copy of record {number} cannot be kept ({why})")
        self.number, self.why = number, why

#: The replies that are the machinery advancing, and so are written to the
#: store alone: step 5 of the plan `the-ledger-as-an-encyclopedia`. Each is
#: a kind the account renders as nothing, because there is no act of
#: anyone's in it; `test_the_account` holds that property, so a kind added
#: here that the account does state fails the suite rather than going
#: quietly out of the ledger.
#:
#: Measured, on C-BRAIN's ledger of 2026-12-13: 129 of the blackboard's 301
#: comments were a launch's handoff or a run's report that it started,
#: which is what the plan counted on #54 as "three that answer nobody".
#:
#: `part-ended` was in this set and was taken out. It is bookkeeping on the
#: whole, and the whole's account does state where each part stands — but a
#: caller reading the whole through the API reads the comments, and the
#: state of a part is not a thing it can get from a label of its own: the
#: label is on the part's issue, not the whole's. Four comments of 301 is
#: not worth a caller losing that.
PROGRESS = frozenset({"launch-recorded", "run-started"})


def unsaid(reply: model.Reply, *, answered_someone: bool) -> bool:
    """Whether this reply is written to the store alone, with no comment.

    Three things must hold, and each is mechanical, which is what keeps the
    judgement over form and out of content:

    - **Its kind is the machinery advancing.** `PROGRESS`, above.
    - **Nobody is waiting for it.** A reply that answers an input somebody
      wrote is how they learn their input landed — cat waits for exactly
      this, by its own input's id, and cannot read this store. So a
      `launch-recorded` that answers a person's go-ahead keeps its comment;
      the handoff that follows it answers `launch:<run>` and does not.
    - **It is not a launch written down.** The blackboard starting work
      again by itself answers nobody and still begins a run nobody asked
      for; the account states it, so the ledger says it too. The handoff is
      the one that carries the launch's pin.
    """
    kind = reply.event.event_kind
    if kind not in PROGRESS or answered_someone:
        return False
    return kind != "launch-recorded" or reply.pin is not None


def _name(number: int) -> str:
    """The file holding one record's replies, by the record's number."""
    return f"{number:06d}.json"


def _facts_name(number: int) -> str:
    """The file holding one record's small facts, beside its replies."""
    return f"{number:06d}.facts.json"


class Trail:
    """The replies, by record, kept in a directory. Without a path it is
    kept in memory only, which is what a test and a one-off command want."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        #: Why a file could not be read or written, for the journal.
        self.error = ""
        #: The copy held when there is no directory to keep one in.
        self._memory: dict[int, Held] = {}
        #: The facts held when there is no directory, likewise.
        self._facts: dict[int, dict[str, Any]] = {}

    # ------------------------------------------------------------------
    # Reading
    # ------------------------------------------------------------------

    def replies(self, number: int) -> Held:
        """One record's replies, in the order they were written, each with
        the comment it was written as. Empty when the record is not held,
        which is not distinguished from a record with no replies: either way
        the ledger is read and the copy is filled in from it."""
        if self.path is None:
            return list(self._memory.get(number, ()))
        file = self.path / _name(number)
        if not file.is_file():
            return []
        try:
            data = json.loads(file.read_text())
        except (OSError, ValueError) as err:
            self.error = type(err).__name__
            return []
        if not isinstance(data, list):
            return []
        return self._of(data)

    def _of(self, data: list[object]) -> Held:
        """The replies a file holds. One that does not validate is left out
        rather than raised on: the trail is a copy, and a copy that has gone
        bad must not stop the service that can read the ledger instead.

        A file an earlier release wrote held bare replies, with no comment
        beside them. It is read as nothing held, so the record is filled in
        from the comments the next time the blackboard looks at it, which is
        the same rebuild an installation older than the copy gets. It is not
        an error: nothing was lost and nothing needs a migration."""
        out: Held = []
        for one in data:
            if not isinstance(one, dict) or "reply" not in one:
                return []
            reply = one.get("reply")
            if not isinstance(reply, dict) or not validate(reply, kind="Reply").ok:
                self.error = "Reply"
                continue
            said = one.get("comment") if isinstance(one.get("comment"), dict) else {}
            node_id = said.get("node_id") or ""
            comment_id = said.get("id") or 0
            if not isinstance(node_id, str) or not isinstance(comment_id, int):
                self.error = "Comment"
                continue
            kept = model.Reply.model_validate(reply)
            out.append((as_comment(kept, node_id, comment_id), kept))
        return out

    def numbers(self) -> list[int]:
        """Every record held, in order. For the pass that compares the trail
        against the ledger."""
        if self.path is None:
            return sorted(self._memory)
        if not self.path.is_dir():
            return []
        try:
            found = [one.name for one in self.path.iterdir() if one.suffix == ".json"]
        except OSError as err:
            self.error = type(err).__name__
            return []
        return sorted(int(name[:-5]) for name in found if name[:-5].isdigit())

    # ------------------------------------------------------------------
    # Writing
    # ------------------------------------------------------------------

    def append(self, number: int, said: Comment, reply: model.Reply) -> None:
        """Add one reply to a record's trail, with the comment it was
        written as, in the place its number gives it. A reply whose number
        is already held replaces the one there: a reply written again after
        a removal or a repair stands where the first one stood, under the
        comment it now is, exactly as the ledger reads it."""
        kept = [one for one in self.replies(number) if one[1].event.seq != reply.event.seq]
        kept.append((said, reply))
        kept.sort(key=lambda one: one[1].event.seq)
        self.write(number, kept)

    def write(self, number: int, held: Held) -> None:
        if self.path is None:
            self._memory[number] = list(held)
            return
        try:
            self.path.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile("w", dir=self.path, delete=False) as handle:
                json.dump([{"comment": {"node_id": said.node_id, "id": said.id},
                            "reply": one.model_dump(mode="json", exclude_none=True)}
                           for said, one in held], handle)
                beside = Path(handle.name)
            os.replace(beside, self.path / _name(number))
            self.error = ""
        except OSError as err:
            # The record is read from the ledger until a later write lands.
            self.error = type(err).__name__

    # ------------------------------------------------------------------
    # Small facts, beside the replies
    # ------------------------------------------------------------------
    #
    # A fact here is something the blackboard was told once and must hold to
    # afterwards, where the place it was told of can be rewritten by whoever
    # was telling. The first is a run's tests commit: the harness reports it
    # before the building begins, and the agent that builds is given the
    # machine and can reach the run's token, so the repository's own answer
    # to "which commit was first" is the agent's to change and this is not.
    #
    # It is kept beside the replies and not among them because it is not a
    # reply: nothing renders it, nobody is answered by it, and a record read
    # from the comments alone is not missing it.

    def facts(self, number: int) -> dict[str, Any]:
        """The facts held for one record. Empty when none are, which is not
        distinguished from a record that has none."""
        if self.path is None:
            return dict(self._facts.get(number, {}))
        file = self.path / _facts_name(number)
        if not file.is_file():
            return {}
        try:
            data = json.loads(file.read_text())
        except (OSError, ValueError) as err:
            self.error = type(err).__name__
            return {}
        return data if isinstance(data, dict) else {}

    def remember(self, number: int, name: str, value: Any) -> Any:
        """Hold a fact under a record, and give back what is held.

        **The first writing wins.** A fact already held is returned
        unchanged and the new value is dropped, because the point of holding
        it is that a later telling cannot move it. A caller that wants to
        know whether its value was taken compares what comes back."""
        held = self.facts(number)
        if name in held:
            return held[name]
        held[name] = value
        if self.path is None:
            self._facts[number] = held
            return value
        try:
            self.path.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile("w", dir=self.path, delete=False) as handle:
                json.dump(held, handle)
                beside = Path(handle.name)
            os.replace(beside, self.path / _facts_name(number))
        except OSError as err:
            # Nothing is held, so the caller is told the value it offered:
            # a fact that cannot be kept must not stop the handling, and the
            # check that rests on it falls back to what it checked before.
            self.error = type(err).__name__
        return value

    # ------------------------------------------------------------------
    # One writer
    # ------------------------------------------------------------------

    def claim(self) -> str:
        """Take the directory for this process, or say who holds it. The
        file is advisory and says which process wrote it; it is not a lock
        the system enforces, because the rule it states is enforced by the
        host running one service. It exists so that two against one ledger
        is found in the journal rather than in the records."""
        if self.path is None:
            return ""
        held = self.path / "writer"
        mine = f"{os.getpid()}"
        try:
            self.path.mkdir(parents=True, exist_ok=True)
            if held.is_file():
                there = held.read_text().strip()
                if there and there != mine and _alive(there):
                    return there
            held.write_text(mine)
        except OSError as err:
            self.error = type(err).__name__
        return ""


#: What a `View` holds that is not compared field by field: the issue
#: itself, which both sources are given, and the replies, which are
#: compared by `_shape` instead because only part of a comment is kept.
NOT_OF_REPLIES = ("issue", "replies")


def said_of(view: object) -> Held:
    """The replies of a `View` that were written as a comment. Since step 5
    these are the only ones the ledger can give back, so they are the only
    ones the two sources can be compared over."""
    return [(said, reply) for said, reply in getattr(view, "replies", []) if said.node_id]


def differences(of_comments: object, of_trail: object) -> list[str]:
    """Where a `View` built from the trail differs from the same `View`
    built from the comments, over the replies the comments can hold.

    **Before step 5 this was the gate**, and it was met: on C-BRAIN it never
    fired, with 166 fills from the same function as its positive control,
    across replies written after `v0.1.0-rc51` was installed. It is kept as
    the instrument it was, which is what the whole-view comparison is for
    and what `_of_the_copy` no longer uses: with progress in the store
    alone, the two sources legitimately differ in `state`, `run_id` and
    `next_seq`, so a difference there is no longer a defect. What is still
    a defect, and still checked at every pass, is the said replies
    disagreeing, which `_shape` is.

    Every field is compared, by name, so that a field added to `View` later
    is covered without anyone remembering to add it here. The replies
    themselves are compared by number, kind, whether they were enacted, and
    the comment each was written as, which is what the rules that put a
    reply back or take it away reach it by.

    It says nothing about a copy that holds a reply the comments do not:
    compare only where both hold the same numbers, or a copy that is doing
    its job reads as a copy that is wrong.
    """
    out: list[str] = []
    for name in sorted(set(vars(of_comments)) | set(vars(of_trail))):
        if name in NOT_OF_REPLIES:
            continue
        there, here = getattr(of_comments, name, None), getattr(of_trail, name, None)
        if there != here:
            out.append(name)
    if _shape(of_comments) != _shape(of_trail):
        out.append("replies")
    return sorted(out)


def replies_differ(of_comments: object, of_trail: object) -> list[int]:
    """The numbers of the replies the two sources do not agree on, among
    those the comments hold.

    Each is compared whole — every field of the reply, and the ids of the
    comment it was written as — because this is what is left of the
    comparison since progress left the comments, and because the field it
    would be caught by is the field nobody thought of. A reply the copy has
    not got is not one of these: that is a fill-in, which happens first."""
    theirs = {reply.event.seq: (one, reply) for one, reply in _as_said(of_comments)}
    mine = {reply.event.seq: (one, reply) for one, reply in _as_said(of_trail)}
    return sorted(seq for seq, one in theirs.items() if seq in mine and mine[seq] != one)


def _as_said(view: object) -> list[tuple[tuple[int, int, str], model.Reply]]:
    return [((said.id, reply.event.seq, said.node_id), reply) for said, reply in said_of(view)]


def _shape(view: object) -> list[tuple[int, str, bool, str]]:
    return [(reply.event.seq, str(reply.event.event_kind), reply.enacted, said.node_id)
            for said, reply in said_of(view)]


def _alive(pid: str) -> bool:
    """Whether a process of that number is running here. A trail left by a
    service that has since stopped is not held by anyone."""
    if not pid.isdigit():
        return False
    return Path(f"/proc/{pid}").is_dir()
