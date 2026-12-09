"""The blackboard's replies: written for a person, and produced by code.

A reply's readable part is made from the fields of its marker and from the
pinned files, in fixed wording, so that it can be made again at any time and
compared with what is on the issue. The only free text in it is quoted: a
run's own summary, from its pinned Result.
"""
from __future__ import annotations

from catcore.contracts import causes, markers, model

_OPERATIONS = {
    "submit_request": "the request",
    "file_brief": "the Brief",
    "approve_launch": "the go-ahead",
    "submit_result": "the result",
    "cancel_run": "the stop",
    "retry": "the retry",
}

#: What each named refusal means, in a sentence.
REFUSALS = {
    "launch.no-brief": "There is no accepted Brief to launch.",
    "launch.under-way": "A launch for this request is already under way.",
    "launch.run-in-progress": "A run is in progress.",
    "launch.already-done": "The request is done. `/retry` runs it again.",
    "launch.limit-runs-at-once": "As many runs are in progress as the settings allow at once.",
    "launch.no-runtime": "The Brief's class has no runtime this installation can start.",
    "retry.nothing-ran": "Nothing has run yet, so there is nothing to run again.",
    "retry.run-in-progress": "A run is in progress.",
    "brief.run-in-progress": "A run is in progress; a Brief can be filed when it has ended.",
    "brief.for-another-request": "The Brief names another request.",
    "brief.missing": "The input names a Brief and carries none.",
    "request.missing": "The input names a request and carries none.",
    "result.no-run": "No run exists for this request; the pushed file was not read.",
    "result.already-accepted": "A result was already accepted for this request.",
    "result.run-ended": "The run has ended; the pushed file was not read.",
    "result.too-large": "The pushed result is larger than the set size; it was not read.",
    "result.for-another-run": "The pushed result names another run.",
    "result.not-readable": "The pushed result could not be read.",
    "input.edited-by-another": "The input was last edited by someone other than its author.",
}


def _checks(items: list[model.CheckResult] | None) -> str:
    lines = []
    for item in items or []:
        if item.passed:
            continue
        meaning = REFUSALS.get(item.name, "")
        where = f" at `{item.where}`" if item.where else ""
        lines.append(f"- `{item.name}`{where}" + (f": {meaning}" if meaning else ""))
    return "\n".join(lines)


def _link(pin: model.Pin, path: str, label: str) -> str:
    return f"[{label}](https://github.com/{pin.repository}/blob/{pin.commit}/{path})"


def _references(pin: model.Pin) -> str:
    run = f"https://github.com/{pin.repository}/tree/{pin.commit}/runs/{pin.run_id}"
    lines = [f"Pinned at commit `{pin.commit[:12]}` of `{pin.repository}`:"]
    lines += [f"- {_link(pin, entry.path, entry.path)}" for entry in pin.files]
    if pin.purpose == "acceptance":
        lines.append(f"- [everything the run left]({run})")
    return "\n".join(lines)


def _quoted(text: str) -> str:
    return "\n".join(f"> {line}" for line in text.strip().splitlines())


def text(reply: model.Reply, *, summary: str | None = None, acceptance: model.Acceptance | None = None) -> str:
    """The readable part of a reply."""
    kind = reply.event.event_kind
    run = f"`{reply.run_id}`" if reply.run_id else "the run"
    parts: list[str] = []

    if not reply.enacted:
        what = _OPERATIONS.get(reply.operation or "", "the input")
        parts.append(f"**Refused: {what}.** Nothing was changed.")
        parts.append(_checks(reply.failed_checks))
    elif kind == "request-filed":
        parts.append("**Request filed.** It needs a Brief before anything can run.")
    elif kind == "brief-accepted" and reply.state == "briefed":
        parts.append("**Brief accepted.** `/go` launches it.")
    elif kind == "brief-accepted":
        parts.append(f"**Brief kept for the next run.** The request has ended as `{reply.state}`; `/retry` runs it again with this Brief.")
    elif kind == "launch-recorded" and reply.pin is None:
        again = " The blackboard is starting it again by itself, once." if reply.automatic else ""
        parts.append(f"**Launch recorded** for run {run}. The runner is being started.{again}")
    elif kind == "launch-recorded":
        parts.append(f"**Run {run} was handed to its runtime.**")
        parts.append(_references(reply.pin))
    elif kind == "run-started":
        parts.append(f"**Run {run} has reported that it started.**")
    elif kind == "result-accepted":
        parts.append(f"**Run {run} is done: its result was accepted.**")
        if summary:
            parts.append("The run's own summary:\n\n" + _quoted(summary))
        if acceptance is not None:
            names = ", ".join(f"`{c.name}`" for c in acceptance.checks if c.passed)
            parts.append(f"Checked and passed: {names}.")
        if reply.pin is not None:
            parts.append(_references(reply.pin))
    elif kind == "result-sent-back":
        parts.append(f"**The result of run {run} was sent back.** The runner may answer once.")
        parts.append(_checks(reply.failed_checks))
    elif kind in ("result-rejected", "run-ended-without-result"):
        outcome = reply.outcome or "failed"
        parts.append(f"**Run {run} ended: `{outcome}`.**")
        if reply.cause:
            parts.append(f"Cause: `{reply.cause}`. {causes.SENTENCES[reply.cause]}")
        parts.append(_checks(reply.failed_checks))
    elif kind == "run-cancelled":
        if reply.run_id and reply.outcome:
            parts.append(f"**Stopped.** Run {run} was cancelled.")
        else:
            parts.append("**Withdrawn.** Nothing had been launched.")
    elif kind == "no-change":
        parts.append("**Nothing was changed.** Nothing is in progress for this request.")
    else:
        parts.append(f"**{kind}.**")

    if reply.state and reply.enacted:
        parts.append(f"State: `{reply.state}`.")
    return "\n\n".join(part for part in parts if part)


def compose(reply: model.Reply, **quoted: object) -> str:
    """A whole reply: the readable part, then the marker."""
    return text(reply, **quoted) + "\n\n" + markers.encode(markers.REPLY, reply)  # type: ignore[arg-type]
