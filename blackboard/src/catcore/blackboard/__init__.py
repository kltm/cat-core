"""The blackboard's API, from the caller's side.

Everything asked of the blackboard is written on the ledger. A typed input
is ordinary text for people followed by a hidden marker that names the
operation and carries its structure; this package makes that text, checked
before it is written, so that a caller learns of a failed check at once and
not from the blackboard's refusal.

    from catcore.blackboard import compose
    body = compose("file_brief", "Here is the Brief for this request.", brief=brief)

`catcore.blackboard.client.Client` writes these as the caller's account and
reads the blackboard's answers; `ledger` is the one adapter to the store.
"""
from __future__ import annotations

from typing import Any

from catcore.contracts import CONTRACT_VERSION, Failed, markers, validate


class NotValid(ValueError):
    """The input fails checks; `failed` names them."""

    def __init__(self, failed: list[Failed]) -> None:
        super().__init__(", ".join(f"{f.check} at {f.where}" if f.where else f.check for f in failed))
        self.failed = failed


def compose(operation: str, text: str, **carried: Any) -> str:
    """The body of an issue or a comment: the text, then the marker. Raises
    NotValid when the input would be refused for its form."""
    ask = {"kind": "Ask", "contract_version": CONTRACT_VERSION, "operation": operation,
           **{name: value for name, value in carried.items() if value is not None}}
    report = validate(ask, kind="Ask")
    failed = list(report.failed)
    for name in ("brief", "request", "known", "decision", "synthesis", "running", "change"):
        if name in ask and not failed:
            # The checks a Brief, a Request, or a record of what is known not to be so has in its own right.
            failed += validate(ask[name], kind=name.capitalize()).failed
    if failed:
        raise NotValid(sorted(set(failed)))
    return text.rstrip() + "\n\n" + markers.encode(markers.ASK, ask)
