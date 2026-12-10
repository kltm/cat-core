"""A request in several parts: each part a request of its own, and the whole
told where each stands."""
from __future__ import annotations

from datetime import timedelta

from catcore.contracts import validate
from catcore.rules.blackboard import Blackboard

from .board import LEDGER, MemoryLedger, ask, brief, place, request, sha
from .drive import (
    RESEARCHER,
    SETTINGS,
    corrected_to,
    give,
    make,
    push_result,
    push_status,
    say,
    view,
)

LONG_AGO = timedelta(days=1)


def whole_and(ledger: MemoryLedger, board: Blackboard, parts: int = 1, **carried: object) -> tuple[int, list[int]]:
    whole = ledger.opens("Carry out the crotamine brief", ask("submit_request", request=request(**carried)))
    board.input(whole)
    return whole, [part(ledger, board, whole, f"Part {n} of the brief") for n in range(1, parts + 1)]


def part(ledger: MemoryLedger, board: Blackboard, whole: int, title: str = "A part", **carried: object) -> int:
    asked = request(title=title, part_of={"repository": LEDGER, "number": whole}, **carried)
    number = ledger.opens(title, ask("submit_request", request=asked))
    board.input(number)
    return number


def told(ledger: MemoryLedger, whole: int) -> list[tuple[str, int, dict[int, str]]]:
    """What the whole's issue was told of its parts, in order."""
    return [(reply.event.event_kind, reply.part, {one.number: str(getattr(one.state, 'value', one.state)) for one in reply.parts})
            for _, reply in view(ledger, whole).replies if reply.part is not None]


def run(ledger: MemoryLedger, board: Blackboard, number: int) -> None:
    say(ledger, board, number, ask("file_brief", brief=brief(number)))
    say(ledger, board, number, "/go")
    push_status(ledger, board, number)
    push_result(ledger, board, number)
    assert view(ledger, number).state == "done"


def test_a_part_is_a_request_of_its_own_and_its_whole_is_told_it_was_filed() -> None:
    ledger, board = make()
    whole, (one,) = whole_and(ledger, board)
    assert (view(ledger, one).state, view(ledger, whole).state) == ("filed", "filed")
    assert told(ledger, whole) == [("part-filed", one, {one: "filed"})]
    comment, reply = view(ledger, whole).replies[-1]
    assert validate(reply.model_dump(mode="json"), kind="Reply").ok and reply.state is None
    assert f"**Part #{one} was filed.**" in comment.body and f"- #{one}: `filed`" in comment.body
    assert "(0 of 1 ended)" in comment.body
    assert view(ledger, whole).parts[one].state == "filed"


def test_the_whole_is_told_when_each_part_ends_and_where_every_part_then_stands() -> None:
    ledger, board = make()
    whole, (one, two) = whole_and(ledger, board, 2)
    run(ledger, board, one)
    assert told(ledger, whole)[-1] == ("part-ended", one, {one: "done", two: "filed"})
    comment = view(ledger, whole).replies[-1][0]
    assert f"**Part #{one} ended: `done`.**" in comment.body and "(1 of 2 ended)" in comment.body
    say(ledger, board, two, "/stop")
    assert told(ledger, whole)[-1] == ("part-ended", two, {one: "done", two: "cancelled"})
    assert "(2 of 2 ended)" in view(ledger, whole).replies[-1][0].body
    # The whole is a request like any other, and is where it was: nothing ran on it.
    assert view(ledger, whole).state == "filed"
    # Going over it all again says nothing twice.
    count = len(ledger.issue(whole).comments)
    board.sweep(ledger.now() - LONG_AGO)
    assert len(ledger.issue(whole).comments) == count


def test_what_cannot_be_a_whole() -> None:
    ledger, board = make()
    whole, (one,) = whole_and(ledger, board)
    answer = ledger.opens("An answer", ask("record_answer", answer={
        "kind": "Answer", "contract_version": "0.1", "question": "What is crotamine?", "answer": "A polypeptide.",
        "sources": [{"reference": "https://example.org/crotamine", "standing": "open-web"}],
        "answered_by": {"actor_class": "cat", "account": "example-cat[bot]"}}), "example-cat[bot]")
    board.input(answer)
    planted = ledger.says(whole, "The participant's date of birth: 1901-01-01.", "a-colleague")
    board.input(whole, planted.node_id)
    (incident,) = ledger.incidents()
    for named, check in (
        ({"repository": LEDGER, "number": 999}, "request.part-of-nothing"),
        ({"repository": LEDGER, "number": incident}, "request.part-of-nothing"),
        ({"repository": LEDGER, "number": one}, "request.part-of-a-part"),
        ({"repository": "example-org/another", "number": whole}, "request.part-of-another-ledger"),
        ({"repository": LEDGER, "number": answer}, "request.part-of-nothing"),
    ):
        number = ledger.opens("A part", ask("submit_request", request=request(part_of=named)))
        board.input(number)
        last = view(ledger, number).replies[-1][1]
        assert (view(ledger, number).state, [c.name for c in last.failed_checks]) == (None, [check]), named
        assert [c.where for c in last.failed_checks] == ["request.part_of"]
    assert told(ledger, whole) == [("part-filed", one, {one: "filed"})]
    # A request that names itself: its number is the next one.
    itself = len(ledger.issues) + 1
    number = ledger.opens("A part", ask("submit_request", request=request(part_of={"repository": LEDGER,
                                                                                "number": itself})))
    board.input(number)
    assert number == itself and view(ledger, number).replies[-1][1].failed_checks[0].name == "request.part-of-nothing"


