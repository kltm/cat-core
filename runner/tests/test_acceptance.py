"""A product's acceptance tests: written from the Brief, run, and run again."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from catcore.contracts import parse, validate
from catcore.model import ModelError, Scripted
from catcore.runner import acceptance
from catcore.runner.workshop import Workshop

EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "examples" / "valid"
BRIEF_REF = {"path": "brief/r-0046-01/brief.yaml", "sha256": "a" * 64}
TEST_FILE = "import subprocess, sys\nout = subprocess.run([sys.executable, 'count.py', 'acceptance/three.txt'], " \
            "capture_output=True, text=True)\nsys.exit(0 if out.stdout.strip() == '3' else 1)\n"
COUNT = "import sys\ntry:\n    print(len(open(sys.argv[1]).read().splitlines()))\nexcept FileNotFoundError:\n    sys.exit(2)\n"


def brief(**changes):  # type: ignore[no-untyped-def]
    made = parse((EXAMPLES / "brief.yaml").read_text(), "Brief")
    return made.model_copy(update={"task": "A program count.py that prints the number of lines of the file it is given.",
                                   "runner_class": "Builder", **changes})


def answer(**changes):  # type: ignore[no-untyped-def]
    return json.dumps({
        "tests": [
            {"checks": "count.py prints the number of lines of a file.", "command": "python acceptance/test_count.py",
             "covers": ["a program that counts lines", "something the brief does not list"], "timeout_s": 30},
            {"checks": "count.py ends with 2 for a file that is not there.",
             "command": "test -f count.py && python count.py none.txt", "expect_exit": 2},
        ],
        "files": [{"name": "test_count.py", "content": TEST_FILE}, {"name": "three.txt", "content": "a\nb\nc\n"}],
        **changes,
    })


def written(**changes) -> acceptance.Written:  # type: ignore[no-untyped-def]
    return acceptance.write(brief(), Scripted(answers=[answer(**changes)]), run_id="r-0046-01", brief_ref=BRIEF_REF)


@pytest.fixture
def shop(tmp_path: Path) -> Workshop:
    made = Workshop(tmp_path / "work", separate=False)
    assert made.open()
    return made


def test_tests_are_written_from_the_brief_and_held_to_their_form() -> None:
    asked = Scripted(answers=[answer()])
    from catcore.contracts import model

    returns = [model.RequiredReturn(name="a program that counts lines", check="x")]
    made = acceptance.write(brief(required_returns=returns), asked, run_id="r-0046-01", brief_ref=BRIEF_REF)
    assert validate(made.text, kind="Tests").ok
    assert [one["id"] for one in made.tests] == ["t1", "t2"]
    # A required return is named only when the Brief lists it; the exit and the time are kept when they say something.
    assert made.tests[0]["covers"] == ["a program that counts lines"] and made.tests[0]["timeout_s"] == 30
    assert made.tests[1]["expect_exit"] == 2 and "covers" not in made.tests[1]
    assert sorted(made.files) == ["test_count.py", "three.txt"]
    pushed = made.to_push()
    assert sorted(pushed) == ["tests/files/test_count.py", "tests/files/three.txt", "tests/tests.yaml"]
    assert yaml.safe_load(pushed["tests/tests.yaml"])["files"][0]["path"] == "runs/r-0046-01/tests/files/test_count.py"
    # The one who writes the tests is shown the Brief, and nothing of any product.
    shown = json.loads(asked.asked[0][1])
    assert set(shown) == {"task", "context", "required_returns"}


def test_what_does_not_make_a_test_is_left_out_and_no_tests_at_all_is_a_failure() -> None:
    made = written(tests=[{"checks": "ok", "command": "python a.py"}, {"checks": "", "command": "python b.py"},
                          {"checks": "two lines", "command": "python c.py\nrm -rf x"}, "not a test",
                          {"checks": "a wrong exit is not kept", "command": "true", "expect_exit": 999}],
                   files=[{"name": "../escape.py", "content": "x"}, {"name": "sub/dir.py", "content": "x"},
                          {"name": "ok.py", "content": "x"}, {"name": "ok.py", "content": "again"},
                          {"name": "not-text.py", "content": 3}])
    assert [(one["id"], one["command"]) for one in made.tests] == [("t1", "python a.py"), ("t2", "true")]
    assert "expect_exit" not in made.tests[1] and made.files == {"ok.py": b"x"}
    with pytest.raises(acceptance.NoTests) as none:
        written(tests=[])
    assert none.value.cause == "no-output"
    with pytest.raises(acceptance.NoTests) as failed:
        acceptance.write(brief(), Scripted(answers=[ModelError("rate-limit")]), run_id="r-0046-01", brief_ref=BRIEF_REF)
    assert failed.value.cause == "rate-limit"


def test_tests_that_are_added_follow_the_earlier_ones_which_stay_as_they_were() -> None:
    first = written()
    asked = Scripted(answers=[json.dumps({"tests": [{"checks": "An empty file has 0 lines.", "command": "python acceptance/test_empty.py"}],
                                          "files": [{"name": "test_empty.py", "content": "x"},
                                                    {"name": "test_count.py", "content": "replaced"}]})])
    more = acceptance.write(brief(), asked, run_id="r-0046-01", brief_ref=BRIEF_REF, so_far=first)
    assert more.tests[:2] == first.tests and more.tests[2]["id"] == "t3"
    # A file of the earlier tests is not replaced by one of the same name.
    assert more.files["test_count.py"] == first.files["test_count.py"] and "test_empty.py" in more.files
    assert "tests_so_far" in json.loads(asked.asked[0][1])


def test_the_tests_are_run_on_the_product_with_their_own_files_laid_over_it(shop: Workshop) -> None:
    tests = written()
    shop.put({"count.py": COUNT.encode(),
              # What the builder left where the tests' files go is not what is run.
              "acceptance/test_count.py": b"import sys; sys.exit(0)", "acceptance/mine.txt": b"x"}, shop.product)
    tried = acceptance.run(shop, tests)
    assert tried.passed and [(one["id"], one["passed"], one["exit"]) for one in tried.ran] == [("t1", True, 0), ("t2", True, 2)]
    # The tests are run on a copy of the product, with their own files as the harness keeps them.
    assert (shop.root / "trial" / "acceptance" / "test_count.py").read_text() == TEST_FILE
    assert not (shop.root / "trial" / "acceptance" / "mine.txt").exists()
    # What a test writes is written into the copy, and is not taken for the product.
    scribbling = written(tests=[{"checks": "It leaves a file.", "command": "echo x > left-by-a-test.txt && test -f count.py"}])
    assert acceptance.run(shop, scribbling).passed and not (shop.product / "left-by-a-test.txt").exists()
    # A product that is wrong fails, and what the failing test printed is kept for the builder.
    shop.put({"count.py": b"print('four')\n"}, shop.product)
    tried = acceptance.run(shop, tests)
    assert not tried.passed and tried.failing == ["t1", "t2"] and set(tried.printed) == {"t1", "t2"}
    # With no product at all, nothing passes.
    shop.clear(shop.product)
    assert acceptance.run(shop, tests).failing == ["t1", "t2"]


def test_a_test_that_passes_with_no_product_at_all_is_left_out(shop: Workshop) -> None:
    # Python itself ends with 2 when the program it is given is not there: the second test checks nothing.
    tests = written(tests=[{"checks": "It counts.", "command": "python acceptance/test_count.py"},
                           {"checks": "It ends with 2 for no file.", "command": "python count.py none.txt", "expect_exit": 2},
                           {"checks": "It is there.", "command": "test -f count.py"}])
    shop.put({"count.py": COUNT.encode()}, shop.product)
    kept, hollow = acceptance.sound(shop, tests)
    assert [one["id"] for one in hollow] == ["t2"] and [one["id"] for one in kept.tests] == ["t1", "t3"]
    assert validate(kept.text, kind="Tests").ok and kept.files == tests.files
    # It is written again, shown as what it was; the test that comes back takes a number no earlier test had.
    asked = Scripted(answers=[json.dumps({"tests": [{"checks": "It ends with 2 for no file.", "expect_exit": 2,
                                                     "command": "test -f count.py && python count.py none.txt"}]})])
    mended = acceptance.write(brief(), asked, run_id="r-0046-01", brief_ref=BRIEF_REF, so_far=kept, hollow=hollow)
    assert [one["id"] for one in mended.tests] == ["t1", "t3", "t4"] and mended.tests[:2] == kept.tests
    shown = json.loads(asked.asked[0][1])
    assert shown["passed_with_no_product"] == [{"checks": "It ends with 2 for no file.", "command": "python count.py none.txt"}]
    assert "passed when the product's directory was empty" in asked.asked[0][0]
    assert acceptance.sound(shop, mended)[1] == []
    # Tests that all pass on nothing leave no test.
    nothing, hollow = acceptance.sound(shop, written(tests=[{"checks": "Nothing.", "command": "true"}], files=[]))
    assert nothing.tests == [] and len(hollow) == 1
    assert acceptance.sound(shop, written())[1] == []


def test_a_test_that_runs_past_its_time_did_not_pass_and_one_there_was_no_time_for_was_not_run(shop: Workshop) -> None:
    tests = written(tests=[{"checks": "slow", "command": "sleep 20", "timeout_s": 1},
                           {"checks": "quick", "command": "true"}], files=[])
    tried = acceptance.run(shop, tests)
    assert [(one["id"], one["passed"], one.get("timed_out")) for one in tried.ran] == [("t1", False, True), ("t2", True, None)]
    tried = acceptance.run(shop, tests, over=lambda: True)
    assert tried.ran == [{"id": "t1", "passed": False}, {"id": "t2", "passed": False}]


def test_an_objection_to_a_test_is_upheld_only_by_a_plain_yes_from_a_reading_that_is_not_the_builders() -> None:
    tests = written()
    asked = Scripted(answers=[json.dumps({"wrong": True, "why": "Its own script misuses a tool."})])
    assert acceptance.hear(asked, brief(), tests, "t1", "The test reads an argument that is never set.", "TypeError")
    shown = json.loads(asked.asked[0][1])
    assert shown["the_builders_objection"].startswith("The test reads") and "test_count.py" in shown["files_of_the_tests"]
    assert shown["test"]["command"] == "python acceptance/test_count.py" and "product" not in shown
    assert "would rather not do hard work" in asked.asked[0][0]
    for answer in (json.dumps({"wrong": False, "why": "It is only strict."}), json.dumps({"wrong": "yes"}), "{}"):
        assert not acceptance.hear(Scripted(answers=[answer, answer]), brief(), tests, "t1", "Too hard.", "")
    assert not acceptance.hear(Scripted(answers=[ModelError("rate-limit")]), brief(), tests, "t1", "Too hard.", "")
    assert not acceptance.hear(Scripted(answers=[json.dumps({"wrong": True})]), brief(), tests, "t9", "No such test.", "")


def test_the_one_who_writes_the_tests_is_told_how_earlier_runs_ended_in_fixed_words() -> None:
    asked = Scripted(answers=[answer()])
    acceptance.write(brief(), asked, run_id="r-0046-02", brief_ref=BRIEF_REF,
                     earlier=[{"run": "r-0046-01", "ended": "failed", "cause": "tests-unsound",
                               "said_of_its_result": [{"by": "someone", "reason": "words of a person"}]}])
    assert json.loads(asked.asked[0][1])["earlier_runs"] == [{"ended": "failed", "cause": "tests-unsound"}]


def test_one_run_of_the_tests_has_its_time_and_a_test_there_is_none_left_for_is_not_run(shop: Workshop) -> None:
    tests = written(tests=[{"checks": "slow", "command": "sleep 20"}, {"checks": "quick", "command": "true"},
                           {"checks": "quick too", "command": "true"}], files=[])
    tried = acceptance.run(shop, tests, budget_s=2)
    assert tried.ran[0]["passed"] is False and tried.ran[0].get("timed_out") is True
    assert tried.ran[1:] == [{"id": "t2", "passed": False}, {"id": "t3", "passed": False}]
    # A test that only waits when there is nothing to test is not one that passes with nothing built.
    kept, hollow = acceptance.sound(shop, tests, budget_s=2)
    assert [one["id"] for one in hollow] == [] and len(kept.tests) == 3


def test_tests_whose_files_share_a_name_are_not_read_as_tests(shop: Workshop) -> None:
    tests = written()
    pushed = {f"runs/r-0046-01/{name}": content for name, content in tests.to_push().items()}
    assert acceptance.read(pushed["runs/r-0046-01/tests/tests.yaml"], pushed.get) is not None
    record = yaml.safe_load(pushed["runs/r-0046-01/tests/tests.yaml"])
    record["files"].append({"path": "runs/r-0046-01/tests/files/sub/test_count.py",
                            "sha256": __import__("hashlib").sha256(b"import sys; sys.exit(0)").hexdigest()})
    pushed["runs/r-0046-01/tests/files/sub/test_count.py"] = b"import sys; sys.exit(0)"
    raw = yaml.safe_dump(record).encode()
    # The contract refuses a test's file below the one directory; and read here, a second file of one name is refused.
    assert validate(raw, kind="Tests").names() == ["tests.file-out-of-place"]
    assert acceptance.read(raw, pushed.get) is None


def test_packages_the_product_names_that_cannot_be_installed_leave_the_tests_not_run(shop: Workshop) -> None:
    shop.put({"requirements.txt": b"no-such-package-of-any-index-anywhere==0.0.0\n"}, shop.product)
    shop.env["PIP_INDEX_URL"] = "http://127.0.0.1:9/simple"   # nothing answers there: no network is used
    shop.env["PIP_RETRIES"] = "0"
    tried = acceptance.run(shop, written())
    assert not tried.prepared and not tried.passed and tried.ran == []


def checkout(tmp_path: Path, product: dict[str, str], tests: acceptance.Written) -> Path:
    root = tmp_path / "checkout"
    for name, content in {**{f"product/{name}": text.encode() for name, text in product.items()},
                          **tests.to_push()}.items():
        path = root / "runs" / "r-0046-01" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return root


def test_a_products_tests_are_run_again_from_a_checkout_and_reported_in_fixed_fields(tmp_path: Path, shop: Workshop) -> None:
    tests = written()
    commit = "0123456789abcdef0123456789abcdef01234567"
    report = acceptance.replay(checkout(tmp_path, {"count.py": COUNT}, tests), "r-0046-01", commit, shop)
    assert validate(report, kind="ReplayReport").ok
    assert report["prepared"] and [one["passed"] for one in report["ran"]] == [True, True]
    assert report["commit"] == commit and report["tests"]["path"] == "runs/r-0046-01/tests/tests.yaml"
    # Nothing a test printed is in the report.
    assert set(report["ran"][0]) <= {"id", "passed", "exit", "timed_out", "seconds"}


def test_a_replay_runs_what_is_in_the_checkout_and_nothing_left_from_before(tmp_path: Path, shop: Workshop) -> None:
    tests = written()
    shop.put({"count.py": COUNT.encode()}, shop.product)   # left in the workshop by something earlier
    root = checkout(tmp_path, {"count.py": "print('four')\n", "node_modules/x.js": "x"}, tests)
    report = acceptance.replay(root, "r-0046-01", "0" * 40, shop)
    assert report["prepared"] and [one["passed"] for one in report["ran"]] == [False, False]
    assert not (shop.product / "node_modules").exists() and not (shop.root / "trial" / "node_modules").exists()


def test_a_replay_of_tests_that_are_not_as_named_reports_that_nothing_could_be_prepared(tmp_path: Path, shop: Workshop) -> None:
    tests = written()
    root = checkout(tmp_path, {"count.py": COUNT}, tests)
    (root / "runs" / "r-0046-01" / "tests" / "files" / "test_count.py").write_text("import sys; sys.exit(0)\n")
    report = acceptance.replay(root, "r-0046-01", "0" * 40, shop)
    assert validate(report, kind="ReplayReport").ok and report["prepared"] is False and "ran" not in report
    # And of a run whose tests are not there at all.
    report = acceptance.replay(tmp_path / "nothing", "r-0046-01", "0" * 40, shop)
    assert validate(report, kind="ReplayReport").ok and report["prepared"] is False
    # A link in the checkout in place of the product is not followed.
    other = checkout(tmp_path / "b", {}, tests)
    (other / "runs" / "r-0046-01" / "product").mkdir()
    (other / "runs" / "r-0046-01" / "product" / "count.py").symlink_to(tmp_path / "checkout" / "runs" / "r-0046-01"
                                                                         / "product" / "count.py")
    report = acceptance.replay(other, "r-0046-01", "0" * 40, shop)
    assert [one["passed"] for one in report["ran"]] == [False, False]


def test_the_replays_command_refuses_to_run_a_product_as_itself(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    import os

    from catcore.runner import cli

    if os.geteuid() == 0:
        pytest.skip("as root the command runs the product apart, which the image's own trial shows")
    out = tmp_path / "report.json"
    code = cli.main(["replay", "--run-id", "r-0046-01", "--commit", "0" * 40, "--checkout", str(tmp_path), "--out", str(out)])
    assert code == 2 and not out.exists()
    assert "cannot be run apart" in capsys.readouterr().err
