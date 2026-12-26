"""A run whose work is done at an outside service: the blackboard, the
runner's harness, and a service that is a stand-in, on a ledger in memory."""
from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path
from typing import Any

import yaml
from catcore.contracts import parse
from catcore.model import Scripted
from catcore.rules import conformance
from catcore.rules.blackboard import Blackboard
from catcore.runner import engines, service
from catcore.runner.harness import EXIT_REJECTED, Run

from .board import MemoryLedger, ask, brief, place, request
from .drive import EXAMPLES, RESEARCHER, SETTINGS, say, view
from .test_with_runner import InItsRepository

OUTSIDE = parse((EXAMPLES / "runner-class-definition-outside.yaml").read_text(), "RunnerClassDefinition")
DIRECTIVE = parse((Path(__file__).resolve().parents[2] / "contracts/examples/valid/hazard-directive.yaml").read_text(),
                  "HazardDirective")
REPORT = ("# Crotamine\n\nCrotamine is a small basic polypeptide of rattlesnake venom, and this report sets out "
          "what is known of the pathways it acts on.\n\n{{figure:pathways.png|caption=The pathways}}\n\n"
          "```mermaid\nflowchart LR\n  a --> b\n```\n")
PAGE = ('<html><body><h1>Crotamine</h1><img src="file:///agent/jobs/j-1/provenance/pathways.png">'
        '<pre><code class="language-mermaid">flowchart LR\n  a --&gt; b</code></pre></body></html>')


def bundle(report: str | None = REPORT, **more: bytes) -> bytes:
    """The zip the service gives: its report in three forms, its own record
    of the work, and its tooling, which a run does not keep."""
    files: dict[str, bytes] = {
        "final_report.html": PAGE.encode(), "final_report.pdf": b"%PDF-1.7 a report",
        "provenance/pathways.png": b"\x89PNG a figure", "provenance/workflow.json": b'{"steps": 3}',
        "agent-container.log": b"the service's log\n", ".claude/skills/a-skill/SKILL.md": b"its own tooling",
        "../outside.txt": b"not to be written", **more,
    }
    if report is not None:
        files["final_report.md"] = report.encode()
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return raw.getvalue()


class Service:
    """A stand-in for the outside service: it takes jobs, says where each
    stands as it is asked, and gives a finished job's files. `jobs` is,
    for each job in the order taken, what its status is at each asking
    (the last one stays)."""

    def __init__(self, *, taken: int = 201, states: list[str] | None = None, files: bytes | None = None,
                 answers: bool = True, jobs: list[list[str]] | None = None) -> None:
        self.taken, self.files, self.answers = taken, bundle() if files is None else files, answers
        first = list(states if states is not None else ["running", "running", "completed"])
        self.jobs = [list(one) for one in (jobs if jobs is not None else [first])]
        self.count = 0
        self.calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def call(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, bytes]:
        self.calls.append((method, path, body))
        if (method, path) == ("POST", "/jobs"):
            if self.taken != 201:
                return self.taken, b""
            self.count += 1
            return 201, json.dumps({"id": f"j-{self.count}"}).encode()
        found = re.fullmatch(r"/jobs/j-([0-9]+)/(status|artifacts|cancel)", path)
        if found is None or not 1 <= int(found.group(1)) <= self.count:
            return 404, b""
        number, what = int(found.group(1)), found.group(2)
        states = self.jobs[number - 1] if number <= len(self.jobs) else ["completed"]
        if what == "status":
            if not self.answers:
                return 0, b""
            state = states.pop(0) if len(states) > 1 else states[0]
            return 200, json.dumps({"status": state, "current_iteration": 1, "max_iterations": 1}).encode()
        if what == "artifacts":
            return 200, self.files
        states[:] = ["cancelled"]
        return 200, b"{}"

    @property
    def asked(self) -> str:
        return next(body for method, path, body in self.calls if (method, path) == ("POST", "/jobs"))["research_question"]

    @property
    def taken_jobs(self) -> int:
        return [call[:2] for call in self.calls].count(("POST", "/jobs"))

    @property
    def told_to_stop(self) -> bool:
        return any(method == "POST" and path.endswith("/cancel") for method, path, _ in self.calls)


def launched(at: Service | None = None, *, given: dict[str, str] | None = None, key: bool = True,
             step: int = 5, **options: Any):
    ledger = MemoryLedger()
    board = Blackboard(ledger, SETTINGS, {"OpenScientist": OUTSIDE}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None, **options)
    if given:
        files = [place(ledger, name, content) for name, content in given.items()]
        number = ledger.opens("What is crotamine?", ask("submit_request", request=request(files=files)))
    else:
        number = ledger.opens("What is crotamine?")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number, runner_class="OpenScientist", latitude="open")))
    say(ledger, board, number, "/go")
    at = at or Service()
    run, jobs = the_run(ledger, board, number, at, "r-0001-01", key=key, step=step)
    return ledger, board, number, run, at, jobs


