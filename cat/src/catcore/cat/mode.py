"""Whether cat works by itself: cat's own state, kept by cat alone.

A person turns autonomous mode on and off by telling cat so, asks cat for a
meeting or for a report by telling cat so, and tells cat to carry on after
one. Nothing else needs to know what cat is doing except cat and the people
talking to it (kltm, 2026-12-13). The blackboard holds the ledger and the
runner resources, and cat is one consumer of that API: what the blackboard
needs of cat is that a launch is cat's own, which the actor on the input
says, and how much cat started inside the grant's window, which it reads
from the ledger. So no issue holds the mode, nothing on the ledger says what
it is, and the page of the state of the work does not publish it.

A stretch is a period of time inside this state. Its one effect is to cause
a report, which a person may ask for first, or wave off by telling cat to
carry on before it is written; it may be endless, as long as there is work
that is hot, or end because the work wrapped.

A report is where cat and the group's people take stock, and it is not an
end in itself (kltm, 2026-12-21). So a report cat writes of its own accord
holds nothing up: the stretch it closes is followed by another, and cat
carries on with what the report said is next. cat holds - starts nothing by
itself until a person tells it to carry on - in two cases only: a person
called the meeting, or cat said in calling it that it could not go on
without a person's answer. Until 2026-12-21 every report held, and across
ten of them cat worked for about ten hours and was held for about a hundred
and seventy-five.

The guardrails that bind are outside cat and outside this state: a grant of
nothing in RESOURCES, which leaves cat nothing it may start, the window the
blackboard refuses past, and the host's keeper of the spending.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime

from .store import Store

#: The fact cat's own state is kept under in its store.
FACT = "mode"

#: What each mode is, said to a person who asks.
MEANS = {
    "event-driven": "I act when a person asks, and start nothing by myself.",
    "autonomous": "I also start work by myself, within what RESOURCES grants. "
                  "People's requests go on as always.",
    "meeting": "A meeting is called: I gather a summary and hold. I start nothing more by myself, and I wait "
               "for the runs that are out before I write the report. People's requests go on as always, and "
               "any of you may tell me to proceed.",
    "awaiting-clearance": "My report is written and I am holding: I start nothing by myself until somebody "
                          "tells me to carry on. People's requests go on as always, and any of you may tell "
                          "me to proceed.",
}
#: The modes in which cat starts nothing by itself though a stretch is under way.
SUSPENDED = ("meeting", "awaiting-clearance")
#: The modes a person may set directly. A meeting is asked for, not set.
SETTABLE = ("autonomous", "event-driven")
#: cat's own reasons for a report after which it has nothing to take up: it
#: rests until something happens, and does not report the same again.
RESTS = ("nothing-to-take-up", "all-lines-cold", "waiting-on-people")


@dataclass
class State:
    """cat's own state: the mode, and the stretch under way."""

    mode: str = "event-driven"
    #: When the mode was last changed, and by whom in their own words.
    since: datetime | None = None
    by: str = ""
    #: When the stretch under way began: when autonomous mode was turned on,
    #: or a person last told cat to carry on. None outside a stretch.
    began: datetime | None = None
    #: What a person last said to do next, in their own words. Theirs alone,
    #: and only for the stretch they said it in.
    direction: str = ""
    #: What each cycle of this stretch decided, by the cycle's number.
    cycles: dict[int, str] = field(default_factory=dict)
    #: In a meeting: why cat called it, from the fixed list. Empty when a
    #: person called it.
    reason: str = ""
    #: The reports written in this stretch, by the number of each one's issue.
    reports: list[int] = field(default_factory=list)
    #: Who is still owed a report, when somebody else lifted the hold before
    #: it was written. Anybody may tell cat to proceed, but waving off the
    #: report is the caller's alone: a bystander's "carry on" must not take
    #: away the summary the person who called the meeting asked for (kltm,
    #: 2026-12-20: "kltm will still be able to get his report").
    owed_to: str = ""
    #: The thread a person asked for a report in, by its key. The report is
    #: told there, by the turn that was asked: an answer goes where the
    #: question was put (kltm, 2026-12-23). Kept while the report is to
    #: come, the owed one included. Empty where cat called for it itself.
    asked_in: str = ""
    #: Cycles in a row that started and wrote nothing. What a cycle judged of
    #: the work is the model's and stays in its summary; that it did nothing
    #: is a fact, and enough of them in a row is a stretch with nothing to
    #: take up, which is a reason to report (`cycle.must_report`).
    idle: int = 0
    #: In a meeting cat called itself: cat said it cannot go on without a
    #: person's answer, so its report holds as a person's meeting does.
    wait: bool = False
    #: cat said that it had nothing to take up, and has written nothing
    #: since. It starts no cycle on the clock alone and does not say the
    #: same again; an event, or a person's word, is what brings it back.
    resting: bool = False
    #: In a meeting cat called itself: cat's own words for its reason, where
    #: they are what a person reads. Kept only where code's sentence for the
    #: reason would not be true: cat named one of the things code looks for,
    #: for something code did not see.
    why: str = ""
    #: Why cat holds, where it does: `holds` for a person's meeting or cat's
    #: own wait, `holds-unanswered` for the group's bound on reports nobody
    #: has answered. Empty on a hold an earlier release made, when every
    #: report held (`released`).
    hold: str = ""

    @property
    def under_way(self) -> bool:
        """A stretch is under way: cat is working by itself, or finishing."""
        return self.began is not None and self.mode in ("autonomous", *SUSPENDED)

    @property
    def cycle(self) -> int:
        """Which cycle of this stretch the next one is."""
        return max(self.cycles, default=0) + 1

    @property
    def last(self) -> str:
        """What the last cycle of this stretch decided."""
        return self.cycles[max(self.cycles)] if self.cycles else ""

    def means(self) -> str:
        """What this mode is, said to a person who asks. A hold says who
        called it, so that the person reading knows whose summary is being
        gathered and that it is not their own doing."""
        said = MEANS.get(self.mode, "")
        if self.mode in SUSPENDED and said:
            whose = f"{self.by} called the meeting." if self.by else "I called the meeting myself."
            said = f"{whose} {said}"
        if self.mode == "autonomous" and self.resting and said:
            said = (f"{said} Just now I have nothing to take up, and have said so: I start again when "
                    "something happens, or when one of you tells me what is next.")
        if self.owed_to and said:
            said = f"{said} {self.owed_to} is still owed a report, and it is written whatever else I do."
        return said


