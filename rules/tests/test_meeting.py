"""What ends a stretch of autonomous mode: a meeting is called, the runs
that are out are waited for, cat reports, and a person clears the report."""
from __future__ import annotations

import json

from catcore.cat import cat as cat_module
from catcore.cat import cycle
from catcore.contracts import markers

from .board import ORG, ask, brief
from .drive import grant, push_result, push_status, say
from .test_cycle import FIRST, autonomous, decisions, shown
from .test_with_cat import ANA, BEN, CAT, CHANNEL, World, calls

FOLLOW = calls("file_request", title="Which of those pathways are in muscle?", ask="Which are in muscle cells?",
               task="Of the pathways found, say which are reported in muscle cells.", runner_class="Researcher",
               builds_on=[FIRST])
REPORT = calls("report", found="One follow-up ran (#4): it reports the potassium-channel pathway, from one source.",
               failed="Nothing failed.", proposes="Look for a second source before building on it.",
               in_short="One follow-up ran and returned. Its finding rests on one source.")


def began(*steps: object, report_every_s: int | None = None, **granted: object) -> tuple[World, int, str]:
    """Autonomous mode is on, cat has heard of it, and its first cycle has run."""
    world, _, mode, _ = autonomous(*steps)
    world.cat.channel = CHANNEL
    if report_every_s is not None:
        # How long cat works before reporting of its own accord is cat's own,
        # from the installation's settings, and nothing the group grants.
        world.cat.report_every_s = report_every_s
    if granted:
        grant(world.ledger, **granted)
    world.events(mode)
    kept = json.loads(world.cat.store.fact("stretch") or "{}")
    return world, mode, str(kept.get("began") or "")


def last_post(world: World) -> tuple[str, str]:
    """The newest thing cat said in Slack: its time, and its words."""
    return list(world.slack._threads)[-1], world.slack.posts[-1][2]


def test_a_stretch_ends_in_a_meeting_whose_report_a_person_clears() -> None:
    world, mode, stretch = began(
        calls("read_result", number=FIRST), FOLLOW, calls("go_ahead", number=3),
        calls("decide", summary="Followed up line 1.", leads=[{"line": FIRST, "chosen": True, "why": "A result to build on."}]),
        runs_per_window=1, report_every_s=3600)
    follow = 3
    assert world.client.read(follow).state == "launching" and world.board.mode() == "autonomous"

    # The run returns, and cat has worked as long as it goes before reporting:
    # code calls the meeting, and cat reports.
    world.model.steps += [calls("read_result", number=follow), REPORT]
    push_status(world.ledger, world.board, follow)
    push_result(world.ledger, world.board, follow)
    world.ledger.later(3700)
    world.events(follow)
    assert world.board.mode() == "awaiting-clearance" and stretch
    called, reported = world.slack.posts[-2][2], world.slack.posts[-1][2]
    assert called.startswith("A meeting is called: I have worked as long as I go before reporting.") and "My report follows" in called
    assert reported.startswith("*The meeting's report is recorded:*") and "rests on one source" in reported
    replies = [reply for _, reply in world.client.read(mode).replies]
    assert [(one.event.event_kind, one.meeting_reason, one.report_kind) for one in replies[-2:]] == [
        ("meeting-called", "a-period", "meeting-call"), ("report-recorded", None, "meeting")]

    # The report on the ledger: cat's own sections, and what code put together from the records.
    report = markers.without(world.client.read(mode).source(replies[-1].answers).body)
    assert report.startswith("# The meeting's report") and "as long as I go before reporting" in report
    assert "Why each cycle chose a line of work is in the account of that work." in report
    assert "cat started 1 of the 1 runs" in report
    assert "## What was done, and what was found\n\nOne follow-up ran (#4)" in report
    # cat's own short line leads the report, and the reckoning of every
    # line is the dashboard's, not the report's: the first report on C-BRAIN
    # listed forty-one lines and buried the two that mattered.
    assert report.splitlines()[2].startswith("> One follow-up ran")
    assert "## What changed" in report and "### The warmest lines of work now" in report
    assert "is on the dashboard: [DASHBOARD.md](https://github.com/example-org/ledger/blob/main/DASHBOARD.md)" in report
    assert "### Lines of work people started or marked" not in report
    assert "a-person-spoke (+3)" not in report and f"[#{FIRST}]" in report
    assert f"- [#{follow}](https://github.com/example-org/ledger/issues/{follow}) Which of those pathways are in muscle?: done" in report
    assert "## To clear this report" in report
    # No decision record was written for the meeting's turn, and the model was asked for nothing else.
    assert sorted(decisions(world, mode)) == [1] and not world.model.steps

    # Until it is cleared cat starts nothing by itself, and still does what a person asks.
    own = world.ledger.opens("An idea", "An idea.\n\n" + ask("submit_request", request={
        "kind": "Request", "contract_version": "0.1", "title": "An idea", "ask": "An idea.",
        "asker": {"actor_class": "cat", "account": CAT}}), author=CAT)
    world.board.input(own)
    say(world.ledger, world.board, own, ask("file_brief", brief={
        "kind": "Brief", "contract_version": "0.1", "id": "brief-own", "request": {"repository": "example-org/ledger", "number": own},
        "task": "Look.", "runner_class": "Researcher", "latitude": "narrow",
        "written_by": {"actor_class": "cat", "account": CAT}}), author=CAT)
    say(world.ledger, world.board, own, ask("approve_launch"), author=CAT)
    assert [c.name for c in world.client.read(own).replies[-1][1].failed_checks] == ["launch.meeting-uncleared"]
    assert not world.cat.wakes("an event")

    # A person clears it in the thread of the report, in their own words. Another stretch begins.
    at, _ = last_post(world)
    world.model.steps += [
        calls("clear_meeting", direction="Look at the second source first."), "Cleared. I will look at the second source first.",
        calls("decide", summary="Nothing to start yet under the new direction."),
    ]
    world.says(BEN, "Good. Cleared: look at the second source first.", at)
    # Another stretch begins. Nothing on the ledger says so: it shows in
    # cat's own cycle count, below, because a stretch is cat's alone.
    assert world.board.mode() == "autonomous"
    cleared = world.client.read(mode).replies[-1][1]
    assert (cleared.event.event_kind, cleared.event.asked_by.person) == ("meeting-cleared", "Ben Okafor")
    world.events(mode)
    given = shown(world)
    assert "second source first" in given["said_at_the_last_clearance"] and given["stretch"]["cycle"] == 1
    # The count does not begin again with the stretch: it is over the window
    # the grant names, which no clearance resets.
    assert given["what_you_are_granted"]["started_so_far"] == 1
    assert sorted(decisions(world, mode)) == [1]


