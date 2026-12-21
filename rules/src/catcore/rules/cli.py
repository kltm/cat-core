"""`cat-blackboard`: run the service, and try the few things it will rely on.

    cat-blackboard serve                      # receive webhooks and act on them
    cat-blackboard serve --observe            # record what arrives and enact nothing
    cat-blackboard listed                     # what the last start found had arrived while stopped
    cat-blackboard try dispatch NAME          # a new private repository, a dispatch after the wait
    cat-blackboard try revisions NODE_ID      # every text an edited comment has had
    cat-blackboard try given NAME             # a commit that holds bytes, read back, in a trial repository
    cat-blackboard try kit NAME               # a kit committed, listed, and read, in a trial repository
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Callable
from typing import Any

from . import classes
from . import config as config_module
from .blackboard import Blackboard
from .journal import Journal
from .launch import WORKFLOW_FILE, calling_workflow, dispatch_when_known
from .ledger import GitHubLedger
from .settled import Settled
from .trail import Trail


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
    conforms = plain = holds = supports = None
    if cfg.settings.model is not None and cfg.model_key:
        import functools

        from catcore.model import Counted, make

        from . import conformance, reading, support

        def counting(deployment: str, what: str) -> Callable[[int, int], None]:
            """What each of this service's model calls spent, in the journal.
            The blackboard has no turn to count against, so the call is the
            unit: one line each, and nothing sums them here."""
            def spent(tokens_in: int, tokens_out: int) -> None:
                journal.write("asked", deployment=deployment, of=what,
                              tokens_in=tokens_in, tokens_out=tokens_out)
            return spent

        def counted(settings: Any, what: str, **how: Any) -> Any:
            return Counted(make(settings, cfg.model_key, **how), counting(settings.deployment, what))

        conforms = functools.partial(conformance.reading, counted(cfg.settings.model, "a result", timeout_s=120, retries=1))
        plain = functools.partial(reading.read, counted(cfg.settings.model, "a comment", timeout_s=120, retries=1))
        holds = functools.partial(reading.holds, counted(cfg.settings.model, "a directive", timeout_s=120, retries=1))
        # Whether a receipt's quotation bears out its claim is asked of a
        # cheaper deployment where the settings name one: it is a reading of
        # two short texts, not of the work.
        named = getattr(cfg.settings.model, "small", None)
        if named:
            smaller = cfg.settings.model.model_copy(update={"deployment": named})
            supports = functools.partial(support.reading, counted(smaller, "a receipt", timeout_s=60, retries=1))
    if cfg.directive is not None and holds is None:
        raise config_module.ConfigError("the settings name a hazard directive and no model to read texts against it")

    # One blackboard per installation: its own copy of the replies is a file,
    # and a file is not re-read the way the ledger was. Serving goes on —
    # through step 4 the comments are still the source, so a second service
    # is no worse than it was before the copy existed — but it is said here,
    # where whoever reads the journal will find it.
    if not args.observe and (held := Trail(cfg.trail).claim()):
        journal.write("trail-held-by-another", pid=held)

    def board(ledger: GitHubLedger) -> Blackboard:
        def reload() -> dict:
            return classes.load(ledger, organization)

        return Blackboard(ledger, cfg.settings, reload(), reload=reload, note=journal.write,
                          settled=Settled(cfg.state), trail=Trail(cfg.trail), spending_path=cfg.spending,
                          conformance=conforms, forget=journal.forget, reads=plain,
                          directive=cfg.directive, directive_holds=holds, supports=supports)

    app = create_app(
        webhook_secret=cfg.webhook_secret,
        webhook_path=cfg.webhook_path,
        ledger_factory=lambda: _ledger(cfg),
        journal=journal,
        look_back_s=cfg.settings.look_back_s,
        board_factory=None if args.observe else board,  # type: ignore[arg-type]
        release=cfg.settings.core.tag,
        credentials=cfg.credentials,
        settings_sha256=cfg.settings_sha256,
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


def _try_mark(args: argparse.Namespace) -> int:
    """Mark a comment as read, and read the mark back: whether the App may
    leave the quiet mark an input that asked for nothing gets."""
    cfg = config_module.load(args.config)
    ledger = _ledger(cfg)

    def marked() -> bool:
        return next(c.acknowledged for c in ledger.issue(args.issue).comments if c.node_id == args.node_id)

    print(f"before: marked={marked()}")
    ledger.acknowledge(args.node_id)
    print(f"after: marked={marked()}")
    return 0


def _try_read(args: argparse.Namespace) -> int:
    """Ask the installation's model what a comment in plain words asks for,
    and print the reading. Nothing is written anywhere."""
    import json

    from catcore.model import make

    from . import reading

    cfg = config_module.load(args.config)
    if cfg.settings.model is None or not cfg.model_key:
        print("the installation has no model, or no key for it", file=sys.stderr)
        return 2
    asked = make(cfg.settings.model, cfg.model_key, timeout_s=120, retries=1)
    no_run = args.state in ("filed", "briefed")
    ended = "in progress" if args.state in ("launching", "running") else args.state
    shown = {
        "where": args.where,
        "earlier_comments": [],
        "comment": args.text,
        "quoted_in_the_comment": "",
        "rule_about_hazardous_content": cfg.directive.for_blackboard if cfg.directive is not None else None,
        "request": {"state": args.state, "has_a_brief": args.state != "filed",
                    "current_run": None if no_run else "r-0001-01",
                    "runs": [] if no_run else [{"run": "r-0001-01", "ended": ended}]},
    }
    made, removal = reading.unwrap(reading.read(asked, shown, source="IC_try"))
    print(json.dumps(json.loads(made.model_dump_json(exclude_none=True)), indent=1))
    if removal:
        print("(the comment also asked, in plain words, for a removal)")
    return 0


def _try_rewrite(args: argparse.Namespace) -> int:
    """In a repository made for trying things: commit a directory, commit
    again on top of it, take the directory out of the history, and say what
    GitHub then holds. The branch is moved; this is not undone."""
    cfg = config_module.load(args.config)
    ledger = _ledger(cfg)
    repository = f"{cfg.settings.organization}/{args.name}"
    directory = f"trial-{int(time.time())}"
    kept = ledger.head(repository)
    first = ledger.commit(repository, {f"{directory}/one.txt": "one\n", f"{directory}/deep/two.txt": "two\n"},
                          "A trial: a directory to take out")
    second = ledger.commit(repository, {"trial-kept.txt": f"after {directory}\n"}, "A trial: a commit on top")
    replaced = ledger.plan_rewrite(repository, [directory + "/"])
    print(f"planned, nothing moved: head is still {ledger.head(repository) == second}")
    for old, new in replaced.items():
        print(f"  {old} -> {new}")
    if second in replaced:
        ledger.move_branch(repository, replaced[second])
    head = ledger.head(repository)
    checks = {
        "both trial commits were replaced, and no earlier one": sorted(replaced) == sorted([first, second]),
        "the branch ends at the replacement of its old head": head == replaced.get(second),
        "the directory is not at the new head": ledger.names(repository, directory) == []
        and ledger.read(repository, f"{directory}/one.txt") is None,
        "it is in no commit of the new branch": ledger.first_commit(repository, f"{directory}/one.txt") is None,
        "the file committed on top is still there": ledger.read(repository, "trial-kept.txt") is not None,
        "the commit before the trial is unchanged": ledger.commit_exists(repository, kept)
        and ledger.first_commit(repository, ".github/workflows/run.yml") is not None,
        "the old head is still readable by its id": ledger.commit_exists(repository, second),
        "planning again finds nothing to replace": ledger.plan_rewrite(repository, [directory + "/"]) == {},
    }
    for what, held in checks.items():
        print(f"{'ok  ' if held else 'NOT '} {what}")
    return 0 if all(checks.values()) else 1


def _try_given(args: argparse.Namespace) -> int:
    """In a repository made for trying things: one commit that holds a
    text, bytes that are no text, and a file past a megabyte; then each
    read back at that commit. What keeping a given file relies on."""
    import hashlib

    cfg = config_module.load(args.config)
    ledger = _ledger(cfg)
    repository = f"{cfg.settings.organization}/{args.name}"
    directory = f"trial-given-{int(time.time())}"
    files: dict[str, str | bytes] = {
        f"{directory}/text.md": "A line of text.\n",
        f"{directory}/bytes.bin": bytes(range(256)) * 4,
        f"{directory}/large.bin": hashlib.sha256(directory.encode()).digest() * 40_000,
    }
    commit = ledger.commit(repository, files, "A trial: a text, bytes, and a file past a megabyte")
    checks = {}
    for path, content in files.items():
        wanted = content.encode() if isinstance(content, str) else content
        checks[f"{path.rsplit('/', 1)[-1]} reads back byte for byte at the commit ({len(wanted):,} bytes)"] = (
            ledger.read(repository, path, commit) == wanted)
        checks[f"{path.rsplit('/', 1)[-1]} has its size without being read"] = (
            ledger.size(repository, path, commit) == len(wanted))
    checks["a path that is not there reads as nothing"] = ledger.read(repository, f"{directory}/none", commit) is None
    checks["a repository that is not there is said not to be"] = not ledger.repository_exists(repository + "-no-such")
    for what, held in checks.items():
        print(f"{'ok  ' if held else 'NOT '} {what}")
    return 0 if all(checks.values()) else 1


def _try_kit(args: argparse.Namespace) -> int:
    """In a repository made for trying things: commit a kit of three files,
    one of them bytes, then list it and read it at that commit, as a launch
    does. What rendering a kit relies on."""
    from catcore.blackboard import kits as kept

    cfg = config_module.load(args.config)
    ledger = _ledger(cfg)
    repository = f"{cfg.settings.organization}/{args.name}"
    name = f"trial-kit-{int(time.time())}"
    main = f"---\nname: {name}\ndescription: A kit made to try how one is read. Nothing of substance.\n---\n\nA line.\n"
    files: dict[str, str | bytes] = {f"kits/{name}/SKILL.md": main, f"kits/{name}/references/more.md": "More.\n",
                                     f"kits/{name}/assets/mark.bin": bytes(range(256))}
    commit = ledger.commit(repository, files, "A trial: a kit")
    listed = ledger.files(repository, f"kits/{name}", commit)
    found, failed = kept.read(ledger, repository, name, commit=commit)
    checks = {
        "the kit's files are listed at the commit, each with its size": listed == {
            "SKILL.md": len(main.encode()), "references/more.md": 5, "assets/mark.bin": 256},
        "the kit is read as a kit": found is not None and failed == [] and found.kit.name == name,
        "every file is read byte for byte": found is not None and found.files.get("assets/mark.bin") == bytes(range(256))
        and found.files.get("SKILL.md") == main.encode(),
        "a kit that is not there is said not to be": kept.read(ledger, repository, "no-such-kit")[1][0].check
        == "kit.not-found",
        "a directory that is not there lists nothing": ledger.files(repository, "kits/no-such-kit", commit) == {},
        "the kit is among those found in the repository": name in [one["name"] for one in kept.find(ledger, [repository])],
    }
    for what, held in checks.items():
        print(f"{'ok  ' if held else 'NOT '} {what}")
    return 0 if all(checks.values()) else 1


def _forget(args: argparse.Namespace) -> int:
    """Clear from the service's log the raw input of every line that names
    an issue or a comment. For a removal's leftovers. Run it while the
    service is stopped: the log is rewritten as a whole."""
    cfg = config_module.load(args.config)
    cleared = Journal(cfg.journal).forget(args.node_id)
    print(f"{cleared} line(s) cleared")
    return 0


def _measure(args: argparse.Namespace) -> int:
    """How long each step took on the ledger's issues, and what each run
    cost in Actions time."""
    from datetime import UTC, datetime, timedelta

    from . import measure
    from .view import read

    cfg = config_module.load(args.config)
    ledger = _ledger(cfg)
    own = ledger.own_login()
    since = datetime.now(UTC) - timedelta(days=args.days)
    measured: list[tuple[str, float]] = []
    jobs: list[measure.Job] = []
    for number in ledger.changed(since):
        view = read(ledger.issue(number), own)
        measured += measure.steps(ledger, view)
        repository = f"{cfg.settings.organization}/r-{number:04d}"
        if view.runs and ledger.repository_exists(repository):
            jobs += measure.jobs(ledger, repository)
    print(f"{'step':56} {'n':>3} {'median s':>9} {'longest s':>10}")
    for name, count, median, longest in sorted(measure.table(measured)):
        print(f"{name:56} {count:>3} {median:>9.0f} {longest:>10.0f}")
    print()
    print(f"{'run':14} {'ended':10} {'seconds':>8} {'whole min':>10} {'GitHub bills':>13}")
    for job in jobs:
        billed = "-" if job.billed_minutes is None else str(job.billed_minutes)
        print(f"{job.run_id:14} {job.conclusion:10} {job.seconds:>8.0f} {math.ceil(job.seconds / 60):>10} {billed:>13}")
    whole = sum(math.ceil(job.seconds / 60) for job in jobs)
    print(f"{len(jobs)} run(s); {whole} minute(s) with each run rounded up to a whole minute")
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

    forget = sub.add_parser("forget", help="clear an issue's or a comment's text from the service's log")
    forget.add_argument("node_id")
    forget.set_defaults(fn=_forget)

    measured = sub.add_parser("measure", help="how long each step took, and the Actions time each run used")
    measured.add_argument("--days", type=int, default=7, help="issues changed in this many days")
    measured.set_defaults(fn=_measure)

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
    mark = tries.add_parser("mark", help="mark a comment as read, and read the mark back")
    mark.add_argument("issue", type=int)
    mark.add_argument("node_id")
    mark.set_defaults(fn=_try_mark)
    read = tries.add_parser("read", help="ask the model what a comment in plain words asks for")
    read.add_argument("text")
    read.add_argument("--state", default="briefed")
    read.add_argument("--where", default="a request", choices=["a request", "an incident"])
    read.set_defaults(fn=_try_read)
    rewrite = tries.add_parser("rewrite", help="take a directory out of a trial repository's history")
    rewrite.add_argument("name")
    rewrite.set_defaults(fn=_try_rewrite)
    kit = tries.add_parser("kit", help="commit a kit to a trial repository, and list and read it as a launch does")
    kit.add_argument("name")
    kit.set_defaults(fn=_try_kit)
    given = tries.add_parser("given", help="commit a text, bytes, and a large file to a trial repository, and read each")
    given.add_argument("name")
    given.set_defaults(fn=_try_given)

    args = parser.parse_args(argv)
    try:
        return args.fn(args)
    except config_module.ConfigError as err:
        print(f"cat-blackboard: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