def _time(given: object) -> datetime | None:
    try:
        return datetime.fromisoformat(str(given)) if given else None
    except ValueError:
        return None


def read(store: Store) -> State:
    """cat's own state, from its store. Event-driven where nothing says
    otherwise: a store that was never written, or one written by a release
    that kept something else, leaves cat starting nothing by itself, which
    is the state that does the least."""
    held = store.fact(FACT)
    if not held:
        return State()
    try:
        data = json.loads(held)
    except ValueError:
        return State()
    if not isinstance(data, dict):
        return State()
    mode = str(data.get("mode") or "event-driven")
    if mode not in MEANS:
        return State()
    cycles: dict[int, str] = {}
    for number, summary in (data.get("cycles") or {}).items():
        try:
            cycles[int(number)] = str(summary)
        except (TypeError, ValueError):
            continue
    return State(
        mode=mode, since=_time(data.get("since")), by=str(data.get("by") or ""),
        began=_time(data.get("began")), direction=str(data.get("direction") or ""), cycles=cycles,
        reason=str(data.get("reason") or ""),
        reports=[number for number in (data.get("reports") or []) if isinstance(number, int)],
        idle=int(data.get("idle") or 0),
        owed_to=str(data.get("owed_to") or ""), asked_in=str(data.get("asked_in") or ""),
        wait=bool(data.get("wait")), resting=bool(data.get("resting")),
        hold=str(data.get("hold") or ""), why=str(data.get("why") or ""),
    )


