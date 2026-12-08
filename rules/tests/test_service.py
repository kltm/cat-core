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
    return [json.loads(line) for line in path.read_text().splitlines()]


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


def app_with(ledger: FakeLedger, journal_path: Path):
    return create_app(webhook_secret=SECRET, webhook_path=PATH, ledger_factory=lambda: ledger,
                      journal=Journal(journal_path), look_back_s=3600)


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
        health = client.get(HEALTH).json()
    assert health["refused"] == 2 and health["received"] == 0
    log = journal_path.read_text()
    assert "a-researcher" not in log
    assert [e["step"] for e in entries(journal_path) if e["step"] == "refused"] == ["refused"] * 2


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
    with TestClient(app_with(ledger, journal_path)) as client:
        wait_for(lambda: client.get(HEALTH).json()["recovered"])
        assert client.get(HEALTH).json()["found_on_start"] == 3
    found = [e["arrival"] for e in entries(journal_path) if e["step"] == "found-on-start"]
    # In the order they happened; the issue closed meanwhile is among them.
    assert [a["subject"] for a in found] == [
        "comment 12/IC_x", "push refs/heads/main abc", "issue 14"]
    assert found[2]["action"] == "closed" and all(a["found_on_start"] for a in found)
    assert entries(journal_path)[0]["step"] == "started"


def test_a_ledger_that_cannot_be_reached_does_not_stop_receiving(journal_path: Path) -> None:
    with TestClient(app_with(FakeLedger(fail=True), journal_path)) as client:
        assert post(client, "issues", ISSUE).status_code == 202
        wait_for(lambda: client.get(HEALTH).json()["handled"] == 1)
        health = client.get(HEALTH).json()
    assert health["recovered"] is False and health["recovery_error"] == "ConnectionError"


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