def test_a_meeting_a_person_calls_waits_for_the_runs_that_are_out() -> None:
    world, mode, stretch = began(
        calls("read_result", number=FIRST), FOLLOW, calls("go_ahead", number=3), calls("decide", summary="Followed up line 1."))
    follow = 3
    posts = len(world.slack.posts)
    say(world.ledger, world.board, mode, "/meeting")
    world.events(mode)
    # A run of cat's own is out: nothing is written yet, and the model is not asked.
    assert world.board.mode() == "meeting" and len(world.slack.posts) == posts and not world.model.steps
    world.model.steps += [REPORT]
    push_status(world.ledger, world.board, follow)
    push_result(world.ledger, world.board, follow)
    world.events(follow)
    assert world.board.mode() == "awaiting-clearance" and len(world.slack.posts) == posts + 1
    report = markers.without(world.ledger.issue(mode).comments[-2].body)
    assert "The meeting was called because" not in report and "# The meeting's report" in report
    # Cleared on the ledger, in plain words.
    say(world.ledger, world.board, mode, "Thanks. Go on as you were.")
    assert world.board.mode() == "autonomous" and stretch


def test_a_person_asks_cat_for_a_status_and_nothing_is_filed() -> None:
    world, mode, stretch = began(calls("decide", summary="Nothing to start."))
    world.model.steps += [calls("ask_for_report"), "Where things stand is coming, in this thread.",
                          calls("report", found="One request of a person's has returned.",
                                in_short="One result is back.")]
    before = len(world.client.read(mode).replies)
    asked = world.says(ANA, f"<@{world.slack.own_id()}> where do things stand?")
    assert world.board.mode() == "autonomous" and stretch
    # A status report is said, not filed: nothing of it reaches the ledger, and the person who
    # asked is answered in their own thread (kltm, 2026-12-12).
    assert len(world.client.read(mode).replies) == before and not world.model.steps
    channel, thread, text = world.slack.posts[-1]
    assert (channel, thread) == (CHANNEL, asked.ts)
    assert "One result is back." in text and "One request of a person's has returned." in text
    assert "nothing was written for this" in text and "DASHBOARD.md" in text

    # Asked for on the ledger with no stretch under way, it is written all the same, and told in the channel.
    say(world.ledger, world.board, mode, "/event-driven")
    world.model.steps += [calls("report", found="Nothing is running.")]
    say(world.ledger, world.board, mode, "/report")
    world.events(mode)
    assert world.board.mode() == "event-driven"
    report = markers.without(world.ledger.issue(mode).comments[-2].body)
    assert "No stretch of autonomous mode is under way (the mode is `event-driven`)" in report
    assert world.slack.posts[-1][1] is None and not world.model.steps


