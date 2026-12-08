"""`cat-runner`: the harness's command.

    cat-runner start --run-id r-0012-01      # report that the run started

In this first form that is all it does. It reads the repository from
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cat-runner")
    sub = parser.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start", help="report that the run started")
    start.add_argument("--run-id", required=True)
    start.add_argument("--runtime", default="actions-job")
    start.add_argument("--repository", help="owner/name (default: GITHUB_REPOSITORY)")
    start.set_defaults(fn=_start)
    args = parser.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
