"""What cat is shown at the start of a cycle of autonomous mode, and the
decision record it leaves at the end.

A cycle is a turn no person started. Before the model is asked anything,
code reads the ledger and prepares what the turn is given: the mode and the
stretch, what RESOURCES grants and how much of it cat has drawn, the lines
of work with the heat each was judged to have, what code noticed of it, and
how long it has gone untouched, what happened
since the last cycle, and what the person who cleared the last meeting said
is next. The model judges; it does not gather.

After the turn, code writes the decision record: the lines the model says
it considered and why, with what was read, what was written, and what was
drawn filled in from what the turn in fact did.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from catcore.blackboard import heat as heat_of
from catcore.blackboard import lines as lines_of
from catcore.blackboard import spending as spending_of
from catcore.blackboard.client import Client
from catcore.blackboard.documents import Granted
from catcore.blackboard.view import View, by_a_person, by_cat_alone, starts_again
from catcore.contracts import CONTRACT_VERSION, states

from . import mode as mode_of
from .tools import plain

#: How far back the lines of work are reckoned from: every open record, and what changed in this many days.
LINES_DAYS = 30
#: How many events since the last cycle the turn is shown.
EVENTS = 40
#: How many lines of work a cycle is shown, warmest first. A cycle's cost is
#: what it is shown, read again at each step of its turn: the first cycle on
#: C-BRAIN's ledger of fifty records cost 238,699 tokens of input
#: (2026-12-11). The rest are not hidden: search_ledger and read_request
#: reach any of them, and the count of what is left out is said.
LINES = 12
#: How many records of one line are shown with it, newest first.
RECORDS = 8
#: How many of the warmest lines a report names. The rest are the
#: dashboard's: the first report on C-BRAIN listed forty-one lines, of which
#: thirty-eight were the system's own test requests at the same heat, and
#: the two real lines were lost among them (2026-12-11).
WARMEST = 6
#: The events a cycle is told of. What cat did by itself is never among them.
TELLS = frozenset({
    "request-filed", "brief-accepted", "result-accepted", "result-rejected", "run-ended-without-result",
    "outcome-corrected", "run-cancelled", "assessment-recorded", "mark-set", "state-recorded", "state-confirmed",
    "state-withdrawn", "incident-opened",
})


@dataclass
class Prepared:
    """The state of the work at the start of a cycle."""

    mode: str = "event-driven"
    #: When the stretch under way began, and which cycle of it this is. A
    #: stretch is cat's own: it has no record on the ledger, and what each
    #: cycle decided is kept in cat's own store.
    began: datetime | None = None
    cycle: int = 1
    #: How long cat works before it reports of its own accord, from the
    #: installation's settings. None: a stretch has no length, and cat
    #: reports when the work wraps or a person asks.
    report_every_s: int | None = None
    #: The start of the window the grant's counts are reckoned over. The
    #: blackboard reckons the same window, so what cat plans within and what
    #: the blackboard will refuse are the one reckoning.
    window_from: datetime | None = None
    granted: Granted = field(default_factory=Granted)
    #: Whether the host's keeper of the spending allows what cat starts by
    #: itself. Not watched where the installation names no keeper.
    spending: spending_of.Allowed = field(default_factory=lambda: spending_of.NOT_WATCHED)
    drawn: lines_of.Drawn = field(default_factory=lines_of.Drawn)
    lines: list[lines_of.Line] = field(default_factory=list)
    heats: dict[int, heat_of.Heat] = field(default_factory=dict)
    views: dict[int, View] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    #: What the person who cleared the last meeting said, as it is on the ledger.
    direction: str = ""
    #: The summary of the last cycle's decision, and of each cycle of the stretch.
    last: str = ""
    decisions: dict[int, str] = field(default_factory=dict)
    #: In a meeting: why cat called it, when cat did. Empty when a person called it.
    reason: str = ""
    #: Cycles of this stretch, before this one, that started and wrote nothing.
    idle: int = 0
    #: cat's reports that no person has answered yet, by each one's issue.
    reports_unread: list[int] = field(default_factory=list)
    #: cat reported that it had nothing to take up, and has written nothing since.
    resting: bool = False
    #: cat's own draft kits, each as its notebook's index gives it.
    drafts: list[dict[str, Any]] = field(default_factory=list)
    unknown_rules: tuple[str, ...] = ()
    #: How far back what code notices of a line looks, in hours.
    window_h: int = heat_of.WINDOW_H

    @property
    def cycles_so_far(self) -> int:
        """How many cycles of this stretch have run, counting the one that is
        running now.

        What a cycle decided is kept after that cycle's work, so at the
        moment a report is written the cycle writing it is not yet among
        `decisions`. Counting those alone said "0 cycles" where one had run
        and "2" where three had (seen three times, to 2026-12-14). The cycle
        that reports is itself a cycle a person is owed, which is why it
        counts."""
        if self.began is None:
            return 0
        return max(self.cycle, max(self.decisions, default=0))

    @property
    def over(self) -> bool:
        """cat has worked as long as it goes before reporting of its own
        accord. False where the installation sets no such length: a stretch
        is then as long as the work is, and ends when it has wrapped."""
        return (self.report_every_s is not None and self.began is not None
                and self._now - self.began > timedelta(seconds=self.report_every_s))

    _now: datetime = field(default_factory=datetime.now)


def prepare(client: Client, organization: str, now: datetime, state: mode_of.State, *,
            intent: str | None = None, since: datetime | None = None, whatever_the_mode: bool = False,
            spending_path: str | None = None, report_every_s: int | None = None,
            for_a_person: bool = False) -> Prepared:
    """Read the ledger, and reckon what a cycle is given. `state` is cat's
    own state, which says whether cat is working by itself and what the
    stretch under way holds; nothing on the ledger says any of it. `since`
    is when the last cycle was prepared; with none, the stretch's start.
    Outside a stretch nothing is read, unless a report asks for the lines
    whatever the mode. `for_a_person` is a reading a person waits for,
    which never starts the hourly reading of every record."""
    made = Prepared(_now=now, report_every_s=report_every_s)
    made.mode, made.reason = state.mode, state.reason
    if not state.under_way and not whatever_the_mode:
        return made
    made.granted = client.resources(organization)
    made.spending = spending_of.read(spending_path, now)
    if made.granted.record is not None:
        made.window_from = now - timedelta(seconds=made.granted.record.window_s)
    if state.under_way:
        # What a person last said about what to do next is theirs, and only
        # for the stretch they said it in: a one-word "hold" given at one
        # meeting was once still being obeyed two stretches later
        # (2026-12-12), which is why it is kept with the stretch and goes
        # when the stretch does.
        made.began = state.began
        made.direction = plain(state.direction, 1500)
        made.decisions = {number: plain(summary, 1500) for number, summary in state.cycles.items()}
        made.cycle, made.last, made.idle = state.cycle, plain(state.last, 1500), state.idle
        made.reports_unread, made.resting = list(state.reports), state.resting

    made.views = {number: view for number, view in client.records(now - timedelta(days=LINES_DAYS), now=now,
                                                                  may_check=not for_a_person).items()
                  if lines_of.is_record(view)}

    def view_of(number: int) -> View | None:
        if number not in made.views:
            try:
                made.views[number] = client.read(number)
            except Exception:  # noqa: BLE001 -- a record that cannot be read is left out
                return None
        return made.views[number]

    made.lines = lines_of.lines(made.views)
    given = heat_of.weights(intent)
    made.unknown_rules, made.window_h = given.unknown, given.window_h
    made.heats = {line.root: heat_of.of(line, made.views, now, given) for line in made.lines}
    if made.began is None:
        return made
    made.drawn = lines_of.drawn(list(made.views), view_of, made.window_from or made.began)

    after = since or made.began
    for number, view in sorted(made.views.items()):
        for _, reply in view.replies:
            kind = str(getattr(reply.event.event_kind, "value", reply.event.event_kind))
            if (reply.enacted and reply.event.time > after and kind in TELLS
                    and not by_cat_alone(reply.event.asked_by)):
                made.events.append({
                    "record": number, "title": view.issue.title[:120], "event": kind,
                    "outcome": getattr(reply.outcome, "value", reply.outcome),
                    "by": "a person" if by_a_person(reply.event.asked_by) else reply.event.asked_by.actor_class,
                    "at": reply.event.time})
    made.events = sorted(made.events, key=lambda one: one["at"])[-EVENTS:]
    return made


def redrawn(client: Client, made: Prepared, wrote: list[dict[str, Any]]) -> lines_of.Drawn:
    """What cat has drawn after a cycle's writes: the records it wrote on
    are read again, and the rest are as they were prepared."""
    if made.began is None:
        return made.drawn
    fresh: dict[int, View | None] = {}

    def view_of(number: int) -> View | None:
        if number in written:
            if number not in fresh:
                try:
                    fresh[number] = client.read(number)
                except Exception:  # noqa: BLE001 -- a record that cannot be read is counted as it was
                    fresh[number] = made.views.get(number)
            return fresh[number]
        return made.views.get(number)

    written = {one["request"] for one in wrote if isinstance(one.get("request"), int)}
    return lines_of.drawn(sorted(set(made.views) | written), view_of, made.window_from or made.began)


#: What a cycle is told of what woke it, by the word the wake was given.
WOKE = {
    "a kitten": "A lookup you started has come back. Its answer is in the message just before this one: it is "
                "not outstanding. Take it up now.",
    "an event": "Something happened on the ledger: it is in since_your_last_cycle.",
    "a person": "A person told you to work by yourself, or to carry on.",
    "a turn in a thread": "You have just taken a turn in a thread with a person. What you said and wrote there is "
                          "in what_you_said_in_threads. Where you told them you would take something up by "
                          "yourself, this is the cycle that takes it up.",
    "operations": "The installation's operator woke you. An operator is a person of the group's, acting on the "
                  "host, and what they say here is a person's word on what is next.",
}


def woke(on: str, said: str = "", by: str = "") -> dict[str, Any]:
    """What woke a cycle, as the cycle is shown it. A cycle that is not told
    cannot tell a lookup's return from the clock coming round."""
    told: dict[str, Any] = {"what": on}
    if on in WOKE:
        told["note"] = WOKE[on]
    if said:
        told["said"] = plain(said, 2000)
    if by:
        told["by"] = by
    return told


