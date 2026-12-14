"""The API from a caller's side: cat's client writes typed inputs as cat's
own account, and reads what the blackboard answered."""
from __future__ import annotations

from datetime import timedelta

import pytest
from catcore.blackboard import NotValid
from catcore.blackboard.client import Client, tidy
from catcore.contracts import markers

from .board import OWN, As, brief
from .drive import make, push_result, push_status

CAT = "example-cat[bot]"
ANA = {"actor_class": "person", "person": "Ana Lopez", "message": "https://example.slack.com/archives/C1/p1"}


def cat_and_board():
    ledger, board = make()
    return ledger, board, Client(As(ledger, CAT), blackboard=OWN)


def test_cat_takes_a_request_from_the_ask_to_an_accepted_result_through_the_api() -> None:
    ledger, board, client = cat_and_board()
    number = client.submit_request("Which pathways does crotamine act on?", "Asked in a channel by Ana Lopez.")
    board.input(number)
    assert client.read(number).state == "filed"

    asked = client.file_brief(number, brief(number, written_by={"actor_class": "cat", "account": CAT}))
    board.input(number, asked.node_id)
    answer = client.answer_to(number, asked.node_id)
    assert answer.enacted and client.read(number).state == "briefed"

    go = client.approve_launch(number, "Ana said to go ahead.", asked_for=ANA)
    assert client.answer_to(number, go.node_id) is None  # not yet answered
    board.input(number, go.node_id)
    launched = client.answer_to(number, go.node_id)
    # Who asked is recorded: cat's account wrote it, for a person who is named.
    assert (launched.event.asked_by.actor_class, launched.event.asked_by.account, launched.event.asked_by.person) == (
        "cat", CAT, "Ana Lopez")
    push_status(ledger, board, number)
    push_result(ledger, board, number)
    request = client.read(number)
    assert request.state == "done" and request.runs["r-0001-01"].acceptance is not None
    # What the blackboard said, in order, and from a point on. Since step 5
    # a caller reads the acts and not the machinery advancing: the launch
    # handed to its runtime and the run's report that it started are in the
    # blackboard's own copy, which a caller has no access to.
    kinds = [reply.event.event_kind for reply in client.events(number)]
    assert kinds == ["request-filed", "brief-accepted", "launch-recorded", "result-accepted"]
    assert [reply.event.event_kind for reply in client.events(number, after=3)] == ["result-accepted"]


def test_a_caller_reads_where_a_record_stands_from_the_issues_own_label() -> None:
    # The reply that says a run has started is in the blackboard's copy and
    # in no comment, so the replies a caller can read say the run was
    # launched. Where it stands is the issue's `status:` label, which the
    # blackboard publishes for exactly this and keeps true (rule 1).
    ledger, board, client = cat_and_board()
    number = client.submit_request("Which pathways does crotamine act on?", "Asked by Ana.")
    board.input(number)
    asked = client.file_brief(number, brief(number, written_by={"actor_class": "cat", "account": CAT}))
    board.input(number, asked.node_id)
    go = client.approve_launch(number, "Go ahead.", asked_for=ANA)
    board.input(number, go.node_id)
    push_status(ledger, board, number)

    assert [one for one in ledger.issue(number).labels if one.startswith("status:")] == ["status:running"]
    assert client.read(number).state == "running"
    # A label that names nothing the contract knows is not the blackboard's,
    # and the replies are read instead.
    ledger.labels_by_hand(number, ("status:whatever",))
    assert client.read(number).state == "launching"


def test_a_refusal_comes_back_as_its_failed_checks() -> None:
    _ledger, board, client = cat_and_board()
    number = client.submit_request("A question", "Asked by someone.")
    board.input(number)
    go = client.approve_launch(number)
    board.input(number, go.node_id)
    answer = client.answer_to(number, go.node_id)
    assert not answer.enacted and [check.name for check in answer.failed_checks] == ["launch.no-brief"]


REQUEST = {"kind": "Request", "contract_version": "0.1", "title": "Which pathways does crotamine act on?",
           "ask": "Which cellular pathways is crotamine known to act on?",
           "asker": {"actor_class": "cat", "account": CAT, "person": "Ana Lopez", "message": ANA["message"]}}


