"""What closes a stretch: a report. Where a person called the meeting, or cat
said it could not go on without an answer, cat stops starting work, waits
for the runs that are out, writes it, and starts nothing more until a person
tells it to carry on. Any other report of cat's own holds nothing up (kltm,
2026-12-21): cat writes it and carries on.

A stretch is a period of time inside cat, and a report is an artifact cat
creates (kltm, 2026-12-13). So nothing on the ledger says a stretch began or
ended, and the report is an issue cat opens, which the blackboard labels and
otherwise leaves alone.
"""
from __future__ import annotations

import json

from catcore.blackboard.view import REPORT_LABEL, report_of
from catcore.cat import cycle
from catcore.cat import mode as mode_of
from catcore.contracts import markers

from .board import ORG, ask, brief
from .drive import grant, push_result, push_status, say
from .test_cycle import FIRST, autonomous, decisions, shown
from .test_with_cat import ANA, BEN, CAT, CHANNEL, World, calls, told

FOLLOW = calls("file_request", title="Which of those pathways are in muscle?", ask="Which are in muscle cells?",
               task="Of the pathways found, say which are reported in muscle cells.", runner_class="Researcher",
               builds_on=[FIRST])
#: What cat says in the group's channel of a report, once it is told where it is.
SAID = "The potassium-channel pathway rests on one source so far (#2). I am looking for a second before building on it."
REPORT = calls("report", found="One follow-up ran (#2): it reports the potassium-channel pathway, from one source.",
               failed="Nothing failed.", proposes="Look for a second source before building on it.",
               in_short="One follow-up ran and returned. Its finding rests on one source.")


def began(*steps: object, report_every_s: int | None = None, **granted: object) -> tuple[World, str]:
    """A person has told cat to work by itself, and its first cycle has run."""
    world, _, _ = autonomous(*steps)
    world.cat.channel = CHANNEL
    if report_every_s is not None:
        # How long cat works before reporting of its own accord is cat's own,
        # from the installation's settings, and nothing the group grants.
        world.cat.report_every_s = report_every_s
    if granted:
        grant(world.ledger, **granted)
    world.cycles()
    state = mode_of.read(world.cat.store)
    return world, state.began.isoformat() if state.began else ""


def mode(world: World) -> str:
    """Whether cat is working by itself, as cat itself holds it."""
    return mode_of.read(world.cat.store).mode


def reports(world: World) -> list[int]:
    """The issues cat has opened for its reports, by the record each carries."""
    return sorted(number for number in world.ledger.issues
                  if report_of(world.ledger.issue(number), CAT) is not None)


def report_text(world: World, number: int | None = None) -> str:
    return markers.without(world.ledger.issue(number or reports(world)[-1]).body)


def last_post(world: World) -> tuple[str, str]:
    """The newest thing cat said in Slack: its time, and its words."""
    return list(world.slack._threads)[-1], world.slack.posts[-1][2]


