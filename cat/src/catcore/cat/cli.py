"""`cat-cat`: run cat's service.

    cat-cat serve          # listen for Slack and for the blackboard, and work the queue
    cat-cat copy-store     # a copy of what cat keeps, taken before a release is switched
    cat-cat operate ...    # on the host: see cat's own state, or change it as its operator
    cat-cat dashboard ...  # one file of the page of cat's activity, with its data inside it
"""
from __future__ import annotations

import argparse
import sys
from typing import Any

from . import config as config_module

#: How many times a call to the model is tried again before cat tells a
#: person it could not finish. The client waits between tries, for as long
#: as the service says to. With one, a rate limit that lasted about a minute
#: refused a person's message (2026-12-21) while the runs that had spent the
#: quota, which try twice, went on.
MODEL_RETRIES = 4


def _classes(cat, organization: str, services: frozenset[str] = frozenset(), machines: bool = True) -> dict[str, str]:
    """The runner classes a Brief may name here, each with what it is for.
    A class that sends its work to an outside service is one of them only
    where the installation's settings name that service, and a class that
    runs only on a cloud machine only where they name a cloud."""
    return {name: (one.description or "") for name, one in cat.client.classes(organization).items()
            if (one.service is None or one.service in services)
            and (machines or list(one.runtimes) != ["cloud-vm"])}


def _places(organization: str, ledger: str) -> dict[str, str]:
    """Where the installation's own repositories are, for a person who
    reads cat's health. They are private: an address opens for a member
    of the organization."""
    from catcore.blackboard import classes, documents

    at = f"https://github.com/{organization}"
    return {"ledger": f"{at}/{ledger}/issues", "lab_and_intent": f"{at}/{documents.REPOSITORY}",
            "runner_classes": f"{at}/{classes.REPOSITORY}", "installation": f"{at}/cat-operations"}


def _notebook(cfg: Any, organization: str) -> Any:
    """cat's notebook, by what the installation gave cat to write it with:
    an App installed on that repository, or a key for it. None with neither."""
    from .notebook import AppNotebook, Notebook

    if cfg.notebook_app is not None:
        return AppNotebook(organization, *cfg.notebook_app)
    if cfg.notebook_key is not None:
        return Notebook(organization, cfg.notebook_key, cfg.state.parent / "notebook")
    return None


def _serve(args: argparse.Namespace) -> int:
    import uvicorn
    from catcore.blackboard.client import Client
    from catcore.blackboard.ledger import GitHubLedger
    from catcore.contracts.log import Log
    from catcore.model import make

    from .cat import Cat
    from .drive import GoogleDrive
    from .service import KITTENS, create_app
    from .store import Store
    from .web import WebSlack
    from .web_search import make as make_search

    cfg = config_module.load(args.config)
    settings = cfg.settings
    organization = settings.organization
    services = frozenset(one.name for one in settings.services or [])
    machines = settings.cloud is not None

    # cat reaches its own kittens at this service's own address, and only
    # where that address is the host's own: they are for cat alone.
    kittens_at = (f"http://127.0.0.1:{args.port}{KITTENS}" if args.host in ("127.0.0.1", "localhost", "::1")
                  else None)

    from .activity import directory as activity_dir

    def factory() -> Cat:
        ledger = GitHubLedger(app_id=cfg.app_id, private_key=cfg.private_key, organization=organization,
                              ledger=settings.ledger)
        client = Client(ledger, blackboard=settings.blackboard.account)
        cat = Cat(client, WebSlack(cfg.slack_token), make(cfg.model, cfg.model_key, timeout_s=120, retries=MODEL_RETRIES),
                  Store(cfg.state), account=settings.cat.account, ledger=cfg.ledger, classes={},
                  group=settings.cat.group or organization, directive=cfg.directive,
                  log=Log(cfg.log, "cat"), zone=settings.cat.zone or "America/Los_Angeles",
                  search=make_search(cfg.web_search_key) if cfg.web_search_key else None,
                  notebook=_notebook(cfg, organization),
                  drive=GoogleDrive(cfg.drive_key) if cfg.drive_key is not None else None,
                  drive_folder=settings.cat.drive_folder or "",
                  kit_repositories=tuple(settings.kit_repositories or ()),
                  channel=settings.cat.channel or "",
                  spending_path=str(cfg.spending) if cfg.spending else None,
                  cycle_every_s=settings.cat.cycle_every_s,
                  report_every_s=settings.cat.report_every_s,
                  index_path=str(cfg.state.parent / "index.json"),
                  corpus=cfg.corpus,
                  tasks=bool(getattr(settings.cat, "tasks", False)),
                  kittens_at=kittens_at,
                  activity_dir=activity_dir(cfg.state.parent, bool(getattr(settings.cat, "dashboard", False))))
        cat.knows(_classes(cat, organization, services, machines))
        try:
            cat.reads(client.documents(organization))
        except Exception as err:  # noqa: BLE001 -- cat starts without them, and asks again later
            cat.log.write("documents not read", error_class=type(err).__name__)
        return cat

    app = create_app(cat_factory=factory, webhook_secret=cfg.webhook_secret,
                     signing_secret=cfg.slack_signing_secret, ledger=cfg.ledger, workers=args.workers,
                     release=settings.core.tag, credentials=cfg.credentials, settings_sha256=cfg.settings_sha256,
                     classes=lambda cat: _classes(cat, organization, services, machines),
                     documents=lambda cat: cat.client.documents(organization),
                     places=_places(organization, settings.ledger))
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