def keep(store: Store, state: State) -> None:
    """Write cat's own state to its store."""
    store.note(FACT, json.dumps({
        "mode": state.mode,
        "since": state.since.isoformat() if state.since else None,
        "by": state.by,
        "began": state.began.isoformat() if state.began else None,
        "direction": state.direction,
        "cycles": {str(number): summary for number, summary in state.cycles.items()},
        "reason": state.reason,
        "reports": state.reports,
        "idle": state.idle,
        "owed_to": state.owed_to,
        "asked_in": state.asked_in,
        "wait": state.wait,
        "resting": state.resting,
        "hold": state.hold,
        "why": state.why,
    }))


# ----------------------------------------------------------------------
# What changes it
# ----------------------------------------------------------------------


def set_mode(state: State, mode: str, *, at: datetime, by: str = "", said: str = "") -> State:
    """A person turns autonomous mode on or off. Turning it on begins a
    stretch; turning it off ends one, and what the stretch held goes with
    it."""
    if mode == state.mode:
        return state
    if mode == "autonomous":
        return State(mode=mode, since=at, by=by, began=at, direction=said)
    return State(mode=mode, since=at, by=by)


def call_meeting(state: State, *, at: datetime, by: str = "", reason: str = "", wait: bool = False,
                 why: str = "", asked_in: str = "") -> State:
    """A report is called for. A person's call carries no reason and is a
    meeting: cat starts nothing more by itself, finishes what is out, and
    writes the report. cat's own names a reason from the fixed list, and
    `wait` says cat cannot go on without a person's answer. Outside a
    stretch there is nothing to call."""
    if state.mode != "autonomous":
        return state
    state.mode, state.since, state.by, state.reason = "meeting", at, by, reason
    state.wait = bool(wait) and not by
    state.why = "" if by else why
    state.asked_in = asked_in if by else ""
    return state


def after_report(state: State, most_unanswered: int | None = None) -> str:
    """What follows the report that closes this stretch: `holds`, where a
    person called the meeting or cat said it must wait; `holds-unanswered`,
    where this report makes as many unanswered as the group allows
    (`reports_unanswered` in RESOURCES, given here as `most_unanswered`);
    `rests`, where cat's own reason was that it had nothing to take up;
    `carries-on` otherwise."""
    if state.mode == "meeting" and (state.by or state.wait):
        return "holds"
    if most_unanswered is not None and len(state.reports) + 1 >= most_unanswered:
        return "holds-unanswered"
    return "rests" if state.reason in RESTS else "carries-on"


def reported(state: State, *, at: datetime, number: int | None = None,
             most_unanswered: int | None = None) -> State:
    """The report that closes a stretch is written.

    A person's meeting, and cat's own where it said it must wait, hold: cat
    starts nothing by itself until a person tells it to carry on. Any other
    report of cat's own holds nothing up. Another stretch begins where this
    one closed, so that the next report covers what follows it, and the
    reports nobody has answered go with it: they are what a person's next
    word closes, and how many there are is shown to cat. A group may say how
    many may stand unanswered (`most_unanswered`); the report that reaches
    that many holds cat as a person's meeting would, which is what bounds
    work nobody is reading."""
    reports = [*state.reports, number] if number is not None else list(state.reports)
    if state.mode not in ("autonomous", "meeting"):
        state.reports = reports
        return state
    what = after_report(state, most_unanswered)
    if what.startswith("holds"):
        state.reports, state.mode, state.since, state.hold = reports, "awaiting-clearance", at, what
        return state
    return State(mode="autonomous", since=at, began=at, reports=reports, owed_to=state.owed_to,
                 resting=what == "rests")


