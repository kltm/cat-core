"""cat and the host's keeper of the spending: a cycle that cannot start
anything costs no model call, and the group is told once when it changes."""
from __future__ import annotations

from pathlib import Path

from .test_cycle import autonomous
from .test_spending import written
from .test_with_cat import CHANNEL, World, calls, told


def steps(world: World) -> int:
    """How many times the model has been asked anything at all."""
    return len(world.model.stepped) + len(world.model.asked)


def test_a_cycle_is_left_alone_while_spending_is_stopped_and_the_group_is_told_once(tmp_path: Path) -> None:
    at = tmp_path / "spending.yaml"
    stopped_words = "The budget's keeper has stopped spending here, so I start nothing by myself for now."
    world, _, _ = autonomous(
        calls("decide", summary="Nothing to start: one result is back and read."),
        stopped_words, "Spending is allowed again, and I am back to working by myself.",
        calls("decide", summary="Nothing to start."),
    )
    world.cat.channel = CHANNEL
    world.cat.spending_path = str(at)
    written(at, now=world.ledger.now())

    # The first cycle runs: the keeper allows spending, and the first reading is not news.
    world.cycles()
    ran = steps(world)
    assert ran > 0
    posts = len(world.slack.posts)

    # Spending is stopped. The cycle itself asks the model nothing; cat is
    # told once, as facts, and what the group's channel hears is cat's own
    # words with nothing of code's around them.
    written(at, "stopped", now=world.ledger.now(), reason="The month's budget is spent.")
    # The clock moves on. A cycle that chose no line writes nothing to the
    # ledger, so nothing else moves this test's clock, and a wake at the very
    # moment of the last cycle is taken as that cycle having seen it.
    world.ledger.later(1)
    world.cat.wakes("stopped")
    while world.cat.works():
        pass
    assert steps(world) == ran + 1, "the cycle that can start nothing asks the model nothing; cat is told once"
    assert len(world.slack.posts) == posts + 1 and world.slack.posts[-1][2] == stopped_words
    facts = told(world)["what_this_installation_may_spend"]
    assert facts["the_keeper_of_the_budget_on_your_host_says"] == "stop"
    assert facts["the_keeper_said"] == "The month's budget is spent." and "goes on as always" in str(facts)
    # No amount of money reaches what cat is told.
    assert "$" not in str(facts)
    # The turn may read and may say nothing: it is offered nothing that writes.
    assert set(world.model.stepped[-1][2]) <= {"search_ledger", "read_request", "read_result", "read_whole",
                                               "recall", "stay_silent"}

    # It stays stopped: nothing more is said, and still no model call.
    world.cat.wakes("still stopped")
    while world.cat.works():
        pass
    assert (steps(world), len(world.slack.posts)) == (ran + 1, posts + 1)

    # It allows spending again: cat says that too, once.
    written(at, now=world.ledger.now())
    world.cat.wakes("allowed again")
    while world.cat.works():
        pass
    assert world.slack.posts[posts + 1][2] == "Spending is allowed again, and I am back to working by myself."
    assert told(world)["what_this_installation_may_spend"]["the_keeper_of_the_budget_on_your_host_says"] == (
        "spending is allowed again")


def test_an_installation_with_no_keeper_is_not_watched_and_says_nothing(tmp_path: Path) -> None:
    world, _, _ = autonomous(
        calls("decide", summary="Nothing to start."),
    )
    world.cat.channel = CHANNEL
    assert world.cat.spending_path is None
    posts = len(world.slack.posts)
    world.cycles()
    # The cycle ran, and nothing of the spending was said.
    assert steps(world) > 0
    assert not [one for one in world.slack.posts[posts:] if "spending" in one[2]]
