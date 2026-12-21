"""The coherency rules: what was changed by hand is put back, and said."""
from __future__ import annotations

import json
from datetime import timedelta

from catcore.contracts import markers
from catcore.rules.arrivals import Arrival
from catcore.rules.journal import Journal
from catcore.rules.repair import CHECK_PINS_EVERY_S, REPAIR_INTERVAL_S
from catcore.rules.view import incident_of

from .board import LEDGER, OWN, MemoryLedger, ask, brief, result_files
from .drive import BAD, deleted, push_result, push_status, say, to, view

LONG_AGO = timedelta(days=1)


def own(ledger: MemoryLedger, number: int) -> list:
    return [c for c in ledger.issue(number).comments if c.author == OWN]


def repairs(ledger: MemoryLedger, number: int) -> list:
    return [r.repair for _, r in view(ledger, number).replies if r.repair is not None]


def said(ledger: MemoryLedger, number: int) -> str:
    return markers.without(own(ledger, number)[-1].body)


# ----- rule 1: the status label ----------------------------------------------------


def test_a_status_label_set_by_hand_is_put_back_and_the_repair_is_stated() -> None:
    ledger, board, number = to("failed")
    ledger.labels_by_hand(number, ("status:done",), actor="a-maintainer")
    board._cohere(number)
    assert ledger.issue(number).labels == ("status:failed",)
    made = repairs(ledger, number)[-1]
    assert (made.rule, made.output, made.found, made.restored, made.changed_by) == (
        1, "status-label", ["status:done"], "status:failed", "a-maintainer")
    assert "changed by hand by @a-maintainer" in said(ledger, number)
    assert view(ledger, number).state == "failed"


def test_two_status_labels_are_one_too_many() -> None:
    ledger, board, number = to("running")
    ledger.labels_by_hand(number, ("status:running", "status:done"))
    board._cohere(number)
    assert ledger.issue(number).labels == ("status:running",)


def test_a_label_the_blackboard_did_not_finish_writing_is_finished_without_a_word() -> None:
    ledger, board, number = to("briefed")
    # The reply was written and the service stopped before the label was.
    issue = ledger.issue(number)
    ledger.issues[number] = issue.__class__(**{**issue.__dict__, "labels": ("status:filed",)})
    before = len(own(ledger, number))
    board._cohere(number)
    assert ledger.issue(number).labels == ("status:briefed",)
    assert len(own(ledger, number)) == before


def test_the_same_output_is_put_back_at_most_once_in_the_interval() -> None:
    ledger, board, number = to("failed")
    ledger.labels_by_hand(number, ("status:done",))
    board._cohere(number)
    ledger.labels_by_hand(number, ("status:done",))
    board._cohere(number)
    assert ledger.issue(number).labels == ("status:done",)  # it waits
    ledger.later(REPAIR_INTERVAL_S + 1)
    board._cohere(number)
    assert ledger.issue(number).labels == ("status:failed",)
    assert len(repairs(ledger, number)) == 2


def test_an_output_changed_again_and_again_is_raised_once_as_an_incident() -> None:
    ledger, board, number = to("failed")
    for _ in range(5):
        ledger.labels_by_hand(number, ("status:done",), actor="some-automation[bot]")
        board._cohere(number)
        ledger.later(REPAIR_INTERVAL_S + 1)
    assert ledger.issue(number).labels == ("status:failed",)
    opened = ledger.incidents()
    assert len(opened) == 1
    incident = incident_of(ledger.issue(opened[0]), OWN)
    assert (incident.reason, incident.item.output) == ("repeated-change", "status-label")
    # It holds no content: the issue is not under containment, and there is nothing to remove.
    assert not view(ledger, number).contained and "contained" not in ledger.issue(number).labels
    say(ledger, board, opened[0], "/remove", "a-maintainer")
    assert view(ledger, opened[0]).replies[-1][1].failed_checks[0].name == "incident.nothing-to-remove"
    say(ledger, board, opened[0], "/dismiss", "a-maintainer")
    assert not ledger.issue(opened[0]).open and ledger.incidents() == []


