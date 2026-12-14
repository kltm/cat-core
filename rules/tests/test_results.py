"""What people, and cat, say about a result: assessments, corrections, and
the answer records cat keeps."""
from __future__ import annotations

import json
from typing import Any

import yaml
from catcore.contracts import validate
from catcore.model import Scripted
from catcore.rules.blackboard import Blackboard
from catcore.runner import engines
from catcore.runner.harness import Run

from .board import OWN, MemoryLedger, ask, brief
from .drive import RESEARCHER, SETTINGS, make, say, to, view
from .test_with_runner import PAGE, URL, InItsRepository

CAT = "example-cat[bot]"
DISPUTE = "The second finding rests on a page about another toxin."


def last(ledger: MemoryLedger, number: int) -> Any:
    return view(ledger, number).replies[-1][1]


def failed(ledger: MemoryLedger, number: int) -> list[str]:
    return [check.name for check in last(ledger, number).failed_checks or []]


# ----- assessments ------------------------------------------------------------------------


def test_a_person_disputes_and_cats_differing_assessment_stays_beside_theirs() -> None:
    ledger, board, number = to("done")
    say(ledger, board, number, ask("record_assessment", value="disputed", reason=DISPUTE), "a-researcher")
    say(ledger, board, number, ask("record_assessment", value="accepted", reason="The findings answer the task."), CAT)
    after = view(ledger, number)
    assert after.state == "done"
    values = {who: given.value for (_, who), given in after.assessments.items()}
    assert values == {"a-researcher": "disputed", CAT: "accepted"}
    assert last(ledger, number).assessment.assessed_by.actor_class == "cat"
    # On the issue and in the request's repository.
    kept = [p for p in ledger.repos[board.repository(number)].files["main"] if "/assessments/" in p]
    assert len(kept) == 2
    assert all(validate(ledger.read(board.repository(number), p), kind="Assessment").ok for p in kept)
    assert "disputes the result" in ledger.issue(number).comments[-3].body
    # The reason is the person's own, in their comment; the reply does not repeat it.
    assert DISPUTE not in ledger.issue(number).comments[-3].body


def test_a_person_replaces_or_takes_back_their_own_and_nobody_elses() -> None:
    ledger, board, number = to("done")
    say(ledger, board, number, ask("record_assessment", value="disputed", reason=DISPUTE), "a-researcher")
    say(ledger, board, number, ask("record_assessment", value="accepted", reason="Checked again; it holds."),
        "a-colleague")
    say(ledger, board, number, ask("record_assessment", value="accepted", reason="I was wrong."), "a-researcher")
    assert {who: a.value for (_, who), a in view(ledger, number).assessments.items()} == {
        "a-researcher": "accepted", "a-colleague": "accepted"}
    say(ledger, board, number, ask("record_assessment", withdraw=True), "a-colleague")
    assert list(view(ledger, number).assessments) == [("r-0001-01", "a-researcher")]
    say(ledger, board, number, ask("record_assessment", withdraw=True), "a-colleague")
    assert failed(ledger, number) == ["assessment.nothing-to-withdraw"]


def test_an_assessment_needs_a_reason_a_value_and_an_accepted_result() -> None:
    ledger, board, number = to("done")
    say(ledger, board, number, ask("record_assessment", value="disputed"))
    assert failed(ledger, number) == ["assessment.no-reason"]
    say(ledger, board, number, ask("record_assessment", reason="Hm."))
    assert failed(ledger, number) == ["assessment.no-value"]
    say(ledger, board, number, ask("record_assessment", value="disputed", reason=DISPUTE), "github-actions[bot]")
    assert failed(ledger, number) == ["assessment.not-for-a-runner"]
    assert view(ledger, number).assessments == {}
    ledger, board, number = to("failed")
    say(ledger, board, number, ask("record_assessment", value="disputed", reason=DISPUTE))
    assert failed(ledger, number) == ["assessment.no-accepted-result"]


def test_cat_asks_for_a_person_and_only_cat_may() -> None:
    ledger, board, number = to("done")
    named = {"actor_class": "person", "person": "Ana Lopez", "message": "https://example.slack.com/archives/C1/p1"}
    say(ledger, board, number, ask("record_assessment", value="disputed", reason=DISPUTE, asked_for=named), CAT)
    given = view(ledger, number).assessments[("r-0001-01", "person:Ana Lopez")]
    assert (given.assessed_by.actor_class, given.assessed_by.account, given.assessed_by.person) == (
        "cat", CAT, "Ana Lopez")
    assert "cat, for Ana Lopez disputes" in ledger.issue(number).comments[-1].body
    # A person's account cannot speak for another person this way.
    say(ledger, board, number, ask("record_assessment", value="accepted", reason="Fine.", asked_for=named),
        "a-colleague")
    assert ("r-0001-01", "a-colleague") in view(ledger, number).assessments


