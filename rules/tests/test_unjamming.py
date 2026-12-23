"""What left cat idle for eleven hours on 2026-12-22, and what an operator
can do about a cat that is stuck.

cat answered a person's request well and then stopped: a lookup it had
started itself came back, the answer fell out of what the cycle was shown as
the cycle read, and cat recorded the lookup as still outstanding and rested,
waiting for something that had already happened. Beside it, a cycle and a
conversation had written a Brief each for the same request, a report opened
with a sentence that was not true, and the only things that could move cat
again were a person's comment and a person's message (kltm: "operations
should always be able to unjam or fix state").
"""
from __future__ import annotations

import json

import pytest
from catcore.cat import cat as cat_module
from catcore.cat import cli as cat_cli
from catcore.cat import mode as mode_of
from catcore.cat import turn
from catcore.cat.store import Entry, Store
from catcore.model import Scripted
from catcore.rules import reading
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from .test_cycle import shown
from .test_meeting import REPORT, began, mode, report_text, reports
from .test_plain import make as make_board
from .test_plain import request_with_directive
from .test_with_cat import calling, calls, told


def works(world) -> None:
    while world.cat.works():
        pass


# ----------------------------------------------------------------------
# What a turn answers stays in front of it
# ----------------------------------------------------------------------

def test_what_came_in_since_the_model_last_spoke_is_one_turn_and_stays_as_the_turn_grows() -> None:
    """The sizes are the ones measured in production: a lookup's answer of
    2,487 characters, the state of the work at 15,307, and three reads of
    5,167, 14,689, and 3,510 against a budget of 40,000. The lookup's
    answer was a turn by itself, so it was the next thing left out."""
    def call(name: str) -> Entry:
        return Entry(kind="call", calls=[{"id": name, "name": "read_request", "arguments": {"number": 1}}])

    history = [
        Entry(kind="event", id="cycle:3", text="e" * 15_000, at="2026-12-22T09:10:35+00:00"),
        call("c0"), Entry(kind="result", call_id="c0", name="read_request", text="r" * 9_000),
        Entry(kind="cat", text="Started a lookup; it is outstanding."),
        Entry(kind="kitten", id="kitten:t:success", text="LOOKUP " + "k" * 2_480, at="2026-12-22T09:11:24+00:00"),
        Entry(kind="event", id="cycle:4", text="e" * 15_307, at="2026-12-22T09:11:26+00:00"),
    ]
    reads = [("c1", 5_167), ("c2", 14_689), ("c3", 3_510)]
    for name, size in reads:
        history += [call(name), Entry(kind="result", call_id=name, name="read_request", text="r" * size)]
        made = turn.shown(history, lambda user: "someone", "America/Los_Angeles", 40_000)
        assert any("LOOKUP" in one.text for one in made), f"the lookup's answer is shown after {name}"
    assert not any("Started a lookup" in one.text for one in made), "the cycle before it is what was left out"

    # The same at each step of the turn, where the framework holds the messages.
    said = [HumanMessage("old " + "e" * 15_000), AIMessage("Started a lookup."),
            HumanMessage("LOOKUP " + "k" * 2_480), HumanMessage("state " + "e" * 15_300)]
    for name, size in reads:
        said += [AIMessage("", tool_calls=[{"id": name, "name": "read_request", "args": {}}]),
                 ToolMessage("r" * size, tool_call_id=name)]
        kept = turn._windowed(said, 40_000)
        assert any(str(one.content).startswith("LOOKUP") for one in kept), f"shown at the step after {name}"
    assert not any(str(one.content).startswith("old") for one in kept)


def test_what_a_turn_answers_is_cut_from_its_oldest_end_only_when_it_is_too_much_by_itself() -> None:
    """A thread cat is called into late may hold more above the call than
    the budget: the oldest of it goes, and the call itself never does. The
    turn's own reading is never the reason."""
    above = [Entry(kind="person", id=f"m{i}", who="U1", text=f"message {i} " + "w" * 3_000,
                   at="2026-12-22T09:00:00+00:00") for i in range(10)]
    asked = Entry(kind="person", id="call", who="U1", text="can you look at the above?", at="2026-12-22T09:05:00+00:00")
    made = turn.shown([*above, asked], lambda user: "someone", "America/Los_Angeles", 10_000)
    texts = [one.text for one in made]
    assert texts[-1].endswith("can you look at the above?")
    assert any("message 9 " in text for text in texts) and not any("message 0 " in text for text in texts)
    assert sum(len(text) for text in texts) <= 10_000


