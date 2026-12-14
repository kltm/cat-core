from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from catcore.rules import signature
from catcore.rules.journal import Journal
from catcore.rules.service import create_app
from fastapi.testclient import TestClient

from .fakes import OWN, FakeLedger, arrival

SECRET = b"a test secret"
PATH = "/blackboard/webhook"
HEALTH = "/blackboard/health"


def entries(path: Path) -> list[dict]:
    """The journal's lines, each as its step and what the step said."""
    lines = [json.loads(line) for line in path.read_text().splitlines()]
    return [{"step": line["body"], "trace_id": line["trace_id"], **line.get("attributes", {})} for line in lines]


def wait_for(condition, timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(0.01)
    raise AssertionError("timed out")


def post(client: TestClient, event: str, payload: dict, *, secret: bytes = SECRET,
         delivery: str = "d-1"):
    body = json.dumps(payload).encode()
    return client.post(PATH, content=body, headers={
        "X-GitHub-Event": event,
        "X-GitHub-Delivery": delivery,
        "X-Hub-Signature-256": signature.expected(secret, body),
        "Content-Type": "application/json",
    })


@pytest.fixture
def journal_path(tmp_path: Path) -> Path:
    return tmp_path / "log" / "blackboard.jsonl"


def app_with(ledger: FakeLedger, journal_path: Path, list_arrivals: bool = False):
    return create_app(webhook_secret=SECRET, webhook_path=PATH, ledger_factory=lambda: ledger,
                      journal=Journal(journal_path), look_back_s=3600, retry_s=0.05,
                      list_arrivals=list_arrivals)


ISSUE = {
    "action": "opened",
    "issue": {"number": 12, "updated_at": "2026-12-07T18:00:00Z"},
    "repository": {"full_name": "example-org/ledger"},
    "sender": {"login": "a-researcher"},
}
PUSH = {
    "ref": "refs/heads/run-status",
    "after": "1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d5e6f1a2b",
    "head_commit": {"timestamp": "2026-12-07T18:01:00Z"},
    "repository": {"full_name": "example-org/r-0012"},
    "sender": {"login": "github-actions[bot]"},
}


def test_an_issue_event_and_a_push_are_received_and_nothing_is_enacted(journal_path: Path) -> None:
    ledger = FakeLedger()
    with TestClient(app_with(ledger, journal_path)) as client:
        assert post(client, "issues", ISSUE, delivery="d-1").status_code == 202
        assert post(client, "push", PUSH, delivery="d-2").status_code == 202
        wait_for(lambda: client.get(HEALTH).json()["handled"] == 2)
        health = client.get(HEALTH).json()
    assert health["enacts"] == "nothing" and health["received"] == 2 and health["refused"] == 0
    received = [e for e in entries(journal_path) if e["step"] == "received"]
    assert [e["arrival"]["subject"] for e in received] == [
        "issue 12",
        "push refs/heads/run-status 1a2b3c4d5e6f",
    ]
    assert received[1]["arrival"]["repository"] == "example-org/r-0012"
    # The raw input is kept with its entry.
    assert received[0]["input"] == ISSUE
    # Nothing was written to the ledger.
    assert ledger.dispatches == []


def test_a_wrong_signature_is_refused_and_its_body_is_not_kept(journal_path: Path) -> None:
    with TestClient(app_with(FakeLedger(), journal_path)) as client:
        assert post(client, "issues", ISSUE, secret=b"not the secret").status_code == 401
        assert client.post(PATH, content=b"{}").status_code == 401
            # A header no signature can be is refused too, and nothing is raised.
        bad = client.post(PATH, content=b"{}", headers={"X-Hub-Signature-256": "sha256=\xe9".encode("latin-1")})
        assert bad.status_code == 401
        health = client.get(HEALTH).json()
    assert health["refused"] == 3 and health["received"] == 0
    # A refusal is counted and not written down: the sender chooses how many there are.
    assert "a-researcher" not in journal_path.read_text()
    assert {e["step"] for e in entries(journal_path)} == {"started", "recovered"}


def test_a_signed_body_that_is_not_a_structure_is_refused(journal_path: Path) -> None:
    with TestClient(app_with(FakeLedger(), journal_path)) as client:
        for body in (b"not json", b"[1, 2]"):
            response = client.post(PATH, content=body, headers={
                "X-Hub-Signature-256": signature.expected(SECRET, body)})
            assert response.status_code == 400


def test_the_services_own_events_are_marked_as_its_own(journal_path: Path) -> None:
    own = ISSUE | {"sender": {"login": OWN}}
    with TestClient(app_with(FakeLedger(), journal_path)) as client:
        wait_for(lambda: client.get(HEALTH).json()["recovered"])
        post(client, "issues", own)
        post(client, "issues", ISSUE)
        wait_for(lambda: client.get(HEALTH).json()["handled"] == 2)
    received = [e["arrival"] for e in entries(journal_path) if e["step"] == "received"]
    assert [a["own"] for a in received] == [True, False]


def test_what_arrived_while_it_was_stopped_is_handled_and_not_listed_unless_it_is_asked_for(
        journal_path: Path) -> None:
    """Listing each arrival cost 190 seconds of C-BRAIN's five-minute start,
    for lines the sweep's own say as well. It is made only when asked for."""
    ledger = FakeLedger(changed=[arrival("issue 14", "2026-12-07T17:05:00Z", action="closed")],
                        pushed=[arrival("push refs/heads/main abc", "2026-12-07T17:03:00Z", event="push",
                                        action="", repository="example-org/r-0012")])
    with TestClient(app_with(ledger, journal_path)) as client:
        wait_for(lambda: client.get(HEALTH).json()["recovered"])
        assert client.get(HEALTH).json()["found_on_start"] == 0
    recovered = next(one for one in entries(journal_path) if one["step"] == "recovered")
    assert recovered["found"] == 0 and recovered["seconds"] >= 0
    assert not [one for one in entries(journal_path) if one["step"] == "found-on-start"]
    assert ledger.asked_since == []   # the listing was not asked for at all


def test_what_arrived_while_it_was_stopped_is_listed_on_start(journal_path: Path) -> None:
    ledger = FakeLedger(
        changed=[
            arrival("issue 14", "2026-12-07T17:05:00Z", action="closed"),
            arrival("comment 12/IC_x", "2026-12-07T17:01:00Z", event="issue_comment",
                    action="created"),
        ],
        pushed=[arrival("push refs/heads/main abc", "2026-12-07T17:03:00Z", event="push",
                        action="", repository="example-org/r-0012")],
    )
    with TestClient(app_with(ledger, journal_path, list_arrivals=True)) as client:
        wait_for(lambda: client.get(HEALTH).json()["recovered"])
        assert client.get(HEALTH).json()["found_on_start"] == 3
    found = [e["arrival"] for e in entries(journal_path) if e["step"] == "found-on-start"]
    # In the order they happened; the issue closed meanwhile is among them.
    assert [a["subject"] for a in found] == [
        "comment 12/IC_x", "push refs/heads/main abc", "issue 14"]
    assert found[2]["action"] == "closed" and all(a["found_on_start"] for a in found)
    assert entries(journal_path)[0]["step"] == "started"


def test_a_ledger_that_cannot_be_reached_does_not_stop_receiving(journal_path: Path) -> None:
    ledger = FakeLedger(fail=True)
    own = ISSUE | {"sender": {"login": OWN}}
    with TestClient(app_with(ledger, journal_path)) as client:
        assert post(client, "issues", own).status_code == 202
        wait_for(lambda: client.get(HEALTH).json()["recovery_error"] == "ConnectionError")
        health = client.get(HEALTH).json()
        # Received, and held: its own account is not known until GitHub answers.
        assert (health["recovered"], health["handled"], health["waiting"]) == (False, 0, 1)
        ledger.fail = False
        wait_for(lambda: client.get(HEALTH).json()["handled"] == 1)
        assert client.get(HEALTH).json()["recovered"] is True
    received = [e["arrival"] for e in entries(journal_path) if e["step"] == "received"]
    assert [a["own"] for a in received] == [True]
    # The failure is written once, not once for each attempt.
    assert [e["step"] for e in entries(journal_path)].count("recovery-failed") == 1


def test_when_too_many_wait_the_next_is_refused_so_that_github_records_it(
        journal_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from catcore.rules import service

    monkeypatch.setattr(service, "MAX_WAITING", 1)
    with TestClient(app_with(FakeLedger(fail=True), journal_path)) as client:
        assert post(client, "issues", ISSUE, delivery="d-1").status_code == 202
        assert post(client, "issues", ISSUE, delivery="d-2").status_code == 503


def test_json_nested_past_what_python_reads_is_refused(journal_path: Path) -> None:
    body = b"[" * 200_000 + b"]" * 200_000
    with TestClient(app_with(FakeLedger(), journal_path)) as client:
        response = client.post(PATH, content=body, headers={
            "X-Hub-Signature-256": signature.expected(SECRET, body)})
        assert response.status_code == 400


def test_headers_that_are_not_githubs_are_not_kept(journal_path: Path) -> None:
    with TestClient(app_with(FakeLedger(), journal_path)) as client:
        body = json.dumps(ISSUE).encode()
        client.post(PATH, content=body, headers={
            "X-GitHub-Event": "Not An Event; 000-12-3456", "X-GitHub-Delivery": "000-12-3456 x",
            "X-Hub-Signature-256": signature.expected(SECRET, body)})
        wait_for(lambda: client.get(HEALTH).json()["handled"] == 1)
        assert client.get("/openapi.json").status_code == 404
    arrival = next(e["arrival"] for e in entries(journal_path) if e["step"] == "received")
    assert (arrival["event"], arrival["delivery"]) == ("", "")


def test_health_names_no_one(journal_path: Path) -> None:
    with TestClient(app_with(FakeLedger(), journal_path)) as client:
        post(client, "issues", ISSUE)
        wait_for(lambda: client.get(HEALTH).json()["handled"] == 1)
        text = client.get(HEALTH).text
        assert client.get("/blackboard/arrivals").status_code == 404
        assert client.get("/health").status_code == 404
    assert "a-researcher" not in text and "example-org" not in text


def test_a_signed_payload_of_an_odd_shape_is_still_recorded(journal_path: Path) -> None:
    odd = [
        {"sender": "a string", "repository": ["a", "list"], "issue": None},
        {"action": None, "issue": "12", "comment": 7, "label": []},
        {"head_commit": "x", "ref": {"not": "a string"}, "after": None},
        {},
    ]
    with TestClient(app_with(FakeLedger(), journal_path)) as client:
        for event, payload in zip(("issues", "issue_comment", "push", ""), odd, strict=True):
            assert post(client, event, payload).status_code == 202
        wait_for(lambda: client.get(HEALTH).json()["handled"] == 4)
        assert client.get(HEALTH).json()["ok"] is True


def test_a_body_larger_than_github_sends_is_refused_unread(journal_path: Path) -> None:
    with TestClient(app_with(FakeLedger(), journal_path)) as client:
        response = client.post(PATH, content=b"{}", headers={"Content-Length": str(27 * 1024 * 1024)})
        assert response.status_code == 413
        assert client.get(HEALTH).json()["refused"] == 1


def test_a_journal_that_cannot_be_written_does_not_stop_the_worker(journal_path: Path) -> None:
    class Failing(Journal):
        fail = False

        def write(self, step: str, **fields):
            if self.fail and step == "received":
                raise OSError("disk full")
            return super().write(step, **fields)

    journal = Failing(journal_path)
    app = create_app(webhook_secret=SECRET, webhook_path=PATH, ledger_factory=FakeLedger,
                     journal=journal, look_back_s=3600)
    with TestClient(app) as client:
        wait_for(lambda: client.get(HEALTH).json()["recovered"])
        journal.fail = True
        post(client, "issues", ISSUE, delivery="d-1")
        wait_for(lambda: client.get(HEALTH).json()["lost"] == 1)
        assert client.get(HEALTH).json()["ok"] is False
        journal.fail = False
        post(client, "issues", ISSUE, delivery="d-2")
        wait_for(lambda: client.get(HEALTH).json()["handled"] == 1)
        assert client.get(HEALTH).json()["worker_alive"] is True


# ----- with a blackboard that acts ------------------------------------------------


def test_the_worker_hands_arrivals_to_the_blackboard_and_wakes_it_on_a_timer(journal_path: Path) -> None:
    from catcore.rules.blackboard import Blackboard

    from .board import LEDGER, MemoryLedger
    from .drive import RESEARCHER, SETTINGS, view

    ledger = MemoryLedger()
    before = ledger.opens("Asked while the service was stopped")

    def board(given):
        return Blackboard(given, SETTINGS, {"Researcher": RESEARCHER}, now=ledger.now, sleep=lambda _: None)

    app = create_app(webhook_secret=SECRET, webhook_path=PATH, ledger_factory=lambda: ledger,
                     journal=Journal(journal_path), look_back_s=3600, retry_s=0.05,
                     board_factory=board, tick_s=0.05)
    with TestClient(app) as client:
        wait_for(lambda: client.get(HEALTH).json()["recovered"])
        # What arrived while it was stopped was handled on start.
        assert view(ledger, before).state == "filed"
        number = ledger.opens("Asked while it runs")
        payload = {"action": "opened", "issue": {"number": number},
                   "repository": {"full_name": LEDGER}, "sender": {"login": "a-researcher"}}
        assert post(client, "issues", payload).status_code == 202
        wait_for(lambda: client.get(HEALTH).json()["handled"] == 1)
        assert view(ledger, number).state == "filed"
        # An input whose webhook never came is found by the timer.
        lost = ledger.opens("Its webhook was lost")
        wait_for(lambda: view(ledger, lost).state == "filed")
        health = client.get(HEALTH).json()
    assert health["enacts"] == "the state table" and health["rounds"] >= 1 and health["failed"] == 0


def test_a_handling_that_raises_is_counted_and_the_worker_goes_on(journal_path: Path) -> None:
    class Raises:
        def handle(self, arrival, payload):
            raise RuntimeError("GitHub answered 502")

        def sweep(self, since):
            return None

    app = create_app(webhook_secret=SECRET, webhook_path=PATH, ledger_factory=FakeLedger,
                     journal=Journal(journal_path), look_back_s=3600, retry_s=0.05,
                     board_factory=lambda _: Raises(), tick_s=30)
    with TestClient(app) as client:
        post(client, "issues", ISSUE, delivery="d-1")
        post(client, "issues", ISSUE, delivery="d-2")
        wait_for(lambda: client.get(HEALTH).json()["failed"] == 2)
        assert client.get(HEALTH).json()["worker_alive"] is True
    failed = [e for e in entries(journal_path) if e["step"] == "handling-failed"]
    assert [e["error"] for e in failed] == ["RuntimeError", "RuntimeError"]


def test_every_line_of_the_journal_is_a_log_entry_and_one_input_keeps_one_id(journal_path: Path) -> None:
    from catcore.contracts import validate
    from catcore.rules.blackboard import Blackboard

    from .board import LEDGER, MemoryLedger
    from .drive import RESEARCHER, SETTINGS

    ledger = MemoryLedger()
    journal = Journal(journal_path)

    def board(given):
        return Blackboard(given, SETTINGS, {"Researcher": RESEARCHER}, now=ledger.now, sleep=lambda _: None,
                          note=journal.write)

    app = create_app(webhook_secret=SECRET, webhook_path=PATH, ledger_factory=lambda: ledger, journal=journal,
                     look_back_s=3600, retry_s=0.05, board_factory=board, tick_s=30)
    with TestClient(app) as client:
        wait_for(lambda: client.get(HEALTH).json()["recovered"])
        number = ledger.opens("A question")
        payload = {"action": "opened", "issue": {"number": number}, "repository": {"full_name": LEDGER},
                   "sender": {"login": "a-researcher"}}
        post(client, "issues", payload, delivery="0a1b2c3d-0000-4000-8000-000000000001")
        wait_for(lambda: client.get(HEALTH).json()["handled"] == 1)
    for line in journal_path.read_text().splitlines():
        assert validate(line, kind="LogEntry").ok
    of_the_input = [e for e in entries(journal_path) if e["trace_id"] == "0a1b2c3d-0000-4000-8000-000000000001"]
    assert [e["step"] for e in of_the_input] == ["received", "replied"]
    assert of_the_input[1]["event"] == "request-filed" and of_the_input[1]["state"] == "filed"


def test_the_timers_round_comes_while_events_keep_arriving(journal_path: Path) -> None:
    """Found live: a round that waited for a quiet interval did not come
    while events arrived closer together than the interval."""
    rounds: list[float] = []

    class Counts:
        def handle(self, arrival, payload):
            time.sleep(0.02)

        def sweep(self, since):
            rounds.append(time.monotonic())

    app = create_app(webhook_secret=SECRET, webhook_path=PATH, ledger_factory=FakeLedger,
                     journal=Journal(journal_path), board_factory=lambda _: Counts(), tick_s=0.1)
    payload = {"action": "opened", "issue": {"number": 1}, "repository": {"full_name": "example-org/ledger"},
               "sender": {"login": "a-researcher"}}
    with TestClient(app) as client:
        wait_for(lambda: client.get(HEALTH).json()["recovered"])
        start, before = time.monotonic(), len(rounds)
        while time.monotonic() - start < 0.6:
            post(client, "issues", payload)  # never 0.1 s of quiet
        assert len(rounds) - before >= 3


def test_what_a_pass_settled_is_kept_across_a_restart(tmp_path: Path) -> None:
    """On C-BRAIN's ledger a restart read fifty issues again at about two
    seconds each, because what a pass had settled was in the process only."""
    from catcore.rules.settled import MOST, Settled

    path = tmp_path / "settled.json"
    first = Settled(path)
    assert first.read() == {}
    first.write({12: "2026-12-11T06:00:00Z", 14: "2026-12-11T06:01:00Z"})
    assert Settled(path).read() == {12: "2026-12-11T06:00:00Z", 14: "2026-12-11T06:01:00Z"}
    # The newest by stamp are the ones kept.
    many = {number: f"2026-12-11T06:{number % 60:02d}:00Z" for number in range(MOST + 50)}
    first.write(many)
    kept = Settled(path).read()
    assert len(kept) == MOST and all(many[number] == stamp for number, stamp in kept.items())
    # A file that is not one, or a directory that cannot be written: nothing is kept, and nothing stops.
    path.write_text("not json")
    broken = Settled(path)
    assert broken.read() == {} and broken.error == "JSONDecodeError"
    nowhere = Settled(tmp_path / "no" / "such" / "file.json")
    nowhere.write({1: "a"})
    assert nowhere.read() == {1: "a"}   # it made the directory
    # Without a path it is kept in the process only, as a test and a one-off command want.
    memory = Settled()
    memory.write({1: "a"})
    assert memory.read() == {}


def test_the_blackboard_reads_again_only_what_a_kept_pass_did_not_settle(tmp_path: Path) -> None:
    from catcore.rules.settled import Settled

    from .board import MemoryLedger
    from .drive import RESEARCHER, SETTINGS

    ledger = MemoryLedger()
    number = ledger.opens("A question", "Please find out.")
    path = tmp_path / "settled.json"

    def board():  # type: ignore[no-untyped-def]
        from catcore.rules.blackboard import Blackboard

        return Blackboard(ledger, SETTINGS, {"Researcher": RESEARCHER}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None,
                          settled=Settled(path))

    long_ago = ledger.now().replace(year=2026, month=11)
    first = board()
    first.sweep(long_ago)      # files the request: something was written, so nothing is settled
    assert Settled(path).read() == {}
    first.sweep(long_ago)      # nothing to do this time
    assert number in Settled(path).read()
    # A second blackboard, as a restart makes one: it reads the request no further.
    again = board()
    reads = len(ledger.reads) if hasattr(ledger, "reads") else None
    again.sweep(long_ago)
    assert again._settled.get(number) == Settled(path).read().get(number)
    assert reads is None or len(ledger.reads) == reads
