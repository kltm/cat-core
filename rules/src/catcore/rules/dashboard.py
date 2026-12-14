"""The dashboard: the state of the work, for a person who does not ask cat.

One page in the ledger's repository, built from the ledger's records alone:
what the blackboard's own replies say of each request. It names every
request that is in progress or waiting, however old, and every one that
ended in the last days, with those that ended with no result set apart: a
request that failed, reached its time, or was stopped is as much the state
of the work as one that is done.

A request's title is a person's text. It is shown with nothing in it that
a page reads as markup, and not at all when it matches a hazard check or
the request holds an item under containment.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from catcore.blackboard.view import View
from catcore.contracts import states

from . import hazard

#: The page, in the ledger's repository.
PATH = "DASHBOARD.md"
#: How long a request that has ended stays on the page.
RECENT_DAYS = 14
TITLE_MAX = 100
_MARKUP = re.compile(r"([\\`*_{}\[\]()<>#+\-.!|~&@:/])")


@dataclass(frozen=True)
class Row:
    number: int
    #: `in-progress`, `waiting`, `ended` (with no result), or `done`.
    kind: str
    title: str
    #: The request's state, in the state table's word.
    state: str
    run_id: str
    #: A few fixed words more: what it waits for, or why it ended.
    note: str
    #: When the blackboard last said anything of it.
    at: str


def shown(title: str) -> str:
    """A title as the page shows it: one line, of a bounded length, with
    nothing a page reads as markup, a link, or a mention."""
    text = "".join(ch for ch in " ".join((title or "").split()) if ch.isprintable())
    if len(text) > TITLE_MAX:
        text = text[: TITLE_MAX - 1].rstrip() + "…"
    return _MARKUP.sub(r"\\\1", text)


def row(view: View) -> Row | None:
    """A request as the page shows it; None for an issue that is not a
    request the blackboard has answered, and for one closed before it ran."""
    if view.state is None or view.answer:
        return None
    at = view.replies[-1][0].created_at if view.replies else view.issue.created_at
    withheld = view.contained or bool(hazard.check({"title": view.issue.title}))
    title = "(not shown)" if withheld else shown(view.issue.title)
    run_id = view.run_id or ""
    run = view.runs.get(run_id)
    if view.state in states.IN_PROGRESS:
        note = ("its result was sent back once" if view.sent_back
                else "started again by the blackboard" if view.automatic else "")
        kind = "in-progress"
    elif view.state in states.FINAL:
        kind = "done" if view.state == "done" else "ended"
        note = (run.cause or "") if run is not None and kind == "ended" else ""
    elif not view.issue.open:
        return None
    else:
        kind = "waiting"
        note = ("a Brief" if view.state == "filed"
                else "room, or the parts it comes after" if view.held is not None else "a go-ahead")
    if view.contained:
        note = "a person's answer about an item it holds"
        kind = "waiting" if kind != "in-progress" else kind
    return Row(number=view.number, kind=kind, title=title, state=view.state, run_id=run_id, note=note, at=at)


def _when(stamp: str) -> str:
    try:
        at = datetime.fromisoformat(stamp)
    except ValueError:
        return ""
    return at.astimezone(UTC).strftime("%Y-%m-%d %H:%M")


def _table(heads: list[str], lines: list[list[str]]) -> list[str]:
    if not lines:
        return ["None.", ""]
    return ["| " + " | ".join(heads) + " |", "|" + "---|" * len(heads),
            *("| " + " | ".join(cells) + " |" for cells in lines), ""]


def render(rows: list[Row], *, ledger: str, incidents: list[int], now: datetime) -> str:
    """The page. It is the same for the same records on the same day, so
    that it is written only when the state of the work has changed.

    It says what the records say and no more. Whether cat is working by
    itself is cat's own state, which the blackboard does not keep and does
    not publish: a person asks cat."""
    def link(number: int) -> str:
        return f"[#{number}](https://github.com/{ledger}/issues/{number})"

    def named(one: Row) -> str:
        return f"{link(one.number)} {one.title}".rstrip()

    since = now - timedelta(days=RECENT_DAYS)

    def recent(one: Row) -> bool:
        try:
            return datetime.fromisoformat(one.at) >= since
        except ValueError:
            return True

    newest = sorted(rows, key=lambda one: (one.at, one.number), reverse=True)
    oldest = sorted(rows, key=lambda one: (one.at, one.number))
    going = [one for one in oldest if one.kind == "in-progress"]
    waiting = [one for one in oldest if one.kind == "waiting"]
    ended = [one for one in newest if one.kind == "ended" and recent(one)]
    done = [one for one in newest if one.kind == "done" and recent(one)]
    out = [
        "# The state of the work",
        "",
        "Written by the blackboard from the ledger's records; it changes when a request does. Times are UTC.",
        "",
        f"## In progress ({len(going)})",
        "",
        *_table(["Request", "State", "Run", "Since", ""],
                [[named(one), one.state, f"`{one.run_id}`", _when(one.at), one.note] for one in going]),
        f"## Waiting ({len(waiting)})",
        "",
        *_table(["Request", "Waits for", "Since"], [[named(one), one.note, _when(one.at)] for one in waiting]),
        f"## Ended with no result, in the last {RECENT_DAYS} days ({len(ended)})",
        "",
        *_table(["Request", "How", "Why", "Run", "When"],
                [[named(one), one.state, one.note, f"`{one.run_id}`" if one.run_id else "", _when(one.at)]
                 for one in ended]),
        f"## Done, in the last {RECENT_DAYS} days ({len(done)})",
        "",
        *_table(["Request", "Run", "When"], [[named(one), f"`{one.run_id}`", _when(one.at)] for one in done]),
    ]
    if incidents:
        out += [f"## Incidents that await a person ({len(incidents)})", "",
                ", ".join(link(number) for number in sorted(incidents)), ""]
    return "\n".join(out).rstrip("\n") + "\n"
