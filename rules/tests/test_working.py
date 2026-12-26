"""The working phase: a run does the work before it answers.

Until this, a Researcher was one model call over pages code had fetched. Now
an agent with a shell and the file tools reads, fetches and computes first,
and the same engine composes the answer from what it read. The harness, the
engine, the phase around its agent, and the blackboard are the real ones;
the agent and the model are handed what to do.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from catcore.contracts import parse
from catcore.model import Scripted
from catcore.rules.blackboard import Blackboard
from catcore.runner import engines
from catcore.runner.harness import Run
from catcore.runner.workshop import Workshop

from .board import ORG, MemoryLedger, ask, brief, place, request
from .drive import SETTINGS, WITH_CLOUD, say, view
from .test_with_runner import InItsRepository

CLASSES = Path(__file__).resolve().parents[2] / "skeleton" / "runner-templates" / "classes"
PAGE = ("Torpor lowers the brain's metabolic rate sharply. A sentence follows it, so that the first one "
        "can be quoted without taking the whole page.")
URL = "https://example.org/torpor"
OTHER = "https://example.org/hibernation"
TABLE = "group,value\ncontrol,1\nhypothermia,9\n"
QUOTE = "Torpor lowers the brain's metabolic rate sharply."
ANSWER = json.dumps({
    "summary": "One mechanism, from a page and from this run's own counting.",
    "statements": [
        {"label": "finding", "text": "Torpor lowers the metabolic rate of the brain.",
         "quotes": [{"page": 1, "quote": QUOTE}]},
        {"label": "idea", "text": "The table this run kept shows a ninefold difference between the two arms."},
    ],
})
CANDIDATES = json.dumps({
    "summary": "One lead.",
    "candidates": [{"candidate": "Metabolic suppression protects the brain on its own.",
                    "would_support": "Protection survives when temperature is held normal.",
                    "would_refute": "Protection goes when temperature is held normal.",
                    "why": "The run's own counting separates the two arms."}],
})


class Said:
    type = "ai"
    content = "I read one page, counted the two arms, and kept the table."

    def __init__(self) -> None:
        self.usage_metadata = {"input_tokens": 300, "output_tokens": 40}


class Agent:
    """Stands in for the agent: each turn is one call it makes to a tool."""

    def __init__(self, turns: list[Any], said: type = Said) -> None:
        self.turns, self.answered, self.said = list(turns), [], said
        self.tools: dict[str, Any] = {}
        self.given: list[Any] = []

    def take_tools(self, tools: dict[str, Any]) -> None:
        self.tools = tools

    def stream(self, state: dict, config: dict, stream_mode: str):  # type: ignore[no-untyped-def]
        self.given.append(state["messages"])
        for act in self.turns:
            self.answered.append(act(self.tools))
        yield {"messages": [*state["messages"], self.said()]}


#: A turn is made from the workshop the trial opened, so that a turn which
#: writes a file writes it where the agent's own commands would.
def reads(address: str = URL):
    return lambda shop: (lambda tools: tools["read_page"](address))


def keeps(name: str = "table.csv", content: str = TABLE):
    def made(shop: Workshop):
        def act(tools: dict[str, Any]) -> str:
            shop.put({name: content.encode()}, shop.product)
            return tools["keep_data"](name, "The two arms, counted.")
        return act
    return made


class Trial:
    """A request launched for a class that works before it answers."""

    def __init__(self, tmp_path: Path, turns: list[Any], *, answers: tuple[str, ...] = (ANSWER,),
                 engine: str = "reader", pages: list[str] | None = None, builds: bool = True,
                 refuse_workshop: bool = False, said: type = Said) -> None:
        self.ledger = MemoryLedger()
        self.ledger.create_repository("cat-operations")
        definition = parse((CLASSES / "Researcher.yaml").read_text(),
                           "RunnerClassDefinition").model_copy(update={"engine": engine})
        self.board = Blackboard(self.ledger, WITH_CLOUD, {"Researcher": definition}, trail=self.ledger.trail,
                                now=self.ledger.now, sleep=lambda _: None)
        self.number = self.ledger.opens("Why does the torpid brain resist injury?")
        self.board.input(self.number)
        say(self.ledger, self.board, self.number,
            ask("file_brief", brief=brief(self.number,
                                          limits={"time_s": 600, "may_read": [URL] if pages is None else pages})))
        say(self.ledger, self.board, self.number, "/go")
        self.name = self.board.repository(self.number)
        self.repository = InItsRepository(self.ledger, self.board, self.name)
        self.shop = Workshop(tmp_path / "work", separate=False)
        self.agent = Agent([made(self.shop) for made in turns], said)
        self.read: list[str] = []
        self.asked = Scripted(answers=list(answers))
        ticks = iter(range(0, 10_000_000, 5))

        def made() -> tuple[Any, Any]:
            if refuse_workshop:
                raise engines.EngineFailure("setup")
            return self.shop, None

        self.run = Run(run_id="r-0001-01", repository=self.repository, publish=self.repository.publish,
                       read_page=self.a_page, asked=self.asked, agent=self.agent, sleep=lambda _: None,
                       clock=lambda: next(ticks), poll_s=0, builds=made if builds else None)

    def a_page(self, reference: str) -> engines.Page:
        self.read.append(reference)
        return engines.Page(reference=reference, text=PAGE, read_at="2026-12-15T12:00:00Z")

    def go(self) -> int:
        return self.run.go()

    @property
    def envelope(self) -> dict[str, Any]:
        return yaml.safe_load(self.ledger.read(self.name, "brief/r-0001-01/envelope.yaml"))

    @property
    def result(self) -> dict[str, Any]:
        return yaml.safe_load(self.ledger.read(self.name, self.envelope["paths"]["result"]))

    @property
    def manifest(self) -> dict[str, Any]:
        return yaml.safe_load(self.ledger.read(self.name, self.envelope["paths"]["manifest"]))

    def shown(self) -> dict[str, Any]:
        """The JSON the composing call was given."""
        return json.loads(self.asked.asked[-1][1])


def test_a_run_works_before_it_answers_and_what_it_read_there_is_quotable(tmp_path: Path) -> None:
    """The whole point of the phase: a page the agent fetched is kept with
    its checksum, so a finding can still carry a quotation that is in it
    exactly. A page read any other way could not be checked against."""
    trial = Trial(tmp_path, [reads(OTHER)], pages=[])
    assert trial.envelope["runtime"] == "cloud-vm"
    assert trial.go() == 0
    result = trial.result
    assert [one["reference"] for one in result["read"]] == [OTHER]
    finding = next(one for one in result["statements"] if one["label"] == "finding")
    receipt = finding["receipts"][0]
    assert receipt["quote"] == QUOTE and receipt["reference"] == OTHER
    kept = trial.ledger.read(trial.name, receipt["source"]["path"])
    assert kept is not None and QUOTE in kept.decode()


def test_data_the_run_kept_comes_back_as_data_and_not_as_what_it_delivered(tmp_path: Path) -> None:
    """A table a run derived is not a finished thing: it is named so that a
    later request can carry it in its own `files` and go on from there."""
    trial = Trial(tmp_path, [reads(), keeps()])
    assert trial.go() == 0
    result = trial.result
    data = [one for one in result["artifacts"] if one.get("kind") == "data"]
    assert len(data) == 1
    assert data[0]["path"] == "runs/r-0001-01/data/table.csv"
    assert data[0]["description"] == "The two arms, counted."
    assert trial.ledger.read(trial.name, data[0]["path"]) == TABLE.encode()
    # And the manifest says what it is, so that nothing reads it as the deliverable.
    roles = {one["path"]: one["role"] for one in trial.manifest["files"]}
    assert roles["runs/r-0001-01/data/table.csv"] == "data"


def test_the_runs_account_of_its_work_reaches_the_call_that_composes_the_answer(tmp_path: Path) -> None:
    """Without this the work is invisible: the composing model would see the
    pages and nothing of what was computed from them."""
    trial = Trial(tmp_path, [reads(), keeps()])
    assert trial.go() == 0
    shown = trial.shown()
    assert shown["what_this_run_did"] == Said.content
    assert shown["data_it_kept"] == [{"path": "data/table.csv", "what_it_is": "The two arms, counted."}]
    assert "may be quoted" in shown["note"]


def test_a_page_the_working_phase_read_is_not_read_a_second_time_by_the_engine(tmp_path: Path) -> None:
    """The same address fetched twice would be two pages a quotation could
    name, and two entries in what the run says it read."""
    trial = Trial(tmp_path, [reads(URL)], pages=[URL])
    assert trial.go() == 0
    # The phase ran, and the page it read is the one the Brief names.
    assert trial.shown()["what_this_run_did"] == Said.content
    assert trial.read == [URL]
    assert [one["reference"] for one in trial.result["read"]] == [URL]


class Silent(Said):
    """A turn the model spent on a tool call alone, with no prose in it."""

    content = ""


def test_an_agent_that_only_called_tools_still_says_what_it_did(tmp_path: Path) -> None:
    """Seen with the real model: nine calls in a row were tool calls and the
    time ran out before a tenth, so there was no closing message to take the
    account from, and the composing call was given no account at all. On a
    run whose result is computed that is the whole of the substance lost."""
    trial = Trial(tmp_path, [reads(OTHER), keeps()], pages=[], said=Silent)
    assert trial.go() == 0
    said = trial.shown()["what_this_run_did"]
    assert said == ("This run searched 0 time(s), read 1 page(s), and kept 1 file(s) of data. "
                    "It wrote no account of the work itself.")
    # And the data it kept is still named, which is what a later request needs.
    assert trial.shown()["data_it_kept"] == [{"path": "data/table.csv", "what_it_is": "The two arms, counted."}]


def test_a_later_request_can_name_the_data_an_earlier_run_kept(tmp_path: Path) -> None:
    """How data a run kept is iterated on, and it needs nothing new. A
    request names each file it carries by repository, commit, path and
    checksum, and a request's own repository is a repository of the
    organization like any other, so an earlier run's data is nameable
    already. The plan had this down as the one of the three requirements
    with a contract change in it; there is none to make."""
    ledger = MemoryLedger()
    definition = parse((CLASSES / "Researcher.yaml").read_text(), "RunnerClassDefinition")
    board = Blackboard(ledger, SETTINGS, {"Researcher": definition}, trail=ledger.trail, now=ledger.now,
                       sleep=lambda _: None)
    # What an earlier run left in its own repository, at the path its Result named.
    file = place(ledger, "table.csv", TABLE, repository=f"{ORG}/r-0001",
                 origin="data kept by the run r-0001-01")
    file["path"] = "runs/r-0001-01/data/table.csv"
    ledger._commit(f"{ORG}/r-0001", {file["path"]: TABLE})
    file["commit"] = ledger.head(f"{ORG}/r-0001")
    number = ledger.opens("Go on from that table.", ask("submit_request", request=request(files=[file])))
    board.input(number)
    kept = view(ledger, number).kept
    assert kept is not None
    assert [one.path for one in kept.files] == ["request/table.csv"]
    assert ledger.read(board.repository(number), "request/table.csv") == TABLE.encode()
    # And the run is given it, by the copy the blackboard vouches for.
    say(ledger, board, number, ask("file_brief", brief=brief(number, limits={"time_s": 600, "may_read": [URL]})))
    say(ledger, board, number, "/go")
    envelope = yaml.safe_load(ledger.read(board.repository(number), "brief/r-0001-01/envelope.yaml"))
    assert [one["path"] for one in envelope["given"]] == ["request/table.csv"]


def test_an_explorer_proposes_from_the_work_and_makes_no_search_of_its_own(tmp_path: Path) -> None:
    """A search by the engine after the agent has already searched covers the
    same ground twice and pays for it twice."""
    trial = Trial(tmp_path, [reads(OTHER)], answers=(CANDIDATES,), engine="explorer", pages=[])
    assert trial.go() == 0
    # One model call only: the plan-a-search call the engine used to make is not made.
    assert len(trial.asked.asked) == 1
    statements = trial.result["statements"]
    assert [one["label"] for one in statements] == ["idea"]
    assert statements[0]["would_refute"].startswith("Protection goes")
    assert trial.shown()["what_this_run_did"] == Said.content


def test_with_no_machine_the_run_answers_from_its_pages_as_it_did_before(tmp_path: Path) -> None:
    """An installation with no cloud, and a machine whose workshop will not
    open, both leave a run that can still answer from what it is given. It
    answers rather than failing, and says nothing of work it did not do."""
    for options in ({"builds": False}, {"refuse_workshop": True}):
        trial = Trial(tmp_path, [], **options)  # type: ignore[arg-type]
        assert trial.go() == 0
        assert [one["reference"] for one in trial.result["read"]] == [URL]
        assert "what_this_run_did" not in trial.shown()
        assert not [one for one in trial.result.get("artifacts") or [] if one.get("kind") == "data"]


def _log(trial: Trial) -> list[tuple[str, dict[str, Any]]]:
    """The run's log as it was pushed: each step, and what it said."""
    path = trial.envelope["paths"]["result"].rsplit("/", 1)[0] + "/logs/run.jsonl"
    raw = trial.ledger.read(trial.name, path)
    assert raw is not None
    return [(one["body"], one.get("attributes") or {}) for one in map(json.loads, raw.decode().splitlines())]


