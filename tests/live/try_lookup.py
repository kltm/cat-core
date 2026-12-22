"""Have cat hand a lookup to a kitten, with an installation's real model, on a
ledger held in memory.

    python tests/live/try_lookup.py SETTINGS MODEL_KEY_FILE ["what a person asks"]

Nothing outside this process is touched but the model: the ledger, the
blackboard, and Slack are the tests' own, in memory, and the kittens are
reached in this process and not over an address. The ledger is seeded with a
request that has returned and a record of something refuted. A person asks
cat a question that wants reading done, and cat is left to choose whether to
hand it to a kitten.

It prints what cat did in its turn, what the kitten was given and called and
answered, and what cat said when the answer came back. Read it before a
release that changes the kittens, their prompt, or what cat is told of them:
a scripted model shows that the code holds, and only this shows what the
instructions get a model to do. The key is read from its file and printed
nowhere.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rules"))

from catcore.cat.cat import Cat
from catcore.cat.store import Store
from catcore.contracts import parse
from catcore.model import make
from tests.drive import push_result, push_status, say
from tests.test_kittens import Direct
from tests.test_lines import filed, known
from tests.test_with_cat import ANA, CAT, LEDGER, World

ASKS = ("I am about to go into a meeting. Can you look through what we have on the ledger about how crotamine "
        "gets into cells, including anything recorded as shown false, and tell me where it stands?")


class Watched:
    """A model that keeps what each step was given and gave, and is otherwise the model it wraps."""

    def __init__(self, model: object) -> None:
        self._model, self.steps = model, []

    def __getattr__(self, name: str):
        return getattr(self._model, name)

    def step(self, system, said, tools, **kw):  # type: ignore[no-untyped-def]
        made = self._model.step(system, said, tools, **kw)  # type: ignore[attr-defined]
        self.steps.append((system, list(said), [tool.name for tool in tools], made))
        return made


def told(label: str, watched: Watched) -> None:
    print(f"\n=== {label}: {len(watched.steps)} step(s) ===")
    for at, (_, _, offered, made) in enumerate(watched.steps, 1):
        calls = [(call.name, json.dumps(call.arguments)[:260]) for call in made.calls]
        print(f"  step {at}: offered {len(offered)} tools; in {made.tokens_in} cached {getattr(made, 'tokens_cached', 0)}")
        for name, arguments in calls:
            print(f"    calls {name} {arguments}")
        if made.text.strip():
            print(f"    says: {made.text.strip()[:900]}")


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    settings = parse(Path(argv[0]).read_text(), "Settings")
    key = Path(argv[1]).read_text().strip()
    model_settings = settings.cat.model or settings.model
    world = World()
    ledger, board = world.ledger, world.board
    done = filed(ledger, board)
    say(ledger, board, done, "/go")
    push_status(ledger, board, done)
    push_result(ledger, board, done)
    known(ledger, board, author="a-researcher", about=[done])
    board.tick()

    cats, kittens = Watched(make(model_settings, key, timeout_s=120, retries=1)), Watched(
        make(model_settings, key, timeout_s=120, retries=1))
    world.model = cats  # type: ignore[assignment]
    world.cat = Cat(world.client, world.slack, cats, Store(), account=CAT, ledger=LEDGER,  # type: ignore[arg-type]
                    classes=("Researcher",), group="Example Lab", answered=world.answered, now=ledger.now,
                    log=world.log, kittens_at="http://127.0.0.1:1/kittens")
    world.cat.kittens.model = kittens  # type: ignore[union-attr,assignment]
    from deepagents.middleware import async_subagents

    async_subagents.get_sync_client = lambda **_: Direct(world.cat.kittens)  # type: ignore[assignment,arg-type]

    asked = argv[2] if len(argv) > 2 else ASKS
    print(f"A person asks: {asked}")
    world.says(ANA, f"<@{world.slack.own_id()}> {asked}")
    told("cat's turn", cats)
    print("\ncat said in the thread:", [text for _, _, text in world.slack.posts])
    before = len(cats.steps)
    world.cat.kittens.join(240)  # type: ignore[union-attr]
    told("the kitten", kittens)
    if kittens.steps:
        print("\nthe kitten was told (the task):", kittens.steps[0][1][0].text[:900])
        print("the kitten was offered:", kittens.steps[0][2])
    while world.cat.works():
        pass
    cats.steps = cats.steps[before:]
    told("cat's turn on what came back", cats)
    print("\ncat said in the thread:", [text[:1500] for _, _, text in world.slack.posts])
    print("\nkitten lines in the log:", [line.get("attributes") for line in world.log.lines if line.get("body") == "kitten"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
