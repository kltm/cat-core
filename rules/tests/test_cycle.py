"""A cycle of autonomous mode: cat wakes with no person asking, is shown the
state of the work as code prepared it, acts within what it is granted, and
leaves a decision record."""
from __future__ import annotations

import json

from catcore.blackboard.view import by_cat_alone
from catcore.cat import cat as cat_module
from catcore.cat import cycle as cycle_of
from catcore.cat import mode as mode_of

from .board import ORG, ask
from .drive import grant, push_result, push_status, say
from .test_with_cat import (
    ANA,
    CAT,
    CHANNEL,
    HAPPENED,
    LEDGER,
    World,
    asks_and_approves,
    calling,
    calls,
)

#: The request `asks_and_approves` files. Nothing is opened between it and
#: the next: whether cat works by itself is cat's own state, and a stretch
#: has no record, so a cycle's first request is #2.
FIRST = 1


def autonomous(*steps: object) -> tuple[World, int, str]:
    """A person's request has returned, and a person tells cat to start
    working by itself."""
    world, first, thread = asks_and_approves()
    push_status(world.ledger, world.board, first)
    push_result(world.ledger, world.board, first)
    world.model.steps += ["The result is back.", *steps]
    world.events(first)
    grant(world.ledger)
    world.board.tick()
    world.works_by_itself()
    return world, first, thread


def decisions(world: World) -> dict[int, dict]:
    """The decision record of each cycle, as cat wrote it. A stretch has no
    record on the ledger: what a cycle decided is cat's own, in its log and
    its store, and only the reason it chose a line reaches the ledger."""
    out: dict[int, dict] = {}
    for line in world.log.lines:
        record = (line.get("attributes") or {}).get("decision") if line.get("body") == "cycle" else None
        if record:
            out[int(record["cycle"])] = record
    return out


def shown(world: World) -> dict:
    """What the newest cycle was given."""
    history = world.cat.store.thread(cat_module.CYCLE).history
    return json.loads(next(one.text for one in reversed(history)
                           if one.kind == "event" and HAPPENED not in one.text))


