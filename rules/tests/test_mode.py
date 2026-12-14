"""The installation's mode: where it is kept, who may change it, the two
states a meeting adds, and the one rule that follows from it."""
from __future__ import annotations

from datetime import timedelta

import pytest
from catcore.contracts import markers, validate
from catcore.rules.blackboard import Blackboard

from .board import OWN, MemoryLedger, ask, brief
from .drive import RESEARCHER, SETTINGS, grant, make, say, view

CAT = SETTINGS.cat.account
ANA = {"actor_class": "person", "person": "Ana Lopez", "message": "https://example.slack.com/archives/C1/p1"}
LONG_AGO = timedelta(days=30)


def opened() -> tuple[MemoryLedger, Blackboard, int]:
    """An installation after its first round: the mode's issue is there."""
    ledger, board = make()
    grant(ledger)
    board.tick()
    number = board.mode_number()
    assert number is not None
    return ledger, board, number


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


def test_the_mode_is_kept_on_one_issue_the_blackboard_opens_and_is_event_driven_to_start() -> None:
    ledger, board = make()
    assert board.mode() == "event-driven" and board.mode_number() is None   # nothing says otherwise yet
    board.tick()
    number = board.mode_number()
    issue = ledger.issue(number)
    assert issue.author == OWN and "kind:mode" in issue.labels and issue.open
    assert validate(markers.find(markers.MODE, issue.body), kind="Mode").ok
    # It says what can be asked there, in words a person can use with no tool.
    assert "/autonomous" in issue.body and "/clear" in issue.body
    assert kinds(ledger, number) == ["mode-opened"] and board.mode() == "event-driven"
    # One issue, for good: a later round opens no second, and neither does a service started again.
    board.tick()
    again = Blackboard(ledger, SETTINGS, {"Researcher": RESEARCHER}, now=ledger.now, sleep=lambda _: None)
    again.tick()
    assert ledger.labelled("kind:mode") == [number] and again.mode_number() == number
    # The page of the state of the work says what the mode is and where it is changed.
    page = ledger.read(board.ledger_name, "DASHBOARD.md").decode()
    assert f"Mode: `event-driven`, kept and changed at [#{number}]" in page


def test_a_person_turns_autonomous_mode_on_and_off_with_a_comment() -> None:
    ledger, board, number = opened()
    say(ledger, board, number, "/autonomous")
    assert (kinds(ledger, number)[-1], board.mode()) == ("mode-set", "autonomous")
    assert "cat also starts work by itself" in ledger.issue(number).comments[-1].body
    say(ledger, board, number, "Turning it on again.\n\n/autonomous")
    assert (kinds(ledger, number)[-1], board.mode()) == ("mode-unchanged", "autonomous")
    say(ledger, board, number, "/event-driven")
    assert (kinds(ledger, number)[-1], board.mode()) == ("mode-set", "event-driven")
    # Nothing is kept anywhere else: a service started again reads the same mode from the issue.
    say(ledger, board, number, "/autonomous")
    again = Blackboard(ledger, SETTINGS, {"Researcher": RESEARCHER}, now=ledger.now, sleep=lambda _: None)
    assert again.mode() == "autonomous"


def test_cat_carries_a_persons_word_and_may_not_set_the_mode_by_itself() -> None:
    ledger, board, number = opened()
    say(ledger, board, number, ask("set_mode", mode="autonomous", asked_for=ANA), author=CAT)
    reply = last(ledger, number)
    assert board.mode() == "autonomous" and reply.event.asked_by.person == "Ana Lopez"
    # By itself cat may only report. Neither may a runner, or another agent, ask anything of the mode.
    for author in (CAT, "github-actions[bot]", "another-agent[bot]"):
        for asked in (ask("set_mode", mode="event-driven"), ask("interrupt"), ask("request_report"),
                      ask("clear_report")):
            say(ledger, board, number, asked, author=author)
            reply = last(ledger, number)
            assert not reply.enacted and [c.name for c in reply.failed_checks] == ["mode.a-persons-to-ask"]
    assert board.mode() == "autonomous"
    # And a report is cat's to record.
    say(ledger, board, number, ask("record_report", report_kind="status"))
    assert [c.name for c in last(ledger, number).failed_checks] == ["report.not-from-cat"]


