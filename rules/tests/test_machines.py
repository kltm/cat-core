"""A run of a class that runs on a machine: the blackboard asks the
installation's own workflow for the machine and holds no cloud right."""
from __future__ import annotations

from typing import Any

import pytest
import yaml
from catcore.rules.blackboard import (
    LOOK_EVERY_S,
    PAST_ITS_TIME_S,
    SWEEP_AFTER_FAILURE_S,
    SWEEP_EVERY_S,
    Blackboard,
)

from .board import ORG, MemoryLedger, ask, brief, status_file
from .drive import RESEARCHER, SETTINGS, WITH_CLOUD, push_result, push_status, say, view

OPERATIONS = f"{ORG}/cat-operations"


def installation(settings=WITH_CLOUD, **changes: object) -> tuple[MemoryLedger, Blackboard]:
    """The example class runs on a machine first, and as a job where there is no cloud."""
    ledger = MemoryLedger()
    ledger.create_repository("cat-operations")
    definition = RESEARCHER.model_copy(update=changes)
    return ledger, Blackboard(ledger, settings, {"Researcher": definition}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None)


def again(ledger: MemoryLedger, settings=WITH_CLOUD) -> Blackboard:
    """The service started again: it remembers nothing it did not write down."""
    return Blackboard(ledger, settings, {"Researcher": RESEARCHER}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None)


def launched(ledger: MemoryLedger, board: Blackboard) -> int:
    number = ledger.opens("What is crotamine?")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number)))
    say(ledger, board, number, "/go")
    return number


def asked(ledger: MemoryLedger, *uses: str) -> list[tuple[str, str]]:
    """What the machines' workflow was asked for, in order: machines made and deleted, or the uses named."""
    return [(inputs["use"], inputs["run_id"])
            for repository, workflow, _, inputs in ledger.dispatches
            if (repository, workflow) == (OPERATIONS, "machines.yml")
            and inputs["use"] in (uses or ("create", "delete"))]


def ends(ledger: MemoryLedger, use: str, run_id: str = "", /, conclusion: str = "success",
         **report: Any) -> None:
    """The newest use like this one that is under way completes, and leaves its report."""
    name = f"{use} {run_id}".strip()
    run = next(run for run in ledger.runs(OPERATIONS) if run.name == name and run.status != "completed")
    said = None
    if report or conclusion == "success":
        said = {"use": use, **({"run_id": run_id, "machine": f"cat-o4242-{run_id}"} if run_id else {}), **report}
    ledger.ends(OPERATIONS, run.id, conclusion, said)


def machine(run_id: str, **more: Any) -> dict[str, Any]:
    return {"name": f"cat-o4242-{run_id}", "run_id": run_id, "power": "running", **more}


def test_a_run_on_a_machine_is_started_by_the_installations_workflow_and_its_machine_deleted_when_it_ends() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    repository = board.repository(number)
    assert view(ledger, number).state == "launching"
    # The machine was asked for once, by the run's id alone: the workflow names the machine and the
    # request's repository itself. Nothing was started in the repository.
    assert asked(ledger) == [("create", "r-0001-01")]
    assert set(ledger.dispatches[-1][3]) == {"use", "run_id", "search"}
    assert ledger.read(repository, ".github/workflows/run.yml") is None and not ledger.runs(repository)
    envelope = yaml.safe_load(ledger.read(repository, "brief/r-0001-01/envelope.yaml"))
    assert envelope["runtime"] == "cloud-vm" and "service" not in envelope
    # The run reports and its Result is accepted, as on any runtime; then its machine is deleted.
    push_status(ledger, board, number)
    assert asked(ledger) == [("create", "r-0001-01")]
    push_result(ledger, board, number)
    assert view(ledger, number).state == "done"
    assert asked(ledger) == [("create", "r-0001-01"), ("delete", "r-0001-01")]
    # Going over the same ground asks for nothing again: each is asked once for a run.
    board.tick()
    assert board._machine("create", "r-0001-01") is False
    assert board._machine("delete", "r-0001-01") is False
    assert len(asked(ledger)) == 2