def test_a_cycle_woken_by_a_lookup_is_told_so_and_still_has_its_answer_after_it_has_read(monkeypatch) -> None:
    world, _ = began(calls("decide", summary="Started a lookup on the sources; it is outstanding."))
    monkeypatch.setattr(cat_module, "CYCLE_LIMITS", turn.Limits(steps=60, seconds=600, question_steps=10_000,
                                                                context=2_500))
    world.cat.store.note("kitten:task-1", cat_module.CYCLE)
    world.ledger.later(60)
    world.cat._kitten_back("task-1", "success", "THE-LOOKUPS-ANSWER: two of the four sources hold.", waits=False)
    world.model.steps += [calls("read_request", number=1), calls("read_result", number=1),
                          calls("decide", summary="The lookup is back: two of four sources hold.")]
    works(world)
    assert shown(world)["this_cycle_woke_on"]["what"] == "a kitten"
    assert "not outstanding" in shown(world)["this_cycle_woke_on"]["note"]
    # At its last step, with its reading behind it, the cycle still has the answer.
    _, said, _ = world.model.stepped[-1]
    assert sum(len(one.text) for one in said) > 2_500, "the turn outgrew its budget"
    assert any("THE-LOOKUPS-ANSWER" in one.text for one in said)


# ----------------------------------------------------------------------
# One mind in two places
# ----------------------------------------------------------------------

def test_a_cycle_leaves_alone_a_request_a_conversation_of_cats_has_in_hand() -> None:
    """A person asked for work in a thread; the turn filed the request, the
    filing woke a cycle, and the cycle wrote a Brief of its own for it while
    the turn was writing one from the conversation. The run was launched on
    the cycle's (2026-12-22, request 156)."""
    world, _ = began(calls("decide", summary="Nothing to start."))
    asked = world.ledger.opens("A question from a conversation", "Please look into this.")
    world.board.input(asked)
    conversation = "slack:C0000000009:1.000001"
    world.cat._turning[conversation] = world.ledger.now()
    world.cat._asked({"request": asked, "operation": "submit_request", "input_id": "an-input"}, by=conversation)

    prepare = calling("prepare_request", {"number": asked, "task": "Find what is reported, with its passages.",
                                          "runner_class": "Researcher"})
    world.ledger.later(60)
    world.model.steps += [prepare, calls("decide", summary=f"Left #{asked} to the conversation that has it.")]
    world.cycles()
    assert shown(world)["in_hand_in_a_conversation"]["requests"] == [asked]
    history = world.cat.store.thread(cat_module.CYCLE).history
    refused = json.loads(next(one.text for one in reversed(history)
                              if one.kind == "result" and one.name == "prepare_request"))
    assert refused["refused"] == "in-hand-in-a-conversation"
    assert world.client.read(asked).state == "filed", "the cycle wrote no Brief"

    # A cycle that read the ledger before the conversation last wrote leaves it too.
    del world.cat._turning[conversation]
    before = world.ledger.now()
    world.ledger.later(30)
    world.cat._asked({"request": asked, "operation": "approve_launch", "input_id": "another"}, by=conversation)
    assert "after this cycle read the ledger" in (world.cat._in_hand(asked, before) or "")
    # What a thread wrote before its turn under way began is not in that turn's hands.
    world.ledger.later(30)
    world.cat._turning[conversation] = world.ledger.now()
    assert world.cat._in_hand(asked, world.ledger.now()) is None
    del world.cat._turning[conversation]

    # The conversation is over and a later cycle has read what it left: the request is the cycle's again.
    state = mode_of.read(world.cat.store)
    state.idle = 0   # two cycles that wrote nothing are a rest, which is not what this is about
    mode_of.keep(world.cat.store, state)
    world.ledger.later(60)
    world.model.steps += [prepare, calls("decide", summary=f"Prepared #{asked} for its person.")]
    world.cycles()
    assert "in_hand_in_a_conversation" not in shown(world)
    assert world.client.read(asked).state == "briefed"


# ----------------------------------------------------------------------
# A report's first line is true
# ----------------------------------------------------------------------