def test_a_stretch_ends_in_a_report_a_person_tells_cat_to_carry_on_from() -> None:
    world, stretch = began(
        calls("read_result", number=FIRST), FOLLOW, calls("go_ahead", number=2),
        calls("decide", summary="Followed up line 1.", leads=[{"line": FIRST, "chosen": True, "why": "A result to build on."}]),
        runs_per_window=1, report_every_s=3600)
    follow = 2
    assert world.client.read(follow).state == "launching" and mode(world) == "autonomous"
    assert reports(world) == []

    # The run returns, and cat has worked as long as it goes before
    # reporting. The clock is soft (kltm, 2026-12-20): code says it has run
    # out, in `what_code_noticed`, and cat is the one that ends the stretch.
    world.model.steps += [
        calls("read_result", number=follow),
        calls("ask_for_a_meeting", reason="a-period",
              why="I have worked the length I go before reporting and this line has come to rest."),
        calls("decide", summary="Read the result and wrapped the stretch up."),
        REPORT, SAID,
    ]
    push_status(world.ledger, world.board, follow)
    push_result(world.ledger, world.board, follow)
    world.ledger.later(3700)
    world.events(follow)
    # What cat was shown said the length had run; nothing ended the stretch
    # for it. Before 2026-12-20 code returned here without asking cat at all.
    asked = [one for one in world.model.stepped if "what_code_noticed" in json.dumps(one[1], default=str)]
    assert asked, "cat is shown what code noticed, in the cycle"
    assert mode(world) == "autonomous" and stretch, "cat's own report holds nothing up"
    # One message, and it is cat's own words and nothing else: no label of
    # code's above them and no footer below (kltm, 2026-12-23: "why do we
    # want to have these 13 message templates at all?"). What code is sure
    # of reaches cat as facts, once the report is open.
    assert world.slack.posts[-1][2] == SAID
    wrote = told(world)["you_wrote_a_report"]
    assert wrote["it_is_at"].endswith(f"/issues/{reports(world)[-1]}")
    assert wrote["its_first_lines"] == "One follow-up ran and returned. Its finding rests on one source."
    assert wrote["what_follows_it"].startswith("nothing is held up by it: you are carrying on")
    assert "worked as long as I go before reporting" in report_text(world)
    assert not any("A meeting is called" in text for _, _, text in world.slack.posts)

    # The report is an issue of its own, which cat opened and wrote.
    assert len(reports(world)) == 1
    at = reports(world)[-1]
    issue = world.ledger.issue(at)
    assert issue.author == CAT and issue.title.startswith("cat's report,")
    assert mode_of.read(world.cat.store).reports == [at]
    # The blackboard labels it, which is form, and answers nothing there and
    # writes nothing in it, because the words are cat's.
    body = issue.body
    world.board.sweep(world.ledger.now())
    assert REPORT_LABEL in world.ledger.issue(at).labels
    assert world.ledger.issue(at).body == body and not world.client.read(at).replies

    # Its text: cat's own sections, and what code put together from the records.
    report = report_text(world)
    assert report.startswith("# cat's report") and "as long as I go before reporting" in report
    assert "Why each cycle chose a line of work is in the account of that work." in report
    assert "cat started 1 of the 1 runs" in report
    assert "## What was done, and what was found\n\nOne follow-up ran (#2)" in report
    # cat's own short line leads the report, and the reckoning of every
    # line is the dashboard's, not the report's: the first report on C-BRAIN
    # listed forty-one lines and buried the two that mattered.
    assert report.splitlines()[2].startswith("> One follow-up ran")
    assert "## What changed" in report and "### The warmest lines of work now" in report
    assert "is on the dashboard: [DASHBOARD.md](https://github.com/example-org/ledger/blob/main/DASHBOARD.md)" in report
    assert "### Lines of work people started or marked" not in report
    assert "a-person-spoke (+3)" not in report and f"[#{FIRST}]" in report
    assert f"- [#{follow}](https://github.com/example-org/ledger/issues/{follow}) Which of those pathways are in muscle?: done" in report
    # What a person must answer is near the top now, not the last heading
    # (kltm, 2026-12-21): the proposal, then what waits on somebody, then
    # how to carry on. What was done and the counts follow them.
    assert "## For a person to answer" in report and "This report holds nothing up" in report
    heads = [one for one in report.splitlines() if one.startswith("## ")]
    assert heads[:3] == ["## What cat proposes", "## For a person to answer",
                         "## What was done, and what was found"]
    assert heads[-1] == "## About this report"
    # No decision record was written for the report's turn, and the model was asked for nothing else.
    # Two cycles have decision records now, not one: the cycle that ended the stretch is a cycle cat
    # ran and decided in, where before 2026-12-20 code ended it without asking cat anything.
    assert sorted(decisions(world)) == [1, 2] and not world.model.steps

    # The report held nothing up: another stretch began where this one
    # closed, and the report stands unanswered until a person speaks. Until
    # 2026-12-21 cat started nothing here until somebody did.
    after = mode_of.read(world.cat.store)
    assert (after.mode, after.cycles, after.reports, after.resting) == ("autonomous", {}, [at], False)
    assert "cat wrote this report because" in report and "The meeting was called" not in report

    # A person answers it in the report's thread, in their own words, with
    # what is next. Their word reaches the next cycle though nothing was held.
    said_at, _ = last_post(world)
    world.model.steps += [
        calls("clear_meeting", direction="Look at the second source first."), "Cleared. I will look at the second source first.",
        calls("decide", summary="Nothing to start yet under the new direction."),
    ]
    assert world.ledger.issue(at).open, "a report stands open until it has been read"
    world.says(BEN, "Good. Cleared: look at the second source first.", said_at)
    held = mode_of.read(world.cat.store)
    assert (held.mode, held.by) == ("autonomous", "Ben Okafor")
    # The report has been read and answered, so cat closes the issue it opened
    # for it. Nothing closed them before, and every report ever written stood
    # open on C-BRAIN's ledger as though it were work outstanding.
    assert not world.ledger.issue(at).open and REPORT_LABEL in world.ledger.issue(at).labels
    assert report_text(world, at).startswith("# cat's report"), "closing keeps the words"
    assert "second source first" in held.direction
    world.cycles()
    given = shown(world)
    assert "second source first" in given["said_at_the_last_clearance"] and given["stretch"]["cycle"] == 1
    # The count does not begin again with the stretch: it is over the window
    # the grant names, which nobody resets.
    assert given["what_you_are_granted"]["started_so_far"] == 1
    # Cycle 2 is the one the stretch before ended in, where cat called the
    # meeting itself; the new stretch is at its first and has decided nothing.
    assert sorted(decisions(world)) == [1, 2]