def test_a_use_asked_a_moment_ago_is_remembered_though_it_is_not_listed_yet() -> None:
    ledger, board = installation()
    assert board._machine("delete", "r-0009-01") is True
    ledger.repos[OPERATIONS].runs.clear()
    assert board._machine("delete", "r-0009-01") is False
    # One that is under way is never asked for beside itself, whenever it was asked.
    ledger, board = installation()
    assert board._machine("look", "r-0009-01") is True
    ledger.later(LOOK_EVERY_S * 2)
    assert again(ledger)._machine("look", "r-0009-01", since=ledger.now()) is False
    ends(ledger, "look", "r-0009-01", found=True)
    assert again(ledger)._machine("look", "r-0009-01", since=ledger.now()) is True


def test_a_stop_deletes_the_machine() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    say(ledger, board, number, "/stop")
    assert view(ledger, number).state == "cancelled"
    assert [use for use, _ in asked(ledger)] == ["create", "delete"]


def test_a_run_stopped_before_its_launch_was_pinned_has_its_machine_deleted() -> None:
    ledger, board = installation()
    truly = board._say

    def stops_at_the_pin(view_, kind, **fields):  # type: ignore[no-untyped-def]
        if fields.get("pin") is not None:
            raise RuntimeError("the service stopped here")
        return truly(view_, kind, **fields)

    board._say = stops_at_the_pin  # type: ignore[method-assign]
    with pytest.raises(RuntimeError):
        launched(ledger, board)
    assert asked(ledger) == [("create", "r-0001-01")] and view(ledger, 1).launch_pin is None
    board = again(ledger)
    say(ledger, board, 1, "/stop")
    assert view(ledger, 1).state == "cancelled"
    assert asked(ledger) == [("create", "r-0001-01"), ("delete", "r-0001-01")]


def test_a_run_started_again_gets_a_machine_of_its_own_and_the_first_ones_is_deleted_first() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    ledger.later(WITH_CLOUD.limits.run_time_s + 60)
    board.tick()
    after = view(ledger, number)
    assert (after.runs["r-0001-01"].outcome, after.run_id, after.automatic) == ("timed-out", "r-0001-02", True)
    assert asked(ledger) == [("create", "r-0001-01"), ("delete", "r-0001-01"), ("create", "r-0001-02")]


def test_the_first_machines_deletion_is_asked_though_the_next_run_cannot_be_started() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    truly = ledger.dispatch

    def refuses(repository: str, workflow: str, ref: str, inputs: dict[str, str]) -> None:
        if inputs.get("use") == "create":
            raise RuntimeError("the workflow could not be started")
        truly(repository, workflow, ref, inputs)

    ledger.dispatch = refuses  # type: ignore[method-assign]
    ledger.later(WITH_CLOUD.limits.run_time_s + 60)
    board.tick()
    assert view(ledger, number).runs["r-0001-01"].outcome == "timed-out"
    assert asked(ledger) == [("create", "r-0001-01"), ("delete", "r-0001-01")]


def test_a_handling_that_fails_after_a_run_ended_still_asks_for_the_machines_deletion() -> None:
    ledger, board = installation()
    number = launched(ledger, board)

    def fails() -> None:
        raise RuntimeError("a part could not be told")

    board._tell_wholes = fails  # type: ignore[method-assign]
    with pytest.raises(RuntimeError):
        say(ledger, board, number, "/stop")
    assert view(ledger, number).state == "cancelled"
    assert asked(ledger) == [("create", "r-0001-01"), ("delete", "r-0001-01")]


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
    board.tick()
    assert asked(ledger) == [] and asked(ledger, "list") == []

    ledger, board = installation(SETTINGS, runtimes=["cloud-vm"])
    number = ledger.opens("What is crotamine?")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number)))
    last = view(ledger, number).replies[-1][1]
    assert [check.name for check in last.failed_checks] == ["launch.no-runtime"] and asked(ledger) == []


