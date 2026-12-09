"""`cat-runner`: the harness's command.

    cat-runner run --run-id r-0012-01        # do the run's work, to the verdict
    cat-runner start --run-id r-0012-01      # only report that the run started

It reads the repository from
GITHUB_REPOSITORY and the token from GITHUB_TOKEN, as a job on GitHub gives
them.
"""
from __future__ import annotations

import argparse
import os
import sys

from . import status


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
    code = Run(
        run_id=args.run_id,
        repository=GitHubRepository(api, repository),
        publish=lambda record: status.publish(api, repository, record),
        asked=_model(),
    ).go()
    print(f"cat-runner: run {args.run_id} ended with exit code {code}")
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cat-runner")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="do the run's work, push its Result, and wait for the verdict")
    run.add_argument("--run-id", required=True)
    run.add_argument("--repository", help="owner/name (default: GITHUB_REPOSITORY)")
    run.set_defaults(fn=_run)
    start = sub.add_parser("start", help="report that the run started")
    start.add_argument("--run-id", required=True)
    start.add_argument("--runtime", default="actions-job")
    start.add_argument("--repository", help="owner/name (default: GITHUB_REPOSITORY)")
    start.set_defaults(fn=_start)
    args = parser.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