def test_what_calls_a_meeting_is_read_from_the_state_of_the_work() -> None:
    world, mode, stretch = began(calls("decide", summary="Nothing to start."))
    organization, now = "example-org", world.ledger.now

    def due(waiting: int = 0, report_every_s: int | None = None) -> str | None:
        # The quiescence reasons need a cycle behind them: a stretch that has
        # only begun is not quiet yet. What cat has already done in this one
        # is its own to keep, so the test hands it the same record cat would.
        kept = json.loads(world.cat.store.fact("stretch") or "{}")
        return cycle.meeting_reason(cycle.prepare(world.client, organization, now(),
                                                  report_every_s=report_every_s, kept=kept), waiting)

    # A person's line is warm: no meeting. More in the queue than cat can take in: one.
    assert due() is None and due(waiting=cycle.OVERWHELMED + 1) == "overwhelmed"
    # Four days on, nothing has happened on any line: all are cold.
    world.ledger.later(96 * 3600)
    grant(world.ledger, window_s=30 * 86400)
    assert due() == "all-lines-cold"
    # A line of cat's own that cat itself marked hot does not keep a stretch going.
    own = world.ledger.opens("An idea of cat's", "An idea.\n\n" + ask("submit_request", request={
        "kind": "Request", "contract_version": "0.1", "title": "An idea of cat's", "ask": "An idea.",
        "asker": {"actor_class": "cat", "account": CAT}}), author=CAT)
    world.board.input(own)
    say(world.ledger, world.board, own, ask("set_mark", mark="heat", heat=2, rationale="It fits the INTENT."), author=CAT)
    assert due() == "only-cats-own-lines-warm"
    # A person takes it up, and the stretch goes on.
    say(world.ledger, world.board, own, "/keep")
    assert due() is None
    # The length cat is set to work for is the backstop, and it is cat's own:
    # the grant says nothing about it, and with none a stretch has no length.
    assert due(report_every_s=3600) == "a-period"

    # And the model asks for one itself, with a reason from its own short list: the cycle ends, and code calls it.
    world.model.steps += [calls("ask_for_a_meeting", reason="intent-unclear", why="The INTENT does not say whether plant toxins count."),
                          calls("decide", summary="Asked for a meeting."), REPORT]
    assert world.cat.wakes("an event", "cycle:asks") and world.cat.works()
    assert world.board.mode() == "meeting" and "does not speak to" in world.slack.posts[-1][2]
    while world.cat.works():
        pass
    assert world.board.mode() == "awaiting-clearance" and json.dumps(decisions(world, mode)[2])
    assert cat_module.MEETING_CALLED and stretch


def test_a_line_waiting_on_its_person_is_not_work_cat_may_do_so_it_reports() -> None:
    """The stretch of 2026-12-11 23:35 UTC: cat woke every five minutes,
    found the four questions a person had filed warm but not its to start,
    and had no reason to call a meeting, so it span. A line whose every open
    record waits on its own person's go-ahead is not work available."""
    from catcore.cat.cycle import cats_to_act_on, meeting_reason, prepare

    world, _, _, _ = autonomous()
    world.cat.channel = CHANNEL
    # A person's request, briefed and waiting for that person's go-ahead.
    theirs = world.ledger.opens("A question of a person's", "Please look into this.")
    world.board.input(theirs)
    say(world.ledger, world.board, theirs, ask("file_brief", brief=brief(theirs)))
    assert world.client.read(theirs).state == "briefed"

    made = prepare(world.client, ORG, world.ledger.now())
    line = next(one for one in made.lines if one.root == theirs)
    assert not cats_to_act_on(line, made.views)
    # It is warm — a person spoke on it — and still not cat's to act on.
    assert not made.heats[theirs].cold
    made.cycle = 2
    # While another line has a result to read, there is work: no meeting.
    assert any(cats_to_act_on(one, made.views) for one in made.lines)
    assert meeting_reason(made) is None
    # With every other line marked to avoid, the only warm one is theirs,
    # and cat says so rather than waking to find the same thing.
    for number in sorted(made.views):
        if number != theirs:
            say(world.ledger, world.board, number, "Not ours to pursue.\n\n/avoid")
    made = prepare(world.client, ORG, world.ledger.now())
    made.cycle = 2
    warm = [one for one in made.lines if not made.heats[one.root].cold]
    assert [one.root for one in warm] == [theirs]
    assert meeting_reason(made) == "waiting-on-people"
