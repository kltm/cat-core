"""The times a person waited, read from the ledger."""
from __future__ import annotations

from catcore.rules import measure

from .drive import BAD, push_result, to, view


def test_each_step_of_an_accepted_request_is_measured() -> None:
    ledger, _, number = to("done")
    names = [name for name, _ in measure.steps(ledger, view(ledger, number))]
    assert names == [
        "a request, to its filing",
        "a Brief, to its acceptance",
        "a go-ahead, to the launch's record",
        "a launch's record, to the runner being handed over",
        "the runner handed over, to its first report",
        "a pushed Result, to its verdict",
    ]
    assert all(seconds >= 0 for _, seconds in measure.steps(ledger, view(ledger, number)))


def test_a_result_sent_back_is_measured_twice_and_the_table_counts() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, **BAD)
    push_result(ledger, board, number)
    rows = {name: count for name, count, _, _ in measure.table(measure.steps(ledger, view(ledger, number)))}
    assert rows["a pushed Result, to its verdict"] == 2


def test_a_job_is_billed_by_the_whole_minute() -> None:
    ledger, board, number = to("done")
    repository = board.repository(number)
    ledger.job(repository, "r-0001-01", "completed", "success")
    (job,) = measure.jobs(ledger, repository)
    assert (job.run_id, job.seconds, job.billed_minutes) == ("r-0001-01", 66.0, 2)
