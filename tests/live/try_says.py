"""What cat says, in its own words, when code tells it something happened:
with an installation's real model, on a ledger held in memory.

    python tests/live/try_says.py SETTINGS MODEL_KEY_FILE [SOUL_FILE]

Nothing outside this process is touched but the model. Code no longer
composes what the group's channel reads of cat's own state: it gives cat
the facts (`Cat._says`) and cat says what it judges people need, or
nothing. This runs each such moment through the code that produces it and
prints, for each, the facts cat was given and what it then said:

1. the keeper of the budget stops spending, and allows it again;
2. cat has found nothing to take up, cycle after cycle, and rests;
3. a person calls for a report in a thread, cat writes it, and it is told in that thread;
4. the installation's operator tells cat to carry on;
5. a run is stopped by somebody other than cat, in the thread it was asked in.

Read each against the group's SOUL: that the facts a person needs are in
what cat said (that it holds and what clears it; where the report is), and
that nothing reads as a form. Nothing checks this when cat runs, by design:
a miss found here is put right in what cat is given or in SOUL. With a
SOUL_FILE the group's SOUL is that file; without one, the stance this
system ships. The key is read from its file and printed nowhere.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rules"))

from catcore.blackboard import documents
from catcore.cat import mode as mode_of
from catcore.cat.cycle import IDLE_CYCLES
from catcore.contracts import parse
from catcore.model import Scripted, make
from tests.board import ORG
from tests.drive import grant
from tests.test_meeting import began
from tests.test_spending import written
from tests.test_unjamming import operate
from tests.test_with_cat import ANA, CHANNEL, HAPPENED, asks_and_approves, calls
from tests.try_documents import INTENT, LAB


class Watched:
    """The installation's model, keeping what each step was given, as the
    scripted one does, so that what cat was told can be read back."""

    def __init__(self, model: object) -> None:
        self._model, self.stepped, self.steps = model, [], []

    def __getattr__(self, name: str) -> object:
        return getattr(self._model, name)

    def step(self, system: str, said: object, tools: object, **more: object) -> object:
        self.stepped.append((system, tuple(said), tuple(tool.name for tool in tools)))  # type: ignore[attr-defined]
        return self._model.step(system, said, tools, **more)  # type: ignore[attr-defined]


def told(model: Watched, since: int) -> list[dict]:
    """Each thing code told cat had happened, from a step onwards."""
    found = []
    for _, said, _ in model.stepped[since:]:
        text = (getattr(said[-1], "text", "") or "") if said else ""
        at = text.find('{"' + HAPPENED)
        if at >= 0:
            facts = json.JSONDecoder().raw_decode(text[at:])[0][HAPPENED]
            if facts not in found:
                found.append(facts)
    return found


def scene(name: str, world: object, model: Watched, since: tuple[int, int]) -> tuple[int, int]:
    steps, posts = since
    print(f"\n=== {name} ===")
    for facts in told(model, steps):
        print("cat was told:\n" + json.dumps(facts, indent=1))
    said = [f"[{'at the top level of the channel' if thread is None else 'in a thread'}]\n{text}"
            for _, thread, text in world.slack.posts[posts:]]  # type: ignore[attr-defined]
    print("cat said:\n" + ("\n\n".join(said) if said else "(nothing)"))
    return len(model.stepped), len(world.slack.posts)  # type: ignore[attr-defined]


def real(world: object, settings: object, key: str, soul: str | None) -> Watched:
    """Give a world the installation's model and the group's documents."""
    model = Watched(make(settings.cat.model or settings.model, key, timeout_s=120, retries=1))  # type: ignore[attr-defined]
    world.cat.model, world.cat.channel = model, CHANNEL  # type: ignore[attr-defined]
    ledger = world.ledger  # type: ignore[attr-defined]
    if f"{ORG}/lab-intent" not in getattr(ledger, "repositories", {}):
        ledger.create_repository("lab-intent")
    ledger._commit(f"{ORG}/lab-intent", {"LAB.md": LAB, "INTENT.md": INTENT, **({"SOUL.md": soul} if soul else {})})
    grant(ledger, runs_per_window=4, runs_at_once=2, own_lines_share=0.5)
    world.cat.reads(documents.load(ledger, ORG))  # type: ignore[attr-defined]
    return model


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    settings = parse(Path(argv[0]).read_text(), "Settings")
    key = Path(argv[1]).read_text().strip()
    soul = Path(argv[2]).read_text() if len(argv) > 2 else None
    print("SOUL: " + (argv[2] if soul else "the stance this system ships"))

    # A stretch under way: a person's request has returned, and cat's first cycle has run.
    world, _ = began(calls("decide", summary="Read the first result; nothing to start yet."))
    assert isinstance(world.model, Scripted)
    model = real(world, settings, key, soul)
    at = (len(model.stepped), len(world.slack.posts))

    with tempfile.TemporaryDirectory() as held:
        spending = Path(held) / "spending.yaml"
        world.cat.spending_path = str(spending)
        world.cat.store.note("spending", "ok")
        written(spending, "stopped", now=world.ledger.now(), reason="The month's budget is spent.")
        world.ledger.later(1)
        world.cat.wakes("the keeper")
        while world.cat.works():
            pass
        at = scene("1a. the keeper of the budget stops spending", world, model, at)
        written(spending, now=world.ledger.now())
        world.ledger.later(1)
        world.cat.wakes("the keeper")
        while world.cat.works():
            pass
        at = scene("1b. the keeper allows spending again (a cycle of cat's follows it)", world, model, at)
        world.cat.spending_path = None

    state = mode_of.read(world.cat.store)
    state.idle = IDLE_CYCLES
    mode_of.keep(world.cat.store, state)
    world.ledger.later(3700)
    world.cycles()
    at = scene("2. nothing to take up, cycle after cycle: cat rests", world, model, at)

    world.says(ANA, f"<@{world.slack.own_id()}> stop starting things and give us a report.")
    at = scene(f"3a. a person asks for a report (cat's mode is now {mode_of.read(world.cat.store).mode})",
               world, model, at)
    world.ledger.later(60)
    world.cat.wakes("a person")
    world.cycles()
    at = scene(f"3b. the report is written (cat's mode is now {mode_of.read(world.cat.store).mode})",
               world, model, at)

    world.ledger.later(60)
    operate(world, "carry-on", said="Leave plant toxins out.")
    at = scene("4. the operator tells cat to carry on (a cycle of cat's follows it)", world, model, at)

    # A run stopped by somebody else, in the thread it was asked in.
    other, number, _ = asks_and_approves()
    watched = real(other, settings, key, soul)
    stopped = other.ledger.says(number, "/stop", "a-researcher")
    other.board.input(number, stopped.node_id)
    posts = len(other.slack.posts)
    other.events(number)
    print(f"\n=== 5. a run of request #{number} is stopped by somebody else ===")
    print("cat said, in the request's thread:\n" + ("\n\n".join(text for _, _, text in other.slack.posts[posts:])
                                                   or "(nothing)"))
    print(f"\nmodel steps in all: {len(model.stepped) + len(watched.stepped)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
