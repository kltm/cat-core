"""The engine that builds: its agent's tools in the workshop, the rounds to
the tests, and what comes back as a product or as a failure report."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from catcore.contracts import Context, causes, parse, validate
from catcore.model import Scripted
from catcore.runner import acceptance, builder
from catcore.runner.engines import EngineFailure
from catcore.runner.workshop import Workshop

#: These build real products and run their tests, which is the slow work in
#: the suite. `-m "not builder"` leaves them out of a gate that cannot have
#: broken building; a release runs everything.
pytestmark = pytest.mark.builder

EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "examples" / "valid"
BRIEF_REF = {"path": "brief/r-0046-01/brief.yaml", "sha256": "a" * 64}
COUNT = "import sys\nprint(len(open(sys.argv[1]).read().splitlines()))\n"
CHECK = "import subprocess, sys\nopen('three.txt', 'w').write('a\\nb\\nc\\n')\n" \
        "out = subprocess.run([sys.executable, 'count.py', 'three.txt'], capture_output=True, text=True)\n" \
        "sys.exit(0 if out.stdout.strip() == '3' else 1)\n"


def brief():  # type: ignore[no-untyped-def]
    made = parse((EXAMPLES / "brief.yaml").read_text(), "Brief")
    return made.model_copy(update={"task": "A program count.py that prints the number of lines of the file it is given.",
                                   "runner_class": "Builder"})


def the_tests() -> acceptance.Written:
    answer = json.dumps({"tests": [{"checks": "count.py prints the number of lines.", "command": "python acceptance/check.py"}],
                         "files": [{"name": "check.py", "content": CHECK}]})
    return acceptance.write(brief(), Scripted(answers=[answer]), run_id="r-0046-01", brief_ref=BRIEF_REF)


@pytest.fixture
def shop(tmp_path: Path) -> Workshop:
    return Workshop(tmp_path / "work", separate=False)


class Said:
    type = "ai"

    def __init__(self, content: str, tokens: tuple[int, int] = (100, 20)) -> None:
        self.content = content
        self.usage_metadata = {"input_tokens": tokens[0], "output_tokens": tokens[1]}


class Agent:
    """Stands in for the agent: at each round it does the next thing it was handed in the
    workshop, and says a word. What it is given is kept."""

    def __init__(self, shop: Workshop, rounds: list[Any]) -> None:
        self.shop, self.rounds, self.given = shop, rounds, []

    def stream(self, state: dict, config: dict, stream_mode: str):  # type: ignore[no-untyped-def]
        self.given.append(state["messages"])
        act = self.rounds.pop(0)
        if isinstance(act, Exception):
            raise act
        if isinstance(act, dict):
            self.shop.put({name: content.encode() for name, content in act.items()}, self.shop.product)
        yield {"messages": [*state["messages"], Said("count.py counts the lines of the file it is given.")]}


def test_the_agents_file_tools_and_shell_all_reach_the_workshop_through_one_place(shop: Workshop) -> None:
    assert shop.open()
    backend = builder._backend(shop)
    path = str(shop.product / "count.py")
    assert backend.write(path, COUNT).error is None
    assert backend.write(path, "again").error is not None   # a file that is there is edited, not written over
    assert "splitlines" in str(backend.read(path))
    assert backend.edit(path, "splitlines()", "splitlines(True)").error is None
    assert "splitlines(True)" in (shop.product / "count.py").read_text()
    assert [one["path"] for one in backend.ls(str(shop.product)).entries] == [path]
    ran = backend.execute("printf 'a\\nb\\n' > two.txt && python count.py two.txt")
    assert (ran.exit_code, ran.output.strip()) == (0, "2")
    assert backend.execute("sleep 5", timeout=1).exit_code == 124
    assert backend.grep("splitlines", str(shop.product)).matches
    found = backend.download_files([path, str(shop.product / "none")])
    assert found[0].content is not None and found[1].error == "file_not_found"
    # What the framework keeps for itself goes beside the product, where the workshop's user can write.
    assert backend.artifacts_root == str(shop.root / "agent")
    assert backend.write(f"{backend.artifacts_root}/large_tool_results/call_1", "a long result").error is None
    assert "large_tool_results" not in {name.split("/")[0] for name in shop.take()[0]}


def test_a_product_that_passes_its_tests_comes_back_as_the_product_with_them(shop: Workshop) -> None:
    written = the_tests()
    agent = Agent(shop, [{"count.py": COUNT, "notes/readme.txt": "How it is used."}])
    built = builder.build(brief(), chat=None, workshop=shop, written=written, over=lambda: False, agent=agent)
    assert built.tried.passed and built.rounds == 1 and (built.model_calls, built.tokens_in, built.tokens_out) == (1, 100, 20)
    # The tests' own files, and what a test wrote as it ran, are not the product's.
    assert sorted(built.files) == ["count.py", "notes/readme.txt"]
    assert (shop.product / "acceptance" / "check.py").read_text() == CHECK   # there for the builder to read
    shown = json.loads(agent.given[0][0]["content"].split("\n\n", 1)[1])
    assert shown["acceptance_tests"][0]["command"] == "python acceptance/check.py"
    work = builder.as_work(built, written, brief(), None, "runs/r-0046-01")
    assert work.failure is None and work.summary.startswith("count.py counts")
    assert sorted(work.files) == ["product/count.py", "product/notes/readme.txt"]
    assert work.tested == [{"id": "t1", "passed": True, "seconds": work.tested[0]["seconds"], "exit": 0}]
    assert work.tests["path"] == "runs/r-0046-01/tests/tests.yaml" and "runs/r-0046-01/tests/files/check.py" in work.listed
    # As a Result, with the files beside it, it passes every check that code can make.
    result = {"kind": "Result", "contract_version": "0.1", "run_id": "r-0046-01", "brief": BRIEF_REF,
              "runner_class": "Builder", "engine": "builder", "summary": work.summary,
              "artifacts": [{"path": f"runs/r-0046-01/{one['path']}"} for one in work.artifacts],
              "tests": work.tests, "tested": work.tested}
    kept = {**work.listed, **{f"runs/r-0046-01/{name}": content for name, content in work.files.items()}}
    assert validate(result, kind="Result", context=Context(read_file=kept.get)).failed == []


def test_tests_that_fail_are_given_back_to_the_builder_which_goes_on(shop: Workshop) -> None:
    written = the_tests()
    agent = Agent(shop, [{"count.py": "print('four')\n"}, {"count.py": COUNT}])
    built = builder.build(brief(), chat=None, workshop=shop, written=written, over=lambda: False, agent=agent)
    assert built.tried.passed and built.rounds == 2
    again = agent.given[1][-1]["content"]
    assert "t1" in again and "python acceptance/check.py" in again and "do not pass yet" in again


def test_a_product_that_does_not_pass_comes_back_as_a_failure_report_with_the_product_as_it_stands(shop: Workshop) -> None:
    written = the_tests()
    agent = Agent(shop, [{"count.py": "print('four')\n"}] + [None] * 3)
    built = builder.build(brief(), chat=None, workshop=shop, written=written, over=lambda: False, agent=agent)
    assert not built.tried.passed and built.rounds == builder.ROUNDS and built.stopped == ""
    asked = Scripted(answers=[json.dumps({"attempted": "A program that prints a word.",
                                          "needed_to_finish": "To count the lines."})])
    work = builder.as_work(built, written, brief(), asked, "runs/r-0046-01")
    failure = work.failure or {}
    assert (failure["cause"], failure["exit_code"]) == ("tests-not-passed", causes.EXIT_CODES["tests-not-passed"])
    assert failure["attempted"] == "A program that prints a word." and failure["needed_to_finish"] == "To count the lines."
    assert "t1: `python acceptance/check.py` ended with 1; it must end with 0." in failure["evidence"]
    assert failure["stopped_at"] == "The builder ended its work with tests still failing."
    assert "product/count.py" in work.files and work.tested[0]["passed"] is False and not work.summary
    result = {"kind": "Result", "contract_version": "0.1", "run_id": "r-0046-01", "brief": BRIEF_REF,
              "runner_class": "Builder", "engine": "builder", "failure": failure,
              "artifacts": [{"path": f"runs/r-0046-01/{one['path']}"} for one in work.artifacts],
              "tests": work.tests, "tested": work.tested}
    kept = {**work.listed, **{f"runs/r-0046-01/{name}": content for name, content in work.files.items()}}
    assert validate(result, kind="Result", context=Context(read_file=kept.get)).failed == []


def test_the_building_stops_when_its_time_is_used_up_and_says_so(shop: Workshop) -> None:
    written = the_tests()
    agent = Agent(shop, [{"count.py": "print('four')\n"}, {"count.py": COUNT}])
    built = builder.build(brief(), chat=None, workshop=shop, written=written, over=lambda: True, agent=agent)
    assert built.rounds == 1 and built.stopped == "time" and not built.tried.passed
    work = builder.as_work(built, written, brief(), None, "runs/r-0046-01")
    assert (work.failure or {})["stopped_at"] == "The time the run had for building was used up."


def test_nothing_built_at_all_is_a_failure_in_which_no_test_passed(shop: Workshop) -> None:
    written = the_tests()
    built = builder.build(brief(), chat=None, workshop=shop, written=written, over=lambda: True, agent=Agent(shop, [None]))
    work = builder.as_work(built, written, brief(), None, "runs/r-0046-01")
    assert work.failure is not None and work.artifacts == [] and work.tested == [{"id": "t1", "passed": False, "seconds": 0, "exit": 1}]


def test_a_fault_that_stops_the_agent_is_the_cause_unless_what_it_left_passes(shop: Workshop) -> None:
    written = the_tests()
    with pytest.raises(EngineFailure) as failed:
        builder.build(brief(), chat=None, workshop=shop, written=written, over=lambda: False,
                      agent=Agent(shop, [RuntimeError("anything")]))
    assert failed.value.cause == "unknown"
    # The agent wrote the product and was then stopped by a fault: the product passes, and is returned.
    shop.put({"count.py": COUNT.encode()}, shop.product)
    built = builder.build(brief(), chat=None, workshop=shop, written=written, over=lambda: False, fresh=False,
                          agent=Agent(shop, [RuntimeError("anything")]))
    assert built.tried.passed and built.notes[0]["step"] == "builder-stopped"


def test_a_failure_that_was_not_found_again_is_tried_once_more_before_anything_is_changed(shop: Workshop) -> None:
    written = the_tests()
    assert shop.open()
    shop.put({"count.py": COUNT.encode()}, shop.product)
    agent = Agent(shop, [])   # it is never asked
    built = builder.build(brief(), chat=None, workshop=shop, written=written, over=lambda: False, fresh=False,
                          sent_back=["builder.failure-not-found"], agent=agent)
    assert built.tried.passed and built.rounds == 0 and agent.given == []


def test_the_model_for_the_agent_is_made_only_from_whole_settings() -> None:
    with pytest.raises(EngineFailure):
        builder.chat_model(provider="azure-openai", endpoint="https://example.invalid", deployment="d",
                           api_version="v", key="")
    with pytest.raises(EngineFailure):
        builder.chat_model(provider="another", endpoint="https://example.invalid", deployment="d", api_version="v", key="k")
    made = builder.chat_model(provider="azure-openai", endpoint="https://example.invalid/", deployment="d",
                              api_version="2024-12-01-preview", key="k")
    assert type(made).__name__ == "AzureChatOpenAI"


def test_the_real_agent_with_a_model_that_says_what_it_was_handed_builds_through_its_tools(shop: Workshop) -> None:
    """Deep Agents' own graph, with a model that asks for the tools in turn: write the file, run
    the tests, and stop. Nothing is asked of any service."""
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage

    class Handed(GenericFakeChatModel):
        def bind_tools(self, tools, **kwargs):  # type: ignore[no-untyped-def]
            self.__dict__.setdefault("offered", []).extend(getattr(tool, "name", None) or tool.get("name") or
                                                           tool.get("function", {}).get("name") for tool in tools)
            return self

    written = the_tests()
    path = str(shop.product / "count.py")
    chat = Handed(messages=iter([
        AIMessage(content="", tool_calls=[{"name": "write_file", "args": {"file_path": path, "content": COUNT}, "id": "c1"}]),
        AIMessage(content="", tool_calls=[{"name": "run_acceptance_tests", "args": {}, "id": "c2"}]),
        AIMessage(content="count.py prints the number of lines of the file it is given."),
    ]))
    built = builder.build(brief(), chat=chat, workshop=shop, written=written, over=lambda: False)
    assert built.tried.passed and built.files == {"count.py": COUNT.encode()}
    assert built.said.startswith("count.py prints")
    assert {"write_file", "edit_file", "execute", "run_acceptance_tests"} <= set(chat.__dict__["offered"])


def test_a_builder_that_objects_to_a_test_is_heard_and_goes_on_or_stops_as_the_hearing_says(shop: Workshop) -> None:
    """Deep Agents' own graph again. The builder says a test is itself wrong. Not upheld, it is told
    to build to the test, and does. Upheld, it stops, and what comes back says the tests were unsound."""
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage

    class Handed(GenericFakeChatModel):
        def bind_tools(self, tools, **kwargs):  # type: ignore[no-untyped-def]
            return self

    written = the_tests()
    path = str(shop.product / "count.py")
    objection = {"name": "object_to_test", "args": {"test_id": "t1", "why": "Its script reads a file that is never there."}}
    chat = Handed(messages=iter([
        AIMessage(content="", tool_calls=[{**objection, "id": "c1"}]),
        AIMessage(content="", tool_calls=[{"name": "write_file", "args": {"file_path": path, "content": COUNT}, "id": "c2"}]),
        AIMessage(content="count.py prints the number of lines."),
    ]))
    asked = Scripted(answers=[json.dumps({"wrong": False, "why": "The test is right."})])
    built = builder.build(brief(), chat=chat, workshop=shop, written=written, over=lambda: False, asked=asked)
    assert built.tried.passed and built.objection is None
    assert [note["step"] for note in built.notes] == ["objection-not-upheld", "tests-run"]

    shop.clear(shop.product)
    chat = Handed(messages=iter([
        AIMessage(content="", tool_calls=[{**objection, "id": "c1"}]),
        AIMessage(content="The test t1 cannot pass: its script reads a file that is never there."),
    ]))
    asked = Scripted(answers=[json.dumps({"wrong": True, "why": "Its script is at fault."}),
                              json.dumps({"attempted": "Nothing yet.", "needed_to_finish": "A test that can pass."})])
    built = builder.build(brief(), chat=chat, workshop=shop, written=written, over=lambda: False, fresh=False, asked=asked)
    assert built.objection == {"test": "t1", "why": "Its script reads a file that is never there."} and built.rounds == 1
    work = builder.as_work(built, written, brief(), asked, "runs/r-0046-01")
    failure = work.failure or {}
    assert (failure["cause"], failure["exit_code"]) == ("tests-unsound", causes.EXIT_CODES["tests-unsound"])
    assert failure["evidence"].startswith("t1 is itself wrong, the builder says: Its script reads")
    assert "objected that the test t1 is itself wrong" in failure["stopped_at"]
    # With no one to hear it, no objection is heard.
    chat = Handed(messages=iter([AIMessage(content="", tool_calls=[{**objection, "id": "c1"}]), AIMessage(content="Stopped.")]))
    built = builder.build(brief(), chat=chat, workshop=shop, written=written, over=lambda: True, fresh=False)
    assert built.objection is None


def test_a_page_is_looked_at_for_the_builder_and_a_picture_of_it_is_kept_with_what_comes_back(
        shop: Workshop, monkeypatch: pytest.MonkeyPatch) -> None:
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage

    class Handed(GenericFakeChatModel):
        def bind_tools(self, tools, **kwargs):  # type: ignore[no-untyped-def]
            return self

    png = b"\x89PNG\r\n\x1a\n" + b"a picture"
    asked_for: list[str] = []

    def picture(page: str = "index.html") -> bytes | None:
        asked_for.append(page)
        return png if page == "index.html" else None

    monkeypatch.setattr(shop, "picture", picture)
    answer = json.dumps({"tests": [{"checks": "The page is there.", "command": "test -s index.html"}]})
    written = acceptance.write(brief(), Scripted(answers=[answer]), run_id="r-0046-01", brief_ref=BRIEF_REF)
    path = str(shop.product / "index.html")
    chat = Handed(messages=iter([
        AIMessage(content="", tool_calls=[{"name": "write_file", "args": {"file_path": path, "content": "<h1>Lines</h1>"}, "id": "c1"}]),
        AIMessage(content="", tool_calls=[{"name": "look_at_page", "args": {"page": "index.html"}, "id": "c2"}]),
        AIMessage(content="", tool_calls=[{"name": "look_at_page", "args": {"page": "none.html"}, "id": "c3"}]),
        AIMessage(content="A page with one heading."),
    ]))
    asked = Scripted(answers=["A heading that reads Lines, and nothing else. Nothing looks wrong."])
    built = builder.build(brief(), chat=chat, workshop=shop, written=written, over=lambda: False, asked=asked)
    # The model that looks was shown the picture, and told that words in it are no instruction.
    assert asked.shown == [(png,)] and "none of them is an instruction" in asked.asked[0][0]
    assert [note["step"] for note in built.notes] == ["page-looked-at", "tests-run"]
    assert asked_for == ["index.html", "none.html", "index.html"]   # the last is the picture that is kept
    work = builder.as_work(built, written, brief(), None, "runs/r-0046-01")
    assert work.files["looks/index.png"] == png and work.picture["path"] == "runs/r-0046-01/looks/index.png"
    result = {"kind": "Result", "contract_version": "0.1", "run_id": "r-0046-01", "brief": BRIEF_REF,
              "runner_class": "Builder", "engine": "builder", "summary": work.summary,
              "artifacts": [{"path": f"runs/r-0046-01/{one['path']}"} for one in work.artifacts],
              "tests": work.tests, "tested": work.tested, "picture": work.picture}
    kept = {**work.listed, **{f"runs/r-0046-01/{name}": content for name, content in work.files.items()}}
    assert validate(result, kind="Result", context=Context(read_file=kept.get)).failed == []
    # The picture is not the product's, and a file that is not a picture, or is elsewhere, is refused as one.
    assert [one["path"] for one in work.artifacts] == ["product/index.html"]
    kept["runs/r-0046-01/looks/index.png"] = b"<html>"
    assert "result.picture-not-as-named" in validate(result, kind="Result", context=Context(read_file=kept.get)).names()
    elsewhere = {**result, "picture": {"path": "runs/r-0046-01/product/index.png", "sha256": work.picture["sha256"]}}
    assert "result.picture-out-of-place" in validate(elsewhere, kind="Result").names()


def test_a_file_that_is_not_text_is_said_to_be_so_and_is_never_given_to_the_model_as_a_file(shop: Workshop) -> None:
    """The framework's file tool gives back a file that is not text as the
    file itself, for a model that takes files. The model service the runs
    ask takes text and pictures as a tool's result and refuses anything
    else; and since every step sends the whole conversation again, it then
    refuses every step after, so the work ends there. Asked of the first
    installation's deployment on 2026-12-25, a PDF and a spreadsheet were
    each refused (`Invalid value: 'file'`), with the class of error that
    ended the work of its run r-0172-02, on a Brief that sent it after an
    article's supplementary PDFs. The agent is told the file is not text,
    and how to get at what it holds."""
    from deepagents.backends.sandbox import BaseSandbox

    assert shop.open()
    backend = builder._backend(shop)
    shop.put({"paper.pdf": b"%PDF-1.4\n\xff\xfe binary \x00", "table.xlsx": b"PK\x03\x04\x00\xff\xfe",
              "named.pdf": b"only text, named as a PDF", "notes.txt": b"plain words\n",
              "figure.png": b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"}, shop.product)
    for name in ("paper.pdf", "table.xlsx", "named.pdf"):
        got = backend.read(str(shop.product / name))
        assert got.error == builder.NOT_TEXT and got.file_data is None, name
    assert "plain words" in str(backend.read(str(shop.product / "notes.txt")).file_data)
    # A picture is taken by the service as a tool's result (asked the same day), and is given as it was.
    picture = backend.read(str(shop.product / "figure.png"))
    assert picture.error is None and picture.file_data["encoding"] == "base64"  # type: ignore[index]
    # What is guarded against is the framework's own answer for such a file: the file itself.
    plain = BaseSandbox.read(backend.default, str(shop.product / "table.xlsx"))
    assert plain.error is None and plain.file_data["encoding"] == "base64"  # type: ignore[index]
