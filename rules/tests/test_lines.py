"""Lines of work: what a record came from, the marks on it, and what is
known not to be so."""
from __future__ import annotations

from catcore.blackboard import lines
from catcore.contracts import CONTRACT_VERSION
from catcore.rules.blackboard import Blackboard

from .board import LEDGER, MemoryLedger, ask, brief
from .drive import SETTINGS, grant, make, push_result, push_status, say, view

CAT = SETTINGS.cat.account
ANA = {"actor_class": "person", "person": "Ana Lopez", "message": "https://example.slack.com/archives/C1/p1"}
LONG_AGO_S = 30 * 86400


def filed(ledger: MemoryLedger, board: Blackboard, *came_from: int, author: str = "a-researcher",
          asker: dict | None = None) -> int:
    """A request with a Brief that names what it came from. By cat alone, or by cat for a person, when asked."""
    title, text = "Which pathways does crotamine act on?", "Please find out."
    if author == CAT:
        request = {"kind": "Request", "contract_version": CONTRACT_VERSION, "title": title, "ask": text,
                   "asker": asker or {"actor_class": "cat", "account": CAT}}
        number = ledger.opens(title, text + "\n\n" + ask("submit_request", request=request), author=CAT)
    else:
        number = ledger.opens(title, text, author=author)
    board.input(number)
    parents = [{"repository": LEDGER, "number": one} for one in came_from]
    say(ledger, board, number, ask("file_brief", brief=brief(number, descends_from=parents or None)), author=author)
    assert view(ledger, number).state == "briefed", view(ledger, number).replies[-1][1]
    return number


def last(ledger: MemoryLedger, number: int):  # type: ignore[no-untyped-def]
    return view(ledger, number).replies[-1][1]


def refused(ledger: MemoryLedger, number: int) -> list[str]:
    reply = last(ledger, number)
    assert not reply.enacted
    return [check.name for check in reply.failed_checks]


def known(ledger: MemoryLedger, board: Blackboard, author: str = CAT, asked_for: dict | None = None,
          **changes: object) -> int:
    record = {"kind": "Known", "contract_version": CONTRACT_VERSION, "known": "refuted",
              "claim": "Crotamine enters cells only through clathrin-coated pits.",
              "evidence": [{"reference": "https://example.org/papers/uptake",
                            "quote": "Uptake was unchanged when clathrin-mediated endocytosis was blocked."}],
              "recorded_at": "2026-12-08T12:00:00Z", **changes}
    record = {name: value for name, value in record.items() if value is not None}
    number = ledger.opens("Refuted: crotamine enters only through clathrin-coated pits",
                          "What was found.\n\n" + ask("record_state", known=record, asked_for=asked_for), author=author)
    board.input(number)
    return number


def views(ledger: MemoryLedger) -> dict[int, object]:
    return {number: view(ledger, number) for number in ledger.issues}


def test_a_brief_says_what_it_came_from_and_the_blackboard_states_what_it_checked() -> None:
    ledger, board = make()
    first = filed(ledger, board)
    second = filed(ledger, board, first)
    reply = last(ledger, second)
    assert (reply.descends_from, view(ledger, second).parents) == ([first], [first])
    assert f"It came from #{first}." in ledger.issue(second).comments[-1].body
    # What is not a record of this ledger is refused: no such issue, and another repository's.
    third = ledger.opens("Another", "Please.")
    board.input(third)
    for named in ([{"repository": LEDGER, "number": 999}], [{"repository": "example-org/elsewhere", "number": first}],
                  [{"repository": LEDGER, "number": third}]):
        wrong = brief(third, descends_from=named)
        say(ledger, board, third, ask("file_brief", brief=wrong))
        want = "descent.names-itself" if named[0]["number"] == third and named[0]["repository"] == LEDGER \
            else "descent.not-a-record-here"
        assert refused(ledger, third) == [want]
    # A later Brief on the first that names the second would close a circle: that link is left out.
    say(ledger, board, first, ask("file_brief", brief=brief(first, task="Again, knowing what the second found.",
                                                           descends_from=[{"repository": LEDGER, "number": second}])))
    assert last(ledger, first).enacted and view(ledger, first).parents == []


