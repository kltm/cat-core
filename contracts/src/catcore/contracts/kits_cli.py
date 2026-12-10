"""`cat-kits`: check a repository's kits, and write its index.

    cat-kits check DIR            # every kit under DIR/kits; exit 1 if one is not valid
    cat-kits index DIR            # the same, then write DIR/index.json

Run in a kit repository, by a person or by its own workflow. It reads
files on this machine and nothing else.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import kits


def read(root: Path) -> tuple[list[dict], list[str]]:
    """Each kit under `root/kits` as an index entry, and what is wrong, as lines."""
    entries, wrong = [], []
    home = root / kits.DIRECTORY
    for directory in sorted(p for p in home.iterdir() if p.is_dir()) if home.is_dir() else []:
        main = directory / kits.MAIN
        if not main.is_file():
            wrong.append(f"{directory.name}: no {kits.MAIN}")
            continue
        made, failed = kits.parse(main.read_text(errors="replace"), directory.name)
        if made is None:
            wrong += [f"{directory.name}: {one.check}" + (f" at {one.where}" if one.where else "") for one in failed]
            continue
        entries.append(kits.entry(made, f"{kits.DIRECTORY}/{directory.name}"))
    return entries, wrong


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cat-kits", description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=["check", "index"])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    entries, wrong = read(args.directory)
    for line in wrong:
        print(f"not valid  {line}", file=sys.stderr)
    print(f"{len(entries)} kit(s) valid, {len(wrong)} problem(s)")
    if wrong:
        return 1
    if args.what == "index":
        (args.directory / kits.INDEX).write_text(json.dumps(kits.index(entries), indent=2) + "\n")
        print(f"wrote {args.directory / kits.INDEX}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
