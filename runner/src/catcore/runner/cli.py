"""`cat-runner`: the harness's command.

    cat-runner run --run-id r-0012-01        # do the run's work, to the verdict
    cat-runner start --run-id r-0012-01      # only report that the run started
    cat-runner stop-outside --run-id r-0012-01   # after a person's stop: stop the outside job the run left

It reads the repository from
GITHUB_REPOSITORY and the token from GITHUB_TOKEN, as a job on GitHub gives
them.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import status

#: Where a run whose work is done at an outside service leaves the job's
#: id while the job is under way, for the step that stops it. No key is in it.
OUTSIDE_JOB = Path(".cat-outside-job")


def _start(args: argparse.Namespace) -> int:
    repository = args.repository or os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    if not repository or not token:
        print("cat-runner: GITHUB_REPOSITORY and GITHUB_TOKEN are needed", file=sys.stderr)
        return 15
    record = status.started(args.run_id, args.runtime)
    if not status.publish(status.github_api(token), repository, record):
        print("cat-runner: the status record could not be written", file=sys.stderr)
        return 15
    print(f"cat-runner: run {args.run_id} reported that it started, in {repository}")
    return 0


def _model():
    """The model the job was given, from its environment; None when it was
    given none. The key is read here and passed on, and printed nowhere."""
    if not os.environ.get("CAT_MODEL_PROVIDER") or not os.environ.get("CAT_MODEL_KEY"):
        return None
    from catcore.contracts import model as contracts
    from catcore.model import ModelError, make

    try:
        settings = contracts.ModelSettings(
            provider=os.environ["CAT_MODEL_PROVIDER"],
            endpoint=os.environ.get("CAT_MODEL_ENDPOINT", ""),
            deployment=os.environ.get("CAT_MODEL_DEPLOYMENT", ""),
            api_version=os.environ.get("CAT_MODEL_API_VERSION", ""),
            key_secret="GIVEN_TO_THE_JOB",
        )
        return make(settings, os.environ["CAT_MODEL_KEY"])
    except (ValueError, ModelError):
        return None


def _run(args: argparse.Namespace) -> int:
    from .github import GitHubRepository
    from .harness import Run

    repository = args.repository or os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    if not repository or not token:
        print("cat-runner: GITHUB_REPOSITORY and GITHUB_TOKEN are needed", file=sys.stderr)
        return 15
    api = status.github_api(token)
    reached: dict[str, str] = {}

    def reach(at):
        """The outside service, with the key the job was given; None when it was given none."""
        from . import service

        key = os.environ.get("CAT_SERVICE_KEY", "").strip()
        if not key:
            return None
        reached.update(address=at.address, client_name=at.client_name or "")
        return service.http(at.address, key, at.client_name)

    def job_noted(job: str) -> None:
        """The outside job under way, by its id; with none, that it ended or was told to stop."""
        try:
            if job:
                OUTSIDE_JOB.write_text(json.dumps({"job": job, **reached}))
            else:
                OUTSIDE_JOB.unlink(missing_ok=True)
        except OSError:
            pass

    search = {}
    if os.environ.get("CAT_SEARCH_PROVIDER") == "tavily" and os.environ.get("CAT_SEARCH_KEY", "").strip():
        # The run was given a web search: the key is passed on to the one call that uses it.
        import functools

        from . import finders

        search = {"find": functools.partial(finders.find, post=finders.poster(os.environ["CAT_SEARCH_KEY"].strip())),
                  "searches_the_web": True}
    code = Run(
        run_id=args.run_id,
        repository=GitHubRepository(api, repository),
        publish=lambda record: status.publish(api, repository, record),
        asked=_model(),
        reach=reach,
        job_noted=job_noted,
        **search,
    ).go()
    print(f"cat-runner: run {args.run_id} ended with exit code {code}")
    return code


#: Where the blackboard says, in the run's repository, that a person stopped the run.
def stopped_path(run_id: str) -> str:
    return f"blackboard/{run_id}/stopped"


def _stop_outside(args: argparse.Namespace) -> int:
    """Tell the outside service to stop the job this run left under way,
    when a person stopped the run. A run that was ended for any other
    reason (its time, a fault, a restart) leaves its job as it is: the run
    that follows asks after it. Always ends with 0: a job that could not
    be stopped is said, and is the service's to end."""
    from . import service

    try:
        left = json.loads(OUTSIDE_JOB.read_text())
    except (OSError, ValueError):
        print("cat-runner: no outside job was left under way")
        return 0
    if not _stopped_by_a_person(args):
        print("cat-runner: the run was not stopped by a person: its outside job is left as it is")
        return 0
    key = os.environ.get("CAT_SERVICE_KEY", "")
    if not key or not isinstance(left, dict) or not left.get("address"):
        print("cat-runner: an outside job was left, and there is no key to stop it with")
        return 0
    stopped = service.cancel(service.http(str(left["address"]), key, str(left.get("client_name") or "") or None),
                             str(left.get("job") or ""))
    print("cat-runner: the outside job was told to stop" if stopped
          else "cat-runner: the outside service did not take the stop (the job may have ended already)")
    return 0


def _stopped_by_a_person(args: argparse.Namespace) -> bool:
    """Whether the blackboard recorded, in this run's repository, that a
    person stopped the run. False whenever that cannot be read."""
    from .github import GitHubRepository

    repository = args.repository or os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    if not repository or not token or not args.run_id:
        return False
    said = GitHubRepository(status.github_api(token), repository).read(stopped_path(args.run_id))
    return said is not None and said.decode("utf-8", errors="replace").strip() == args.run_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cat-runner")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="do the run's work, push its Result, and wait for the verdict")
    run.add_argument("--run-id", required=True)
    run.add_argument("--repository", help="owner/name (default: GITHUB_REPOSITORY)")
    run.set_defaults(fn=_run)
    stop = sub.add_parser("stop-outside", help="after a person's stop, stop the outside job the run left under way")
    stop.add_argument("--run-id", default="")
    stop.add_argument("--repository", help="owner/name (default: GITHUB_REPOSITORY)")
    stop.set_defaults(fn=_stop_outside)
    start = sub.add_parser("start", help="report that the run started")
    start.add_argument("--run-id", required=True)
    start.add_argument("--runtime", default="actions-job")
    start.add_argument("--repository", help="owner/name (default: GITHUB_REPOSITORY)")
    start.set_defaults(fn=_start)
    args = parser.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