def test_a_request_cat_files_for_a_person_names_the_person() -> None:
    _ledger, board, client = cat_and_board()
    number = client.submit_request(REQUEST["title"], "Asked in a channel.", request=REQUEST)
    board.input(number)
    by = client.events(number)[0].event.asked_by
    assert (by.actor_class, by.account, by.person, str(by.message)) == ("cat", CAT, "Ana Lopez", ANA["message"])


def test_only_cat_names_the_person_a_request_is_for() -> None:
    ledger, board = make()
    person = Client(As(ledger, "a-researcher"), blackboard=OWN)
    number = person.submit_request(REQUEST["title"], "Asked.", request=REQUEST)
    board.input(number)
    by = person.events(number)[0].event.asked_by
    assert (by.actor_class, by.account, by.person) == ("person", "a-researcher", None)


def test_an_input_that_fails_its_form_is_not_written() -> None:
    ledger, _, client = cat_and_board()
    number = client.submit_request("A question", "Asked by someone.")
    count = len(ledger.issue(number).comments)
    with pytest.raises(NotValid) as refused:
        client.file_brief(number, {**brief(number), "latitude": "boundless"})
    assert "form.value" in str(refused.value) and len(ledger.issue(number).comments) == count


def test_what_was_said_while_the_caller_was_not_running_is_listed() -> None:
    ledger, board, client = cat_and_board()
    first = client.submit_request("One", "Asked by someone.")
    board.input(first)
    stopped_at = ledger.now() + timedelta(seconds=1)
    ledger.later(5)
    second = client.submit_request("Two", "Asked by someone else.")
    board.input(second)
    asked = client.file_brief(first, brief(first))
    board.input(first, asked.node_id)
    missed = client.list_events(stopped_at)
    assert [(number, reply.event.event_kind) for number, reply in missed] == [
        (second, "request-filed"), (first, "brief-accepted")]


def test_an_event_is_read_from_a_webhook_only_when_the_blackboard_wrote_it() -> None:
    ledger, board, client = cat_and_board()
    number = client.submit_request("A question", "Asked by someone.")
    board.input(number)
    said = ledger.issue(number).comments[-1]

    def payload(author: str, action: str = "created") -> dict:
        return {"action": action, "issue": {"number": number},
                "comment": {"node_id": said.node_id, "id": said.id, "body": said.body, "created_at": said.created_at,
                            "user": {"login": author}}}

    found = client.event_of(payload(OWN))
    assert found[0] == number and found[1].event.event_kind == "request-filed"
    assert client.event_of(payload("a-researcher")) is None  # the same marker, in someone else's comment
    assert client.event_of(payload(OWN, "edited")) is None


def test_cat_records_an_answer_and_finds_it_again() -> None:
    ledger, board, client = cat_and_board()
    answer = {"kind": "Answer", "contract_version": "0.1", "question": "Who approves a visitor request?",
              "answer": "The host's division office.", "sources": [{"reference": "https://example.org/visitors"}],
              "answered_at": "2026-12-09T18:10:00Z"}
    number = client.record_answer("Who approves a visitor request?", answer, "Answered in a channel.")
    board.input(number)
    assert client.read(number).answer and not ledger.issue(number).open
    assert client.search("visitor request") == [number] and client.search("crotamine") == []


def test_text_from_a_model_reaches_the_ledger_without_mentions_or_slack_ids() -> None:
    assert tidy("Asked by <@U012ABCDEF> in <#C012ABCDEF|lab>; cc @someone, see a@b.org") == (
        "Asked by  in ; cc someone, see a@b.org")
    ledger, _, client = cat_and_board()
    number = client.submit_request("A question for @everyone", "From U012ABCDEF.")
    assert ledger.issue(number).title == "A question for everyone" and "U012ABCDEF" not in ledger.issue(number).body
    said = client.add_comment(number, "Thanks @a-researcher.")
    assert "@" not in said.body and markers.find(markers.ASK, said.body) is None
