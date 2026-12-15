"""Things a person gave cat to come back to."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from catcore.cat import tasks as tasks_of
from catcore.contracts import model

NOW = datetime(2026, 12, 15, 4, 0, tzinfo=UTC)
WHO = {"actor_class": "person", "person": "Ana Lopez", "account": "example-cat[bot]",
       "message": "https://example.slack.com/archives/C01/p1"}


def made(**changes: object) -> model.Task:
    data = tasks_of.record(ledger="example-org/ledger", at=NOW, kind="time", channel="C01",
                           thread="1797226414.490629", asked_by=WHO, says="look at the result",
                           due_at=NOW + timedelta(hours=2))
    data.update(changes)
    return model.Task.model_validate(data)


def test_a_task_at_a_time_is_due_when_the_time_has_passed() -> None:
    task = made()
    assert tasks_of.due([(7, task)], now=NOW) == []
    assert tasks_of.due([(7, task)], now=NOW + timedelta(hours=1)) == []
    found = tasks_of.due([(7, task)], now=NOW + timedelta(hours=2, minutes=1))
    assert [one.number for one in found] == [7] and found[0].record is None


def test_a_task_is_delivered_once() -> None:
    task = made()
    at = NOW + timedelta(hours=3)
    assert tasks_of.due([(7, task)], now=at)
    done = model.Task.model_validate(tasks_of.delivered(task, at=at))
    assert done.delivered_at is not None
    assert tasks_of.due([(7, done)], now=at + timedelta(days=1)) == [], "said once, not again"


def test_a_task_watching_the_ledger_waits_for_a_record_filed_after_it_was_made() -> None:
    task = model.Task.model_validate(tasks_of.record(
        ledger="example-org/ledger", at=NOW, kind="person-record", channel="C01", thread="",
        asked_by=WHO, says="tell me what Ben files next", about_person="Ben Okafor"))
    # One already on the ledger does not deliver it.
    before = {4: ("Ben Okafor", NOW - timedelta(hours=1))}
    assert tasks_of.due([(7, task)], now=NOW, filed=before) == []
    # Nor does one by somebody else.
    assert tasks_of.due([(7, task)], now=NOW, filed={5: ("Ana Lopez", NOW + timedelta(hours=1))}) == []
    after = {6: ("Ben Okafor", NOW + timedelta(hours=1))}
    found = tasks_of.due([(7, task)], now=NOW + timedelta(hours=2), filed=after)
    assert [(one.number, one.record) for one in found] == [(7, 6)]


def test_what_cat_says_is_the_persons_own_words_back() -> None:
    one = tasks_of.Due(number=7, task=made())
    assert tasks_of.words(one) == "You asked me to come back to this: look at the result"
    with_record = tasks_of.Due(number=7, task=made(), record=6)
    assert "#6" in tasks_of.words(with_record, address="#6")


def test_how_many_a_person_has_waiting_counts_only_those_not_yet_said() -> None:
    waiting = made()
    done = model.Task.model_validate(tasks_of.delivered(made(), at=NOW))
    tasks = [(7, waiting), (8, done), (9, waiting)]
    assert tasks_of.how_many(tasks, "Ana Lopez") == 2
    assert tasks_of.how_many(tasks, "Ben Okafor") == 0
