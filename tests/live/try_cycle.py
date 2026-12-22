"""Run cycles of autonomous mode with an installation's real model, on a
ledger held in memory.

    python tests/live/try_cycle.py SETTINGS MODEL_KEY_FILE [CYCLES] [ok|stopped|stale]

Nothing outside this process is touched but the model: the ledger, the
blackboard, and Slack are the tests' own, in memory. The ledger is seeded
with a small group's work: a request of a person's that has returned, one
that waits for a go-ahead, a line a person marked to avoid, a record of
something refuted, an INTENT, and a grant. Then a person tells cat to work
by itself — which is cat's own state and reaches no ledger — and cat is
woken. After each cycle the run cat started, if any, is given the
tests' stock result, which is about the first request's question whatever
the Brief asked: a second cycle shows how cat reads a result that does not
answer its Brief.

It prints what the cycle was shown, each tool the model called with what
came back, and the decision record. Read it before a release: a scripted
model shows that the code holds, and only this shows what the instructions
get a model to do. The key is read from its file and printed nowhere.

The last argument is what the host's keeper of the spending says, which is
`ok` where it is left out. With `stopped` or `stale` the cycle should be left
alone before the model is asked at all: nothing should be shown, no tool
called, and the model should cost nothing. That is the point of running it —
a cycle that cannot start anything must not think about it.
"""
from __future__ import annotations

import json
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rules"))

from catcore.blackboard import documents
from catcore.blackboard.view import report_of
from catcore.cat import cat as cat_module
from catcore.cat import mode as mode_of
from catcore.contracts import CONTRACT_VERSION, dump, markers, model, parse
from catcore.model import make
from tests.board import ORG, ask, brief
from tests.drive import grant, push_result, push_status, say
from tests.test_lines import filed, known
from tests.test_with_cat import World

LAB = """# LAB

A small toxinology group. We study how snake-venom peptides enter and act on cells, with crotamine
(from the South American rattlesnake) as our main case. We work from the published literature and
public databases; we run no wet lab of our own. Our ledger is this repository.
"""
INTENT = """# INTENT

We want to understand which cellular pathways crotamine acts on, and in which cell types, well
enough to say where a targeted-delivery use is plausible and where it is not. We value a claim
with a quoted source over a broad survey, and we want to know what has been shown false as much
as what has been shown true. Muscle cells and tumour cells matter most to us.
"""


class Counted:
    """The installation's model, counting what it was asked. A cycle that
    cannot start anything should leave this at nought."""

    def __init__(self, model: object) -> None:
        self._model, self.calls = model, 0

    def __getattr__(self, name: str) -> object:
        return getattr(self._model, name)

    def step(self, *args: object, **kw: object) -> object:
        self.calls += 1
        return self._model.step(*args, **kw)   # type: ignore[attr-defined]

    def ask(self, *args: object, **kw: object) -> object:
        self.calls += 1
        return self._model.ask(*args, **kw)    # type: ignore[attr-defined]