def test_a_run_that_was_a_job_has_no_machine_to_delete_and_no_list_is_asked_for() -> None:
    ledger, board = installation(runtimes=["actions-job", "cloud-vm"])
    number = launched(ledger, board)
    push_status(ledger, board, number)
    push_result(ledger, board, number)
    ledger.later(SWEEP_EVERY_S * 3)
    board.tick()
    assert view(ledger, number).state == "done" and asked(ledger) == [] and asked(ledger, "list") == []


# ----- the sweep ------------------------------------------------------------------


def test_a_machine_that_could_not_be_asked_for_deletion_is_noted_and_the_sweep_has_it_deleted() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    push_status(ledger, board, number)
    notes: list[tuple[str, dict]] = []
    board.note = lambda step, **fields: notes.append((step, fields))
    truly = ledger.dispatch
    refusing = [True]

    def refuses(repository: str, workflow: str, ref: str, inputs: dict[str, str]) -> None:
        if inputs.get("use") == "delete" and refusing[0]:
            raise RuntimeError("the workflow could not be started")
        truly(repository, workflow, ref, inputs)

    ledger.dispatch = refuses  # type: ignore[method-assign]
    push_result(ledger, board, number)
    assert view(ledger, number).state == "done"
    assert ("machine-not-deleted", {"issue": number, "run_id": "r-0001-01", "error": "RuntimeError"}) in notes
    assert asked(ledger) == [("create", "r-0001-01")]
    # A machine was asked for and no list has been made since: one is asked for at the timer's next round.
    refusing[0] = False
    board.tick()
    assert asked(ledger, "list") == [("list", "")]
    board.tick()
    assert len(asked(ledger, "list")) == 1
    # The list names the machine, and no run in progress accounts for it.
    ends(ledger, "list", machines=[machine("r-0001-01")])
    board.tick()
    assert asked(ledger) == [("create", "r-0001-01"), ("delete", "r-0001-01")]
    assert ("machine-swept", {"run_id": "r-0001-01"}) in notes
    # The list is acted on once.
    board.tick()
    assert len(asked(ledger)) == 2


def test_the_sweep_leaves_the_machine_of_a_run_in_progress_and_lists_while_any_is_left() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    push_status(ledger, board, number)
    board.tick()
    ends(ledger, "list", machines=[machine("r-0001-01")])
    board.tick()
    assert asked(ledger) == [("create", "r-0001-01")]
    # A machine is left, so another list is asked for, and not before its time.
    ledger.later(SWEEP_EVERY_S - 60)
    board.tick()
    assert len(asked(ledger, "list")) == 1
    ledger.later(120)
    board.tick()
    assert len(asked(ledger, "list")) == 2
    # The run ends while that list is being made, and its machine's deletion is asked for then; it does
    # not take. The list still names the machine: its deletion is not asked for a second time by this list.
    push_result(ledger, board, number)
    assert asked(ledger) == [("create", "r-0001-01"), ("delete", "r-0001-01")]
    ends(ledger, "delete", "r-0001-01", conclusion="failure")
    ends(ledger, "list", machines=[machine("r-0001-01")])
    ledger.later(60)
    board.tick()
    assert len(asked(ledger)) == 2
    # Half an hour on it is listed still, and its deletion is asked for again.
    ledger.later(SWEEP_EVERY_S + 60)
    board.tick()
    ends(ledger, "list", machines=[machine("r-0001-01")])
    board.tick()
    assert asked(ledger)[2:] == [("delete", "r-0001-01")]
    # Once a list names no machine, and nothing was asked for since, no more lists are asked for.
    ends(ledger, "delete", "r-0001-01", found=True)
    ledger.later(SWEEP_EVERY_S + 60)
    board.tick()
    ends(ledger, "list", machines=[])
    lists = len(asked(ledger, "list"))
    for _ in range(3):
        ledger.later(SWEEP_EVERY_S + 60)
        board.tick()
    assert len(asked(ledger, "list")) == lists and len(asked(ledger)) == 3
    # The service started again acts on the newest list once more, and asks for nothing because of it.
    again(ledger).tick()
    assert len(asked(ledger, "list")) == lists and len(asked(ledger)) == 3
    # A machine asked for since that list is reason for another.
    second = launched(ledger, board)
    assert asked(ledger)[3:] == [("create", f"r-{second:04d}-01")]
    board.tick()
    assert len(asked(ledger, "list")) == lists + 1


