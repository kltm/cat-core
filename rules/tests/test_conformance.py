from __future__ import annotations

import json

import pytest
from catcore.model import ModelError, Scripted
from catcore.rules import conformance

from .drive import push_result, to, view


def answering(**answer: object) -> Scripted:
    return Scripted(respond=lambda system, user: json.dumps(answer))


def test_a_result_that_addresses_its_brief_is_accepted_and_the_reading_is_kept() -> None:
    model = answering(reasons=["addresses-the-brief"], passages=["Crotamine is reported to act"])
    ledger, board, number = to("running")
    board.conformance = lambda brief, result: conformance.reading(model, brief, result)
    push_result(ledger, board, number)
    after = view(ledger, number)
    assert after.state == "done"
    import yaml

    kept = yaml.safe_load(ledger.read(board.repository(number), "blackboard/r-0001-01/acceptance.yaml"))
    assert kept["conformance"]["passes"] is True and kept["conformance"]["prompt_version"] == "2"
    assert "`conformance`" in ledger.issue(number).comments[-1].body
    # The model was shown the brief's task and the result, as material.
    shown = json.loads(model.asked[0][1])
    assert shown["brief"]["task"].startswith("List the pathways") and shown["result"]["statements"]


def test_a_result_that_is_off_the_subject_is_sent_back_with_the_reading_named() -> None:
    model = answering(reasons=["off-the-subject"], passages=[])
    ledger, board, number = to("running")
    board.conformance = lambda brief, result: conformance.reading(model, brief, result)
    push_result(ledger, board, number)
    last = view(ledger, number).replies[-1][1]
    assert last.event.event_kind == "result-sent-back"
    assert [c.name for c in last.failed_checks] == ["conformance"]


def test_the_reading_is_not_asked_for_when_a_check_by_code_already_failed() -> None:
    from .drive import BAD

    model = answering(reasons=["addresses-the-brief"])
    ledger, board, number = to("running")
    board.conformance = lambda brief, result: conformance.reading(model, brief, result)
    push_result(ledger, board, number, **BAD)
    assert model.asked == []


def test_when_the_model_cannot_be_asked_nothing_is_decided() -> None:
    ledger, board, number = to("running")
    failing = Scripted(answers=[ModelError("service-error")])
    board.conformance = lambda brief, result: conformance.reading(failing, brief, result)
    with pytest.raises(ModelError):
        push_result(ledger, board, number)
    assert view(ledger, number).state == "running"
    # Later the model answers, and the timer's round takes the Result up again.
    board.conformance = lambda brief, result: conformance.reading(
        answering(reasons=["addresses-the-brief"]), brief, result)
    from datetime import timedelta

    board.sweep(ledger.now() - timedelta(hours=1))
    assert view(ledger, number).state == "done"


def test_an_answer_outside_the_fixed_form_is_no_answer() -> None:
    from .board import brief as a_brief

    with pytest.raises(ModelError):
        conformance.reading(answering(reasons=["looks fine to me"]), *_pair(a_brief(1)))
    made = conformance.reading(
        answering(reasons=["contradicts-itself", "addresses-the-brief", "invented"], passages=["a" * 900, 7]),
        *_pair(a_brief(1)))
    assert made.passes is False and made.reasons == ["addresses-the-brief", "contradicts-itself"]
    assert len(made.passages[0]) == 500


def _pair(brief_data: dict):
    from catcore.contracts import model as contracts

    brief = contracts.Brief.model_validate(brief_data)
    result = contracts.Result.model_validate({
        "kind": "Result", "contract_version": "0.1", "run_id": "r-0001-01",
        "brief": {"path": "brief/r-0001-01/brief.yaml", "sha256": "a" * 64},
        "runner_class": "Researcher", "engine": "reader",
        "statements": [{"id": "s1", "label": "idea", "text": "An idea."}]})
    return brief, result