def the_run(ledger: MemoryLedger, board: Blackboard, number: int, at: Service, run_id: str, *, key: bool = True,
            step: int = 5) -> tuple[Run, list[str]]:
    """The harness for one run of the request, as the job the blackboard started would run it."""
    repository = InItsRepository(ledger, board, board.repository(number))
    jobs: list[str] = []
    ticks = iter(range(0, 10_000_000, step))
    run = Run(run_id=run_id, repository=repository, publish=repository.publish, sleep=lambda _: None,
              clock=lambda: next(ticks), poll_s=0, reach=(lambda where: at.call) if key else (lambda where: None),
              job_noted=jobs.append)
    return run, jobs


def test_a_run_at_an_outside_service_returns_the_services_report_as_its_document() -> None:
    ledger, board, number, run, at, jobs = launched()
    assert run.go() == 0
    after = view(ledger, number)
    assert after.state == "done"
    repository, runs = board.repository(number), "runs/r-0001-01"

    # The launch: the envelope names the service and where it is, and no key;
    # the calling lines pass the service's key by its secret's name, and no model.
    envelope = yaml.safe_load(ledger.read(repository, "brief/r-0001-01/envelope.yaml"))
    assert envelope["runtime"] == "external-service"
    assert envelope["service"] == {"name": "openscientist", "address": "https://service.example.org/api/v1",
                                   "client_name": "example-client/0.1"}
    lines = ledger.read(repository, ".github/workflows/run.yml").decode()
    assert "service_key: ${{ secrets.OUTSIDE_SERVICE_KEY }}" in lines and "model" not in lines

    # The service was asked the task, and for a diagram a page can draw.
    assert at.asked.startswith("List the pathways crotamine is reported to act on.")
    assert service.FORMAT_NOTE in at.asked
    assert at.calls[0][2]["max_iterations"] == 1

    # The Result returns the report as a document, with the service's own record beside it.
    result = yaml.safe_load(ledger.read(repository, f"{runs}/result.yaml"))
    assert result["runner_class"] == "OpenScientist" and "statements" not in result
    report = ledger.read(repository, f"{runs}/report.md").decode()
    assert result["deliverable"]["path"] == f"{runs}/report.md"
    assert "![The pathways](provenance/pathways.png)" in report and "{{figure" not in report
    assert [one["path"] for one in result["artifacts"]] == [
        f"{runs}/report.md", f"{runs}/report.html", f"{runs}/report.pdf",
        f"{runs}/provenance/agent-container.log", f"{runs}/provenance/pathways.png", f"{runs}/provenance/workflow.json"]
    assert "the service's own account" in result["summary"] and "It opens: Crotamine is a small basic polypeptide" in result["summary"]
    # The page's figure is beside it, and its diagram is drawn by the script added to it.
    page = ledger.read(repository, f"{runs}/report.html").decode()
    assert 'src="provenance/pathways.png"' in page and service.MERMAID_MARK in page
    # Nothing else of the zip was kept: not the service's tooling, and nothing outside the run's directory.
    manifest = yaml.safe_load(ledger.read(repository, f"{runs}/manifest.yaml"))
    paths = {entry["path"]: entry["role"] for entry in manifest["files"]}
    assert not any(".claude" in path or "outside.txt" in path for path in paths)
    assert paths[f"{runs}/report.md"] == "deliverable" and paths[f"{runs}/result.yaml"] == "result"

    # The reply links the report at the pinned commit.
    text = ledger.issue(number).comments[-1].body
    assert "its result was accepted" in text and f"/{runs}/report.md)" in text
    # The run said where it was while it waited, and on which runtime.
    status = yaml.safe_load(ledger.read(repository, "status/r-0001-01.json", "run-status"))
    assert status["runtime"] == "external-service"
    assert any(entry["body"] == "outside-job-taken" and entry["attributes"]["job"] == "j-1" for entry in run.log)
    # The job's id was kept while the job was under way, and no longer.
    assert jobs == ["j-1", ""] and not at.told_to_stop
    # The run's status, its Result, and the blackboard's reply name the job, so that it can be asked after there.
    assert status["outside_job"] == result["outside_job"] == {"service": "openscientist", "id": "j-1"}
    assert "The work was done at the outside service `openscientist`, as its job `j-1`." in text


