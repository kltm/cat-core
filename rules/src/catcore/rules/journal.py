"""The blackboard's log, one JSON object to a line, in the form cat, the
blackboard, and runners share (`catcore.contracts.log`).

This is for maintainers: it is not a surface, and the service never reads it
to decide anything. The raw input is kept with the entry that records its
arrival, so that a recorded stream can be run again against a later build.
Every step of handling one input carries that input's id.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from catcore.contracts import log

#: What stands in a line in place of an input that was removed.
REMOVED = {"removed": True}


class Journal:
    def __init__(self, path: Path | None) -> None:
        self._path = path
        self._lock = threading.Lock()
        #: The id the steps being written belong to: one input, or one round.
        self.trace = log.trace_id()
        #: The issues and comments whose input was removed. GitHub sends an
        #: event for the removal itself (a comment deleted, an issue's text
        #: replaced), and that event carries the text that was removed.
        self._forgotten: set[str] = set()
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)

    def begin(self, trace: str = "") -> None:
        """Start the steps of a new input."""
        self.trace = trace or log.trace_id()

    def write(self, step: str, *, request: dict[str, Any] | None = None, run_id: str | None = None,
              **fields: Any) -> dict[str, Any]:
        if "input" in fields and self._forgotten:
            held = json.dumps(fields["input"], default=str)
            if any(node_id in held for node_id in self._forgotten):
                fields["input"] = REMOVED
        entry = log.entry("blackboard", step, trace=self.trace, request=request, run_id=run_id, **fields)
        if self._path is not None:
            line = json.dumps(entry, sort_keys=True, default=str)
            with self._lock, self._path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        return entry

    def forget(self, node_id: str) -> int:
        """Clear the raw input from every line that holds this issue or
        comment, by its id; how many lines. For a removal: the line stays,
        and says that its input was removed. No later line keeps the input
        of an event that names it."""
        if not node_id:
            return 0
        self._forgotten.add(node_id)
        if self._path is None or not self._path.exists():
            return 0
        cleared = 0
        with self._lock:
            lines = self._path.read_text(encoding="utf-8").splitlines()
            kept: list[str] = []
            for line in lines:
                if node_id in line:
                    try:
                        entry = json.loads(line)
                    except ValueError:
                        entry = None
                    attributes = entry.get("attributes") if isinstance(entry, dict) else None
                    if isinstance(attributes, dict) and "input" in attributes and attributes["input"] != REMOVED:
                        attributes["input"] = REMOVED
                        line = json.dumps(entry, sort_keys=True, default=str)
                        cleared += 1
                kept.append(line)
            if cleared:
                partial = self._path.with_name(self._path.name + ".partial")
                partial.write_text("".join(line + "\n" for line in kept), encoding="utf-8")
                os.replace(partial, self._path)
        return cleared
