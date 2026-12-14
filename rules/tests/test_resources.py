"""RESOURCES: what a group grants cat to do by itself, and the blackboard
holding cat to it."""
from __future__ import annotations

import pytest
from catcore.blackboard import documents
from catcore.contracts import CONTRACT_VERSION
from catcore.rules.blackboard import Blackboard

from .board import ORG, MemoryLedger, ask, brief
from .drive import SETTINGS, grant, make, push_result, push_status, say, view

CAT = SETTINGS.cat.account
ANA = {"actor_class": "person", "person": "Ana Lopez", "message": "https://example.slack.com/archives/C1/p1"}
GO, AGAIN = ask("approve_launch"), ask("retry")


def autonomous(**granted: object) -> tuple[MemoryLedger, Blackboard, int]:
    """An installation in autonomous mode, under a grant."""
    ledger, board = make()
    grant(ledger, **granted)
    board.tick()
    mode = board.mode_number()
    say(ledger, board, mode, "/autonomous")
    assert board.mode() == "autonomous"
    return ledger, board, mode


def briefed(ledger: MemoryLedger, board: Blackboard, **changes: object) -> int:
    """A request a person filed, with a Brief."""
    number = ledger.opens("Which pathways does crotamine act on?", "Please find out.")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number, **changes)))
    assert view(ledger, number).state == "briefed"
    return number


def own(ledger: MemoryLedger, board: Blackboard, **changes: object) -> int:
    """A request cat filed by itself, with a Brief."""
    title, text = "Which of those pathways are in muscle?", "An idea of cat's own."
    request = {"kind": "Request", "contract_version": CONTRACT_VERSION, "title": title, "ask": text,
               "asker": {"actor_class": "cat", "account": CAT}}
    number = ledger.opens(title, text + "\n\n" + ask("submit_request", request=request), author=CAT)
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number, **changes)), author=CAT)
    assert view(ledger, number).state == "briefed"
    return number


def last(ledger: MemoryLedger, number: int):  # type: ignore[no-untyped-def]
    return view(ledger, number).replies[-1][1]


def granted_at(ledger: MemoryLedger, number: int) -> str | None:
    """The grant the request's newest launch was started under, as its record says."""
    recorded = [reply for _, reply in view(ledger, number).replies
                if reply.event.event_kind == "launch-recorded" and reply.operation is not None]
    return recorded[-1].resources_version


def refused(ledger: MemoryLedger, number: int) -> list[str]:
    reply = last(ledger, number)
    assert not reply.enacted
    return [check.name for check in reply.failed_checks]


def test_resources_is_read_from_the_front_matter_of_one_file_at_one_commit() -> None:
    ledger, _ = make()
    assert documents.resources(ledger, ORG).check == "resources.not-written"
    commit = grant(ledger, run_time_s=1800)
    read = documents.resources(ledger, ORG)
    assert (read.version, read.check) == (commit, "") and "What this group grants" in read.text
    assert (read.record.window_s, read.record.runs_at_once, read.record.runs_per_window, read.record.run_time_s,
            read.record.classes) == (86400, 2, 3, 1800, ["Researcher"])
    # A file with no front matter, with one that is not a grant, or with a value out of range: no grant, and why.
    for text, failed in (("# RESOURCES\n\ncat may do as it sees fit.\n", ("front-matter",)),
                         ("---\n- one\n- two\n---\n", ("front-matter",)),
                         ("---\nwindow_s: 86400\nruns_at_once: 0\nruns_per_window: 3\nclasses: [Researcher]\n---\n",
                          ("form.range:runs_at_once",)),
                         ("---\nwindow_s: 86400\nruns_at_once: 1\nclasses: [Researcher]\n---\n",
                          ("form.required:runs_per_window",))):
        grant(ledger, text)
        read = documents.resources(ledger, ORG)
        assert (read.record, read.check, read.failed) == (None, "resources.not-valid", failed)


def test_autonomous_mode_is_turned_on_only_under_a_grant() -> None:
    ledger, board = make()
    board.tick()
    mode = board.mode_number()
    say(ledger, board, mode, "/autonomous")
    assert refused(ledger, mode) == ["resources.not-written"] and board.mode() == "event-driven"
    assert "RESOURCES.md" in ledger.issue(mode).comments[-1].body
    grant(ledger, "---\nwindow_s: 5\n---\n")
    say(ledger, board, mode, "/autonomous")
    reply = last(ledger, mode)
    assert refused(ledger, mode) == ["resources.not-valid"] and "window_s" in reply.failed_checks[0].where
    commit = grant(ledger)
    say(ledger, board, mode, "/autonomous")
    reply = last(ledger, mode)
    assert (reply.enacted, board.mode(), reply.resources_version) == (True, "autonomous", commit)
    assert commit[:7] in ledger.issue(mode).comments[-1].body
    # Turning it off needs no grant.
    grant(ledger, "no grant any more")
    say(ledger, board, mode, "/event-driven")
    assert board.mode() == "event-driven"


