"""The log that cat, the blackboard, and runners share: one form for a line.

A line is one JSON object, a `LogEntry`: when, which of the three wrote it,
an id that is the same for every step of handling one input or of one run,
the step by its name, the request and run it concerns, and what the step has
to say. The names follow OpenTelemetry's model of a log record.

The log is for maintainers. It is not a surface, and nothing reads it to
decide anything.
"""
from __future__ import annotations

import json
import os
import threading
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .validator import CONTRACT_VERSION


def trace_id() -> str:
    """A new id for the steps of one input."""
    return uuid.uuid4().hex


def entry(
    service: str,
    body: str,
    *,
    trace: str,
    request: dict[str, Any] | None = None,
    run_id: str | None = None,
    **attributes: Any,
) -> dict[str, Any]:
    """One line of the log, as a mapping ready to be written as JSON."""
    made: dict[str, Any] = {
        "kind": "LogEntry",
        "contract_version": CONTRACT_VERSION,
        "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "service": service,
        "trace_id": trace,
        "body": body,
    }
    if request is not None:
        made["request"] = request
    if run_id is not None:
        made["run_id"] = run_id
    if attributes:
        made["attributes"] = attributes
    return made



#: What stands in a line in place of an input that was removed.
REMOVED = {"removed": True}


#: The id each log's steps belong to, where they are being written. Each
#: thread has its own, since a service may handle two inputs at once, and a
#: thread starts with none. It is kept in a context and not in the thread
#: itself because an agent framework calls a turn's tools from a thread of
#: its own, into which it carries the context of the turn that asked: the
#: steps of one turn then share an id whichever thread wrote them.
_TRACES: ContextVar[dict[object, str]] = ContextVar("catcore-log-traces", default={})  # noqa: B039 -- never changed in place


class Log:
    """The log of one of the three services, written a line at a time to a
    file on its host. `service` says which: cat, blackboard, or runner."""

    def __init__(self, path: Path | None, service: str) -> None:
        self._path = path
        self._service = service
        self._lock = threading.Lock()
        #: This log's place among the ids the steps being written belong to
        #: (`_TRACES`): one input, or one round.
        self._key = object()
        #: The issues and comments whose input was removed. GitHub sends an
        #: event for the removal itself (a comment deleted, an issue's text
        #: replaced), and that event carries the text that was removed.
        self._forgotten: set[str] = set()
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)

    @property
    def trace(self) -> str:
        found = _TRACES.get().get(self._key)
        if found is None:
            found = trace_id()
            _TRACES.set({**_TRACES.get(), self._key: found})
        return found

    def begin(self, trace: str = "") -> None:
        """Start the steps of a new input, in the thread that handles it."""
        _TRACES.set({**_TRACES.get(), self._key: trace or trace_id()})

    def write(self, step: str, *, request: dict[str, Any] | None = None, run_id: str | None = None,
              **fields: Any) -> dict[str, Any]:
        if "input" in fields and self._forgotten:
            held = json.dumps(fields["input"], default=str)
            if any(node_id in held for node_id in self._forgotten):
                fields["input"] = REMOVED
        made = entry(self._service, step, trace=self.trace, request=request, run_id=run_id, **fields)
        if self._path is not None:
            line = json.dumps(made, sort_keys=True, default=str)
            with self._lock, self._path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        return made

    def kept_in(self) -> list[Path]:
        """Every file this log is kept in: the one being written, and the
        ones a rotation has moved aside.

        A removal must reach all of them. The log of a service that has run
        for a while is rotated, and a rotated file holds the same raw inputs
        the current one does, so a `forget` that read only the current file
        would leave an input it says nothing keeps. A compressed one cannot
        be rewritten in place, which is why the rotation the installer writes
        does not compress."""
        if self._path is None:
            return []
        here = [self._path] if self._path.exists() else []
        return here + sorted(one for one in self._path.parent.glob(self._path.name + ".*")
                             if one.suffix not in (".partial", ".gz") and one.is_file())

    def forget(self, node_id: str) -> int:
        """Clear the raw input from every line that holds this issue or
        comment, by its id; how many lines. For a removal: the line stays,
        and says that its input was removed. No later line keeps the input
        of an event that names it."""
        if not node_id:
            return 0
        self._forgotten.add(node_id)
        cleared = 0
        with self._lock:
            for path in self.kept_in():
                cleared += self._forget_in(path, node_id)
        return cleared

    def _forget_in(self, path: Path, node_id: str) -> int:
        """Clear it from one of the files the log is kept in. The lock is
        already held."""
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return 0
        cleared = 0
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
            partial = path.with_name(path.name + ".partial")
            partial.write_text("".join(line + "\n" for line in kept), encoding="utf-8")
            os.replace(partial, path)
        return cleared
