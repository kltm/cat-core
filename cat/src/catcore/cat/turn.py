"""One turn: the model reads the thread, calls tools, and ends with what to
post, or with nothing.

A turn is a function of the thread as kept and of what it is given to work
with. It has a limit of steps and a limit of time, which cat never extends
itself; a turn stopped at a limit ends with what the model has so far and
then a fixed line, written here, that says it stopped. A person's reply is
the next turn. The steps of turns stopped one after another add up against a
ceiling for one question.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from catcore.model import Call, Model, ModelError, Said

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
    #: How long the turn took, in seconds. Kept because "fast and tactile"
    #: cannot be held to without a number: the turn record carried steps and
    #: tokens and never this (kltm, 2026-12-20).
    seconds: float = 0.0
    #: How many asides were said in the thread while the turn worked.
    asides: int = 0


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
    left out, since a model is not given a call without its result."""
    newest = max((i for i, one in enumerate(history) if one.kind in ("person", "event")), default=0)
    results = {one.call_id for one in history if one.kind == "result"}
    turns: list[list[Said]] = []
    for i, one in enumerate(history):
        if one.kind == "person":
            made = Said(role="person", text=f"[{_time(one.at, zone)}] {names(one.who)}: {one.text}")
        elif one.kind == "event":
            made = Said(role="person",
                        text=f"[{_time(one.at, zone)}] An event from the blackboard, as data:\n{one.text}")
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
        if one.kind in ("person", "event") or not turns:
            turns.append([])
        turns[-1].append(made)
    while len(turns) > 1 and sum(len(one.text) for turn in turns for one in turn) > budget:
        turns.pop(0)
    return [one for turn in turns for one in turn]


def _time(at: str, zone: str) -> str:
    try:
        return datetime.fromisoformat(at).astimezone(ZoneInfo(zone)).strftime("%b %d %H:%M %Z")
    except ValueError:
        return "time not known"


def run(thread: Thread, system: str, model: Model, ctx: tools.Context, limits: Limits, *,
        names: Callable[[str], str], zone: str = "America/Los_Angeles",
        clock: Callable[[], float] = time.monotonic, keep: Callable[[], None] = lambda: None,
        say: Callable[[str], None] = lambda _text: None) -> Outcome:
    """Run one turn on a thread whose newest entry is what the turn answers.
    `keep` is called after each round of tools, so that a turn the service
    stopped in the middle of goes on from what it had done.

    `say` posts what the model wrote beside a round of tool calls, before
    those calls are made. Such text was kept in the thread's history, where
    only the model read it, and the person waited in silence for however
    long the work took. Left out, the turn says nothing until it ends,
    which is what a cycle and a report want."""
    out = Outcome()
    allowed = max(0, min(limits.steps, limits.question_steps - thread.question_steps))
    started = clock()

    def step(offered: list, extra: list[Said]):
        made = model.step(system, shown(thread.history, names, zone, limits.context) + extra, offered)
        out.tokens_in += made.tokens_in
        out.tokens_out += made.tokens_out
        out.tokens_cached += getattr(made, "tokens_cached", 0)
        return made

    try:
        while True:
            if out.steps >= allowed:
                out.stopped = "question" if thread.question_steps + out.steps >= limits.question_steps else "steps"
            elif clock() - started > limits.seconds:
                out.stopped = "seconds"
            if out.stopped:
                last = step([], [Said(role="person", text=LAST_STEP)])
                thread.question_steps += out.steps
                used = thread.question_steps
                if out.stopped == "question":
                    thread.question_steps = 0
                out.text = (last.text.strip() + "\n\n" + limit_line(out.stopped, limits, used)).strip()
                return out
            out.steps += 1
            made = step(tools.offered(ctx), [])
            if not made.calls:
                thread.question_steps = 0
                out.text = made.text.strip()
                if not out.text:
                    out.silent = "the model said nothing"
                return out
            now = ctx.now().isoformat()
            thread.history.append(Entry(kind="call", text=made.text, at=now, calls=[
                {"id": call.id, "name": call.name, "arguments": call.arguments} for call in made.calls]))
            aside = made.text.strip()
            if aside and out.asides < MOST_ASIDES:
                out.asides += 1
                try:
                    say(aside)
                except Exception:  # noqa: BLE001 -- the work matters; the aside does not
                    out.asides -= 1
            for call in made.calls:
                thread.history.append(Entry(kind="result", call_id=call.id, name=call.name, at=now,
                                            text=tools.call(ctx, call.name, call.arguments)))
                keep()
            if ctx.silent is not None:
                thread.question_steps = 0
                out.silent = ctx.silent
                return out
    except ModelError as err:
        out.stopped = f"model:{err.cause}"
        out.text = model_down(err.cause)
        return out
    finally:
        out.seconds = round(clock() - started, 1)