def test_a_report_a_person_asks_for_waits_for_the_runs_that_are_out() -> None:
    world, stretch = began(
        calls("read_result", number=FIRST), FOLLOW, calls("go_ahead", number=2), calls("decide", summary="Followed up line 1."))
    follow = 2
    posts = len(world.slack.posts)
    # A person asks cat in a thread for its report.
    world.model.steps += [calls("call_meeting"), "I will finish what is out and report."]
    world.says(ANA, f"<@{world.slack.own_id()}> stop starting things and give us a report.")
    assert mode(world) == "meeting" and not world.model.steps
    world.cycles()
    # A run of cat's own is out: nothing is written yet, and the model is not asked.
    assert mode(world) == "meeting" and reports(world) == []
    world.model.steps += [REPORT]
    push_status(world.ledger, world.board, follow)
    push_result(world.ledger, world.board, follow)
    world.events(follow)
    assert mode(world) == "awaiting-clearance" and len(world.slack.posts) > posts
    report = report_text(world)
    assert "The meeting was called because" not in report and "# The meeting's report" in report
    # A person asked for it, so no reason of cat's own is on the report.
    assert mode_of.read(world.cat.store).reason == "" and stretch


def test_a_person_asks_cat_for_a_status_and_nothing_is_filed() -> None:
    world, stretch = began(calls("decide", summary="Nothing to start."))
    answer = "One result is back: the potassium-channel pathway, so far from one source."
    world.model.steps += [calls("read_the_work"), answer]
    before = len(world.model.stepped)
    asked = world.says(ANA, f"<@{world.slack.own_id()}> where do things stand?")
    assert mode(world) == "autonomous" and stretch
    # Nothing of it reaches the ledger, and the person who asked is answered
    # in their own thread (kltm, 2026-12-12) - by the turn they asked. A turn
    # of its own used to write the answer as four fields of a form, without
    # the person's words in front of it, and code put the fields in a fixed
    # order under its own labels (kltm, 2026-12-23).
    assert reports(world) == [] and not world.model.steps
    assert len(world.model.stepped) == before + 2, "one turn: it read the work and answered"
    channel, thread, text = world.slack.posts[-1]
    assert (channel, thread) == (CHANNEL, asked.ts) and text == answer, "cat's words, and nothing of code's"
    assert "where do things stand?" in json.dumps([one.text for one in world.model.stepped[-1][1]])
    # What it read is the state of the work, as data.
    read = [one for one in world.cat.store.thread(asked.key).history if one.kind == "result"][-1]
    work = json.loads(read.text)
    assert work["mode"] == "autonomous" and work["lines"] != "none yet" and "from_the_records" in work
    assert work["every_line_is_listed_at"].endswith("DASHBOARD.md")
    assert "what_code_noticed" not in work and "since_your_last_cycle" not in work
    assert None not in work.values(), "what is not so is left out, not given as nothing"


