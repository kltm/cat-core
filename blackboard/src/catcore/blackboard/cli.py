"""`cat-ask`: make a typed input for the ledger.

    cat-ask brief --brief brief.yaml --text-file words.md > body.md

It prints the body to post as a comment on the request's issue: the words
for people, then the hidden marker. Posting is left to whatever the caller
posts with. The three commands that need no marker are plain lines in a
comment: `/go`, `/stop`, `/retry`.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from . import NotValid, compose


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cat-ask", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    brief = sub.add_parser("brief", help="the body of a comment that files a Brief")
    brief.add_argument("--brief", required=True, type=Path, help="the Brief, as YAML")
    brief.add_argument("--text-file", required=True, type=Path, help="the words for people")
    args = parser.parse_args(argv)

    try:
        body = compose("file_brief", args.text_file.read_text(), brief=yaml.safe_load(args.brief.read_text()))
    except NotValid as err:
        print(f"cat-ask: not valid: {err}", file=sys.stderr)
        return 1
    print(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
