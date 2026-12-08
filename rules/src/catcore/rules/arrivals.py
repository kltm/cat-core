"""An arrival: one thing that happened on GitHub, as the service first sees it."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

#: The form of GitHub's id for a delivery. Anything else is not kept.
_DELIVERY = re.compile(r"[0-9A-Fa-f-]{1,64}")
#: The form of GitHub's names for events.
_EVENT = re.compile(r"[a-z_]{1,40}")


@dataclass(frozen=True)
class Arrival:
    #: GitHub's name for the event: issues, issue_comment, push, ...
    event: str
    action: str
    repository: str
    #: What it concerns, in a form a person can read: "issue 12", "comment
    #: 12/IC_kw...", "push refs/heads/main 1a2b3c4".
    subject: str
    #: The account that caused it.
    sender: str
    #: The blackboard's own account caused it. Such an event is never acted on.
    own: bool
    #: When it happened, as GitHub states it.
    at: str
    #: GitHub's id for the delivery; empty for one found on start.
    delivery: str = ""
    #: Listed on start, having arrived while the service was stopped.
    found_on_start: bool = False

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _part(payload: dict[str, Any], key: str) -> dict[str, Any]:
    """A part of a payload, or nothing when it is absent or not a structure."""
    value = payload.get(key)
    return value if isinstance(value, dict) else {}


def _login(payload: dict[str, Any]) -> str:
    return str(_part(payload, "sender").get("login") or "")


def _repository(payload: dict[str, Any]) -> str:
    return str(_part(payload, "repository").get("full_name") or "")


def _subject_and_time(event: str, payload: dict[str, Any]) -> tuple[str, str]:
    issue = _part(payload, "issue")
    if event == "issue_comment":
        comment = _part(payload, "comment")
        return (
            f"comment {issue.get('number')}/{comment.get('node_id')}",
            str(comment.get("updated_at") or ""),
        )
    if event == "issues":
        label = _part(payload, "label").get("name")
        subject = f"issue {issue.get('number')}" + (f" label {label}" if label else "")
        return subject, str(issue.get("updated_at") or "")
    if event == "push":
        head = _part(payload, "head_commit")
        return (
            f"push {payload.get('ref')} {str(payload.get('after') or '')[:12]}",
            str(head.get("timestamp") or ""),
        )
    if event == "workflow_run":
        run = _part(payload, "workflow_run")
        return (
            f"workflow run {run.get('id')} {run.get('status')}/{run.get('conclusion')}",
            str(run.get("updated_at") or ""),
        )
    if event in ("installation", "installation_repositories"):
        return f"installation {(payload.get('installation') or {}).get('id')}", ""
    return event, ""


def from_webhook(event: str, delivery: str, payload: dict[str, Any], own_login: str) -> Arrival:
    """The arrival a webhook carries. `own_login` is the App's own account."""
    subject, at = _subject_and_time(event, payload)
    sender = _login(payload)
    return Arrival(
        event=event if _EVENT.fullmatch(event) else "",
        action=str(payload.get("action") or ""),
        repository=_repository(payload),
        subject=subject,
        sender=sender,
        own=bool(own_login) and sender == own_login,
        at=at,
        delivery=delivery if _DELIVERY.fullmatch(delivery) else "",
    )
