"""cat is one mind, in its threads and in the cycles where it works by
itself.

On 2026-12-22 a result came back. In the thread it belonged to cat told the
person what it said and asked whether to start a follow-up; seconds later a
cycle, which knew nothing of that, started one. kltm: "how is this not a bug
that we need to fix? cat should have unitary mind, no?" It was built in: the
thread's instructions said to end with a question, the cycle's said to act,
and neither was shown what the other had said or done.

One mind is one memory and one stance. What cat says in a thread is shown
to its next cycle; what a cycle did on a thread's work is put in front of
cat's next turn there; a turn in a thread is told whether cat is working by
itself, which settles whether it asks or says what it will do; and a cycle
begins only when no turn in a thread waits or is under way.
"""
from __future__ import annotations

import json

from catcore.cat import cat as cat_module
from catcore.cat import mode as mode_of
from catcore.cat import prompt
from catcore.cat.slack import thread_key
from catcore.cat.store import Store

from .test_cycle import FIRST, autonomous, shown
from .test_with_cat import ANA, CHANNEL, World, calls


def test_a_cycle_begins_only_when_no_turn_in_a_thread_waits_or_is_under_way() -> None:
    store = Store()
    store.put("cycle:an event:1", cat_module.CYCLE, False, {"why": "an event"})
    store.put("event:1", "request:7", False, {"number": 7})
    store.put("slack:C1:9", "slack:C1:9", True, {"message": {}})
    # The cycle is the oldest, and it is the last taken.
    message = store.take(cat_module.CYCLE)
    assert message is not None and message.people
    event = store.take(cat_module.CYCLE)
    assert event is not None and event.thread == "request:7"
    assert store.take(cat_module.CYCLE) is None, "two turns are under way: the cycle waits"
    store.done(message)
    assert store.take(cat_module.CYCLE) is None, "one still is"
    store.done(event)
    cycle = store.take(cat_module.CYCLE)
    assert cycle is not None and cycle.thread == cat_module.CYCLE
    # While a cycle is under way a person is still answered: nothing holds a thread.
    store.put("slack:C1:10", "slack:C1:10", True, {"message": {}})
    late = store.take(cat_module.CYCLE)
    assert late is not None and late.people


def test_cat_does_not_begin_a_cycle_while_a_turn_in_a_thread_is_under_way() -> None:
    def cycles(world: World) -> int:
        return sum(1 for line in world.log.lines if str(line.get("body")).startswith("cycle"))

    world = World()
    world.works_by_itself()                                  # a cycle is in the queue
    world.cat.store.put("event:held", "request:7", False, {"number": 7})
    under_way = world.cat.store.take(cat_module.CYCLE)       # another worker has an event's turn in hand
    assert under_way is not None and under_way.thread == "request:7"
    assert world.cat.works() is False and cycles(world) == 0, "the cycle waits for it"
    world.cat.store.done(under_way)
    assert world.cat.works() is True and cycles(world) == 1


