"""The heat of a line of work: a judgement, written down as a mark.

Heat is an agent's evaluation of how interesting or valuable a line is, a
person's or cat's, against what the group is and is after and the work so
far (kltm, 2026-12-21). It is what stands on the line as a mark, with the
reason in the input that set it. A line nobody has judged has no heat: it is
not cold, it is not judged yet.

Three things are kept apart here that were once one number:

- **The heat**, which is the mark. Nothing reckons it. A person's stands
  until a person changes it.
- **What code noticed** about the line in the time looked at: that a person
  spoke on it, that a result nobody has read came back, that a run failed.
  Each is a fact code reads from the blackboard's replies, with the records
  that made it so. They are for the judge to weigh and carry no weight of
  their own. Until 2026-12-21 they did, and summed to the heat: seven of the
  eight read who had touched the line and when, so that heat measured recent
  attention and fell to nothing whenever people were quiet.
- **How long the line has gone untouched.** Time since something happened
  may hint at whether to pursue a line, and it is not how interesting the
  line is, so it does not move the heat. It is said beside it.

Heat says what is interesting. It does not say what is true: a hot claim
with thin support is a reason to test it.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from .documents import front_matter
from .lines import Line
from .view import MarkFact, View, by_a_person

#: Each thing code notices about a line, with what it means.
RULES: dict[str, str] = {
    "a-person-spoke": "a person asked, answered, assessed, or marked something on the line",
    "a-result-to-read": "a run returned a result that nothing has followed and nobody has assessed",
    "a-person-accepted": "a person accepted a result on the line",
    "a-person-disputed": "a person disputed a result on the line",
    "work-is-out": "a run on the line is in progress",
    "a-run-failed": "a run on the line ended without a result, and nothing has followed it",
    "refuted": "something on the line was recorded as refuted",
}
#: How far back what is noticed looks, in hours, where INTENT does not say.
WINDOW_H = 72
_ENDED_BADLY = frozenset({"failed", "timed-out"})


@dataclass(frozen=True)
class Weights:
    """How far back what is noticed looks, as a group's INTENT gives it."""

    window_h: int = WINDOW_H
    #: What INTENT's front matter says of heat that is used no longer, or
    #: never was: weights for what is noticed, and names that are no rule's.
    unknown: tuple[str, ...] = ()


def weights(intent: str | None) -> Weights:
    """What a group gives of heat in the front matter of its INTENT, under
    `heat`: `window_h`, how far back what is noticed looks. Weights for
    what is noticed were once given here too; they are read and named as
    unused, since nothing is summed any more."""
    given = ((front_matter(intent or "") or {}).get("heat") or {}) if intent else {}
    if not isinstance(given, dict):
        return Weights()
    stated = given.get("weights") if isinstance(given.get("weights"), dict) else {}
    window = given.get("window_h")
    hours = window if isinstance(window, int) and not isinstance(window, bool) and 1 <= window <= 24 * 60 else WINDOW_H
    return Weights(window_h=hours, unknown=tuple(sorted(str(name) for name in stated)))


@dataclass(frozen=True)
class Applied:
    """One thing code noticed about a line, and the records that made it so."""

    rule: str
    because: tuple[int, ...]


@dataclass(frozen=True)
class Heat:
    """A line's heat, and what is said beside it."""

    line: int
    #: What code noticed about the line in the time looked at.
    applied: tuple[Applied, ...]
    #: The heat the line was judged to have: the mark standing on it. None
    #: where nobody has judged it.
    judged: int | None = None
    mark: MarkFact | None = None
    #: A decision that stands on the line: `keep`, or `avoid`.
    decision: str | None = None
    #: How many hours since anything happened on the line. None where
    #: nothing ever has.
    untouched_h: float | None = None

    @property
    def total(self) -> int:
        """The heat as a number to order lines by: nought where not judged."""
        return self.judged or 0

    @property
    def avoided(self) -> bool:
        return self.decision == "avoid"

    @property
    def cold(self) -> bool:
        """Somebody judged it not worth attention: its heat is nought or
        less, it is not marked to keep, and no work on it is out. A line
        marked to avoid is cold, on purpose. A line nobody has judged is
        not cold: nothing has been said of it."""
        if self.avoided:
            return True
        return (self.judged is not None and self.judged <= 0 and self.decision != "keep"
                and not any(one.rule == "work-is-out" for one in self.applied))

    def said(self) -> dict[str, Any]:
        """As data, for cat and for a report."""
        return {"heat": self.judged if self.judged is not None else "not judged yet",
                "judged_by": ("a person" if self.mark.a_persons else "you") if self.mark is not None else None,
                "what_code_noticed": [{"noticed": one.rule, "means": RULES.get(one.rule, one.rule),
                                       "because_of": list(one.because)} for one in self.applied],
                "untouched_for_h": None if self.untouched_h is None else round(self.untouched_h, 1),
                "decision": self.decision, "cold": self.cold}


def of(line: Line, views: Mapping[int, View], now: datetime, given: Weights | None = None) -> Heat:
    """One line's heat, what code noticed of it, and how long it has gone
    untouched, from its records as the blackboard's replies give them."""
    given = given or Weights()
    cutoff = now - timedelta(hours=given.window_h)
    members = [views[number] for number in line.members if number in views and not views[number].withdrawn]
    followed = {parent for view in members for parent in view.parents}
    found: dict[str, list[int]] = {}
    newest: datetime | None = None

    def applies(rule: str, number: int) -> None:
        found.setdefault(rule, [])
        if number not in found[rule]:
            found[rule].append(number)

    for view in members:
        for _, reply in view.replies:
            if reply.enacted and (newest is None or reply.event.time > newest):
                newest = reply.event.time
        recent = [reply for _, reply in view.replies if reply.enacted and reply.event.time >= cutoff]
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

    applied = tuple(Applied(rule=rule, because=tuple(sorted(found[rule]))) for rule in RULES if rule in found)
    mark = line.marks.get("heat")
    decision = line.marks.get("decision")
    return Heat(line=line.root, applied=applied,
                judged=mark.heat if mark is not None and mark.heat is not None else None, mark=mark,
                decision=decision.mark if decision is not None else None,
                untouched_h=None if newest is None else max(0.0, (now - newest).total_seconds() / 3600))
