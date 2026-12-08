"""The service's record of what arrived, one JSON object to a line.

This is for maintainers: it is not a surface, and the service never reads it
to decide anything. The raw input is kept with its entry, so that a recorded
stream can be run again against a later build. The shared format of the log
(cat, the blackboard, runners) is fixed in the next slice; these lines are
its first form.
"""
from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class Journal:
    def __init__(self, path: Path | None) -> None:
        self._path = path
        self._lock = threading.Lock()
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, step: str, **fields: Any) -> dict[str, Any]:
        entry = {"time": datetime.now(UTC).isoformat(timespec="milliseconds"), "step": step}
        entry.update(fields)
        if self._path is not None:
            line = json.dumps(entry, sort_keys=True, default=str)
            with self._lock, self._path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        return entry
