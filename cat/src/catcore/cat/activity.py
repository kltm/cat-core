"""What cat has been doing, as data for a page the group's people read.

The ledger's half is the blackboard's rendering of its records
(`catcore.blackboard.activity`). This is cat's own half, which no ledger
holds: when it was working by itself, resting, holding, or not running;
each cycle, with what woke it and what it chose; each turn with a person;
and how many lookups it handed to its kittens. It is read from cat's own
log, where every one of those is already a line, and nothing reads it back.

The page is read-only. Nothing on it changes cat's state: a person does
that by telling cat in a thread, and an operator with `cat-cat operate`.
"""
from __future__ import annotations

import itertools
import json
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from catcore.blackboard import activity as ledger_activity
from catcore.contracts.identity import find_identity_data

#: How far back the ledger's records and cat's own log are read for the page.
LEDGER_DAYS, LOG_DAYS = 90, 30
#: How long after a look at the clock cat is taken to be as that look found
#: it. Past this with nothing logged, nothing is known of it.
LOOK_S = 1200
#: The lines of cat's log this reads, by what each says.
BODIES = ("cycle", "cycle left alone", "turn", "kitten", "report", "mode", "operated", "resting")
SUMMARY = 700
PAGE = Path(__file__).parent / "dashboard" / "index.html"
#: Where the page's data goes in the page itself, for a copy that carries its own.
SLOT = '<script id="data" type="application/json">null</script>'

#: Why a cycle was left alone, as the state it shows cat to be in.
LEFT = {"resting": "resting", "nothing new": "awake"}
MODES = {"mode event-driven": "not working by itself", "mode awaiting-clearance": "holding",
         "mode meeting": "holding"}


def _time(given: Any) -> datetime | None:
    try:
        at = datetime.fromisoformat(str(given))
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=UTC)


def lines_of(files: Iterable[Path], since: datetime) -> list[dict[str, Any]]:
    """The lines of cat's log this page is made from, oldest first."""
    found: list[dict[str, Any]] = []
    for path in files:
        try:
            if datetime.fromtimestamp(path.stat().st_mtime, UTC) < since:
                continue
            with path.open(encoding="utf-8", errors="replace") as kept:
                for line in kept:
                    if not any(f'"body": "{body}"' in line for body in BODIES):
                        continue
                    try:
                        one = json.loads(line)
                    except ValueError:
                        continue
                    at = _time(one.get("timestamp"))
                    if at is not None and at >= since and one.get("body") in BODIES:
                        found.append({**one, "at": at})
        except OSError:
            continue
    return sorted(found, key=lambda one: one["at"])


def _shown(text: Any) -> str:
    """cat's own words about a cycle, as the page shows them: not at all
    where they match the identity guard."""
    said = " ".join(str(text or "").split())
    if find_identity_data(said):
        return ledger_activity.NOT_SHOWN
    return said if len(said) <= SUMMARY else said[: SUMMARY - 1].rstrip() + "…"


def of(lines: Iterable[Mapping[str, Any]], now: datetime) -> dict[str, Any]:
    """cat's own activity from the lines of its log: its cycles, its turns,
    its lookups, what else is worth a mark, and the state it was in when."""
    cycles, turns, lookups, marks = [], [], [], []
    looks: list[tuple[datetime, datetime, str]] = []     # from, until, the state then
    modes: list[tuple[datetime, str]] = []               # when cat's mode changed, and to what
    for one in lines:
        at, said, body = one["at"], one.get("attributes") or {}, one.get("body")
        if body == "cycle":
            took = float(said.get("seconds") or 0)
            decision = said.get("decision") or {}
            cycles.append({
                "at": at.isoformat(), "cycle": said.get("cycle"), "woke_on": said.get("started_by") or "",
                "steps": said.get("steps"), "seconds": took, "tokens_in": said.get("tokens_in") or 0,
                "tokens_cached": said.get("tokens_cached") or 0, "tokens_out": said.get("tokens_out") or 0,
                "chose": [lead.get("line") for lead in decision.get("leads") or [] if lead.get("chosen")],
                "wrote": [{"record": made.get("request"), "what": made.get("operation")}
                          for made in said.get("wrote") or [] if made.get("request")],
                "decided": _shown(decision.get("summary"))})
            looks.append((at - timedelta(seconds=took), at, "working"))
            looks.append((at, at, "awake"))
        elif body == "cycle left alone":
            reason = str(said.get("reason") or "")
            looks.append((at, at, LEFT.get(reason) or MODES.get(reason) or "may start nothing"))
        elif body == "turn":
            turns.append({"at": at.isoformat(), "for": said.get("started_by") or "", "seconds": said.get("seconds") or 0,
                          "steps": said.get("steps"), "tokens_in": said.get("tokens_in") or 0,
                          "tokens_cached": said.get("tokens_cached") or 0, "tokens_out": said.get("tokens_out") or 0,
                          "record": (said.get("request") or {}).get("number"),
                          "said": said.get("said") == "something"})
        elif body == "kitten":
            lookups.append({"at": at.isoformat(), "outcome": said.get("outcome") or ""})
        elif body == "report":
            marks.append({"at": at.isoformat(), "what": "a report", "record": said.get("at"),
                          "note": str(said.get("report") or "")})
            # Before a report said what follows it, every report of a meeting held cat.
            after = said.get("after") if "after" in said else ("holds" if said.get("report") == "meeting" else "")
            if str(after or "").startswith("holds"):
                modes.append((at, "awaiting-clearance"))
        elif body == "mode":
            marks.append({"at": at.isoformat(), "what": "the mode was changed",
                          "note": f"to {said.get('now')}, by {said.get('by') or 'a person'}"})
            modes.append((at, str(said.get("now") or "")))
        elif body == "operated":
            marks.append({"at": at.isoformat(), "what": "the operator acted", "note": str(said.get("what") or "")})
            if said.get("now"):
                modes.append((at, str(said["now"])))
        elif body == "resting":
            marks.append({"at": at.isoformat(), "what": "cat said it had nothing to take up", "note": ""})
    return {"cycles": cycles, "turns": turns, "lookups": lookups, "marks": marks,
            "states": states(looks, modes, now)}