def test_a_run_cat_starts_by_itself_names_the_grant_it_was_started_under() -> None:
    ledger, board, _ = autonomous()
    commit = documents.resources(ledger, ORG).version
    mine, theirs = own(ledger, board), briefed(ledger, board)
    say(ledger, board, mine, GO, author=CAT)
    assert (view(ledger, mine).state, granted_at(ledger, mine)) == ("launching", commit)
    assert any("cat started this run by itself, within RESOURCES" in one.body for one in ledger.issue(mine).comments)
    # A person's go-ahead, carried by cat, is not under RESOURCES and names no grant.
    say(ledger, board, theirs, ask("approve_launch", asked_for=ANA), author=CAT)
    assert view(ledger, theirs).state == "launching" and granted_at(ledger, theirs) is None


def test_cat_is_refused_a_class_and_a_length_of_run_the_grant_does_not_give() -> None:
    ledger, board, _ = autonomous(classes=["Explorer"])
    number = own(ledger, board)
    say(ledger, board, number, GO, author=CAT)
    assert refused(ledger, number) == ["resources.class-not-granted"]
    grant(ledger, run_time_s=600)
    long, short = own(ledger, board, limits={"time_s": 1200}), own(ledger, board, limits={"time_s": 600})
    say(ledger, board, long, GO, author=CAT)
    say(ledger, board, short, GO, author=CAT)
    assert refused(ledger, long) == ["resources.run-time"] and view(ledger, short).state == "launching"
    # A person may start what cat may not: the grant is of what cat does by itself.
    say(ledger, board, number, "/go")
    say(ledger, board, long, ask("approve_launch", asked_for=ANA), author=CAT)
    assert view(ledger, number).state == "launching" and view(ledger, long).state == "launching"


def test_cat_is_held_to_its_runs_at_once_and_in_a_window_and_a_persons_runs_are_not_counted() -> None:
    ledger, board, mode = autonomous(runs_at_once=1, runs_per_window=2)
    board.settings = SETTINGS.model_copy(update={"limits": SETTINGS.limits.model_copy(update={"runs_at_once": 9})})
    first, second, third = (own(ledger, board) for _ in range(3))
    theirs = briefed(ledger, board)
    # A person's run is out; it takes none of what cat is granted.
    say(ledger, board, theirs, "/go")
    say(ledger, board, first, GO, author=CAT)
    assert view(ledger, first).state == "launching"
    say(ledger, board, second, GO, author=CAT)
    assert refused(ledger, second) == ["resources.runs-at-once"]
    push_status(ledger, board, first)
    push_result(ledger, board, first)
    assert view(ledger, first).state == "done"
    say(ledger, board, second, GO, author=CAT)
    assert view(ledger, second).state == "launching"
    push_status(ledger, board, second)
    push_result(ledger, board, second)
    # Two started within the window: no third, and not the first again.
    say(ledger, board, third, GO, author=CAT)
    assert refused(ledger, third) == ["resources.runs-per-window"]
    say(ledger, board, first, AGAIN, author=CAT)
    assert refused(ledger, first) == ["resources.runs-per-window"] and view(ledger, first).launches == 1
    # A meeting, cleared, gives cat nothing more: the count is over a window
    # of the clock's and not over anything cat or a person can reset.
    say(ledger, board, mode, "/meeting")
    say(ledger, board, mode, "The report.\n\n" + ask("record_report", report_kind="meeting"), author=CAT)
    say(ledger, board, mode, "Go on.")
    assert board.mode() == "autonomous"
    say(ledger, board, third, GO, author=CAT)
    assert refused(ledger, third) == ["resources.runs-per-window"]


def test_the_count_is_over_a_window_that_moves_with_the_clock_and_no_one_resets_it() -> None:
    """What the blackboard holds cat to is a span of time, not a stretch: a
    stretch is cat's own and the blackboard knows nothing of it."""
    ledger, board, _mode = autonomous(window_s=3600, runs_per_window=1)
    early, late = own(ledger, board), own(ledger, board)
    say(ledger, board, early, GO, author=CAT)
    assert view(ledger, early).state == "launching"
    say(ledger, board, late, GO, author=CAT)
    assert refused(ledger, late) == ["resources.runs-per-window"]
    # A person's go-ahead is enacted whatever cat has drawn.
    theirs = briefed(ledger, board)
    say(ledger, board, theirs, "/go")
    assert view(ledger, theirs).state == "launching"
    # The window moves: the early run falls out of it and cat may start again,
    # with nobody having cleared anything.
    ledger.later(3700)
    say(ledger, board, late, GO, author=CAT)
    assert view(ledger, late).state == "launching"


