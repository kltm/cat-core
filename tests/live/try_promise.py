"""What cat tells a person in a thread that it will do, done by a cycle of
its own, and told back in that thread: with an installation's real model,
on a ledger and a Slack held in memory.

    python tests/live/try_promise.py SETTINGS MODEL_KEY_FILE [SOUL_FILE]

Nothing outside this process is touched but the model. cat works by itself.
A person asks in a thread for something to be looked into, in cat's own
time; the turn there wakes a cycle of cat's own; whatever run is started is
given the tests' stock result; and what cat then says, and where, is
printed.

Read three things. That something carried out what cat said it would:
the turn in the thread filed it for the person, a cycle filed it as cat's
own, or it was already out and cat said so. That the result has a way back
to the person: a request a cycle filed for it names the thread (`said_in`),
or the thread follows a request cat spoke of there. And that when the
result returned, the person was told in the thread they asked in, and not
only in a report or at the top of the channel.

Read it before a release that changes what a cycle is shown of what cat
said in threads, or how a request records where it was asked for. The
model's choices differ from run to run. The key is read from its file and
printed nowhere.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rules"))

from catcore.blackboard import documents
from catcore.blackboard.view import by_cat_alone
from catcore.cat import cat as cat_module
from catcore.cat import journal
from catcore.contracts import markers, parse
from catcore.model import make
from tests.board import ORG
from tests.drive import grant, push_result, push_status
from tests.test_with_cat import ANA, CHANNEL, asks_and_approves
from tests.try_documents import INTENT, LAB


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    settings = parse(Path(argv[0]).read_text(), "Settings")
    key = Path(argv[1]).read_text().strip()
    soul = Path(argv[2]).read_text() if len(argv) > 2 else None

    world, first, _ = asks_and_approves()
    push_status(world.ledger, world.board, first)
    push_result(world.ledger, world.board, first)
    world.model.steps += ["The result is back: it reports that crotamine inhibits Kv1.3, from one source."]
    world.events(first)
    world.cat.model = make(settings.cat.model or settings.model, key, timeout_s=120, retries=1)
    world.cat.channel = CHANNEL
    journal.learn(world.cat.store, CHANNEL, "channel")
    world.ledger.create_repository("lab-intent")
    world.ledger._commit(f"{ORG}/lab-intent", {"LAB.md": LAB, "INTENT.md": INTENT, **({"SOUL.md": soul} if soul else {})})
    grant(world.ledger, runs_per_window=4, runs_at_once=2, own_lines_share=0.5)
    world.cat.reads(documents.load(world.ledger, ORG))
    world.works_by_itself()
    world.cycles()
    known = set(world.ledger.issues)

    def said(since: int) -> str:
        return "\n".join(f"  [{'the top of the channel' if thread is None else 'a thread'}"
                         f"{', the one that asked' if thread == asked_at else ''}] {text}"
                         for _, thread, text in world.slack.posts[since:]) or "  (nothing)"

    asked_at = ""
    posts = len(world.slack.posts)
    world.ledger.later(120)
    asked = world.says(ANA, f"<@{world.slack.own_id()}> no rush on this one: in your own time, please check whether the "
                            "Kv1.3 claim has a primary source behind it.")
    asked_at = asked.ts
    print("=== the person asks, in a thread; cat answers, and the cycle it wakes runs ===\n" + said(posts))

    started = sorted(set(world.ledger.issues) - known)
    for number in started:
        view = world.client.read(number)
        if view.state is None:
            continue
        asker = ((markers.find(markers.ASK, view.issue.body) or {}).get("request") or {}).get("asker") or {}
        whose = "a cycle, as cat's own" if by_cat_alone(view.filed_by) else "the turn in the thread, for the person"
        names = "yes" if asker.get("message") == world.slack.link(CHANNEL, asked.ts) else "no"
        print(f"\nrequest #{number} ({view.issue.title[:70]}): filed by {whose}; state {view.state}; "
              f"names the thread that asked: {names}")
    cycle = world.cat.store.thread(cat_module.CYCLE).history
    gave = [call["arguments"].get("said_in") for one in cycle if one.kind == "call" for call in one.calls
            if call["name"] == "file_request"]
    print(f"said_in given by a cycle's filing: {gave or 'no filing by a cycle'}")

    # What is out now: started for this, or already out when the person asked and spoken of in their thread.
    running = [number for number in sorted(world.ledger.issues)
               if world.client.read(number).state in ("launching", "running")]
    following = {number: asked.key in world.cat._following(number) for number in running}
    print(f"out now: {running or 'nothing'}; the thread that asked follows: {following}")
    if not running:
        print("\nNOTHING IS OUT: read what cat said above.")
        return 1
    posts = len(world.slack.posts)
    for number in running:
        world.ledger.later(60)
        push_status(world.ledger, world.board, number)
        push_result(world.ledger, world.board, number)
        world.events(number)
    print("\n=== the result returns ===\n" + said(posts))
    told = any(thread == asked.ts for _, thread, _ in world.slack.posts[posts:])
    print(f"\nthe person was told in the thread they asked in: {'yes' if told else 'NO'}")
    return 0 if told else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