def test_a_report_that_matches_at_the_hazard_checkpoint_is_contained() -> None:
    held = REPORT + "\nThe subject's social security number is 078-05-1120.\n"
    ledger, _, number, run, _, _ = launched(Service(files=bundle(held)))
    assert run.go() == EXIT_REJECTED
    after = view(ledger, number)
    last = after.replies[-1][1]
    assert (after.state, last.cause, last.contained) == ("failed", "contained", True)
    assert [check.name for check in last.failed_checks] == ["identity.social-security-number"]
    assert ledger.incidents()


def test_a_report_is_read_whole_against_the_hazard_directive() -> None:
    seen: list[dict[str, str]] = []

    def holds(wording: str, texts: dict[str, str]) -> bool:
        seen.append(dict(texts))
        return "the forbidden thing" in "".join(texts.values())

    long = REPORT + ("A sentence of the report that says little. " * 1200) + "\nAnd here is the forbidden thing.\n"
    ledger, _, number, run, _, _ = launched(Service(files=bundle(long)), directive=DIRECTIVE, directive_holds=holds)
    assert len(long) > 40_000
    assert run.go() == EXIT_REJECTED
    after = view(ledger, number)
    assert after.replies[-1][1].cause == "contained"
    # The summary and statements first, then the document a piece at a time, to the piece that holds it.
    documents = [texts["document"] for texts in seen if "document" in texts]
    assert len(documents) == 3 and "".join(documents) == long.replace("{{figure:pathways.png|caption=The pathways}}",
                                                                      "![The pathways](provenance/pathways.png)")


def test_the_conformance_reading_is_shown_the_document() -> None:
    model = Scripted(respond=lambda system, user: json.dumps({"reasons": ["addresses-the-brief"]}))
    _, _, _, run, _, _ = launched(
        conformance=lambda brief, result, document=None: conformance.reading(model, brief, result, document))
    assert run.go() == 0
    shown = json.loads(model.asked[0][1])["result"]
    assert shown["document"].startswith("# Crotamine") and shown["document_characters_in_all"] == len(shown["document"])
    assert shown["statements"] == []


def test_a_check_the_report_fails_is_final_since_the_service_takes_no_second_instruction() -> None:
    model = Scripted(respond=lambda system, user: json.dumps({"reasons": ["off-the-subject"]}))
    ledger, _, number, run, at, _ = launched(
        conformance=lambda brief, result, document=None: conformance.reading(model, brief, result, document))
    assert run.go() == EXIT_REJECTED
    after = view(ledger, number)
    kinds = [reply.event.event_kind for _, reply in after.replies]
    assert "result-sent-back" not in kinds and kinds[-1] == "result-rejected"
    assert (after.state, after.replies[-1][1].cause) == ("failed", "result-rejected")
    # One job was asked of the service, and no second.
    assert [call[:2] for call in at.calls].count(("POST", "/jobs")) == 1 and after.launches == 1


def test_a_job_the_service_fails_is_asked_for_again_by_the_blackboard_itself_once() -> None:
    at = Service(jobs=[["running", "failed"], ["running", "completed"]])
    ledger, board, number, run, _, jobs = launched(at)
    assert run.go() == 17 and jobs == ["j-1", ""]
    after = view(ledger, number)
    said = [reply for _, reply in after.replies if reply.cause == "outside-job-failed"]
    assert len(said) == 1 and (said[0].outside_job.service, said[0].outside_job.id) == ("openscientist", "j-1")
    # Nobody is asked to do anything: the blackboard started the run again by itself.
    assert (after.state, after.run_id, after.automatic) == ("launching", "r-0001-02", True)
    again, jobs = the_run(ledger, board, number, at, "r-0001-02")
    assert again.go() == 0 and view(ledger, number).state == "done"
    # The second run asked after the first job, found it failed, and asked for another.
    assert any(entry["body"] == "outside-job-not-picked-up" for entry in again.log)
    assert at.taken_jobs == 2 and jobs == ["j-2", ""] and not at.told_to_stop


def test_a_second_failure_is_final_and_says_so() -> None:
    at = Service(jobs=[["failed"], ["failed"]])
    ledger, board, number, run, _, _ = launched(at)
    assert run.go() == 17
    again, _ = the_run(ledger, board, number, at, "r-0001-02")
    assert again.go() == 17
    after = view(ledger, number)
    assert (after.state, after.launches, after.replies[-1][1].cause) == ("failed", 2, "outside-job-failed")
    assert "The outside service's job ended without a result." in ledger.issue(number).comments[-1].body
    assert "as its job `j-2`" in ledger.issue(number).comments[-1].body