def test_what_code_notices_is_read_from_the_state_of_the_work() -> None:
    world, stretch = began(calls("decide", summary="Nothing to start."))
    organization, now = "example-org", world.ledger.now

    def due(waiting: int = 0, report_every_s: int | None = None) -> str | None:
        # The quiescence reasons need a cycle behind them: a stretch that has
        # only begun is not quiet yet. What cat has already done in this one
        # is its own to keep, so the state cat holds is what is prepared from.
        made = cycle.prepare(world.client, organization, now(), mode_of.read(world.cat.store),
                             report_every_s=report_every_s)
        seen = [one["noticed"] for one in cycle.noticed(made, waiting)]
        return seen[0] if seen else None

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
    world.model.steps += [calls("ask_for_a_meeting", reason="intent-unclear", why="The INTENT does not say whether plant toxins count.", wait=True),
                          calls("decide", summary="Asked for a meeting."), REPORT, SAID]
    assert world.cat.wakes("an event", "cycle:asks") and world.cat.works()
    # It is called and reported in the same pass: calling one writes nothing
    # on the ledger, so nothing would bring cat back to write the report.
    # The channel gets cat's own words; its reason is in the report.
    assert world.slack.posts[-1][2] == SAID
    assert told(world)["you_wrote_a_report"]["what_follows_it"].startswith("you are holding")
    assert "does not speak to" in report_text(world)
    assert mode(world) == "awaiting-clearance" and json.dumps(decisions(world)[2])
    assert len(reports(world)) == 1
    assert stretch


def test_a_line_waiting_on_its_person_is_not_work_cat_may_do_so_it_reports() -> None:
    """The stretch of 2026-12-11 23:35 UTC: cat woke every five minutes,
    found the four questions a person had filed warm but not its to start,
    and had no reason to call a meeting, so it span. A line whose every open
    record waits on its own person's go-ahead is not work available."""
    from catcore.cat.cycle import cats_to_act_on, noticed, prepare

    world, _, _ = autonomous()
    world.cat.channel = CHANNEL
    # A person's request, briefed and waiting for that person's go-ahead.
    theirs = world.ledger.opens("A question of a person's", "Please look into this.")
    world.board.input(theirs)
    say(world.ledger, world.board, theirs, ask("file_brief", brief=brief(theirs)))
    assert world.client.read(theirs).state == "briefed"

    made = prepare(world.client, ORG, world.ledger.now(), mode_of.read(world.cat.store))
    line = next(one for one in made.lines if one.root == theirs)
    assert not cats_to_act_on(line, made.views)
    # It is warm — a person spoke on it — and still not cat's to act on.
    assert not made.heats[theirs].cold
    made.cycle = 2
    # While another line has a result to read, there is work: no meeting.
    assert any(cats_to_act_on(one, made.views) for one in made.lines)
    assert [one["noticed"] for one in noticed(made)] == []
    # With every other line marked to avoid, the only warm one is theirs,
    # and cat says so rather than waking to find the same thing.
    for number in sorted(made.views):
        if number != theirs:
            say(world.ledger, world.board, number, "Not ours to pursue.\n\n/avoid")
    made = prepare(world.client, ORG, world.ledger.now(), mode_of.read(world.cat.store))
    made.cycle = 2
    warm = [one for one in made.lines if not made.heats[one.root].cold]
    assert [one.root for one in warm] == [theirs]
    assert [one["noticed"] for one in noticed(made)] == ["waiting-on-people"]


def test_cycles_that_do_nothing_are_a_stretch_with_nothing_to_take_up() -> None:
    """2026-12-14, 22:38 to 00:07 UTC: two Antagonist runs failed the same
    check, cat judged a third would be wrong, and then woke every twenty
    minutes to decide again that it had no move. Every reason a meeting had
    was about heat or the clock, and the line was warm, a person's, and held
    records cat could in principle act on — so nothing reported it and the
    stretch ran on until its length expired. A cycle that starts and writes
    nothing is now counted, and enough of them in a row is itself a reason."""
    from catcore.cat.cycle import IDLE_CYCLES, must_report, prepare

    world, _, _ = autonomous()
    made = prepare(world.client, ORG, world.ledger.now(), mode_of.read(world.cat.store))
    made.cycle = 2
    assert must_report(made) is None, "with work to take up, nothing reports"

    # A cycle that wrote something leaves the count at nothing.
    state = mode_of.cycle_ran(mode_of.read(world.cat.store), 1, "I filed a request.", wrote=True)
    assert state.idle == 0
    for number in range(2, 2 + IDLE_CYCLES):
        state = mode_of.cycle_ran(state, number, "I started nothing and recorded nothing new.", wrote=False)
    assert state.idle == IDLE_CYCLES
    mode_of.keep(world.cat.store, state)

    made = prepare(world.client, ORG, world.ledger.now(), mode_of.read(world.cat.store))
    assert made.idle == IDLE_CYCLES, "the count reaches the cycle from cat's own store"
    assert must_report(made) == "nothing-to-take-up"

    # One idle cycle is a lull, not a stretch that has finished.
    one = mode_of.cycle_ran(mode_of.read(world.cat.store), 9, "Nothing new.", wrote=False)
    assert one.idle == IDLE_CYCLES + 1
    fresh = mode_of.cycle_ran(mode_of.read(world.cat.store), 9, "I filed a request.", wrote=True)
    mode_of.keep(world.cat.store, fresh)
    made = prepare(world.client, ORG, world.ledger.now(), mode_of.read(world.cat.store))
    made.cycle = 2
    assert made.idle == 0 and must_report(made) is None


