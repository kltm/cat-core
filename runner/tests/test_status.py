from __future__ import annotations

import base64
import json
from typing import Any

from catcore.contracts import validate
from catcore.runner import status
from catcore.runner.cli import main


class FakeGitHub:
    """Enough of GitHub's API for a status write."""

    def __init__(self, *, has_branch: bool = False, readable: bool = True) -> None:
        self.has_branch = has_branch
        self.readable = readable
        self.files: dict[str, dict[str, Any]] = {}
        self.calls: list[tuple[str, str]] = []

    def __call__(self, method: str, path: str, body: dict[str, Any] | None) -> tuple[int, dict[str, Any]]:
        self.calls.append((method, path))
        if path.endswith("/git/ref/heads/run-status"):
            return (200, {}) if self.has_branch else (404, {})
        if path.endswith("/git/ref/heads/main"):
            return (200, {"object": {"sha": "c" * 40}}) if self.readable else (404, {})
        if path.endswith("/git/refs") and method == "POST":
            self.has_branch = True
            return 201, {}
        if "/contents/status/" in path:
            name = path.split("?")[0]
            if method == "GET":
                return (200, {"sha": "f" * 40}) if name in self.files else (404, {})
            assert body is not None
            self.files[name] = body
            return 201, {}
        return 200, {"default_branch": "main"}


def test_the_first_record_is_a_valid_status_record() -> None:
    record = status.started("r-0012-01", "actions-job", at="2026-12-07T18:00:00Z")
    assert validate(record, kind="StatusRecord").ok


def test_it_is_written_to_the_status_branch_which_is_made_when_missing() -> None:
    github = FakeGitHub()
    record = status.started("r-0012-01", "actions-job")
    assert status.publish(github, "example-org/r-0012", record)
    assert ("POST", "/repos/example-org/r-0012/git/refs") in github.calls
    body = github.files["/repos/example-org/r-0012/contents/status/r-0012-01.json"]
    assert body["branch"] == "run-status" and "sha" not in body
    assert json.loads(base64.b64decode(body["content"])) == record


def test_a_second_write_replaces_the_first() -> None:
    github = FakeGitHub(has_branch=True)
    record = status.started("r-0012-01", "actions-job")
    assert status.publish(github, "example-org/r-0012", record)
    assert status.publish(github, "example-org/r-0012", record | {"seq": 1})
    body = github.files["/repos/example-org/r-0012/contents/status/r-0012-01.json"]
    assert body["sha"] == "f" * 40


def test_a_record_that_is_not_valid_is_not_written() -> None:
    github = FakeGitHub()
    record = status.started("r-0012-01", "actions-job") | {"error": "free text"}
    assert not status.publish(github, "example-org/r-0012", record)
    assert github.calls == []


def test_a_repository_that_cannot_be_read() -> None:
    assert not status.publish(FakeGitHub(readable=False), "example-org/r-0012",
                              status.started("r-0012-01", "actions-job"))


def test_the_command_needs_a_repository_and_a_token(monkeypatch) -> None:
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert main(["start", "--run-id", "r-0012-01"]) == 15


def test_answers_of_another_shape_do_not_raise() -> None:
    record = status.started("r-0012-01", "actions-job")

    def lists(method: str, path: str, body):
        return 200, []  # what GitHub sends when a path is a directory

    def unreachable(method: str, path: str, body):
        return 0, {}

    status.publish(lists, "example-org/r-0012", record)  # nothing is raised
    assert status.ensure_branch(lambda m, p, b: (404, []) if p.endswith("run-status") else (200, []),
                                "example-org/r-0012") is False
    assert status.publish(unreachable, "example-org/r-0012", record) is False


def test_a_run_id_that_is_not_one_is_not_written() -> None:
    github = FakeGitHub()
    for run_id in ("../x", "r-0012-01\n", "--help", "a/b"):
        assert not status.publish(github, "example-org/r-0012", status.started(run_id, "actions-job"))
    assert github.calls == []