def test_a_go_ahead_cat_gives_by_itself_is_enacted_only_in_autonomous_mode() -> None:
    ledger, board, mode = opened()
    number = briefed(ledger, board, own=True)
    say(ledger, board, number, ask("approve_launch"), author=CAT)
    reply = last(ledger, number)
    assert not reply.enacted and [c.name for c in reply.failed_checks] == ["launch.not-autonomous"]
    assert view(ledger, number).state == "briefed"
    say(ledger, board, mode, "/autonomous")
    say(ledger, board, number, ask("approve_launch"), author=CAT)
    assert view(ledger, number).state == "launching"


@pytest.mark.parametrize("state", ["meeting", "awaiting-clearance"])
def test_a_meeting_suspends_only_what_cat_starts_by_itself(state: str) -> None:
    ledger, board, mode = opened()
    say(ledger, board, mode, "/autonomous")
    say(ledger, board, mode, "/meeting")
    if state == "awaiting-clearance":
        say(ledger, board, mode, "What was done, and found.\n\n" + ask("record_report", report_kind="meeting"), author=CAT)
    assert board.mode() == state
    by_itself, relayed, direct = briefed(ledger, board, own=True), briefed(ledger, board), briefed(ledger, board)
    say(ledger, board, by_itself, ask("approve_launch"), author=CAT)
    assert [c.name for c in last(ledger, by_itself).failed_checks] == ["launch.meeting-uncleared"]
    # A person's go-ahead is enacted as always, carried by cat or given directly; and a stop is never refused.
    say(ledger, board, relayed, ask("approve_launch", asked_for=ANA), author=CAT)
    say(ledger, board, direct, "/go")
    assert view(ledger, relayed).state == "launching" and view(ledger, direct).state == "launching"
    say(ledger, board, relayed, ask("cancel_run"), author=CAT)
    assert view(ledger, relayed).state == "cancelled"


def test_a_meeting_is_called_reported_and_cleared_by_any_person() -> None:
    ledger, board, number = opened()
    # Outside autonomous mode there is nothing to call a meeting of.
    say(ledger, board, number, "/meeting")
    assert (kinds(ledger, number)[-1], board.mode()) == ("mode-unchanged", "event-driven")
    say(ledger, board, number, "/autonomous")
    # cat calls one by itself, and says why from a fixed list.
    say(ledger, board, number, "Calling a meeting.\n\n" + ask("record_report", report_kind="meeting-call",
                                                              meeting_reason="all-lines-cold"), author=CAT)
    reply = last(ledger, number)
    assert (reply.event.event_kind, board.mode(), reply.meeting_reason) == ("meeting-called", "meeting", "all-lines-cold")
    assert "no line of work is warm" in ledger.issue(number).comments[-1].body
    # A status report changes nothing, in any state.
    say(ledger, board, number, "Where things stand.\n\n" + ask("record_report", report_kind="status"), author=CAT)
    assert (kinds(ledger, number)[-1], board.mode()) == ("report-recorded", "meeting")
    # A clearance before the report is recorded clears nothing.
    say(ledger, board, number, "/clear")
    assert (kinds(ledger, number)[-1], board.mode()) == ("mode-unchanged", "meeting")
    say(ledger, board, number, "The meeting's report.\n\n" + ask("record_report", report_kind="meeting"), author=CAT)
    assert (kinds(ledger, number)[-1], board.mode()) == ("report-recorded", "awaiting-clearance")
    # Any person clears it, in their own words: a go-ahead, or a change of direction. The words stay theirs.
    said = ledger.says(number, "Good. Next, look at the second pathway before anything else.", "another-person")
    board.input(number, said.node_id)
    reply = last(ledger, number)
    assert (reply.event.event_kind, board.mode(), reply.answers) == ("meeting-cleared", "autonomous", said.node_id)
    assert "second pathway" not in ledger.issue(number).comments[-1].body
    # A report with no call before it is the call as well; and a person may turn the mode off at any point.
    say(ledger, board, number, "A report.\n\n" + ask("record_report", report_kind="meeting"), author=CAT)
    assert board.mode() == "awaiting-clearance"
    say(ledger, board, number, "/event-driven")
    assert board.mode() == "event-driven"


def test_a_person_asks_for_a_report_and_nothing_stops() -> None:
    ledger, board, number = opened()
    say(ledger, board, number, "/autonomous")
    say(ledger, board, number, "/report")
    assert (kinds(ledger, number)[-1], board.mode()) == ("report-requested", "autonomous")