def test_a_report_counts_the_cycle_that_writes_it() -> None:
    """A report said "0 cycles" where one had run and "2" where three had,
    three times over, because what a cycle decided is kept after its work and
    the cycle writing the report was not yet among those kept. Nothing
    asserted the number, which is why it survived."""
    from catcore.cat.cycle import Prepared, prepare, report_text, report_title

    world, _, _ = autonomous()
    now = world.ledger.now()
    made = prepare(world.client, ORG, now, mode_of.read(world.cat.store))

    # The first cycle of a stretch calls the meeting itself: nothing is kept
    # yet, and the cycle that reports is one a person is owed.
    assert made.cycle == 1 and made.decisions == {}
    assert made.cycles_so_far == 1
    said = {"found": "x", "failed": "x", "proposes": "x", "in_short": "x"}
    assert "after 1 cycle." in report_text(made, now, "https://example/issues", "meeting", said)
    assert report_title(made, now, "meeting").endswith(", 1 cycle")

    # Three ran, two of them kept: the third is the one writing this.
    made.cycle, made.decisions = 3, {1: "a", 2: "b"}
    assert made.cycles_so_far == 3
    assert "after 3 cycles." in report_text(made, now, "https://example/issues", "meeting", said)
    assert report_title(made, now, "meeting").endswith(", 3 cycles")

    # Outside a stretch there are no cycles to count, and none is claimed.
    assert Prepared().cycles_so_far == 0
    assert report_title(Prepared(), now, "meeting") == f"cat's report, {now.strftime('%Y-%m-%d %H:%M')} UTC"


def test_the_reason_a_stretch_gives_has_words_for_a_person_everywhere_it_is_said() -> None:
    from catcore.cat.cycle import REASONS
    from catcore.contracts import model as contracts_model
    from catcore.rules.replies import _REASONS

    for one in contracts_model.MeetingReason:
        assert one.value in _REASONS, one.value
        assert one.value in REASONS or one.value in ("resources-nearly-spent",), one.value


def test_a_cold_ledger_is_shown_to_cat_and_does_not_end_the_stretch_by_itself() -> None:
    """C-BRAIN, 2026-12-20/21. An unrelated fault held cat for four days;
    every line then aged past the heat window, so the first cycle after the
    hold was cleared found nothing warm. Code ended the stretch and reported
    "no line of work is warm" — over the plan cat had written in the report
    it had just filed, to retry a run that had failed. Eight minutes of work
    for four days of waiting, and cat was never asked (kltm: "We want cat to
    behave intelligently").

    Heat is an aid to cat's judgement and not a rule (kltm, 2026-12-20), so
    what code sees is shown to cat, which decides what it means."""
    world, stretch = began(calls("decide", summary="Read the state."), report_every_s=3600)
    # Four days on, nothing has touched any line: every one of them is cold.
    world.ledger.later(96 * 3600)
    grant(world.ledger, window_s=30 * 86400)
    made = cycle.prepare(world.client, ORG, world.ledger.now(), mode_of.read(world.cat.store))
    made.cycle = 2
    seen = [one["noticed"] for one in cycle.noticed(made)]
    assert "all-lines-cold" in seen, "code still sees it"
    assert cycle.must_report(made) is None, "and it is not code's to end the stretch for"

    # The cycle runs: cat is asked, is shown what code noticed, and carries
    # on. The stretch is still cat's.
    world.model.steps += [calls("decide", summary="Cold only because I was held; the failed run still needs doing.")]
    world.cycles()
    given = shown(world)
    assert given["what_code_noticed"]["these_are_observations_not_instructions"] is True
    assert "all-lines-cold" in [one["noticed"] for one in given["what_code_noticed"]["seen"]]
    assert mode(world) == "autonomous" and stretch
    assert reports(world) == [], "nothing reported: cat did not ask for a meeting"

    # When cat does agree, it ends the stretch itself and the reason is its own.
    # (Its two cycles so far wrote nothing, which by itself would now be said
    # in a line and rested on; the count is put back so that cat is asked.)
    idle = mode_of.read(world.cat.store)
    idle.idle = 0
    mode_of.keep(world.cat.store, idle)
    world.ledger.later(3700)   # past the quiet gap, so the next cycle wakes
    world.model.steps += [
        calls("ask_for_a_meeting", reason="all-lines-cold", why="I have read every line and none has work left in it."),
        calls("decide", summary="Nothing left to take up."),
        REPORT,
    ]
    world.cycles()
    # It reports, which holds nothing up; with nothing to take up, it rests.
    rested = mode_of.read(world.cat.store)
    assert (rested.mode, rested.resting) == ("autonomous", True) and len(reports(world)) == 1