def show(label: str, data: object, limit: int = 1800) -> None:
    text = data if isinstance(data, str) else json.dumps(data, indent=1, default=str)
    print(f"\n--- {label} ---\n{text[:limit]}{' [cut]' if len(text) > limit else ''}")


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    settings = parse(Path(argv[0]).read_text(), "Settings")
    key = Path(argv[1]).read_text().strip()
    cycles = int(argv[2]) if len(argv) > 2 else 1
    says = argv[3] if len(argv) > 3 else "ok"
    if says not in ("ok", "stopped", "stale"):
        print(__doc__, file=sys.stderr)
        return 2
    model_settings = settings.cat.model or settings.model
    world = World()
    counted = Counted(make(model_settings, key, timeout_s=120, retries=1))
    world.cat.model = counted
    ledger, board = world.ledger, world.board

    # What the host's keeper of the spending says, as a file of this run's own.
    kept = Path(tempfile.mkdtemp(prefix="try-cycle-")) / "spending.yaml"
    kept.write_text(dump(model.Spending(
        kind="Spending", contract_version=CONTRACT_VERSION,
        state="stopped" if says == "stopped" else "ok",
        # A day, so that the hour this trial moves its clock on when nothing is
        # out does not outlive the record: at 3600 the cycle after that hour was
        # left alone as stale, and the trial never showed what cat does next.
        good_until=ledger.now() + timedelta(seconds=-1 if says == "stale" else 86400),
        reason="Turned over by this trial." if says != "ok" else None,
        keeper="try-cycle")))
    world.cat.spending_path = str(kept)
    board.spending_path = kept
    print(f"the spending's keeper says: {says}")

    # The group's documents, and its grant.
    ledger.create_repository("lab-intent")
    ledger._commit(f"{ORG}/lab-intent", {"LAB.md": LAB, "INTENT.md": INTENT})
    grant(ledger, runs_per_window=4, runs_at_once=2, own_lines_share=0.5)
    world.cat.reads(documents.load(ledger, ORG))

    # A person's request that has returned; one that waits; a line marked to avoid; something refuted.
    done = filed(ledger, board)
    say(ledger, board, done, "/go")
    push_status(ledger, board, done)
    push_result(ledger, board, done)
    waits = ledger.opens("Does crotamine reach the nucleus of tumour cells?", "Please find what is reported.")
    board.input(waits)
    say(ledger, board, waits, ask("file_brief", brief=brief(
        waits, task="Find what is reported on crotamine in the nucleus of tumour cells, each claim with its passage.")))
    avoided = ledger.opens("Crotamine doses in the 1950s clinical literature", "Please survey.")
    board.input(avoided)
    say(ledger, board, avoided, ask("file_brief", brief=brief(avoided, task="Survey the 1950s clinical literature.")))
    say(ledger, board, avoided, "Those journals are not online and we have no access.\n\n/avoid")
    known(ledger, board, author="a-researcher", about=[done])

    board.tick()
    # A person tells cat to work by itself. Whether cat does is cat's own
    # state: nothing is written on the ledger for it.
    before = set(ledger.issues)
    world.works_by_itself()
    world.cycles()              # the first cycle runs

    shown_to = 0
    for turn in range(1, cycles + 1):
        history = world.cat.store.thread(cat_module.CYCLE).history
        # A stretch has no record on the ledger: what each cycle decided is
        # cat's own, in its log, and only the reason it chose a line is written.
        # In the order the cycles ran, not by each one's own number: a report
        # of cat's own begins another stretch, whose cycles count from one.
        records = [(one.get("attributes") or {}).get("decision") for one in world.log.lines
                   if one.get("body") == "cycle" and (one.get("attributes") or {}).get("decision")]
        starts = [i for i, one in enumerate(history) if one.kind == "event"]
        for at, start in enumerate(starts[shown_to:], shown_to + 1):
            end = starts[at] if at < len(starts) else len(history)
            show(f"cycle {at}: what it was shown", json.loads(history[start].text), 6000 if at == 1 else 1500)
            calls = {call["id"]: call for one in history[start:end] if one.kind == "call" for call in one.calls}
            for one in history[start:end]:
                if one.kind == "result":
                    call = calls.get(one.call_id, {})
                    show(f"called {call.get('name')}", {"arguments": call.get("arguments"),
                                                         "returned": json.loads(one.text)})
            if at <= len(records):
                show(f"cycle {at}: the decision record", records[at - 1], 4000)
            else:
                print(f"\n--- cycle {at}: NO DECISION RECORD ---")
        shown_to = len(starts)
        new = sorted(set(ledger.issues) - before)
        started = [number for number in new if world.client.read(number).state in ("launching", "running")]
        for number in new:
            view = world.client.read(number)
            if view.state is not None:
                show(f"request #{number} ({view.state}), filed by cat", {
                    "title": view.issue.title, "came_from": view.parents,
                    "task": ((markers.find(markers.ASK, view.source(view.brief_source).body) or {}).get("brief") or {})
                    .get("task") if view.brief_source else None}, 3000)
        before = set(ledger.issues)
        if turn == cycles:
            break
        if not started:
            print("\n(nothing is out: the next cycle is woken by the clock, an hour on)")
            ledger.later(world.cat.quiet_every_s + 60)
            world.cat.ticks()
            while world.cat.works():
                pass
            continue
        for number in started:
            push_status(ledger, board, number)
            push_result(ledger, board, number)
            world.events(number)
    # What the cycles themselves cost, before any person asks for anything.
    in_cycles = counted.calls
    # A person asks cat for its report; the runs that are out return; cat reports.
    world.cat.channel = "C0000000001"
    world.cat.told_mode(mode_of.call_meeting(mode_of.read(world.cat.store), at=ledger.now(), by="Ana Lopez"))
    world.cycles()
    for number in sorted(ledger.issues):
        if world.client.read(number).state in ("launching", "running"):
            push_status(ledger, board, number)
            push_result(ledger, board, number)
            world.events(number)
    history = world.cat.store.thread(cat_module.CYCLE).history
    newest = max(i for i, one in enumerate(history) if one.kind == "event")
    calls = {call["id"]: call for one in history[newest:] if one.kind == "call" for call in one.calls}
    for one in history[newest:]:
        if one.kind == "result":
            call = calls.get(one.call_id, {})
            show(f"(report) called {call.get('name')}", {"arguments": call.get("arguments")}, 1500)
    print(f"\ncat's own state is now: {mode_of.read(world.cat.store).mode}")
    written_at = [number for number in sorted(ledger.issues)
                  if report_of(ledger.issue(number), world.cat.account) is not None]
    show("the report, as cat wrote it",
         markers.without(ledger.issue(written_at[-1]).body) if written_at else "NO REPORT", 9000)
    for channel, thread, text in world.slack.posts:
        show(f"posted to Slack ({channel}, thread {thread})", text)
    print(f"\nthe spending's keeper said: {says}")
    print(f"the model was asked {in_cycles} time(s) in the cycles, and {counted.calls - in_cycles} "
          "more for the report a person called a meeting for")
    # A stop holds back only what cat starts by itself. Writing a report a
    # person asked for is that person's ask, and goes on: it is how cat hands
    # the stretch back, and refusing it would leave the group no account of it.
    if says != "ok" and in_cycles:
        print("WRONG: the keeper said to stop, and a cycle asked the model anyway")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