def test_cat_follows_up_a_persons_idea_by_itself_and_every_decision_is_on_the_ledger() -> None:
    world, first, thread = autonomous(
        calls("read_result", number=FIRST),
        calls("file_request", title="Which of those pathways are in muscle?", ask="Which are in muscle cells?",
              task="Of the pathways found, say which are reported in muscle cells.", runner_class="Researcher",
              builds_on=[FIRST]),
        calls("go_ahead", number=2),
        calls("decide", summary="Followed up the result on line 1 with one Researcher.",
              leads=[{"line": FIRST, "chosen": True, "why": "Its result names pathways nothing has looked at in muscle."},
                     {"line": 999, "chosen": False, "why": "Not a line."}]),
    )
    posts = len(world.slack.posts)
    world.cycles()                           # cat wakes with no person asking
    follow = max(world.ledger.issues)
    seen = world.client.read(follow)
    # cat filed it by itself, naming what it built on, and started it within its grant.
    assert (seen.filed_by.actor_class, seen.filed_by.person, seen.parents, seen.state) == ("cat", None, [first], "launching")
    launched = next(reply for _, reply in seen.replies if reply.event.event_kind == "launch-recorded" and reply.operation)
    assert launched.resources_version and launched.event.asked_by.person is None
    # Nothing was posted to anyone.
    assert len(world.slack.posts) == posts
    # What it was shown was prepared by code: the grant, the line, its heat as judged, and what code noticed of it.
    given = shown(world)
    assert given["what_you_are_granted"]["left"] == 3 and given["stretch"]["cycle"] == 1
    line = given["lines"][0]
    assert (line["starts_at"], line["whose"]) == (first, "a person's")
    assert {one["noticed"] for one in line["what_code_noticed"]} >= {"a-person-spoke", "a-result-to-read"}
    assert line["heat"] == "not judged yet" and line["untouched_for_h"] is not None
    # The decision record: the model's lines and reasons; what was read, written, and drawn from what the turn did.
    record = decisions(world)[1]
    assert (record["woke_on"], record["read"], record["drawn"]) == ("a person", [first], {"started": 1, "out": 1, "granted": 3})
    assert [(one["record"], one["operation"]) for one in record["wrote"]] == [
        (follow, "submit_request"), (follow, "file_brief"), (follow, "approve_launch")]
    assert [one["line"] for one in record["leads"]] == [first]          # a line that is not one is left out
    assert "heat" not in record["leads"][0], "nobody had judged it, and the record does not say otherwise"
    assert "a-result-to-read" in record["leads"][0]["rules"]
    assert record["resources_version"] == launched.resources_version
    # The reason it chose the line is on the record of that line, not on a record of the cycle.
    assert "in cycle 1" in world.ledger.issue(first).comments[-1].body
    assert record["leads"][0]["why"] in world.ledger.issue(first).body
    # cat's own writes do not wake it again.
    assert not world.cat.works()

    # Its run returns: no thread hears of it, and cat wakes, reads it, and judges it by itself.
    world.model.steps += [
        calls("read_result", number=follow),
        calls("assess", number=follow, value="accepted", reason="Each pathway has a source that names muscle cells."),
        calls("mark", number=first, mark="heat", heat=1, reason="The muscle pathways bear on the group's first question."),
        calls("record_known", known="unknown", claim="A report of the second pathway in cardiac muscle.",
              evidence=[{"reference": f"#{follow}"}], about=[follow]),
        calls("decide", summary="Read the follow-up, accepted it, and raised the line's heat.",
              leads=[{"line": first, "chosen": True, "why": "The follow-up returned and bears on the first question."}]),
    ]
    push_status(world.ledger, world.board, follow)
    push_result(world.ledger, world.board, follow)
    world.events(follow)
    assert len(world.slack.posts) == posts
    after = world.client.read(follow)
    assert [who for (_, who) in after.assessments] == [CAT]
    heat = world.client.read(first).marks["heat"]
    assert (heat.heat, heat.a_persons) == (1, False)
    known = world.client.read(max(world.ledger.issues))
    assert (known.known, known.provisional, known.parents) == ("unknown", True, [follow])
    second = decisions(world)[2]
    assert second["read"] == [follow] and second["drawn"]["out"] == 0 and second["leads"][0]["chosen"]
    assert shown(world)["your_last_decision"].startswith("Followed up the result")
    assert shown(world)["since_your_last_cycle"][0]["event"] == "result-accepted"
    assert thread


def test_a_cycle_does_only_what_is_cats_to_do_by_itself_and_is_held_to_its_grant() -> None:
    world, first, _ = autonomous(
        calls("set_mode", mode="event-driven"),                                # a person's to tell it
        calls("file_request", title="An idea", ask="An idea?", task="Look into it.", runner_class="Researcher",
              builds_on=[FIRST]),                                               # not read in this cycle
        calls("go_ahead", number=FIRST),                                        # a request that has ended
        "I started nothing.",                                                   # and no decision of its own
    )
    world.cycles()
    history = world.cat.store.thread(cat_module.CYCLE).history
    results = [json.loads(one.text) for one in history if one.kind == "result"]
    # No person is in a cycle, so there is no one whose word could change it.
    assert results[0]["refused"] == "a-persons-to-ask"
    assert results[1] == {"refused": "builds-on-what-was-not-read", "not_read": [first],
                          "note": "Read a record before you say that work builds on it."}
    assert results[2]["enacted"] is False and results[2]["failed_checks"]
    assert world.cat.store.fact("mode") and '"autonomous"' in (world.cat.store.fact("mode") or "")
    # A cycle that ends with no decision of the model's still leaves its record, in the model's words.
    record = decisions(world)[1]
    assert record["summary"] == "I started nothing." and "leads" not in record
    assert [one["operation"] for one in record["wrote"]] == ["approve_launch"]

    # Past the grant, the blackboard refuses by name, and the model is told.
    grant(world.ledger, runs_per_window=1)
    world.model.steps += [
        calls("file_request", title="One", ask="One?", task="One.", runner_class="Researcher"),
        calls("go_ahead", number=2),
        calls("file_request", title="Two", ask="Two?", task="Two.", runner_class="Researcher"),
        calls("go_ahead", number=3),
        calls("decide", summary="Started one of two: the grant gives one run in this window."),
    ]
    world.ledger.later(5)
    assert world.cat.wakes("an event", "cycle:again") and world.cat.works()
    results = [json.loads(one.text) for one in world.cat.store.thread(cat_module.CYCLE).history if one.kind == "result"]
    assert results[-2]["failed_checks"] == ["resources.runs-per-window"]
    assert decisions(world)[2]["drawn"] == {"started": 1, "out": 1, "granted": 1}


