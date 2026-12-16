"""One word of a person's is one confirmation.

Before this, filing a request always told cat to show the Brief and ask
whether to go ahead, even when the person had just said to go ahead on work
cat had already described. kltm, 2026-12-11, of the first autonomous run on
C-BRAIN: "I'm noting that it does a double-confirm, which I think is
unecessary given the context (and adds friction and unecessary human
attention)."
"""
from __future__ import annotations

import pytest
from catcore.cat import tools

from .test_with_cat import ANA, World, calling, calls


def test_a_person_who_has_already_said_go_ahead_is_not_asked_again() -> None:
    world = World(
        calls("search_ledger", query="crotamine pathways"),
        # The person has been shown the work and said to go ahead, so one
        # call files it and starts it.
        calling("file_request", {
            "title": "Which pathways does crotamine act on?",
            "ask": "Which cellular pathways is crotamine known to act on?",
            "task": "List the pathways crotamine is reported to act on, each with its passage.",
            "runner_class": "Researcher", "go_ahead": True}),
        "Filed #1 and started it.",
    )
    first = world.says(ANA, f"<@{world.slack.own_id()}> look at the crotamine pathways question; go ahead and run it")
    seen = world.client.read(1)
    assert seen.state in ("launching", "running")
    # The go-ahead is the person's, named as theirs, with their own message:
    # one word of theirs both filed it and started it, and the ledger says whose.
    launched = next(reply for _, reply in seen.replies
                    if reply.enacted and reply.event.event_kind == "launch-recorded"
                    and reply.event.asked_by.person)
    assert launched.event.asked_by.person == "Ana Lopez"
    assert str(launched.event.asked_by.message).endswith(f"/p{first.ts.replace('.', '')}")
    assert launched.operation == "approve_launch"
    # cat said one thing, and did not ask a second time.
    said = [text for _, _, text in world.slack.posts]
    assert len(said) == 1 and "?" not in said[0]


def test_filing_without_their_word_still_asks_once() -> None:
    world = World(
        calls("file_request", title="Which pathways does crotamine act on?",
              ask="Which cellular pathways is crotamine known to act on?",
              task="List the pathways crotamine is reported to act on, each with its passage.",
              runner_class="Researcher"),
        "I filed #1 with a Brief for a Researcher. Shall I start it?",
    )
    world.says(ANA, f"<@{world.slack.own_id()}> which pathways does crotamine act on?")
    # Nothing runs: cat was told to show the Brief and ask, as before.
    assert world.client.read(1).state == "briefed"
    assert world.slack.posts[-1][2].endswith("?")


def test_the_instruction_says_to_ask_once_and_names_the_flag() -> None:
    told = tools.TOOLS["file_request"][0]
    assert "go_ahead" in told.parameters["properties"]
    assert "already told you to go ahead" in told.parameters["properties"]["go_ahead"]["description"]
    from catcore.cat import prompt

    system = prompt.system("Example Lab", {"Researcher": ""})
    assert "Asking twice for one piece of work is a fault." in system
    # Being asked to take work on is itself the go-ahead, and it reaches the
    # parts too. Told three times to do one thing on 2026-12-16 -- file it,
    # brief it, start it -- because the instruction asked at every stage and
    # the rule that would have stopped that covered only work cat had already
    # described, so it never fired on the first ask.
    assert "Being asked to take work on is the go-ahead for it." in system
    assert "that is the go-ahead for the parts too" in system
    # And the two guardrails it must not have swallowed. The second is in the
    # cycle's instructions, not the system text: in a cycle there is no
    # person's word to carry, so cat must not start a person's own request.
    assert "never give a go-ahead in a turn no person started" in system.replace("\n", " ")
    assert "never give your own go-ahead" in prompt.CYCLE.replace("\n", " ")


def test_in_a_cycle_the_go_ahead_is_cats_own_and_the_flag_is_refused() -> None:
    # In a cycle there is no person's word to carry: cat gives its own
    # go-ahead, which the blackboard holds to the grant.
    world = World()
    ctx = tools.Context(client=world.client, slack=world.slack, thread=None,  # type: ignore[arg-type]
                        account="cat", ledger="example-org/ledger", classes=("Researcher",),
                        answered=world.answered, now=world.ledger.now, alone=True)
    with pytest.raises(tools.Refused, match="go-ahead-is-your-own"):
        tools.file_request(ctx, title="t", ask="a", task="do it", runner_class="Researcher", go_ahead=True)