def _copy_store(args: argparse.Namespace) -> int:
    """Copy cat's store, as it stands, into a directory. It reads no
    credential and no settings: only where the store is."""
    import os
    from pathlib import Path

    from .config import DEFAULT_STATE
    from .store import copy

    source = Path(args.store or os.environ.get("CAT_STATE") or DEFAULT_STATE)
    if not source.is_file():
        print(f"cat-cat: no store at {source}: nothing to copy")
        return 0
    try:
        target, counts = copy(source, Path(args.to), args.label)
    except Exception as err:  # noqa: BLE001 -- whatever stops the copy stops the update that asked for it
        print(f"cat-cat: the store could not be copied ({type(err).__name__})", file=sys.stderr)
        return 1
    rows = ", ".join(f"{name} {count}" for name, count in counts.items())
    print(f"cat-cat: copied the store to {target} ({rows})")
    return 0


def _operate(args: argparse.Namespace) -> int:
    """The operator's hand on cat's own state, on the host. It reads no
    credential and no settings: only cat's store, which the service reads
    too. What changes anything is put in cat's queue, and the service takes
    it within seconds, between two cycles."""
    import os
    from datetime import UTC, datetime
    from pathlib import Path

    from . import mode as mode_of
    from .cat import CYCLE, KITTEN_OUT
    from .config import DEFAULT_STATE
    from .store import Store

    source = Path(args.store or os.environ.get("CAT_STATE") or DEFAULT_STATE)
    if not source.is_file():
        print(f"cat-cat: no store at {source}", file=sys.stderr)
        return 1
    store = Store(source)
    if args.act != "state":
        at = datetime.now(UTC).isoformat()
        asked = {"operate": args.act, "by": args.by, "said": args.say or "", "at": at,
                 **({"mode": args.mode} if args.act == "mode" else {}),
                 **({"channel": args.channel or ""} if args.act == "forget" else {})}
        store.put(f"operate:{args.act}:{at}", CYCLE, False, asked)
        print(f"cat-cat: asked ({args.act}). The service takes it when the cycle under way, if any, has ended.")
    state = mode_of.read(store)
    out = [f"mode: {state.mode}" + (f" since {state.since:%Y-%m-%d %H:%M} UTC" if state.since else "")
           + (f", set by {state.by}" if state.by else "")]
    if state.began is not None:
        out.append(f"stretch: began {state.began:%Y-%m-%d %H:%M} UTC, next cycle {state.cycle}, "
                   f"resting {'yes' if state.resting else 'no'}, hold {state.hold or 'none'}, "
                   f"waits for a person {'yes' if state.wait else 'no'}, reports {state.reports or 'none'}"
                   + (f", a report is owed to {state.owed_to}" if state.owed_to else ""))
    if state.direction:
        out.append(f"told to do next: {state.direction[:400]}")
    if state.last:
        out.append(f"last decision: {state.last[:600]}")
    out.append(f"last cycle began: {store.fact('cycle-at') or 'never'}; the clock was last read: "
               f"{store.fact('cycle-looked') or 'never'}")
    queue = store.queue()
    out.append(f"queue: {len(queue)}")
    out += [f"  {one['state']} since {one['since']}: {one['key'][:100]} (thread {one['thread'][:60]})"
            for one in queue[:40]]
    kept = store.kept()
    out.append(f"kept of what was said and done: {kept.get('said', 0)} things people said in cat's channels, "
               f"{kept.get('cat-said', 0)} cat said, {kept.get('cat-did', 0) + kept.get('cat-decided', 0)} cat did, "
               f"{kept.get('cat-noted', 0)} notes of cat's own (`operate forget` lets go of what was said, and "
               "of the notes made where it was said)")
    lookups = {name[len(KITTEN_OUT):]: given for name, given in store.facts(KITTEN_OUT).items() if given}
    out.append(f"lookups out: {len(lookups)}")
    out += [f"  {task[:8]}: {' '.join(given.split())[:160]}" for task, given in list(lookups.items())[:20]]
    print("\n".join(out))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cat-cat", description=__doc__.splitlines()[0])
    parser.add_argument("--config", help="the directory of cat's settings and credentials")
    sub = parser.add_subparsers(dest="command", required=True)
    copied = sub.add_parser("copy-store", help="copy what cat keeps into a directory")
    copied.add_argument("--to", required=True, help="the directory the copy is written into")
    copied.add_argument("--label", default="copy", help="a word for the copy's name, such as the release it precedes")
    copied.add_argument("--store", help="the store to copy (default: CAT_STATE, or cat's usual place)")
    page = sub.add_parser("dashboard", help="one file of the page of cat's activity, with its data inside it")
    page.add_argument("--data", required=True, help="the data cat's service wrote (activity.json)")
    page.add_argument("--to", required=True, help="the file to write, which opens by itself in a browser")
    operate = sub.add_parser("operate", help="on the host: see cat's own state, or change it as its operator")
    acts = operate.add_subparsers(dest="act", required=True)
    for name, says in (("state", "what cat's own state is, what waits in its queue, and which lookups are out"),
                       ("wake", "a cycle now, whatever cat is resting from"),
                       ("carry-on", "lift a hold, or begin a stretch again under what is said"),
                       ("mode", "turn cat's working by itself on or off"),
                       ("forget", "let go of what cat keeps of what was said in its channels, or in one of them")):
        act = acts.add_parser(name, help=says)
        act.add_argument("--store", help="cat's store (default: CAT_STATE, or cat's usual place)")
        if name == "mode":
            act.add_argument("mode", choices=("autonomous", "event-driven"))
        if name == "forget":
            act.add_argument("--channel", help="one channel, as Slack names it (C...); left out, every channel")
        if name != "state":
            act.add_argument("--say", help="words for cat: what is next, or why it was woken")
            act.add_argument("--by", default="the operator", help="who is acting, as the group reads it")
    serve = sub.add_parser("serve", help="run the service")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8792)
    serve.add_argument("--workers", type=int, default=2)
    args = parser.parse_args(argv)
    if args.command == "copy-store":
        return _copy_store(args)
    if args.command == "operate":
        return _operate(args)
    if args.command == "dashboard":
        import json
        from pathlib import Path

        from .activity import snapshot

        Path(args.to).write_text(snapshot(json.loads(Path(args.data).read_text(encoding="utf-8"))), encoding="utf-8")
        print(f"cat-cat: wrote {args.to}")
        return 0
    try:
        return _serve(args)
    except config_module.ConfigError as err:
        print(f"cat-cat: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
