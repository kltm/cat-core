"""A run of a class that runs on a machine: the blackboard asks the
installation's own workflow for the machine and holds no cloud right."""
from __future__ import annotations

import yaml
from catcore.rules.blackboard import Blackboard

from .board import ORG, MemoryLedger, ask, brief
from .drive import RESEARCHER, SETTINGS, WITH_CLOUD, push_result, push_status, say, view

OPERATIONS = f"{ORG}/cat-operations"


def installation(settings=WITH_CLOUD, **changes: object) -> tuple[MemoryLedger, Blackboard]:
    """The example class runs on a machine first, and as a job where there is no cloud."""
    ledger = MemoryLedger()
    ledger.create_repository("cat-operations")
    definition = RESEARCHER.model_copy(update=changes)
    return ledger, Blackboard(ledger, settings, {"Researcher": definition}, now=ledger.now, sleep=lambda _: None)


def launched(ledger: MemoryLedger, board: Blackboard) -> int:
    number = ledger.opens("What is crotamine?")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number)))
    say(ledger, board, number, "/go")
    return number


def asked(ledger: MemoryLedger) -> list[tuple[str, str, str]]:
    return [(inputs["use"], inputs["run_id"], inputs["repository"])
            for repository, workflow, _, inputs in ledger.dispatches
            if (repository, workflow) == (OPERATIONS, "machines.yml")]


def test_a_run_on_a_machine_is_started_by_the_installations_workflow_and_its_machine_deleted_when_it_ends() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    repository = board.repository(number)
    assert view(ledger, number).state == "launching"
    # The machine was asked for once, for this run and its repository; nothing was started in the repository itself.
    assert asked(ledger) == [("create", "r-0001-01", repository)]
    assert ledger.read(repository, ".github/workflows/run.yml") is None and not ledger.runs(repository)
    envelope = yaml.safe_load(ledger.read(repository, "brief/r-0001-01/envelope.yaml"))
    assert envelope["runtime"] == "cloud-vm" and "service" not in envelope
    # The run reports and its Result is accepted, as on any runtime; then its machine is deleted.
    push_status(ledger, board, number)
    assert asked(ledger) == [("create", "r-0001-01", repository)]
    push_result(ledger, board, number)
    assert view(ledger, number).state == "done"
    assert asked(ledger) == [("create", "r-0001-01", repository), ("delete", "r-0001-01", "")]
    # Going over the same ground asks for nothing again: each use is asked once for a run.
    board.tick()
    assert board._machine("create", "r-0001-01", repository) is False
    assert board._machine("delete", "r-0001-01") is False
    assert len(asked(ledger)) == 2


def test_a_stop_deletes_the_machine() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    say(ledger, board, number, "/stop")
    assert view(ledger, number).state == "cancelled"
    assert [use for use, _, _ in asked(ledger)] == ["create", "delete"]


def test_a_run_started_again_gets_a_machine_of_its_own_and_the_first_ones_is_deleted() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    ledger.later(WITH_CLOUD.limits.run_time_s + 60)
    board.tick()
    after = view(ledger, number)
    assert (after.runs["r-0001-01"].outcome, after.run_id, after.automatic) == ("timed-out", "r-0001-02", True)
    repository = board.repository(number)
    assert sorted(asked(ledger)) == [("create", "r-0001-01", repository), ("create", "r-0001-02", repository),
                                     ("delete", "r-0001-01", "")]


def test_a_class_that_searches_the_web_says_so_when_its_machine_is_asked_for() -> None:
    ledger, board = installation(searches_the_web=True)
    launched(ledger, board)
    assert [inputs["search"] for _, _, _, inputs in ledger.dispatches] == ["yes"]
    ledger, board = installation()
    launched(ledger, board)
    assert [inputs["search"] for _, _, _, inputs in ledger.dispatches] == [""]


def test_with_no_cloud_a_class_runs_where_it_otherwise_can_and_one_that_cannot_is_refused() -> None:
    ledger, board = installation(SETTINGS)
    number = launched(ledger, board)
    repository = board.repository(number)
    assert asked(ledger) == [] and ledger.read(repository, ".github/workflows/run.yml") is not None
    assert yaml.safe_load(ledger.read(repository, "brief/r-0001-01/envelope.yaml"))["runtime"] == "actions-job"
    push_status(ledger, board, number)
    push_result(ledger, board, number)
    assert asked(ledger) == []

    ledger, board = installation(SETTINGS, runtimes=["cloud-vm"])
    number = ledger.opens("What is crotamine?")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number)))
    last = view(ledger, number).replies[-1][1]
    assert [check.name for check in last.failed_checks] == ["launch.no-runtime"] and asked(ledger) == []


def test_a_machine_that_could_not_be_asked_for_deletion_is_noted_and_nothing_else_stops() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    push_status(ledger, board, number)
    notes: list[tuple[str, dict]] = []
    board.note = lambda step, **fields: notes.append((step, fields))
    truly = ledger.dispatch

    def refuses(repository: str, workflow: str, ref: str, inputs: dict[str, str]) -> None:
        if inputs.get("use") == "delete":
            raise RuntimeError("the workflow could not be started")
        truly(repository, workflow, ref, inputs)

    ledger.dispatch = refuses  # type: ignore[method-assign]
    push_result(ledger, board, number)
    assert view(ledger, number).state == "done"
    assert ("machine-not-deleted", {"issue": number, "run_id": "r-0001-01", "error": "RuntimeError"}) in notes


def test_a_run_that_was_a_job_has_no_machine_to_delete_though_the_installation_has_a_cloud() -> None:
    ledger, board = installation(runtimes=["actions-job", "cloud-vm"])
    number = launched(ledger, board)
    push_status(ledger, board, number)
    push_result(ledger, board, number)
    assert view(ledger, number).state == "done" and asked(ledger) == []
