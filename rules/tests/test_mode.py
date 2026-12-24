"""Whether cat works by itself, which is cat's own state.

The blackboard holds the ledger and the runner resources, and cat is one
consumer of that API (kltm, 2026-12-13). So no issue holds the mode, nothing
on the ledger says what it is, and what the blackboard needs of cat is that a
launch is cat's own and how much cat started inside the grant's window. What
an earlier release opened for the mode, or for a stretch, is left exactly as
it stands.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from catcore.blackboard.view import REPORT_LABEL, report_of
from catcore.cat import mode as mode_of
from catcore.cat.store import Store
from catcore.contracts import CONTRACT_VERSION, markers
from catcore.rules.blackboard import Blackboard

from .board import OWN, MemoryLedger, ask, brief
from .drive import RESEARCHER, SETTINGS, grant, make, say, view

CAT = SETTINGS.cat.account
ANA = {"actor_class": "person", "person": "Ana Lopez", "message": "https://example.slack.com/archives/C1/p1"}
LONG_AGO = timedelta(days=30)
AT = datetime.fromisoformat("2026-12-13T12:00:00+00:00")


def opened() -> tuple[MemoryLedger, Blackboard]:
    """An installation after its first round."""
    ledger, board = make()
    grant(ledger)
    board.tick()
    return ledger, board


def briefed(ledger: MemoryLedger, board: Blackboard, own: bool = False) -> int:
    """A request with a Brief: a person's, or one cat filed by itself."""
    title, text = "Which pathways does crotamine act on?", "Please find out."
    if own:
        request = {"kind": "Request", "contract_version": "0.1", "title": title, "ask": text,
                   "asker": {"actor_class": "cat", "account": CAT}}
        text += "\n\n" + ask("submit_request", request=request)
    number = ledger.opens(title, text, author=CAT if own else "a-researcher")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number)), author=CAT if own else "a-researcher")
    return number


def last(ledger: MemoryLedger, number: int):  # type: ignore[no-untyped-def]
    return view(ledger, number).replies[-1][1]


def kinds(ledger: MemoryLedger, number: int) -> list[str]:
    return [reply.event.event_kind for _, reply in view(ledger, number).replies]


# ----------------------------------------------------------------------
# The blackboard knows nothing of it
# ----------------------------------------------------------------------


def test_the_blackboard_opens_no_issue_for_the_mode_and_keeps_none() -> None:
    ledger, board = opened()
    assert not ledger.labelled("kind:mode"), "no issue holds the mode"
    assert not hasattr(board, "mode"), "the blackboard does not keep the mode"
    # Nor does the page of the state of the work publish it.
    page = ledger.read(board.ledger_name, "DASHBOARD.md").decode()
    assert "Mode:" not in page
    # A second round, and a service started again, open nothing either.
    board.tick()
    again = Blackboard(ledger, SETTINGS, {"Researcher": RESEARCHER}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None)
    again.tick()
    assert not ledger.labelled("kind:mode")


def test_a_go_ahead_cat_gives_by_itself_rests_on_the_grant_and_not_on_any_mode() -> None:
    """What bounds a launch of cat's own is the grant, the spending, and
    whose request it is. Whether cat is working by itself at all is cat's
    own state, which the blackboard neither reads nor refuses on."""
    ledger, board = opened()
    number = briefed(ledger, board, own=True)
    say(ledger, board, number, ask("approve_launch"), author=CAT)
    assert view(ledger, number).state == "launching"
    # A request a person filed stays that person's to start.
    theirs = briefed(ledger, board)
    say(ledger, board, theirs, ask("approve_launch"), author=CAT)
    assert [c.name for c in last(ledger, theirs).failed_checks] == ["launch.a-persons-to-start"]


def test_an_issue_an_earlier_release_opened_for_the_mode_is_left_as_it_stands() -> None:
    ledger, board = opened()
    record = {"kind": "Mode", "contract_version": CONTRACT_VERSION, "ledger": board.ledger_name,
              "opened_at": "2026-12-11T00:00:00Z"}
    number = ledger.opens("The mode of this installation",
                          "This issue held the mode.\n\n" + markers.encode(markers.MODE, record), author=OWN)
    ledger.labels_by_hand(number, ("kind:mode",))
    body, comments = ledger.issue(number).body, len(ledger.issue(number).comments)
    # Nothing said on it is answered, and nothing about it is put back.
    say(ledger, board, number, "/autonomous")
    say(ledger, board, number, ask("set_mode", mode="autonomous", asked_for=ANA), author=CAT)
    ledger.closes(number)
    board.sweep(ledger.now() - LONG_AGO)
    issue = ledger.issue(number)
    assert len(issue.comments) == comments + 2 and not view(ledger, number).replies
    assert issue.body == body and not issue.open


