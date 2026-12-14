"""cat and the host's keeper of the spending: a cycle that cannot start
anything costs no model call, and the group is told once when it changes."""
from __future__ import annotations

from pathlib import Path

from .test_cycle import autonomous
from .test_spending import written
from .test_with_cat import CHANNEL, World, calls


def steps(world: World) -> int:
    """How many times the model has been asked anything at all."""
    return len(world.model.stepped) + len(world.model.asked)


def test_a_cycle_is_left_alone_while_spending_is_stopped_and_the_group_is_told_once(tmp_path: Path) -> None:
    at = tmp_path / "spending.yaml"
    world, _, mode, _ = autonomous(
        calls("decide", summary="Nothing to start: one result is back and read."),
    )
    world.cat.channel = CHANNEL
    world.cat.spending_path = str(at)
    written(at, now=world.ledger.now())

    # The first cycle runs: the keeper allows spending, and the first reading is not news.
    world.events(mode)
    ran = steps(world)
    assert ran > 0
    posts = len(world.slack.posts)

    # Spending is stopped. The cycle asks the model nothing at all, and cat
    # says so in the group's channel, once.
    written(at, "stopped", now=world.ledger.now(), reason="The month's budget is spent.")
    # The clock moves on. A cycle that chose no line writes nothing to the
    # ledger, so nothing else moves this test's clock, and a wake at the very
    # moment of the last cycle is taken as that cycle having seen it.
    world.ledger.later(1)
    world.cat.wakes("stopped")
    while world.cat.works():
        pass
    assert steps(world) == ran, "a cycle that can start nothing should cost no model call"
    assert len(world.slack.posts) == posts + 1
    said = world.slack.posts[-1][2]
    assert "starting nothing by myself" in said and "The month's budget is spent." in said
    assert "goes on as always" in said
    # No amount of money, and no number, reaches cat's words.
    assert "$" not in said

    # It stays stopped: nothing more is said, and still no model call.
    world.cat.wakes("still stopped")
    while world.cat.works():
        pass
    assert (steps(world), len(world.slack.posts)) == (ran, posts + 1)

    # It allows spending again: cat says that too, once.
    written(at, now=world.ledger.now())
    world.cat.wakes("allowed again")
    while world.cat.works():
        pass
    assert len(world.slack.posts) == posts + 2
    assert "allows spending again" in world.slack.posts[-1][2]


def test_an_installation_with_no_keeper_is_not_watched_and_says_nothing(tmp_path: Path) -> None:
    world, _, mode, _ = autonomous(
        calls("decide", summary="Nothing to start."),
    )
    world.cat.channel = CHANNEL
    assert world.cat.spending_path is None
    posts = len(world.slack.posts)
    world.events(mode)
    # The cycle ran, and nothing of the spending was said.
    assert steps(world) > 0
    assert not [one for one in world.slack.posts[posts:] if "spending" in one[2]]