def test_having_nothing_to_take_up_is_said_once_in_a_line_and_is_not_a_report() -> None:
    """Across its first ten reports cat worked about ten hours and was held
    about a hundred and seventy-five. Two of four in one day said only that
    cat had found nothing to take up, cycle after cycle, and each held it
    until a person cleared it (kltm, 2026-12-21: "cat is calling for
    unnecessary reports and keeps needing to be cleared ... this is not a
    tractable workflow"). That is now a line in the group's channel and a
    rest: nothing is written on the ledger, nothing is to be answered, and
    cat starts again when something happens."""
    from catcore.cat.cycle import IDLE_CYCLES

    world, _ = began(calls("decide", summary="Nothing to start: every line waits on its person."))
    state = mode_of.read(world.cat.store)
    state.idle = IDLE_CYCLES
    mode_of.keep(world.cat.store, state)
    posts, asked = len(world.slack.posts), len(world.model.stepped)
    resting = "Nothing for me to take up just now. A result or a word from any of you starts me again."
    world.model.steps += [resting]

    world.ledger.later(3700)
    world.cycles()
    rested = mode_of.read(world.cat.store)
    assert (rested.mode, rested.resting, sorted(rested.cycles)) == ("autonomous", True, [1])
    # No report. cat is told that it rests, as facts, and what it says of it is its own.
    assert reports(world) == [] and len(world.model.stepped) == asked + 1
    facts = told(world)["you_are_resting_now"]
    assert facts["nothing_is_held_up"] is True and facts["no_report_is_written_for_this"] is True
    assert len(world.slack.posts) == posts + 1 and world.slack.posts[-1][2] == resting

    # The clock alone does not ask it again: the model is not called.
    world.ledger.later(7200)
    world.model.steps += [calls("decide", summary="Still nothing; saying so again would tell nobody anything.")]
    world.cat.wakes("the clock")
    while world.cat.works():
        pass
    assert len(world.model.steps) == 1 and len(world.slack.posts) == posts + 1

    # Something happening does ask it, and cat is told it was resting. Doing
    # nothing again is not said again.
    for turn in range(IDLE_CYCLES + 1):
        world.ledger.later(60)
        world.cat.wakes("an event", f"cycle:news-{turn}")
        while world.cat.works():
            pass
        world.model.steps += [calls("decide", summary="Nothing in it for me.")]
    assert "you_are_resting" in shown(world)
    assert reports(world) == [] and len(world.slack.posts) == posts + 1 and mode(world) == "autonomous"


def _about_to_rest(*steps: object) -> tuple[World, int]:
    from catcore.cat.cycle import IDLE_CYCLES

    world, _ = began(calls("decide", summary="Nothing to start: every line waits on its person."))
    state = mode_of.read(world.cat.store)
    state.idle = IDLE_CYCLES
    mode_of.keep(world.cat.store, state)
    world.model.steps += list(steps)
    posts = len(world.slack.posts)
    world.ledger.later(3700)
    world.cycles()
    assert mode_of.read(world.cat.store).resting
    return world, posts


def test_nothing_makes_cat_speak_of_something_that_happened() -> None:
    """cat is told what happened and judges whether the group needs to hear
    of it. There is no check after it that it said so, and no line of
    code's in its place (kltm, 2026-12-23: a hook is "a
    mechanism-of-last-resort when we need to force behavior")."""
    world, posts = _about_to_rest(calls("stay_silent", reason="nobody needs to hear that I am idle"))
    assert len(world.slack.posts) == posts and not world.model.steps
    line = next(one for one in reversed(world.log.lines) if one.get("body") == "said")
    assert (line["attributes"]["about"], line["attributes"]["said"]) == ("you_are_resting_now", "nothing")