def test_a_deletion_asked_for_shortly_before_a_list_is_not_asked_for_again_by_it() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    push_status(ledger, board, number)
    push_result(ledger, board, number)
    ends(ledger, "delete", "r-0001-01", found=True)
    # The list is asked for five minutes after the deletion was, and the machine is on it still.
    ledger.later(300)
    board.tick()
    ends(ledger, "list", machines=[machine("r-0001-01")])
    ledger.later(60)
    board.tick()
    assert asked(ledger) == [("create", "r-0001-01"), ("delete", "r-0001-01")]
    # One asked for longer before the list than that is asked for again.
    ledger.later(SWEEP_EVERY_S)
    board.tick()
    ends(ledger, "list", machines=[machine("r-0001-01")])
    board.tick()
    assert asked(ledger)[2:] == [("delete", "r-0001-01")]


def test_the_sweep_deletes_a_machine_no_record_accounts_for_and_only_such() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    push_status(ledger, board, number)
    notes: list[tuple[str, dict]] = []
    board.note = lambda step, **fields: notes.append((step, fields))
    # A request whose repository is there and whose issue is not, and one whose issue cannot be read.
    ledger.create_repository("r-0007")
    ledger.create_repository("r-0009")
    truly = ledger.issue

    def unreadable(asked_for: int):  # type: ignore[no-untyped-def]
        if asked_for == 9:
            raise RuntimeError("not reachable")
        return truly(asked_for)

    ledger.issue = unreadable  # type: ignore[method-assign]
    board.tick()
    listed = [
        machine("r-0001-01"),                          # the run in progress
        machine("r-0001-00"),                          # a run this request never had
        machine("r-0005-01"),                          # a request with no repository
        machine("r-0007-01"),                          # a request the ledger does not have
        machine("r-0009-01"),                          # a request that cannot be read, its machine's age not known
        machine("r-0009-02", created_at="2026-12-01T00:00:00Z"),  # the same, and older than any run may be
        machine("r-0005-02") | {"name": "cat-o4242-r-0008-01"},  # a name that is not its run's
    ]
    ends(ledger, "list", machines=listed)
    board.tick()
    assert sorted(asked(ledger, "delete")) == [("delete", "r-0001-00"), ("delete", "r-0005-01"),
                                               ("delete", "r-0007-01"), ("delete", "r-0009-02")]
    assert [fields["run_id"] for step, fields in notes if step == "machine-not-swept"] == ["r-0009-01"]
    assert view(ledger, number).state == "running"
    # The list is acted on once: the timer's next rounds read no request because of it.
    ledger.later(60)
    board.tick()
    board.tick()
    assert [fields["run_id"] for step, fields in notes if step == "machine-not-swept"] == ["r-0009-01"]
    # A machine whose request stays unreadable, and whose age is not known, is not kept for ever: it is
    # given as long as a run may take from the first time, and then deleted.
    waited = 0
    while waited <= WITH_CLOUD.limits.run_time_s + PAST_ITS_TIME_S:
        assert ("delete", "r-0009-01") not in asked(ledger)
        ledger.later(SWEEP_EVERY_S + 60)
        waited += SWEEP_EVERY_S + 60
        board.tick()
        ends(ledger, "list", machines=[machine("r-0009-01")])
        board.tick()
    assert ("delete", "r-0009-01") in asked(ledger)
    assert ("machine-swept", {"run_id": "r-0009-01", "not_read": "RuntimeError"}) in notes
    # Once its request can be read, the first time it could not is forgotten.
    assert "r-0009-01" in board._not_read_since
    ledger.issue = truly  # type: ignore[method-assign]
    while len(ledger.issues) < 9:
        ledger.opens("another request")
    for run in ledger.runs(OPERATIONS, "machines.yml"):
        if run.status != "completed":
            ledger.ends(OPERATIONS, run.id)
    ledger.later(SWEEP_EVERY_S + 60)
    board.tick()
    ends(ledger, "list", machines=[machine("r-0009-01")])
    board.tick()
    assert "r-0009-01" not in board._not_read_since


