"""Two more pages of the ledger's repository: what has attention, and what
came from what.

The dashboard says where each request stands. These say what the work adds
up to, for the same reader and without asking cat:

- **The heat report** (`HEAT.md`): every line of work with the heat it
  carries, which rules gave it, the records that made each rule apply, and
  any mark a person put on it. Heat is how what cat is granted is divided
  among lines, so a person who wants to know why cat is spending its
  attention somewhere reads this and sees the arithmetic, not a summary of
  it.
- **The lineage graph** (`LINES.md`): each line's root and what descends
  from it, as a tree. Research is not a pedigree and these are not
  branches of one trunk: a record with several parents drew on several
  things and appears under each, which the page says of itself.

Both are built from the records alone, by the same pure functions cat's
cycle reckons attention with (`blackboard/lines.py`, `blackboard/heat.py`),
so a person and cat read one reckoning and not two. Neither page is a
record: both are rewritten whole whenever they would differ, and nothing
reads them back.

A record's title is a person's text, and is shown as the dashboard shows
one: with nothing a page reads as markup, and not at all where a hazard
check matches it.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from catcore.blackboard import heat as heat_of
from catcore.blackboard import lines as lines_of
from catcore.blackboard.view import View

from .dashboard import shown

#: The pages, in the ledger's repository.
HEAT_PATH = "HEAT.md"
LINES_PATH = "LINES.md"
#: How deep the lineage page draws a line before it says a branch goes on.
DEPTH = 6


def _link(ledger: str, number: int) -> str:
    return f"[#{number}](https://github.com/{ledger}/issues/{number})"


def _named(views: Mapping[int, View], number: int) -> str:
    view = views.get(number)
    return shown(view.issue.title) if view is not None else ""


def _whose(line: lines_of.Line) -> str:
    return "cat's own" if line.cats_own else "a person's"


def heat_report(views: Mapping[int, View], *, ledger: str, now: datetime,
                intent: str | None = None) -> str:
    """The heat of every line, with the arithmetic that made it."""
    weights = heat_of.weights(intent)
    reckoned = [(line, heat_of.of(line, views, now, weights)) for line in lines_of.lines(views)]
    reckoned.sort(key=lambda one: (-one[1].total, one[0].root))
    warm = [one for one in reckoned if not one[1].cold]

    out = [
        "# What has attention",
        "",
        "Every line of work on this ledger, by the heat it carries. Heat is the weight a line",
        "has when what cat may start is divided among lines; it says what is interesting and",
        "not what is true. A line marked to avoid is cold on purpose.",
        "",
        (f"Reckoned from the records alone at {now.strftime('%Y-%m-%d %H:%M UTC')}: "
         f"{len(reckoned)} line(s), {len(warm)} warm."),
        "",
    ]
    if not reckoned:
        out += ["No line of work has been started here yet.", ""]
        return "\n".join(out)

    out += ["| Line | Heat | Whose | Standing | What it is |", "|---|---|---|---|---|"]
    for line, hot in reckoned:
        standing = "cold" if hot.cold else "warm"
        if hot.decision:
            standing += f", marked `{hot.decision}`"
        if line.running:
            standing += ", work out"
        out.append(f"| {_link(ledger, line.root)} | {hot.total} | {_whose(line)} | {standing} "
                   f"| {_named(views, line.root)} |")
    out.append("")

    out += ["## How each was reckoned", ""]
    for line, hot in reckoned:
        out.append(f"### {_link(ledger, line.root)} — heat {hot.total}")
        out.append("")
        if hot.applied:
            out.append("| Rule | Weight | Because of |")
            out.append("|---|---|---|")
            for one in hot.applied:
                because = ", ".join(_link(ledger, number) for number in one.because) or "—"
                out.append(f"| `{one.rule}` | {one.weight:+d} | {because} |")
        else:
            out.append("No rule applied to it.")
        out.append("")
        if hot.mark is not None:
            whose = "a person" if hot.mark.a_persons else "cat"
            out.append(f"A mark by {whose} moves it {hot.from_mark:+d}"
                       + (f", and a decision to `{hot.decision}` stands on it." if hot.decision else "."))
            out.append("")
        if line.known:
            out.append("What is known not to be so, on this line: "
                       + ", ".join(_link(ledger, number) for number in line.known) + ".")
            out.append("")
    out += [
        "---",
        "",
        "_Kept by the blackboard from the ledger's records, by the same reckoning cat's own",
        "cycle uses. The weights are the group's: `INTENT.md` may give them in its front matter._",
    ]
    return "\n".join(out)


def _descend(out: list[str], ledger: str, views: Mapping[int, View],
             children: Mapping[int, list[int]], at: int, depth: int, seen: set[int]) -> None:
    for number in children.get(at, []):
        mark = "  " * depth + f"- {_link(ledger, number)} {_named(views, number)}".rstrip()
        if number in seen:
            out.append(mark + " _(also above: it came from more than one thing)_")
            continue
        seen.add(number)
        if depth >= DEPTH and children.get(number):
            out.append(mark + " _(goes on)_")
            continue
        out.append(mark)
        _descend(out, ledger, views, children, number, depth + 1, seen)


def lineage(views: Mapping[int, View], *, ledger: str, now: datetime) -> str:
    """Each line's root and what descends from it."""
    found = lines_of.lines(views)
    children: dict[int, list[int]] = {}
    for number, view in sorted(views.items()):
        for parent in lines_of.parents_of(view):
            children.setdefault(parent, []).append(number)

    out = [
        "# What came from what",
        "",
        "Each line of work: the record with nothing before it, and everything that descends",
        "from it. This is not a pedigree and a line is not a branch of one trunk: a record",
        "that drew on several things is in the line of each of them, and appears under each.",
        "Where two of the things it drew on are in the same line, it is drawn once and the",
        "second place says where to look.",
        "",
        f"From the records alone at {now.strftime('%Y-%m-%d %H:%M UTC')}: {len(found)} line(s).",
        "",
    ]
    if not found:
        out += ["No line of work has been started here yet.", ""]
        return "\n".join(out)

    for line in sorted(found, key=lambda one: one.root):
        out.append(f"## {_link(ledger, line.root)} {_named(views, line.root)}".rstrip())
        out.append("")
        out.append(f"{_whose(line)}, {len(line.members)} record(s)"
                   + (f", {len(line.open)} not ended" if line.open else "") + ".")
        out.append("")
        # The root is the heading above, so what descends from it starts flush:
        # indented, Markdown reads the first level as nested under nothing.
        _descend(out, ledger, views, children, line.root, 0, {line.root})
        out.append("")
    out += [
        "---",
        "",
        "_Kept by the blackboard from the ledger's records. Every link here is one the",
        "blackboard checked when it accepted the record that stated it._",
    ]
    return "\n".join(out)