# ----------------------------------------------------------------------
# A report is an artifact cat creates
# ----------------------------------------------------------------------


def test_cat_opens_an_issue_for_its_report_and_the_blackboard_leaves_the_words_alone() -> None:
    ledger, board = opened()
    record = {"kind": "Report", "contract_version": CONTRACT_VERSION, "ledger": board.ledger_name,
              "opened_at": "2026-12-13T12:00:00Z", "report_kind": "meeting", "cycles": 3}
    text = "# cat's report\n\nWhat was done, and what was found."
    number = ledger.opens("cat's report, 2026-12-13 12:00 UTC",
                          text + "\n\n" + markers.encode(markers.REPORT, record), author=CAT)
    board.input(number)
    board.sweep(ledger.now() - LONG_AGO)
    issue = ledger.issue(number)
    assert report_of(issue, CAT) is not None
    # Labelled, which is form; and the words are untouched, which is content.
    assert REPORT_LABEL in issue.labels
    assert issue.body.startswith(text) and not view(ledger, number).replies
    # A person saying something there asks the blackboard for nothing: they tell cat.
    say(ledger, board, number, "Carry on, but look at the second pathway first.")
    assert not view(ledger, number).replies
    # And a report is not a record of work: it gets no account.
    assert "## What this is" not in issue.body


def test_a_report_is_cats_alone_and_is_not_read_from_another_account() -> None:
    ledger, board = opened()
    record = {"kind": "Report", "contract_version": CONTRACT_VERSION, "ledger": board.ledger_name,
              "opened_at": "2026-12-13T12:00:00Z", "report_kind": "meeting"}
    number = ledger.opens("A report", "Not cat's.\n\n" + markers.encode(markers.REPORT, record),
                          author="a-researcher")
    assert report_of(ledger.issue(number), CAT) is None


# ----------------------------------------------------------------------
# cat's own state
# ----------------------------------------------------------------------


def test_cats_own_state_begins_event_driven_and_survives_being_written_and_read() -> None:
    store = Store()
    assert mode_of.read(store).mode == "event-driven"
    state = mode_of.set_mode(mode_of.read(store), "autonomous", at=AT, by="Ana Lopez", said="Go ahead.")
    mode_of.keep(store, state)
    held = mode_of.read(store)
    assert (held.mode, held.began, held.by, held.direction) == ("autonomous", AT, "Ana Lopez", "Go ahead.")
    assert held.under_way and held.cycle == 1
    # Anything unreadable, or from a release that kept something else, leaves
    # cat starting nothing by itself, which is the state that does the least.
    store.note(mode_of.FACT, "not json")
    assert mode_of.read(store).mode == "event-driven"
    store.note(mode_of.FACT, '{"mode": "whatever-this-is"}')
    assert mode_of.read(store).mode == "event-driven"


def test_a_stretch_runs_its_course_inside_cat_and_a_report_ends_it() -> None:
    state = mode_of.set_mode(mode_of.State(), "autonomous", at=AT, by="Ana Lopez")
    state = mode_of.cycle_ran(state, 1, "Started one Researcher.")
    state = mode_of.cycle_ran(state, 2, "Nothing to start.")
    assert (state.cycle, state.last) == (3, "Nothing to start.")
    # cat calls a meeting of its own accord, with its reason from the fixed list.
    state = mode_of.call_meeting(state, at=AT, reason="all-lines-cold")
    assert (state.mode, state.reason) == ("meeting", "all-lines-cold")
    # The report is written. It is cat's own, so it holds nothing up: another
    # stretch begins, with nothing to take up until something happens, and
    # the report stands unanswered in it.
    state = mode_of.reported(state, at=AT, number=42)
    assert (state.mode, state.reports, state.cycles, state.resting) == ("autonomous", [42], {}, True)
    # A person's word begins a new stretch; the last one's cycles and
    # direction do not carry into it, and the reports are answered.
    state = mode_of.carry_on(state, at=AT, by="Ben Okafor", said="Look at the second pathway first.")
    assert (state.mode, state.cycles, state.direction) == ("autonomous", {}, "Look at the second pathway first.")
    assert state.began == AT and state.reports == [] and not state.resting