def test_a_machine_older_than_any_run_may_be_is_no_runs_whatever_its_request_says() -> None:
    ledger, board = installation()
    launched(ledger, board)
    made = ledger.now()
    assert board._accounted_for("r-0001-01", made) is True and board._accounted_for("r-0001-01", None) is True
    # The request still says the run is in progress: the timer has not come round.
    ledger.later(WITH_CLOUD.limits.run_time_s + PAST_ITS_TIME_S - 60)
    assert board._accounted_for("r-0001-01", made) is True
    ledger.later(120)
    assert board._accounted_for("r-0001-01", made) is False and board._accounted_for("r-0001-01", None) is True
    # A time the cloud gave with no zone is read as the cloud writes it.
    assert board._accounted_for("r-0001-01", made.replace(tzinfo=None)) is False


def test_a_list_that_could_not_be_made_or_read_is_asked_for_again_much_later() -> None:
    ledger, board = installation()
    launched(ledger, board)
    board.tick()
    # A list that failed is not acted on, whatever it left.
    ends(ledger, "list", conclusion="failure", machines=[machine("r-0005-01")])
    ledger.later(SWEEP_EVERY_S + 60)
    board.tick()
    assert len(asked(ledger, "list")) == 1 and ("delete", "r-0005-01") not in asked(ledger)
    ledger.later(SWEEP_AFTER_FAILURE_S)
    board.tick()
    assert len(asked(ledger, "list")) == 2
    # One that ended well and left nothing that is a list's report is the same.
    ends(ledger, "list", use="look")
    ledger.later(SWEEP_EVERY_S + 60)
    board.tick()
    assert len(asked(ledger, "list")) == 2
    # A list whose report cannot be fetched is one that could not be read: noted, and asked for again much later.
    ledger.later(SWEEP_AFTER_FAILURE_S)
    board.tick()
    assert len(asked(ledger, "list")) == 3
    ends(ledger, "list", machines=[])
    noted: list[tuple[str, dict]] = []
    board.note = lambda step, **fields: noted.append((step, fields))
    truly = ledger.left_by

    def unfetchable(repository: str, run: int, artifact: str, name: str) -> bytes | None:
        raise RuntimeError("HTTP 415")

    ledger.left_by = unfetchable  # type: ignore[method-assign]
    ledger.later(SWEEP_EVERY_S + 60)
    board.tick()
    assert ("list-not-read", {"error": "RuntimeError", "detail": "HTTP 415"}) in noted
    assert not [step for step, _ in noted if step == "sweep-failed"] and len(asked(ledger, "list")) == 3
    ledger.later(SWEEP_AFTER_FAILURE_S)
    board.tick()
    assert len(asked(ledger, "list")) == 4
    ledger.left_by = truly  # type: ignore[method-assign]
    ends(ledger, "list", machines=[])
    # The timer's round goes on though the sweep cannot be made.
    notes: list[tuple[str, dict]] = []
    board.note = lambda step, **fields: notes.append((step, fields))

    def fails(repository: str, workflow: str | None = None) -> list:
        raise RuntimeError("not reachable")

    ledger.runs = fails  # type: ignore[method-assign]
    board.tick()
    assert [fields["error"] for step, fields in notes if step == "sweep-failed"] == ["RuntimeError"]


