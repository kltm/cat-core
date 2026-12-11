"""The heat of a line of work, reckoned by code from the ledger's records.

Attention is how what cat is granted is divided among lines of work, and
heat is the weight a line carries in that division. A line's heat has two
parts, kept apart so that a person can see which did the work:

- **What the rules give.** Each rule is a fact about the line that code
  reads from the blackboard's replies; each has a weight. Which rules
  applied, and the records that made them apply, are stated, so the number
  can be made again. The weights are the group's to tune: `INTENT.md` may
  give them in its front matter, and what it leaves out has the weight here.
- **A mark.** A person, or cat, moves a line's heat by a mark with its
  reason. A person's stands until a person changes it.

Heat says what is interesting. It does not say what is true: a hot claim
with thin support is a reason to test it. Heat never reads what cat itself
wrote, so that cat's own work does not raise it.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from .documents import front_matter
from .lines import Line
from .view import MarkFact, View, by_a_person

#: Each rule, with what it means and its weight where INTENT gives none.
RULES: dict[str, tuple[str, int]] = {
    "a-person-spoke": ("a person asked, answered, assessed, or marked something on the line", 3),
    "a-result-to-read": ("a run returned a result that nothing has followed and nobody has assessed", 2),
    "a-person-accepted": ("a person accepted a result on the line", 1),
    "a-person-disputed": ("a person disputed a result on the line", 2),
    "work-is-out": ("a run on the line is in progress", 1),
    "a-run-failed": ("a run on the line ended without a result, and nothing has followed it", 1),
    "refuted": ("something on the line was recorded as refuted", -1),
    "nothing-new": ("nothing has happened on the line in the time looked at", -2),
}
#: How far back the rules look, in hours, where INTENT does not say.
WINDOW_H = 72
_ENDED_BADLY = frozenset({"failed", "timed-out"})


@dataclass(frozen=True)
class Weights:
    """The weights in force, and how far back the rules look."""

    weights: Mapping[str, int] = field(default_factory=lambda: {name: one[1] for name, one in RULES.items()})
    window_h: int = WINDOW_H
    #: Rules INTENT names that are not rules here: said, and not used.
    unknown: tuple[str, ...] = ()


def weights(intent: str | None) -> Weights:
    """The weights a group gives in the front matter of its INTENT, under
    `heat`: `weights` by rule, and `window_h`. What it leaves out has the
    weight given here."""
    given = ((front_matter(intent or "") or {}).get("heat") or {}) if intent else {}
    if not isinstance(given, dict):
        return Weights()
    stated = given.get("weights") if isinstance(given.get("weights"), dict) else {}
    out = {name: one[1] for name, one in RULES.items()}
    unknown: list[str] = []
    for name, value in stated.items():
        if name in RULES and isinstance(value, int) and not isinstance(value, bool) and -10 <= value <= 10:
            out[name] = value
        else:
            unknown.append(str(name))
    window = given.get("window_h")
    hours = window if isinstance(window, int) and not isinstance(window, bool) and 1 <= window <= 24 * 60 else WINDOW_H
    return Weights(weights=out, window_h=hours, unknown=tuple(sorted(unknown)))


@dataclass(frozen=True)
class Applied:
    """One rule that applied to a line, and the records that made it apply."""

    rule: str
    weight: int
    because: tuple[int, ...]


@dataclass(frozen=True)
class Heat:
    """A line's heat, with its parts."""

    line: int
    #: What the rules give: the sum of the weights of those that applied.
    from_rules: int
    applied: tuple[Applied, ...]
    #: What a mark adds or takes away, and whose it is.
    from_mark: int = 0
    mark: MarkFact | None = None
    #: A decision that stands on the line: `keep`, or `avoid`.
    decision: str | None = None

    @property
    def total(self) -> int:
        return self.from_rules + self.from_mark

    @property
    def avoided(self) -> bool:
        return self.decision == "avoid"

    @property
    def cold(self) -> bool:
        """Nothing draws attention to it: its heat is nought or less, it is
        not marked to keep, and no work on it is out. A line marked to
        avoid is cold, on purpose."""
        if self.avoided:
            return True
        return self.total <= 0 and self.decision != "keep" and not any(one.rule == "work-is-out" for one in self.applied)

    def said(self) -> dict[str, Any]:
        """As data, for cat and for a report."""
        return {"heat": self.total, "from_rules": self.from_rules,
                "rules": [{"rule": one.rule, "weight": one.weight, "because_of": list(one.because)}
                          for one in self.applied],
                "from_a_mark": self.from_mark or None,
                "mark_by": ("a person" if self.mark.a_persons else "cat") if self.mark is not None else None,
                "decision": self.decision, "cold": self.cold}


def of(line: Line, views: Mapping[int, View], now: datetime, given: Weights | None = None) -> Heat:
    """The heat of one line, from its records as the blackboard's replies give them."""
    given = given or Weights()
    cutoff = now - timedelta(hours=given.window_h)
    members = [views[number] for number in line.members if number in views and not views[number].withdrawn]
    followed = {parent for view in members for parent in view.parents}
    found: dict[str, list[int]] = {}

    def applies(rule: str, number: int) -> None:
        found.setdefault(rule, [])
        if number not in found[rule]:
            found[rule].append(number)

    anything = False
    for view in members:
        recent = [reply for _, reply in view.replies if reply.enacted and reply.event.time >= cutoff]
        anything = anything or bool(recent)
        if any(by_a_person(reply.event.asked_by) for reply in recent):
            applies("a-person-spoke", view.number)
        for reply in recent:
            if reply.assessment is not None and by_a_person(reply.event.asked_by) and not reply.assessment.withdrawn:
                value = getattr(reply.assessment.value, "value", reply.assessment.value)
                applies("a-person-accepted" if value == "accepted" else "a-person-disputed", view.number)
        if view.state in ("launching", "running"):
            applies("work-is-out", view.number)
        ended = next((reply for _, reply in reversed(view.replies) if reply.enacted and reply.state == view.state), None)
        lately = ended is not None and ended.event.time >= cutoff
        if lately and view.number not in followed:
            assessed = any(run == view.run_id for run, _ in view.assessments)
            if view.state == "done" and not assessed:
                applies("a-result-to-read", view.number)
            elif view.state in _ENDED_BADLY:
                applies("a-run-failed", view.number)
        if view.known == "refuted":
            applies("refuted", view.number)
    if not anything:
        found["nothing-new"] = []

    applied = tuple(Applied(rule=rule, weight=given.weights.get(rule, 0), because=tuple(sorted(found[rule])))
                    for rule in RULES if rule in found)
    mark = line.marks.get("heat")
    decision = line.marks.get("decision")
    return Heat(line=line.root, from_rules=sum(one.weight for one in applied), applied=applied,
                from_mark=(mark.heat or 0) if mark is not None else 0, mark=mark,
                decision=decision.mark if decision is not None else None)