def test_a_cycle_runs_only_in_autonomous_mode_and_not_twice_for_what_one_has_seen() -> None:
    world, _, _ = autonomous()
    # A person's word put a cycle in the queue: cat does not wait for the clock.
    world.model.steps += [calls("decide", summary="Nothing to start.")]
    world.cycles()
    assert sorted(decisions(world)) == [1]
    # On the clock again, with nothing new: no cycle, and the model is not asked.
    world.ledger.later(cat_module.CYCLE_EVERY_S + 60)
    asked = world.model.asked if hasattr(world.model, "asked") else None
    assert world.cat.ticks() and world.cat.works()
    assert sorted(decisions(world)) == [1] and (asked is None or world.model.asked == asked)
    # Two wakes for what one cycle sees: the second does nothing.
    world.ledger.later(world.cat.quiet_every_s)
    world.model.steps += [calls("decide", summary="Still nothing to start.")]
    assert world.cat.wakes("an event", "cycle:a") and world.cat.wakes("an event", "cycle:b")
    while world.cat.works():
        pass
    assert sorted(decisions(world)) == [1, 2] and not world.model.steps
    # cat is asked for its report: it starts nothing more by itself.
    world.cat.told_mode(mode_of.call_meeting(mode_of.read(world.cat.store),
                                             at=world.ledger.now(), by="Ana Lopez"))
    world.cat._mode = "awaiting-clearance"
    assert not world.cat.wakes("an event")
    # A cycle asked for while it stands there is left alone before the model is asked.
    world.cat._mode = "autonomous"
    world.ledger.later(world.cat.quiet_every_s)
    assert world.cat.wakes("the clock") and world.cat.works()
    assert sorted(decisions(world)) == [1, 2]
    assert ANA and CHANNEL


def test_only_the_warmest_lines_are_shown_and_the_rest_are_counted() -> None:
    """A cycle's cost is what it is shown, read again at every step of its
    turn. The first cycle on C-BRAIN's ledger of fifty records cost 238,699
    tokens of input (2026-12-11), so the coldest lines are left out, said to
    be left out, and still reachable by search_ledger and read_request."""
    from catcore.cat.cycle import LINES, RECORDS
    from catcore.cat.cycle import shown as shown_of

    world, _, _ = autonomous(calls("decide", summary="Nothing to start."))
    # More lines of work than a cycle is shown, each a request of its own.
    for number in range(LINES + 4):
        filed = world.ledger.opens(f"A line of work, number {number}", "Please look into it.")
        world.board.input(filed)
    world.cycles()
    made = cycle_of.prepare(world.client, ORG, world.ledger.now(), world.cat._state())
    state = shown_of(made, world.ledger.now(), "https://example.invalid/issues")
    assert len(state["lines"]) == LINES
    left = state["colder_lines_not_shown"]
    assert left["how_many"] == len(made.lines) - LINES
    assert "search_ledger" in left["note"] and "read_request" in left["note"]
    # The ones judged hottest are the ones kept, and among those of one heat the most lately touched:
    # nothing shown was judged colder than anything left out.
    kept = [one["starts_at"] for one in state["lines"]]
    assert kept == [one.root for one in sorted(
        made.lines, key=lambda one: (made.heats[one.root].avoided, one.cats_own, -made.heats[one.root].total,
                                     made.heats[one.root].untouched_h, one.root))][:LINES]
    assert RECORDS >= 1