def test_a_report_holds_cat_only_where_a_person_called_it_or_cat_said_it_must_wait() -> None:
    """Until 2026-12-21 every report held cat until a person spoke. A report
    is where people and cat take stock and is not an end in itself (kltm),
    so the hold is kept for the two cases that are one: a person asked for
    the meeting, or cat said it could not go on without an answer."""
    def begun() -> mode_of.State:
        return mode_of.set_mode(mode_of.State(), "autonomous", at=AT, by="Ana Lopez")

    # A person's meeting holds, as it always did, and cat cannot wave that off.
    state = mode_of.call_meeting(begun(), at=AT, by="Ana Lopez", wait=False)
    assert mode_of.after_report(state) == "holds"
    assert mode_of.reported(state, at=AT, number=7).mode == "awaiting-clearance"
    # cat's own holds where cat said it must wait.
    state = mode_of.call_meeting(begun(), at=AT, reason="intent-unclear", wait=True)
    assert mode_of.reported(state, at=AT, number=8).mode == "awaiting-clearance"
    # Any other report of cat's own holds nothing up, and stands unanswered
    # in the stretch that follows. Whose word turned the mode on is not who
    # called a meeting, and holds nothing.
    state = mode_of.call_meeting(begun(), at=AT, reason="a-period")
    assert mode_of.after_report(state) == "carries-on"
    state = mode_of.reported(state, at=AT, number=9)
    assert (state.mode, state.reports, state.resting, state.by, state.began) == ("autonomous", [9], False, "", AT)
    # All of it survives being written and read.
    store = Store()
    resting = mode_of.reported(mode_of.call_meeting(begun(), at=AT, reason="nothing-to-take-up"), at=AT, number=10)
    mode_of.keep(store, resting)
    assert mode_of.read(store).resting and mode_of.read(store).reports == [10]
    assert "nothing to take up" in mode_of.read(store).means()
    waiting = mode_of.call_meeting(begun(), at=AT, reason="intent-unclear", wait=True)
    mode_of.keep(store, waiting)
    assert mode_of.read(store).wait
    # A cycle that writes something ends the rest; one that does nothing does not.
    assert not mode_of.cycle_ran(resting, 1, "Filed a request.", wrote=True).resting
    again = mode_of.reported(mode_of.call_meeting(begun(), at=AT, reason="nothing-to-take-up"), at=AT)
    assert mode_of.cycle_ran(again, 1, "Nothing.", wrote=False).resting


def test_a_persons_word_on_what_is_next_reaches_cat_with_nothing_held() -> None:
    """A direction given in answer to a report that held nothing up would
    reach nobody: the cycle is not the thread it was said in, and until
    2026-12-21 only the lifting of a hold carried one across."""
    state = mode_of.set_mode(mode_of.State(), "autonomous", at=AT, by="Ana Lopez")
    state = mode_of.reported(mode_of.call_meeting(state, at=AT, reason="a-period"), at=AT, number=9)
    later = AT + timedelta(hours=1)
    told = mode_of.carry_on(state, at=later, by="Ben Okafor", said="Try the second source.")
    assert (told.mode, told.direction, told.by, told.began) == ("autonomous", "Try the second source.", "Ben Okafor", later)
    assert told.reports == [] and told.cycles == {}
    # Outside a stretch there is still nothing to carry on from.
    assert mode_of.carry_on(mode_of.State(), at=AT, by="Ben Okafor", said="Go.").mode == "event-driven"


def test_a_meeting_a_person_asks_for_carries_no_reason_of_cats() -> None:
    state = mode_of.set_mode(mode_of.State(), "autonomous", at=AT, by="Ana Lopez")
    state = mode_of.call_meeting(state, at=AT, by="Ana Lopez")
    assert (state.mode, state.reason, state.by) == ("meeting", "", "Ana Lopez")
    # Outside a stretch there is nothing to call a meeting of, and nothing to carry on from.
    assert mode_of.call_meeting(mode_of.State(), at=AT, by="Ana Lopez").mode == "event-driven"
    assert mode_of.carry_on(mode_of.State(), at=AT, by="Ana Lopez").mode == "event-driven"


