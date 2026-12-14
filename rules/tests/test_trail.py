"""The blackboard's own copy of the replies it has written.

What these must show, together: the copy agrees with the comments wherever
both hold a reply, the blackboard reads a record from the copy, and the
replies that are the machinery advancing are in the copy and in no comment.
That last is step 5 of the plan `the-ledger-as-an-encyclopedia`; the first
two are step 4, and are what made step 5 safe to do.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from catcore.rules import trail as trail_module
from catcore.rules.trail import Held, Trail
from catcore.rules.view import of_replies, read

from .board import OWN, ask
from .drive import give, grant, make, say, to, view

STATES = ("filed", "briefed", "launching", "running", "done", "failed", "cancelled", "timed-out")


def held(board: Any, number: int) -> Held:
    return board.trail.replies(number)


def seqs(of_record: Any) -> list[int]:
    return [reply.event.seq for _, reply in of_record]


def on_the_issue(ledger: Any, number: int) -> Any:
    """The record as the comments alone give it. Since step 5 that is not
    the whole record, which is why `drive.view` reads the copy."""
    return read(ledger.issue(number), OWN)


def differs(ledger: Any, board: Any, number: int) -> list[int]:
    """The replies the copy and the comments disagree on, among those the
    comments hold. Empty is what must hold at every pass."""
    issue = ledger.issue(number)
    return trail_module.replies_differ(read(issue, OWN), of_replies(issue, held(board, number)))


# ----------------------------------------------------------------------
# The one thing that matters
# ----------------------------------------------------------------------


def test_the_copy_agrees_with_the_comments_on_every_reply_they_both_hold(tmp_path: Path) -> None:
    for state in STATES:
        ledger, board, number = to(state, trail=Trail(tmp_path / state))
        assert held(board, number), f"{state}: nothing was copied"
        assert differs(ledger, board, number) == [], f"{state}: the copy reads a reply differently"
        # And the comments hold none the copy has not got.
        assert set(seqs(on_the_issue(ledger, number).replies)) <= set(seqs(held(board, number)))


def test_the_copy_holds_every_reply_and_the_comments_hold_the_ones_that_are_not_progress(tmp_path: Path) -> None:
    ledger, board, number = to("done", trail=Trail(tmp_path))
    ours, theirs = seqs(held(board, number)), seqs(on_the_issue(ledger, number).replies)
    assert ours == sorted(ours), "in the order they were written, which is the order they are read"
    assert theirs and set(theirs) < set(ours), "the ledger holds fewer: progress is in the copy alone"
    short_of = [reply.event.event_kind for _, reply in held(board, number)
                if reply.event.seq not in theirs]
    assert set(short_of) <= trail_module.PROGRESS, "and nothing else left the comments"


def test_the_copy_holds_the_comment_each_reply_was_written_as(tmp_path: Path) -> None:
    # What part 2 needs beyond the replies: the rules that put a reply back
    # or take it away reach its comment by id, so the copy keeps the ids. A
    # reply that was written as no comment has none to keep.
    ledger, board, number = to("done", trail=Trail(tmp_path))
    theirs = {reply.event.seq: comment for comment, reply in on_the_issue(ledger, number).replies}
    ours = {reply.event.seq: comment for comment, reply in held(board, number)}
    assert theirs and set(theirs) <= set(ours)
    for place, comment in ours.items():
        if place not in theirs:
            assert comment.node_id == "" and comment.id == 0, f"reply {place}: progress has no comment"
            continue
        assert comment.node_id == theirs[place].node_id, f"reply {place}: another comment's id"
        assert comment.id == theirs[place].id, f"reply {place}: another comment's id"


def test_every_later_input_keeps_the_two_reading_alike(tmp_path: Path) -> None:
    # Each input of the state table, onto a record that is running: the copy
    # must keep up with whatever the blackboard does next, not only a launch.
    for what in ("status", "result", "assess", "correct", "stop", "give", "silent"):
        ledger, board, number = to("running", trail=Trail(tmp_path / what))
        give(ledger, board, number, what)
        assert differs(ledger, board, number) == [], f"after {what}: the copy reads a reply differently"


def test_a_record_the_blackboard_writes_whole_is_copied_too(tmp_path: Path) -> None:
    # A record of what is known not to be so has a body the blackboard
    # writes whole and gets no account, and it is answered on like any other.
    ledger, board = make(trail=Trail(tmp_path))
    grant(ledger)
    board.tick()
    record = {"kind": "Known", "contract_version": "0.1", "known": "refuted",
              "claim": "Crotamine enters cells only through clathrin-coated pits.",
              "evidence": [{"reference": "https://example.org/papers/uptake",
                            "quote": "Uptake was unchanged when clathrin-mediated endocytosis was blocked."}],
              "recorded_at": "2026-12-13T12:00:00Z"}
    number = ledger.opens("Refuted: crotamine enters only through clathrin-coated pits",
                          "What was found.\n\n" + ask("record_state", known=record))
    board.input(number)
    assert view(ledger, number).known is not None
    assert held(board, number), "nothing was copied"
    assert differs(ledger, board, number) == []
    say(ledger, board, number, "/confirm")
    assert differs(ledger, board, number) == []


# ----------------------------------------------------------------------
# What a record is read from (part 2)
# ----------------------------------------------------------------------


def test_a_record_is_read_from_the_copy(tmp_path: Path) -> None:
    # A reply from the copy stands under a comment with no author, because
    # the copy keeps a comment's ids and never its words; one that was never
    # a comment has no ids either, and is still read.
    ledger, board, number = to("running", trail=Trail(tmp_path))
    seen = board._view(number)
    assert seen.replies, "the record has replies"
    assert [said.author for said, _ in seen.replies] == [""] * len(seen.replies)
    said_as = [said.node_id for said, _ in seen.replies if said.node_id]
    assert said_as == [said.node_id for said, _ in on_the_issue(ledger, number).replies], "and reaches each comment"
    assert differs(ledger, board, number) == []


def test_a_reply_the_comments_lost_is_kept_by_the_copy_and_said_in_the_journal(tmp_path: Path) -> None:
    # Someone deletes a comment of the blackboard's. Before step 5 that lost
    # the state it carried, and rule 2 filled the place it left. The copy
    # holds it, so the record does not move and the input it answered is
    # still answered — which was rule 2's purpose — and what the ledger has
    # lost is said in the journal rather than on the ledger.
    noted: list[tuple[str, dict[str, Any]]] = []
    store = Trail(tmp_path)
    ledger, board, number = to("running", trail=store,
                               note=lambda kind, **fields: noted.append((kind, fields)))
    was = seqs(store.replies(number))
    comment, reply = on_the_issue(ledger, number).replies[-1]
    ledger.deletes_by_hand(comment.node_id)

    now = board._view(number)
    assert seqs(now.replies) == was, "the copy keeps every reply"
    assert now.state == "running", "and the record has not moved"
    assert reply.answers in now.answered, "the input it answered is not enacted again"
    gone = [fields for kind, fields in noted if kind == "trail-comment-gone"]
    assert gone and gone[-1]["replies"] == [reply.event.seq]


def test_a_copy_cut_short_is_filled_in_from_the_comments_and_loses_the_progress_it_held(tmp_path: Path) -> None:
    # What step 5 gives up, stated: the comments can fill in every reply
    # that answered somebody, and not one of the progress replies, because
    # those were never written there. The record is left saying the run was
    # launched and never that it started, which the status branch says
    # again at the next pass.
    store = Trail(tmp_path)
    ledger, board, number = to("running", trail=store, note=lambda kind, **fields: None)
    was = seqs(store.replies(number))
    store.write(number, [])  # the store is lost: a new host, a wiped directory

    seen = board._view(number)
    assert seqs(seen.replies) == seqs(on_the_issue(ledger, number).replies), "filled in from the comments"
    assert set(seqs(seen.replies)) < set(was), "and short of the progress the copy held"
    assert seen.state == "launching", "a launched run, not a started one"
    # The run says it started again, because the reply that said so is gone
    # from the copy and so is no longer among the inputs answered.
    give(ledger, board, number, "status")
    assert board._view(number).state == "running"


def test_a_copy_short_of_one_reply_keeps_what_it_holds(tmp_path: Path) -> None:
    # A fill-in writes the comments' replies at the places the copy lacks,
    # and never over the places it has: progress is in no comment, so a
    # fill-in that wrote the whole of the comments would take it out.
    store = Trail(tmp_path)
    _ledger, board, number = to("running", trail=store, note=lambda kind, **fields: None)
    was = store.replies(number)
    store.write(number, [one for one in was if one[1].event.seq != 2])

    board._view(number)
    assert seqs(store.replies(number)) == seqs(was), "the missing one filled in, the rest kept"


# ----------------------------------------------------------------------
# The copy as a file
# ----------------------------------------------------------------------


def test_without_a_path_the_copy_is_kept_in_the_process(tmp_path: Path) -> None:
    ledger, board, number = to("done", trail=Trail())
    assert held(board, number), "a trail with no path still remembers within the process"
    assert differs(ledger, board, number) == []


def test_the_copy_survives_a_restart(tmp_path: Path) -> None:
    _ledger, board, number = to("running", trail=Trail(tmp_path))
    was = seqs(held(board, number))
    # A second Trail over the same directory is what a restarted service has.
    again = Trail(tmp_path)
    assert seqs(again.replies(number)) == was
    assert again.numbers() == [number]


def test_a_reply_written_again_stands_where_the_first_one_stood(tmp_path: Path) -> None:
    store = Trail(tmp_path)
    _ledger, board, number = to("running", trail=store)
    first = held(board, number)
    comment, reply = first[1]
    again = reply.model_copy(update={"answers": "written-again"})
    store.append(number, comment, again)
    now = store.replies(number)
    assert len(now) == len(first), "a reply with a number already held replaces it"
    assert seqs(now) == sorted(seqs(first))
    assert now[1][1].answers == "written-again"


def test_a_copy_that_has_gone_bad_is_not_a_reason_to_stop(tmp_path: Path) -> None:
    store = Trail(tmp_path)
    _ledger, _board, number = to("running", trail=store)
    (tmp_path / f"{number:06d}.json").write_text("{not json")
    assert store.replies(number) == [], "an unreadable copy reads as nothing held"
    assert store.error, "and says why, for the journal"


def test_a_copy_that_can_be_neither_read_nor_written_enacts_nothing(tmp_path: Path) -> None:
    # The one case step 5 could have turned into a second run: the comments
    # are not a whole record, so reading them instead would say a launched
    # run was never launched and enact its go-ahead again. The handling ends
    # instead, and the journal says why.
    noted: list[tuple[str, dict[str, Any]]] = []
    store = Trail(tmp_path)
    ledger, board, number = to("running", trail=store,
                               note=lambda kind, **fields: noted.append((kind, fields)))
    (tmp_path / f"{number:06d}.json").write_text("{not json")
    store.write = lambda *_, **__: setattr(store, "error", "OSError")  # type: ignore[method-assign]

    with pytest.raises(trail_module.NotKept):
        board._view(number)
    said = [fields["error_class"] for kind, fields in noted if kind == "trail-not-kept"]
    assert said and said[0] in ("OSError", "JSONDecodeError")
    # Nothing was enacted: an input on it is not handled at all.
    was = len(ledger.issue(number).comments)
    board.sweep(ledger.now())
    assert len(ledger.issue(number).comments) == was
    assert "sweep-failed" in [kind for kind, _ in noted]


def test_a_copy_that_a_reply_cannot_be_read_from_is_written_back(tmp_path: Path) -> None:
    # The same file, and the copy can be written: what could be read of it,
    # with the comments over that, goes back and the record is read as always.
    store = Trail(tmp_path)
    ledger, board, number = to("running", trail=store, note=lambda kind, **fields: None)
    was = seqs(store.replies(number))
    file = tmp_path / f"{number:06d}.json"
    data = json.loads(file.read_text())
    file.write_text(json.dumps([*data[:2], {"reply": {"kind": "Reply", "nonsense": True}}, *data[2:]]))

    assert board._view(number).state == "running"
    assert seqs(store.replies(number)) == was
    assert differs(ledger, board, number) == []


def test_a_reply_in_the_file_that_is_not_one_is_left_out(tmp_path: Path) -> None:
    store = Trail(tmp_path)
    _ledger, _board, number = to("running", trail=store)
    file = tmp_path / f"{number:06d}.json"
    data = json.loads(file.read_text())
    file.write_text(json.dumps([*data, {"reply": {"kind": "Reply", "nonsense": True}}]))
    assert len(store.replies(number)) == len(data)
    assert store.error == "Reply"


def test_a_file_an_earlier_release_wrote_is_read_as_nothing_held(tmp_path: Path) -> None:
    # Before part 2 the file held bare replies, with no comment beside them.
    # It reads as nothing held, so the record is filled in from the comments,
    # and that is not an error: no installation needs a migration.
    store = Trail(tmp_path)
    _ledger, _board, number = to("running", trail=store)
    file = tmp_path / f"{number:06d}.json"
    file.write_text(json.dumps([one["reply"] for one in json.loads(file.read_text())]))
    assert store.replies(number) == []
    assert store.error == "", "an older release's copy is not a copy that has gone bad"


def test_an_installation_older_than_the_copy_is_filled_in_from_the_ledger(tmp_path: Path) -> None:
    # What every installation running before this release looks like: the
    # issue has replies the copy never saw. The coherency pass fills the
    # copy in from the comments, which are still the source, so no record
    # needs a migration and none is left out of the comparison.
    noted: list[tuple[str, dict[str, Any]]] = []
    store = Trail(tmp_path)
    ledger, board, number = to("running", trail=store,
                               note=lambda kind, **fields: noted.append((kind, fields)))
    on_the_issue = seqs(view(ledger, number).replies)
    store.write(number, [])
    assert store.replies(number) == [], "the copy knows nothing of this record"
    board._cohere(number)
    kinds = [kind for kind, _ in noted]
    assert "trail-filled-in" in kinds
    assert "trail-differs" not in kinds
    assert seqs(store.replies(number)) == on_the_issue
    # And it is a true copy, not merely the right number of replies.
    assert differs(ledger, board, number) == []


def test_a_record_with_no_replies_yet_is_left_alone(tmp_path: Path) -> None:
    noted: list[tuple[str, dict[str, Any]]] = []
    ledger, board = make(trail=Trail(tmp_path), note=lambda kind, **fields: noted.append((kind, fields)))
    number = ledger.opens("A question nobody has answered", "Please find out.")
    board._cohere(number)
    assert not [kind for kind, _ in noted if kind.startswith("trail-")]
    assert board.trail.replies(number) == []


def _differing(store: Trail, number: int, seq: int, **changed: Any) -> None:
    """Change one reply in the copy, so that it no longer reads as the
    comment it was written as."""
    kept = [(said, reply.model_copy(update=changed) if reply.event.seq == seq else reply)
            for said, reply in store.replies(number)]
    store.write(number, kept)


def test_a_difference_is_written_to_the_journal(tmp_path: Path) -> None:
    noted: list[tuple[str, dict[str, Any]]] = []
    store = Trail(tmp_path)
    _ledger, board, number = to("running", trail=store,
                               note=lambda kind, **fields: noted.append((kind, fields)))
    # Reply 3 is the go-ahead's, which is a comment: the copy says the
    # record was stopped and the comment says it was launched.
    _differing(store, number, 3, state="cancelled")
    board._cohere(number)
    differed = [fields for kind, fields in noted if kind == "trail-differs"]
    assert differed, "a copy that reads a reply differently is said in the journal"
    assert differed[0]["replies"] == [3]


def test_a_copy_that_reads_a_reply_differently_is_put_back_from_the_comments(tmp_path: Path) -> None:
    # Before step 5 a difference meant reading the comments instead. They no
    # longer hold a whole record, so reading them would say a launched run
    # was never launched; the reply they do hold is written over the copy's
    # instead, and the record is read from the copy as always.
    store = Trail(tmp_path)
    ledger, board, number = to("running", trail=store, note=lambda kind, **fields: None)
    _differing(store, number, 3, state="cancelled")

    seen = board._view(number)
    assert seen.state == "running", "the record has not moved"
    assert differs(ledger, board, number) == [], "and the copy was put back"
    assert [reply.state for _, reply in store.replies(number)][2] == "launching"


def test_a_difference_in_a_reply_that_is_no_comment_is_not_compared(tmp_path: Path) -> None:
    # There is nothing to compare it with, and nothing to put it back from:
    # the copy is the only place a progress reply has ever been. What guards
    # it is that it is written once and never read from anywhere else.
    noted: list[tuple[str, dict[str, Any]]] = []
    store = Trail(tmp_path)
    ledger, board, number = to("running", trail=store,
                               note=lambda kind, **fields: noted.append((kind, fields)))
    _differing(store, number, 5, state="cancelled")
    assert board._view(number).state == "cancelled", "the copy is what it is read from"
    assert differs(ledger, board, number) == []
    assert "trail-differs" not in [kind for kind, _ in noted]


# ----------------------------------------------------------------------
# Progress leaves the comments (step 5)
# ----------------------------------------------------------------------


def test_a_launch_handed_to_its_runtime_and_a_run_that_started_write_no_comment(tmp_path: Path) -> None:
    ledger, board, number = to("running", trail=Trail(tmp_path))
    kinds = {reply.event.seq: reply.event.event_kind for _, reply in held(board, number)}
    said = set(seqs(on_the_issue(ledger, number).replies))
    assert [kinds[seq] for seq in sorted(set(kinds) - said)] == ["launch-recorded", "run-started"]
    # The one that is a comment is the go-ahead's: a person asked, and the
    # answer is how they learn it landed.
    go_ahead = max(seq for seq in said if kinds[seq] == "launch-recorded")
    answered = {reply.event.seq: reply.answers for _, reply in held(board, number)}
    assert answered[go_ahead].startswith("IC_"), "it answers somebody's comment"
    assert answered[go_ahead + 1].startswith("launch:"), "and the handoff answers nobody"


def test_a_run_the_blackboard_starts_again_by_itself_is_said_on_the_ledger(tmp_path: Path) -> None:
    # It answers nobody, and it is still a comment: nobody asked for this
    # run, so the ledger is the only place a reader learns it began. The
    # handoff that follows it is the machinery, and has none.
    _ledger, board, number = to("timed-out", trail=Trail(tmp_path))
    launches = [(reply.event.seq, said.node_id, reply.pin is not None)
                for said, reply in held(board, number)
                if reply.event.event_kind == "launch-recorded" and reply.automatic]
    assert launches, "the blackboard started the work again by itself"
    assert [bool(node) for _, node, pin in launches] == [not pin for _, _, pin in launches]


def test_what_leaves_the_comments_is_what_the_account_says_nothing_of(tmp_path: Path) -> None:
    # The guard on the set itself. A kind the account states and the ledger
    # does not would be a fact a reader could find in neither place.
    from catcore.rules.account import _act

    _ledger, board, number = to("done", trail=Trail(tmp_path))
    seen = board._view(number)
    for said, reply in seen.replies:
        line = _act(seen, reply, "https://example.org")
        if reply.event.event_kind in trail_module.PROGRESS and not said.node_id:
            assert line is None, f"{reply.event.event_kind} is in no comment and is still in the account"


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
