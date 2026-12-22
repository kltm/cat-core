"""cat's turn runs in LangChain's agent, the loop DeepAgents is built on and
the one the runners' agents run in.

What a turn is did not change with the loop under it, and the tests of a
conversation, a cycle, and a report say so. These are of what the move could
have changed without any of those noticing: the order a round's tools are
called in, a call for a tool the agent does not know, what is shown as a
turn grows, and whose words a refusal is in.
"""
from __future__ import annotations

import json

from catcore.cat import turn
from catcore.model import Call, Step
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from .test_with_cat import ANA, World


def test_a_rounds_tools_are_called_one_at_a_time_in_the_order_the_model_asked() -> None:
    """The framework would call a round's tools at once, each in a thread of
    its own. cat's tools write to a ledger and to cat's own state, and what
    the second finds may depend on the first, so a round is called in order
    and one at a time, and each result is kept as it comes back."""
    wanted = Step(calls=(Call(id="c1", name="search_ledger", arguments={"query": "pathways"}),
                         Call(id="c2", name="read_mode", arguments={}),
                         Call(id="c3", name="search_ledger", arguments={"query": "channels"})))
    world = World(wanted, "Nothing on the ledger yet.")
    message = world.says(ANA, f"<@{world.slack.own_id()}> what do we have on pathways?")
    assert world.slack.posts[-1][2] == "Nothing on the ledger yet."
    thread = world.cat.store.thread(message.key)
    kinds = [(one.kind, one.call_id or [call["id"] for call in one.calls]) for one in thread.history
             if one.kind in ("call", "result")]
    assert kinds == [("call", ["c1", "c2", "c3"]), ("result", "c1"), ("result", "c2"), ("result", "c3")]
    # The model's second step was given each result against its own call.
    _, said, _ = world.model.stepped[1]
    assert [(one.role, one.call_id) for one in said[-3:]] == [("tool", "c1"), ("tool", "c2"), ("tool", "c3")]
    assert json.loads(said[-2].text)["mode"] == "event-driven"


def test_a_call_for_a_tool_the_agent_does_not_know_is_answered_and_the_turn_goes_on() -> None:
    world = World(Step(calls=(Call(id="c1", name="no_such_tool", arguments={"x": 1}),)), "I could not do that.")
    message = world.says(ANA, f"<@{world.slack.own_id()}> do the impossible.")
    assert world.slack.posts[-1][2] == "I could not do that."
    thread = world.cat.store.thread(message.key)
    result = next(one for one in thread.history if one.kind == "result")
    assert (result.call_id, result.name) == ("c1", "no_such_tool") and "not a valid tool" in result.text
    # And the model was told so, against its call.
    assert world.model.stepped[1][1][-1].call_id == "c1"


def test_what_the_model_is_shown_stays_within_the_threads_budget_as_a_turn_grows() -> None:
    """The oldest turns are left out, a whole turn at a time, and never the
    newest: the rule `shown` holds a thread to when a turn begins, held to at
    each step of it."""
    old = [HumanMessage("An old question."), AIMessage("An old answer, " + "long " * 50)]
    new = [HumanMessage("A new question."),
           AIMessage("", tool_calls=[{"name": "read_request", "args": {"number": 4}, "id": "c1", "type": "tool_call"}]),
           ToolMessage("x" * 400, tool_call_id="c1")]
    assert turn._windowed(old + new, 10_000) == old + new
    assert turn._windowed(old + new, 450) == new
    # The newest turn is whole, however long it is.
    assert turn._windowed(old + new, 10) == new