# ----- rule 6: a reply reads as the blackboard wrote it -----------------------------


def test_a_reply_edited_by_hand_is_not_state_and_is_put_back() -> None:
    ledger, board, number = to("failed")
    last = own(ledger, number)[-1]
    forged = last.body.replace('"state":"failed"', '"state":"done"').replace("ended: `failed`", "ended well")
    assert forged != last.body
    ledger.edits_by_hand(last.node_id, forged, "a-maintainer")
    # Read before any repair: the state is the one the blackboard wrote.
    assert board._view(number).state == "failed"
    board._cohere(number)
    restored = next(c for c in ledger.issue(number).comments if c.node_id == last.node_id)
    assert restored.body == last.body and not restored.edited_by_another
    made = repairs(ledger, number)[-1]
    assert (made.rule, made.output, made.comment, made.changed_by) == (6, "reply-edited", last.node_id, "a-maintainer")
    assert "its own text is put back" in said(ledger, number)


def test_a_reply_edited_to_ask_for_a_launch_launches_nothing() -> None:
    ledger, board, number = to("failed")
    last = own(ledger, number)[-1]
    ledger.edits_by_hand(last.node_id, "/retry", "a-maintainer")
    board.input(number, last.node_id)
    board.sweep(ledger.now() - LONG_AGO)
    assert view(ledger, number).launches == 1


# ----- rule 2: a reply that was deleted ----------------------------------------------


def test_a_deleted_reply_costs_the_ledger_a_line_and_nothing_else() -> None:
    # Since step 5 the blackboard's own copy is what a record is read from,
    # so a reply someone deletes is still there to be read: the record does
    # not move, its number is not a place to be filled, and the input it
    # answered stays answered, which is what rule 2 was for. What the ledger
    # loses is the line a reader would have read, which is in the journal.
    ledger, board, number = to("launching")
    stop = ledger.says(number, "/stop")
    board.input(number, stop.node_id)
    stopped = own(ledger, number)[-1]
    say(ledger, board, number, "/retry")
    push_status(ledger, board, number)
    assert view(ledger, number).state == "running"
    ledger.deletes_by_hand(stopped.node_id)
    board.sweep(ledger.now() - LONG_AGO)
    after = view(ledger, number)
    assert after.state == "running" and after.run_id == "r-0001-02" and after.gaps == []
    assert repairs(ledger, number) == [], "nothing was lost, so nothing is put back"
    assert stop.node_id in after.answered, "the stop is not enacted a second time"
    job = next(run for run in ledger.repos[board.repository(number)].runs if run.name == "r-0001-02")
    assert job.status != "completed"


def test_a_deleted_reply_on_a_record_whose_copy_is_gone_leaves_a_place_that_is_filled() -> None:
    # The store lost with its host, and a comment deleted before it: the
    # record is rebuilt from comments that no longer hold that reply, and
    # rule 2 fills the place and keeps the input from being enacted again.
    ledger, board, number = to("launching")
    stop = ledger.says(number, "/stop")
    board.input(number, stop.node_id)
    stopped = own(ledger, number)[-1]
    say(ledger, board, number, "/retry")
    push_status(ledger, board, number)
    deleted(ledger, board, number, stopped.node_id)
    board.sweep(ledger.now() - LONG_AGO)
    after = view(ledger, number)
    assert after.run_id == "r-0001-02" and after.gaps == []
    first = repairs(ledger, number)[0]
    assert (first.rule, first.output, first.not_enacted) == (2, "reply-deleted", stop.node_id)
    assert any("not enacted a second time" in c.body for c in own(ledger, number))
    # How the first run ended went with the reply: the repository has no verdict on it.
    assert after.runs["r-0001-01"].outcome == "failed"
    assert "not-recorded" in said(ledger, number)


