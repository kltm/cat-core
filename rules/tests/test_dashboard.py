"""The dashboard: the state of the work, as one page built from the ledger's records."""
from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest
from catcore.rules import dashboard
from catcore.rules.blackboard import DASHBOARD_EVERY_S

from .board import LEDGER, MemoryLedger, ask, brief
from .drive import SETTINGS, make, push_result, say, to, view


def page(ledger: MemoryLedger) -> str:
    kept = ledger.read(LEDGER, dashboard.PATH)
    return kept.decode() if kept is not None else ""


def section(text: str, heading: str) -> str:
    """One section of the page, by the start of its heading."""
    parts = text.split("\n## ")
    return next((part for part in parts if part.startswith(heading)), "")


def writes(ledger: MemoryLedger) -> int:
    return len(ledger.repos[LEDGER].order)


def test_a_request_in_progress_is_on_the_page_and_moves_when_it_is_done() -> None:
    ledger, board, number = to("running")
    board.tick()
    going = section(page(ledger), "In progress (1)")
    assert f"[#{number}](https://github.com/{LEDGER}/issues/{number}) Which pathways does crotamine act on?" in going
    assert "| running | `r-0001-01` |" in going
    assert "None." in section(page(ledger), "Waiting (0)") and "None." in section(page(ledger), "Done")
    # Nothing changed: the page is not written again, however often the timer comes round.
    written = writes(ledger)
    for _ in range(3):
        ledger.later(DASHBOARD_EVERY_S + 1)
        board.tick()
    assert writes(ledger) == written
    push_result(ledger, board, number)
    ledger.later(DASHBOARD_EVERY_S + 1)
    board.tick()
    assert "None." in section(page(ledger), "In progress (0)")
    assert f"[#{number}]" in section(page(ledger), "Done, in the last 14 days (1)")
    assert writes(ledger) == written + 1


def test_the_page_is_brought_up_to_date_no_more_often_than_its_interval() -> None:
    ledger, board, number = to("running")
    board.tick()
    written = writes(ledger)
    push_result(ledger, board, number)
    ledger.later(DASHBOARD_EVERY_S - 30)
    board.tick()
    assert writes(ledger) == written and f"[#{number}]" in section(page(ledger), "In progress (1)")
    ledger.later(60)
    board.tick()
    assert writes(ledger) == written + 1


@pytest.mark.parametrize(("state", "how", "why"), [
    ("failed", "failed", "rejected"), ("timed-out", "timed-out", ""), ("cancelled", "cancelled", "")])
def test_a_request_that_ended_with_no_result_is_set_apart_with_how_and_why(state: str, how: str, why: str) -> None:
    ledger, board, number = to(state)
    ledger.later(DASHBOARD_EVERY_S + 1)
    board.tick()
    ended = section(page(ledger), "Ended with no result, in the last 14 days (1)")
    run = view(ledger, number).run_id
    cause = view(ledger, number).runs[run].cause or ""
    assert why in cause or not why
    assert f"[#{number}]" in ended and f"| {how} | {cause} | `{run}` |" in ended
    assert "None." in section(page(ledger), "Done")


def test_a_request_that_waits_says_what_it_waits_for() -> None:
    ledger, board, filed = to("filed")
    briefed = ledger.opens("A second request")
    board.input(briefed)
    say(ledger, board, briefed, ask("file_brief", brief=brief(briefed)))
    board.tick()
    waiting = section(page(ledger), "Waiting (2)")
    assert f"[#{filed}](https://github.com/{LEDGER}/issues/{filed}) Which pathways does crotamine act on? | a Brief |" in waiting
    assert f"[#{briefed}](https://github.com/{LEDGER}/issues/{briefed}) A second request | a go-ahead |" in waiting
    # One closed before it ran is not the state of any work.
    ledger.closes(filed)
    ledger.later(DASHBOARD_EVERY_S + 1)
    board.tick()
    assert f"[#{filed}]" not in page(ledger) and "Waiting (1)" in page(ledger)


def test_a_go_ahead_that_is_kept_waits_for_room() -> None:
    limits = SETTINGS.limits.model_copy(update={"runs_at_once": 1})
    ledger, board = make()
    board.settings = SETTINGS.model_copy(update={"limits": limits})
    first = ledger.opens("The first")
    board.input(first)
    say(ledger, board, first, ask("file_brief", brief=brief(first)))
    say(ledger, board, first, "/go")
    second = ledger.opens("The second")
    board.input(second)
    say(ledger, board, second, ask("file_brief", brief=brief(second)))
    say(ledger, board, second, "/go")
    assert view(ledger, second).held is not None
    board.tick()
    assert "The second | room, or the parts it comes after |" in section(page(ledger), "Waiting (1)")


