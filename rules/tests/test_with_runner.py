"""The blackboard and the runner's harness together, on a ledger in memory:
a launch, the run, its push, the verdict, and the runner's exit."""
from __future__ import annotations

from typing import Any

import yaml
from catcore.contracts import validate
from catcore.rules.blackboard import Blackboard
from catcore.runner import engines
from catcore.runner.harness import EXIT_NO_VERDICT, Run

from .board import MemoryLedger, ask, brief
from .drive import RESEARCHER, SETTINGS, say, view

PAGE = "Crotamine is a small basic polypeptide found in the venom of a South American rattlesnake. More follows."
URL = "https://example.org/crotamine"


class InItsRepository:
    """The harness's view of its repository: each commit it makes reaches
    the blackboard as a push, as GitHub's webhook would bring it."""

    def __init__(self, ledger: MemoryLedger, board: Blackboard, repository: str, *, deliver: bool = True) -> None:
        self.ledger, self.board, self.name, self.deliver = ledger, board, repository, deliver

    def read(self, path: str) -> bytes | None:
        return self.ledger.read(self.name, path)

    def commit(self, files: dict[str, bytes], message: str) -> str | None:
        commit = self.ledger.runner_writes(self.name, dict(files))
        if self.deliver:
            self.board.pushed(self.name, "refs/heads/main", commit, list(files))
        return commit

    def publish(self, record: dict[str, Any]) -> bool:
        path = f"status/{record['run_id']}.json"
        commit = self.ledger.runner_writes(self.name, {path: yaml.safe_dump(record)}, branch="run-status")
        self.board.pushed(self.name, "refs/heads/run-status", commit, [path])
        return True


def launched(engine: str, *, pages: list[str] | None = None, **options: Any):
    ledger = MemoryLedger()
    definition = RESEARCHER.model_copy(update={"engine": engine})
    board = Blackboard(ledger, SETTINGS, {"Researcher": definition}, now=ledger.now, sleep=lambda _: None)
    number = ledger.opens("What is crotamine?")
    board.input(number)
    limits = {"time_s": 600, "may_read": [URL] if pages is None else pages}
    say(ledger, board, number, ask("file_brief", brief=brief(number, limits=limits)))
    say(ledger, board, number, "/go")
    repository = InItsRepository(ledger, board, board.repository(number), **options)
    ticks = iter(range(0, 10_000_000, 5))
    run = Run(run_id="r-0001-01", repository=repository, publish=repository.publish,
              read_page=lambda ref: engines.Page(reference=ref, text=PAGE, read_at="2026-12-08T12:00:00Z"),
              sleep=lambda _: None, clock=lambda: next(ticks), poll_s=0)
    return ledger, board, number, run


def test_a_run_from_launch_to_an_accepted_result() -> None:
    ledger, board, number, run = launched("first-sentence")
    assert run.go() == 0
    after = view(ledger, number)
    assert after.state == "done"
    repository = board.repository(number)
    result = yaml.safe_load(ledger.read(repository, "runs/r-0001-01/result.yaml"))
    assert result["statements"][0]["receipts"][0]["quote"] in PAGE
    assert result["engine"] == "first-sentence" and result["image_digest"] == SETTINGS.core.image_digest
    manifest = yaml.safe_load(ledger.read(repository, "runs/r-0001-01/manifest.yaml"))
    assert {entry["role"] for entry in manifest["files"]} == {"result", "source", "log"}
    assert validate(ledger.read(repository, "blackboard/r-0001-01/acceptance.yaml"), kind="Acceptance").ok
    text = ledger.issue(number).comments[-1].body
    assert "its result was accepted" in text and "> Read 1 page(s)" in text
    # The runner said where it was as it went.
    status = yaml.safe_load(ledger.read(repository, "status/r-0001-01.json", "run-status"))
    assert (status["state"], status["phase"]) == ("finished", "done")


def test_a_result_sent_back_is_answered_once_and_then_accepted() -> None:
    ledger, _, number, run = launched("careless")
    assert run.go() == 0
    after = view(ledger, number)
    kinds = [reply.event.event_kind for _, reply in after.replies]
    assert kinds[-2:] == ["result-sent-back", "result-accepted"] and after.state == "done"
    assert any(entry["step"] == "sent-back" for entry in run.log)


def test_a_runner_that_cannot_do_the_work_says_so_and_ends_with_the_causes_code() -> None:
    ledger, _, number, run = launched("first-sentence", pages=[])
    assert run.go() == 15
    last = view(ledger, number).replies[-1][1]
    assert (last.outcome, last.cause) == ("failed", "setup")
    assert view(ledger, number).launches == 1


def test_a_cause_that_starting_again_can_fix_is_started_again_by_the_blackboard() -> None:
    ledger, _, number, run = launched("first-sentence")

    def unreachable(reference: str) -> engines.Page:
        raise engines.EngineFailure("service-error")

    run.read_page = unreachable
    assert run.go() == 13
    after = view(ledger, number)
    assert after.state == "launching" and after.run_id == "r-0001-02" and after.automatic


def test_a_runner_with_no_envelope_ends_as_not_set_up() -> None:
    ledger, _, number, run = launched("first-sentence")
    run.run_id = "r-0001-09"
    run.record["run_id"] = "r-0001-09"
    assert run.go() == 15
    assert view(ledger, number).state == "launching"


def test_no_verdict_within_the_runs_time() -> None:
    ledger, _, number, run = launched("first-sentence", deliver=False)
    assert run.go() == EXIT_NO_VERDICT
    assert view(ledger, number).state in ("launching", "running")


def test_a_result_sent_back_and_not_mended_is_recorded_as_failed_with_its_checks() -> None:
    ledger, _, number, run = launched("stubborn")
    from catcore.runner.harness import EXIT_REJECTED

    assert run.go() == EXIT_REJECTED
    after = view(ledger, number)
    last = after.replies[-1][1]
    assert (after.state, last.outcome, last.cause) == ("failed", "failed", "result-rejected")
    assert [c.name for c in last.failed_checks] == ["result.finding-without-receipt"]
    assert after.launches == 1