def test_the_last_reply_deleted_is_written_again_by_handling_its_input_again() -> None:
    ledger, board, number = to("briefed")
    say(ledger, board, number, "/stop")
    assert view(ledger, number).state == "cancelled"
    ledger.deletes_by_hand(own(ledger, number)[-1].node_id)
    board.sweep(ledger.now() - LONG_AGO)
    assert view(ledger, number).state == "cancelled" and repairs(ledger, number) == []


def test_a_deleted_acceptance_is_written_again_from_the_repository() -> None:
    ledger, board, number = to("done")
    before = view(ledger, number)
    pin = before.runs["r-0001-01"].acceptance
    commits = len(ledger.repos[board.repository(number)].order)
    ledger.deletes_by_hand(own(ledger, number)[-1].node_id)
    ledger.labels_by_hand(number, ("status:running",))  # as the replies now read
    board.sweep(ledger.now() - LONG_AGO)
    after = view(ledger, number)
    assert after.state == "done" and after.runs["r-0001-01"].acceptance == pin
    # Nothing was checked or committed a second time.
    assert len(ledger.repos[board.repository(number)].order) == commits


def test_a_deleted_launch_pin_is_written_again_from_the_repository() -> None:
    # The launch's pin is carried by the handoff, which is in no comment at
    # all since step 5. What loses it is the copy going, and the rebuild
    # from the comments then has no pin: it is written again from the
    # commit that put the Brief and the envelope in the repository.
    ledger, board, number = to("done")
    pin = view(ledger, number).launch_pin
    assert not next(c.node_id for c, r in view(ledger, number).replies
                    if r.pin is not None and r.pin.purpose == "launch")
    board.trail.write(number, [])
    board._cohere(number)
    after = view(ledger, number)
    assert after.state == "done" and after.runs["r-0001-01"].launch == pin
    assert [made.output for made in repairs(ledger, number)] == ["launch-pin"]


def test_a_run_whose_outcome_was_deleted_gets_it_again() -> None:
    ledger, board, number = to("failed")
    ended = next(c for c, r in view(ledger, number).replies if r.outcome == "failed")
    say(ledger, board, number, "/retry")
    ledger.deletes_by_hand(ended.node_id)
    board._cohere(number)
    after = view(ledger, number)
    assert after.run_id == "r-0001-02" and after.state == "launching"
    assert after.runs["r-0001-01"].outcome == "failed"


def test_the_brief_of_the_last_launch_serves_when_its_comment_is_gone() -> None:
    ledger, board, number = to("failed")
    source = view(ledger, number).brief_source
    ledger.deletes_by_hand(source)
    say(ledger, board, number, "/retry")
    assert view(ledger, number).run_id == "r-0001-02"


# ----- rule 3: pins and tags ----------------------------------------------------------


def test_a_deleted_tag_is_made_again() -> None:
    ledger, board, number = to("done")
    repository = board.repository(number)
    kept = dict(ledger.repos[repository].tags)
    ledger.repos[repository].tags.clear()
    ledger.later(CHECK_PINS_EVERY_S + 1)
    board._cohere(number)
    assert ledger.repos[repository].tags == kept
    assert repairs(ledger, number)[-1].output == "tag"


def test_a_pin_whose_commit_is_gone_is_marked_as_lost_once() -> None:
    ledger, board, number = to("done")
    repository = board.repository(number)
    pin = view(ledger, number).runs["r-0001-01"].acceptance
    del ledger.repos[repository].commits[pin.commit]
    ledger.later(CHECK_PINS_EVERY_S + 1)
    board._cohere(number)
    after = view(ledger, number)
    assert after.runs["r-0001-01"].acceptance.lost and after.state == "done"
    # The copy keeps a comment's ids and never its words, so the words are
    # the ledger's to give.
    marked = next(said.node_id for said, r in after.replies if r.pin is not None and r.pin.lost)
    assert "are lost" in next(c.body for c in own(ledger, number) if c.node_id == marked)
    count = len(own(ledger, number))
    ledger.later(CHECK_PINS_EVERY_S + 1)
    board._cohere(number)
    assert len(own(ledger, number)) == count