def test_lines_are_reckoned_from_the_links_and_say_whose_each_is() -> None:
    ledger, board = make()
    root = filed(ledger, board)
    child = filed(ledger, board, root)
    grandchild = filed(ledger, board, child)
    alone = filed(ledger, board, author=CAT)                      # a bright idea of cat's own
    for_ana = filed(ledger, board, author=CAT, asker={**ANA, "actor_class": "cat", "account": CAT})
    both = filed(ledger, board, root, alone, author=CAT)          # drew on a person's line and on cat's own
    found = {line.root: line for line in lines.lines(views(ledger))}
    assert sorted(found) == [root, alone, for_ana]
    assert found[root].members == [root, child, grandchild, both] and not found[root].cats_own
    assert found[alone].members == [alone, both] and found[alone].cats_own
    assert not found[for_ana].cats_own
    assert found[root].open == [root, child, grandchild, both] and found[root].running == []
    all_views = views(ledger)
    assert lines.roots_of(both, all_views) == [root, alone]
    # A record in a person's line is not cat's own, whatever else it drew on.
    assert not lines.cats_own(both, all_views) and lines.cats_own(alone, all_views)
    # The blackboard reads the same by walking up from one record.
    assert board._cats_own_line(alone) and not board._cats_own_line(both) and not board._cats_own_line(grandchild)


def test_a_person_marks_a_line_with_a_command_and_the_reason_in_the_same_comment() -> None:
    ledger, board = make()
    root = filed(ledger, board)
    child = filed(ledger, board, root)
    say(ledger, board, root, "Two runs reached this from different sources.\n\n/hotter")
    reply = last(ledger, root)
    assert (reply.event.event_kind, reply.mark.mark, reply.mark.heat, reply.mark.whole_line) == ("mark-set", "heat", 2, True)
    assert "Heat judged to be 2" in ledger.issue(root).comments[-1].body
    say(ledger, board, root, "/keep")
    marks = view(ledger, root).marks
    assert (marks["heat"].heat, marks["decision"].mark) == (2, "keep") and marks["heat"].a_persons
    # The marks on a line hold for what descends from it, and a nearer one counts before them.
    all_views = views(ledger)
    assert {name: one.mark for name, one in lines.marks_on(child, all_views).items()} == {"heat": "heat", "decision": "keep"}
    say(ledger, board, child, "No access to the archive this needs.\n\n/avoid")
    assert lines.marks_on(child, views(ledger))["decision"].mark == "avoid"
    assert lines.marks_on(root, views(ledger))["decision"].mark == "keep"
    # A mark of heat or of avoid gives its reason.
    say(ledger, board, root, "/cooler")
    assert refused(ledger, root) == ["mark.no-rationale"]
    say(ledger, board, root, "/unmark")
    assert view(ledger, root).marks == {}
    say(ledger, board, root, "/unmark")
    assert refused(ledger, root) == ["mark.nothing-to-take-off"]
    # A request's state is not moved by a mark.
    assert view(ledger, root).state == "briefed"


def test_cats_own_mark_never_replaces_a_persons() -> None:
    ledger, board = make()
    number = filed(ledger, board)
    heat = ask("set_mark", mark="heat", heat=1, rationale="It bears on the group's first question.")
    say(ledger, board, number, heat, author=CAT)
    assert not view(ledger, number).marks["heat"].a_persons
    # cat changes its own, and a person's takes its place.
    say(ledger, board, number, ask("set_mark", mark="heat", heat=3, rationale="A second source agrees."), author=CAT)
    assert view(ledger, number).marks["heat"].heat == 3
    say(ledger, board, number, ask("set_mark", mark="heat", heat=-1, rationale="Less than it looks.", asked_for=ANA),
        author=CAT)
    mark = view(ledger, number).marks["heat"]
    assert (mark.heat, mark.a_persons, mark.by.person) == (-1, True, "Ana Lopez")
    say(ledger, board, number, heat, author=CAT)
    assert refused(ledger, number) == ["mark.a-persons-stands"] and view(ledger, number).marks["heat"].heat == -1
    # cat may still decide what no person has: keep or avoid is another mark than heat.
    say(ledger, board, number, ask("set_mark", mark="avoid", rationale="The source is behind a sign-in."), author=CAT)
    assert view(ledger, number).marks["decision"].mark == "avoid"
    # Taking marks off: cat only its own; a person, all.
    say(ledger, board, number, ask("set_mark", mark="clear"), author=CAT)
    assert sorted(view(ledger, number).marks) == ["heat"]
    say(ledger, board, number, ask("set_mark", mark="clear"), author=CAT)
    assert refused(ledger, number) == ["mark.a-persons-stands"]
    # A runner, or another agent, sets none.
    say(ledger, board, number, ask("set_mark", mark="keep"), author="github-actions[bot]")
    assert refused(ledger, number) == ["mark.not-yours-to-set"]


