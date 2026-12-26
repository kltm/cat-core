"""One turn: the model reads the thread, calls tools, and ends with what to
post, or with nothing.

The loop is LangChain's agent, which is the one DeepAgents is built on and
the one the runners' agents run in: the model is asked, the tools it calls
are called, and it is asked again. What is this system's own is around it.
The thread is cat's and is kept by cat, so each turn gives the agent the
thread as kept and writes back each call and each result as it happens; the
limits, the asides, and the line that says a turn stopped are here.

A turn is a function of the thread as kept and of what it is given to work
with. It has a limit of steps and a limit of time, which cat never extends
itself; a turn stopped at a limit ends with what the model has so far and
then a fixed line, written here, that says it stopped. A person's reply is
the next turn. The steps of turns stopped one after another add up against a
ceiling for one question.
"""
from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from catcore.model import Call, Model, ModelError, Said
from catcore.model.chat import Chat, message, text_of
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool

from . import tools
from .prompt import LAST_STEP
from .store import Entry, Thread

#: How much of an earlier turn's tool result is shown again.
OLD_RESULT = 400


@dataclass(frozen=True)
class Limits:
    steps: int = 20
    seconds: float = 300
    #: Steps for one question, across turns that each stopped at a limit.
    question_steps: int = 60
    #: How much of a thread, in characters, the model is shown.
    context: int = 60000


#: How many of a turn's own asides are said in the thread. A turn says what
#: it is about to do before it does it, so that a person is not left with
#: silence (kltm, 2026-12-20: "if I write something to Cat and it's minutes
#: before there is a response, that is a problem"). A few are progress; one
#: per step would be the noise he asked not to have.
MOST_ASIDES = 3


@dataclass
class Outcome:
    #: What to post. Empty when cat says nothing.
    text: str = ""
    #: Why, when cat says nothing.
    silent: str | None = None
    steps: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    #: How much of `tokens_in` the service had kept from an earlier call.
    tokens_cached: int = 0
    #: `steps`, `seconds`, `question`, or `model:<cause>`, when the turn did not end by itself.
    stopped: str | None = None
    #: What the model service said when it stopped the turn, for the log and nothing else.
    model_said: dict[str, Any] = field(default_factory=dict)
    #: How long the turn took, in seconds. Kept because "fast and tactile"
    #: cannot be held to without a number: the turn record carried steps and
    #: tokens and never this (kltm, 2026-12-20).
    seconds: float = 0.0
    #: How many asides were said in the thread while the turn worked.
    asides: int = 0
    #: What the agent's middleware keeps of its own between turns, as the
    #: turn left it: the tasks cat's kittens are out on. The thread is cat's
    #: and not the framework's, so cat carries this from turn to turn.
    carried: dict[str, Any] = field(default_factory=dict)


def model_down(cause: str) -> str:
    return (f"_I could not finish this: the model I work with did not answer ({cause}). "
            "Nothing was lost; send the message again in a little while._")


def limit_line(stopped: str, limits: Limits, used: int) -> str:
    """The fixed sentence that ends a turn stopped at a limit."""
    if stopped == "question":
        return (f"_I have used {used} steps on this question, which is my limit for one question, so I am "
                "stopping here. A narrower question, or a link to the page that has the answer, would get "
                "further._")
    if stopped == "seconds":
        minutes = max(1, round(limits.seconds / 60))
        return (f"_I stopped because this message had taken more than {minutes} "
                f"minute{'s' if minutes != 1 else ''}. Reply \"keep going\" and I will continue from what "
                "I have found so far._")
    return (f"_I stopped at my limit of {limits.steps} steps for one message. Reply \"keep going\" and I "
            "will continue from what I have found so far._")


def shown(history: list[Entry], names: Callable[[str], str], zone: str, budget: int) -> list[Said]:
    """A thread's conversation as the model is given it. The newest turn is
    whole; older tool results are cut short, and when the thread is still
    longer than the budget its oldest turns are left out, a whole turn at a
    time. A call with no result (the service stopped between the two) is
    left out, since a model is not given a call without its result.

    A turn begins with everything that came in since the model last spoke:
    a lookup's answer and the event that woke cat for it, or what people
    said to each other above a call, are what one turn answers."""
    newest = max((i for i, one in enumerate(history) if one.kind in ("person", "event", "kitten", "own")),
                 default=0)
    results = {one.call_id for one in history if one.kind == "result"}
    turns: list[list[Said]] = []
    for i, one in enumerate(history):
        if one.kind == "person":
            made = Said(role="person", text=f"[{_time(one.at, zone)}] {names(one.who)}: {one.text}")
        elif one.kind == "event":
            made = Said(role="person",
                        text=f"[{_time(one.at, zone)}] An event from the blackboard, as data:\n{one.text}")
        elif one.kind == "kitten":
            made = Said(role="person",
                        text=f"[{_time(one.at, zone)}] A lookup you started has come back, as data:\n{one.text}")
        elif one.kind == "own":
            made = Said(role="person",
                        text=f"[{_time(one.at, zone)}] What you did by yourself, in your own cycles, on the work "
                             f"of this thread since you last took a turn here, as data:\n{one.text}")
        elif one.kind in ("cat", "posted"):
            made = Said(role="model", text=one.text)
        elif one.kind == "call":
            calls = tuple(Call(id=c["id"], name=c["name"], arguments=c["arguments"])
                          for c in one.calls if c["id"] in results)
            if not calls:
                continue
            made = Said(role="model", text=one.text, calls=calls)
        elif one.kind == "result":
            old = i < newest and len(one.text) > OLD_RESULT
            made = Said(role="tool", call_id=one.call_id,
                        text=one.text[:OLD_RESULT] + " [cut short]" if old else one.text)
        else:
            continue
        if not turns or (made.role == "person" and any(had.role != "person" for had in turns[-1])):
            turns.append([])
        turns[-1].append(made)
    return _within(turns, budget, lambda one: len(one.text), lambda one: one.role == "person")


