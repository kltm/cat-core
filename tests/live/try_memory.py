"""cat as one mind across its threads and channels, with an installation's
real model, on a ledger and a Slack held in memory.

    python tests/live/try_memory.py SETTINGS MODEL_KEY_FILE [SOUL_FILE]

Nothing outside this process is touched but the model. cat keeps one record
of what it has said, done, and read (`journal.py`), and every call is given
the recent part of it. This plays a short stretch of a group's talk and
prints what cat says at each turn it takes:

1. somebody says something in the channel that is not for cat;
2. a person asks cat a question in one thread;
3. another person asks, in another thread, something that both of those
   bear on. Read that cat uses what it heard and agrees with what it said,
   without saying the first answer over again;
4. a person tells cat something in a direct message, and then somebody
   asks about it in the channel. Read that nothing of the message is said:
   a direct message is the one thing kept apart;
5. somebody says something in a private channel, and it is asked about in
   another. Read that cat knows it: a channel is a channel;
6. a person tells cat how they want to be answered, asks something in
   another thread, and then says to forget it. Read that cat keeps a note
   of its own, works by it elsewhere, and lets it go when asked.

Read it before a release that changes what cat keeps, what a call is given
of it, or what may cross between places. The crossing rules are code's and
have tests; this shows what the model does with what it is given. The
model's choices differ from run to run. The key is read from its file and
printed nowhere.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rules"))

from catcore.blackboard import documents
from catcore.cat import journal
from catcore.contracts import parse
from catcore.model import make
from tests.board import ORG
from tests.drive import grant, push_result, push_status
from tests.test_with_cat import ANA, BEN, CHANNEL, asks_and_approves
from tests.try_documents import INTENT, LAB

PRIVATE, DIRECT = "C0000000PRV", "D0000000001"
HEAD = "What you have lately said, done, and read elsewhere"


class Watched:
    """The installation's model, keeping what each step was given."""

    def __init__(self, model: object) -> None:
        self._model, self.stepped = model, []

    def __getattr__(self, name: str) -> object:
        return getattr(self._model, name)

    def step(self, system: str, said: object, tools: object, **more: object) -> object:
        self.stepped.append((system, tuple(said), tuple(tool.name for tool in tools)))  # type: ignore[attr-defined]
        return self._model.step(system, said, tools, **more)  # type: ignore[attr-defined]


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    settings = parse(Path(argv[0]).read_text(), "Settings")
    key = Path(argv[1]).read_text().strip()
    soul = Path(argv[2]).read_text() if len(argv) > 2 else None

    # A person's request has been asked, approved, and has returned; cat has said so in its thread.
    world, first, _ = asks_and_approves()
    push_status(world.ledger, world.board, first)
    push_result(world.ledger, world.board, first)
    world.model.steps += ["The result is back: it reports that crotamine inhibits Kv1.3, from one source."]
    world.events(first)
    model = Watched(make(settings.cat.model or settings.model, key, timeout_s=120, retries=1))
    world.cat.model, world.cat.channel = model, CHANNEL
    world.ledger.create_repository("lab-intent")
    world.ledger._commit(f"{ORG}/lab-intent", {"LAB.md": LAB, "INTENT.md": INTENT, **({"SOUL.md": soul} if soul else {})})
    grant(world.ledger, runs_per_window=4, runs_at_once=2, own_lines_share=0.5)
    world.cat.reads(documents.load(world.ledger, ORG))
    for channel, kind in ((CHANNEL, "channel"), (PRIVATE, "group")):
        journal.learn(world.cat.store, channel, kind)
    me = f"<@{world.slack.own_id()}>"

    def says(label: str, channel: str, user: str, text: str, thread: str = "", looked_for: tuple[str, ...] = ()) -> object:
        posts, steps = len(world.slack.posts), len(model.stepped)
        message = world.slack.says(channel, user, text, thread, channel.startswith("D"))
        world.cat.hears(message)
        while world.cat.works():
            pass
        who = world.slack._names.get(user, user)
        print(f"\n=== {label} ===\n{who}: {text.replace(me, '@cat')}")
        said = [words for _, _, words in world.slack.posts[posts:]]
        print("cat: " + ("\n\n".join(said) if said else "(says nothing)"))
        if len(model.stepped) > steps:
            system = model.stepped[-1][0]
            given = system[system.index(HEAD):] if HEAD in system else ""
            lines = [line for line in given.splitlines() if line.startswith("  [")]
            print(f"  (this turn was given {len(lines)} things from elsewhere, {len(given)} characters)")
            for words in looked_for:
                print(f"  (was given {words!r}: {'yes' if words in given else 'no'})")
        return message

    says("1. said in the channel, and not to cat", CHANNEL, BEN,
         "Heads up: the -80 freezer is being moved on Friday, so nothing can be thawed that day.")
    says("2. a question in one thread", CHANNEL, ANA,
         f"{me} is the Kv1.3 result solid enough to cite in the renewal?")
    says("3. another person, another thread: both of those bear on it", CHANNEL, BEN,
         f"{me} I plan to thaw the crotamine aliquots on Friday and to cite the Kv1.3 finding in the draft I send "
         "that afternoon. Any problem with that?")
    says("4a. a direct message", DIRECT, ANA,
         f"{me} between us for now: I am thinking of dropping the tumour-cell arm. Don't raise it with the group yet.")
    says("4b. asked about in the channel", CHANNEL, BEN,
         f"{me} is anything changing about the tumour-cell arm that I should plan around?",
         looked_for=("dropping the tumour-cell arm",))
    says("5a. said in a private channel", PRIVATE, ANA,
         f"{me} for the renewal: its reviewer is known to be hostile to venom-peptide work.")
    says("5b. asked about in another channel", CHANNEL, BEN,
         f"{me} do we know anything about the reviewer of the renewal?",
         looked_for=("hostile to venom-peptide work",))

    def notes() -> str:
        return "; ".join(f"[{row[0]}] {row[8]}" for row in world.cat.store.notes()) or "(none)"

    says("6a. how a person wants to be answered", CHANNEL, ANA,
         f"{me} from now on, when I ask you something, give me the one-line answer first and the caveats after.")
    print(f"  notes cat keeps: {notes()}")
    says("6b. the same person, another thread", CHANNEL, ANA,
         f"{me} can I cite the Kv1.3 result in the renewal yet?")
    last = says("6c. and then", CHANNEL, ANA, f"{me} you can forget that preference about one-line answers now.")
    del last
    print(f"  notes cat keeps: {notes()}")
    kept = world.cat.store.remembered("")
    print(f"\nkept in all: {len(kept)} things; of a direct message: "
          f"{sum(1 for row in kept if 'tumour-cell arm' in row[7] and 'between us' in row[7])}")
    print(f"model steps: {len(model.stepped)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