def test_how_often_cat_wakes_is_the_groups_and_the_quiet_pace_follows_it() -> None:
    """kltm, 2026-12-11, asking for a cat-heavy stretch: with a hundred runs
    granted, what binds is how often cat wakes, not the grant. So the cycle's
    period is the group's, in the settings."""
    from catcore.cat.cat import CYCLE_EVERY_S, QUIET_IN_CYCLES, Cat
    from catcore.cat.store import Store

    world = World()
    assert (world.cat.cycle_every_s, world.cat.quiet_every_s) == (CYCLE_EVERY_S,
                                                                  CYCLE_EVERY_S * QUIET_IN_CYCLES)
    quick = Cat(world.client, world.slack, world.model, Store(), account=CAT, ledger=LEDGER,
                classes=("Researcher",), answered=world.answered, now=world.ledger.now,
                cycle_every_s=300)
    # A group that quickens the cycle quickens the quiet pace with it.
    assert (quick.cycle_every_s, quick.quiet_every_s) == (300, 1200)


def test_a_cycle_prepares_a_persons_request_and_still_cannot_start_it() -> None:
    """kltm, 2026-12-11, of four questions he filed that cat left alone:
    "can you expand on why cat is paralyzed again?" Cat may not approve a
    person's request, which is right; it may now write the Brief, which
    starts nothing and saves them the work."""
    world, _, _ = autonomous(
        calls("read_request", number=2),
        calling("prepare_request", {
            "number": 2, "task": "Find what is reported, each claim with its passage.",
            "runner_class": "Researcher"}),
        calls("decide", summary="Prepared #2 for its person; starting it is theirs."),
    )
    asked = world.ledger.opens("A question of a person's", "Please look into this.")
    world.board.input(asked)
    assert world.client.read(asked).state == "filed"
    world.cycles()

    seen = world.client.read(asked)
    # The Brief is on their request, and nothing is running: it waits for them.
    assert seen.state == "briefed" and seen.run_id is None
    briefed = next(reply for _, reply in seen.replies
                   if reply.enacted and reply.event.event_kind == "brief-accepted")
    assert by_cat_alone(briefed.event.asked_by)
    # And cat still cannot start it: that rule is untouched.
    say(world.ledger, world.board, asked, ask("approve_launch"), author=CAT)
    last = world.client.read(asked).replies[-1][1]
    assert not last.enacted
    assert [one.name for one in last.failed_checks or []] == ["launch.a-persons-to-start"]


def test_direction_is_what_a_person_said_in_this_stretch_and_goes_when_the_stretch_does() -> None:
    """kltm, 2026-12-12: a one-word "hold" given when he cleared one meeting
    was still being obeyed in a later stretch, and the words of the message
    that turned the mode back on were never shown to cat at all."""
    world, _, _ = autonomous()
    world.stops_by_itself()
    world.works_by_itself("Hold off for now.")
    made = cycle_of.prepare(world.client, ORG, world.ledger.now(), world.cat._state())
    # What the person said when they told cat to work by itself is the direction.
    assert "Hold off for now." in made.direction
    # A later stretch does not inherit it: what was said for one stretch
    # was being obeyed in the next, which is what span cat for forty minutes.
    world.stops_by_itself()
    world.works_by_itself("Work the four new questions first.")
    made = cycle_of.prepare(world.client, ORG, world.ledger.now(), world.cat._state())
    assert "Work the four new questions first." in made.direction
    assert "Hold off for now." not in made.direction