def _within(turns: list[list[Any]], budget: int, size: Callable[[Any], int],
            came_in: Callable[[Any], bool]) -> list[Any]:
    """The turns a model is shown within a budget. The oldest are left out,
    a whole turn at a time, and the newest is kept whatever its size. Of
    what the newest turn answers, the oldest is left out only when what it
    answers is more than the budget by itself: the turn's own calls and
    results never put part of its question out of sight."""
    while len(turns) > 1 and sum(size(one) for turn in turns for one in turn) > budget:
        turns.pop(0)
    if turns:
        first = turns[0]
        asked = next((i for i, one in enumerate(first) if not came_in(one)), len(first))
        while asked > 1 and sum(size(one) for one in first[:asked]) > budget:
            first.pop(0)
            asked -= 1
    return [one for turn in turns for one in turn]


def _time(at: str, zone: str) -> str:
    try:
        return datetime.fromisoformat(at).astimezone(ZoneInfo(zone)).strftime("%b %d %H:%M %Z")
    except ValueError:
        return "time not known"


class _Shown(AgentMiddleware):
    """What the model is shown at each step, which is this system's to say.

    The thread stays within its budget as a turn grows: the oldest turns are
    left out, a whole turn at a time, by the rule `shown` holds a thread to
    when the turn begins. And the tools it is offered are the ones this turn
    may call. Every tool cat has is known to the agent, so that a call for
    one that is not offered is refused by the tool's own rules, in the words
    the model was told to expect, and not by the framework's."""

    def __init__(self, budget: int, offered: frozenset[str]) -> None:
        super().__init__()
        self.budget, self.offered = budget, offered

    def wrap_model_call(self, request: Any, handler: Callable[[Any], Any]) -> Any:
        return handler(request.override(
            messages=_windowed(list(request.messages), self.budget),
            tools=[one for one in request.tools if getattr(one, "name", None) in self.offered]))


def _windowed(messages: list[Any], budget: int) -> list[Any]:
    turns: list[list[Any]] = []
    for one in messages:
        if not turns or (isinstance(one, HumanMessage)
                         and any(not isinstance(had, HumanMessage) for had in turns[-1])):
            turns.append([])
        turns[-1].append(one)
    return _within(turns, budget, lambda one: len(text_of(one.content)), lambda one: isinstance(one, HumanMessage))


def run(thread: Thread, system: str, model: Model, ctx: tools.Context, limits: Limits, *,
        names: Callable[[str], str], zone: str = "America/Los_Angeles",
        clock: Callable[[], float] = time.monotonic, keep: Callable[[], None] = lambda: None,
        say: Callable[[str], None] = lambda _text: None, more: Sequence[Any] = (),
        carried: Mapping[str, Any] | None = None) -> Outcome:
    """Run one turn on a thread whose newest entry is what the turn answers.
    `keep` is called after each tool is called, so that a turn the service
    stopped in the middle of goes on from what it had done.

    `say` posts what the model wrote beside a round of tool calls, before
    those calls are made. Such text was kept in the thread's history, where
    only the model read it, and the person waited in silence for however
    long the work took. Left out, the turn says nothing until it ends,
    which is what a cycle and a report want.

    `more` is middleware of the framework's for this turn's agent, with the
    tools it brings, and `carried` what it kept at the end of the turn
    before (`Outcome.carried`)."""
    out = Outcome(carried={name: dict(kept) if isinstance(kept, dict) else kept
                           for name, kept in (carried or {}).items()})
    allowed = max(0, min(limits.steps, limits.question_steps - thread.question_steps))
    started = clock()

    def over() -> str | None:
        """Which limit the turn is at, before the model is asked again."""
        if out.steps >= allowed:
            return "question" if thread.question_steps + out.steps >= limits.question_steps else "steps"
        if clock() - started > limits.seconds:
            return "seconds"
        return None

    def spent(tokens_in: int, tokens_out: int, cached: int) -> None:
        out.tokens_in += tokens_in
        out.tokens_out += tokens_out
        out.tokens_cached += cached

    try:
        out.stopped = over()
        if out.stopped is None:
            _works(thread, system, model, ctx, limits, out, over=over, spent=spent, names=names, zone=zone,
                   keep=keep, say=say, more=more)
        if out.stopped:
            last = model.step(system, [*shown(thread.history, names, zone, limits.context),
                                       Said(role="person", text=LAST_STEP)], [])
            spent(last.tokens_in, last.tokens_out, getattr(last, "tokens_cached", 0))
            thread.question_steps += out.steps
            used = thread.question_steps
            if out.stopped == "question":
                thread.question_steps = 0
            out.text = (last.text.strip() + "\n\n" + limit_line(out.stopped, limits, used)).strip()
        return out
    except ModelError as err:
        out.stopped = f"model:{err.cause}"
        out.model_said = dict(err.detail)
        out.text = model_down(err.cause)
        return out
    finally:
        out.seconds = round(clock() - started, 1)


