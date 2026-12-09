"""The blackboard's log, one JSON object to a line, in the form cat, the
blackboard, and runners share (`catcore.contracts.log`).

This is for maintainers: it is not a surface, and the service never reads it
to decide anything. The raw input is kept with the entry that records its
arrival, so that a recorded stream can be run again against a later build.
Every step of handling one input carries that input's id.
"""
from __future__ import annotations

from pathlib import Path

from catcore.contracts.log import REMOVED, Log

__all__ = ["REMOVED", "Journal"]


class Journal(Log):
    def __init__(self, path: Path | None) -> None:
        super().__init__(path, "blackboard")
