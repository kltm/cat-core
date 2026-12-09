"""The blackboard's log, one JSON object to a line, in the form cat, the
blackboard, and runners share (`catcore.contracts.log`).

This is for maintainers: it is not a surface, and the service never reads it
to decide anything. The raw input is kept with the entry that records its
arrival, so that a recorded stream can be run again against a later build.
Every step of handling one input carries that input's id.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from catcore.contracts import log


class Journal:
    def __init__(self, path: Path | None) -> None:
        self._path = path
        self._lock = threading.Lock()
        #: The id the steps being written belong to: one input, or one round.
        self.trace = log.trace_id()
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)

    def begin(self, trace: str = "") -> None:
        """Start the steps of a new input."""
        self.trace = trace or log.trace_id()

    def write(self, step: str, *, request: dict[str, Any] | None = None, run_id: str | None = None,
              **fields: Any) -> dict[str, Any]:
        entry = log.entry("blackboard", step, trace=self.trace, request=request, run_id=run_id, **fields)
        if self._path is not None:
            line = json.dumps(entry, sort_keys=True, default=str)
            with self._lock, self._path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        return entry