def test_a_report_for_something_code_did_not_see_gives_cats_own_reason_and_not_codes_sentence() -> None:
    """cat reported an incident under `waiting-on-people`, and the report
    opened: "Every warm line a person started waits on that person's own
    go-ahead." None did. Code's sentence for a reason is true where code
    saw the thing; where cat names the reason for something else, the
    words a person reads are cat's."""
    world, _ = began(calls("decide", summary="Nothing to start."))
    world.ledger.later(3700)
    why = "A note of mine on #1 was set aside as possibly hazardous, and a person has to answer the incident"
    world.model.steps += [calls("ask_for_a_meeting", reason="waiting-on-people", why=f"{why}."),
                          calls("decide", summary="Reported the incident."), REPORT,
                          "An incident on #1 needs one of you to answer it; the rest of the work goes on."]
    world.cycles()
    noticed = [one["noticed"] for one in (shown(world).get("what_code_noticed") or {}).get("seen", [])]
    assert "waiting-on-people" not in noticed, "code saw no such thing in this cycle"
    said = world.slack.posts[-1][2]
    # The channel gets cat's own words. The reason cat is given for the report is the one it gave, not code's sentence.
    assert said == "An incident on #1 needs one of you to answer it; the rest of the work goes on."
    assert told(world)["you_wrote_a_report"]["why_it_was_written"] == why
    assert "every warm line" not in str(told(world)).lower() and "every warm line" not in report_text(world).lower()
    assert f"gave its reason as: {why}." in report_text(world)
    assert len(reports(world)) == 1 and mode_of.read(world.cat.store).why == ""


# ----------------------------------------------------------------------
# The operator's hand on cat's own state
# ----------------------------------------------------------------------

def rested(world) -> None:
    state = mode_of.read(world.cat.store)
    state.resting = True
    mode_of.keep(world.cat.store, state)


def operate(world, what: str, **more: object) -> None:
    at = world.ledger.now().isoformat()
    world.cat.store.put(f"operate:{what}:{at}", cat_module.CYCLE, False,
                        {"operate": what, "by": "Sam, the operator", "at": at, **more})
    works(world)


def test_the_operator_wakes_a_resting_cat_with_a_word_the_cycle_is_shown() -> None:
    world, _ = began(calls("decide", summary="Nothing to start."))
    rested(world)
    asked, posts = len(world.model.stepped), len(world.slack.posts)
    world.ledger.later(7200)
    world.cat.wakes("the clock")
    works(world)
    assert len(world.model.stepped) == asked, "the clock alone does not wake a resting cat"

    world.model.steps += [calls("decide", summary="Took up the lookup's answer.")]
    operate(world, "wake", said="A fault hid your lookup's answer from you. It is in this thread.")
    assert len(world.model.stepped) == asked + 1
    woke = shown(world)["this_cycle_woke_on"]
    assert (woke["what"], woke["by"]) == ("operations", "Sam, the operator")
    assert woke["said"].startswith("A fault hid your lookup's answer") and "a person's word" in woke["note"]
    assert len(world.slack.posts) == posts, "waking cat changes nothing the group needs telling of"
    line = next(one for one in reversed(world.log.lines) if one.get("body") == "operated")
    assert line["attributes"]["what"] == "wake" and line["attributes"]["done"] is True


def test_the_operator_lifts_a_hold_and_turns_the_mode_off_and_on_and_the_group_is_told() -> None:
    world, _ = began(calls("decide", summary="Nothing to start."))
    world.ledger.later(3700)
    world.model.steps += [
        calls("ask_for_a_meeting", reason="intent-unclear", why="Whether plant toxins count is yours to say.",
              wait=True),
        calls("decide", summary="Asked, and waiting for the answer."), REPORT, "I am holding for your answer."]
    world.cycles()
    assert mode(world) == "awaiting-clearance"

    asked = len(world.model.stepped)
    world.ledger.later(60)
    carried = "Sam, who runs this installation, told me to carry on and to leave plant toxins out."
    world.model.steps += [carried, calls("decide", summary="Carrying on with plant toxins left out.")]
    operate(world, "carry-on", said="Leave plant toxins out.")
    state = mode_of.read(world.cat.store)
    assert (state.mode, state.direction, state.by) == ("autonomous", "Leave plant toxins out.", "Sam, the operator")
    assert len(world.model.stepped) == asked + 2, "cat was told of it, and a cycle ran on it at once"
    assert world.slack.posts[-1][2] == carried, "what the group reads of it is cat's own words"
    act = told(world)["the_operator_of_this_installation_acted_on_your_host"]
    assert (act["who"], act["what_they_did"], act["they_said"]) == (
        "Sam, the operator", "told you to carry on", "Leave plant toxins out.")

    # cat may judge that nothing needs saying, and then nothing is said.
    posts = len(world.slack.posts)
    world.model.steps += [calls("stay_silent", reason="the operator's own business")]
    operate(world, "mode", mode="event-driven")
    assert mode(world) == "event-driven" and len(world.model.stepped) == asked + 3
    assert told(world)["the_operator_of_this_installation_acted_on_your_host"]["what_they_did"] == (
        "set your mode to `event-driven`")
    assert len(world.slack.posts) == posts

    world.ledger.later(60)
    world.model.steps += ["I am working by myself again, on the operator's word.",
                          calls("decide", summary="Began again.")]
    operate(world, "mode", mode="autonomous")
    assert mode(world) == "autonomous" and len(world.model.stepped) == asked + 5
    assert world.slack.posts[-1][2] == "I am working by myself again, on the operator's word."

    posts = len(world.slack.posts)
    operate(world, "something-else")
    assert mode(world) == "autonomous" and len(world.slack.posts) == posts


