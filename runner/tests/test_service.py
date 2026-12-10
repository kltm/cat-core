"""The outside service's wrapper by itself: what it keeps of the service's
files, the page it leaves, and the step that stops a job a run left."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from catcore.runner import cli, service
from catcore.runner.engines import EngineFailure


def zipped(files: dict[str, bytes]) -> bytes:
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return raw.getvalue()


def test_only_the_report_and_the_services_own_record_are_kept() -> None:
    kept, left = service.unpack(zipped({
        "final_report.md": b"# A report\n", "final_report.html": b"<p>A report</p>", "final_report.pdf": b"%PDF",
        "provenance/a.json": b"{}", "provenance/sub/b.png": b"png", "claude_iterations.log": b"log",
        ".claude/skills/x/SKILL.md": b"tooling", "notes.txt": b"other", "/etc/passwd": b"no",
        "provenance/../../up.txt": b"no", "provenance/a\\b.txt": b"no", "provenance/odd\nname": b"no",
    }))
    assert sorted(kept) == ["provenance/a.json", "provenance/claude_iterations.log", "provenance/sub/b.png",
                            "report.html", "report.md", "report.pdf"]
    assert left == 0


def test_a_record_past_what_a_run_keeps_is_cut_and_counted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "RECORD_MAX_FILES", 3)
    kept, left = service.unpack(zipped({"final_report.md": b"# A report\n",
                                        **{f"provenance/{n}.txt": b"x" for n in range(5)}}))
    assert len(kept) == 3 and left == 3
    monkeypatch.setattr(service, "RECORD_MAX_FILES", 150)
    monkeypatch.setattr(service, "RECORD_MAX_BYTES", 10)
    kept, left = service.unpack(zipped({"final_report.md": b"# A report\n", "provenance/a.txt": b"x" * 8,
                                        "provenance/b.txt": b"x" * 8}))
    assert sorted(kept) == ["provenance/a.txt", "report.md"] and left == 1


def test_a_report_too_large_to_be_read_is_not_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "REPORT_MAX_BYTES", 10)
    kept, _ = service.unpack(zipped({"final_report.md": b"x" * 11, "final_report.pdf": b"x" * 11}))
    assert sorted(kept) == ["report.pdf"]


def test_a_file_too_large_to_send_in_one_request_is_left_out_and_counted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "FILE_MAX_BYTES", 10)
    kept, left = service.unpack(zipped({"final_report.md": b"# A report", "final_report.pdf": b"x" * 11,
                                        "provenance/big.bin": b"x" * 11, "provenance/small.txt": b"x" * 10}))
    assert sorted(kept) == ["provenance/small.txt", "report.md"] and left == 2


def test_what_is_not_a_zip_is_a_failed_job() -> None:
    with pytest.raises(EngineFailure) as failure:
        service.unpack(b"<html>an error page</html>")
    assert failure.value.cause == "outside-job-failed"


def test_a_page_with_a_diagram_is_given_the_script_that_draws_it_once() -> None:
    page = '<html><body><pre><code class="language-mermaid">graph TD; a--&gt;b</code></pre></body></html>'
    drawn = service.drawn(page)
    assert service.MERMAID_MARK in drawn and drawn.index(service.MERMAID_MARK) < drawn.index("</body>")
    assert service.drawn(drawn) == drawn
    bare = "<pre><code>flowchart LR\n a --&gt; b</code></pre>"
    assert service.MERMAID_MARK in service.drawn(bare)
    assert service.drawn("<html><body><pre><code>x = 1</code></pre></body></html>").count(service.MERMAID_MARK) == 0


def test_a_reports_opening_is_its_first_paragraph_of_prose() -> None:
    report = ("# Title\n\n![a figure](provenance/a.png)\n\n| a | b |\n\nShort.\n\n"
              "This **report** sets out [what is known](https://example.org) of the pathways it acts on.\n\nMore.")
    assert service._opening(report) == "This report sets out what is known of the pathways it acts on."
    assert service._opening("# Only a title\n") == ""


def test_a_stop_is_sent_only_for_a_job_id_that_can_be_one() -> None:
    calls: list[tuple[str, str]] = []

    def call(method: str, path: str, body: dict | None = None) -> tuple[int, bytes]:
        calls.append((method, path))
        return 200, b"{}"

    assert service.cancel(call, "j-1") is True and calls == [("POST", "/jobs/j-1/cancel")]
    assert service.cancel(call, "../../admin") is False and service.cancel(call, "") is False and len(calls) == 1
    assert service.cancel(lambda *_: (409, b""), "j-1") is False


def test_the_step_that_stops_a_job_acts_only_after_a_persons_stop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                  capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.chdir(tmp_path)
    reached: list[tuple[str, str, str | None, str]] = []
    in_the_repository: dict[str, bytes] = {}

    def http(address: str, key: str, client_name: str | None = None):
        def call(method: str, path: str, body: dict | None = None) -> tuple[int, bytes]:
            reached.append((address, key, client_name, f"{method} {path}"))
            return 200, b"{}"
        return call

    class Repository:
        def __init__(self, api: object, repository: str) -> None:
            assert repository == "example-org/r-0012"

        def read(self, path: str) -> bytes | None:
            return in_the_repository.get(path)

    monkeypatch.setattr(service, "http", http)
    monkeypatch.setattr("catcore.runner.github.GitHubRepository", Repository)
    monkeypatch.setenv("GITHUB_REPOSITORY", "example-org/r-0012")
    monkeypatch.setenv("GITHUB_TOKEN", "a-token-for-the-test")
    monkeypatch.setenv("CAT_SERVICE_KEY", "a-key-for-the-test")
    stop = ["stop-outside", "--run-id", "r-0012-01"]
    # No job was left: nothing is asked of anyone.
    assert cli.main(stop) == 0 and reached == []
    cli.OUTSIDE_JOB.write_text(json.dumps({"job": "j-1", "address": "https://service.example.org/api/v1",
                                           "client_name": "example-client/0.1"}))
    # A job was left, and no person stopped the run (its time ran out, or it was started again):
    # the job is left as it is, for the run that follows.
    assert cli.main(stop) == 0 and reached == []
    assert "not stopped by a person" in capsys.readouterr().out
    # The blackboard's word for another run is not this run's.
    in_the_repository["blackboard/r-0012-01/stopped"] = b"r-0012-02\n"
    assert cli.main(stop) == 0 and reached == []
    in_the_repository["blackboard/r-0012-01/stopped"] = b"r-0012-01\n"
    # A person stopped it and there is no key: it is said, and the key is not invented.
    monkeypatch.delenv("CAT_SERVICE_KEY")
    assert cli.main(stop) == 0 and reached == []
    monkeypatch.setenv("CAT_SERVICE_KEY", "a-key-for-the-test")
    assert cli.main(stop) == 0
    assert reached == [("https://service.example.org/api/v1", "a-key-for-the-test", "example-client/0.1",
                        "POST /jobs/j-1/cancel")]
    said = capsys.readouterr().out
    assert "told to stop" in said and "a-key-for-the-test" not in said and "a-token-for-the-test" not in said
    # With no run named, or no repository to read, nothing can be read as a person's stop.
    reached.clear()
    assert cli.main(["stop-outside"]) == 0 and reached == []
    monkeypatch.delenv("GITHUB_REPOSITORY")
    assert cli.main(stop) == 0 and reached == []


def test_a_run_asks_after_the_latest_job_an_earlier_run_left_at_its_own_service() -> None:
    import hashlib
    from pathlib import Path as _Path

    import yaml
    from catcore.contracts import model
    from catcore.runner.harness import Run

    examples = _Path(__file__).resolve().parents[2] / "contracts" / "examples" / "valid"
    earlier = {"kind": "EarlierRuns", "contract_version": "0.1", "request": {"repository": "example-org/ledger", "number": 12},
               "runs": [{"run_id": "r-0012-01", "outside_job": {"service": "openscientist", "id": "j-1"}},
                        {"run_id": "r-0012-02", "outside_job": {"service": "openscientist", "id": "j-2"}},
                        {"run_id": "r-0012-03", "outside_job": {"service": "another", "id": "j-3"}},
                        {"run_id": "r-0012-04", "outcome": "failed", "cause": "setup"}]}
    raw = yaml.safe_dump(earlier).encode()
    files = {"brief/r-0012-05/earlier.yaml": raw}
    envelope = model.LaunchEnvelope.model_validate({
        **yaml.safe_load((examples / "launch-envelope-outside.yaml").read_text()),
        "earlier": {"path": "brief/r-0012-05/earlier.yaml", "sha256": hashlib.sha256(raw).hexdigest()}})
    repository = type("Files", (), {"read": lambda self, path: files.get(path)})()
    run = Run(run_id="r-0012-05", repository=repository, publish=lambda record: True)
    assert run._earlier_job(envelope, "openscientist") == "j-2"
    assert run._earlier_job(envelope, "another") == "j-3" and run._earlier_job(envelope, "a-third") is None
    # A file that is not the one the envelope names is not read for a job.
    files["brief/r-0012-05/earlier.yaml"] = raw + b"\n"
    assert run._earlier_job(envelope, "openscientist") is None
