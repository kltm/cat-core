"""The two classes that deal in what is not yet known: the Explorer, which
proposes, and the Antagonist, which tries to break another run's findings."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from catcore.contracts import model, parse, validate
from catcore.model import Scripted
from catcore.rules.blackboard import Blackboard
from catcore.runner import engines
from catcore.runner.harness import Run

from .board import LEDGER, MemoryLedger, ask, brief
from .drive import RESEARCHER, SETTINGS, say, view
from .test_with_runner import FOUND, PAGE, PLAN, URL, InItsRepository, launched

CLASSES = Path(__file__).resolve().parents[2] / "skeleton" / "runner-templates" / "classes"
EXPLORER = parse((CLASSES / "Explorer.yaml").read_text(), "RunnerClassDefinition")
ANTAGONIST = parse((CLASSES / "Antagonist.yaml").read_text(), "RunnerClassDefinition")
CANDIDATES = {"summary": "Two leads on how crotamine gets in.", "candidates": [
    {"candidate": "Crotamine enters muscle cells through heparan sulfate proteoglycans.",
     "would_support": "Uptake falls when heparan sulfate is removed enzymatically.",
     "would_refute": "Uptake is unchanged in cells that lack heparan sulfate.",
     "why": "It is a small basic polypeptide.", "quotes": [{"page": 1, "quote": "Crotamine is a small basic polypeptide"}]},
    {"candidate": "It needs more research.", "would_support": "Something."},          # not one that can be tested
    {"candidate": "Uptake is energy-dependent.", "would_support": "It stops at 4 C.", "would_refute": "It goes on at 4 C."},
]}


def scripted(run: Run, *answers: Any, found: tuple = (FOUND,)) -> list[dict[str, Any]]:
    run.asked = Scripted(answers=[one if isinstance(one, str) else json.dumps(one) for one in answers])
    plans: list[dict[str, Any]] = []

    def find(plan: dict[str, Any]):
        plans.append(plan)
        return list(found), [{"place": "articles", "asked": ["crotamine"], "found": len(found)}]

    run.find = find
    return plans


def result_of(ledger: MemoryLedger, board: Blackboard, number: int, run: str = "") -> dict[str, Any]:
    return yaml.safe_load(ledger.read(board.repository(number), f"runs/{run or f'r-{number:04d}-01'}/result.yaml"))


def test_the_two_classes_are_ones_an_installation_can_have() -> None:
    assert (EXPLORER.proposes, EXPLORER.attacks, EXPLORER.engine) == (True, None, "explorer")
    assert (ANTAGONIST.attacks, ANTAGONIST.proposes, ANTAGONIST.engine) == (True, None, "antagonist")
    for name in ("explorer", "antagonist"):
        assert engines.Engine(name, asked=Scripted(answers=[])).name == name


def test_an_explorer_returns_candidates_that_can_be_tested_and_no_finding() -> None:
    ledger, board, number, run = launched("explorer", pages=[], of_its_class={"proposes": True, "requires_receipts": False})
    plans = scripted(run, PLAN, CANDIDATES)
    assert run.go() == 0 and view(ledger, number).state == "done" and plans == [PLAN]
    statements = result_of(ledger, board, number)["statements"]
    # The one that could not be tested was left out; the others are ideas, each with what would count for and against.
    assert [one["label"] for one in statements] == ["idea", "idea"]
    assert statements[0]["would_refute"].startswith("Uptake is unchanged") and "Why it is worth a test" in statements[0]["text"]
    # The passage that prompted one is kept with it, exactly as in its page, and it is still an idea.
    assert statements[0]["receipts"][0]["quote"] in FOUND.text and "receipts" not in statements[1]
    told = json.loads(run.asked.asked[1][1])
    assert told["question"].startswith("List the pathways") and told["pages"][0]["text"] == FOUND.text


def test_what_a_proposing_class_returns_as_a_finding_is_sent_back_and_then_refused() -> None:
    # A class that proposes, with an engine that answers: its findings are not candidates.
    ledger, _, number, run = launched("first-sentence", of_its_class={"proposes": True})
    assert run.go() != 0
    after = view(ledger, number)
    assert after.state == "failed"
    failed = {check.name for _, reply in after.replies for check in reply.failed_checks or []}
    assert "result.candidate-given-as-a-finding" in failed


def attacked(*answers: Any, found: tuple = (), first_engine: str = "first-sentence"):
    """A request whose result was accepted, and an Antagonist's request that builds on it, launched."""
    ledger = MemoryLedger()
    board = Blackboard(ledger, SETTINGS, {"Researcher": RESEARCHER.model_copy(update={"engine": first_engine}),
                                          "Antagonist": ANTAGONIST}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None)

    def run_of(number: int) -> Run:
        repository = InItsRepository(ledger, board, board.repository(number))
        ticks = iter(range(0, 10_000_000, 5))
        return Run(run_id=f"r-{number:04d}-01", repository=repository, publish=repository.publish,
                   read_page=lambda ref: engines.Page(reference=ref, text=PAGE, read_at="2026-12-08T12:00:00Z"),
                   sleep=lambda _: None, clock=lambda: next(ticks), poll_s=0)

    first = ledger.opens("What is crotamine?")
    board.input(first)
    say(ledger, board, first, ask("file_brief", brief=brief(first, limits={"time_s": 600, "may_read": [URL]})))
    say(ledger, board, first, "/go")
    assert run_of(first).go() == 0 and view(ledger, first).state == "done"
    second = ledger.opens("Does that hold?")
    board.input(second)
    say(ledger, board, second, ask("file_brief", brief=brief(
        second, runner_class="Antagonist", task="Try the finding of the first result.",
        descends_from=[{"repository": LEDGER, "number": first}])))
    say(ledger, board, second, "/go")
    run = run_of(second)
    scripted(run, *answers, found=found)
    return ledger, board, first, second, run