def test_a_run_that_fails_after_its_work_keeps_the_steps_of_the_work_and_says_where_it_failed(tmp_path: Path) -> None:
    """Two runs on C-BRAIN read their pages for six minutes and ended
    `no-output`, and their logs held two lines: `started` and `failed`
    (requests 170 and 172, 2026-12-25). The steps of the work were kept
    until the work returned and written only with a Result, so a run that
    failed while composing its answer lost every one of them, and the
    failure said nothing of where it happened. Each step is written as it
    is taken, and the failure says where and why."""
    from catcore.contracts import causes

    trial = Trial(tmp_path, [reads(OTHER)], pages=[], answers=("not json", "nor this"))
    assert trial.go() == causes.EXIT_CODES["no-output"]
    log = _log(trial)
    steps = [step for step, _ in log]
    assert steps.index("started") < steps.index("page-read") < steps.index("worked") < steps.index("failed")
    assert dict(log)["page-read"] == {"reference": OTHER, "characters": len(PAGE)}
    assert dict(log)["failed"] == {"cause": "no-output", "at": "composing", "why": "answer-not-json"}
    # The Result carries the cause and nothing of what was said beside it.
    assert trial.result["failure"]["cause"] == "no-output" and "why" not in trial.result["failure"]

    # A run that succeeds has each step once: they are not written a second time with its Result.
    fine = Trial(tmp_path / "fine", [reads(OTHER)], pages=[])
    assert fine.go() == 0
    assert [step for step, _ in _log(fine)].count("page-read") == 1


