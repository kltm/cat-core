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

    def requestJsonAndCheck(self, verb: str, url: str) -> tuple[dict, dict]:
        assert (verb, url) == ("GET", "https://api.example/repos/example-org/cat-operations/actions/runs/7/artifacts")
        return {}, {"artifacts": self.artifacts}

    def getStream(self, url: str, chunk_size: int = 1) -> tuple[int, dict, Any]:
        number = int(url.rsplit("/", 2)[1])
        self.fetched.append(number)
        content = self.archives[number]
        return 200, {}, iter([content[i:i + chunk_size] for i in range(0, len(content), chunk_size)])


class Repo:
    url = "https://api.example/repos/example-org/cat-operations"

    def __init__(self, requester: Requester) -> None:
        self.requester = requester


def reads(artifacts: list[dict[str, Any]], archives: dict[int, bytes]) -> tuple[bytes | None, list[int]]:
    ledger = GitHubLedger.__new__(GitHubLedger)
    requester = Requester(artifacts, archives)
    ledger._repos = {"example-org/cat-operations": Repo(requester)}
    return ledger.left_by("example-org/cat-operations", 7, "machine-report", "report.json"), requester.fetched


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