def test_a_person_takes_up_cats_own_line_by_marking_it() -> None:
    ledger, board = make()
    alone = filed(ledger, board, author=CAT)
    after = filed(ledger, board, alone, author=CAT)
    assert board._cats_own_line(after)
    say(ledger, board, alone, "/keep")
    assert not board._cats_own_line(after) and not lines.lines(views(ledger))[0].cats_own


def test_what_is_known_not_to_be_so_is_a_closed_record_with_its_evidence() -> None:
    ledger, board = make()
    about = filed(ledger, board)
    number = known(ledger, board, asked_for=ANA, about=[about])
    issue, reply = ledger.issue(number), last(ledger, number)
    assert (reply.event.event_kind, reply.known, reply.provisional, reply.descends_from) == (
        "state-recorded", "refuted", None, [about])
    assert not issue.open and {"kind:state", "known:refuted"} <= set(issue.labels) and "provisional" not in issue.labels
    seen = view(ledger, number)
    assert (seen.known, seen.provisional, seen.state, seen.parents) == ("refuted", False, None, [about])
    # It is in the line of what it is about.
    assert lines.lines(views(ledger))[0].known == [number]
    # No evidence, no record; and what is to be avoided says what it depends on.
    assert refused(ledger, known(ledger, board, evidence=None)) == ["state.no-evidence"]
    assert refused(ledger, known(ledger, board, known="avoid")) == ["state.avoid-without-condition"]
    assert refused(ledger, known(ledger, board, about=[999])) == ["descent.not-a-record-here"]
    assert refused(ledger, known(ledger, board, author="another-agent[bot]")) == ["state.not-yours-to-record"]
    # A person makes one directly, with a typed input.
    direct = known(ledger, board, author="a-researcher", known="unknown", claim="A structure of the complex.",
                   evidence=[{"reference": "https://example.org/search?q=complex"}])
    assert (view(ledger, direct).known, view(ledger, direct).provisional) == ("unknown", False)


def test_one_cat_records_by_itself_is_provisional_until_a_person_confirms_it() -> None:
    ledger, board = make()
    number = known(ledger, board, known="avoid", condition="Until the archive can be read without a sign-in.")
    assert view(ledger, number).provisional and "provisional" in ledger.issue(number).labels
    assert "provisional" in ledger.issue(number).comments[-1].body
    say(ledger, board, number, ask("record_state", standing="confirmed"), author=CAT)
    assert refused(ledger, number) == ["state.a-persons-to-confirm"]
    say(ledger, board, number, "/confirm")
    assert not view(ledger, number).provisional and "provisional" not in ledger.issue(number).labels
    say(ledger, board, number, "/confirm")
    assert refused(ledger, number) == ["state.not-provisional"]
    # Once a person stands behind it, cat does not withdraw it; a person does.
    say(ledger, board, number, ask("record_state", standing="withdrawn"), author=CAT)
    assert refused(ledger, number) == ["state.a-persons-stands"]
    say(ledger, board, number, "The archive is in the corpus now.\n\n/withdraw")
    assert view(ledger, number).withdrawn and "withdrawn" in ledger.issue(number).labels
    assert lines.lines(views(ledger))[0].known == []
    say(ledger, board, number, "/withdraw")
    assert refused(ledger, number) == ["state.withdrawn"]
    # cat withdraws its own that no person has confirmed.
    own = known(ledger, board)
    say(ledger, board, own, ask("record_state", standing="withdrawn"), author=CAT)
    assert view(ledger, own).withdrawn


def test_a_known_record_is_put_back_when_it_is_changed_by_hand_and_a_missed_word_is_taken_up() -> None:
    ledger, board = make()
    number = known(ledger, board)
    ledger.labels_by_hand(number, ("known:attempted",))
    ledger.reopens(number) if hasattr(ledger, "reopens") else ledger.reopen(number)
    ledger.says(number, "/confirm")
    board.sweep(ledger.now().replace(year=2026, month=11))
    issue = ledger.issue(number)
    assert not issue.open and {"kind:state", "known:refuted"} <= set(issue.labels)
    assert "known:attempted" not in issue.labels and not view(ledger, number).provisional


