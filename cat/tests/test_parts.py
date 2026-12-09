"""cat's parts, each by itself: the gate, the queue, the address of a
message, and what a model is shown of a thread."""
from __future__ import annotations

from catcore.cat import gate
from catcore.cat.slack import Memory, Message, thread_key, where
from catcore.cat.store import Entry, Store, Thread
from catcore.cat.turn import shown

CAT = "UCAT00001"


def said(text: str, **more: object) -> Message:
    return Message(channel="C0000000001", ts="1765300001.000001", user="U0000000ANA", text=text, **more)


def test_cat_answers_when_called_on_and_in_a_thread_it_was_called_into() -> None:
    new = Thread(key="k", channel="C0000000001", root="1.0")
    assert gate.decide(said(f"<@{CAT}> are you there?"), new, CAT) == (True, "mentioned")
    assert gate.decide(said("are you there?"), new, CAT) == (False, "not-summoned")
    assert gate.decide(said("and this?"), Thread(key="k", channel="C", root="1.0", summoned=True), CAT) == (
        True, "summoned-before")
    assert gate.decide(said("hello", direct=True), new, CAT) == (True, "direct")


def test_cat_stays_out_of_what_is_said_to_another_and_of_a_thread_it_left() -> None:
    called = Thread(key="k", channel="C", root="1.0", summoned=True)
    assert gate.decide(said("<@U0000000BEN> what do you think?"), called, CAT) == (False, "addresses-another-user")
    left = Thread(key="k", channel="C", root="1.0", summoned=True, dismissed=True)
    assert gate.decide(said("anyone?"), left, CAT) == (False, "dismissed")
    # A mention calls it back, whoever else is named.
    assert gate.decide(said(f"<@{CAT}> and <@U0000000BEN>: come back"), left, CAT) == (True, "mentioned")


def test_a_persons_item_is_taken_before_an_event_and_the_same_item_is_added_once() -> None:
    store = Store()
    assert store.put("event:1", "request:4", False, {"n": 1})
    assert store.put("slack:C:2", "slack:C:2", True, {"n": 2})
    assert not store.put("slack:C:2", "slack:C:2", True, {"n": 2})
    first = store.take()
    assert first.people and first.payload == {"n": 2}
    store.done(first)
    # Handled, and still known: the same message sent again is not handled twice.
    assert not store.put("slack:C:2", "slack:C:2", True, {"n": 2})
    assert store.take().key == "event:1"


def test_one_item_at_a_time_from_a_thread_and_what_was_in_hand_is_taken_up_again(tmp_path) -> None:
    store = Store(tmp_path / "cat.db")
    store.put("slack:C:1", "slack:C:1", True, {})
    store.put("slack:C:1b", "slack:C:1", True, {})
    store.put("slack:C:9", "slack:C:9", True, {})
    first = store.take()
    assert first.key == "slack:C:1"
    # The second message of the same thread waits; another thread's does not.
    assert store.take().key == "slack:C:9"
    assert store.take() is None
    # The service stops with two items in hand, and starts again.
    again = Store(tmp_path / "cat.db")
    assert again.recover() == 2
    assert [again.take().key, again.take().key] == ["slack:C:1", "slack:C:9"]


def test_a_thread_is_kept_with_its_conversation(tmp_path) -> None:
    store = Store(tmp_path / "cat.db")
    thread = store.thread("slack:C:1", "C", "1")
    thread.history.append(Entry(kind="person", text="hello", who="U1", id="slack:C:1"))
    thread.summoned = True
    store.save(thread)
    kept = Store(tmp_path / "cat.db").thread("slack:C:1")
    assert (kept.channel, kept.root, kept.summoned, kept.history[0].text) == ("C", "1", True, "hello")


def test_a_messages_address_names_its_channel_and_thread() -> None:
    slack = Memory()
    first = slack.says("C0000000001", "U1", "a question")
    reply = slack.says("C0000000001", "U1", "go ahead", thread=first.ts)
    assert where(slack.link("C0000000001", first.ts)) == ("C0000000001", first.ts)
    assert where(slack.link("C0000000001", reply.ts)) == ("C0000000001", first.ts)
    assert where("https://example.com/archives/C0000000001/p1765300001000001") is None
    assert where("not an address") is None
    assert first.key == reply.key == thread_key("C0000000001", first.ts)
    # The top level of a direct message is one conversation.
    assert slack.says("D0000000001", "U1", "hi", direct=True).root == ""


def test_the_model_is_shown_the_newest_turn_whole_and_older_results_cut_short() -> None:
    long = "x" * 2000
    history = [
        Entry(kind="person", text="first question", who="U1", at="2026-12-09T18:00:00+00:00"),
        Entry(kind="call", calls=[{"id": "c1", "name": "read_request", "arguments": {"number": 1}}]),
        Entry(kind="result", call_id="c1", name="read_request", text=long),
        Entry(kind="cat", text="An answer."),
        Entry(kind="person", text="second question", who="U1", at="2026-12-09T18:05:00+00:00"),
        Entry(kind="call", calls=[{"id": "c2", "name": "read_request", "arguments": {"number": 2}},
                                  {"id": "c3", "name": "read_request", "arguments": {"number": 3}}]),
        Entry(kind="result", call_id="c2", name="read_request", text=long),
    ]
    made = shown(history, lambda user: "Ana Lopez", "America/Los_Angeles", 60000)
    assert made[0].text == "[Dec 09 10:00 PST] Ana Lopez: first question"
    assert len(made[2].text) < 500 and made[2].text.endswith("[cut short]")
    assert made[-1].text == long
    # A call that has no result yet is not shown: the service stopped before it returned.
    assert [call.id for call in made[-2].calls] == ["c2"]
    # Past the budget, the oldest turn is left out whole, and the newest is always shown.
    short = shown(history, lambda user: "Ana Lopez", "America/Los_Angeles", 100)
    assert short[0].text.endswith("second question") and len(short) == 3


def test_the_model_is_told_the_group_its_classes_and_the_groups_directive() -> None:
    from catcore.cat import Cat
    from catcore.model import Scripted

    cat = Cat(None, Memory(), Scripted(), Store(), account="example-cat[bot]", ledger="example-org/ledger",
              classes={"Researcher": "Reads public pages and reports findings with the passage behind each."},
              group="Example Lab", directive="Dates of birth and home addresses of participants.")
    assert "the research group Example Lab" in cat.system
    assert "• Researcher: Reads public pages and reports findings" in cat.system
    assert "What this group treats as hazardous\nDates of birth and home addresses of participants." in cat.system
    # The group changes its classes while cat runs.
    cat.knows({"Researcher": "", "Builder": "Builds and tests."})
    assert "• Builder: Builds and tests." in cat.system and "• Researcher\n" in cat.system
    # The three levels of recording an answer are part of what it is told.
    assert "Record as little as serves the group." in cat.system and "gap=true" in cat.system
    # With no directive, nothing is said of one.
    plain = Cat(None, Memory(), Scripted(), Store(), account="a", ledger="o/l", classes=("Researcher",))
    assert "hazardous" not in plain.system.split("What you never do")[0] and "{" not in plain.system