# ----- found by reading ----------------------------------------------------------------


def test_a_result_that_was_sent_back_is_not_judged_again_before_the_runner_answers() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, **BAD)
    assert view(ledger, number).sent_back
    board.sweep(ledger.now() - LONG_AGO)
    assert view(ledger, number).state == "running"


def test_every_reply_has_its_own_number() -> None:
    ledger, board, number = to("done")
    say(ledger, board, number, ask("file_brief", brief=brief(number)))
    seqs = [r.event.seq for _, r in view(ledger, number).replies]
    assert seqs == list(range(1, len(seqs) + 1))


# ----- what arrives ----------------------------------------------------------------------


def arrival(event: str, action: str, sender: str = "a-maintainer") -> Arrival:
    return Arrival(event=event, action=action, repository=LEDGER, subject="", sender=sender,
                   own=sender == OWN, at="")


def test_a_label_or_a_reply_changed_by_hand_is_put_back_when_github_says_so() -> None:
    ledger, board, number = to("failed")
    ledger.labels_by_hand(number, ("status:done",))
    board.handle(arrival("issues", "labeled"), {"issue": {"number": number}})
    assert ledger.issue(number).labels == ("status:failed",)
    last = own(ledger, number)[-2]
    ledger.edits_by_hand(last.node_id, "Nothing happened here.")
    board.handle(arrival("issue_comment", "edited"), {"issue": {"number": number}, "comment": {"node_id": last.node_id}})
    assert next(c for c in ledger.issue(number).comments if c.node_id == last.node_id).body == last.body
    gone = own(ledger, number)[0]
    ledger.deletes_by_hand(gone.node_id)
    board.handle(arrival("issue_comment", "deleted"), {"issue": {"number": number}})
    assert view(ledger, number).gaps == []
    # What the blackboard's own repairs cause is not acted on.
    count = len(ledger.issue(number).comments)
    board.handle(arrival("issues", "labeled", OWN), {"issue": {"number": number}})
    assert len(ledger.issue(number).comments) == count


def test_the_journal_forgets_an_input(tmp_path) -> None:
    journal = Journal(tmp_path / "blackboard.jsonl")
    journal.write("received", arrival={"subject": "comment 3/IC_9"}, input={"comment": {"node_id": "IC_9", "body": "x"}})
    journal.write("received", arrival={"subject": "comment 3/IC_10"}, input={"comment": {"node_id": "IC_10", "body": "y"}})
    journal.write("replied", answers="IC_9")
    assert journal.forget("IC_9") == 1 and journal.forget("IC_9") == 0
    lines = [json.loads(line) for line in (tmp_path / "blackboard.jsonl").read_text().splitlines()]
    assert lines[0]["attributes"]["input"] == {"removed": True}
    assert lines[1]["attributes"]["input"]["comment"]["body"] == "y" and len(lines) == 3


def test_the_journal_forgets_an_input_from_the_files_a_rotation_moved_aside(tmp_path) -> None:
    """A removal reaches every file the log is kept in. The log of a service
    that has run for a while is rotated, and a rotated file holds the same raw
    inputs the current one does."""
    journal = Journal(tmp_path / "blackboard.jsonl")
    journal.write("received", arrival={"subject": "comment 3/IC_9"}, input={"comment": {"node_id": "IC_9", "body": "x"}})
    (tmp_path / "blackboard.jsonl").rename(tmp_path / "blackboard.jsonl.1")
    journal.write("received", arrival={"subject": "comment 4/IC_9"}, input={"comment": {"node_id": "IC_9", "body": "x"}})
    # One in each file, and a compressed one is left alone because it cannot be rewritten.
    (tmp_path / "blackboard.jsonl.2.gz").write_bytes(b"IC_9")
    assert journal.forget("IC_9") == 2
    for name in ("blackboard.jsonl", "blackboard.jsonl.1"):
        lines = [json.loads(line) for line in (tmp_path / name).read_text().splitlines()]
        assert [line["attributes"]["input"] for line in lines] == [{"removed": True}]
    assert (tmp_path / "blackboard.jsonl.2.gz").read_bytes() == b"IC_9"


