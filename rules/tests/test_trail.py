"""The blackboard's own copy of the replies it has written.

What these must show, together: a `View` built from the copy alone is the
same `View` the comments give. That is what lets progress leave the comments,
and nothing else in step 4 of the plan `the-ledger-as-an-encyclopedia` is
worth anything without it.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from catcore.contracts import model
from catcore.rules import trail as trail_module
from catcore.rules.trail import Trail
from catcore.rules.view import of_replies, read

from .board import OWN
from .drive import give, grant, make, say, to, view

STATES = ("filed", "briefed", "launching", "running", "done", "failed", "cancelled", "timed-out")


def held(board: Any, number: int) -> list[model.Reply]:
    return board.trail.replies(number)


def differs(ledger: Any, board: Any, number: int) -> list[str]:
    """Where the copy's `View` differs from the comments' `View`."""
    issue = ledger.issue(number)
    return trail_module.differences(read(issue, OWN), of_replies(issue, held(board, number)))


# ----------------------------------------------------------------------
# The one thing that matters
# ----------------------------------------------------------------------


def test_a_view_from_the_copy_alone_is_the_view_the_comments_give(tmp_path: Path) -> None:
    for state in STATES:
        ledger, board, number = to(state, trail=Trail(tmp_path / state))
        assert held(board, number), f"{state}: nothing was copied"
        assert differs(ledger, board, number) == [], f"{state}: the copy reads differently"


def test_the_copy_holds_a_reply_for_every_reply_on_the_issue(tmp_path: Path) -> None:
    ledger, board, number = to("done", trail=Trail(tmp_path))
    on_the_issue = [reply.event.seq for _, reply in view(ledger, number).replies]
    assert [reply.event.seq for reply in held(board, number)] == on_the_issue
    # And in the order they were written, which is the order they are read.
    assert on_the_issue == sorted(on_the_issue)


def test_every_later_input_keeps_the_two_reading_alike(tmp_path: Path) -> None:
    # Each input of the state table, onto a record that is running: the copy
    # must keep up with whatever the blackboard does next, not only a launch.
    for what in ("status", "result", "assess", "correct", "stop", "give", "silent"):
        ledger, board, number = to("running", trail=Trail(tmp_path / what))
        give(ledger, board, number, what)
        assert differs(ledger, board, number) == [], f"after {what}: the copy reads differently"


def test_a_record_the_blackboard_writes_whole_is_copied_too(tmp_path: Path) -> None:
    # The mode's issue is opened by the blackboard and answered on, like any
    # other record; its state is the installation's mode.
    ledger, board = make(trail=Trail(tmp_path))
    grant(ledger)
    board.tick()
    number = board.mode_number()
    assert number is not None
    say(ledger, board, number, "/autonomous")
    assert view(ledger, number).mode == "autonomous"
    assert of_replies(ledger.issue(number), held(board, number)).mode == "autonomous"
    assert differs(ledger, board, number) == []


# ----------------------------------------------------------------------
# The copy as a file
# ----------------------------------------------------------------------


def test_without_a_path_the_copy_is_kept_in_the_process(tmp_path: Path) -> None:
    ledger, board, number = to("done")
    assert held(board, number), "a trail with no path still remembers within the process"
    assert differs(ledger, board, number) == []


def test_the_copy_survives_a_restart(tmp_path: Path) -> None:
    _ledger, board, number = to("running", trail=Trail(tmp_path))
    was = [reply.event.seq for reply in held(board, number)]
    # A second Trail over the same directory is what a restarted service has.
    again = Trail(tmp_path)
    assert [reply.event.seq for reply in again.replies(number)] == was
    assert again.numbers() == [number]


def test_a_reply_written_again_stands_where_the_first_one_stood(tmp_path: Path) -> None:
    store = Trail(tmp_path)
    _ledger, board, number = to("running", trail=store)
    first = held(board, number)
    again = first[1].model_copy(update={"answers": "written-again"})
    store.append(number, again)
    now = store.replies(number)
    assert len(now) == len(first), "a reply with a number already held replaces it"
    assert [one.event.seq for one in now] == sorted(one.event.seq for one in first)
    assert now[1].answers == "written-again"


def test_a_copy_that_has_gone_bad_is_not_a_reason_to_stop(tmp_path: Path) -> None:
    store = Trail(tmp_path)
    _ledger, _board, number = to("running", trail=store)
    (tmp_path / f"{number:06d}.json").write_text("{not json")
    assert store.replies(number) == [], "an unreadable copy reads as nothing held"
    assert store.error, "and says why, for the journal"


def test_a_reply_in_the_file_that_is_not_one_is_left_out(tmp_path: Path) -> None:
    store = Trail(tmp_path)
    _ledger, _board, number = to("running", trail=store)
    file = tmp_path / f"{number:06d}.json"
    data = json.loads(file.read_text())
    file.write_text(json.dumps([*data, {"kind": "Reply", "nonsense": True}]))
    assert len(store.replies(number)) == len(data)
    assert store.error == "Reply"


def test_an_installation_older_than_the_copy_is_filled_in_from_the_ledger(tmp_path: Path) -> None:
    # What every installation running before this release looks like: the
    # issue has replies the copy never saw. The coherency pass fills the
    # copy in from the comments, which are still the source, so no record
    # needs a migration and none is left out of the comparison.
    noted: list[tuple[str, dict[str, Any]]] = []
    store = Trail(tmp_path)
    ledger, board, number = to("running", trail=store,
                               note=lambda kind, **fields: noted.append((kind, fields)))
    on_the_issue = [reply.event.seq for _, reply in view(ledger, number).replies]
    store.write(number, [])
    assert store.replies(number) == [], "the copy knows nothing of this record"
    board._cohere(number)
    kinds = [kind for kind, _ in noted]
    assert "trail-filled-in" in kinds
    assert "trail-differs" not in kinds
    assert [reply.event.seq for reply in store.replies(number)] == on_the_issue
    # And it is a true copy, not merely the right number of replies.
    assert differs(ledger, board, number) == []


def test_a_record_with_no_replies_yet_is_left_alone(tmp_path: Path) -> None:
    noted: list[tuple[str, dict[str, Any]]] = []
    ledger, board = make(trail=Trail(tmp_path), note=lambda kind, **fields: noted.append((kind, fields)))
    number = ledger.opens("A question nobody has answered", "Please find out.")
    board._cohere(number)
    assert not [kind for kind, _ in noted if kind.startswith("trail-")]
    assert board.trail.replies(number) == []


def test_a_difference_is_written_to_the_journal(tmp_path: Path) -> None:
    noted: list[tuple[str, dict[str, Any]]] = []
    store = Trail(tmp_path)
    _ledger, board, number = to("running", trail=store,
                               note=lambda kind, **fields: noted.append((kind, fields)))
    # A copy that says the record is in another state than the comments do.
    kept = store.replies(number)
    kept[-1] = kept[-1].model_copy(update={"state": "cancelled"})
    store.write(number, kept)
    board._cohere(number)
    differed = [fields for kind, fields in noted if kind == "trail-differs"]
    assert differed, "a copy that reads differently is said in the journal"
    assert "state" in differed[0]["fields"]


# ----------------------------------------------------------------------
# One writer
# ----------------------------------------------------------------------


def test_the_directory_says_which_process_writes_it(tmp_path: Path) -> None:
    store = Trail(tmp_path)
    assert store.claim() == "", "nobody held it"
    assert (tmp_path / "writer").read_text().strip().isdigit()
    # The same process claiming again is not another writer.
    assert Trail(tmp_path).claim() == ""


def test_a_claim_by_a_process_that_has_stopped_is_not_held(tmp_path: Path) -> None:
    (tmp_path).mkdir(parents=True, exist_ok=True)
    # A number no process has: the trail was left by a service that stopped.
    (tmp_path / "writer").write_text("2147483646")
    assert Trail(tmp_path).claim() == ""


def test_the_fields_compared_are_every_field_the_view_has(tmp_path: Path) -> None:
    # The guard on the comparison itself: a field added to `View` later is
    # compared without anyone remembering to add it here.
    ledger, board, number = to("done", trail=Trail(tmp_path))
    one = view(ledger, number)
    other = of_replies(ledger.issue(number), held(board, number))
    for name in vars(one):
        if name in trail_module.NOT_OF_REPLIES:
            continue
        setattr(other, name, "something else")
        assert name in trail_module.differences(one, other), f"{name} is not compared"
        setattr(other, name, getattr(one, name))