@pytest.mark.parametrize(("text", "check"), [(None, "resources.not-written"),
                                             ("---\nwindow_s: 5\n---\n", "resources.not-valid")])
def test_a_grant_taken_away_is_refused_by_name_at_cats_next_run(text: str | None, check: str) -> None:
    ledger, board, _ = autonomous()
    number = own(ledger, board)
    if text is None:
        del ledger.repos[f"{ORG}/lab-intent"]
    else:
        grant(ledger, text)
    say(ledger, board, number, GO, author=CAT)
    assert refused(ledger, number) == [check] and view(ledger, number).state == "briefed"


def test_running_it_again_is_cats_only_as_a_go_ahead_is() -> None:
    ledger, board = make()
    grant(ledger)
    board.tick()
    mode = board.mode_number()
    number = own(ledger, board)
    say(ledger, board, number, "/go")
    push_status(ledger, board, number)
    push_result(ledger, board, number)
    say(ledger, board, number, AGAIN, author=CAT)
    assert refused(ledger, number) == ["launch.not-autonomous"]
    say(ledger, board, mode, "/autonomous")
    say(ledger, board, number, AGAIN, author=CAT)
    assert view(ledger, number).launches == 2 and granted_at(ledger, number)


def test_a_go_ahead_of_cats_that_is_kept_waits_out_a_meeting() -> None:
    ledger, board, mode = autonomous()
    board.settings = SETTINGS.model_copy(update={"limits": SETTINGS.limits.model_copy(update={"runs_at_once": 1})})
    theirs, mine = briefed(ledger, board), own(ledger, board)
    say(ledger, board, theirs, "/go")
    say(ledger, board, mine, GO, author=CAT)
    kept = last(ledger, mine)
    assert (kept.event.event_kind, kept.waits_for_room) == ("launch-held", True)
    # A meeting is called before there is room. The person's run ends; cat's own stays kept.
    say(ledger, board, mode, "/meeting")
    push_status(ledger, board, theirs)
    push_result(ledger, board, theirs)
    board.tick()
    assert view(ledger, mine).state == "briefed" and view(ledger, mine).held is not None
    say(ledger, board, mode, "The report.\n\n" + ask("record_report", report_kind="meeting"), author=CAT)
    say(ledger, board, mode, "/clear")
    board.tick()
    assert view(ledger, mine).state == "launching"


def test_a_request_a_person_filed_is_a_persons_to_start() -> None:
    ledger, board, _ = autonomous()
    theirs = briefed(ledger, board)
    say(ledger, board, theirs, GO, author=CAT)
    assert refused(ledger, theirs) == ["launch.a-persons-to-start"]
    assert "a request of its own that builds on this one" in ledger.issue(theirs).comments[-1].body
    # The person starts it; and once it has ended, running it again is the person's too.
    say(ledger, board, theirs, "/go")
    push_status(ledger, board, theirs)
    push_result(ledger, board, theirs)
    say(ledger, board, theirs, AGAIN, author=CAT)
    assert refused(ledger, theirs) == ["launch.a-persons-to-start"] and view(ledger, theirs).launches == 1
    # One cat filed for a person is that person's as well.
    request = {"kind": "Request", "contract_version": CONTRACT_VERSION, "title": "For Ana", "ask": "For Ana.",
               "asker": {**ANA, "actor_class": "cat", "account": CAT}}
    for_ana = ledger.opens("For Ana", "For Ana.\n\n" + ask("submit_request", request=request), author=CAT)
    board.input(for_ana)
    say(ledger, board, for_ana, ask("file_brief", brief=brief(for_ana)), author=CAT)
    say(ledger, board, for_ana, GO, author=CAT)
    assert refused(ledger, for_ana) == ["launch.a-persons-to-start"]


def test_a_run_still_out_is_counted_though_the_window_has_moved_past_its_launch() -> None:
    """The window bounds what cat has started, not what is still out. A
    window shorter than a run must not lose the run from what is out at
    once, or cat would start a second while the first was still going."""
    ledger, board, _mode = autonomous(window_s=900, runs_at_once=1, runs_per_window=5)
    first, second = own(ledger, board), own(ledger, board)
    say(ledger, board, first, GO, author=CAT)
    assert view(ledger, first).state == "launching"
    ledger.later(1000)
    say(ledger, board, second, GO, author=CAT)
    assert refused(ledger, second) == ["resources.runs-at-once"]
