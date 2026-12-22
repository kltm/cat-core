"""The heat of a line of work: a judgement written down as a mark, with what
code noticed of the line and how long it has gone untouched said beside it.

Until 2026-12-21 heat was a sum of eight weighted rules over a window of
hours, seven of which read who had touched the line and when. It measured
recent attention, and fell to nothing whenever people were quiet: on
2026-12-20 a four-day hold aged every line past the window, and the first
cycle after it found nothing warm over cat's own written plan. Heat is an
agent's evaluation of how interesting a line is (kltm), so nothing reckons
it now, and time is said separately.
"""
from __future__ import annotations

from datetime import timedelta

from catcore.blackboard import heat, lines

from .board import ask
from .drive import SETTINGS, make, push_result, push_status, say
from .test_lines import filed, known, views

CAT = SETTINGS.cat.account


def heat_of(ledger, root: int, intent: str | None = None, later_h: float = 0):  # type: ignore[no-untyped-def]
    all_views = views(ledger)
    line = next(one for one in lines.lines(all_views) if one.root == root)
    return heat.of(line, all_views, ledger.now() + timedelta(hours=later_h), heat.weights(intent))


def rules(found: heat.Heat) -> dict[str, tuple[int, ...]]:
    return {one.rule: one.because for one in found.applied}


def test_what_code_notices_of_a_line_is_a_fact_of_the_ledger_with_the_records_that_made_it_so() -> None:
    ledger, board = make()
    root = filed(ledger, board)                       # a person asked
    found = heat_of(ledger, root)
    # Noticing is not judging: nobody has said how interesting this is.
    assert rules(found) == {"a-person-spoke": (root,)}
    assert (found.judged, found.total, found.cold, found.said()["heat"]) == (None, 0, False, "not judged yet")
    # A run is out; then its result is back, and nothing has followed it.
    say(ledger, board, root, "/go")
    assert rules(heat_of(ledger, root))["work-is-out"] == (root,)
    push_status(ledger, board, root)
    push_result(ledger, board, root)
    found = heat_of(ledger, root)
    assert rules(found) == {"a-person-spoke": (root,), "a-result-to-read": (root,)} and found.judged is None
    assert found.said()["what_code_noticed"][1] == {
        "noticed": "a-result-to-read", "because_of": [root],
        "means": "a run returned a result that nothing has followed and nobody has assessed"}
    # A person disputes it: the result is read, and the dispute is itself noticed.
    say(ledger, board, root, ask("record_assessment", value="disputed", reason="The second finding is about another toxin."))
    found = heat_of(ledger, root)
    assert "a-result-to-read" not in rules(found) and rules(found)["a-person-disputed"] == (root,)
    # Work that follows a result means it was read; and what is refuted is noticed on the line.
    follow = filed(ledger, board, root, author=CAT)
    refuted = known(ledger, board, about=[root])
    found = heat_of(ledger, root)
    assert rules(found)["refuted"] == (refuted,) and follow in lines.lines(views(ledger))[0].members


def test_time_does_not_move_heat_and_is_said_beside_it() -> None:
    """A line nobody has touched for days was once declared less
    interesting for it. How long since something happened may hint at
    whether to pursue a line, and it is not how interesting the line is."""
    ledger, board = make()
    theirs = filed(ledger, board)
    now, later = heat_of(ledger, theirs), heat_of(ledger, theirs, later_h=96)
    assert now.untouched_h is not None and now.untouched_h < 1
    assert 95 < later.untouched_h < 97 and later.said()["untouched_for_h"] == round(later.untouched_h, 1)
    # Four days on nothing is noticed of it any more, and it is no colder: it was never judged.
    assert rules(later) == {} and (later.judged, later.cold) == (None, False)
    # A judgement stands however long it has stood.
    say(ledger, board, theirs, ask("set_mark", mark="heat", heat=3, rationale="The one result that surprised us."), author=CAT)
    assert (heat_of(ledger, theirs).judged, heat_of(ledger, theirs, later_h=24 * 30).judged) == (3, 3)
    # What cat itself filed is noticed as nothing, and earns the line nothing.
    own = filed(ledger, board, author=CAT)
    found = heat_of(ledger, own)
    assert rules(found) == {} and found.judged is None


def test_the_heat_is_the_mark_and_keep_and_avoid_are_decisions() -> None:
    ledger, board = make()
    root = filed(ledger, board)
    say(ledger, board, root, ask("set_mark", mark="heat", heat=2, rationale="It bears on the first question."), author=CAT)
    found = heat_of(ledger, root)
    # The mark is the heat itself, and not an amount added to anything.
    assert (found.judged, found.total, found.said()["heat"], found.said()["judged_by"]) == (2, 2, 2, "you")
    # A line judged not worth attention is cold; one a person marked to keep is not, whatever its heat.
    say(ledger, board, root, ask("set_mark", mark="heat", heat=-1, rationale="It came to nothing."), author=CAT)
    assert heat_of(ledger, root).cold
    say(ledger, board, root, "/keep")
    kept = heat_of(ledger, root, later_h=96)
    assert (kept.judged, kept.decision, kept.cold) == (-1, "keep", False)
    # One marked to avoid is cold, whatever its heat.
    say(ledger, board, root, ask("set_mark", mark="heat", heat=3, rationale="It matters after all."), author=CAT)
    say(ledger, board, root, "No access to what it needs.\n\n/avoid")
    avoided = heat_of(ledger, root)
    assert avoided.judged == 3 and avoided.avoided and avoided.cold


def test_a_group_says_how_far_back_what_is_noticed_looks() -> None:
    ledger, board = make()
    root = filed(ledger, board)
    intent = "---\nheat:\n  window_h: 24\n  weights:\n    a-person-spoke: 5\n    something-else: 2\n---\n\n# INTENT\n"
    given = heat.weights(intent)
    # Weights for what is noticed were once given here. Nothing is summed any more, so they are named as unused.
    assert (given.window_h, given.unknown) == (24, ("a-person-spoke", "something-else"))
    assert rules(heat_of(ledger, root, intent)) == {"a-person-spoke": (root,)}
    # A day and an hour on, the shorter time looked at notices nothing.
    assert rules(heat_of(ledger, root, intent, later_h=25)) == {}
    # An INTENT with no front matter, or none at all, looks back as far as the code says.
    assert heat.weights("# INTENT\n\nWhat we are after.").window_h == heat.weights(None).window_h == heat.WINDOW_H