def test_turning_it_off_ends_the_stretch_and_everything_the_stretch_held() -> None:
    state = mode_of.set_mode(mode_of.State(), "autonomous", at=AT, by="Ana Lopez", said="Go.")
    state = mode_of.cycle_ran(state, 1, "Started one Researcher.")
    state = mode_of.set_mode(state, "event-driven", at=AT, by="Ana Lopez")
    assert (state.mode, state.began, state.cycles, state.direction) == ("event-driven", None, {}, "")
    assert not state.under_way
    # Asking for what already holds changes nothing.
    assert mode_of.set_mode(state, "event-driven", at=AT).by == "Ana Lopez"


# ----------------------------------------------------------------------
# What a cycle chose, on the work it chose
# ----------------------------------------------------------------------


def choice(line: int, cycle: int = 1, why: str = "A result to build on.", **changes: object) -> str:
    lead = {"line": line, "chosen": True, "why": why, **changes}
    return f"**Cycle {cycle}**: I gave this line my attention.\n\n" + ask("record_choice", cycle=cycle, lead=lead)


def test_a_stretch_has_no_record_on_the_ledger_and_a_decision_record_is_not_asked_for() -> None:
    """A stretch is a period of time inside cat (kltm, 2026-12-13): "there is
    no such thing as a 'stretch record'". Nothing is opened for one, and what
    a cycle decided is cat's own to keep."""
    ledger, board = opened()
    number = briefed(ledger, board)
    assert not ledger.labelled("kind:stretch")
    # The decision record an earlier release filed is no longer asked for.
    record = {"kind": "Decision", "contract_version": "0.1", "cycle": 1, "woke_on": "the clock",
              "summary": "Started nothing.", "decided_at": "2026-12-08T12:10:00Z"}
    say(ledger, board, number, "What was decided.\n\n" + ask("record_decision", decision=record), author=CAT)
    assert [c.name for c in last(ledger, number).failed_checks] == ["input.not-asked-this-way"]


def test_cats_reason_for_choosing_a_line_stands_in_the_account_of_that_work() -> None:
    """A cycle says why it gave a line its attention, on the first record of
    that line. The reason belongs where the work is."""
    ledger, board = opened()
    number = briefed(ledger, board)
    why = "Its result names pathways nothing has looked at in muscle."
    say(ledger, board, number, choice(number, 1, why, heat=3, rules=["a-result-returned"]), author=CAT)

    reply = last(ledger, number)
    assert reply.lead is not None
    assert (reply.event.event_kind, reply.cycle, reply.lead.why, reply.lead.heat) == ("line-chosen", 1, why, 3)
    body = ledger.issue(number).body
    assert "### Why cat chose this work — cat's reading" in body
    assert "- **Cycle 1**" in body and why in body
    # Under cat's heading and nowhere else: a rendered section is the blackboard's.
    assert body.index(why) > body.index("### Why cat chose this work")

    # Every cycle that chose it is kept beside the others, unlike a reading
    # of the record, where the newest replaces the one before.
    say(ledger, board, number, choice(number, 3, "The run ended."), author=CAT)
    assert kinds(ledger, number).count("line-chosen") == 2
    body = ledger.issue(number).body
    assert "- **Cycle 1**" in body and "- **Cycle 3**" in body

    # It is cat's alone, and it needs a record with an account to go in.
    say(ledger, board, number, choice(number, 4, "Mine."))
    assert [c.name for c in last(ledger, number).failed_checks] == ["choice.not-from-cat"]
    say(ledger, board, number, "Nothing.\n\n" + ask("record_choice", cycle=5, lead={
        "line": number, "chosen": True, "why": "   "}), author=CAT)
    assert [c.name for c in last(ledger, number).failed_checks] == ["choice.says-nothing"]