def test_a_part_the_blackboard_starts_again_by_itself_has_not_ended() -> None:
    ledger, board = make()
    whole, (one,) = whole_and(ledger, board)
    say(ledger, board, one, ask("file_brief", brief=brief(one)))
    say(ledger, board, one, "/go")
    give(ledger, board, one, "silent")  # it never started: recorded as failed, and started again once
    assert view(ledger, one).state == "launching" and view(ledger, one).automatic
    assert told(ledger, whole) == [("part-filed", one, {one: "filed"})]
    give(ledger, board, one, "silent")
    assert view(ledger, one).state == "failed"
    assert told(ledger, whole)[-1] == ("part-ended", one, {one: "failed"}) and len(told(ledger, whole)) == 2


def test_a_part_run_again_or_corrected_is_another_ending() -> None:
    ledger, board = make()
    whole, (one,) = whole_and(ledger, board)
    run(ledger, board, one)
    say(ledger, board, one, "/retry")
    push_status(ledger, board, one)
    push_result(ledger, board, one)
    assert [(kind, states) for kind, _, states in told(ledger, whole)] == [
        ("part-filed", {one: "filed"}), ("part-ended", {one: "done"}), ("part-ended", {one: "done"})]
    assert [reply.answers for _, reply in view(ledger, whole).replies if reply.part][1:] == [
        f"part:{one}:r-{one:04d}-01:done", f"part:{one}:r-{one:04d}-02:done"]
    say(ledger, board, one, ask("correct_outcome", outcome=corrected_to("done"),
                                reason="The record of how this run ended is wrong."))
    assert told(ledger, whole)[-1] == ("part-ended", one, {one: "failed"})


def test_a_part_withdrawn_before_anything_ran_has_ended_too() -> None:
    ledger, board = make()
    whole, (one,) = whole_and(ledger, board)
    say(ledger, board, one, "/stop")
    assert told(ledger, whole)[-1] == ("part-ended", one, {one: "cancelled"})
    assert view(ledger, whole).replies[-1][1].answers == f"part:{one}:none:cancelled"


def test_a_whole_not_told_because_the_service_stopped_is_told_by_the_next_sweep() -> None:
    ledger, board = make()
    whole, (one,) = whole_and(ledger, board)
    board._tell_whole = lambda number: (_ for _ in ()).throw(ConnectionError("no network"))  # type: ignore[method-assign]
    run(ledger, board, one)
    assert told(ledger, whole) == [("part-filed", one, {one: "filed"})]
    # Another start of the service: nothing is kept from the first.
    again = Blackboard(ledger, SETTINGS, {"Researcher": RESEARCHER}, now=ledger.now, sleep=lambda _: None)
    again.sweep(ledger.now() - LONG_AGO)
    assert told(ledger, whole)[-1] == ("part-ended", one, {one: "done"})


def test_a_part_is_given_what_its_whole_keeps_and_what_an_earlier_part_returned() -> None:
    text = "Aim one is to say what crotamine is. Aim two is to list the channels it acts on.\n"
    ledger, board = make()
    whole, _ = whole_and(ledger, board, 0, files=[place(ledger, "brief.md", text)])
    kept = view(ledger, whole).kept
    from_whole = {"name": "brief.md", "repository": kept.repository, "commit": kept.commit,
                  "path": "request/brief.md", "sha256": sha(text)}
    one = part(ledger, board, whole, "Aim one", files=[from_whole])
    assert ledger.read(board.repository(one), "request/brief.md") == text.encode()
    run(ledger, board, one)
    # The second part reads the first's accepted result, at the commit the blackboard vouched for.
    accepted = view(ledger, one).runs[f"r-{one:04d}-01"].acceptance
    result = next(file for file in accepted.files if file.path.endswith("/result.yaml"))
    two = part(ledger, board, whole, "Aim two", files=[from_whole, {
        "name": f"result-of-{one}.yaml", "repository": accepted.repository, "commit": accepted.commit,
        "path": result.path, "sha256": result.sha256}])
    names = {file.name: file.sha256 for file in view(ledger, two).kept.files}
    assert names == {"brief.md": sha(text), f"result-of-{one}.yaml": result.sha256}
    assert told(ledger, whole)[-1] == ("part-filed", two, {one: "done", two: "filed"})


def test_a_whole_may_have_a_run_of_its_own() -> None:
    ledger, board = make()
    whole, (one,) = whole_and(ledger, board)
    run(ledger, board, one)
    run(ledger, board, whole)
    assert view(ledger, whole).state == "done" and view(ledger, whole).parts[one].state == "done"


def test_every_refusal_about_parts_has_its_sentence() -> None:
    from catcore.rules import replies

    for check in ("request.part-of-another-ledger", "request.part-of-nothing", "request.part-of-a-part"):
        assert replies.REFUSALS[check]