def test_a_cycle_is_shown_what_cat_said_in_a_thread_and_the_thread_what_the_cycle_did() -> None:
    world, first, thread = autonomous(
        calls("read_result", number=FIRST),
        calls("file_request", title="Which of those pathways are in muscle?", ask="Which are in muscle cells?",
              task="Of the pathways found, say which are reported in muscle cells.", runner_class="Researcher",
              builds_on=[FIRST]),
        calls("go_ahead", number=2),
        calls("decide", summary="Followed up the result on line 1 with one Researcher, as I said I would.",
              leads=[{"line": FIRST, "chosen": True, "why": "Its result names pathways nothing has looked at in muscle."}]),
    )
    world.cycles()

    # The cycle was shown what cat had told the thread, as its own word.
    said = shown(world)["what_you_said_in_threads"]
    told = [one for one in said["since_your_last_cycle"] if one.get("you_said") == "The result is back."]
    assert len(told) == 1 and told[0]["about_requests"] == [first]
    assert told[0]["after"] == "something that happened on the ledger" and "thread" not in told[0]
    filed = next(one for one in said["since_your_last_cycle"] if one.get("you_wrote"))
    assert filed["after"] == "a person's message"
    assert {"request": first, "operation": "submit_request"} in filed["you_wrote"]
    assert "You are one mind" in said["note"]

    # What the cycle did on that thread's work waits for cat's next turn there.
    key = cat_module.OWN + thread_key(CHANNEL, thread)
    (kept,) = json.loads(world.cat.store.fact(key) or "[]")
    assert kept["on_the_line_that_starts_at"] == first and kept["cycle"] == 1
    assert {"request": 2, "operation": "submit_request"} in kept["what_you_wrote"]
    assert kept["why_you_took_it_up"].startswith("Its result names pathways")

    asked = len(world.model.stepped)
    world.ledger.later(60)
    world.model.steps += ["I followed it up by myself: request #2 is running.",
                          calls("decide", summary="Nothing more to start.")]
    world.says(ANA, "where does this stand?", thread=thread)
    system, given, _ = world.model.stepped[asked]
    own = [one.text for one in given if "What you did by yourself" in one.text]
    assert len(own) == 1 and "Followed up the result on line 1" in own[0] and '"request": 2' in own[0]
    texts = [one.text for one in given]
    assert texts.index(own[0]) == len(texts) - 2 and texts[-1].endswith("where does this stand?"), \
        "it is part of what this turn answers, just before the person's words"
    assert "Right now\n- You are working by yourself" in system
    # What cat has lately said and done elsewhere follows it, last, so that the rest is the same text every turn.
    assert system.index("Right now\n") < system.index("What you have lately said, done, and read elsewhere")
    assert json.loads(world.cat.store.fact(key) or "[]") == [], "and it is put there once"

    # A turn in a thread wakes a cycle of cat's own, which is shown what cat then said, and nothing older.
    assert not world.model.steps and shown(world)["this_cycle_woke_on"]["what"] == "a turn in a thread"
    again = shown(world)["what_you_said_in_threads"]["since_your_last_cycle"]
    assert [one.get("you_said") for one in again] == ["I followed it up by myself: request #2 is running."]


def test_a_turn_in_a_thread_is_told_whether_cat_works_by_itself() -> None:
    world = World("Hello.", "Hello again.", "And again.")
    world.says(ANA, f"<@{world.slack.own_id()}> hello")
    assert "Right now\n- You are not working by yourself (event-driven)" in world.model.stepped[-1][0]
    assert world.model.stepped[-1][0].startswith(world.cat.system), "the rest of the instructions are unchanged"

    state = mode_of.read(world.cat.store)
    at = world.ledger.now()
    mode_of.keep(world.cat.store, mode_of.State(mode="awaiting-clearance", since=at, began=at, hold="holds"))
    world.says(ANA, f"<@{world.slack.own_id()}> hello")
    assert "Right now\n- You are holding" in world.model.stepped[-1][0]

    # A cycle that is under way as the turn begins is said, since the turn cannot know what it will decide.
    mode_of.keep(world.cat.store, state)
    with world.cat._lock(cat_module.CYCLE):
        world.says(ANA, f"<@{world.slack.own_id()}> hello")
    assert "A cycle of your own work is under way as you answer this." in world.model.stepped[-1][0]
    assert "under way" not in prompt.right_now("autonomous")


def test_what_cat_says_in_a_direct_message_is_not_carried_to_its_cycles() -> None:
    world = World("Between us, then.", "In the channel.")
    world.says(ANA, "a private word", direct=True)
    assert json.loads(world.cat.store.fact(cat_module.SAID) or "[]") == []
    world.says(ANA, f"<@{world.slack.own_id()}> a public word")
    (kept,) = json.loads(world.cat.store.fact(cat_module.SAID) or "[]")
    assert kept["you_said"] == "In the channel." and kept["after"] == "a person's message"


def test_the_instructions_say_one_thing_in_both_places() -> None:
    """The thread's instructions told cat to end with a question when a
    result returned, and the cycle's told it to act. One of them now
    depends on the mode, and each names what the other is shown."""
    world = World()
    assert "end with a question: whether they accept it" in world.cat.system
    assert "How you end depends on whether you are working by yourself" in world.cat.system
    assert "Your cycles act on your word." in world.cat.system
    cycle = prompt.cycle("Example Lab", {}, "", {}, "")
    assert "`what_you_said_in_threads`" in cycle and "It is your own word" in cycle