def states(looks: list[tuple[datetime, datetime, str]], modes: list[tuple[datetime, str]],
           now: datetime) -> list[dict[str, str]]:
    """The state cat was in over time, from each look its log holds. A
    look's state stands until the next look, and no longer than `LOOK_S`.
    Past that, cat is as its mode was last set where that mode has it look
    at nothing by itself: holding, or not working by itself, which log no
    looks. Working by itself it logs every look, so there nothing logged
    means nothing is known: the service was not running, or its log is gone."""
    spans: list[list[Any]] = []
    quiet = {"awaiting-clearance": "holding", "meeting": "holding", "event-driven": "not working by itself"}

    def unlogged(start: datetime, end: datetime) -> None:
        """The stretch between two looks, cut where the mode changed in it."""
        cuts = [start, *(at for at, _ in modes if start < at < end), end]
        for begin, until in itertools.pairwise(cuts):
            mode = next((mode for at, mode in reversed(modes) if at <= begin), "")
            add(begin, until, quiet.get(mode, "nothing logged"))

    def add(start: datetime, end: datetime, state: str) -> None:
        if end <= start:
            return
        if spans and spans[-1][2] == state and spans[-1][1] >= start:
            spans[-1][1] = max(spans[-1][1], end)
        else:
            spans.append([start, end, state])

    ordered = sorted(looks, key=lambda look: (look[0], look[1]))
    for at, (start, until, state) in enumerate(ordered):
        following = ordered[at + 1][0] if at + 1 < len(ordered) else now
        if state == "working":
            add(start, until, state)
            continue
        end = min(following, until + timedelta(seconds=LOOK_S))
        add(until, end, state)
        if following > end:
            unlogged(end, following)
    if not ordered and modes:
        unlogged(modes[0][0], now)
    return [{"from": start.isoformat(), "to": end.isoformat(), "state": state} for start, end, state in spans]


def whole(views: Mapping[int, Any], lines: Iterable[Mapping[str, Any]], *, now: datetime, zone: str, ledger: str,
          cat: str = "", state: Any = None) -> dict[str, Any]:
    """Everything the page is given: the ledger's activity, cat's own, and
    where cat stands now."""
    return {
        "made_at": now.isoformat(), "zone": zone, "ledger": f"https://github.com/{ledger}",
        **ledger_activity.of(views, cat=cat),
        "cat": of(lines, now),
        "now": {"mode": getattr(state, "mode", None), "resting": bool(getattr(state, "resting", False)),
                "says": standing(state)} if state is not None else {},
    }


def standing(state: Any) -> str:
    """Where cat stands now, in a few words for the page's head."""
    mode = getattr(state, "mode", "")
    if mode == "autonomous":
        return "working by itself" + (", and resting: nothing to take up" if getattr(state, "resting", False) else "")
    return {"event-driven": "not working by itself", "meeting": "writing a report a meeting called for",
            "awaiting-clearance": "holding until a person tells it to carry on"}.get(mode, mode or "not known")


def directory(beside: Path, on: bool) -> str | None:
    """Where the page and its data are written: a directory beside cat's
    store, where the installation's settings turn the page on. It is an
    option, and off where the settings leave it out. Where it is off, what
    an earlier setting left there is taken away: a page nobody keeps up
    would be read, or served, as if it were current."""
    place = beside / "dashboard"
    if on:
        return str(place)
    for name in ("index.html", "activity.json", "activity.json.part"):
        try:
            (place / name).unlink()
        except OSError:
            continue
    return None


def write(directory: Path, data: Mapping[str, Any]) -> None:
    """Put the page and its data in a directory. The data is written beside
    its place and moved into it, so that a reader never has half of it."""
    directory.mkdir(parents=True, exist_ok=True)
    page = directory / "index.html"
    if not page.exists() or page.read_bytes() != PAGE.read_bytes():
        page.write_bytes(PAGE.read_bytes())
    target = directory / "activity.json"
    text = json.dumps(data, default=str, separators=(",", ":"))
    held = directory / "activity.json.part"
    held.write_text(text, encoding="utf-8")
    held.replace(target)


def snapshot(data: Mapping[str, Any]) -> str:
    """The page with its data inside it: one file that opens by itself."""
    page = PAGE.read_text(encoding="utf-8")
    if SLOT not in page:
        raise ValueError("the page has no place for its data")
    carried = json.dumps(data, default=str, separators=(",", ":")).replace("</", "<\\/")
    return page.replace(SLOT, SLOT.replace("null", carried))