class Refused(Agent):
    """An agent whose model service refuses a request partway through."""

    def stream(self, state: dict, config: dict, stream_mode: str):  # type: ignore[no-untyped-def]
        import httpx
        import openai

        for act in self.turns:
            self.answered.append(act(self.tools))
        yield {"messages": state["messages"]}
        said = "Invalid 'messages[7].content': see https://example.invalid/errors for the forms a message takes."
        raise openai.BadRequestError(
            said, response=httpx.Response(400, request=httpx.Request("POST", "https://x")),
            body={"message": said, "code": "invalid_value", "param": "messages[7].content"})


def test_what_stopped_the_work_is_in_the_log_as_the_service_said_it(tmp_path: Path) -> None:
    """Every run of two requests had its work stopped by a refusal from the
    model service, and the log said `OpenAIInvalidRequestError` and no more:
    which of the things a 400 can mean it was, nothing recorded (C-BRAIN,
    2026-12-25). The service's own code, the parameter it names, and the
    start of its message are kept, with any address left out. The answer is
    still composed from what had been read."""
    trial = Trial(tmp_path, [], pages=[])
    trial.run.agent = Refused([reads(OTHER)(trial.shop)])
    assert trial.go() == 0
    stopped = dict(_log(trial))["working-stopped"]
    assert stopped == {"error_class": "BadRequestError", "status": 400, "code": "invalid_value",
                       "param": "messages[7].content",
                       "message": "Invalid 'messages[7].content': see <address> for the forms a message takes."}
    assert dict(_log(trial))["worked"]["stopped"] == "stopped"
    assert [one["reference"] for one in trial.result["read"]] == [OTHER]