def test_words_that_ask_for_nothing_are_answered_once_with_what_can_be_asked() -> None:
    ledger, board, number = opened()
    say(ledger, board, number, "What is this issue for?")
    reply = last(ledger, number)
    assert not reply.enacted and reply.event.event_kind == "mode-unchanged" and board.mode() == "event-driven"
    assert [c.name for c in reply.failed_checks] == ["mode.nothing-asked"]
    assert "/autonomous" in ledger.issue(number).comments[-1].body
    before = len(ledger.issue(number).comments)
    board.sweep(ledger.now() - LONG_AGO)
    assert len(ledger.issue(number).comments) == before
    # An input for a request means nothing here, and files nothing.
    say(ledger, board, number, "/go")
    assert view(ledger, number).state is None and not last(ledger, number).enacted


def test_what_was_said_while_the_service_was_not_looking_is_taken_up_by_the_timers_pass() -> None:
    ledger, board, number = opened()
    ledger.says(number, "/autonomous")
    assert board.mode() == "event-driven"
    board.sweep(ledger.now() - LONG_AGO)
    assert board.mode() == "autonomous"


def test_the_modes_issue_is_put_back_when_it_is_changed_by_hand() -> None:
    ledger, board, number = opened()
    say(ledger, board, number, "/autonomous")
    # Its label taken off, and the issue closed: closing it asks for nothing.
    ledger.labels_by_hand(number, ())
    ledger.closes(number)
    board.sweep(ledger.now() - LONG_AGO)
    issue = ledger.issue(number)
    assert "kind:mode" in issue.labels and issue.open and board.mode() == "autonomous"
    # A reply edited by hand to say another mode is put back as the blackboard wrote it.
    reply = next(c for c in issue.comments if c.author == OWN and "mode-set" in c.body)
    ledger.edits_by_hand(reply.node_id, reply.body.replace("autonomous", "event-driven"))
    board.sweep(ledger.now() - LONG_AGO)
    assert board.mode() == "autonomous"


def choice(line: int, cycle: int = 1, why: str = "A result to build on.", **changes: object) -> str:
    lead = {"line": line, "chosen": True, "why": why, **changes}
    return f"**Cycle {cycle}**: I gave this line my attention.\n\n" + ask("record_choice", cycle=cycle, lead=lead)


def test_a_stretch_has_no_record_on_the_ledger_and_a_decision_record_is_not_asked_for() -> None:
    """A stretch is a period of time inside cat (kltm, 2026-12-13): "there is
    no such thing as a 'stretch record'". Turning the mode on opens nothing,
    and what a cycle decided is cat's own to keep."""
    ledger, board, mode = opened()
    before = set(ledger.issues)
    say(ledger, board, mode, "/autonomous")
    assert board.mode() == "autonomous"
    assert set(ledger.issues) == before, "no issue is opened for a stretch"
    assert view(ledger, mode).stretch is None and not ledger.labelled("kind:stretch")
    # The decision record an earlier release filed is no longer asked for.
    record = {"kind": "Decision", "contract_version": "0.1", "cycle": 1, "woke_on": "the clock",
              "summary": "Started nothing.", "decided_at": "2026-12-08T12:10:00Z"}
    say(ledger, board, mode, "What was decided.\n\n" + ask("record_decision", decision=record), author=CAT)
    assert [c.name for c in last(ledger, mode).failed_checks] == ["input.not-asked-this-way"]
    # The mode still runs its course on its own issue, with nothing beside it.
    say(ledger, board, mode, "/meeting")
    say(ledger, board, mode, "The report.\n\n" + ask("record_report", report_kind="meeting"), author=CAT)
    assert board.mode() == "awaiting-clearance"
    say(ledger, board, mode, "/clear")
    assert board.mode() == "autonomous" and set(ledger.issues) == before


def test_cats_reason_for_choosing_a_line_stands_in_the_account_of_that_work() -> None:
    """A cycle says why it gave a line its attention, on the first record of
    that line. The reason belongs where the work is."""
    ledger, board, mode = opened()
    number = briefed(ledger, board)
    say(ledger, board, mode, "/autonomous")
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
    # And a record the blackboard writes whole takes no reading at all: on
    # the mode's own issue nothing but the mode is asked for.
    say(ledger, board, mode, choice(mode, 4, "Itself."), author=CAT)
    assert [c.name for c in last(ledger, mode).failed_checks] == ["input.not-asked-this-way"]
    say(ledger, board, number, "Nothing.\n\n" + ask("record_choice", cycle=5, lead={
        "line": number, "chosen": True, "why": "   "}), author=CAT)
    assert [c.name for c in last(ledger, number).failed_checks] == ["choice.says-nothing"]