def test_a_reply_with_no_text_of_the_blackboards_own_to_go_back_to_is_read_as_no_reply() -> None:
    ledger, board, number = to("failed")
    last = own(ledger, number)[-1]
    ledger.edits_by_hand(last.node_id, last.body.replace('"state":"failed"', '"state":"done"'))
    ledger.history[last.node_id] = [r for r in ledger.history[last.node_id] if r.editor != OWN]
    assert board._view(number).state != "done"


# ----- from the independent review ----------------------------------------------------------


def test_two_repairs_in_one_pass_take_two_numbers() -> None:
    ledger, board, number = to("failed")
    say(ledger, board, number, "/retry")
    for comment, reply in view(ledger, number).replies:
        if reply.run_id == "r-0001-01" and (reply.pin is not None or reply.outcome) and comment.node_id:
            ledger.deletes_by_hand(comment.node_id)
    board.trail.write(number, [])
    board._cohere(number)
    seqs = [r.event.seq for _, r in view(ledger, number).replies]
    assert len(seqs) == len(set(seqs))
    facts = view(ledger, number).runs["r-0001-01"]
    assert facts.launch is not None and facts.outcome == "failed"


def test_an_input_edited_after_it_was_answered_is_not_enacted_again_when_its_reply_is_deleted() -> None:
    ledger, board, number = to("launching")
    stop = ledger.says(number, "/stop")
    board.input(number, stop.node_id)
    stopped = own(ledger, number)[-1]
    say(ledger, board, number, "/retry")
    ledger._edit(stop.node_id, "/stop\n\n(typo fixed)", "a-researcher")  # its author, later than every reply
    ledger.deletes_by_hand(stopped.node_id)
    board.sweep(ledger.now() - LONG_AGO)
    assert view(ledger, number).state == "launching" and view(ledger, number).run_id == "r-0001-02"


def test_a_stale_input_stays_unenacted_while_its_repair_waits() -> None:
    ledger, board, number = to("launching")
    stop = ledger.says(number, "/stop")
    board.input(number, stop.node_id)
    stopped = own(ledger, number)[-1]
    say(ledger, board, number, "/retry")
    deleted(ledger, board, number, stopped.node_id)
    board._last_repair[(number, "reply-deleted", str(view(ledger, number).gaps[0]))] = ledger.now()
    board.sweep(ledger.now() - LONG_AGO)
    assert view(ledger, number).state == "launching" and view(ledger, number).gaps  # waits, and enacts nothing


def test_an_accepted_run_whose_reply_and_tag_were_both_deleted_is_done_again() -> None:
    ledger, board, number = to("done")
    repository = board.repository(number)
    pin = view(ledger, number).runs["r-0001-01"].acceptance
    deleted(ledger, board, number, own(ledger, number)[-1].node_id)
    ledger.repos[repository].tags.clear()
    ledger.job(repository, "r-0001-01", "completed", "success")
    board.sweep(ledger.now() - LONG_AGO)
    after = view(ledger, number)
    assert after.state == "done" and after.launches == 1
    assert after.runs["r-0001-01"].acceptance.commit == pin.commit
    assert ledger.repos[repository].tags == {pin.tag: pin.commit}
    assert "One pathway is reported" in own(ledger, number)[-1].body