def test_the_host_command_shows_cats_state_and_puts_what_is_asked_in_its_queue(tmp_path, capsys) -> None:
    path = tmp_path / "cat.db"
    store = Store(path)
    at = mode_of._time("2026-12-22T09:12:00+00:00")
    mode_of.keep(store, mode_of.State(mode="autonomous", since=at, by="Ana Lopez", began=at, resting=True,
                                      cycles={1: "The lookup is still outstanding."}, reports=[158]))
    store.note(f"{cat_module.KITTEN_OUT}0123456789", "Check the four sources of the result.")
    store.put("slack:C1:1", "slack:C1:1", True, {"message": {}})

    assert cat_cli.main(["operate", "state", "--store", str(path)]) == 0
    out = capsys.readouterr().out
    assert "mode: autonomous since 2026-12-22 09:12 UTC, set by Ana Lopez" in out
    assert "resting yes" in out and "reports [158]" in out and "last decision: The lookup is still outstanding." in out
    assert "queue: 1" in out and "lookups out: 1" in out and "Check the four sources" in out

    assert cat_cli.main(["operate", "wake", "--store", str(path), "--say", "Look again.", "--by", "Sam"]) == 0
    assert "asked (wake)" in capsys.readouterr().out
    assert cat_cli.main(["operate", "mode", "event-driven", "--store", str(path)]) == 0
    queued = Store(path)
    first = queued.take()
    assert first is not None and first.people, "a person's message is still taken first"
    queued.done(first)
    wake = queued.take()
    assert wake is not None and wake.thread == cat_module.CYCLE
    assert (wake.payload["operate"], wake.payload["said"], wake.payload["by"]) == ("wake", "Look again.", "Sam")
    queued.done(wake)
    turned = queued.take()
    assert turned is not None and (turned.payload["operate"], turned.payload["mode"]) == ("mode", "event-driven")
    assert turned.payload["by"] == "the operator"

    assert cat_cli.main(["operate", "state", "--store", str(tmp_path / "none.db")]) == 1
    with pytest.raises(SystemExit):
        cat_cli.main(["operate", "mode", "meeting", "--store", str(path)])


# ----------------------------------------------------------------------
# The hazard directive's reader says why
# ----------------------------------------------------------------------

def test_the_directives_reader_gives_its_reason_and_a_match_is_noted_with_it() -> None:
    """A routine note of cat's was contained on 2026-12-22, and nothing
    anywhere said what the reader had taken it for."""
    why = "The body gives a participant's diagnosis."
    asked = Scripted(answers=[json.dumps({"holds": True, "why": why + "  " + "x" * 400}),
                              json.dumps({"holds": False, "why": "nothing"})])
    found = reading.holds(asked, "No participant-level data.", {"body": "..."})
    assert found and found.why.startswith(why) and len(found.why) == 300
    assert "Quote nothing from the text" in asked.asked[0][0]
    clear = reading.holds(asked, "No participant-level data.", {"body": "..."})
    assert not clear and clear.why == ""

    ledger, board, _ = make_board(directive=True)
    number = request_with_directive(ledger, board)
    notes: list[tuple[str, dict]] = []
    board.note = lambda step, **fields: notes.append((step, fields))
    board.directive_holds = lambda rule, texts: reading.Held(True, why)
    board.input(number, ledger.says(number, "/go\n\nParticipant 4 has the diagnosis.").node_id)
    held = [fields for step, fields in notes if step == "directive-held"]
    assert len(held) == 1 and held[0]["why"] == why and held[0]["texts"] == ["body"]
    assert held[0]["request"]["number"] == number
    # A plain true, from a reader that gives no reason, is still a match.
    board.directive_holds = lambda rule, texts: True
    assert board._directive_holds(board._view(number), {"body": "x"}) is True
