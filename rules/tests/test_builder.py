"""A run that builds something, with the blackboard: the tests pushed before
the building, the product, its tests run again in a job of the request's
repository, and the verdicts that follow. The harness, the engine around
its agent, and the replay are the real ones; the agent and the model are
handed what to do."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from catcore.contracts import causes, parse, validate
from catcore.model import Scripted
from catcore.rules.blackboard import Blackboard
from catcore.runner import acceptance
from catcore.runner.harness import EXIT_REJECTED, Run
from catcore.runner.workshop import Workshop

from .board import MemoryLedger, ask, brief
from .drive import EXAMPLES, SETTINGS, say, view

#: These build real products and run their tests again, which is the slow
#: work in the suite. `-m "not builder"` leaves them out of a gate that cannot
#: have broken building; a release runs everything.
pytestmark = pytest.mark.builder
from .test_with_runner import InItsRepository

# The class as its example has it, but as a job of the request's repository: nothing here needs a machine.
BUILDER = parse((EXAMPLES / "runner-class-definition-builds.yaml").read_text(),
                "RunnerClassDefinition").model_copy(update={"runtimes": ["actions-job"]})
COUNT = "import sys\nprint(len(open(sys.argv[1]).read().splitlines()))\n"
CHECK = ("import subprocess, sys\nopen('three.txt', 'w').write('a\\nb\\nc\\n')\n"
         "out = subprocess.run([sys.executable, 'count.py', 'three.txt'], capture_output=True, text=True)\n"
         "sys.exit(0 if out.stdout.strip() == '3' else 1)\n")
TESTS = json.dumps({"tests": [{"checks": "count.py prints the number of lines of a file.",
                               "command": "python acceptance/check.py"}],
                    "files": [{"name": "check.py", "content": CHECK}]})
REPORT = json.dumps({"attempted": "A program that prints a word.", "needed_to_finish": "To count the lines."})
RUN = "r-0001-01"


def client_reads_no_report(trial) -> bool:  # type: ignore[no-untyped-def]
    """An accepted product is a result, and no report of failure."""
    from catcore.blackboard.client import Client

    from .board import OWN

    return Client(trial.ledger, blackboard=OWN).failure_report(trial.number) is None


class Said:
    type = "ai"
    content = "count.py prints the number of lines of the file it is given."

    def __init__(self) -> None:
        self.usage_metadata = {"input_tokens": 100, "output_tokens": 20}


class Agent:
    """Stands in for the agent: at each turn it puts the next files it was handed into the workshop."""

    def __init__(self, shop: Workshop, turns: list[dict[str, str] | None]) -> None:
        self.shop, self.turns, self.given = shop, turns, []

    def take_tools(self, tools: dict[str, Any]) -> None:
        self.tools = tools

    def stream(self, state: dict, config: dict, stream_mode: str):  # type: ignore[no-untyped-def]
        self.given.append(state["messages"])
        act = self.turns.pop(0) if self.turns else None
        if callable(act):
            act(self.tools)   # a turn in which it calls a tool
        elif act:
            self.shop.put({name: content.encode() for name, content in act.items()}, self.shop.product)
        yield {"messages": [*state["messages"], Said()]}


class Trial:
    """A request for a product, launched, with its runner ready to go."""

    def __init__(self, tmp_path: Path, turns: list[dict[str, str] | None], *, answers: list[str] | None = None,
                 replays: list[Any] | None = None, time_s: int | None = 3000, **options: Any) -> None:
        self.tmp = tmp_path
        self.ledger = MemoryLedger()
        self.board = Blackboard(self.ledger, SETTINGS, {"Builder": BUILDER}, trail=self.ledger.trail, now=self.ledger.now,
                                sleep=lambda _: None, **options)
        self.number = self.ledger.opens("A program that counts lines")
        self.board.input(self.number)
        limits = {"time_s": time_s} if time_s else {}
        made = brief(self.number, runner_class="Builder", limits=limits,
                     task="A program count.py that prints the number of lines of the file it is given.")
        say(self.ledger, self.board, self.number, ask("file_brief", brief=made))
        say(self.ledger, self.board, self.number, "/go")
        self.name = self.board.repository(self.number)
        self.repository = InItsRepository(self.ledger, self.board, self.name)
        self.shop = Workshop(tmp_path / "work", separate=False)
        self.replay_shop = Workshop(tmp_path / "again", separate=False)
        self.agent = Agent(self.shop, turns)
        self.asked = Scripted(answers=list(answers if answers is not None else [TESTS]))
        #: What each replay is made to leave, in turn: None for the real replay, a dict for a report as
        #: given, and "nothing" for a job that failed and left none.
        self.replays = list(replays or [])
        self.replayed: list[dict[str, Any]] = []
        ticks = iter(range(0, 10_000_000, 5))
        self.run = Run(run_id=RUN, repository=self.repository, publish=self.repository.publish,
                       asked=self.asked, builds=lambda: (self.shop, None), agent=self.agent,
                       sleep=lambda _: self.jobs(), clock=lambda: next(ticks), poll_s=0)

    def jobs(self) -> None:
        """What GitHub would do while the runner waits: each replay that was asked for is run, on a
        checkout of the repository at its commit, and its end is told to the blackboard."""
        for run in [r for r in self.ledger.repos[self.name].runs if r.name.startswith("replay ") and r.status != "completed"]:
            _, run_id, commit = run.name.split()
            handed = self.replays.pop(0) if self.replays else None
            if handed == "nothing":
                self.ledger.ends(self.name, run.id, conclusion="failure")
            else:
                report = self.real_replay(run_id, commit)
                if isinstance(handed, dict):
                    report = {**report, **handed}
                self.replayed.append(report)
                self.ledger.ends(self.name, run.id, replayed=report)
            self.board.run_ended(self.name)

    def real_replay(self, run_id: str, commit: str) -> dict[str, Any]:
        checkout = self.tmp / f"checkout-{commit[:8]}"
        for path, content in self.ledger.repos[self.name].commits[commit].items():
            (checkout / path).parent.mkdir(parents=True, exist_ok=True)
            (checkout / path).write_bytes(content)
        return acceptance.replay(checkout, run_id, commit, self.replay_shop)

    def read(self, path: str) -> Any:
        return yaml.safe_load(self.ledger.read(self.name, path))

    @property
    def view(self):  # type: ignore[no-untyped-def]
        return view(self.ledger, self.number)

    @property
    def kinds(self) -> list[str]:
        return [reply.event.event_kind for _, reply in self.view.replies]


def test_the_tests_first_push_is_held_by_the_blackboard_and_not_asked_of_the_repository(tmp_path: Path) -> None:
    """The run's token reaches its repository, and the agent that builds is
    given the machine, so "which commit pushed the tests first" is an answer
    the agent can rewrite. The harness reports the commit before it builds
    anything -- before the agent exists -- and the blackboard keeps the
    first value it is told. The repository is asked only where nothing was
    kept, which is any run of a release that did not report it."""
    from catcore.rules.blackboard import _tests_commit_at

    trial = Trial(tmp_path, [{"count.py": COUNT}])
    assert trial.run.go() == 0 and trial.view.state == "done"

    path = f"runs/{RUN}/tests/tests.yaml"
    kept = trial.ledger.trail.facts(trial.number).get(_tests_commit_at(RUN))
    assert kept and kept == trial.ledger.first_commit(trial.name, path), "held, and the same as the truth"

    # What the store holds cannot be moved by being told again.
    trial.ledger.trail.remember(trial.number, _tests_commit_at(RUN), "0000000")
    assert trial.ledger.trail.facts(trial.number)[_tests_commit_at(RUN)] == kept

    # Now the repository answers as a rewritten history would: the Result's
    # own commit is where the tests "first" appear, which is the shape that
    # makes `builder.tests-not-pushed-before` fire.
    result_at = trial.ledger.last_commit(trial.name, f"runs/{RUN}/result.yaml")
    trial.ledger.first_commit = lambda repository, p: result_at  # type: ignore[method-assign]

    _, failed = trial.board._tests_as_pushed(trial.name, result_at, RUN, first=kept)
    assert failed == [], "the commit the blackboard kept is the first push, whatever the repository now says"
    _, without = trial.board._tests_as_pushed(trial.name, result_at, RUN)
    assert [one.check for one in without] == ["builder.tests-not-pushed-before"], \
        "and asking the repository is what the rewrite defeats"


def test_a_launch_of_a_class_that_builds_places_the_lines_that_run_its_tests_again(tmp_path: Path) -> None:
    trial = Trial(tmp_path, [], time_s=None)
    lines = trial.ledger.read(trial.name, ".github/workflows/replay.yml").decode()
    assert f"uses: {SETTINGS.core.owner}/{SETTINGS.core.repository}/.github/workflows/replay.yml@{SETTINGS.core.tag}" in lines
    assert "run-name: replay ${{ inputs.run_id }} ${{ inputs.commit }}" in lines
    assert "secrets" not in lines and "contents: read" in lines and SETTINGS.core.image_digest in lines
    # A Brief that names no time has its class's time, not the installation's most.
    assert trial.read(f"brief/{RUN}/envelope.yaml")["limits"]["time_s"] == 3000


def test_a_product_is_accepted_when_its_tests_pushed_before_it_pass_when_run_again(tmp_path: Path) -> None:
    trial = Trial(tmp_path, [{"count.py": COUNT}])
    assert trial.run.go() == 0
    assert trial.view.state == "done" and trial.kinds[-1] == "result-accepted"
    result = trial.read(f"runs/{RUN}/result.yaml")
    assert [one["path"] for one in result["artifacts"]] == [f"runs/{RUN}/product/count.py"]
    assert result["tests"]["path"] == f"runs/{RUN}/tests/tests.yaml" and result["tested"][0]["passed"] is True
    # The tests were pushed in a commit of their own, before the Result's, and are in its manifest as proof.
    repo = trial.ledger.repos[trial.name]
    first = trial.ledger.first_commit(trial.name, f"runs/{RUN}/tests/tests.yaml")
    assert repo.order.index(first) < repo.order.index(trial.ledger.first_commit(trial.name, f"runs/{RUN}/result.yaml"))
    roles = {entry["path"]: entry["role"] for entry in trial.read(f"runs/{RUN}/manifest.yaml")["files"]}
    assert roles[f"runs/{RUN}/tests/tests.yaml"] == "proof" and roles[f"runs/{RUN}/product/count.py"] == "deliverable"
    # The verdict went by the tests run again, in a job asked for once for that push.
    assert len(trial.replayed) == 1 and trial.replayed[0]["ran"][0]["passed"] is True
    acceptance_ = trial.read(f"blackboard/{RUN}/acceptance.yaml")
    assert {"tests", "form", "manifest"} <= {check["name"] for check in acceptance_["checks"] if check["passed"]}
    pin = trial.view.replies[-1][1].pin
    assert f"runs/{RUN}/tests/tests.yaml" in [file.path for file in pin.files]
    # The runner said where it was as it went.
    notes = [entry["body"] for entry in trial.run.log]
    assert notes.index("tests-pushed") < notes.index("tests-run") < notes.index("pushed")
    assert client_reads_no_report(trial)
    # A caller reads the product as the pin vouches for it: where it is, its files, what its tests check.
    from catcore.blackboard.client import Client

    from .board import OWN

    product = Client(trial.ledger, blackboard=OWN).product(trial.number)
    assert product is not None and product["files"] == ["count.py"] and product["directory"] == f"runs/{RUN}/product"
    assert product["commit"] == pin.commit and product["tests"][0]["checks"].startswith("count.py prints")


def test_nothing_is_decided_until_the_tests_have_been_run_again(tmp_path: Path) -> None:
    trial = Trial(tmp_path, [{"count.py": COUNT}])
    trial.run.sleep = lambda _: None   # no job runs
    trial.run.clock = iter(range(0, 10_000_000, 400)).__next__
    assert trial.run.go() != 0   # the runner's own time ran out, waiting
    assert trial.view.state == "running" and trial.ledger.read(trial.name, f"blackboard/{RUN}/acceptance.yaml") is None
    asked = [d for d in trial.ledger.dispatches if d[1] == "replay.yml"]
    assert len(asked) == 1 and asked[0][3]["run_id"] == RUN
    # The timer's pass does not ask for a second while the first is under way; when it ends, the pass decides.
    trial.board.sweep(trial.ledger.now())
    assert len([d for d in trial.ledger.dispatches if d[1] == "replay.yml"]) == 1
    run = trial.ledger.repos[trial.name].runs[0]
    trial.ledger.ends(trial.name, run.id, replayed=trial.real_replay(RUN, run.name.split()[2]))
    trial.board.sweep(trial.ledger.now())
    assert trial.view.state == "done"


def test_a_product_whose_tests_fail_when_run_again_is_sent_back_once_and_then_judged_again(tmp_path: Path) -> None:
    failing = {"ran": [{"id": "t1", "passed": False, "exit": 1}]}
    trial = Trial(tmp_path, [{"count.py": COUNT}, None], replays=[failing])
    assert trial.run.go() == 0
    assert trial.kinds[-2:] == ["result-sent-back", "result-accepted"]
    sent_back = trial.view.replies[-2][1]
    assert [(c.name, c.where) for c in sent_back.failed_checks] == [("builder.test-fails-when-run-again", "tests[t1]")]
    # The builder was told what its work was sent back for.
    assert "builder.test-fails-when-run-again at tests[t1]" in trial.agent.given[1][0]["content"]
    # Sent back and failing again, it is rejected.
    again = Trial(tmp_path / "b", [{"count.py": COUNT}, None], replays=[failing, failing])
    assert again.run.go() == EXIT_REJECTED
    last = again.view.replies[-1][1]
    assert (again.view.state, last.cause) == ("failed", "result-rejected")


def test_a_report_that_the_product_does_not_pass_is_checked_and_when_right_is_how_the_run_ended(tmp_path: Path) -> None:
    trial = Trial(tmp_path, [{"count.py": "print('four')\n"}], answers=[TESTS, REPORT])
    assert trial.run.go() == causes.EXIT_CODES["tests-not-passed"]
    last = trial.view.replies[-1][1]
    assert (trial.view.state, last.outcome, last.cause) == ("failed", "failed", "tests-not-passed")
    assert [(c.name, c.where) for c in last.failed_checks] == [("builder.test-fails-when-run-again", "tests[t1]")]
    text = trial.ledger.issue(trial.number).comments[-1].body
    assert "does not pass its tests" in text and f"runs/{RUN}/result.yaml" in text
    # The report is in the Result, with the product as it stands; the verdict says the run ended, and why.
    result = trial.read(f"runs/{RUN}/result.yaml")
    assert result["failure"]["needed_to_finish"] == "To count the lines." and result["artifacts"]
    verdict = trial.read(f"blackboard/{RUN}/acceptance.yaml")
    assert validate(verdict, kind="Acceptance").ok and (verdict["verdict"], verdict["cause"]) == ("rejected", "tests-not-passed")
    # It is not started again by the blackboard: the report is for a person, or cat, to read first.
    assert trial.view.launches == 1 and trial.kinds[-1] == "result-rejected"
    # The blackboard vouches for what the run returned with its report, as that and not as a result:
    # a caller reads what was tried and what would be needed from the commit the reply pins.
    from catcore.blackboard.client import Client

    from .board import OWN

    pin = trial.view.replies[-1][1].pin
    assert pin.purpose == "failure-report" and trial.view.runs[RUN].report == pin and trial.view.runs[RUN].acceptance is None
    client = Client(trial.ledger, blackboard=OWN)
    assert client.result(trial.number) is None and client.product(trial.number) is None
    report = client.failure_report(trial.number)
    assert report["cause"] == "tests-not-passed" and report["failure"]["needed_to_finish"] == "To count the lines."
    assert report["files"] == ["count.py"] and report["tests"] == [
        {"id": "t1", "checks": "count.py prints the number of lines of a file.", "passed": False}]
    assert "Its result, as pinned" in text or f"/tree/{pin.commit}" in text or pin.commit[:7] in text
    # cat's reading of a result gives the run's own report where there is no result, as the run's
    # account and material to read.
    from datetime import UTC, datetime

    from catcore.cat import tools

    ctx = tools.Context(client=client, slack=None, thread=None, account="example-cat[bot]",  # type: ignore[arg-type]
                        ledger=trial.board.ledger_name, classes=("Builder",), answered=lambda *a, **k: None,
                        now=lambda: datetime.now(UTC))
    told = tools.read_result(ctx, trial.number)
    assert (told["ended"], told["cause"]) == ("failed", "tests-not-passed")
    assert told["what_the_run_says"]["what_would_be_needed"] == "To count the lines."
    assert told["the_product_as_it_stands"]["where"].endswith(f"/tree/{pin.commit}/runs/{RUN}/product")
    assert "the run's own report" in told["note"] and ctx.reads == [{"failure_report": trial.number, "run": RUN}]
    # A file that is no longer what the pin names is not read.
    changed = yaml.safe_load(trial.ledger.read(trial.name, f"runs/{RUN}/result.yaml"))
    changed["failure"]["needed_to_finish"] = "Something else."
    trial.ledger.repos[trial.name].commits[pin.commit][f"runs/{RUN}/result.yaml"] = yaml.safe_dump(changed).encode()
    assert client.failure_report(trial.number) is None


def test_a_report_of_failure_whose_tests_pass_when_run_again_is_sent_back_and_the_product_returned(tmp_path: Path) -> None:
    trial = Trial(tmp_path, [{"count.py": "print('four')\n"}], answers=[TESTS, REPORT])
    # The product is put right behind the builder's back, after its last look: its report is then wrong.
    builds = trial.run.builds

    def building():  # type: ignore[no-untyped-def]
        made = builds()
        original = trial.shop.take

        def take(directory=None):  # type: ignore[no-untyped-def]
            trial.shop.put({"count.py": COUNT.encode()}, trial.shop.product)
            trial.shop.take = original
            return original(directory)

        trial.shop.take = take
        return made

    trial.run.builds = building
    assert trial.run.go() == 0
    assert trial.kinds[-2:] == ["result-sent-back", "result-accepted"]
    assert [c.name for c in trial.view.replies[-2][1].failed_checks] == ["builder.failure-not-found"]
    assert "failure" not in trial.read(f"runs/{RUN}/result.yaml")
    assert len(trial.agent.given) == 4   # the answer ran the tests and asked the builder for nothing more


def test_tests_changed_after_they_were_pushed_or_pushed_only_with_the_result_are_refused(tmp_path: Path) -> None:
    trial = Trial(tmp_path, [{"count.py": COUNT}])
    commit = trial.repository.commit

    def tampering(files: dict[str, bytes], message: str) -> str | None:
        if message.startswith("Result"):
            # The tests' record is pushed again with the Result, saying something else.
            record = trial.read(f"runs/{RUN}/tests/tests.yaml")
            record["tests"][0]["command"] = "true"
            files = {**files, f"runs/{RUN}/tests/tests.yaml": yaml.safe_dump(record).encode()}
        return commit(files, message)

    trial.repository.commit = tampering  # type: ignore[method-assign]
    assert trial.run.go() == EXIT_REJECTED
    failed = {c.name for _, reply in trial.view.replies for c in reply.failed_checks or []}
    assert failed & {"tests.not-as-named", "builder.tests-not-pushed-before"} and not trial.replayed

    # Changed in a commit of its own, between the first push and the Result: a test is not what it was.
    other = Trial(tmp_path / "b", [{"count.py": COUNT}])
    commit_b = other.repository.commit
    changed: dict[str, Any] = {}

    def swapping(files: dict[str, bytes], message: str) -> str | None:
        if message.startswith("Result") and not changed:
            record = other.read(f"runs/{RUN}/tests/tests.yaml")
            record["tests"][0]["command"] = "true"
            text = yaml.safe_dump(record).encode()
            changed["sha"] = __import__("hashlib").sha256(text).hexdigest()
            other.ledger.runner_writes(other.name, {f"runs/{RUN}/tests/tests.yaml": text})
            result = yaml.safe_load(files[f"runs/{RUN}/result.yaml"])
            result["tests"]["sha256"] = changed["sha"]
            manifest = yaml.safe_load(files[f"runs/{RUN}/manifest.yaml"])
            for entry in manifest["files"]:
                if entry["path"].endswith("tests/tests.yaml"):
                    entry["sha256"], entry["bytes"] = changed["sha"], len(text)
                if entry["path"].endswith("result.yaml"):
                    body = yaml.safe_dump(result, sort_keys=False).encode()
                    entry["sha256"], entry["bytes"] = __import__("hashlib").sha256(body).hexdigest(), len(body)
            files = {**files, f"runs/{RUN}/result.yaml": yaml.safe_dump(result, sort_keys=False).encode(),
                     f"runs/{RUN}/manifest.yaml": yaml.safe_dump(manifest, sort_keys=False).encode()}
        return commit_b(files, message)

    other.repository.commit = swapping  # type: ignore[method-assign]
    other.run.go()
    failed = [c.name for _, reply in other.view.replies for c in reply.failed_checks or []]
    assert "builder.tests-changed" in failed and not other.replayed


def test_a_replay_that_leaves_nothing_is_asked_for_again_a_few_times_and_no_more(tmp_path: Path) -> None:
    trial = Trial(tmp_path, [{"count.py": COUNT}], replays=["nothing", None])
    assert trial.run.go() == 0
    assert len([d for d in trial.ledger.dispatches if d[1] == "replay.yml"]) == 2 and trial.view.state == "done"
    # Three that left nothing: the Result fails a check of its own, and is not left to the run's time.
    notes: list[tuple[str, dict]] = []
    never = Trial(tmp_path / "b", [{"count.py": COUNT}, None], replays=["nothing"] * 9,
                  note=lambda step, **fields: notes.append((step, fields)))
    assert never.run.go() == EXIT_REJECTED
    assert never.kinds[-2:] == ["result-sent-back", "result-rejected"]
    assert [c.name for c in never.view.replies[-1][1].failed_checks] == ["builder.replay-not-made"]
    assert len([d for d in never.ledger.dispatches if d[1] == "replay.yml"]) == 6
    assert any(step == "replay-not-made" for step, _ in notes)


def _pushing(trial: Trial, change):  # type: ignore[no-untyped-def]
    """Have the Result's push carry the tests' record changed by `change`, as a runner gone wrong might."""
    import hashlib

    commit = trial.repository.commit

    def pushing(files: dict[str, bytes], message: str) -> str | None:
        if message.startswith("Result"):
            record = change(trial.read(f"runs/{RUN}/tests/tests.yaml"))
            text = yaml.safe_dump(record).encode()
            sha = hashlib.sha256(text).hexdigest()
            result = yaml.safe_load(files[f"runs/{RUN}/result.yaml"])
            result["tests"]["sha256"] = sha
            result["tested"] = [{"id": one["id"], "passed": True} for one in record["tests"]]
            body = yaml.safe_dump(result, sort_keys=False).encode()
            manifest = yaml.safe_load(files[f"runs/{RUN}/manifest.yaml"])
            for entry in manifest["files"]:
                if entry["path"].endswith("tests/tests.yaml"):
                    entry["sha256"], entry["bytes"] = sha, len(text)
                if entry["path"].endswith("result.yaml"):
                    entry["sha256"], entry["bytes"] = hashlib.sha256(body).hexdigest(), len(body)
            files = {**files, f"runs/{RUN}/tests/tests.yaml": text, f"runs/{RUN}/result.yaml": body,
                     f"runs/{RUN}/manifest.yaml": yaml.safe_dump(manifest, sort_keys=False).encode()}
        return commit(files, message)

    trial.repository.commit = pushing  # type: ignore[method-assign]


def test_the_first_tests_stay_first_and_none_is_added_but_with_an_answer(tmp_path: Path) -> None:
    extra = {"id": "t9", "checks": "It is there.", "command": "true"}
    # A test put before the first ones would be run before them: they are not what they were.
    before = Trial(tmp_path, [{"count.py": COUNT}])
    _pushing(before, lambda record: {**record, "tests": [extra, *record["tests"]]})
    before.run.go()
    assert "builder.tests-changed" in [c.name for _, reply in before.view.replies for c in reply.failed_checks or []]
    assert not before.replayed
    # One added after them, with a first Result that nothing sent back, was not asked for.
    after = Trial(tmp_path / "b", [{"count.py": COUNT}])
    _pushing(after, lambda record: {**record, "tests": [*record["tests"], extra]})
    after.run.go()
    assert "builder.tests-added-unasked" in [c.name for _, reply in after.view.replies for c in reply.failed_checks or []]
    assert not after.replayed


def test_tests_first_pushed_together_with_a_result_are_never_tests_pushed_before(tmp_path: Path) -> None:
    trial = Trial(tmp_path, [{"count.py": COUNT}, None])
    commit = trial.repository.commit
    held: dict[str, bytes] = {}

    def late(files: dict[str, bytes], message: str) -> str | None:
        if message.startswith("Tests"):
            held.update(files)   # not pushed when they were written
            return "0" * 40
        if message.startswith("Result") and held:
            files = {**held, **files}   # pushed with the first Result, and so with every later one
        return commit(files, message)

    trial.repository.commit = late  # type: ignore[method-assign]
    assert trial.run.go() == EXIT_REJECTED
    failed = [[c.name for c in reply.failed_checks or []] for _, reply in trial.view.replies[-2:]]
    # The second push does not mend it: when the tests were first pushed, a Result was there.
    assert failed == [["builder.tests-not-pushed-before"], ["builder.tests-not-pushed-before"]] and not trial.replayed


def test_a_reading_that_finds_something_asked_for_and_untested_has_tests_added_and_none_changed(tmp_path: Path) -> None:
    readings = iter([["tests-miss-what-was-asked"], ["addresses-the-brief"]])
    shown: list[Any] = []

    def conformance(brief_, result, document=None, tests=None):  # type: ignore[no-untyped-def]
        from catcore.contracts import model

        shown.append(tests)
        reasons = next(readings)
        return model.ConformanceReading(passes=reasons == ["addresses-the-brief"], reasons=reasons,
                                        model="a-model", prompt_version="3")

    more = json.dumps({"tests": [{"checks": "count.py is there.", "command": "test -s count.py"}]})
    trial = Trial(tmp_path, [{"count.py": COUNT}, None], answers=[TESTS, more], conformance=conformance)
    assert trial.run.go() == 0
    assert trial.kinds[-2:] == ["result-sent-back", "result-accepted"]
    # The reading was shown the tests; the second time, the two of them.
    assert [len(tests.tests) for tests in shown] == [1, 2]
    record = trial.read(f"runs/{RUN}/tests/tests.yaml")
    assert [one["id"] for one in record["tests"]] == ["t1", "t2"]
    assert record["tests"][0]["command"] == "python acceptance/check.py"
    assert "tests-miss-what-was-asked" in trial.agent.given[1][0]["content"]


def test_a_stop_ends_a_replay_that_is_under_way(tmp_path: Path) -> None:
    trial = Trial(tmp_path, [{"count.py": COUNT}])
    trial.run.sleep = lambda _: None
    trial.run.clock = iter(range(0, 10_000_000, 400)).__next__
    trial.run.go()
    say(trial.ledger, trial.board, trial.number, "/stop")
    replay = next(run for run in trial.ledger.repos[trial.name].runs if run.name.startswith("replay "))
    assert (trial.name, replay.id) in trial.ledger.cancelled and trial.view.state == "cancelled"


def test_tests_that_pass_with_nothing_built_are_written_again_before_anything_is_built(tmp_path: Path) -> None:
    hollow = json.dumps({"tests": [{"checks": "count.py prints the number of lines of a file.",
                                    "command": "python acceptance/check.py"},
                                   {"checks": "It ends with 2 when given no file.", "command": "python count.py", "expect_exit": 2}],
                         "files": [{"name": "check.py", "content": CHECK}]})
    mended = json.dumps({"tests": [{"checks": "It is there, and does not end well when given no file.",
                                    "command": "test -f count.py && ! python count.py"}]})
    trial = Trial(tmp_path, [{"count.py": COUNT}], answers=[hollow, mended])
    assert trial.run.go() == 0
    record = trial.read(f"runs/{RUN}/tests/tests.yaml")
    assert [(one["id"], one["command"]) for one in record["tests"]] == [
        ("t1", "python acceptance/check.py"), ("t2", "test -f count.py && ! python count.py")]
    notes = [entry["body"] for entry in trial.run.log]
    assert "tests-hollow" in notes and "tests-left-out" not in notes
    assert notes.index("tests-hollow") < notes.index("tests-pushed")


def test_a_test_that_is_itself_wrong_ends_the_run_which_is_started_again_with_tests_written_afresh(tmp_path: Path) -> None:
    heard = json.dumps({"wrong": True, "why": "Its own script is at fault."})

    def objects(tools: dict[str, Any]) -> None:
        tools["object_to_test"](test_id="t1", why="The test's own script cannot run where the tests are run.")

    trial = Trial(tmp_path, [{"count.py": "print('four')\n"}, objects], answers=[TESTS, heard, REPORT])
    assert trial.run.go() == causes.EXIT_CODES["tests-unsound"]
    verdict = trial.read(f"blackboard/{RUN}/acceptance.yaml")
    assert (verdict["verdict"], verdict["cause"]) == ("rejected", "tests-unsound")
    result = trial.read(f"runs/{RUN}/result.yaml")
    assert result["failure"]["cause"] == "tests-unsound" and "t1 is itself wrong" in result["failure"]["evidence"]
    # The blackboard starts it again by itself, once: the second run is launched, and no person did it.
    assert trial.kinds[-3:] == ["result-rejected", "launch-recorded", "launch-recorded"]
    assert trial.view.run_id == "r-0001-02" and trial.view.automatic and trial.view.state == "launching"
    text = next(comment.body for comment in trial.ledger.issue(trial.number).comments if "tests-unsound" in comment.body)
    assert "is itself wrong" in text
    # The second run writes its tests afresh, told in fixed words how the first ended.
    again = Scripted(answers=[TESTS])
    shop = Workshop(tmp_path / "work-2", separate=False)
    ticks = iter(range(0, 10_000_000, 5))
    second = Run(run_id="r-0001-02", repository=trial.repository, publish=trial.repository.publish, asked=again,
                 builds=lambda: (shop, None), agent=Agent(shop, [{"count.py": COUNT}]),
                 sleep=lambda _: trial.jobs(), clock=lambda: next(ticks), poll_s=0)
    assert second.go() == 0 and trial.view.state == "done"
    assert json.loads(again.asked[0][1])["earlier_runs"] == [{"ended": "failed", "cause": "tests-unsound"}]
    # A second run that ended the same way is not started a third time.
    assert trial.view.launches == 2


@pytest.mark.parametrize("cause", ["rate-limit", "no-output"])
def test_tests_that_could_not_be_written_end_the_run_with_the_cause_and_nothing_is_built(tmp_path: Path, cause: str) -> None:
    from catcore.model import ModelError

    trial = Trial(tmp_path, [{"count.py": COUNT}],
                  answers=[ModelError(cause)] if cause == "rate-limit" else ["{}", "{}"])  # type: ignore[list-item]
    assert trial.run.go() == causes.EXIT_CODES[cause]
    assert trial.agent.given == [] and trial.ledger.read(trial.name, f"runs/{RUN}/tests/tests.yaml") is None
    # A cause that a second run may not meet: the blackboard starts it again by itself, once.
    assert trial.view.run_id == "r-0001-02" and trial.view.automatic