def test_a_deleted_sent_back_reply_is_written_again_and_a_second_failure_is_final() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, **BAD)
    deleted(ledger, board, number, own(ledger, number)[-1].node_id)
    assert not view(ledger, number).sent_back
    board.sweep(ledger.now() - LONG_AGO)
    assert view(ledger, number).sent_back and view(ledger, number).state == "running"
    # And without that reply at all, the verdict in the repository still says it was sent back.
    deleted(ledger, board, number, own(ledger, number)[-1].node_id)
    push_result(ledger, board, number, **BAD)
    last = view(ledger, number).replies[-1][1]
    assert (view(ledger, number).state, last.cause) == ("failed", "result-rejected")


def test_an_answer_that_changes_only_the_manifest_is_checked() -> None:
    ledger, board, number = to("running")
    repository = board.repository(number)
    files = result_files(ledger, repository, "r-0001-01")
    manifest = files.pop("runs/r-0001-01/manifest.yaml")
    first = ledger.runner_writes(repository, files)
    board.pushed(repository, "refs/heads/main", first, list(files))
    assert view(ledger, number).sent_back  # manifest.missing
    board.sweep(ledger.now() - LONG_AGO)
    assert view(ledger, number).state == "running"  # nothing new: not judged again
    second = ledger.runner_writes(repository, {"runs/r-0001-01/manifest.yaml": manifest})
    board.pushed(repository, "refs/heads/main", second, ["runs/r-0001-01/manifest.yaml"])
    assert view(ledger, number).state == "done"


def test_a_repair_whose_statement_is_deleted_still_waits_its_turn() -> None:
    ledger, board, number = to("done")

    def launch_pins() -> list:
        return [c for c, r in view(ledger, number).replies if r.pin is not None and r.pin.purpose == "launch"]

    board.trail.write(number, [])
    board._cohere(number)
    assert len(launch_pins()) == 1  # written again
    deleted(ledger, board, number, launch_pins()[0].node_id)  # and the statement of the repair with it
    board._cohere(number)
    assert launch_pins() == []  # it waits, though nothing on the issue says a repair was made
    ledger.later(REPAIR_INTERVAL_S + 1)
    board._cohere(number)
    assert len(launch_pins()) == 1


def test_a_label_changed_by_hand_long_ago_is_not_blamed_for_a_write_cut_short() -> None:
    ledger, board, number = to("briefed")
    ledger.labels_by_hand(number, ("status:done",), actor="a-maintainer")
    board._cohere(number)  # put back, and said
    say(ledger, board, number, "/go")
    before = len(own(ledger, number))
    issue = ledger.issue(number)
    ledger.issues[number] = issue.__class__(**{**issue.__dict__, "labels": ("status:briefed",)})  # cut short
    board._cohere(number)
    assert ledger.issue(number).labels == ("status:launching",) and len(own(ledger, number)) == before


def test_the_journal_keeps_no_later_input_that_names_what_it_forgot(tmp_path) -> None:
    """GitHub answers a deletion with an event that carries the deleted text."""
    journal = Journal(tmp_path / "blackboard.jsonl")
    journal.write("received", input={"action": "created", "comment": {"node_id": "IC_9", "body": "x"}})
    assert journal.forget("IC_9") == 1
    journal.write("received", input={"action": "deleted", "comment": {"node_id": "IC_9", "body": "x"}})
    journal.write("received", input={"action": "created", "comment": {"node_id": "IC_10", "body": "y"}})
    lines = [json.loads(line) for line in (tmp_path / "blackboard.jsonl").read_text().splitlines()]
    assert [line["attributes"]["input"] == {"removed": True} for line in lines] == [True, True, False]


# ----- how much the timer's round reads ---------------------------------------------------------


def reads(ledger: MemoryLedger) -> list[int]:
    """Count each reading of an issue from here on."""
    seen: list[int] = []
    issue = ledger.issue

    def counted(number: int):
        seen.append(number)
        return issue(number)

    ledger.issue = counted  # type: ignore[method-assign]
    return seen


