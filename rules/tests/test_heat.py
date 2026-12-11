"""The heat of a line, reckoned by code from the ledger's records."""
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


def test_each_rule_is_a_fact_of_the_ledger_with_the_records_that_made_it_apply() -> None:
    ledger, board = make()
    root = filed(ledger, board)                       # a person asked
    found = heat_of(ledger, root)
    assert rules(found) == {"a-person-spoke": (root,)} and (found.total, found.cold) == (3, False)
    # A run is out; then its result is back, and nothing has followed it.
    say(ledger, board, root, "/go")
    assert rules(heat_of(ledger, root))["work-is-out"] == (root,)
    push_status(ledger, board, root)
    push_result(ledger, board, root)
    found = heat_of(ledger, root)
    assert rules(found) == {"a-person-spoke": (root,), "a-result-to-read": (root,)} and found.total == 5
    # A person disputes it: the result is read, and the dispute is itself worth attention.
    say(ledger, board, root, ask("record_assessment", value="disputed", reason="The second finding is about another toxin."))
    found = heat_of(ledger, root)
    assert "a-result-to-read" not in rules(found) and rules(found)["a-person-disputed"] == (root,)
    # Work that follows a result means it was read; and what is refuted cools the line.
    follow = filed(ledger, board, root, author=CAT)
    refuted = known(ledger, board, about=[root])
    found = heat_of(ledger, root)
    assert rules(found)["refuted"] == (refuted,) and follow in lines.lines(views(ledger))[0].members


def test_what_cat_did_by_itself_raises_no_heat_and_a_quiet_line_goes_cold() -> None:
    ledger, board = make()
    own = filed(ledger, board, author=CAT)
    found = heat_of(ledger, own)
    assert rules(found) == {} and (found.total, found.cold) == (0, True)
    # Looked at four days on, nothing has happened on a person's line either.
    theirs = filed(ledger, board)
    found = heat_of(ledger, theirs, later_h=96)
    assert rules(found) == {"nothing-new": ()} and (found.total, found.cold) == (-2, True)


def test_a_mark_is_a_part_of_its_own_and_keep_and_avoid_are_decisions() -> None:
    ledger, board = make()
    root = filed(ledger, board)
    say(ledger, board, root, ask("set_mark", mark="heat", heat=2, rationale="It bears on the first question."), author=CAT)
    found = heat_of(ledger, root)
    assert (found.from_rules, found.from_mark, found.total, found.said()["mark_by"]) == (3, 2, 5, "cat")
    # A quiet line a person marked to keep is not cold; one marked to avoid is, whatever its heat.
    say(ledger, board, root, "/keep")
    quiet = heat_of(ledger, root, later_h=96)
    assert (quiet.total, quiet.decision, quiet.cold) == (0, "keep", False)
    say(ledger, board, root, "No access to what it needs.\n\n/avoid")
    avoided = heat_of(ledger, root)
    assert avoided.total > 0 and avoided.avoided and avoided.cold


def test_a_group_tunes_the_weights_in_its_intent() -> None:
    ledger, board = make()
    root = filed(ledger, board)
    intent = "---\nheat:\n  window_h: 24\n  weights:\n    a-person-spoke: 5\n    something-else: 2\n---\n\n# INTENT\n"
    given = heat.weights(intent)
    assert (given.weights["a-person-spoke"], given.weights["work-is-out"], given.window_h, given.unknown) == (
        5, 1, 24, ("something-else",))
    assert heat_of(ledger, root, intent).total == 5
    # A day and an hour on, the shorter time looked at finds nothing new.
    assert rules(heat_of(ledger, root, intent, later_h=25)) == {"nothing-new": ()}
    # An INTENT with no front matter, or none at all, has the weights given in code.
    assert heat.weights("# INTENT\n\nWhat we are after.").weights == heat.weights(None).weights
