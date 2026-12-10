"""What a workflow run left: one file out of the archive GitHub keeps of it."""
from __future__ import annotations

import io
import zipfile
from typing import Any

from catcore.blackboard import ledger as module
from catcore.blackboard.ledger import GitHubLedger


def packed(files: dict[str, bytes]) -> bytes:
    held = io.BytesIO()
    with zipfile.ZipFile(held, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return held.getvalue()


class Requester:
    def __init__(self, artifacts: list[dict[str, Any]], archives: dict[int, bytes]) -> None:
        self.artifacts, self.archives, self.fetched = artifacts, archives, []
        #: What GitHub answers when asked for an archive, when it is not where the archive is.
        self.answers: tuple[int, dict, str] | None = None

    def requestJsonAndCheck(self, verb: str, url: str) -> tuple[dict, dict]:
        assert (verb, url) == ("GET", "https://api.example/repos/example-org/cat-operations/actions/runs/7/artifacts")
        return {}, {"artifacts": self.artifacts}

    def requestJson(self, verb: str, url: str) -> tuple[int, dict, str]:
        # As GitHub: asked for an artifact's archive, it answers with where the archive is, for a while.
        number = int(url.rsplit("/", 2)[1])
        assert (verb, url) == ("GET", f"https://api.example/repos/example-org/cat-operations/actions/artifacts/{number}/zip")
        self.fetched.append(number)
        if self.answers is not None:
            return self.answers
        return 302, {"Location": f"https://archives.example/{number}?signed"}, ""


class Repo:
    url = "https://api.example/repos/example-org/cat-operations"

    def __init__(self, requester: Requester) -> None:
        self.requester = requester


def reads(artifacts: list[dict[str, Any]], archives: dict[int, bytes],
          answers: tuple[int, dict, str] | None = None) -> tuple[bytes | None, list[int]]:
    ledger = GitHubLedger.__new__(GitHubLedger)
    requester = Requester(artifacts, archives)
    requester.answers = answers
    ledger._repos = {"example-org/cat-operations": Repo(requester)}

    def fetched(address: str) -> Any:
        # The archive is fetched from where GitHub said, in pieces.
        assert address.startswith("https://archives.example/") and address.endswith("?signed")
        content = archives[int(address.split("/")[-1].split("?")[0])]
        return iter([content[i:i + 65536] for i in range(0, len(content), 65536)])

    kept = module._fetched
    module._fetched = fetched  # type: ignore[assignment]
    try:
        return ledger.left_by("example-org/cat-operations", 7, "machine-report", "report.json"), requester.fetched
    finally:
        module._fetched = kept  # type: ignore[assignment]


def test_the_file_is_read_out_of_the_artifact_of_that_name_and_no_other() -> None:
    report = b'{"kind": "MachineReport"}\n'
    found, fetched = reads(
        [{"id": 1, "name": "something-else", "size_in_bytes": 10, "expired": False},
         {"id": 2, "name": "machine-report", "size_in_bytes": 200, "expired": False}],
        {1: packed({"report.json": b"not this one"}), 2: packed({"other.txt": b"x", "report.json": report})})
    assert found == report and fetched == [2]
    # A run that left no such artifact, or one that holds no such file, left nothing.
    assert reads([], {}) == (None, [])
    assert reads([{"id": 3, "name": "machine-report", "size_in_bytes": 200, "expired": False}],
                 {3: packed({"sub/report.json": report})}) == (None, [3])


def test_what_is_gone_or_too_large_to_be_a_report_is_not_read() -> None:
    report = b'{"kind": "MachineReport"}\n'
    # An artifact GitHub no longer keeps, and one whose archive is said to be too large, are not fetched.
    assert reads([{"id": 4, "name": "machine-report", "size_in_bytes": 200, "expired": True}],
                 {4: packed({"report.json": report})}) == (None, [])
    assert reads([{"id": 5, "name": "machine-report", "size_in_bytes": module.LEFT_MAX_BYTES + 1, "expired": False}],
                 {5: packed({"report.json": report})}) == (None, [])
    # An archive that is larger than it was said to be is given up, and a file that unpacks too large is not read.
    large = bytes(range(256)) * ((module.LEFT_MAX_BYTES // 256) + 8)
    stored = io.BytesIO()
    with zipfile.ZipFile(stored, "w", zipfile.ZIP_STORED) as archive:
        archive.writestr("report.json", large)
    assert reads([{"id": 6, "name": "machine-report", "size_in_bytes": 200, "expired": False}],
                 {6: stored.getvalue()}) == (None, [6])
    assert reads([{"id": 7, "name": "machine-report", "size_in_bytes": 200, "expired": False}],
                 {7: packed({"report.json": b"0" * (module.LEFT_MAX_BYTES + 1)})}) == (None, [7])


def test_what_is_not_an_archive_or_does_not_unpack_as_it_says_left_nothing() -> None:
    import struct

    listed = [{"id": 8, "name": "machine-report", "size_in_bytes": 200, "expired": False}]
    assert reads(listed, {8: b"this is not an archive"}) == (None, [8])
    # A member that says it is smaller than it unpacks: no more than it says is unpacked, and it is not read.
    forged = bytearray(packed({"report.json": b"A" * 5_000_000}))
    central, local = forged.rfind(b"PK\x01\x02"), forged.find(b"PK\x03\x04")
    forged[central + 24:central + 28] = struct.pack("<I", 100)
    forged[local + 22:local + 26] = struct.pack("<I", 100)
    assert reads(listed, {8: bytes(forged)}) == (None, [8])
    # One cut short.
    whole = packed({"report.json": b'{"kind": "MachineReport"}\n' * 50})
    assert reads(listed, {8: whole[: len(whole) // 2]}) == (None, [8])


class Listing:
    """A repository whose workflow runs are asked for."""

    url = "https://api.example/repos/example-org/cat-operations"

    def __init__(self, answer: Any) -> None:
        self.asked: list[tuple[str, dict]] = []
        self.requester = self
        self._answer = answer

    def requestJsonAndCheck(self, verb: str, url: str, parameters: dict | None = None) -> tuple[dict, Any]:
        self.asked.append((url, parameters or {}))
        if isinstance(self._answer, Exception):
            raise self._answer
        return {}, self._answer


def test_the_runs_of_one_workflow_are_asked_for_by_its_file_and_one_github_does_not_know_has_none() -> None:
    from github import GithubException

    ledger = GitHubLedger.__new__(GitHubLedger)
    repo = Listing({"workflow_runs": [
        {"id": 12, "display_title": "list", "status": "completed", "conclusion": "success",
         "created_at": "2026-12-10T21:00:00Z"},
        {"id": 11, "display_title": "create r-0001-01", "status": "in_progress", "conclusion": None,
         "created_at": "2026-12-10T20:59:00Z"}]})
    ledger._repos = {"example-org/cat-operations": repo}
    runs = ledger.runs("example-org/cat-operations", "machines.yml")
    assert repo.asked == [("https://api.example/repos/example-org/cat-operations/actions/workflows/machines.yml/runs",
                           {"per_page": module.RUNS_OF_ONE})]
    assert [(run.id, run.name, run.status, run.conclusion, run.created_at) for run in runs] == [
        (12, "list", "completed", "success", "2026-12-10T21:00:00Z"),
        (11, "create r-0001-01", "in_progress", None, "2026-12-10T20:59:00Z")]
    ledger._repos = {"example-org/cat-operations": Listing(GithubException(404, {"message": "Not Found"}, {}))}
    assert ledger.runs("example-org/cat-operations", "machines.yml") == []
    ledger._repos = {"example-org/cat-operations": Listing(GithubException(500, {"message": "no"}, {}))}
    try:
        ledger.runs("example-org/cat-operations", "machines.yml")
    except GithubException as err:
        assert err.status == 500
    else:
        raise AssertionError("an answer that is not `no such workflow` is not taken for one")


def test_an_issue_the_ledger_does_not_have_is_said_to_be_missing_and_not_unreadable() -> None:
    import pytest
    from github import GithubException

    class Queries:
        def __init__(self, answer: Any) -> None:
            self.requester, self._answer = self, answer

        def graphql_query(self, query: str, variables: dict) -> tuple[dict, Any]:
            if isinstance(self._answer, Exception):
                raise self._answer
            return {}, self._answer

    def issue_of(answer: Any) -> Any:
        ledger = GitHubLedger.__new__(GitHubLedger)
        ledger._ledger = "example-org/ledger"
        ledger._github = Queries(answer)
        return ledger.issue(9)

    not_found = {"errors": [{"type": "NOT_FOUND", "path": ["repository", "issue"]}]}
    for answer in ({"data": {"repository": {"issue": None}}}, {"data": {"repository": {"issue": None}}, **not_found},
                   GithubException(400, not_found, {})):
        with pytest.raises(module.NoSuchIssue):
            issue_of(answer)
    # Any other failure is not taken for a missing issue.
    with pytest.raises(GithubException):
        issue_of(GithubException(502, {"message": "bad gateway"}, {}))
    assert not issubclass(GithubException, LookupError) and issubclass(module.NoSuchIssue, LookupError)


def test_an_answer_that_is_not_where_the_archive_is_is_an_error_and_not_nothing_left() -> None:
    import pytest

    listed = [{"id": 9, "name": "machine-report", "size_in_bytes": 200, "expired": False}]
    archives = {9: packed({"report.json": b"{}"})}
    for answers in ((415, {}, ""), (302, {}, ""), (200, {"location": "https://archives.example/9?signed"}, "")):
        with pytest.raises(RuntimeError):
            reads(listed, archives, answers)
    # The header's name is read whatever its letters' case.
    assert reads(listed, archives, (302, {"location": "https://archives.example/9?signed"}, ""))[0] == b"{}"