def released(state: State, *, at: datetime) -> State | None:
    """The stretch that follows a hold an earlier release made, or None
    where there is no such hold.

    Until `v1.0.0-rc13` every report held cat until a person spoke. A state
    kept from then says `awaiting-clearance` for a report cat wrote of its
    own accord and never said it must wait for, which no report does now.
    The release that changed the rule left such a hold standing, and the
    person who came to cat that evening was told it was still waiting to be
    cleared (2026-12-21: "this is not a tractable workflow"). A rule that
    changes what holds cat releases what the old rule was holding.

    A person's meeting is not released, nor cat's own wait, nor a hold for
    the group's bound: each of those says why it holds."""
    if state.mode != "awaiting-clearance" or state.by or state.wait or state.hold:
        return None
    return State(mode="autonomous", since=at, began=at, reports=list(state.reports), owed_to=state.owed_to)


def rests(state: State) -> State:
    """cat has nothing to take up, and says so once: it starts no cycle on
    the clock alone until it writes something or a person speaks. The
    stretch goes on, and nothing is held."""
    if state.mode == "autonomous":
        state.resting = True
    return state


def carry_on(state: State, *, at: datetime, by: str = "", said: str = "") -> State:
    """A person told cat to carry on, with a go-ahead or a change of
    direction in their own words. A new stretch begins, and the last one's
    cycles and direction do not carry into it.

    **Any person may lift a hold**, not only whoever called the meeting
    (kltm, 2026-12-20), and that was always so: nothing here or in
    `clear_meeting` reads who is speaking. What is new is that waving the
    report off is not the same act as lifting the hold.

    Said before the report is written, the caller's own word waves it off: a
    stretch causes a report unless a person says it is not needed (kltm,
    2026-12-13). Said by anybody else, the hold lifts and the report stays
    owed, so that one person getting on with the work does not take away the
    summary another person asked for. Said after the report is written,
    there is nothing to owe: it is on the ledger whatever happens next.

    Said while cat works by itself, with no hold to lift, it is a person's
    word on what is next: a new stretch begins under it. Without this a
    direction given in answer to a report that held nothing up reached
    nobody, since the cycle is not the thread it was said in."""
    if not state.under_way:
        return state
    if state.mode == "autonomous":
        return State(mode="autonomous", since=at, by=by, began=at, direction=said, owed_to=state.owed_to,
                     asked_in=state.asked_in if state.owed_to else "")
    # A report is pending only in a meeting: `reported` is what moves a
    # stretch on to awaiting-clearance, and it has the issue by then.
    pending = state.mode == "meeting"
    waived = not state.by or _same(by, state.by)
    owed = "" if waived or not pending else state.by
    return State(mode="autonomous", since=at, by=by, began=at, direction=said, owed_to=owed,
                 asked_in=state.asked_in if owed else "")


def _same(one: str, other: str) -> bool:
    """Whether two names of people are the same person. Slack gives cat a
    display name, which is what the state keeps, so this is a comparison of
    those and nothing cleverer."""
    return one.strip().casefold() == other.strip().casefold()


def report_written(state: State, *, number: int | None = None) -> State:
    """A report that was owed has been written. The stretch is untouched:
    this report did not end one."""
    if number is not None:
        state.reports = [*state.reports, number]
    state.owed_to, state.asked_in = "", ""
    return state


def cycle_ran(state: State, cycle: int, summary: str, *, wrote: bool = True) -> State:
    """What one cycle of this stretch decided, kept for the report and for
    the cycle after it, and whether it did anything.

    A cycle that starts and writes nothing is counted. Cat may judge a line
    blocked and say so only in its own summary, which no person reads: on
    2026-12-14 it decided twice that a third attempt would be wrong, wrote
    nothing, and sat for an hour and a half because every reason a meeting
    had was about heat or the clock. Enough idle cycles in a row is itself a
    reason."""
    state.cycles = {**state.cycles, cycle: summary}
    state.idle = 0 if wrote else state.idle + 1
    if wrote:
        state.resting = False
    return state