# ----- a machine that went quiet ----------------------------------------------------


def running(ledger: MemoryLedger, board: Blackboard) -> int:
    number = launched(ledger, board)
    push_status(ledger, board, number)
    assert view(ledger, number).state == "running"
    return number


def test_a_run_on_a_machine_that_says_nothing_is_looked_into_and_ended_when_its_process_is_gone() -> None:
    ledger, board = installation()
    number = running(ledger, board)
    silent = WITH_CLOUD.limits.silent_after_s
    # Not while its last word is new.
    ledger.later(silent - 60)
    board.tick()
    assert asked(ledger, "look") == []
    ledger.later(120)
    board.tick()
    assert asked(ledger, "look") == [("look", "r-0001-01")]
    # While the look is under way nothing more is asked, and nothing is decided.
    board.tick()
    assert len(asked(ledger, "look")) == 1 and view(ledger, number).state == "running"
    # The machine is there and the run's process is alive: the run goes on, and is looked into again in time.
    ends(ledger, "look", "r-0001-01", found=True, power="running", script_alive=True, start_state="running")
    ledger.later(60)
    board.tick()
    assert len(asked(ledger, "look")) == 1 and view(ledger, number).state == "running"
    ledger.later(LOOK_EVERY_S + 60)
    board.tick()
    assert len(asked(ledger, "look")) == 2
    # The process is gone and no Result came: the run is ended, its machine deleted, and it is started again once.
    ends(ledger, "look", "r-0001-01", found=True, power="running", script_alive=False, start_state="done")
    board.tick()
    after = view(ledger, number)
    assert (after.runs["r-0001-01"].outcome, after.runs["r-0001-01"].cause) == ("failed", "not-recorded")
    assert (after.run_id, after.automatic, after.state) == ("r-0001-02", True, "launching")
    assert asked(ledger) == [("create", "r-0001-01"), ("delete", "r-0001-01"), ("create", "r-0001-02")]


@pytest.mark.parametrize("found", [
    {"found": False},
    {"found": True, "power": "stopped"},
    {"found": True, "power": "deallocated", "script_alive": True},
])
def test_a_machine_that_is_gone_or_stopped_ends_its_run(found: dict[str, Any]) -> None:
    ledger, board = installation()
    number = running(ledger, board)
    ledger.later(WITH_CLOUD.limits.silent_after_s + 60)
    board.tick()
    ends(ledger, "look", "r-0001-01", **found)
    board.tick()
    assert view(ledger, number).runs["r-0001-01"].cause == "not-recorded"


@pytest.mark.parametrize("found", [
    {"found": True, "power": "running"},                           # the look could not be made inside
    {"found": True, "power": "unknown", "script_alive": True},
    {"conclusion": "failure"},                                     # the look itself failed
    {"conclusion": "failure", "found": False},                     # and whatever a failed one left
    {"use": "delete", "found": False},                             # not a look's report
])
def test_a_look_that_does_not_say_the_process_is_gone_ends_nothing(found: dict[str, Any]) -> None:
    ledger, board = installation()
    number = running(ledger, board)
    ledger.later(WITH_CLOUD.limits.silent_after_s + 60)
    board.tick()
    ends(ledger, "look", "r-0001-01", **found)
    board.tick()
    assert view(ledger, number).state == "running" and view(ledger, number).run_id == "r-0001-01"


