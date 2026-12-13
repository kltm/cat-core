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
The comments are what it is rebuilt from when it holds a record short, and
what is read instead when the two disagree, because until progress leaves
them they still hold every reply. So a copy that has gone bad, or that an
older release wrote, or that a record is missing from, costs a rebuild and
never a wrong answer: the ledger is still there to be read.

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

from catcore.blackboard.ledger import Comment
from catcore.blackboard.view import as_comment
from catcore.contracts import model, validate

#: One record's replies, each with the comment it was written as: the shape
#: a `View` holds them in, so that what the store gives and what the
#: comments give are the same thing.
Held = list[tuple[Comment, model.Reply]]


def _name(number: int) -> str:
    """The file holding one record's replies, by the record's number."""
    return f"{number:06d}.json"


class Trail:
    """The replies, by record, kept in a directory. Without a path it is
    kept in memory only, which is what a test and a one-off command want."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        #: Why a file could not be read or written, for the journal.
        self.error = ""
        #: The copy held when there is no directory to keep one in.
        self._memory: dict[int, Held] = {}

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


def differences(of_comments: object, of_trail: object) -> list[str]:
    """Where a `View` built from the trail differs from the same `View`
    built from the comments. Empty means the trail is a faithful copy, which
    is what must hold before progress may leave the comments.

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


def _shape(view: object) -> list[tuple[int, str, bool, str]]:
    return [(reply.event.seq, str(reply.event.event_kind), reply.enacted, said.node_id)
            for said, reply in getattr(view, "replies", [])]


def _alive(pid: str) -> bool:
    """Whether a process of that number is running here. A trail left by a
    service that has since stopped is not held by anyone."""
    if not pid.isdigit():
        return False
    return Path(f"/proc/{pid}").is_dir()
