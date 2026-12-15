"""The two pages reckoned over every record at once: what has attention,
and what came from what."""
from __future__ import annotations

from datetime import UTC, datetime

from catcore.rules import views as views_of

from .board import LEDGER, MemoryLedger, ask, brief
from .drive import push_result, say, to


def page(ledger: MemoryLedger, path: str) -> str:
    kept = ledger.read(LEDGER, path)
    return kept.decode() if kept is not None else ""


def descending(ledger: MemoryLedger, board: object, of_number: int, title: str) -> int:
    """A second request whose Brief says it came from the first."""
    number = ledger.opens(title, "Please look into this.")
    board.input(number)  # type: ignore[attr-defined]
    say(ledger, board, number, ask("file_brief", brief=brief(
        number, descends_from=[{"repository": LEDGER, "number": of_number}])))
    return number


def test_both_pages_are_written_from_the_records_and_name_every_line() -> None:
    ledger, board, first = to("done")
    second = descending(ledger, board, first, "What follows from that?")
    board._dashboard_at = None
    board._dashboard()

    heat = page(ledger, views_of.HEAT_PATH)
    assert heat.startswith("# What has attention")
    assert f"[#{first}]" in heat, "the line's own root is on it"
    assert "## How each was reckoned" in heat
    # The arithmetic is shown, not a summary of it: a rule, its weight, and
    # the records that made it apply.
    assert "| Rule | Weight | Because of |" in heat

    tree = page(ledger, views_of.LINES_PATH)
    assert tree.startswith("# What came from what")
    assert f"[#{first}]" in tree and f"[#{second}]" in tree
    # The second hangs under the first, which is what it descends from.
    under = tree.split(f"## [#{first}]", 1)[1]
    assert f"[#{second}]" in under


def test_the_pages_are_not_written_again_when_they_would_not_differ() -> None:
    ledger, board, _ = to("done")
    board._dashboard_at = None
    board._dashboard()
    written = len(ledger.repos[LEDGER].order)
    board._dashboard_at = None
    board._dashboard()
    assert len(ledger.repos[LEDGER].order) == written, "nothing changed, so nothing was committed"


def test_a_ledger_with_no_record_says_so_rather_than_rendering_an_empty_table() -> None:
    at = datetime(2026, 12, 15, 3, 0, tzinfo=UTC)
    assert "No line of work has been started here yet." in views_of.heat_report(
        {}, ledger=LEDGER, now=at)
    assert "No line of work has been started here yet." in views_of.lineage({}, ledger=LEDGER, now=at)


def test_a_record_that_came_from_several_things_is_under_each_and_says_so() -> None:
    """Research is not a pedigree: a record with two parents is in both
    lines, and the page says where it is repeated."""
    ledger, board, first = to("done")
    second = ledger.opens("A second line of its own", "Please look into this.")
    board.input(second)
    say(ledger, board, second, ask("file_brief", brief=brief(second)))
    push_result(ledger, board, second)
    third = ledger.opens("What those two together say", "Please look into this.")
    board.input(third)
    say(ledger, board, third, ask("file_brief", brief=brief(
        third, descends_from=[{"repository": LEDGER, "number": first},
                              {"repository": LEDGER, "number": second}])))
    board._dashboard_at = None
    board._dashboard()

    tree = page(ledger, views_of.LINES_PATH)
    # Two roots, so two lines, and it is a member of each: it is drawn under
    # both, and neither is a repetition to mark.
    assert f"## [#{first}]" in tree and f"## [#{second}]" in tree
    under_first = tree.split(f"## [#{first}]", 1)[1].split("\n## ", 1)[0]
    under_second = tree.split(f"## [#{second}]", 1)[1].split("\n## ", 1)[0]
    assert f"[#{third}]" in under_first and f"[#{third}]" in under_second


def test_a_record_drawn_from_two_things_in_one_line_is_drawn_once_and_points_back() -> None:
    """A diamond inside one line: the record is under the first of its
    parents, and the second place says where to look rather than drawing
    the whole of it again."""
    ledger, board, root = to("done")
    left = descending(ledger, board, root, "One way from it")
    push_result(ledger, board, left)
    right = descending(ledger, board, root, "Another way from it")
    push_result(ledger, board, right)
    both = ledger.opens("What those two ways say together", "Please look into this.")
    board.input(both)
    say(ledger, board, both, ask("file_brief", brief=brief(
        both, descends_from=[{"repository": LEDGER, "number": left},
                             {"repository": LEDGER, "number": right}])))
    board._dashboard_at = None
    board._dashboard()

    tree = page(ledger, views_of.LINES_PATH)
    assert tree.count(f"## [#{root}]") == 1, "one line, since both ways come from the same root"
    assert tree.count(f"[#{both}]") == 2, "under each of the two ways"
    assert "it came from more than one thing" in tree