def shown(made: Prepared, now: datetime, address: str,
          seen: list[dict[str, str]] | None = None) -> dict[str, Any]:
    """What the turn is given, as data. `seen` is what code noticed
    (`noticed` above): observations for cat to weigh, never instructions."""
    grant = made.granted.record
    own_cap = int(grant.own_lines_share * grant.runs_per_window) if grant and grant.own_lines_share is not None else None
    granted: dict[str, Any] = {"granted": False, "why": made.granted.check} if grant is None else {
        "runs_in_this_window": grant.runs_per_window, "window_s": grant.window_s,
        "started_so_far": made.drawn.started,
        "left": max(0, grant.runs_per_window - made.drawn.started),
        "at_once": grant.runs_at_once, "out_now": made.drawn.out,
        "classes_you_may_start": list(grant.classes),
        **({"longest_run_s": grant.run_time_s} if grant.run_time_s is not None else {}),
        "on_lines_of_your_own": None if own_cap is None else {
            "may_start": own_cap, "started_so_far": made.drawn.on_its_own_lines,
            "left": max(0, own_cap - made.drawn.on_its_own_lines)},
    }
    if not made.spending.ok:
        # No amount is ever shown here: only that this holds, and that it is
        # neither cat's doing nor cat's to put right.
        granted = {**granted, "you_may_start_nothing_now": {
            "why": "the host's keeper of the spending says to stop, or has stopped saying",
            "said": made.spending.said or None,
            "this_is_not_yours_to_put_right": True,
            "what_people_ask_of_you": "goes on as always"}}

    def refused(view: View) -> dict[str, Any] | None:
        """What the blackboard refused here, and the checks it named.

        A request it refuses never enters the state table: its state is
        None, which the filter below drops, so the record reached cat as a
        title and nothing else and nothing ever looked at it again. #119 and
        #122 sat like that from 2026-12-16 to 2026-12-21 while cat worked
        around them. The refusal says exactly what was wrong, by name."""
        if view.state is not None or view.withdrawn:
            return None
        last = next((reply for _, reply in reversed(view.replies) if reply.enacted is False), None)
        if last is None:
            return None
        return {"what_was_refused": last.operation or "what was asked",
                "checks_it_failed": [str(one) for one in (last.failed_checks or [])][:6],
                "nothing_was_enacted": True,
                "so": "This is work you asked for and never got. Nothing else will pick it up."}

    def record(number: int) -> dict[str, Any]:
        view = made.views[number]
        run = view.runs.get(view.run_id or "")
        yours = by_cat_alone(view.filed_by)
        said = {"number": number, "title": view.issue.title[:120],
                "refused": refused(view),
                "kind": "known-not-so" if view.known else "answer" if view.answer else "request",
                "filed_by": "you" if yours else "a person",
                "state": view.known if view.known else view.state,
                "waits_for": "that person's go-ahead, which is not yours to give"
                if view.state == "briefed" and not yours and view.held is None else None,
                "outcome": getattr(run, "outcome", None) if run is not None else None,
                "the_blackboard_is_starting_it_again": True if starts_again(view) else None,
                "provisional": True if view.provisional else None,
                "came_from": lines_of.parents_of(view) or None,
                "assessed_by": sorted({who for (_, who) in view.assessments}) or None}
        return {name: value for name, value in said.items() if value is not None}

    def line(one: lines_of.Line) -> dict[str, Any]:
        heat = made.heats[one.root]
        held = [number for number in one.members if not made.views[number].withdrawn]
        return {"starts_at": one.root, "address": f"{address}/{one.root}",
                "whose": "your own" if one.cats_own else "a person's", **heat.said(),
                "running": one.running or None, "not_ended": one.open or None,
                "records": [record(number) for number in held[-RECORDS:]],
                **({"older_records_not_shown": len(held) - RECORDS} if len(held) > RECORDS else {})}

    # People's lines first, then by the heat each was judged to have, and
    # among those of one heat (the ones nobody has judged among them) the
    # one most lately touched.
    ordered = sorted(made.lines, key=lambda one: (made.heats[one.root].avoided, one.cats_own,
                                                  -made.heats[one.root].total, _untouched(made.heats[one.root]),
                                                  one.root))
    ends = (made.began + timedelta(seconds=made.report_every_s)
            if made.report_every_s is not None and made.began is not None else None)
    # Only the warmest lines are shown. A cycle's cost is what it is shown,
    # read again at every step of the turn, and a ledger grows without
    # bound; the ones left out are the coldest, and the count says how many.
    shown_lines, left_out = ordered[:LINES], max(0, len(ordered) - LINES)
    return {
        "now": now, "mode": made.mode,
        "stretch": {"began": made.began, "ends_by": ends, "cycle": made.cycle},
        "what_you_are_granted": granted,
        "said_at_the_last_clearance": made.direction or None,
        "your_last_decision": made.last or None,
        **({"your_reports_nobody_has_answered": {
            "how_many": len(made.reports_unread), "their_issues": made.reports_unread,
            **({"the_group_allows": grant.reports_unanswered,
                "at_that_many": "the report you write holds you until a person tells you to carry on"}
               if grant is not None and grant.reports_unanswered is not None else {}),
            "note": "A report of your own holds nothing up: carry on with what the newest one said you would do "
                    "next. Do not write another that says the same thing.",
        }} if made.reports_unread else {}),
        **({"you_are_resting": "You found nothing to take up, cycle after cycle, and nothing has been written "
                               "since. This cycle woke because something happened. If it gives you work, take "
                               "it up; if not, decide and say so. No report is needed for it."}
           if made.resting else {}),
        **({"what_code_noticed": {
            "these_are_observations_not_instructions": True,
            "seen": seen,
            "what_to_do_with_them": "Weigh them against the records themselves. Where you agree that it is "
                                    "time to report, do so with ask_for_a_meeting and say why in your own "
                                    "words. Where you disagree - a line is cold only because nothing has touched "
                                    "it, and you can see work on it that is unfinished - carry on and say so in "
                                    "your summary.",
        }} if seen else {}),
        "since_your_last_cycle": made.events or "nothing",
        "lines": [line(one) for one in shown_lines] or "none yet",
        **({"colder_lines_not_shown": {
            "how_many": left_out,
            "note": "The coldest lines are left out to keep this short. search_ledger finds any of them, and "
                    "read_request reads one by its number.",
        }} if left_out else {}),
    }