def test_cats_own_lines_have_the_share_of_a_window_the_grant_gives_them() -> None:
    ledger, board = make()
    grant(ledger, runs_per_window=4, runs_at_once=4, own_lines_share=0.5)
    board.settings = SETTINGS.model_copy(update={"limits": SETTINGS.limits.model_copy(update={"runs_at_once": 9})})
    board.tick()
    theirs = filed(ledger, board)
    own = [filed(ledger, board, author=CAT) for _ in range(3)]
    follow = [filed(ledger, board, theirs, author=CAT) for _ in range(2)]
    go = ask("approve_launch")
    for number in own[:2]:
        say(ledger, board, number, go, author=CAT)
        assert view(ledger, number).state == "launching"
    # Half of four have gone to cat's own lines: no third, while work on a person's line goes on.
    say(ledger, board, own[2], go, author=CAT)
    assert refused(ledger, own[2]) == ["resources.own-lines-share"]
    say(ledger, board, follow[0], go, author=CAT)
    assert view(ledger, follow[0]).state == "launching"
    # A person takes the third up, and it is no longer counted as cat's own.
    say(ledger, board, own[2], "/keep")
    say(ledger, board, own[2], go, author=CAT)
    assert view(ledger, own[2]).state == "launching"
    say(ledger, board, follow[1], go, author=CAT)
    assert refused(ledger, follow[1]) == ["resources.runs-per-window"]
    assert push_status and push_result


def test_a_synthesis_joins_what_several_records_found_and_is_in_each_of_their_lines() -> None:
    ledger, board = make()
    one, two = filed(ledger, board), filed(ledger, board)
    record = {"kind": "Synthesis", "contract_version": CONTRACT_VERSION, "joins": [one, two],
              "says": "Both report action on potassium channels.", "recorded_at": "2026-12-08T12:00:00Z"}

    def joined(author: str = CAT, **changes: object) -> int:
        number = ledger.opens("What the two runs found together",
                              "Both report it.\n\n" + ask("record_synthesis", synthesis={**record, **changes}), author=author)
        board.input(number)
        return number

    number = joined()
    reply, issue = last(ledger, number), ledger.issue(number)
    assert (reply.event.event_kind, reply.descends_from) == ("synthesis-recorded", [one, two])
    assert not issue.open and "kind:synthesis" in issue.labels and view(ledger, number).synthesis
    found = {line.root: line.members for line in lines.lines(views(ledger))}
    assert found == {one: [one, number], two: [two, number]}
    # It joins at least two records, each of this ledger, and is cat's to write.
    assert refused(ledger, joined(joins=[one])) == ["synthesis.joins-fewer-than-two"]
    assert refused(ledger, joined(joins=[one, 999])) == ["descent.not-a-record-here"]
    assert refused(ledger, joined(author="a-researcher")) == ["synthesis.not-from-cat"]
    # Opened by hand, it is closed again.
    ledger.reopen(number)
    board.sweep(ledger.now().replace(year=2026, month=11))
    assert not ledger.issue(number).open


def test_a_reader_is_told_when_the_blackboard_is_about_to_start_a_run_again() -> None:
    """The blackboard reports a failure and then starts the next run, which
    takes some seconds to make. On 2026-12-21 cat read a record in that gap,
    took the failure for the end of it, and filed a replacement fourteen
    seconds before the retry was launched: two runs for one question. The
    rule the blackboard goes by is now one a reader can go by too."""
    from types import SimpleNamespace

    from catcore.blackboard.view import starts_again

    def view(state: str, outcome: str | None, cause: str | None, launches: int, brief: str | None = "c1") -> object:
        return SimpleNamespace(state=state, run_id="r-0001-01", launches=launches, brief_source=brief,
                               runs={"r-0001-01": SimpleNamespace(outcome=outcome, cause=cause)})

    # It never started: a second run is coming, and a third after that.
    assert starts_again(view("failed", "failed", "did-not-start", 1))
    assert starts_again(view("failed", "failed", "did-not-start", 2))
    assert not starts_again(view("failed", "failed", "did-not-start", 3)), "and then no more"
    # Most causes get the one launch somebody asked for and one of the blackboard's own.
    assert starts_again(view("failed", "failed", "rate-limit", 1))
    assert not starts_again(view("failed", "failed", "rate-limit", 2))
    assert starts_again(view("timed-out", "timed-out", None, 1))
    # A cause a second run would meet again is not started again, and neither is work that has not ended badly.
    assert not starts_again(view("failed", "failed", "brief-not-answered", 1))
    assert not starts_again(view("done", "accepted", None, 1))
    assert not starts_again(view("launching", None, None, 1))
    assert not starts_again(view("failed", "failed", "did-not-start", 1, brief=None))