def test_a_turn_that_fails_while_telling_the_group_posts_no_line_of_codes() -> None:
    """A turn the model fails in ends with a line of code's, written for a
    person waiting in a thread: "send the message again". Nobody sent one
    here, so nothing is posted, and the log says what was not said."""
    world, posts = _about_to_rest()   # the model has nothing to answer with
    assert len(world.slack.posts) == posts
    line = next(one for one in reversed(world.log.lines) if one.get("body") == "said")
    assert line["attributes"]["said"] == "nothing" and str(line["attributes"]["stopped"]).startswith("model:")


def test_a_report_asked_for_in_a_thread_is_told_there_by_the_turn_that_was_asked() -> None:
    """Asked in a thread for a report, cat answered at length there, and
    the report was then told again in the group's channel by a pass that
    had seen none of that conversation: cat's state kept who had asked and
    not where (kltm, 2026-12-23: "The response to something that's asked
    for should always be in the same thread as the query--just like a human
    would expect")."""
    world, _ = began(calls("decide", summary="Nothing to start."))
    first = "I will stop starting work, and the report comes here."
    world.model.steps += [calls("call_meeting"), first]
    asked = world.says(ANA, f"<@{world.slack.own_id()}> stop starting things and give us a report.")
    state = mode_of.read(world.cat.store)
    assert (state.mode, state.asked_in) == ("meeting", asked.key)
    # The turn that was asked is told the report is another pass's work and that its telling comes back here.
    given = [json.loads(one.text) for one in world.cat.store.thread(asked.key).history if one.kind == "result"][-1]
    assert "in this thread" in given["the_report"]["you_are_told_of_it"]

    posts = len(world.slack.posts)
    here = "The report is written: the pathway rests on one source so far. I am holding until one of you says to go on."
    world.model.steps += [REPORT, here]
    world.ledger.later(60)
    world.cycles()
    assert mode(world) == "awaiting-clearance" and len(reports(world)) == 1 and not world.model.steps
    assert world.slack.posts[posts:] == [(CHANNEL, asked.ts, here)], "told once, where it was asked, and not in the channel"
    # It was that thread's own turn: the person's words and cat's own earlier answer were in front of it, with the facts.
    seen = json.dumps([one.text for one in world.model.stepped[-1][1]])
    assert "give us a report" in seen and first in seen
    assert "the_report_asked_for_in_this_thread_is_written" in seen and f"/issues/{reports(world)[-1]}" in seen
    assert "you are holding" in seen and "it had not seen this conversation" in seen

    # The answer to it is given in the same thread, and nothing is kept of where once the stretch moves on.
    world.model.steps += [calls("clear_meeting", direction="Go on."), "Going on.",
                          calls("decide", summary="Began again.")]
    world.says(ANA, "go on", thread=asked.ts)
    assert mode(world) == "autonomous" and mode_of.read(world.cat.store).asked_in == ""


def test_what_cat_posts_in_the_channel_is_one_paragraph_on_top_and_the_rest_beneath() -> None:
    """kltm, 2026-12-23: "it's okay for cat to just say that it's at rest
    at the top level. Then, if there is anything interesting to say, it can
    be nested underneath." The layout is the channel's; whether there is
    anything to put beneath is cat's."""
    world, posts = _about_to_rest("I am at rest: nothing for me to take up.\n\n"
                                  "The torpor line waits on a choice of assay.\n\nSay the word and I start on it.")
    top, beneath = world.slack.posts[posts:]
    assert top == (CHANNEL, None, "I am at rest: nothing for me to take up.")
    assert beneath[0] == CHANNEL and beneath[1], "a reply to the line above it"
    assert beneath[2] == "The torpor line waits on a choice of assay.\n\nSay the word and I start on it."
    assert "beneath it, as a reply" in world.model.stepped[-1][0], "and cat is told that this is how it is posted"
    # One paragraph is one post.
    other, before = _about_to_rest("I am at rest.")
    assert other.slack.posts[before:] == [(CHANNEL, None, "I am at rest.")]