def test_a_title_is_shown_with_no_markup_and_not_at_all_when_it_matches_a_hazard_check() -> None:
    assert dashboard.shown("  a\n title\twith   spaces ") == "a title with spaces"
    assert dashboard.shown("[click](https://example.org) <b>x</b> | `c` @someone #1 *bold*") == (
        "\\[click\\]\\(https\\:\\/\\/example\\.org\\) \\<b\\>x\\<\\/b\\> \\| \\`c\\` \\@someone \\#1 \\*bold\\*")
    long = dashboard.shown("word " * 60)
    assert len(long) <= dashboard.TITLE_MAX and long.endswith("…")
    assert dashboard.shown("a\x00b\x1bc") == "abc"
    ledger, board = make()
    number = ledger.opens("About the person with SSN 123-45-6789 | and a [link](https://example.org)")
    board.input(number)
    plain = ledger.opens("A table | breaker and a [link](https://example.org)")
    board.input(plain)
    board.tick()
    text = page(ledger)
    # The blackboard put the first under containment before it was a request: it is not on the page,
    # and its incident is, by number alone.
    assert "123-45-6789" not in text and f"[#{number}]" not in text
    assert "## Incidents that await a person (1)" in text
    # A request whose title matches a check is on the page with its title left out.
    ledger, board, third = to("running")
    seen = view(ledger, third)
    seen.issue = replace(seen.issue, title="Born 1990-01-02, passport number X1234567")
    hidden = dashboard.row(seen)
    assert hidden is not None and hidden.title == "(not shown)" and hidden.kind == "in-progress"
    assert "A table \\| breaker and a \\[link\\]\\(https\\:\\/\\/example\\.org\\)" in text
    # Every line of a table has as many cells as its head, whatever a title holds.
    for block in text.split("\n\n"):
        lines = [line for line in block.splitlines() if line.startswith("|")]
        cells = {len(line.replace("\\|", "").split("|")) for line in lines}
        assert len(cells) <= 1, block


def test_what_ended_leaves_the_page_after_its_days_and_what_waits_or_runs_stays_however_old() -> None:
    ledger, board, done = to("done")
    waiting = ledger.opens("Still waiting")
    board.input(waiting)
    board.tick()
    assert f"[#{done}]" in page(ledger) and f"[#{waiting}]" in page(ledger)
    ledger.later(timedelta(days=dashboard.RECENT_DAYS, hours=1).total_seconds())
    board.tick()
    text = page(ledger)
    assert f"[#{done}]" not in text and "Done, in the last 14 days (0)" in text
    assert f"[#{waiting}]" in section(text, "Waiting (1)")
    # So for one that ended with no result.
    ledger, board, failed = to("failed")
    board.tick()
    assert f"[#{failed}]" in section(page(ledger), "Ended with no result, in the last 14 days (1)")
    ledger.later(timedelta(days=dashboard.RECENT_DAYS, hours=1).total_seconds())
    board.tick()
    assert f"[#{failed}]" not in page(ledger)


def test_a_request_that_waits_is_on_the_page_though_nothing_about_it_changed_of_late() -> None:
    ledger, board, number = to("briefed")
    ledger.changed_at = lambda since: {}  # type: ignore[method-assign]
    board.tick()
    assert f"[#{number}]" in section(page(ledger), "Waiting (1)")


def test_a_service_started_again_does_not_write_the_same_page_again() -> None:
    ledger, board, _ = to("running")
    board.tick()
    written = writes(ledger)
    from catcore.rules.blackboard import Blackboard

    from .drive import RESEARCHER

    Blackboard(ledger, SETTINGS, {"Researcher": RESEARCHER}, trail=ledger.trail, now=ledger.now, sleep=lambda _: None).tick()
    assert writes(ledger) == written


def test_an_answer_record_and_an_issue_the_blackboard_has_not_answered_are_not_requests() -> None:
    ledger, _ = make()
    stray = ledger.opens("Not yet read by the blackboard")
    rows = [dashboard.row(view(ledger, stray))]
    assert rows == [None]
    ledger, _, number = to("done")
    seen = view(ledger, number)
    seen.answer = True
    assert dashboard.row(seen) is None


def test_the_row_of_a_run_says_when_it_was_sent_back_or_started_again() -> None:
    ledger, _, number = to("running")
    plain = dashboard.row(view(ledger, number))
    assert plain is not None and (plain.kind, plain.state, plain.run_id, plain.note) == (
        "in-progress", "running", "r-0001-01", "")
    seen = view(ledger, number)
    seen.automatic = True
    again = dashboard.row(seen)
    assert again is not None and again.note == "started again by the blackboard"
    seen.sent_back = True
    back = dashboard.row(seen)
    assert back is not None and back.note == "its result was sent back once"
    # One that holds an item under containment waits for a person, and its title is not shown.
    seen.contained = True
    held = dashboard.row(seen)
    assert held is not None and (held.kind, held.title, held.note) == (
        "in-progress", "(not shown)", "a person's answer about an item it holds")
    ledger, _, number = to("done")
    seen = view(ledger, number)
    seen.contained = True
    held = dashboard.row(seen)
    assert held is not None and held.kind == "waiting"


def test_incidents_that_await_a_person_are_listed_by_number_alone() -> None:
    ledger, _, number = to("running")
    row = dashboard.row(view(ledger, number))
    assert row is not None
    text = dashboard.render([row], ledger=LEDGER, incidents=[7, 3], now=ledger.now())
    assert text.rstrip().endswith(
        f"## Incidents that await a person (2)\n\n[#3](https://github.com/{LEDGER}/issues/3), "
        f"[#7](https://github.com/{LEDGER}/issues/7)")
    assert "Incidents" not in dashboard.render([row], ledger=LEDGER, incidents=[], now=ledger.now())


def test_the_page_takes_a_request_as_the_timers_pass_read_it_and_does_not_read_it_again() -> None:
    ledger, board, number = to("done")
    seen: list[int] = []
    issue = ledger.issue

    def counted(asked: int):  # type: ignore[no-untyped-def]
        seen.append(asked)
        return issue(asked)

    ledger.issue = counted  # type: ignore[method-assign]
    board.sweep(ledger.now() - timedelta(days=1))
    assert [n for n in seen if n == number] == [number] and f"[#{number}]" in page(ledger)
