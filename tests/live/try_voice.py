"""A person's question, answered by cat as it would be on an installation:
that installation's real ledger, documents, and model, with Slack in memory
and nothing changed anywhere.

    python tests/live/try_voice.py CREDENTIALS "QUESTION" [--state FILE] [--soul FILE] [--directive FILE] [--calls]

`CREDENTIALS` is cat's credential directory for the installation (its
settings, its App's id and key, its model key). The ledger and the group's
LAB, INTENT, and SOUL are read as cat reads them. The turn is offered only
the tools that read, and any other call is refused here, so nothing is
filed, started, marked, or recorded; what cat says goes to a Slack that
exists only in this process. No credential is printed.

`--state` is cat's own state as its store keeps it: the value of the fact
`mode`, as JSON. On the host:

    sudo python3 -c "import sqlite3; print(sqlite3.connect('file:/var/lib/cat-cat/cat.db?mode=ro', \
        uri=True).execute(\"select value from facts where name='mode'\").fetchone()[0])"

Left out, cat is taken not to be working by itself. `--directive` is the
installation's hazard directive, where its settings name one and the
credential directory does not hold it (the host's does). `--soul` puts a file in
place of the group's SOUL, which is how a stance is tried before a group is
asked to take it: run the same question with the SOUL the group has and
with the one proposed, and read the two side by side.

Read it before a release that changes what a turn in a thread is told, or
what it is given of the work. A scripted model shows that the code holds;
only this shows what a person is answered. `--calls` also prints each tool
the model called.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rules"))

from catcore.blackboard.client import Client
from catcore.blackboard.ledger import GitHubLedger
from catcore.cat import config as config_module
from catcore.cat import tools
from catcore.cat.cat import Cat
from catcore.cat.slack import Memory
from catcore.cat.store import Store
from catcore.model import make
from tests.test_with_cat import Kept

PERSON, CHANNEL = "U0000000001", "C0000000001"


def reads(name: str) -> bool:
    """Whether a tool only reads. Everything else is refused in this trial."""
    return name.startswith(("read_", "search_", "grep_", "describe_")) or name in ("find_kits", "stay_silent")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("credentials")
    parser.add_argument("question")
    parser.add_argument("--state")
    parser.add_argument("--soul")
    parser.add_argument("--directive")
    parser.add_argument("--calls", action="store_true")
    args = parser.parse_args(argv)

    # The settings name the directive beside them, as on the host. Here it
    # is kept elsewhere, so a directory of links stands in for the host's.
    with tempfile.TemporaryDirectory() as beside:
        for one in Path(args.credentials).iterdir():
            (Path(beside) / one.name).symlink_to(one.resolve())
        if args.directive:
            (Path(beside) / Path(args.directive).name).symlink_to(Path(args.directive).resolve())
        cfg = config_module.load(beside)
    settings = cfg.settings
    organization = settings.organization

    offered, call = tools.offered, tools.call
    tools.offered = lambda ctx=None: [tool for tool in offered(ctx) if reads(tool.name)]  # type: ignore[assignment]
    tools.call = lambda ctx, name, arguments: (  # type: ignore[assignment]
        call(ctx, name, arguments) if reads(name) else json.dumps({"refused": "this-trial-only-reads"}))

    ledger = GitHubLedger(app_id=cfg.app_id, private_key=cfg.private_key, organization=organization,
                          ledger=settings.ledger)
    client = Client(ledger, blackboard=settings.blackboard.account)
    slack, store, log = Memory(names={PERSON: "A person of the group"}), Store(), Kept()
    if args.state:
        store.note("mode", Path(args.state).read_text().strip())
    cat = Cat(client, slack, make(cfg.model, cfg.model_key, timeout_s=120, retries=1), store,
              account=settings.cat.account, ledger=cfg.ledger, classes={},
              group=settings.cat.group or organization, directive=cfg.directive, log=log,  # type: ignore[arg-type]
              zone=settings.cat.zone or "America/Los_Angeles", channel=CHANNEL,
              report_every_s=settings.cat.report_every_s)
    held = dict(client.documents(organization))
    if args.soul and "SOUL" in held:
        held["SOUL"] = replace(held["SOUL"], text=Path(args.soul).read_text(), version="tried-here")
    cat.reads(held)
    print(f"cat of {settings.cat.group or organization}, release under trial: this checkout; "
          f"documents: {', '.join(f'{name}@{one.version[:7]}' for name, one in held.items())}; "
          f"state: {'given' if args.state else 'not working by itself'}")

    message = slack.says(CHANNEL, PERSON, f"<@{slack.own_id()}> {args.question}", "", False)
    assert cat.hears(message)
    while cat.works():
        pass

    thread = store.thread(message.key)
    if args.calls:
        for one in thread.history:
            if one.kind == "call":
                for made in one.calls:
                    print(f"  called {made['name']}({json.dumps(made['arguments'])[:200]})")
            elif one.kind == "result":
                print(f"    -> {len(one.text)} characters")
    line = next((one for one in reversed(log.lines) if one.get("body") == "turn"), {})
    spent = line.get("attributes") or {}
    print(f"\n--- asked ---\n{args.question}")
    print("\n--- cat ---\n" + ("\n\n".join(text for _, _, text in slack.posts) or "(cat said nothing)"))
    print(f"\n--- the turn: {spent.get('steps')} steps, {spent.get('seconds')} s, "
          f"{spent.get('tokens_in')} tokens in, {spent.get('tokens_out')} out; stopped: {spent.get('stopped')} ---")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