def test_a_job_that_ends_with_no_report_is_a_failed_job() -> None:
    ledger, _, number, run, _, _ = launched(Service(files=bundle(report=None)))
    assert run.go() == 17
    assert [reply.cause for _, reply in view(ledger, number).replies if reply.cause] == ["outside-job-failed"]


def test_a_service_that_does_not_take_the_job_is_tried_again_once_by_the_blackboard() -> None:
    ledger, _, number, run, _, jobs = launched(Service(taken=502))
    assert run.go() == 13
    after = view(ledger, number)
    assert after.state == "launching" and after.run_id == "r-0001-02" and after.automatic
    assert jobs == []


def test_a_key_the_service_does_not_admit_ends_the_run_as_not_set_up() -> None:
    ledger, _, number, run, _, _ = launched(Service(taken=403))
    assert run.go() == 15
    after = view(ledger, number)
    assert (after.state, after.replies[-1][1].cause, after.launches) == ("failed", "setup", 1)


def test_a_run_given_no_key_ends_as_not_set_up_and_asks_the_service_nothing() -> None:
    ledger, _, number, run, at, _ = launched(key=False)
    assert run.go() == 15 and at.calls == []
    assert view(ledger, number).replies[-1][1].cause == "setup"


def test_a_job_that_outlasts_the_runs_time_is_left_running_and_collected_by_the_run_that_follows() -> None:
    # The run's time is 3,600 seconds; the run gives the job up 300 seconds before that.
    at = Service(states=["running"])
    ledger, board, number, run, _, jobs = launched(at, step=200)
    assert run.go() == 22
    # The job is not told to stop, and its id is kept: only a person's stop ends it.
    assert not at.told_to_stop and jobs == ["j-1"]
    gave_up = next(entry for entry in run.log if entry["body"] == "outside-job-over-time")
    assert gave_up["attributes"]["status"] == "running", "where the job stood when the run gave up is on the record"
    assert any(entry["body"] == "outside-job-standing" for entry in run.log)
    after = view(ledger, number)
    assert (after.state, after.run_id, after.automatic) == ("launching", "r-0001-02", True)
    # What people are told is true: nothing failed at the service, and the job is still there.
    ended = next(reply for _, reply in reversed(after.replies) if reply.cause is not None)
    assert ended.cause == "outside-job-still-out"
    told = next(comment.body for comment, reply in reversed(after.replies) if reply.cause is not None)
    assert "Nothing failed" in told and "ended without a result" not in told
    # The blackboard gives the run that follows the job the first one left, as that run's own status said.
    earlier = yaml.safe_load(ledger.read(board.repository(number), "brief/r-0001-02/earlier.yaml"))
    assert earlier["runs"][0]["outside_job"] == {"service": "openscientist", "id": "j-1"}
    at.jobs[0][:] = ["running", "completed"]
    again, jobs = the_run(ledger, board, number, at, "r-0001-02")
    assert again.go() == 0 and view(ledger, number).state == "done"
    # No second job was asked for: the first was waited for and collected.
    assert at.taken_jobs == 1 and jobs == ["j-1", ""]
    assert any(entry["body"] == "outside-job-picked-up" for entry in again.log)
    result = yaml.safe_load(ledger.read(board.repository(number), "runs/r-0001-02/result.yaml"))
    assert result["outside_job"] == {"service": "openscientist", "id": "j-1"}


def test_a_job_still_at_the_service_is_asked_after_again_and_again_by_the_blackboard_itself() -> None:
    """A service's queue held one job for more than an hour and fifty
    minutes. Two runs waited fifty-five minutes each and gave up, the
    blackboard stopped there, and people were told "the outside service's
    job ended without a result", which it had not: the job finished later
    and was collected in four seconds by a run a person had to ask for
    (2026-12-25). Asking after a job costs nothing at the service, and
    nobody can do more by hand than say "ask again"."""
    from catcore.blackboard.view import starts_again
    from catcore.contracts import causes

    at = Service(states=["queued"])
    ledger, board, number, run, _, _ = launched(at, step=200)
    assert run.go() == 22
    most = causes.LAUNCHES["outside-job-still-out"]
    assert most >= 8
    for n in range(2, most + 1):
        after = view(ledger, number)
        assert (after.state, after.run_id, after.automatic) == ("launching", f"r-0001-{n:02d}", True), n
        again, _ = the_run(ledger, board, number, at, f"r-0001-{n:02d}", step=200)
        if n < most:
            assert again.go() == 22
            assert starts_again(view(ledger, number)) or view(ledger, number).state == "launching"
    # The service finishes the job while the last of them waits, and that run returns its report.
    at.jobs[0][:] = ["queued", "running", "completed"]
    assert again.go() == 0 and view(ledger, number).state == "done"
    assert at.taken_jobs == 1, "one job was asked for, however many runs waited for it"

    # And where it never does, the blackboard stops at that many, and says what is so.
    slow = Service(states=["queued"])
    ledger, board, number, run, _, _ = launched(slow, step=200)
    run.go()
    for n in range(2, most + 1):
        the_run(ledger, board, number, slow, f"r-0001-{n:02d}", step=200)[0].go()
    last = view(ledger, number)
    assert last.state == "failed" and last.launches == most and not starts_again(last)
    assert slow.taken_jobs == 1 and not slow.told_to_stop


