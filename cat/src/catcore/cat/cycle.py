"""What cat is shown at the start of a cycle of autonomous mode, and the
decision record it leaves at the end.

A cycle is a turn no person started. Before the model is asked anything,
code reads the ledger and prepares what the turn is given: the mode and the
stretch, what RESOURCES grants and how much of it cat has drawn, the lines
of work with the heat of each and the rules that gave it, what happened
since the last cycle, and what the person who cleared the last meeting said
is next. The model judges; it does not gather.

After the turn, code writes the decision record: the lines the model says
it considered and why, with what was read, what was written, and what was
drawn filled in from what the turn in fact did.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from catcore.blackboard import heat as heat_of
from catcore.blackboard import lines as lines_of
from catcore.blackboard import spending as spending_of
from catcore.blackboard.client import Client
from catcore.blackboard.documents import Granted
from catcore.blackboard.view import View, by_a_person, by_cat_alone, stretch_began
from catcore.contracts import CONTRACT_VERSION, markers, states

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
    #: The record of the stretch under way, when it began, and which cycle of it this is.
    stretch: int | None = None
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
    #: The issue that holds the mode.
    mode_at: int | None = None
    #: In a meeting: why cat called it, when cat did. Empty when a person called it.
    reason: str = ""
    #: cat's own draft kits, each as its notebook's index gives it.
    drafts: list[dict[str, Any]] = field(default_factory=list)
    unknown_rules: tuple[str, ...] = ()

    @property
    def over(self) -> bool:
        """cat has worked as long as it goes before reporting of its own
        accord. False where the installation sets no such length: a stretch
        is then as long as the work is, and ends when it has wrapped."""
        return (self.report_every_s is not None and self.began is not None
                and self._now - self.began > timedelta(seconds=self.report_every_s))

    _now: datetime = field(default_factory=datetime.now)


def prepare(client: Client, organization: str, now: datetime, *, intent: str | None = None,
            since: datetime | None = None, whatever_the_mode: bool = False,
            spending_path: str | None = None, report_every_s: int | None = None) -> Prepared:
    """Read the ledger, and reckon what a cycle is given. `since` is when
    the last cycle was prepared; with none, the stretch's start. Outside a
    stretch nothing more than the mode is read, unless a report asks for
    the lines whatever the mode."""
    made = Prepared(_now=now, report_every_s=report_every_s)
    mode_view = client.mode_view()
    if mode_view is None:
        return made
    made.mode, made.mode_at = mode_view.mode or "event-driven", mode_view.number
    called = next((reply for _, reply in reversed(mode_view.replies)
                   if reply.enacted and reply.event.event_kind == "meeting-called"), None)
    if made.mode == "meeting" and called is not None and called.meeting_reason is not None:
        made.reason = str(getattr(called.meeting_reason, "value", called.meeting_reason))
    began = stretch_began(mode_view)
    under_way = made.mode in ("autonomous", "meeting") and mode_view.stretch is not None and began is not None
    if not under_way and not whatever_the_mode:
        return made
    made.granted = client.resources(organization)
    made.spending = spending_of.read(spending_path, now)
    if made.granted.record is not None:
        made.window_from = now - timedelta(seconds=made.granted.record.window_s)
    if under_way:
        made.stretch, made.began = mode_view.stretch, began
        # What a person last said about what to do next: a clearance, or
        # turning the mode on, whichever came last, and only within this
        # stretch. Before this, direction came from a clearance alone and
        # outlived the stretch it was given for: a one-word "hold" given at
        # one meeting was still being obeyed two stretches later, while the
        # words of the comment that turned the mode on were never shown at
        # all (2026-12-12).
        said_by_a_person = [reply for _, reply in mode_view.replies
                            if reply.enacted and reply.event.time >= began
                            and str(getattr(reply.event.event_kind, "value", reply.event.event_kind))
                            in ("meeting-cleared", "mode-set")]
        latest = said_by_a_person[-1] if said_by_a_person else None
        said = mode_view.source(latest.answers) if latest is not None else None
        made.direction = plain(getattr(said, "body", "") or "", 1500)
        stretch_view = client.read(made.stretch)
        made.cycle = max(stretch_view.decisions, default=0) + 1
        for number, node in sorted(stretch_view.decisions.items()):
            carried = (markers.find(markers.ASK, getattr(stretch_view.source(node), "body", "") or "") or {})
            made.decisions[number] = plain(str((carried.get("decision") or {}).get("summary") or ""), 1500)
        made.last = made.decisions[max(made.decisions)] if made.decisions else ""

    made.views = {number: view for number, view in client.records(now - timedelta(days=LINES_DAYS)).items()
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
    made.unknown_rules = given.unknown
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

    written = {one["request"] for one in wrote if isinstance(one.get("request"), int)} - {made.stretch}
    return lines_of.drawn(sorted(set(made.views) | written), view_of, made.window_from or made.began)


def shown(made: Prepared, now: datetime, address: str) -> dict[str, Any]:
    """What the turn is given, as data."""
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

    def record(number: int) -> dict[str, Any]:
        view = made.views[number]
        run = view.runs.get(view.run_id or "")
        yours = by_cat_alone(view.filed_by)
        said = {"number": number, "title": view.issue.title[:120],
                "kind": "known-not-so" if view.known else "answer" if view.answer else "request",
                "filed_by": "you" if yours else "a person",
                "state": view.known if view.known else view.state,
                "waits_for": "that person's go-ahead, which is not yours to give"
                if view.state == "briefed" and not yours and view.held is None else None,
                "outcome": getattr(run, "outcome", None) if run is not None else None,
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

    ordered = sorted(made.lines, key=lambda one: (made.heats[one.root].avoided, one.cats_own,
                                                  -made.heats[one.root].total, one.root))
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
        "since_your_last_cycle": made.events or "nothing",
        "lines": [line(one) for one in shown_lines] or "none yet",
        **({"colder_lines_not_shown": {
            "how_many": left_out,
            "note": "The coldest lines are left out to keep this short. search_ledger finds any of them, and "
                    "read_request reads one by its number.",
        }} if left_out else {}),
    }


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
        said.append({"line": root, "heat": heat.total, "rules": [rule.rule for rule in heat.applied],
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


def words(record: dict[str, Any]) -> str:
    """A decision record, as a person reads it."""
    out = [f"**Cycle {record['cycle']}**, started by {record['woke_on']}.", "", record["summary"]]
    if record.get("leads"):
        out.append("")
    for lead in record.get("leads", []):
        rules = ", ".join(lead.get("rules") or []) or "no rule applied"
        out.append(f"- Line #{lead['line']} (heat {lead.get('heat')}: {rules}): "
                   f"{'given attention' if lead['chosen'] else 'left'}. {lead['why']}")
    wrote = record.get("wrote") or []
    if wrote:
        out += ["", "Written in this cycle: " + ", ".join(f"`{one['operation']}` on #{one['record']}" for one in wrote) + "."]
    drawn = record.get("drawn") or {}
    if drawn:
        of = f" of {drawn['granted']}" if drawn.get("granted") is not None else ""
        out += ["", f"Runs cat has started by itself in this stretch: {drawn.get('started')}{of}; out now: {drawn.get('out')}."]
    return "\n".join(out)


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


def meeting_reason(made: Prepared, waiting: int = 0) -> str | None:
    """Why a meeting is due, as code sees it from the state of the work, or
    None. Quiescence comes from heat: what directs attention also ends a
    stretch. The length cat works for is the backstop, for when heat never
    falls; it is cat's own, from the installation's settings, and where none
    is set a stretch has no length.

    Being out of room in the grant's window is not here. It was, while the
    grant counted per stretch and the count began again at each clearance;
    over a window of the clock's it would have cat report again the moment a
    person cleared the last report, and again, until the window rolled. Out
    of room is a pause, not work that has wrapped."""
    grant = made.granted.record
    if made.mode != "autonomous" or grant is None:
        return None
    if made.over:
        return "a-period"
    if waiting > OVERWHELMED:
        return "overwhelmed"
    if made.cycle <= 1 or not made.lines or made.drawn.out or any(line.running for line in made.lines):
        return None   # a stretch that has only begun, or with work out, is not quiet yet
    warm = [line for line in made.lines if not made.heats[line.root].cold]
    if not warm:
        return "all-lines-cold"
    if all(line.cats_own for line in warm):
        return "only-cats-own-lines-warm"
    # A line whose every open record waits on its own person's go-ahead is
    # warm and is not work cat may do. Counting it as work left cat awake
    # every five minutes with nothing it could act on, and no reason to
    # report that (2026-12-11, the stretch of 23:35 UTC).
    if not any(cats_to_act_on(one, made.views) for one in warm):
        return "waiting-on-people"
    return None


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


def report_shown(made: Prepared, now: datetime, address: str, kind: str) -> dict[str, Any]:
    """What the turn that writes a report is given."""
    state = shown(made, now, address)
    state.pop("your_last_decision", None)
    state.pop("since_your_last_cycle", None)
    return {"a_report_is_to_be_written": kind, **state,
            "your_decisions_in_this_stretch": [{"cycle": number, "decided": text}
                                               for number, text in sorted(made.decisions.items())] or "none",
            "what_code_will_add_to_the_report": facts(made)}


def status_said(made: Prepared, address: str, said: dict[str, Any]) -> str:
    """Where the work stands, as cat says it in the thread a person asked
    in. This is the whole of a status report: nothing is written for it
    (kltm, 2026-12-12: "when I ask for a status, I'm happy with cat just
    telling me what is going on in a thread")."""
    out = []
    short = plain(str(said.get("in_short") or "").strip(), 600)
    if short:
        out.append(short)
    for head, key in (("", "found"), ("*What has not worked:* ", "failed"), ("*cat proposes:* ", "proposes")):
        text = plain(str(said.get(key) or "").strip(), 1200)
        if text:
            out.append(head + text)
    if not out:
        out.append("cat could not say where the work stands.")
    standing = []
    if made.began is not None:
        standing.append(f"The stretch began {made.began.strftime('%Y-%m-%d %H:%M')} UTC")
        grant = made.granted.record
        if grant is not None:
            standing.append(f"{made.drawn.started} of {grant.runs_per_window} runs started, {made.drawn.out} out")
    else:
        standing.append(f"No stretch is under way (the mode is `{made.mode}`)")
    dashboard = f"{address.rsplit('/issues', 1)[0]}/blob/main/DASHBOARD.md"
    out.append(f"_{'; '.join(standing)}. <{dashboard}|The dashboard> has every line. "
               f"Nothing has stopped, and nothing was written for this._")
    return "\n\n".join(out)


def report_text(made: Prepared, now: datetime, address: str, kind: str, said: dict[str, Any],
                reason: str = "", intent_version: str = "") -> str:
    """A report as it is recorded: what cat says, in its sections, and what
    code adds from the records. The two are kept apart, and said to be."""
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
    head = "The meeting's report" if kind == "meeting" else "A status report"
    out = [f"# {head}", ""]
    about = []
    if made.began is not None:
        about.append(f"The stretch began {made.began.strftime('%Y-%m-%d %H:%M')} UTC, and this was written "
                     f"{now.strftime('%Y-%m-%d %H:%M')} UTC, after {max(made.decisions, default=0)} cycles; "
                     f"each cycle's decision record is at {link(made.stretch)}." if made.stretch else "")
    else:
        about.append(f"Written {now.strftime('%Y-%m-%d %H:%M')} UTC. No stretch of autonomous mode is under way "
                     f"(the mode is `{made.mode}`).")
    if reason:
        about.append(f"The meeting was called because {REASONS.get(reason, reason)}.")
    if grant is not None and made.began is not None:
        about.append(f"cat started {made.drawn.started} of the {grant.runs_per_window} runs RESOURCES grants in "
                     f"a window (read at `{made.granted.version[:7]}`); {made.drawn.out} are out.")
    if intent_version:
        about.append(f"It worked under INTENT as of `{intent_version[:7]}`.")
    short = str(said.get("in_short") or "").strip()
    if short:
        out += ["> " + "\n> ".join(short.splitlines()), ""]
    out += [" ".join(one for one in about if one), "",
            ("What follows is cat's own words, down to \"What changed\", which code put together from the "
             "ledger."), ""]
    out += section("What was done, and what was found", str(said.get("found") or ""))
    out += section("What failed, and why", str(said.get("failed") or ""))
    out += section("What cat proposes", str(said.get("proposes") or ""))

    given = facts(made)
    out += ["## What changed", ""]

    # Every line with its heat is the dashboard's job, and the blackboard
    # keeps that current. A report says what moved in this stretch and
    # points at the rest: the first one listed forty-one lines, thirty-eight
    # of them the system's own test requests at the same heat, and the two
    # real lines were lost in it (kltm, 2026-12-11: "the 'From the records'
    # section it already pretty unreadable and should probably be reduced or
    # folded away").
    warm = [one for one in made.lines if not made.heats[one.root].cold]
    hottest = sorted(warm, key=lambda one: (-made.heats[one.root].total, one.root))[:WARMEST]
    if hottest:
        out += listed("The warmest lines of work now", [
            f"- {link(one.root)} {made.views[one.root].issue.title[:90]}: heat "
            f"{made.heats[one.root].total}, {'cat' if one.cats_own else 'a person'} started it"
            for one in hottest])
    out += ["", (f"Of {len(made.lines)} line{'s' if len(made.lines) != 1 else ''} of work, {len(warm)} "
                 f"{'is' if len(warm) == 1 else 'are'} warm. Every line, with the rules that gave it its heat, "
                 f"is on the dashboard: {dashboard}."), ""]
    out += listed("What cat started by itself in this stretch", [
        f"- {link(one['number'])} {one['title']}: {one['outcome'] or one['state']}"
        + (f"; cat's own assessment: {one['cats_assessment']}" if one["cats_assessment"] else "")
        for one in given["started_by_cat"]], "Nothing.")
    asks = ([f"- {link(one['number'])} {one['title']}: recorded by cat as {one['known']}, provisional until a "
             "person confirms it" for one in given["provisional_for_a_person_to_confirm"]]
            + [f"- {link(one['number'])} {one['title']}: waits for its person's go-ahead"
               for one in given["waiting_for_a_persons_go_ahead"]]
            + [f"- {link(one['number'])} {one['title']}: its result is disputed by {one['by']}"
               for one in given["disputed"]])
    out += listed("For a person to answer", asks, "Nothing.")
    out += listed("Marks people set in this stretch", [
        f"- {link(one['number'])} {one['title']}: {one['mark']}" + (f" ({one['heat']:+d})" if one["heat"] else "")
        for one in given["marks_people_set"]])
    out += listed("Draft kits cat wrote", [
        f"- `{one['name']}`: {str(one.get('description') or '')[:200]} — in cat's notebook at "
        f"`{one.get('path') or ''}`; a person makes it the group's by a pull request in the kits repository"
        for one in given["your_draft_kits"]])
    out += listed("Incidents", [f"- on {link(one['number'])}: incident {link(one['incident'])}"
                               for one in given["incidents"]])
    out += listed("Still running", [f"- {link(one['number'])} {one['title']}" for one in given["still_running"]])
    if kind == "meeting":
        out += ["## To clear this report", "",
                ("cat starts nothing by itself until a person clears it. Any person does, by a comment on this "
                "issue in their own words (a go-ahead, or a change of direction), or by telling cat in a channel "
                "thread. Turning autonomous mode off is `/event-driven`, here."), ""]
    return "\n".join(out).rstrip() + "\n"
