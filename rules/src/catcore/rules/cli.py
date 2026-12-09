"""`cat-blackboard`: run the service, and try the few things it will rely on.

    cat-blackboard serve                      # receive webhooks and act on them
    cat-blackboard serve --observe            # record what arrives and enact nothing
    cat-blackboard listed                     # what the last start found had arrived while stopped
    cat-blackboard try dispatch NAME          # a new private repository, a dispatch after the wait
    cat-blackboard try revisions NODE_ID      # every text an edited comment has had
"""
from __future__ import annotations

import argparse
import json
import sys
import time

from . import classes
from . import config as config_module
from .blackboard import Blackboard
from .journal import Journal
from .launch import WORKFLOW_FILE, calling_workflow, dispatch_when_known
from .ledger import GitHubLedger


def _ledger(cfg: config_module.Config) -> GitHubLedger:
    return GitHubLedger(
        app_id=cfg.app_id,
        private_key=cfg.private_key,
        organization=cfg.settings.organization,
        ledger=cfg.settings.ledger,
    )


def _serve(args: argparse.Namespace) -> int:
    import uvicorn

    from .service import create_app

    cfg = config_module.load(args.config)
    organization = cfg.settings.organization
    journal = Journal(cfg.journal)
    reads = None
    if cfg.settings.model is not None and cfg.model_key:
        from catcore.model import make

        from . import conformance

        asked = make(cfg.settings.model, cfg.model_key, timeout_s=120, retries=1)

        def reads(brief, result):
            return conformance.reading(asked, brief, result)

    def board(ledger: GitHubLedger) -> Blackboard:
        def reload() -> dict:
            return classes.load(ledger, organization)

        return Blackboard(ledger, cfg.settings, reload(), reload=reload, note=journal.write,
                          conformance=reads, forget=journal.forget)

    app = create_app(
        webhook_secret=cfg.webhook_secret,
        webhook_path=cfg.webhook_path,
        ledger_factory=lambda: _ledger(cfg),
        journal=journal,
        look_back_s=cfg.settings.look_back_s,
        board_factory=None if args.observe else board,  # type: ignore[arg-type]
    )
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


def _listed(args: argparse.Namespace) -> int:
    cfg = config_module.load(args.config)
    last: list[dict] = []
    try:
        lines = cfg.journal.read_text().splitlines()
    except OSError:
        print(f"{cfg.journal}: cannot be read", file=sys.stderr)
        return 1
    for line in lines:
        entry = json.loads(line)
        step = entry.get("body") or entry.get("step")
        if step == "started":
            last = []
        elif step == "found-on-start":
            last.append((entry.get("attributes") or entry)["arrival"])
    for arrival in last:
        own = "  (own)" if arrival["own"] else ""
        print(f"{arrival['at']}  {arrival['repository']}  {arrival['event']}"
              f" {arrival['action']}  {arrival['subject']}  by {arrival['sender']}{own}")
    print(f"{len(last)} found on the last start")
    return 0


def _try_dispatch(args: argparse.Namespace) -> int:
    cfg = config_module.load(args.config)
    core = cfg.settings.core
    if not core.image_digest:
        print("settings.yaml names no image digest (core.image_digest)", file=sys.stderr)
        return 1
    ledger = _ledger(cfg)
    began = time.monotonic()
    repository = ledger.create_repository(args.name)
    workflow = calling_workflow(
        owner=core.owner,
        repository=core.repository,
        ref=args.ref or core.tag,
        # A registry's names are lower case, whatever the account's is.
        image=f"ghcr.io/{core.owner}/{core.repository}-runner".lower() + f"@{core.image_digest}",
    )
    commit = ledger.write_file(
        repository, f".github/workflows/{WORKFLOW_FILE}", workflow, "The run's workflow"
    )
    committed = time.monotonic()
    branch = ledger.default_branch(repository)
    attempts = dispatch_when_known(ledger, repository, WORKFLOW_FILE, branch, {"run_id": args.run_id})
    print(json.dumps({
        "repository": repository,
        "first_commit": commit,
        "branch": branch,
        "dispatch_attempts": attempts,
        "seconds_from_commit_to_accepted": round(time.monotonic() - committed, 1),
        "seconds_in_all": round(time.monotonic() - began, 1),
    }, indent=2))
    return 0