def test_what_people_said_goes_to_the_next_run() -> None:
    """A person disputes a result, and the reason reaches the next run."""
    ledger = MemoryLedger()
    definition = RESEARCHER.model_copy(update={"engine": "reader"})
    board = Blackboard(ledger, SETTINGS, {"Researcher": definition}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None)
    number = ledger.opens("What is crotamine?")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number, limits={"time_s": 600, "may_read": [URL]})))
    say(ledger, board, number, "/go")
    answer = json.dumps({"summary": "It is a polypeptide.", "statements": [
        {"label": "finding", "text": "Crotamine is a small basic polypeptide.",
         "quotes": [{"page": 1, "quote": "Crotamine is a small basic polypeptide"}]}], "could_not": []})

    def run(run_id: str, asked: Scripted) -> int:
        repository = InItsRepository(ledger, board, board.repository(number))
        ticks = iter(range(0, 10_000_000, 5))
        return Run(run_id=run_id, repository=repository, publish=repository.publish, asked=asked,
                   read_page=lambda ref: engines.Page(reference=ref, text=PAGE, read_at="2026-12-08T12:00:00Z"),
                   sleep=lambda _: None, clock=lambda: next(ticks), poll_s=0).go()

    first = Scripted(answers=[answer])
    assert run("r-0001-01", first) == 0 and view(ledger, number).state == "done"
    assert "earlier_runs" not in json.loads(first.asked[0][1])

    say(ledger, board, number, ask("record_assessment", value="disputed", reason=DISPUTE), "a-researcher")
    say(ledger, board, number, ask("record_assessment", value="accepted", reason="It answers the task."), CAT)
    say(ledger, board, number, "/retry")
    repository = board.repository(number)
    after = view(ledger, number)
    earlier = yaml.safe_load(ledger.read(repository, "brief/r-0001-02/earlier.yaml"))
    assert validate(earlier, kind="EarlierRuns").ok
    assert earlier["runs"][0]["outcome"] == "done"
    assert {a["reason"] for a in earlier["runs"][0]["assessments"]} == {DISPUTE, "It answers the task."}
    # Pinned with the Brief, and named by the envelope.
    assert [entry.path for entry in after.launch_pin.files][-1] == "brief/r-0001-02/earlier.yaml"
    envelope = yaml.safe_load(ledger.read(repository, "brief/r-0001-02/envelope.yaml"))
    assert envelope["earlier"]["sha256"] == after.launch_pin.files[-1].sha256

    second = Scripted(answers=[answer])
    assert run("r-0001-02", second) == 0
    told = json.loads(second.asked[0][1])["earlier_runs"]
    assert told[0]["run"] == "r-0001-01" and told[0]["ended"] == "done"
    assert {said["reason"] for said in told[0]["said_of_its_result"]} == {DISPUTE, "It answers the task."}
    # Both runs' results stand, each with its own assessments.
    final = view(ledger, number)
    assert final.runs["r-0001-01"].outcome == final.runs["r-0001-02"].outcome == "done"
    assert all(of == "r-0001-01" for of, _ in final.assessments)


# ----- corrections ----------------------------------------------------------------------------


def test_a_run_recorded_as_failed_whose_result_did_arrive_is_corrected_to_done_and_pinned() -> None:
    ledger, board, number = to("failed")
    repository = board.repository(number)
    say(ledger, board, number, ask("correct_outcome", outcome="done", reason="The result is there and is complete."),
        "a-maintainer")
    after = view(ledger, number)
    reply = last(ledger, number)
    assert after.state == "done" and after.runs["r-0001-01"].outcome == "done"
    assert (reply.correction.was, reply.correction.outcome, reply.correction.corrected_by.account) == (
        "failed", "done", "a-maintainer")
    assert reply.pin.purpose == "correction" and ledger.repos[repository].tags["corrected/r-0001-01"] == reply.pin.commit
    assert all(ledger.read(repository, entry.path, reply.pin.commit) is not None for entry in reply.pin.files)
    text = ledger.issue(number).comments[-1].body
    assert "corrected after the fact" in text and "The first record stays where it is" in text
    # The first record is still on the issue, and the result can now be assessed.
    assert any(r.outcome == "failed" and r.cause == "result-rejected" for _, r in after.replies)
    say(ledger, board, number, ask("record_assessment", value="disputed", reason=DISPUTE))
    assert ("r-0001-01", "a-researcher") in view(ledger, number).assessments


def test_a_correction_is_refused_when_it_cannot_be_right() -> None:
    ledger, board, number = to("running")
    say(ledger, board, number, ask("correct_outcome", outcome="failed", reason="It is stuck."))
    assert failed(ledger, number) == ["correction.run-in-progress"]
    ledger, board, number = to("cancelled")
    say(ledger, board, number, ask("correct_outcome", outcome="done", reason="It finished."))
    assert failed(ledger, number) == ["correction.no-result"]  # nothing was pushed
    say(ledger, board, number, ask("correct_outcome", outcome="cancelled", reason="Yes."))
    assert failed(ledger, number) == ["correction.changes-nothing"]
    say(ledger, board, number, ask("correct_outcome", outcome="failed"))
    assert failed(ledger, number) == ["correction.no-reason"]
    say(ledger, board, number, ask("correct_outcome", outcome="failed", reason="x"), "github-actions[bot]")
    assert failed(ledger, number) == ["correction.not-for-a-runner"]
    assert view(ledger, number).state == "cancelled"
    say(ledger, board, number, ask("correct_outcome", outcome="failed", reason="It was killed, not stopped."))
    assert (view(ledger, number).state, last(ledger, number).cause) == ("failed", "as-corrected")