def _live(heat: heat_of.Heat, window_h: int) -> bool:
    """Whether a line draws attention now, which is what a notice about
    the whole of the work goes by: somebody judged it worth some, or marked
    it to keep, or work on it is out, or something happened on it in the
    time looked at. A line judged cold is not, whatever happened on it.
    This is about the state of the work and is no line's heat: a line long
    untouched and never judged is quiet, and not cold."""
    if heat.cold:
        return False
    return (heat.total > 0 or heat.decision == "keep" or any(one.rule == "work-is-out" for one in heat.applied)
            or (heat.untouched_h is not None and heat.untouched_h < window_h))


def _untouched(heat: heat_of.Heat) -> float:
    """How long a line has gone untouched, for ordering: one nothing ever happened on is last."""
    return heat.untouched_h if heat.untouched_h is not None else float("inf")


def _heat_said(heat: heat_of.Heat) -> str:
    """A line's heat in a sentence: the judgement, or that there is none yet."""
    return f"heat {heat.judged}" if heat.judged is not None else "not judged yet"


def decision(made: Prepared, now: datetime, *, woke_on: str, leads: list[dict[str, Any]] | None, summary: str,
             read: list[int], wrote: list[dict[str, Any]], drawn: lines_of.Drawn | None = None,
             intent_version: str = "") -> dict[str, Any]:
    """The decision record of a cycle. The model gives the lines it
    considered and why; everything else here is what the turn in fact did."""
    known = {line.root for line in made.lines}
    said: list[dict[str, Any]] = []
    for one in leads or []:
        root = one.get("line")
        why = plain(str(one.get("why") or ""), 400)
        if not isinstance(root, int) or root not in known or not why or any(root == had["line"] for had in said):
            continue
        heat = made.heats[root]
        said.append({"line": root, **({"heat": heat.judged} if heat.judged is not None else {}),
                     "rules": [rule.rule for rule in heat.applied],
                     "chosen": bool(one.get("chosen")), "why": why})
    after = drawn or made.drawn
    grant = made.granted.record
    record: dict[str, Any] = {
        "kind": "Decision", "contract_version": CONTRACT_VERSION, "cycle": made.cycle, "woke_on": woke_on,
        "read": sorted(set(read)),
        "wrote": [{"record": one["request"], "operation": one["operation"]} for one in wrote
                  if isinstance(one.get("request"), int) and one.get("operation") != "record_decision"],
        "leads": said, "summary": plain(summary, 1500) or "Nothing was said of this cycle.",
        "drawn": {"started": after.started, "out": after.out,
                  **({"granted": grant.runs_per_window} if grant is not None else {})},
        "decided_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if intent_version:
        record["intent_version"] = intent_version
    if made.granted.version:
        record["resources_version"] = made.granted.version
    return {name: value for name, value in record.items() if value not in ([], None)}


def choice_words(lead: Mapping[str, Any], cycle: int) -> str:
    """Why a cycle chose a line, as the comment that carries it reads. The
    sentence itself is cat's and the account is where it is placed; this
    says no more than which cycle it was."""
    noticed = ", ".join(lead.get("rules") or []) or "nothing"
    heat = f"judged {lead['heat']}" if lead.get("heat") is not None else "not judged yet"
    return (f"**Cycle {cycle}**: I gave this line my attention. "
            f"(Heat {heat}; code noticed: {noticed}.)\n\n{lead['why']}")


# ----------------------------------------------------------------------
# A meeting, and a report
# ----------------------------------------------------------------------

#: How many items waiting in cat's queue are more than it can take in.
OVERWHELMED = 25
#: The reasons cat itself gives for a meeting, in a cycle. The others are code's to see.
CATS_REASONS = ("a-failure-repeated", "a-key-claim-refuted", "intent-unclear")
REASONS = {
    "a-period": "I have worked as long as I go before reporting",
    "all-lines-cold": "no line of work is warm",
    "only-cats-own-lines-warm": "every line a person started or marked is cold, and only my own are warm",
    "waiting-on-people": "every warm line a person started waits on that person's own go-ahead",
    "nothing-to-take-up": "cycle after cycle I found nothing to start or write: the work may have wrapped, or it "
                          "may be waiting on a decision of yours that I cannot make",
    "overwhelmed": "more arrived than I could take in",
    # No longer given. It belonged to a count that began again at each
    # clearance; the counts are now over a window of the clock's, and being
    # out of room in one is a pause, not work that has wrapped.
    "resources-nearly-spent": "what RESOURCES grants was spent",
    "a-failure-repeated": "the same failure happened again",
    "a-key-claim-refuted": "a claim the work rested on was refuted",
    "intent-unclear": "the work reached a point the INTENT does not speak to",
}


def cats_to_act_on(line: lines_of.Line, views: Mapping[int, View]) -> bool:
    """Whether a line holds anything cat may itself do something with. False
    when every record of it that has not ended is a person's own request
    waiting for that person's go-ahead: cat may neither start those nor take
    their question up, so such a line is not work available to it."""
    open_now = [views[number] for number in line.members
                if number in views and not views[number].withdrawn and views[number].state not in states.FINAL]
    if not open_now:
        return True   # nothing open: what has returned is cat's to build on
    return not all(view.state == "briefed" and view.held is None and not by_cat_alone(view.filed_by)
                   for view in open_now)


#: Cycles in a row that start and write nothing before the stretch is one
#: with nothing to take up. Two: one idle cycle is a lull between results,
#: and the cycle that reports is itself a cycle a person is owed.
IDLE_CYCLES = 2


def noticed(made: Prepared, waiting: int = 0) -> list[dict[str, str]]:
    """What code notices about the state of the work, for cat to weigh.

    These were once verdicts: each ended the stretch before the model was
    asked anything. That made a weighted heuristic decide, which is not what
    it is for (kltm, 2026-12-20: the heat rules and the search rules "were
    not meant to be 'load bearing' - they are meant to help LLM cat to judge
    and evaluate, not to be hard rules"). On 2026-12-16 cat was held for four
    days by an unrelated fault; every line then aged past the heat window, so
    the first cycle after the hold was cleared found nothing warm and ended
    the stretch again - over cat's own written plan, in the report it had
    just filed, to retry the run that had failed. Code now says what it sees
    and cat decides what it means: where cat agrees it calls the meeting
    itself, with `ask_for_a_meeting`, and the reason a person reads is cat's.

    What is not here is what code still decides alone: a boundary that makes
    any action impossible (not autonomous, no grant, spending stopped), and
    `must_report` below, which is a bound on cat's own repetition."""
    grant = made.granted.record
    if made.mode != "autonomous" or grant is None:
        return []
    seen: list[dict[str, str]] = []

    def say(name: str) -> None:
        seen.append({"noticed": name, "what_it_means": REASONS.get(name, name)})

    if made.over:
        # The length cat works for before reporting of its own accord. It is
        # a promise to people about rhythm rather than a judgement about the
        # work, and it is soft so that a stretch in the middle of something
        # can finish the thought (kltm, 2026-12-20: "let's do the soft clock.
        # We can tighten later"). On 2026-12-16 it ended, on the clock, a
        # stretch with eleven cycles of live work in it.
        say("a-period")
    if waiting > OVERWHELMED:
        say("overwhelmed")
    if made.cycle <= 1 or not made.lines or made.drawn.out or any(line.running for line in made.lines):
        return seen   # a stretch that has only begun, or with work out, is not quiet yet
    warm = [line for line in made.lines if _live(made.heats[line.root], made.window_h)]
    if not warm:
        say("all-lines-cold")
    elif all(line.cats_own for line in warm):
        say("only-cats-own-lines-warm")
    # A line whose every open record waits on its own person's go-ahead is
    # warm and is not work cat may do. Counting it as work left cat awake
    # every five minutes with nothing it could act on, and no reason to
    # report that (2026-12-11, the stretch of 23:35 UTC).
    elif not any(cats_to_act_on(one, made.views) for one in warm):
        say("waiting-on-people")
    return seen


def must_report(made: Prepared) -> str | None:
    """The one thing code still ends a stretch for, without asking cat.

    It is not a judgement about the work: it counts cat's own. Cat said
    there was nothing to take up, cycle after cycle, where nothing else is
    the matter - the lines are warm, a person started them, and there are
    records cat could in principle act on. Its reason for not acting is its
    own and stays in its summary; that it did nothing, again, is a fact, and
    this is how enough of them reach a person. Without it cat waits for the
    clock, which on 2026-12-14 meant an hour and a half of waking every
    twenty minutes to decide again that it had no move."""
    if made.mode != "autonomous" or made.granted.record is None:
        return None
    # Said once. A cat that has reported it has nothing to take up, and has
    # written nothing since, is resting; the same report again tells nobody
    # anything, and before 2026-12-21 it was the hold that prevented it.
    if made.resting:
        return None
    return "nothing-to-take-up" if made.idle >= IDLE_CYCLES else None


def facts(made: Prepared) -> dict[str, Any]:
    """What code says in a report, from the records alone."""
    began = made.began
    inside = (lambda at: began is None or at >= began)

    def title(view: View) -> str:
        return view.issue.title[:100]

    own, waits, provisional, disputed, marks, incidents, running = [], [], [], [], [], [], []
    for number, view in sorted(made.views.items()):
        launched = [reply for _, reply in view.replies if reply.enacted and reply.operation is not None
                    and reply.event.event_kind == "launch-recorded" and by_cat_alone(reply.event.asked_by)
                    and inside(reply.event.time)]
        run = view.runs.get(view.run_id or "")
        if launched:
            mine = next((getattr(one.value, "value", one.value) for (at, who), one in view.assessments.items()
                         if at == view.run_id and not who.startswith("person:")), None)
            own.append({"number": number, "title": title(view), "state": view.state,
                        "outcome": getattr(run, "outcome", None), "cats_assessment": mine})
        avoided = getattr(lines_of.marks_on(number, made.views).get("decision"), "mark", None) == "avoid"
        if view.state == "briefed" and view.held is None and not by_cat_alone(view.filed_by) and not avoided:
            waits.append({"number": number, "title": title(view)})
        if view.known and view.provisional and not view.withdrawn:
            provisional.append({"number": number, "title": title(view), "known": view.known})
        if view.state in ("launching", "running"):
            running.append({"number": number, "title": title(view)})
        for _, reply in view.replies:
            if not reply.enacted or not inside(reply.event.time):
                continue
            kind = str(getattr(reply.event.event_kind, "value", reply.event.event_kind))
            if reply.assessment is not None and getattr(reply.assessment.value, "value", reply.assessment.value) == "disputed":
                disputed.append({"number": number, "title": title(view),
                                 "by": "a person" if by_a_person(reply.event.asked_by) else "cat"})
            if kind == "mark-set" and by_a_person(reply.event.asked_by) and reply.mark is not None:
                marks.append({"number": number, "title": title(view),
                              "mark": getattr(reply.mark.mark, "value", reply.mark.mark), "heat": reply.mark.heat})
            if kind == "incident-opened" and reply.incident is not None:
                incidents.append({"number": number, "incident": reply.incident.issue})
    return {"started_by_cat": own, "waiting_for_a_persons_go_ahead": waits, "provisional_for_a_person_to_confirm": provisional,
            "disputed": disputed, "marks_people_set": marks, "incidents": incidents, "still_running": running,
            "your_draft_kits": made.drafts}


#: What cat is told follows the report it is writing, by `mode.after_report`.
AFTER = {
    "holds": "You hold: you start nothing by yourself until a person tells you to carry on. Say plainly what "
             "you need from them.",
    "carries-on": "Nothing is held up. You carry on with what `proposes` says you will do first, so write it as "
                  "a plan you will act on.",
    "rests": "Nothing is held up, and you have nothing to take up: you start again when something happens. Say "
             "what would give you work.",
    "holds-unanswered": "You hold after this report: with it, as many of your reports stand unanswered as the "
                        "group allows. Say plainly what a person should read first, and what you would do next.",
}


def report_shown(made: Prepared, now: datetime, address: str, kind: str, after: str = "") -> dict[str, Any]:
    """What the turn that writes a report is given."""
    state = shown(made, now, address)
    state.pop("your_last_decision", None)
    state.pop("since_your_last_cycle", None)
    state.pop("your_reports_nobody_has_answered", None)
    state.pop("you_are_resting", None)
    return {"a_report_is_to_be_written": kind,
            **({"after_this_report": AFTER[after]} if after in AFTER else {}), **state,
            "your_decisions_in_this_stretch": [{"cycle": number, "decided": text}
                                               for number, text in sorted(made.decisions.items())] or "none",
            "what_code_will_add_to_the_report": facts(made)}


def standing(made: Prepared, now: datetime, address: str) -> dict[str, Any]:
    """The whole of the work as it stands, as data, for the turn a person
    asked about it (`tools.read_the_work`). It is what a cycle is shown,
    without what only a cycle acts on, and with what code reads from the
    records: what waits for a person, what is disputed, what is running.
    Nothing in it says how to answer."""
    state = shown(made, now, address)
    for name in ("since_your_last_cycle", "what_code_noticed", "your_reports_nobody_has_answered",
                 "you_are_resting", "your_last_decision"):
        state.pop(name, None)
    dashboard = f"{address.rsplit('/issues', 1)[0]}/blob/main/DASHBOARD.md"
    given = {
        **state,
        **({"you_are_resting": True} if made.resting else {}),
        "what_you_decided_in_your_cycles_this_stretch": [
            {"cycle": number, "decided": text} for number, text in sorted(made.decisions.items())] or "nothing yet",
        **({"reports_of_yours_nobody_has_answered": [f"{address}/{number}" for number in made.reports_unread]}
           if made.reports_unread else {}),
        "from_the_records": facts(made),
        "every_line_is_listed_at": dashboard,
    }
    # What is not so is left out, not given as nothing.
    return json.loads(json.dumps({name: value for name, value in given.items() if value is not None}, default=str))


def because(reason: str, why: str = "") -> str:
    """Why a report was written, as a person reads it. Where cat gave its
    reason in its own words those are what is said: a sentence of code's
    for a reason from the list is true only where code saw it, and cat may
    name one for something code never looked at."""
    return plain(why, 600).rstrip(". ") or REASONS.get(reason, reason)


def report_text(made: Prepared, now: datetime, address: str, kind: str, said: dict[str, Any],
                reason: str = "", intent_version: str = "", after: str = "holds", why: str = "") -> str:
    """A report as it is recorded: what cat says, in its sections, and what
    code adds from the records. The two are kept apart, and said to be.
    `why` is cat's own reason for it, where cat called for it."""
    def link(number: int) -> str:
        return f"[#{number}]({address}/{number})"

    # `address` is the ledger's issues; the dashboard is a file of the same
    # repository, which the blackboard keeps current.
    dashboard = f"[DASHBOARD.md]({address.rsplit('/issues', 1)[0]}/blob/main/DASHBOARD.md)"

    def section(head: str, text: str) -> list[str]:
        return [f"## {head}", "", plain(text, 6000) or "_Nothing was said here._", ""]

    def listed(head: str, rows: list[str], none: str = "") -> list[str]:
        if not rows and not none:
            return []
        return [f"### {head}", "", *(rows or [none]), ""]

    grant = made.granted.record
    held = after == "holds"
    unanswered = after == "holds-unanswered"
    head = ("The meeting's report" if held else "cat's report") if kind == "meeting" else "A status report"
    out = [f"# {head}", ""]
    about = []
    if made.began is not None:
        ran = made.cycles_so_far
        about.append(f"The stretch began {made.began.strftime('%Y-%m-%d %H:%M')} UTC, and this was written "
                     f"{now.strftime('%Y-%m-%d %H:%M')} UTC, after "
                     f"{ran} {'cycle' if ran == 1 else 'cycles'}. "
                     "Why each cycle chose a line of work is in the account of that work.")
    else:
        about.append(f"Written {now.strftime('%Y-%m-%d %H:%M')} UTC. No stretch of autonomous mode is under way "
                     f"(the mode is `{made.mode}`).")
    if reason and plain(why, 600):
        about.append(f"{'cat called the meeting' if held else 'cat wrote this report'}, and gave its reason "
                     f"as: {because(reason, why)}.")
    elif reason:
        about.append(f"{'The meeting was called' if held else 'cat wrote this report'} because "
                     f"{because(reason)}.")
    if grant is not None and made.began is not None:
        about.append(f"cat started {made.drawn.started} of the {grant.runs_per_window} runs RESOURCES grants in "
                     f"a window (read at `{made.granted.version[:7]}`); {made.drawn.out} are out.")
    if intent_version:
        about.append(f"It worked under INTENT as of `{intent_version[:7]}`.")
    short = str(said.get("in_short") or "").strip()
    if short:
        out += ["> " + "\n> ".join(short.splitlines()), ""]

    # What a person can act on comes first: what cat proposes, and what is
    # waiting on somebody. What was done, what the records now say, and how
    # the stretch itself ran follow it (kltm, 2026-12-21: "put the interesting
    # parts first (summaries, suggestions, etc) and do the detailed notes
    # next"). The first reports read the other way round, and the proposal -
    # the one paragraph needing an answer - was the fifth heading down.
    given = facts(made)
    out += section("What cat proposes", str(said.get("proposes") or ""))
    asks = ([f"- {link(one['number'])} {one['title']}: recorded by cat as {one['known']}, provisional until a "
             "person confirms it" for one in given["provisional_for_a_person_to_confirm"]]
            + [f"- {link(one['number'])} {one['title']}: waits for its person's go-ahead"
               for one in given["waiting_for_a_persons_go_ahead"]]
            + [f"- {link(one['number'])} {one['title']}: its result is disputed by {one['by']}"
               for one in given["disputed"]])
    out += ["## For a person to answer", "", *(asks or ["Nothing."]), ""]
    if kind == "meeting" and unanswered:
        most = grant.reports_unanswered if grant is not None else None
        out += [(f"With this one, as many of cat's reports stand unanswered as the group's RESOURCES allows"
                 f"{f' ({most})' if most else ''}, so cat starts nothing by itself until a person tells it to "
                 "carry on. Tell cat so in a channel thread, in your own words: a go-ahead, or what to do "
                 "differently, which cat takes as its direction for the stretch that follows. Telling cat to "
                 "stop working by itself ends it instead. Nothing need be said here: this report is a record, "
                 "and cat does not read it back."), ""]
    elif kind == "meeting" and not held:
        what = ("cat has nothing to take up just now, and starts again when something happens: a result, a "
                "request, or a person's word on what is next." if after == "rests" else
                "cat carries on with what it proposes above, within what RESOURCES grants.")
        out += [(f"This report holds nothing up. {what} Any person may tell cat in a channel thread to hold, or "
                 "what to do differently, which cat takes as its direction from then on. Telling cat to stop "
                 "working by itself ends it instead. Nothing need be said here: this report is a record, and "
                 "cat does not read it back."), ""]
    elif kind == "meeting":
        out += [("cat starts nothing by itself until a person tells it to carry on. Tell cat so in a channel "
                 "thread, in your own words: a go-ahead, or what to do differently, which cat takes as its "
                 "direction for the stretch that follows. Telling cat to stop working by itself ends it instead. "
                 "Nothing need be said here: this report is a record, and cat does not read it back."), ""]
    out += section("What was done, and what was found", str(said.get("found") or ""))
    out += section("What failed, and why", str(said.get("failed") or ""))

    out += ["## What changed", "",
            "_Down to here is cat's own words; what follows code put together from the ledger._", ""]

    # Every line with its heat is the dashboard's job, and the blackboard
    # keeps that current. A report says what moved in this stretch and
    # points at the rest: the first one listed forty-one lines, thirty-eight
    # of them the system's own test requests at the same heat, and the two
    # real lines were lost in it (kltm, 2026-12-11: "the 'From the records'
    # section it already pretty unreadable and should probably be reduced or
    # folded away").
    warm = [one for one in made.lines if _live(made.heats[one.root], made.window_h)]
    hottest = sorted(warm, key=lambda one: (-made.heats[one.root].total, _untouched(made.heats[one.root]),
                                            one.root))[:WARMEST]
    if hottest:
        out += listed("The warmest lines of work now", [
            f"- {link(one.root)} {made.views[one.root].issue.title[:90]}: "
            f"{_heat_said(made.heats[one.root])}, {'cat' if one.cats_own else 'a person'} started it"
            for one in hottest])
    out += ["", (f"Of {len(made.lines)} line{'s' if len(made.lines) != 1 else ''} of work, {len(warm)} "
                 f"{'is' if len(warm) == 1 else 'are'} warm. Every line "
                 f"is on the dashboard: {dashboard}."), ""]
    out += listed("What cat started by itself in this stretch", [
        f"- {link(one['number'])} {one['title']}: {one['outcome'] or one['state']}"
        + (f"; cat's own assessment: {one['cats_assessment']}" if one["cats_assessment"] else "")
        for one in given["started_by_cat"]], "Nothing.")
    out += listed("Marks people set in this stretch", [
        f"- {link(one['number'])} {one['title']}: {one['mark']}" + (f" (judged {one['heat']})" if one["heat"] is not None else "")
        for one in given["marks_people_set"]])
    out += listed("Draft kits cat wrote", [
        f"- `{one['name']}`: {str(one.get('description') or '')[:200]} — in cat's notebook at "
        f"`{one.get('path') or ''}`; a person makes it the group's by a pull request in the kits repository"
        for one in given["your_draft_kits"]])
    out += listed("Incidents", [f"- on {link(one['number'])}: incident {link(one['incident'])}"
                               for one in given["incidents"]])
    out += listed("Still running", [f"- {link(one['number'])} {one['title']}" for one in given["still_running"]])
    out += ["## About this report", "", " ".join(one for one in about if one), ""]
    return "\n".join(out).rstrip() + "\n"


def report_title(made: Prepared, now: datetime, kind: str) -> str:
    """The title of the issue a report is opened as."""
    when = now.strftime("%Y-%m-%d %H:%M")
    if kind != "meeting":
        return f"A status report, {when} UTC"
    cycles = made.cycles_so_far
    ran = f", {cycles} {'cycle' if cycles == 1 else 'cycles'}" if cycles else ""
    return f"cat's report, {when} UTC{ran}"