def _works(thread: Thread, system: str, model: Model, ctx: tools.Context, limits: Limits, out: Outcome, *,
           over: Callable[[], str | None], spent: Callable[[int, int, int], None],
           names: Callable[[str], str], zone: str, keep: Callable[[], None], say: Callable[[str], None],
           more: Sequence[Any] = ()) -> None:
    """The agent's loop, until the model answers, a tool ends the turn, or a
    limit is reached (`out.stopped`). Each call the model asks for is written
    to the thread before it is made, and each result as it comes back."""
    #: The calls of the round under way that have not been made yet, in the
    #: order the model asked for them. The framework calls one tool at a time
    #: here (`max_concurrency`), in that order.
    pending: deque[Call] = deque()
    at = {"round": ""}

    def result(call: Call, text: str) -> None:
        thread.history.append(Entry(kind="result", call_id=call.id, name=call.name, at=at["round"], text=text))
        keep()

    def calls(name: str) -> Callable[..., str]:
        def call(**given: Any) -> str:
            # The arguments are the model's own, as it wrote them: a tool
            # says what it lacks, and nothing between checks them for it.
            # One at a time and in order, so the first call of this name
            # still to be made is this one.
            made = next((one for one in pending if one.name == name), None)
            if made is not None:
                pending.remove(made)
            text = tools.call(ctx, name, made.arguments if made is not None else given)
            if made is not None:
                result(made, text)
            return text
        return call

    agent = create_agent(
        Chat(model=model),
        [StructuredTool.from_function(func=calls(tool.name), name=tool.name, description=tool.description,
                                      args_schema=tool.parameters, infer_schema=False)
         for tool, _ in tools.TOOLS.values()],
        system_prompt=system,
        middleware=[_Shown(limits.context, frozenset(
            [*(tool.name for tool in tools.offered(ctx)),
             *(str(tool.name) for one in more for tool in getattr(one, "tools", None) or [])])), *more])
    given = [message(one) for one in shown(thread.history, names, zone, limits.context)]
    stream = agent.stream({"messages": given, **out.carried},
                          {"recursion_limit": 4 * max(1, limits.steps) + 20, "max_concurrency": 1},
                          stream_mode="updates")
    try:
        for update in stream:
            answered = False
            parts = [part for given_by in update.values()
                     for part in (given_by if isinstance(given_by, list | tuple) else [given_by])
                     if isinstance(part, dict)]
            for part in parts:
                # What middleware keeps of its own: carried to the next turn.
                for name, kept in part.items():
                    if name != "messages" and isinstance(kept, dict):
                        out.carried[name] = {**(out.carried.get(name) or {}), **kept}
            for made in (one for part in parts for one in part.get("messages") or []):
                if isinstance(made, AIMessage):
                    out.steps += 1
                    usage = made.usage_metadata or {}
                    spent(int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0),
                          int((usage.get("input_token_details") or {}).get("cache_read") or 0))
                    text = text_of(made.content)
                    if not made.tool_calls:
                        thread.question_steps = 0
                        out.text = text.strip()
                        if not out.text:
                            out.silent = "the model said nothing"
                        return
                    at["round"] = ctx.now().isoformat()
                    asked = [Call(id=str(call.get("id") or ""), name=call["name"], arguments=dict(call.get("args") or {}))
                             for call in made.tool_calls]
                    thread.history.append(Entry(kind="call", text=text, at=at["round"], calls=[
                        {"id": call.id, "name": call.name, "arguments": call.arguments} for call in asked]))
                    pending.extend(asked)
                    aside = text.strip()
                    if aside and out.asides < MOST_ASIDES:
                        out.asides += 1
                        try:
                            say(aside)
                        except Exception:  # noqa: BLE001 -- the work matters; the aside does not
                            out.asides -= 1
                elif isinstance(made, ToolMessage):
                    answered = True
                    # A call the framework answered itself, such as one for
                    # a tool that is not offered: its answer is the result.
                    left = next((call for call in pending if call.id == made.tool_call_id), None)
                    if left is not None:
                        pending.remove(left)
                        result(left, text_of(made.content))
            if answered:
                if ctx.silent is not None:
                    thread.question_steps = 0
                    out.silent = ctx.silent
                    return
                out.stopped = over()
                if out.stopped:
                    return
    finally:
        stream.close()