def test_a_class_at_an_outside_service_keeps_its_own_time_where_a_brief_names_a_shorter_one() -> None:
    """Nothing of this system's stops a job at the service when a run's time
    is up, so a shorter time bounds no work. cat gave such a run one hour
    where its class would have had the installation's six (2026-12-25)."""
    from catcore.contracts import model
    from catcore.rules.resources import time_of

    shipped = parse((Path(__file__).resolve().parents[2] / "skeleton" / "runner-templates" / "classes"
                     / "OpenScientist.yaml").read_text(), "RunnerClassDefinition")
    assert shipped.default_limits is not None and shipped.default_limits.time_s == 18000
    assert time_of(model.Limits(time_s=3600), shipped, 21600) == 18000, "the class's own, not the Brief's shorter one"
    assert time_of(model.Limits(), shipped, 21600) == 18000
    assert time_of(model.Limits(time_s=20000), shipped, 21600) == 20000, "a longer one is the Brief's to ask"
    # A class that does its own work is held to the time its Brief names.
    own = parse(RESEARCHER, "RunnerClassDefinition") if isinstance(RESEARCHER, str) else RESEARCHER
    assert own.service is None and time_of(model.Limits(time_s=600), own, 21600) == 600
    # And a class at a service that names no time of its own takes the Brief's.
    bare = shipped.model_copy(update={"default_limits": None})
    assert time_of(model.Limits(time_s=3600), bare, 21600) == 3600 and time_of(model.Limits(), bare, 21600) == 21600


def test_a_service_that_stops_answering_is_given_up_and_its_job_is_left_for_the_run_that_follows() -> None:
    at = Service(answers=False)
    ledger, board, number, run, _, jobs = launched(at)
    assert run.go() == 17
    assert jobs == ["j-1"] and not at.told_to_stop
    assert [path for _, path, _ in at.calls].count("/jobs/j-1/status") == service.POLLS_LOST
    assert view(ledger, number).run_id == "r-0001-02"
    # The service answers again: the run that follows collects the same job.
    at.answers = True
    at.jobs[0][:] = ["completed"]
    again, _ = the_run(ledger, board, number, at, "r-0001-02")
    assert again.go() == 0 and at.taken_jobs == 1


def test_the_service_is_not_sent_what_was_given_with_the_request_and_the_result_says_so() -> None:
    ledger, board, number, run, at, _ = launched(given={"plan.md": "The plan: look at ion channels first.\n"})
    assert run.go() == 0
    assert "ion channels" not in at.asked
    result = yaml.safe_load(ledger.read(board.repository(number), "runs/r-0001-01/result.yaml"))
    assert result["could_not"][0]["what"] == "Give the outside service the 1 file(s) given with the request."


def test_the_service_is_sent_the_runs_kits_as_text() -> None:
    made = parse(brief(1, runner_class="OpenScientist", latitude="open", context="For a grant report.",
                       limits={"may_read": ["https://example.org/crotamine"]}), "Brief")
    guide = engines.Guide(name="literature-search", description="How this group searches.",
                          body="Search the publisher's own pages first.")
    asked, cut = service.question(made, [guide])
    assert "Context:\nFor a grant report." in asked and "- https://example.org/crotamine" in asked
    assert "## literature-search\nSearch the publisher's own pages first." in asked and not cut
    long = engines.Guide(name="long", description="Long.", body="x" * (service.KITS_MAX_CHARS + 1))
    assert service.question(made, [long])[1] is True


def test_a_class_whose_service_the_settings_do_not_name_is_refused_at_the_brief() -> None:
    ledger = MemoryLedger()
    board = Blackboard(ledger, SETTINGS.model_copy(update={"services": None}), {"OpenScientist": OUTSIDE},
                       trail=ledger.trail, now=ledger.now, sleep=lambda _: None)
    number = ledger.opens("What is crotamine?")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number, runner_class="OpenScientist", latitude="open")))
    after = view(ledger, number)
    assert after.state == "filed"
    assert "settings do not name" in ledger.issue(number).comments[-1].body