# ----- answer records ---------------------------------------------------------------------------


def answer(**changes: Any) -> dict:
    made = {
        "kind": "Answer", "contract_version": "0.1",
        "question": "Who approves a visitor request?",
        "answer": "The host's division office.",
        "sources": [{"reference": "https://example.org/visitors", "standing": "corpus"}],
        "askers": [{"actor_class": "person", "person": "Ana Lopez"}],
        "answered_at": "2026-12-09T18:10:00Z",
    }
    made.update(changes)
    return made


def test_cat_records_an_answer_as_a_closed_issue() -> None:
    ledger, board = make()
    number = ledger.opens("Who approves a visitor request?", ask("record_answer", answer=answer()), author=CAT)
    board.input(number)
    issue = ledger.issue(number)
    assert not issue.open and issue.labels == ("kind:answer",)
    assert view(ledger, number).answer and view(ledger, number).state is None
    assert "Answer recorded" in issue.comments[-1].body
    # Nothing on it is a request, and closing or reopening it stops nothing.
    say(ledger, board, number, "/go")
    board.closed(number, "a-researcher")
    board.sweep(ledger.now())
    assert [c.author for c in ledger.issue(number).comments] == [OWN, "a-researcher"]
    assert ledger.issue(number).labels == ("kind:answer",)


def test_a_gap_is_labelled_and_a_newer_answer_supersedes_an_older_one() -> None:
    ledger, board = make()
    old = ledger.opens("Who approves a visitor request?", ask("record_answer", answer=answer()), author=CAT)
    board.input(old)
    newer = answer(answer="The Area office, since July.", sources=None, gap=True,
                   suggested_sources=["The visitor policy page"], supersedes=[old])
    number = ledger.opens("Who approves a visitor request?", ask("record_answer", answer=newer), author=CAT)
    board.input(number)
    assert set(ledger.issue(number).labels) == {"kind:answer", "corpus:gap"}
    assert "superseded" in ledger.issue(old).labels
    assert last(ledger, old).superseded_by == number and f"#{number} replaces this one" in ledger.issue(old).comments[-1].body


def test_an_answer_record_is_cats_to_write_and_replaces_only_answers() -> None:
    ledger, board = make()
    number = ledger.opens("A question", ask("record_answer", answer=answer()), author="a-researcher")
    board.input(number)
    assert failed(ledger, number) == ["answer.not-from-cat"] and ledger.issue(number).open
    request = ledger.opens("A request")
    board.input(request)
    number = ledger.opens("A question", ask("record_answer", answer=answer(supersedes=[request])), author=CAT)
    board.input(number)
    assert failed(ledger, number) == ["answer.supersedes-what-is-not-an-answer"]
    assert "superseded" not in ledger.issue(request).labels


# ----- rule 4 ---------------------------------------------------------------------------------------


def test_a_label_that_reads_as_an_assessment_is_said_not_to_be_one_once() -> None:
    ledger, board, number = to("done")
    ledger.labels_by_hand(number, ("status:done", "disputed"), actor="a-maintainer")
    board._cohere(number)
    made = last(ledger, number).repair
    assert (made.rule, made.output, made.found, made.changed_by) == (4, "looks-like-an-assessment", ["disputed"],
                                                                     "a-maintainer")
    assert "A label is not an assessment" in ledger.issue(number).comments[-1].body
    assert "disputed" in ledger.issue(number).labels and view(ledger, number).assessments == {}
    count = len([c for c in ledger.issue(number).comments if c.author == OWN])
    board._cohere(number)
    assert len([c for c in ledger.issue(number).comments if c.author == OWN]) == count


def test_a_reason_goes_with_its_comment() -> None:
    """What a person wrote is in their own comment and nowhere on the issue
    besides: when the comment goes, a later run is told the assessment and
    not the reason."""
    ledger, board, number = to("done")
    said = ledger.says(number, ask("record_assessment", value="disputed", reason=DISPUTE))
    board.input(number, said.node_id)
    assert not any(DISPUTE in c.body for c in ledger.issue(number).comments if c.author == OWN)
    ledger.deletes_by_hand(said.node_id)
    say(ledger, board, number, "/retry")
    earlier = yaml.safe_load(ledger.read(board.repository(number), "brief/r-0001-02/earlier.yaml"))
    assert earlier["runs"][0]["assessments"][0]["value"] == "disputed"
    assert "reason" not in earlier["runs"][0]["assessments"][0]
