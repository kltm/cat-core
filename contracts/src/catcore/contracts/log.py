"""The log that cat, the blackboard, and runners share: one form for a line.

A line is one JSON object, a `LogEntry`: when, which of the three wrote it,
an id that is the same for every step of handling one input or of one run,
the step by its name, the request and run it concerns, and what the step has
to say. The names follow OpenTelemetry's model of a log record.

The log is for maintainers. It is not a surface, and nothing reads it to
decide anything.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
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