def test_a_service_taken_out_of_the_settings_after_the_brief_refuses_the_go_ahead() -> None:
    ledger = MemoryLedger()
    board = Blackboard(ledger, SETTINGS, {"OpenScientist": OUTSIDE}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None)
    number = ledger.opens("What is crotamine?")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number, runner_class="OpenScientist", latitude="open")))
    board.settings = SETTINGS.model_copy(update={"services": None})
    say(ledger, board, number, "/go")
    after = view(ledger, number)
    assert after.state == "briefed" and after.launches == 0


def test_a_result_of_such_a_class_that_returns_no_document_is_rejected() -> None:
    from .drive import push_result

    ledger = MemoryLedger()
    board = Blackboard(ledger, SETTINGS, {"OpenScientist": OUTSIDE}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None)
    number = ledger.opens("What is crotamine?")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number, runner_class="OpenScientist", latitude="open")))
    say(ledger, board, number, "/go")
    push_result(ledger, board, number, runner_class="OpenScientist")
    last = view(ledger, number).replies[-1][1]
    assert last.event.event_kind == "result-rejected"
    assert "result.deliverable-missing" in [check.name for check in last.failed_checks]


def test_a_returned_file_that_the_manifest_does_not_list_fails_its_check() -> None:
    from .drive import push_result

    ledger = MemoryLedger()
    board = Blackboard(ledger, SETTINGS, {"OpenScientist": OUTSIDE}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None)
    number = ledger.opens("What is crotamine?")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number, runner_class="OpenScientist", latitude="open")))
    say(ledger, board, number, "/go")
    push_result(ledger, board, number, runner_class="OpenScientist",
                artifacts=[{"path": "runs/r-0001-01/report.pdf"}])
    names = [check.name for check in view(ledger, number).replies[-1][1].failed_checks]
    assert "manifest.returned-file-not-listed" in names


def test_cat_reads_the_document_a_run_returned_at_the_commit_the_blackboard_pinned() -> None:
    from types import SimpleNamespace

    from catcore.blackboard.client import Client
    from catcore.cat import tools

    from .board import LEDGER, OWN, As

    long = REPORT + ("A further sentence of the report. " * 1000)
    ledger, board, number, run, _, _ = launched(Service(files=bundle(long)))
    assert run.go() == 0
    client = Client(As(ledger, "example-cat[bot]"), blackboard=OWN)
    whole = client.returned_document(number)
    assert whole is not None and whole.startswith("# Crotamine") and len(whole) > tools.DOCUMENT
    # A change to the file after the acceptance is not what cat reads.
    ledger.runner_writes(board.repository(number), {"runs/r-0001-01/report.md": "Something else.\n"})
    assert client.returned_document(number) == whole

    context = tools.Context(client=client, slack=SimpleNamespace(), thread=SimpleNamespace(), account="example-cat[bot]",
                            ledger=LEDGER, classes=("OpenScientist",), answered=lambda *_: None, now=ledger.now)
    first = tools.read_result(context, number)
    assert first["statements"] == [] and first["document"]["characters"] == len(whole)
    assert first["document"]["text"] == whole[:tools.DOCUMENT] and "No claim in it carries a receipt" in first["document"]["note"]
    rest = tools.read_result(context, number, start=first["document"]["more_from_character"])
    assert rest["document"]["text"] == whole[tools.DOCUMENT:2 * tools.DOCUMENT]


def test_a_run_that_returns_findings_has_no_document_for_cat() -> None:
    from catcore.blackboard.client import Client

    from .board import OWN, As
    from .drive import push_result, to

    ledger, board, number = to("running")
    push_result(ledger, board, number)
    assert Client(As(ledger, "example-cat[bot]"), blackboard=OWN).returned_document(number) is None


def test_a_job_the_service_names_in_no_usable_way_is_not_asked_after() -> None:
    at = Service()
    taken = at.call

    def call(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, bytes]:
        if (method, path) == ("POST", "/jobs"):
            at.calls.append((method, path, body))
            return 201, json.dumps({"id": "../../admin"}).encode()
        return taken(method, path, body)

    ledger, _, number, run, _, jobs = launched(at)
    run.reach = lambda where: call
    assert run.go() == 17
    assert [path for _, path, _ in at.calls] == ["/jobs"] and jobs == []
    assert any(entry["body"] == "outside-job-not-named" for entry in run.log)
    # Nothing names the job, so the run that follows is told of none.
    status = yaml.safe_load(ledger.read(view(ledger, number).launch_pin.repository if view(ledger, number).launch_pin
                                        else "example-org/r-0001", "status/r-0001-01.json", "run-status"))
    assert "outside_job" not in status


