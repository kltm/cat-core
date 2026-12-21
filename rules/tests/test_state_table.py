"""Every input in every state: each cell of the state table is exercised,
and none ends outside the table."""
from __future__ import annotations

import pytest
from catcore.contracts import causes, model, states

from .drive import BAD, corrected_to, give, make, push_result, say, to, view

STATES = [state.value for state in model.RequestState]


def one_status_label(ledger, number: int) -> str:
    labels = [label for label in ledger.issue(number).labels if label.startswith("status:")]
    assert len(labels) == 1, labels
    return labels[0].removeprefix("status:")


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("given", states.INPUTS)
def test_each_cell(state: str, given: str) -> None:
    ledger, board, number = to(state)
    before = view(ledger, number)
    replies_before = len(before.replies)
    cell = states.cell(state, given)

    give(ledger, board, number, given)
    after = view(ledger, number)
    last = after.replies[-1][1]

    # Wherever it ends, it is a state of the table, and the label says so.
    assert after.state in STATES
    assert one_status_label(ledger, number) == after.state

    if cell.effect == "refuse":
        assert after.state == state and not last.enacted
        assert [c.name for c in last.failed_checks] == [cell.check]
    elif cell.effect == "ignore":
        assert after.state == state and not last.enacted
        assert [c.name for c in last.failed_checks] == ["result.no-run"]
    elif cell.effect == "none":
        assert after.state == state
        assert all(reply.enacted for _, reply in after.replies[replies_before:])
    elif cell.effect == "correct":
        assert after.state == corrected_to(state) and last.correction.was == state
        assert before.replies[-1][1] is not None and len(after.replies) == replies_before + 1  # the first record stays
    elif cell.effect == "keep" and given == "give":
        assert after.state == state and before.kept is None and [one.name for one in after.kept.files] == ["brief.md"]
    elif cell.effect == "keep":
        assert after.state == state and after.brief_source != before.brief_source
    elif cell.effect == "check":
        assert after.state == states.CHECKED["passes"].to and last.outcome == "done"
    elif cell.retried:
        # A silence the blackboard answers by starting the run again itself,
        # as many times as the cause allows. A run that was launched and
        # never reported failed at the machine and not at the work, so it is
        # tried more than once: six of cat's first eleven meetings were
        # called because one would not start twice (2026-12-20).
        assert after.state == "launching" and after.automatic and after.launches == before.launches + 1
        ended = after.replies[-3][1]
        assert ended.event.event_kind == "run-ended-without-result" and ended.outcome == "failed"
        if cell.cause:
            assert ended.cause == cell.cause
        # How many launches in all is the recorded cause's, and the running
        # row diagnoses each silence afresh, so it is not one number here.
        # What holds for every cell is that it is more than one and that it
        # ends: an endless retry would be worse than the meetings it replaces.
        most = max(causes.LAUNCHES.values())
        at, rounds = after, 0
        while at.state in states.IN_PROGRESS and rounds <= most:
            give(ledger, board, number, "silent")
            at = view(ledger, number)
            rounds += 1
        assert at.state == "failed" and causes.LAUNCHES_DEFAULT <= at.launches <= most
    else:
        assert cell.effect == "move" and after.state == cell.to


def test_the_table_has_a_cell_for_every_state_and_input() -> None:
    assert set(states.TABLE) == set(STATES)
    for row in states.TABLE.values():
        assert set(row) == set(states.INPUTS)


# ----- what checking a pushed Result gives ------------------------------------


def test_checked_passes() -> None:
    ledger, _board, number = to("done")
    last = view(ledger, number).replies[-1][1]
    assert (last.event.event_kind, last.outcome, last.pin.purpose) == ("result-accepted", "done", "acceptance")


def test_checked_fails_first_then_fails_again() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, **BAD)
    first = view(ledger, number)
    assert (first.state, first.sent_back) == ("running", True)
    assert first.replies[-1][1].event.event_kind == "result-sent-back"
    push_result(ledger, board, number, **BAD)
    second = view(ledger, number)
    last = second.replies[-1][1]
    assert (second.state, last.outcome, last.cause) == ("failed", "failed", "result-rejected")
    assert "result.finding-without-receipt" in [c.name for c in last.failed_checks]
    # A rejected result is not started again by the blackboard.
    assert second.launches == 1


def test_checked_fails_first_then_passes() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, **BAD)
    push_result(ledger, board, number)
    assert view(ledger, number).state == "done"


def test_checked_no_answer_after_it_was_sent_back() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, **BAD)
    ledger.later(700)
    board.tick()
    after = view(ledger, number)
    last = after.replies[-1][1]
    assert (after.state, last.cause) == ("failed", "result-rejected") and after.launches == 1


def test_checked_hazard() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, summary="The participant's number is 000-12-3456.")
    after = view(ledger, number)
    last = after.replies[-1][1]
    assert (after.state, last.outcome, last.cause, after.contained) == ("failed", "failed", "contained", True)
    assert "contained" in ledger.issue(number).labels
    # The reply names the check and the place, and never the content.
    assert "000-12-3456" not in ledger.issue(number).comments[-1].body
    assert after.launches == 1


def test_a_class_that_cannot_answer_fails_at_the_first_failed_check() -> None:
    from catcore.rules.blackboard import Blackboard

    from .board import MemoryLedger, ask, brief
    from .drive import RESEARCHER, SETTINGS, push_status

    ledger = MemoryLedger()
    cannot = RESEARCHER.model_copy(update={"can_answer_sent_back": False})
    board = Blackboard(ledger, SETTINGS, {"Researcher": cannot}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None)
    number = ledger.opens("A question")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number)))
    say(ledger, board, number, "/go")
    push_status(ledger, board, number)
    push_result(ledger, board, number, **BAD)
    assert view(ledger, number).state == "failed"


def test_make_is_a_fresh_ledger() -> None:
    ledger, _ = make()
    assert ledger.issues == {}


def test_a_quotation_that_is_not_in_its_source_is_a_failed_check() -> None:
    ledger, board, number = to("running")
    repository = board.repository(number)
    from .board import result_files

    files = result_files(ledger, repository, "r-0001-01")
    files["runs/r-0001-01/result.yaml"] = files["runs/r-0001-01/result.yaml"].replace(
        "selectively inhibits Kv1.3 channels", "cures every known disease")
    commit = ledger.runner_writes(repository, files)
    board.pushed(repository, "refs/heads/main", commit, list(files))
    last = view(ledger, number).replies[-1][1]
    assert last.event.event_kind == "result-sent-back"
    names = [c.name for c in last.failed_checks]
    assert "receipt.quote-not-in-source" in names