def test_another_address_for_the_same_text_is_not_kept_as_another_page(tmp_path: Path) -> None:
    """One run kept an article twice, once under its address and once under
    that address with `?report=printable` added, and four notices from one
    site under four more: each was listed in its Result as a page read and
    each was shown again to the call that composed the answer (C-BRAIN,
    r-0172-02, 2026-12-25). The same text is one page, and the agent is told
    so, since asking for it under a third address gives the same again."""
    trial = Trial(tmp_path, [reads(OTHER), reads(OTHER + "?report=printable")], pages=[])
    assert trial.go() == 0
    assert [one["reference"] for one in trial.result["read"]] == [OTHER]
    assert "Read and kept at `pages/page-1.txt`" in trial.agent.answered[0]
    assert "the same text as a page this run already keeps, at `pages/page-1.txt`" in trial.agent.answered[1]
    assert [step for step, _ in _log(trial)].count("page-read") == 1


def test_a_page_the_brief_names_under_a_second_address_is_shown_to_the_composing_call_once(tmp_path: Path) -> None:
    """A Brief named an article and the same article with a query added.
    The work kept it once; the call that composed the answer then read the
    second address for itself, because the address was not one the work had
    read, and was shown the article's 91,600 characters twice (C-BRAIN,
    request 172, tried again 2026-12-25)."""
    trial = Trial(tmp_path, [reads(URL)], pages=[URL, URL + "?report=printable"])
    assert trial.go() == 0
    assert [one["reference"] for one in trial.result["read"]] == [URL]
    assert [one["reference"] for one in trial.shown()["pages"]] == [URL]