def test_a_group_may_say_how_many_reports_may_stand_unanswered() -> None:
    """A report of cat's own holds nothing up, so something else has to
    bound work nobody is reading. A group may declare it in RESOURCES
    (`reports_unanswered`), which makes it the group's and not a number in
    the code: the report that reaches that many holds cat as a person's
    meeting would."""
    def begun(reports: list[int]) -> mode_of.State:
        state = mode_of.set_mode(mode_of.State(), "autonomous", at=AT, by="Ana Lopez")
        state.reports = reports
        return mode_of.call_meeting(state, at=AT, reason="a-period")

    # With none declared, nothing of the kind holds.
    assert mode_of.after_report(begun([1, 2, 3])) == "carries-on"
    # Two may stand: the first report carries on, and the second holds.
    assert mode_of.after_report(begun([]), 2) == "carries-on"
    assert mode_of.after_report(begun([7]), 2) == "holds-unanswered"
    held = mode_of.reported(begun([7]), at=AT, number=8, most_unanswered=2)
    assert (held.mode, held.reports) == ("awaiting-clearance", [7, 8])
    # A person's word answers them all and begins again.
    told = mode_of.carry_on(held, at=AT, by="Ben Okafor", said="Go on.")
    assert (told.mode, told.reports) == ("autonomous", [])
    # A person's meeting holds for its own reason, whatever the count.
    asked = mode_of.call_meeting(mode_of.set_mode(mode_of.State(), "autonomous", at=AT, by="Ana Lopez"),
                                 at=AT, by="Ana Lopez")
    assert mode_of.after_report(asked, 5) == "holds"


def test_only_a_hold_with_no_reason_of_the_new_rules_is_released() -> None:
    """A hold an earlier release made is one cat's own report caused with
    nothing said of why: no person called it, cat did not say it must wait,
    and no bound of the group's was reached. Each of those is kept."""
    old = mode_of.State(mode="awaiting-clearance", since=AT, began=AT, reason="intent-unclear", reports=[151])
    later = AT + timedelta(hours=6)
    freed = mode_of.released(old, at=later)
    assert freed is not None
    assert (freed.mode, freed.began, freed.reports, freed.cycles) == ("autonomous", later, [151], {})
    for kept in (mode_of.State(mode="awaiting-clearance", by="Ana Lopez"),
                 mode_of.State(mode="awaiting-clearance", wait=True),
                 mode_of.State(mode="awaiting-clearance", hold="holds-unanswered"),
                 mode_of.State(mode="meeting"), mode_of.State(mode="autonomous", began=AT), mode_of.State()):
        assert mode_of.released(kept, at=later) is None
    # A hold made now says why, so it is not taken for an old one.
    state = mode_of.set_mode(mode_of.State(), "autonomous", at=AT, by="Ana Lopez")
    waited = mode_of.reported(mode_of.call_meeting(state, at=AT, reason="intent-unclear", wait=True), at=AT, number=8)
    bound = mode_of.reported(mode_of.call_meeting(mode_of.set_mode(mode_of.State(), "autonomous", at=AT, by="Ana Lopez"),
                                                  at=AT, reason="a-period"), at=AT, number=9, most_unanswered=1)
    assert (waited.hold, bound.hold) == ("holds", "holds-unanswered")
    assert mode_of.released(waited, at=later) is None and mode_of.released(bound, at=later) is None
    # And it survives being written and read.
    store = Store()
    mode_of.keep(store, bound)
    assert mode_of.read(store).hold == "holds-unanswered"


def test_where_a_report_was_asked_for_is_kept_until_it_is_told() -> None:
    """An answer goes where the question was put, so cat's state keeps the
    thread a person asked for a report in, through a hold somebody else
    lifts, and no longer than the report."""
    from datetime import UTC, datetime

    at = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)

    def stretch() -> mode_of.State:
        return mode_of.State(mode="autonomous", since=at, began=at)

    asked = mode_of.call_meeting(stretch(), at=at, by="Ana Lopez", asked_in="slack:C1:1.1")
    assert asked.asked_in == "slack:C1:1.1"
    store = Store()
    mode_of.keep(store, asked)
    assert mode_of.read(store).asked_in == "slack:C1:1.1"
    # Somebody else lifts the hold before it is written: the report is still owed, and still to that thread.
    owed = mode_of.carry_on(mode_of.read(store), at=at, by="Ben Okafor", said="Carry on.")
    assert (owed.mode, owed.owed_to, owed.asked_in) == ("autonomous", "Ana Lopez", "slack:C1:1.1")
    assert mode_of.report_written(owed, number=7).asked_in == ""
    # The caller's own word waves it off, and nothing is kept.
    waved = mode_of.carry_on(mode_of.call_meeting(stretch(), at=at, by="Ana Lopez", asked_in="slack:C1:1.1"),
                             at=at, by="Ana Lopez")
    assert (waved.owed_to, waved.asked_in) == ("", "")
    # A report cat calls for itself was asked for nowhere.
    assert mode_of.call_meeting(stretch(), at=at, reason="a-period", asked_in="slack:C1:1.1").asked_in == ""