def test_an_issue_with_nothing_to_do_is_read_once_in_a_pass_and_not_at_all_in_the_next() -> None:
    ledger, board, number = to("done")
    ledger.later(CHECK_PINS_EVERY_S + 1)
    seen = reads(ledger)
    board.sweep(ledger.now() - LONG_AGO)
    # The first round also opens the issue that holds the mode, which is another issue with reads of its own.
    assert [n for n in seen if n == number] == [number]
    board.sweep(ledger.now() - LONG_AGO)
    assert [n for n in seen if n == number] == [number]  # nothing was written on it since
    # The mode's issue settles too: a pass after it was looked at once reads nothing at all.
    board.sweep(ledger.now() - LONG_AGO)
    settled = len(seen)
    board.sweep(ledger.now() - LONG_AGO)
    assert len(seen) == settled
    # Anything written on it brings the pass back, and the repair with it.
    ledger.labels_by_hand(number, ("status:failed",))
    board.sweep(ledger.now() - LONG_AGO)
    assert ledger.issue(number).labels == ("status:done",)


def test_a_repair_that_waited_its_turn_is_made_by_a_later_pass() -> None:
    ledger, board, number = to("failed")
    ledger.labels_by_hand(number, ("status:done",))
    board.sweep(ledger.now() - LONG_AGO)
    ledger.labels_by_hand(number, ("status:done",))
    board.sweep(ledger.now() - LONG_AGO)
    assert ledger.issue(number).labels == ("status:done",)  # it waits
    ledger.later(REPAIR_INTERVAL_S + 1)
    board.sweep(ledger.now() - LONG_AGO)  # nothing changed on the issue meanwhile, and the pass still comes
    assert ledger.issue(number).labels == ("status:failed",)


def test_a_run_in_progress_is_looked_at_in_every_pass() -> None:
    ledger, board, number = to("running")
    board.sweep(ledger.now() - LONG_AGO)
    repository = board.repository(number)
    ledger.runner_writes(repository, result_files(ledger, repository, "r-0001-01"))  # no webhook, no change to the issue
    board.sweep(ledger.now() - LONG_AGO)
    assert view(ledger, number).state == "done"


def test_one_handling_never_acts_on_an_issue_as_it_was_before_its_own_writes() -> None:
    ledger, board, number = to("briefed")
    say(ledger, board, number, "/go")
    seqs = [r.event.seq for _, r in view(ledger, number).replies]
    assert seqs == list(range(1, len(seqs) + 1)) and view(ledger, number).launch_pin is not None


def test_a_deleted_comment_of_the_blackboards_is_said_again_from_the_copy() -> None:
    """What step 5 gave up, given back. The copy keeps the reply, so the
    record never moved; the line a reader would have read is written again
    from it, shorter and at the end, which the line itself says."""
    ledger, board, number = to("running")
    before = own(ledger, number)
    gone = before[-1]
    ledger.deletes_by_hand(gone.node_id)
    assert len(own(ledger, number)) == len(before) - 1

    board._cohere(number)
    after = own(ledger, number)
    assert len(after) == len(before), "the line is back"
    assert markers.find(markers.REPLY, after[-1].body) is not None, "and reads as the reply it is"
    assert "written again" in after[-1].body, "and says that it is not where it was"
    assert view(ledger, number).state == "running", "the record never moved"

    # The copy now holds the new comment's id, so the rule is quiet: a reply
    # is said again once, not at every pass.
    board._cohere(number)
    assert len(own(ledger, number)) == len(after)


def test_a_reply_that_never_had_a_comment_is_not_said_again() -> None:
    """Progress has no comment by design (step 5). Nothing may read that as
    a comment someone deleted, or every pass would write the whole of a
    record's machinery onto the issue."""
    ledger, board, number = to("done")
    before = len(own(ledger, number))
    assert any(not said.node_id for said, _ in board.trail.replies(number)), "progress is held with no comment"
    board._cohere(number)
    assert len(own(ledger, number)) == before