def test_a_look_made_before_the_runs_last_word_decides_nothing_and_one_for_another_run_neither() -> None:
    ledger, board = installation()
    number = running(ledger, board)
    ledger.later(WITH_CLOUD.limits.silent_after_s + 60)
    board.tick()
    ends(ledger, "look", "r-0001-01", found=True, power="running", script_alive=False)
    # The run's status is written after the look was asked for: the run is alive.
    ledger.later(30)
    repository = board.repository(number)
    ledger.runner_writes(repository, status_file("r-0001-01", at=ledger.now().strftime("%Y-%m-%dT%H:%M:%SZ")),
                         branch="run-status")
    board.tick()
    assert view(ledger, number).state == "running" and len(asked(ledger, "look")) == 1
    # A status that names another run is not this run's word.
    ledger.later(60)
    other = status_file("r-0002-01", at=ledger.now().strftime("%Y-%m-%dT%H:%M:%SZ"))
    ledger.runner_writes(repository, {"status/r-0001-01.json": other["status/r-0002-01.json"]}, branch="run-status")
    assert board._status_at(view(ledger, number)) is None
    written = ledger.now()
    ledger.runner_writes(repository, status_file("r-0001-01", at=written.strftime("%Y-%m-%dT%H:%M:%SZ")),
                         branch="run-status")
    assert board._status_at(view(ledger, number)) == written
    # A report that names another run is not this run's.
    ledger.later(WITH_CLOUD.limits.silent_after_s + LOOK_EVERY_S)
    board.tick()
    assert len(asked(ledger, "look")) == 2
    ends(ledger, "look", "r-0001-01", found=False, run_id="r-0002-01", machine="cat-o4242-r-0002-01")
    board.tick()
    assert view(ledger, number).state == "running"


def test_a_run_that_is_a_job_is_never_looked_into() -> None:
    ledger, board = installation(runtimes=["actions-job", "cloud-vm"])
    number = launched(ledger, board)
    push_status(ledger, board, number)
    ledger.later(WITH_CLOUD.limits.silent_after_s * 2)
    board.tick()
    assert asked(ledger, "look") == [] and view(ledger, number).state == "running"
    # Nor when its job is not among the runs GitHub lists.
    ledger.repos[board.repository(number)].runs.clear()
    board.tick()
    assert asked(ledger, "look") == [] and view(ledger, number).state == "running"

def test_a_look_that_finds_the_machine_still_starting_ends_nothing() -> None:
    ledger, board = installation()
    number = running(ledger, board)
    ledger.later(WITH_CLOUD.limits.silent_after_s + 60)
    board.tick()
    # The run's process is not there and the machine's own start is not over.
    ends(ledger, "look", "r-0001-01", found=True, power="running", script_alive=False, start_state="running")
    ledger.later(60)
    board.tick()
    assert view(ledger, number).state == "running" and view(ledger, number).run_id == "r-0001-01"


def test_a_machine_that_is_slow_to_start_is_given_time_and_one_that_is_gone_is_given_none() -> None:
    silent = WITH_CLOUD.limits.silent_after_s
    # Still starting, as a look finds: the run is not ended for its silence.
    ledger, board = installation()
    number = launched(ledger, board)
    ledger.later(silent + 60)
    board.tick()
    assert view(ledger, number).state == "launching" and asked(ledger, "look") == [("look", "r-0001-01")]
    ends(ledger, "look", "r-0001-01", found=True, power="running", script_alive=False, start_state="running")
    ledger.later(silent * 2)
    board.tick()
    assert view(ledger, number).state == "launching" and view(ledger, number).run_id == "r-0001-01"
    assert len(asked(ledger, "look")) == 2
    # Its process alive, as a look finds, and no word from it yet: the same.
    ledger, board = installation()
    number = launched(ledger, board)
    ledger.later(silent + 60)
    board.tick()
    ends(ledger, "look", "r-0001-01", found=True, power="running", script_alive=True, start_state="running")
    ledger.later(silent * 2)
    board.tick()
    assert view(ledger, number).state == "launching" and view(ledger, number).run_id == "r-0001-01"
    # Gone, as a look finds: the run is ended as one that did not start, and started again.
    ledger, board = installation()
    number = launched(ledger, board)
    ledger.later(silent + 60)
    board.tick()
    ends(ledger, "look", "r-0001-01", found=False)
    ledger.later(60)
    board.tick()
    after = view(ledger, number)
    assert (after.runs["r-0001-01"].outcome, after.runs["r-0001-01"].cause) == ("failed", "did-not-start")
    assert after.run_id == "r-0001-02"
    # Its start over and no process of the run: the same.
    ledger, board = installation()
    number = launched(ledger, board)
    ledger.later(silent + 60)
    board.tick()
    ends(ledger, "look", "r-0001-01", found=True, power="running", script_alive=False, start_state="error")
    ledger.later(60)
    board.tick()
    assert view(ledger, number).runs["r-0001-01"].cause == "did-not-start"
    # No look that says either way: given the silence twice over, and no longer.
    ledger, board = installation()
    number = launched(ledger, board)
    ledger.later(silent + 60)
    board.tick()
    ends(ledger, "look", "r-0001-01", conclusion="failure")
    ledger.later(silent - 120)
    board.tick()
    assert view(ledger, number).state == "launching"
    ledger.later(180)
    board.tick()
    assert view(ledger, number).runs["r-0001-01"].cause == "did-not-start"