def test_an_antagonist_is_given_the_result_it_is_to_try_and_returns_a_verdict_on_each_finding() -> None:
    verdict = {"summary": "The one finding stands.", "verdicts": [
        {"claim": "c1", "verdict": "supported", "why": "The source says it in so many words.",
         "ran": "Read the source again; searched for a contrary report.",
         "quotes": [{"page": 1, "quote": "Crotamine is a small basic polypeptide"}]}]}
    ledger, board, first, second, run = attacked({"articles": [["crotamine", "not"]]}, verdict)
    # The blackboard gave the run the first request's accepted result, and said so.
    kept = view(ledger, second).kept
    assert [one.name for one in kept.files] == [f"result-of-{first}.yaml"]
    assert run.go() == 0 and view(ledger, second).state == "done"
    statement = result_of(ledger, board, second)["statements"][0]
    assert (statement["verdict"], statement["label"], statement["ran"]) == (
        "supported", "finding", "Read the source again; searched for a contrary report.")
    assert statement["about"] == {"request": first, "run_id": f"r-{first:04d}-01", "statement": "s1"}
    assert statement["receipts"][0]["reference"] == URL and statement["receipts"][0]["quote"] in PAGE
    # The model was given the claim with what it rests on, and its own source read again, marked as that.
    told = json.loads(run.asked.asked[1][1])
    assert told["claims"][0]["rests_on"][0]["read_again"] is True
    assert told["pages"][0]["what_it_is"] == "the claim's own source, read again"
    assert any(entry["body"] == "tried" for entry in run.log)


def test_a_claim_with_no_verdict_or_no_passage_is_set_aside_or_an_idea_and_never_supported_by_default() -> None:
    silent = {"summary": "Nothing could be said.", "verdicts": []}
    ledger, board, _, second, run = attacked({"articles": []}, silent)
    assert run.go() == 0
    statement = result_of(ledger, board, second)["statements"][0]
    assert (statement["verdict"], statement["label"]) == ("set-aside", "idea") and "receipts" not in statement
    # A verdict of refuted whose passage is not in its page is asked for again, and then stands as an idea.
    wrong = {"summary": "It does not hold.", "verdicts": [
        {"claim": "c1", "verdict": "refuted", "why": "The page says otherwise.", "quotes": [{"page": 1, "quote": "not there"}]}]}
    ledger, board, _, second, run = attacked({"articles": []}, wrong, wrong, wrong)
    assert run.go() == 0
    statement = result_of(ledger, board, second)["statements"][0]
    assert (statement["verdict"], statement["label"]) == ("refuted", "idea") and len(run.asked.asked) == 4


def test_an_antagonist_is_started_only_with_a_result_to_try_and_answers_only_for_what_it_was_given() -> None:
    ledger, board = MemoryLedger(), None
    board = Blackboard(ledger, SETTINGS, {"Researcher": RESEARCHER, "Antagonist": ANTAGONIST}, trail=ledger.trail, now=ledger.now,
                       sleep=lambda _: None)
    first = ledger.opens("What is crotamine?")
    board.input(first)
    say(ledger, board, first, ask("file_brief", brief=brief(first)))
    second = ledger.opens("Does that hold?")
    board.input(second)
    say(ledger, board, second, ask("file_brief", brief=brief(
        second, runner_class="Antagonist", descends_from=[{"repository": LEDGER, "number": first}])))
    say(ledger, board, second, "/go")
    reply = view(ledger, second).replies[-1][1]
    assert [check.name for check in reply.failed_checks] == ["launch.nothing-to-attack"]
    # The checks of a Result of its class: a verdict on each statement, and only on a record the run was given.
    made = parse((Path(__file__).resolve().parents[2] / "contracts" / "examples" / "valid" / "result.yaml").read_text(), "Result")
    one = made.statements[0]
    about = model.ClaimRef(request=999, statement="s1")
    wrong = made.model_copy(update={"statements": [
        one, one.model_copy(update={"id": "s9", "verdict": "refuted", "about": about})]})
    assert validate(json.loads(wrong.model_dump_json(exclude_none=True)), kind="Result").names() == []
    failed = board._of_its_class(view(ledger, second), ANTAGONIST, parse(json.loads(wrong.model_dump_json(exclude_none=True)), "Result"))
    assert [(one.check, one.where) for one in failed] == [
        ("result.verdict-missing", "statements[0]"), ("result.verdict-on-another-record", "statements[1]")]


