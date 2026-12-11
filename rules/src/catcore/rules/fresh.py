"""One reading of an issue serves one handling.

Handling one input reads its issue several times over: to check the rules,
to look the input up, to write a reply that takes the next number. Each
reading is a call to GitHub that takes about a second, and between two
writes of the blackboard's own they all return the same thing. So within
one handling an issue is read once and read again only after the blackboard
has written something. Nothing is kept from one handling to the next:
people write on issues too.
"""
from __future__ import annotations

from typing import Any, Self

from .ledger import Issue, Ledger

#: The adapter's calls that change nothing.
READS = frozenset({
    "own_login", "issue", "in_progress", "changed", "changed_at", "repository_exists", "read", "size", "head",
    "names", "runs", "default_branch", "revisions", "label_changes", "incidents", "tag_commit", "commit_exists",
    "first_commit", "last_commit", "commit_time", "run_timing", "changed_since", "pushed_since", "search",
    "left_by", "open_issues", "labelled",
})


class Fresh:
    """A ledger whose issues are read once in a handling, and again after
    each write."""

    def __init__(self, ledger: Ledger) -> None:
        self._ledger = ledger
        self._issues: dict[int, Issue] = {}
        self._depth = 0
        #: How many times the blackboard has written, for telling a pass
        #: that changed nothing.
        self.writes = 0

    def __enter__(self) -> Self:
        self._depth += 1
        return self

    def __exit__(self, *_: object) -> None:
        self._depth -= 1
        if self._depth == 0:
            self._issues.clear()

    def issue(self, number: int) -> Issue:
        if self._depth == 0:
            return self._ledger.issue(number)
        if number not in self._issues:
            self._issues[number] = self._ledger.issue(number)
        return self._issues[number]

    def __getattr__(self, name: str) -> Any:
        target = getattr(self._ledger, name)
        if name in READS or not callable(target):
            return target

        def write(*args: Any, **kwargs: Any) -> Any:
            self._issues.clear()
            self.writes += 1
            return target(*args, **kwargs)

        return write
