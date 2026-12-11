"""What each part of an installation is built from.

A release changes some parts and not others. This is the one list of which
files belong to which part; `tests/what_changed.py` prints it for two tags,
and `cat-install update` uses it to say which services a release actually
changes, so that one whose code is the same can be left as it is.
"""
from __future__ import annotations

import subprocess

#: Each part, and the directories or files it is built from.
PARTS: dict[str, tuple[str, ...]] = {
    "the blackboard's service": ("contracts/", "model/", "blackboard/", "rules/"),
    "cat's service": ("contracts/", "model/", "blackboard/", "cat/"),
    "the runner image": ("contracts/", "model/", "runner/", "uv.lock"),
    "the installer, and what setup writes": ("install/", "skeleton/", "forms/"),
    "the workflow a run's job calls": (".github/workflows/runner.yml",),
    "the machines workflow": (".github/workflows/machines.yml",),
    "the workflow that runs a product's tests again": (".github/workflows/replay.yml",),
}
#: What is not part of anything that runs.
ASIDE = ("/tests/", "docs/", "operations/", "tests/", "README", "CLAUDE.md")


def changed(first: str, second: str, cwd: str | None = None) -> list[str]:
    """The files that differ between two commits or tags of a clone."""
    done = subprocess.run(["git", "diff", "--name-only", first, second],
                          check=True, capture_output=True, text=True, cwd=cwd)
    return [name for name in done.stdout.splitlines()
            if name and not name.startswith(ASIDE[1:]) and ASIDE[0] not in f"/{name}"]


def parts(names: list[str]) -> dict[str, list[str]]:
    """The files of each part, among those given."""
    return {part: [name for name in names if name.startswith(of)] for part, of in PARTS.items()}


def between(first: str, second: str, cwd: str | None = None) -> dict[str, list[str]] | None:
    """Which parts a release changes, or None when the two cannot be
    compared here (a tag this clone does not have, or no clone at all)."""
    try:
        return parts(changed(first, second, cwd))
    except (OSError, subprocess.CalledProcessError):
        return None