def _try_revisions(args: argparse.Namespace) -> int:
    cfg = config_module.load(args.config)
    revisions = _ledger(cfg).revisions(args.node_id)
    for revision in revisions:
        print(f"--- as written {revision.edited_at} by {revision.editor}:")
        print(revision.text)
    print(f"{len(revisions)} text(s), newest first")
    return 0


def _try_hide(args: argparse.Namespace) -> int:
    """Collapse a comment, read it back, and show it again: whether the
    App may do what containment asks of it."""
    cfg = config_module.load(args.config)
    ledger = _ledger(cfg)

    def hidden() -> bool:
        issue = ledger.issue(args.issue)
        return next(c.hidden for c in issue.comments if c.node_id == args.node_id)

    print(f"before: collapsed={hidden()}")
    ledger.hide(args.node_id)
    print(f"after hide: collapsed={hidden()}")
    ledger.show(args.node_id)
    print(f"after show: collapsed={hidden()}")
    return 0


def _try_rewrite(args: argparse.Namespace) -> int:
    """Take a directory out of a repository's history, and say what was
    replaced. For a repository made for trying things: this is not undone."""
    cfg = config_module.load(args.config)
    ledger = _ledger(cfg)
    repository = f"{cfg.settings.organization}/{args.name}"
    before = ledger.head(repository)
    replaced = ledger.plan_rewrite(repository, [args.directory.rstrip("/") + "/"])
    for old, new in replaced.items():
        print(f"{old} -> {new}")
    if before in replaced:
        ledger.move_branch(repository, replaced[before])
    print(f"head: {before} -> {ledger.head(repository)}; {len(replaced)} commit(s) replaced")
    print(f"the directory at head: {ledger.names(repository, args.directory) or 'not there'}")
    print(f"the old head is still reachable by its id: {ledger.commit_exists(repository, before)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cat-blackboard")
    parser.add_argument("--config", help="the directory of settings and credentials")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="receive webhooks and act on them")
    serve.add_argument("--observe", action="store_true", help="record what arrives and enact nothing")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8791)
    serve.set_defaults(fn=_serve)

    listed = sub.add_parser("listed", help="what the last start found had arrived while stopped")
    listed.set_defaults(fn=_listed)

    attempt = sub.add_parser("try", help="try one thing the service will rely on")
    tries = attempt.add_subparsers(dest="what", required=True)
    dispatch = tries.add_parser("dispatch", help="a new private repository, a dispatch after the wait")
    dispatch.add_argument("name")
    dispatch.add_argument("--run-id", default="r-try-01")
    dispatch.add_argument("--ref", help="the commit or tag of cat-core to call (default: the release tag)")
    dispatch.set_defaults(fn=_try_dispatch)
    revisions = tries.add_parser("revisions", help="the earlier texts of an edited comment")
    revisions.add_argument("node_id")
    revisions.set_defaults(fn=_try_revisions)
    hide = tries.add_parser("hide", help="collapse a comment and show it again")
    hide.add_argument("issue", type=int)
    hide.add_argument("node_id")
    hide.set_defaults(fn=_try_hide)
    rewrite = tries.add_parser("rewrite", help="take a directory out of a trial repository's history")
    rewrite.add_argument("name")
    rewrite.add_argument("directory")
    rewrite.set_defaults(fn=_try_rewrite)

    args = parser.parse_args(argv)
    try:
        return args.fn(args)
    except config_module.ConfigError as err:
        print(f"cat-blackboard: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