def test_a_run_started_again_after_its_service_left_the_settings_ends_as_not_set_up() -> None:
    ledger, board, number, run, _, _ = launched(Service(taken=502))
    board.settings = SETTINGS.model_copy(update={"services": None})
    assert run.go() == 13
    after = view(ledger, number)
    # The blackboard recorded the second launch, could not start it, and said why.
    assert (after.state, after.run_id, after.replies[-1][1].cause) == ("failed", "r-0001-02", "setup")
    assert ledger.read(board.repository(number), "brief/r-0001-02/envelope.yaml") is None
    assert len(ledger.dispatches) == 1


def test_a_document_that_is_not_the_one_its_result_names_is_not_given_to_cat() -> None:
    from catcore.blackboard.client import Client

    from .board import OWN, As

    ledger, _, number, run, _, _ = launched()
    assert run.go() == 0

    class Changed:
        """The ledger as cat reaches it, with the report read as something else."""

        def __init__(self) -> None:
            self.as_cat = As(ledger, "example-cat[bot]")

        def __getattr__(self, name: str) -> Any:
            return getattr(self.as_cat, name)

        def read(self, repository: str, path: str, ref: str | None = None) -> bytes | None:
            found = self.as_cat.read(repository, path, ref)
            return found + b"more" if found is not None and path.endswith("/report.md") else found

    assert Client(Changed(), blackboard=OWN).returned_document(number) is None  # type: ignore[arg-type]


def test_the_jobs_files_are_asked_for_again_before_they_are_given_up() -> None:
    at = Service()
    taken, refusals = at.call, [502, 0]

    def call(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, bytes]:
        if path.endswith("/artifacts") and refusals:
            at.calls.append((method, path, body))
            return refusals.pop(0), b""
        return taken(method, path, body)

    ledger, _, number, run, _, _ = launched(at)
    run.reach = lambda where: call
    assert run.go() == 0 and view(ledger, number).state == "done"
    assert [path for _, path, _ in at.calls].count("/jobs/j-1/artifacts") == 3


def test_files_that_did_not_come_are_fetched_by_the_run_that_follows_from_the_same_job() -> None:
    at = Service()
    taken, refuse = at.call, [True]

    def call(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, bytes]:
        if path.endswith("/artifacts") and refuse[0]:
            at.calls.append((method, path, body))
            return 503, b""
        return taken(method, path, body)

    ledger, board, number, run, _, _ = launched(at)
    run.reach = lambda where: call
    assert run.go() == 17
    assert [path for _, path, _ in at.calls].count("/jobs/j-1/artifacts") == service.FILES_ATTEMPTS
    assert view(ledger, number).run_id == "r-0001-02"
    refuse[0] = False
    again, _ = the_run(ledger, board, number, at, "r-0001-02")
    assert again.go() == 0 and view(ledger, number).state == "done"
    # The job that had finished was collected: nothing was asked of the service twice.
    assert at.taken_jobs == 1


def test_a_changed_brief_is_asked_as_a_new_job_and_the_earlier_job_is_not_picked_up() -> None:
    at = Service(jobs=[["failed"], ["failed"], ["completed"]])
    ledger, board, number, run, _, _ = launched(at)
    assert run.go() == 17
    again, _ = the_run(ledger, board, number, at, "r-0001-02")
    assert again.go() == 17 and view(ledger, number).state == "failed"
    # Another question is another job: what the earlier runs left answers the earlier Brief.
    at.jobs[1][:] = ["completed"]
    changed = brief(number, runner_class="OpenScientist", latitude="open", task="Another question entirely.")
    say(ledger, board, number, ask("file_brief", brief=changed))
    say(ledger, board, number, "/retry")
    assert view(ledger, number).run_id == "r-0001-03"
    earlier = yaml.safe_load(ledger.read(board.repository(number), "brief/r-0001-03/earlier.yaml"))
    assert not any("outside_job" in one for one in earlier["runs"])
    third, _ = the_run(ledger, board, number, at, "r-0001-03")
    assert third.go() == 0 and at.taken_jobs == 3
    assert [body["research_question"].split("\n")[0] for method, path, body in at.calls
            if (method, path) == ("POST", "/jobs")][-1] == "Another question entirely."