def test_a_hold_an_earlier_release_made_is_released_by_this_one() -> None:
    """`v1.0.0-rc13` changed what holds cat and left standing a hold the old
    rule had made five hours before. The person who then spoke to cat was
    told it was still waiting to be cleared."""
    world, _ = began(calls("decide", summary="Read the state."))
    before = mode_of.read(world.cat.store)
    # As a release before that one left it: cat's own report written, and holding.
    mode_of.keep(world.cat.store, mode_of.State(mode="awaiting-clearance", since=before.since, began=before.began,
                                                reason="intent-unclear", reports=[151], cycles=before.cycles))
    posts = len(world.slack.posts)
    world.ledger.later(1000)
    world.model.steps += [calls("decide", summary="Carrying on with what the report said is next.")]
    world.cat.ticks()
    while world.cat.works():
        pass
    now = mode_of.read(world.cat.store)
    assert (now.mode, now.reports, sorted(now.cycles)) == ("autonomous", [151], [1])
    assert not world.model.steps, "and a cycle ran at once, not at the clock's next quiet look"
    assert given_unanswered(world) == 1
    # Code says nothing of it in the channel: the cycle it wakes is cat's.
    assert len(world.slack.posts) == posts
    # Once: the next tick finds nothing to release.
    world.ledger.later(1000)
    asked = len(world.model.stepped)
    world.cat.ticks()
    assert mode_of.read(world.cat.store).mode == "autonomous" and len(world.model.stepped) == asked


def given_unanswered(world: World) -> int:
    return shown(world)["your_reports_nobody_has_answered"]["how_many"]


def test_cat_holds_after_its_own_report_only_where_it_said_it_must_wait() -> None:
    world, _ = began(calls("decide", summary="Nothing to start."))
    world.ledger.later(3700)
    world.model.steps += [
        calls("ask_for_a_meeting", reason="intent-unclear", why="Whether plant toxins count is yours to say.", wait=True),
        calls("decide", summary="Asked, and waiting for the answer."), REPORT,
        "Whether plant toxins count is yours to say. I am holding until one of you tells me."]
    world.cycles()
    assert mode(world) == "awaiting-clearance"
    assert world.slack.posts[-1][2] == "Whether plant toxins count is yours to say. I am holding until one of you tells me."
    assert told(world)["you_wrote_a_report"]["what_follows_it"].startswith(
        "you are holding: you start nothing by yourself until any person tells you to carry on")
    assert report_text(world).startswith("# The meeting's report")
    assert "cat starts nothing by itself until a person tells it to carry on" in report_text(world)


def test_the_group_bounds_how_many_of_cats_reports_may_stand_unanswered() -> None:
    """What bounds work nobody is reading, now that a report holds nothing
    up, is the group's own declaration in RESOURCES. With one allowed, the
    first report cat writes of its own accord holds it."""
    world, _ = began(calls("decide", summary="Nothing to start."), reports_unanswered=1)
    world.ledger.later(3700)
    world.model.steps += [
        calls("ask_for_a_meeting", reason="a-period", why="I have worked the length I go before reporting."),
        calls("decide", summary="Reported."), REPORT, SAID]
    world.cycles()
    # cat was shown the bound before it reported.
    assert mode(world) == "awaiting-clearance" and len(reports(world)) == 1
    # What the channel hears is cat's own; that it now holds, and why, is a fact it was given.
    assert world.slack.posts[-1][2] == SAID
    assert "as many of your reports stand unanswered as RESOURCES allows" in (
        told(world)["you_wrote_a_report"]["what_follows_it"])
    report = report_text(world)
    assert report.startswith("# cat's report") and "RESOURCES allows (1)" in report
    assert "cat starts nothing by itself until a person tells it to carry on" in report

    # Two allowed: the first carries on, is shown to cat with the bound, and the second holds.
    world, _ = began(calls("decide", summary="Nothing to start."), reports_unanswered=2)
    world.ledger.later(3700)
    world.model.steps += [
        calls("ask_for_a_meeting", reason="a-period", why="The length has run."),
        calls("decide", summary="Reported."), REPORT]
    world.cycles()
    assert mode(world) == "autonomous" and len(reports(world)) == 1
    world.ledger.later(3700)
    world.model.steps += [
        calls("ask_for_a_meeting", reason="a-failure-repeated", why="The same failure, again."),
        calls("decide", summary="Reported again."), REPORT]
    world.cycles()
    given = shown(world)["your_reports_nobody_has_answered"]
    assert (given["how_many"], given["the_group_allows"]) == (1, 2)
    assert mode(world) == "awaiting-clearance" and len(reports(world)) == 2
