"""Kits as they are kept: read from the repositories an installation lists.

A kit is a directory under `kits/` in such a repository (the format is
`catcore.contracts.kits`). The blackboard reads one at a commit, to place
it in a request's repository for a run; cat reads a repository's index, to
choose among them.
"""
from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from catcore.contracts import Failed, kits, validate

from .ledger import Ledger

#: The most a kit may hold: files, and bytes in all.
MAX_FILES = 40
MAX_BYTES = 400_000


@dataclass(frozen=True)
class Found:
    """A kit as read at one commit: where it is, and every file of it."""

    kit: kits.Kit
    #: Absent for a kit that is kept in no repository (one the blackboard writes).
    repository: str | None
    commit: str | None
    path: str | None
    #: Each file by its path within the kit's directory.
    files: dict[str, bytes] = field(default_factory=dict)


def read(ledger: Ledger, repository: str, name: str, *, commit: str | None = None,
         path: str | None = None) -> tuple[Found | None, list[Failed]]:
    """One kit, at the commit named or the repository's newest. None, with
    what is wrong, when it is not there, is too large, or is not a kit."""
    if not ledger.repository_exists(repository):
        return None, [Failed("kit.not-found")]
    commit = commit or ledger.head(repository)
    directory = (path or f"{kits.DIRECTORY}/{name}").strip("/")
    listed = ledger.files(repository, directory, commit)
    if kits.MAIN not in listed:
        return None, [Failed("kit.not-found")]
    if len(listed) > MAX_FILES or sum(listed.values()) > MAX_BYTES:
        return None, [Failed("kit.too-large")]
    files: dict[str, bytes] = {}
    for one in sorted(listed):
        content = ledger.read(repository, f"{directory}/{one}", commit)
        if content is None:
            return None, [Failed("kit.not-found")]
        files[one] = content
    made, failed = kits.parse(files[kits.MAIN].decode("utf-8", errors="replace"), directory.rsplit("/", 1)[-1])
    if made is None:
        return None, failed
    if made.name != name:
        return None, [Failed("kit.name-not-as-asked")]
    return Found(kit=made, repository=repository, commit=commit, path=directory, files=files), []


def find(ledger: Ledger, repositories: Sequence[str]) -> list[dict[str, Any]]:
    """The kits of each repository, as its index lists them, each with its
    repository. A repository with no valid index is read kit by kit."""
    out: list[dict[str, Any]] = []
    for repository in repositories:
        if not ledger.repository_exists(repository):
            continue
        entries = _indexed(ledger, repository)
        if entries is None:
            entries = []
            names = sorted({one.split("/", 1)[0] for one in ledger.files(repository, kits.DIRECTORY)
                            if one.endswith(f"/{kits.MAIN}") and one.count("/") == 1})
            for name in names:
                raw = ledger.read(repository, f"{kits.DIRECTORY}/{name}/{kits.MAIN}")
                made, _ = kits.parse(raw.decode("utf-8", errors="replace") if raw else "", name)
                if made is not None:
                    entries.append(kits.entry(made, f"{kits.DIRECTORY}/{name}"))
        out += [{**one, "repository": repository} for one in entries]
    return out


def _indexed(ledger: Ledger, repository: str) -> list[dict[str, Any]] | None:
    raw = ledger.read(repository, kits.INDEX)
    if raw is None:
        return None
    try:
        made = json.loads(raw)
    except ValueError:
        return None
    if not validate(made, kind="KitIndex").ok:
        return None
    return list(made["kits"])