def test_a_persons_stop_is_said_in_the_runs_repository_and_nothing_else_is() -> None:
    ledger, board, number, _, _, _ = launched()
    repository = board.repository(number)
    assert ledger.read(repository, "blackboard/r-0001-01/stopped") is None
    say(ledger, board, number, "/stop")
    assert ledger.read(repository, "blackboard/r-0001-01/stopped") == b"r-0001-01\n"
    assert view(ledger, number).state == "cancelled" and ledger.cancelled

    # A run that reaches its time is ended by the blackboard too, and that is not a person's stop.
    ledger, board, number, _, _, _ = launched()
    ledger.later(SETTINGS.limits.run_time_s + 60)
    board.tick()
    after = view(ledger, number)
    assert (after.runs["r-0001-01"].outcome, after.state, after.run_id, after.automatic) == (
        "timed-out", "launching", "r-0001-02", True)
    assert ledger.read(board.repository(number), "blackboard/r-0001-01/stopped") is None


def test_a_part_that_follows_an_outside_run_is_given_the_report_itself() -> None:
    from .test_parts import later, part

    ledger = MemoryLedger()
    board = Blackboard(ledger, SETTINGS, {"OpenScientist": OUTSIDE, "Researcher": RESEARCHER}, trail=ledger.trail, now=ledger.now,
                       sleep=lambda _: None)
    whole = ledger.opens("Carry out the brief", ask("submit_request", request=request()))
    board.input(whole)
    one = part(ledger, board, whole, "The report")
    say(ledger, board, one, ask("file_brief", brief=brief(one, runner_class="OpenScientist", latitude="open")))
    two = later(ledger, board, whole, one)
    say(ledger, board, two, "/go")
    say(ledger, board, one, "/go")
    run, _ = the_run(ledger, board, one, Service(), f"r-{one:04d}-01")
    assert run.go() == 0
    # The part that follows was started, and holds the report beside the record of the result.
    after = view(ledger, two)
    assert after.state == "launching"
    kept = {file.name: file for file in after.kept.files}
    assert sorted(kept) == [f"document-of-{one}.md", f"result-of-{one}.yaml"]
    report = ledger.read(after.kept.repository, kept[f"document-of-{one}.md"].path, after.kept.commit)
    assert report is not None and report.decode().startswith("# Crotamine")


def test_a_stop_of_a_run_that_is_at_no_outside_service_is_not_said_in_its_repository() -> None:
    from .drive import to

    ledger, board, number = to("running")
    say(ledger, board, number, "/stop")
    assert view(ledger, number).state == "cancelled"
    assert ledger.read(board.repository(number), "blackboard/r-0001-01/stopped") is None


def test_only_the_runs_own_word_for_its_own_service_names_a_job_to_the_run_that_follows() -> None:
    at = Service(jobs=[["failed"], ["completed"]])
    ledger, board, number, run, _, _ = launched(at)
    repository = board.repository(number)

    def started_again(record: dict[str, Any]) -> dict[str, Any]:
        """The second launch, after the first run's status said this."""
        status = {"kind": "StatusRecord", "contract_version": "0.1", "run_id": "r-0001-01",
                  "runtime": "external-service", "state": "failed", "phase": "at-the-service",
                  "started_at": "2026-12-08T12:00:00Z", "updated_at": "2026-12-08T12:00:30Z",
                  "heartbeat_interval_s": 120, "seq": 9, **record}
        ledger.runner_writes(repository, {"status/r-0001-01.json": json.dumps(status)}, branch="run-status")
        say(ledger, board, number, "/retry")
        latest = view(ledger, number).run_id
        return yaml.safe_load(ledger.read(repository, f"brief/{latest}/earlier.yaml"))["runs"][0]

    assert run.go() == 17
    again, _ = the_run(ledger, board, number, at, "r-0001-02")
    assert again.go() == 0
    # A status that names another run, or a job at another service, gives the next run nothing to ask after.
    assert "outside_job" not in started_again({"run_id": "r-0001-09", "outside_job": {"service": "openscientist", "id": "j-9"}})
    say(ledger, board, number, "/stop")
    assert "outside_job" not in started_again({"outside_job": {"service": "another", "id": "j-9"}})
    say(ledger, board, number, "/stop")
    assert started_again({"outside_job": {"service": "openscientist", "id": "j-9"}})["outside_job"]["id"] == "j-9"


def test_a_result_that_names_a_job_at_another_service_fails_its_check() -> None:
    from .drive import push_result

    ledger = MemoryLedger()
    board = Blackboard(ledger, SETTINGS, {"OpenScientist": OUTSIDE}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None)
    number = ledger.opens("What is crotamine?")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number, runner_class="OpenScientist", latitude="open")))
    say(ledger, board, number, "/go")
    push_result(ledger, board, number, runner_class="OpenScientist", outside_job={"service": "another", "id": "j-1"})
    names = [check.name for check in view(ledger, number).replies[-1][1].failed_checks]
    assert "result.outside-job-of-another-service" in names