def test_an_antagonist_takes_up_the_claims_its_brief_names_and_not_the_first_few() -> None:
    """C-BRAIN's requests 94 and 95 each asked for statements s9 to s20 of
    request 92 and each returned verdicts on s1 and s8: the class took the
    first eight findings whatever the Brief said, so both results were
    rejected as off the subject of their own Brief."""
    from catcore.runner.inquiry import CLAIMS, claims_of, named_claims

    result = {"kind": "Result", "run_id": "r-0092-01", "statements": [
        {"id": f"s{n}", "label": "finding", "text": f"The {n}th thing found.",
         "receipts": [{"reference": "https://example.org/a", "quote": "a passage"}]}
        for n in range(1, 21)]}
    given = [engines.Page(reference="given:result-of-92.yaml", text=yaml.safe_dump(result),
                          read_at="2026-12-14T00:00:00Z", standing="given")]
    every = claims_of(given)
    assert len(every) == 20

    # With nothing named, the first its class allows — which is the old behaviour.
    assert [one["statement"] for one in named_claims(every, None)[:CLAIMS]] == [f"s{n}" for n in range(1, 9)]

    # Named, exactly those, in the order the Brief names them.
    named = [model.ClaimRef(request=92, run_id="r-0092-01", statement=f"s{n}") for n in (12, 9, 20)]
    assert [one["statement"] for one in named_claims(every, named)] == ["s12", "s9", "s20"]

    # A Brief may name them without the run, and one that is not there is passed over.
    loose = [model.ClaimRef(request=92, statement="s9"), model.ClaimRef(request=92, statement="s44")]
    assert [one["statement"] for one in named_claims(every, loose)] == ["s9"]


def test_a_brief_naming_claims_of_a_record_the_run_is_not_given_is_refused() -> None:
    """The refusal that would have saved both of those runs: the run reads
    the results of the records it descends from, so a claim of any other is
    nowhere it can read, and that is known when the Brief is filed."""
    ledger = MemoryLedger()
    board = Blackboard(ledger, SETTINGS, {"Researcher": RESEARCHER, "Antagonist": ANTAGONIST},
                       trail=ledger.trail, now=ledger.now, sleep=lambda _: None)
    first = ledger.opens("What is crotamine?")
    board.input(first)
    say(ledger, board, first, ask("file_brief", brief=brief(first)))
    second = ledger.opens("Does that hold?")
    board.input(second)
    say(ledger, board, second, ask("file_brief", brief=brief(
        second, runner_class="Antagonist", descends_from=[{"repository": LEDGER, "number": first}],
        claims=[{"request": first, "statement": "s9"}, {"request": 4242, "statement": "s1"}])))
    reply = view(ledger, second).replies[-1][1]
    assert [check.name for check in reply.failed_checks] == ["brief.claims-not-given"]

    # Naming only claims of a record it is given is accepted.
    say(ledger, board, second, ask("file_brief", brief=brief(
        second, runner_class="Antagonist", descends_from=[{"repository": LEDGER, "number": first}],
        claims=[{"request": first, "statement": "s9"}])))
    assert view(ledger, second).state == "briefed"


def test_a_verdict_on_a_claim_the_brief_did_not_name_is_said_as_that() -> None:
    """What the rejection told cat was `off-the-subject`, which reads as a
    Brief that was not explicit enough. It writes a sharper one, and that
    cannot help when the run never had the named claims in front of it. Now
    the check says which it is."""
    ledger = MemoryLedger()
    board = Blackboard(ledger, SETTINGS, {"Researcher": RESEARCHER, "Antagonist": ANTAGONIST},
                       trail=ledger.trail, now=ledger.now, sleep=lambda _: None)
    first = ledger.opens("What is crotamine?")
    board.input(first)
    say(ledger, board, first, ask("file_brief", brief=brief(first)))
    second = ledger.opens("Does that hold?")
    board.input(second)
    say(ledger, board, second, ask("file_brief", brief=brief(
        second, runner_class="Antagonist", descends_from=[{"repository": LEDGER, "number": first}],
        claims=[{"request": first, "statement": "s9"}])))

    made = parse((Path(__file__).resolve().parents[2] / "contracts" / "examples" / "valid" / "result.yaml").read_text(), "Result")
    one = made.statements[0]
    asked = one.model_copy(update={"id": "a", "verdict": "supported",
                                   "about": model.ClaimRef(request=first, statement="s9")})
    other = one.model_copy(update={"id": "b", "verdict": "supported",
                                   "about": model.ClaimRef(request=first, statement="s1")})
    result = made.model_copy(update={"statements": [asked, other]})
    failed = board._of_its_class(view(ledger, second), ANTAGONIST,
                                 parse(json.loads(result.model_dump_json(exclude_none=True)), "Result"))
    assert [(one.check, one.where) for one in failed] == [("result.verdict-not-asked-for", "statements[1]")]