def test_a_run_that_is_a_job_and_says_nothing_at_its_start_is_ended_as_before() -> None:
    ledger, board = installation(runtimes=["actions-job", "cloud-vm"])
    number = launched(ledger, board)
    ledger.later(WITH_CLOUD.limits.silent_after_s + 60)
    board.tick()
    assert view(ledger, number).runs["r-0001-01"].cause == "did-not-start" and asked(ledger, "look") == []


def test_what_a_use_left_is_read_once_also_when_it_left_nothing() -> None:
    ledger, board = installation()
    number = running(ledger, board)
    ledger.later(WITH_CLOUD.limits.silent_after_s + 60)
    board.tick()
    # The look ended well and left nothing.
    look = next(run for run in ledger.runs(OPERATIONS, "machines.yml") if run.name == "look r-0001-01")
    ledger.ends(OPERATIONS, look.id)
    fetched: list[int] = []
    truly = ledger.left_by

    def counted(repository: str, run: int, artifact: str, name: str) -> bytes | None:
        fetched.append(run)
        return truly(repository, run, artifact, name)

    ledger.left_by = counted  # type: ignore[method-assign]
    for _ in range(4):
        ledger.later(30)
        board.tick()
    assert len(fetched) == 1 and view(ledger, number).state == "running"


def test_a_report_that_cannot_be_fetched_is_noted_and_the_run_is_still_watched() -> None:
    ledger, board = installation()
    number = running(ledger, board)
    ledger.later(WITH_CLOUD.limits.silent_after_s + 60)
    board.tick()
    ends(ledger, "look", "r-0001-01", found=False)
    notes: list[tuple[str, dict]] = []
    board.note = lambda step, **fields: notes.append((step, fields))

    def fails(repository: str, run: int, artifact: str, name: str) -> bytes | None:
        raise RuntimeError("not reachable")

    ledger.left_by = fails  # type: ignore[method-assign]
    ledger.later(60)
    board.tick()
    assert ("look-not-read", {"run_id": "r-0001-01", "error": "RuntimeError"}) in notes
    assert view(ledger, number).state == "running"
    # Its time limit still ends it.
    ledger.later(WITH_CLOUD.limits.run_time_s)
    board.tick()
    assert view(ledger, number).runs["r-0001-01"].outcome == "timed-out"


def test_the_runs_of_other_workflows_do_not_hide_the_machines_runs() -> None:
    ledger, board = installation()
    number = launched(ledger, board)
    push_status(ledger, board, number)
    # The installation's repository has many runs of a workflow of its own, all newer.
    for _ in range(80):
        ledger.dispatch(OPERATIONS, "something-else.yml", "main", {"run_id": "its-own"})
    assert all(run.name == "its-own" for run in ledger.runs(OPERATIONS))
    # Also by a service that remembers nothing it asked.
    assert again(ledger)._machine("create", "r-0001-01") is False
    again(ledger).tick()
    assert asked(ledger, "list") == [("list", "")]
    push_result(ledger, board, number)
    assert asked(ledger) == [("create", "r-0001-01"), ("delete", "r-0001-01")]
