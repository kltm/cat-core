"""`cat-validate`: check files against the contracts.

    cat-validate result.yaml                 # prints the failed checks; exit 1 if any
    cat-validate --kind Brief brief.yaml
    cat-validate --json result.yaml

A runner uses this as its tool for checking a draft Result before it pushes.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .validator import validate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cat-validate", description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--kind", help="the class every file must be")
    parser.add_argument("--json", action="store_true", help="print one JSON object per file")
    args = parser.parse_args(argv)

    failed_any = False
    for path in args.files:
        try:
            text = path.read_bytes()
        except OSError:
            print(f"{path}: cannot be read", file=sys.stderr)
            failed_any = True
            continue
        report = validate(text, kind=args.kind)
        failed_any = failed_any or not report.ok
        if args.json:
            print(json.dumps({"file": str(path), **report.as_dict()}))
            continue
        print(f"{path}: {report.kind or 'unknown'}: {'ok' if report.ok else 'FAILED'}")
        for item in sorted(report.failed):
            print(f"  failed    {item.check}" + (f"  at {item.where}" if item.where else ""))
        for name in sorted(report.not_run):
            print(f"  not run   {name}")
    return 1 if failed_any else 0


if __name__ == "__main__":
    sys.exit(main())
