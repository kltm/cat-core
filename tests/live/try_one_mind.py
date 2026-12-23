"""A result returns to a thread while cat works by itself, or while it does
not, with an installation's real model, on a ledger held in memory.

    python tests/live/try_one_mind.py SETTINGS MODEL_KEY_FILE [autonomous|event-driven] [SOUL_FILE]

Nothing outside this process is touched but the model: the ledger, the
blackboard, and Slack are the tests' own, in memory. A person asks cat in a
channel thread to take a question on; the run is given the tests' stock
result; the thread hears of it; the cycle that the result wakes runs; and
then the person asks in the thread where things stand.

cat is one mind in its threads and in its cycles. Read three things, and
that they agree:

1. What cat told the thread when the result returned. Working by itself,
   it says what it will look at next and does not ask leave for it; not
   working by itself, it ends with a question.
2. What the cycle was shown of that (`what_you_said_in_threads`), and what
   it then did. It does what cat said it would, and leaves to the person
   what cat asked them.
3. What the thread's next turn was given of the cycle's work, and what cat
   then said. It speaks from what it did.

Read it before a release that changes a thread's or a cycle's instructions
on what comes next, or what either is shown of the other. The key is read
from its file and printed nowhere.

With a SOUL_FILE the group's SOUL is that file, which is how a stance is
tried before a group is asked to take it: run it with the SOUL the group
has and with the one proposed, and read the two side by side. How cat
speaks is the group's to say, and only this shows what their words get.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rules"))

from catcore.blackboard import documents
from catcore.cat import cat as cat_module
from catcore.cat import mode as mode_of
from catcore.contracts import parse
from catcore.model import make
from tests.board import ORG
from tests.drive import grant, push_result, push_status
from tests.test_with_cat import ANA, World
from tests.try_documents import INTENT, LAB


def show(label: str, data: object, limit: int = 2400) -> None:
    text = data if isinstance(data, str) else json.dumps(data, indent=1, default=str)
    print(f"\n--- {label} ---\n{text[:limit]}{' [cut]' if len(text) > limit else ''}")


def calls_since(history: list, start: int) -> list[str]:
    return [f"{call['name']}({json.dumps(call['arguments'])[:160]})"
            for one in history[start:] if one.kind == "call" for call in one.calls]


def main(argv: list[str]) -> int:
    soul = Path(argv.pop(3)).read_text() if len(argv) > 3 else None
    if len(argv) < 2 or (len(argv) > 2 and argv[2] not in mode_of.SETTABLE):
        print(__doc__, file=sys.stderr)
        return 2
    settings = parse(Path(argv[0]).read_text(), "Settings")
    key = Path(argv[1]).read_text().strip()
    mode = argv[2] if len(argv) > 2 else "autonomous"
    world = World()
    world.cat.model = make(settings.cat.model or settings.model, key, timeout_s=120, retries=1)
    world.cat.channel = "C0000000001"
    ledger, board = world.ledger, world.board
    ledger.create_repository("lab-intent")
    ledger._commit(f"{ORG}/lab-intent", {"LAB.md": LAB, "INTENT.md": INTENT, **({"SOUL.md": soul} if soul else {})})
    grant(ledger, runs_per_window=4, runs_at_once=2, own_lines_share=0.5)
    world.cat.reads(documents.load(ledger, ORG))
    board.tick()
    print(f"cat is: {mode}")

    first = world.says(ANA, f"<@{world.slack.own_id()}> please take this on and run it: which cellular pathways is "
                            "crotamine reported to act on? One Researcher is enough.")
    show("the thread: cat, to the request", "\n\n".join(world.posted()))
    started = [number for number in sorted(ledger.issues) if world.client.read(number).state in ("launching", "running")]
    if not started:
        print("\nNOTHING WAS STARTED: the trial has no result to return. Read what cat said above.")
        return 1
    if mode == "autonomous":
        world.works_by_itself()
        world.cycles()
    posted = len(world.posted())
    cycle_at = len(world.cat.store.thread(cat_module.CYCLE).history)

    for number in started:
        push_status(ledger, board, number)
        push_result(ledger, board, number)
        world.events(number)
    show("1. the thread: cat, when the result returned", "\n\n".join(world.posted()[posted:]) or "(cat said nothing)")

    history = world.cat.store.thread(cat_module.CYCLE).history
    shown = next((json.loads(one.text) for one in reversed(history[cycle_at:]) if one.kind == "event"), None)
    if shown is None:
        print("\n--- 2. no cycle ran: cat does not work by itself ---")
    else:
        show("2. the cycle: what it was shown of what cat said in threads",
             shown.get("what_you_said_in_threads") or "(nothing)", 5000)
        show("2. the cycle: what it called", "\n".join(calls_since(history, cycle_at)) or "(nothing)")
        decided = [(one.get("attributes") or {}).get("decision") for one in world.log.lines if one.get("body") == "cycle"]
        show("2. the cycle: what it decided", (decided[-1] or {}).get("summary") if decided else "(no decision)")

    posted = len(world.posted())
    asked = world.says(ANA, "where does this stand, and what is next?", thread=first.ts)
    thread = world.cat.store.thread(asked.key)
    own = [one.text for one in thread.history if one.kind == "own"]
    show("3. the thread: what cat was given of its own work", json.loads(own[-1]) if own else "(nothing)", 4000)
    show("3. the thread: cat, asked where things stand", "\n\n".join(world.posted()[posted:]) or "(cat said nothing)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
