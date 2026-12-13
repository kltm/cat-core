"""Bring a request to each state, and give it each input, as tests need."""
from __future__ import annotations

from pathlib import Path

from catcore.contracts import parse
from catcore.rules.blackboard import Blackboard
from catcore.rules.view import View, read

from .board import ORG, OWN, MemoryLedger, ask, brief, place, result_files, status_file

EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "examples" / "valid"
#: The example settings name a cloud. Most tests are of an installation with none, whose
#: runs are jobs in their requests' repositories; `WITH_CLOUD` is the example as it stands.
WITH_CLOUD = parse((EXAMPLES / "settings.yaml").read_text(), "Settings")
SETTINGS = WITH_CLOUD.model_copy(update={"cloud": None})
RESEARCHER = parse((EXAMPLES / "runner-class-definition.yaml").read_text(), "RunnerClassDefinition")
BAD = {"statements": [{"id": "s1", "label": "finding", "text": "A claim with nothing behind it."}], "read": []}


def make(**options: object) -> tuple[MemoryLedger, Blackboard]:
    ledger = MemoryLedger()
    board = Blackboard(ledger, SETTINGS, {"Researcher": RESEARCHER}, now=ledger.now,
                       sleep=lambda _: None, **options)  # type: ignore[arg-type]
    return ledger, board


def view(ledger: MemoryLedger, number: int) -> View:
    return read(ledger.issue(number), OWN)


def say(ledger: MemoryLedger, board: Blackboard, number: int, text: str, author: str = "a-researcher") -> None:
    board.input(number, ledger.says(number, text, author).node_id)


def push_status(ledger: MemoryLedger, board: Blackboard, number: int, run_id: str | None = None) -> None:
    repository = board.repository(number)
    if not ledger.repository_exists(repository):
        ledger.create_repository(repository.partition("/")[2])
    run_id = run_id or view(ledger, number).run_id or f"r-{number:04d}-01"
    commit = ledger.runner_writes(repository, status_file(run_id), branch="run-status")
    board.pushed(repository, "refs/heads/run-status", commit, [f"status/{run_id}.json"])


def push_result(ledger: MemoryLedger, board: Blackboard, number: int, **changes: object) -> str:
    repository = board.repository(number)
    if not ledger.repository_exists(repository):
        ledger.create_repository(repository.partition("/")[2])
    run_id = view(ledger, number).run_id or f"r-{number:04d}-01"
    files = result_files(ledger, repository, run_id, **changes)
    commit = ledger.runner_writes(repository, files)
    board.pushed(repository, "refs/heads/main", commit, list(files))
    return commit


def to(state: str, **options: object) -> tuple[MemoryLedger, Blackboard, int]:
    """A request brought to `state` by the inputs that lead there."""
    ledger, board = make(**options)
    number = ledger.opens("Which pathways does crotamine act on?", "Please find out.")
    board.input(number)
    if state == "filed":
        return ledger, board, number
    say(ledger, board, number, ask("file_brief", brief=brief(number)))
    if state == "briefed":
        return ledger, board, number
    say(ledger, board, number, "/go")
    if state == "launching":
        return ledger, board, number
    push_status(ledger, board, number)
    if state == "running":
        return ledger, board, number
    if state == "done":
        push_result(ledger, board, number)
    elif state == "failed":
        push_result(ledger, board, number, **BAD)
        push_result(ledger, board, number, **BAD)
    elif state == "cancelled":
        say(ledger, board, number, "/stop")
    elif state == "timed-out":
        # The first run reaches its time and the blackboard starts it again, once; the second does too.
        for _ in range(2):
            ledger.later(SETTINGS.limits.run_time_s + 60)
            board.tick()
    assert view(ledger, number).state == state, f"could not reach {state}"
    return ledger, board, number


def corrected_to(state: str | None) -> str:
    """The outcome a test corrects a run to: `done` for one recorded as
    failed, whose Result is in its repository, and `failed` otherwise."""
    return "done" if state == "failed" else "failed"


def give(ledger: MemoryLedger, board: Blackboard, number: int, what: str) -> None:
    """Give a request one input of the state table."""
    if what == "brief":
        say(ledger, board, number, ask("file_brief", brief=brief(number, task="Another task.")))
    elif what in ("go", "stop", "retry"):
        say(ledger, board, number, f"/{what}")
    elif what == "result":
        push_result(ledger, board, number)
    elif what == "status":
        push_status(ledger, board, number)
    elif what == "assess":
        say(ledger, board, number, ask("record_assessment", value="disputed",
                                       reason="The second finding rests on a page about another toxin."))
    elif what == "correct":
        say(ledger, board, number, ask("correct_outcome", outcome=corrected_to(view(ledger, number).state),
                                       reason="The record of how this run ended is wrong."))
    elif what == "give":
        say(ledger, board, number, ask("give_files", files=[place(ledger)]))
    elif what == "silent":
        now = view(ledger, number)
        repository = board.repository(number)
        if now.state == "running":
            # The job ended and wrote no result.
            ledger.job(repository, now.run_id or "", "completed", "success")
        ledger.later((SETTINGS.limits.silent_after_s or 600) + 60)
        board.tick()
    else:
        raise ValueError(what)


def grant(ledger: MemoryLedger, text: str | None = None, **changed: object) -> str:
    """The group writes RESOURCES: what cat may start by itself. The commit."""
    granted = {"stretch_s": 86400, "runs_at_once": 2, "runs_per_stretch": 3, "classes": ["Researcher"], **changed}
    if text is None:
        lines = "\n".join(f"{name}: {value!r}" if not isinstance(value, list) else f"{name}: [{', '.join(value)}]"
                          for name, value in granted.items() if value is not None)
        text = f"---\n{lines}\n---\n\n# RESOURCES\n\nWhat this group grants cat to do by itself.\n"
    repository = f"{ORG}/lab-intent"
    if not ledger.repository_exists(repository):
        ledger.create_repository("lab-intent")
    return ledger._commit(repository, {"RESOURCES.md": text})
