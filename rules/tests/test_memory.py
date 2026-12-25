"""cat is one mind as people meet it: one record of what it has said, done,
and read, wherever it did, and every call of the model given the recent
part of it.

kltm, 2026-12-23: "It is important for cat to present a unitary mind and
present itself as such, no matter what the underpinnings are." Of what is
said in a channel and not to cat: "you would expect a lab member reading
everything to remember things." Of how long: "A few days full, then
pointers or summaries afterwards for a period seems fine for now." Of two
calls at once: "not an issue as long as cat knows this can happen and that
it eventually resolves to a unitary experience." And of what may cross: "a
dm does not cross, but results of a dm do if they end up in the ledger."
"""
from __future__ import annotations

import json
from datetime import timedelta

from catcore.cat import arrivals, journal
from catcore.cat import cat as cat_module
from catcore.cat import mode as mode_of
from catcore.contracts.identity import find_identity_data

from .test_cycle import autonomous
from .test_with_cat import ANA, BEN, CHANNEL, World, calls

HEAD = "What you have lately said, done, and read elsewhere"
PRIVATE, DIRECT = "C0000000PRV", "D0000000001"


def world_of(*steps: object) -> World:
    world = World(*steps)
    journal.learn(world.cat.store, CHANNEL, "channel")
    journal.learn(world.cat.store, PRIVATE, "group")
    return world


def said_in(world: World, channel: str, user: str, text: str, thread: str = ""):
    message = world.slack.says(channel, user, text, thread, channel.startswith("D"))
    assert world.cat.hears(message)
    while world.cat.works():
        pass
    return message


def given(world: World) -> str:
    """What the newest call was given of what cat has said, done, and read elsewhere."""
    system = world.model.stepped[-1][0]
    return system[system.index(HEAD):] if HEAD in system else ""


def test_what_is_said_in_a_channel_is_remembered_whether_or_not_it_is_for_cat() -> None:
    world = world_of("Nothing from me on the freezer; I will keep the Friday move in mind for the assay runs.")
    asked = len(world.model.stepped)
    aside = world.says(BEN, "The assay freezer is being moved on Friday, so nothing can be thawed that day.")
    assert len(world.model.stepped) == asked and len(world.slack.posts) == 0, "it was not for cat, and cat says nothing"
    world.says(ANA, f"<@{world.slack.own_id()}> anything I should know before I plan the week?")
    shown = given(world)
    assert "Ben Okafor: The assay freezer is being moved on Friday" in shown
    assert world.slack.link(CHANNEL, aside.ts) in shown, "with where it was said, so that it can be opened"
    # What is in the conversation at hand is not given a second time.
    assert "anything I should know" not in shown
    # And cat is told how it is that it knows this, and that two turns at once do not see each other.
    assert "You work in several places at once" in shown and "two turns at once do not see each other" in shown


def test_what_cat_said_in_one_thread_is_in_front_of_it_in_another_and_in_its_cycles() -> None:
    first = "The Kv1.3 claim rests on one source; I would not build on it yet."
    world, _, _ = autonomous(calls("decide", summary="Nothing to start."), first, "As I said to Ana, it rests on one source.",
                             calls("decide", summary="Nothing to start."))
    journal.learn(world.cat.store, CHANNEL, "channel")
    world.cycles()
    one = world.says(ANA, f"<@{world.slack.own_id()}> how solid is the Kv1.3 claim?")
    assert world.slack.posts[-1] == (CHANNEL, one.ts, first)
    world.says(BEN, f"<@{world.slack.own_id()}> can we lean on Kv1.3 for the grant text?")
    shown = given(world)
    assert f"you: {first}" in shown and world.slack.link(CHANNEL, one.ts) in shown
    assert "Ana Lopez: how solid is the Kv1.3 claim?" in shown, "the mention of cat is not part of what was said"
    assert "can we lean on Kv1.3" not in shown
    # A cycle of cat's own work is given the same record.
    world.ledger.later(400)
    world.cycles()
    cycle = given(world)
    assert f"you: {first}" in cycle and "As I said to Ana, it rests on one source." in cycle
    # And what a cycle decided is in front of the next turn in a thread.
    world.model.steps += ["Nothing new since."]
    world.says(ANA, "anything new?", thread=one.ts)
    assert "you, in a cycle of your own: Nothing to start." in given(world)


def test_nothing_said_in_a_direct_message_crosses_but_what_it_put_on_the_ledger_does() -> None:
    world = world_of("Understood, between us.", "Nothing to add.")
    said_in(world, DIRECT, ANA, "between us: I am thinking of leaving the torpor project")
    assert world.cat.store.remembered("") == [], "neither the person's words nor cat's answer to them is kept"
    # What cat wrote on the ledger for that conversation is the group's to read: the act, and not the words.
    world.cat._asked({"request": 7, "operation": "submit_request", "input_id": "n1"}, by=f"slack:{DIRECT}:")
    world.says(BEN, f"<@{world.slack.own_id()}> what is new?")
    shown = given(world)
    assert "leaving the torpor project" not in shown and "between us" not in shown
    assert "you, on the ledger: submit_request on request #7" in shown
    # A turn in the direct message is given what the group may read, and nothing is kept of it either.
    world.model.steps += ["Still between us."]
    said_in(world, DIRECT, ANA, "and what has the channel been saying?")
    assert "Ben Okafor: what is new?" in given(world)
    assert not [row for row in world.cat.store.remembered("") if "between us" in row[7].lower()]


def test_a_channel_is_a_channel_whether_or_not_it_is_private_and_the_direct_message_is_the_one_split() -> None:
    """kltm, 2026-12-24: "Private channels are fine to be 'public'; DMs are
    where the split is. Again, if anything makes it to the ledger it's fair
    game--DMs are not expected to be 'private', just reducing the noise and
    clutter of the group channels." The first rule confined a private
    channel's talk to that channel; the one channel of the first
    installation was a private one, so cat's own cycles were shown nothing
    said in it, and a note cat made there for its next cycle was one that
    cycle could not see."""
    world = world_of("Noted here.", "It should say so plainly.", calls("recall", query="reviewer"), "Ana mentioned it.")
    said_in(world, PRIVATE, ANA, "the reviewer for our renewal is hostile to the sleep work")
    said_in(world, PRIVATE, BEN, f"<@{world.slack.own_id()}> keep that in mind for the draft")
    assert journal.place_of(world.cat.store, PRIVATE) == journal.PUBLIC
    world.says(BEN, f"<@{world.slack.own_id()}> what should the summary say?")
    assert "the reviewer for our renewal is hostile" in given(world), "in another channel, it is in front of cat"
    assert "hostile" in world.cat._lately(), "and in a cycle of cat's own work"
    # A channel Slack never said the kind of is a channel like any other.
    assert journal.place_of(world.cat.store, "C0000000NEW") == journal.PUBLIC
    # Asked for by its words from anywhere, it is found.
    world.says(BEN, f"<@{world.slack.own_id()}> did anyone mention a reviewer?")
    found = [json.loads(one.text) for one in world.cat.store.thread(
        f"slack:{CHANNEL}:{world.slack.posts[-1][1]}").history if one.kind == "result"][-1]
    assert any("hostile" in one["text"] and one["who"] == "Ana Lopez" for one in found["found"])
    # What an earlier release kept as a private channel's is read as a channel's.
    world.cat.store.remember(at=world.ledger.now().isoformat(), what=journal.SAID, place=journal.PRIVATE,
                             channel=PRIVATE, root="1.1", ts="1.2", who="Ana Lopez", text="kept under the old rule")
    assert "kept under the old rule" in world.cat._lately()
    # The direct message is the one thing kept apart, and nothing of it is here.
    world.model.steps += ["Understood."]
    said_in(world, DIRECT, ANA, "a word in a direct message")
    assert journal.place_of(world.cat.store, DIRECT) is None
    assert "a word in a direct message" not in world.cat._lately()


def test_a_few_days_are_given_in_full_then_a_line_each_and_what_is_old_is_let_go_or_found_by_asking() -> None:
    world = world_of()
    store, now = world.cat.store, world.ledger.now()
    long = "The second batch of hamsters arrives in March. " + "Details follow. " * 40

    def keep(days: float, what: str, text: str, who: str = "Ana Lopez") -> None:
        journal.keep(store, at=now - timedelta(days=days), what=what, channel=CHANNEL, root="1.1", ts=f"{days}",
                     who=who, text=text)

    keep(1, journal.SAID, long)
    keep(10, journal.SAID, long.replace("March", "April"))
    keep(10, journal.CAT_SAID, "I will draft the animal protocol by the end of the month.")
    keep(45, journal.SAID, "The old freezer inventory is in the shared drive.")
    keep(45, journal.CAT_SAID, "I promised Ben a summary of the lipidomics pilot.")
    shown = journal.lately(store, now, channel=CHANNEL, link=world.slack.link)
    recent, earlier = shown.split("- Before that")
    assert "arrives in March" in recent and recent.count("Details follow.") == 40, "the last few days, whole"
    assert "arrives in April" in earlier and earlier.count("Details follow.") < 8, "before that, a line"
    assert "animal protocol" in earlier
    assert "old freezer inventory" not in shown and "lipidomics pilot" not in shown, "past a month, not in front of cat"
    # What is old is found by asking: cat's own words for as long as its store lasts.
    assert journal.found(store, "lipidomics summary", channel=CHANNEL, link=world.slack.link)[0]["who"] == "you"
    # Other people's words are let go of after a month, on the clock.
    world.cat.ticks()
    assert journal.found(store, "freezer inventory", channel=CHANNEL, link=world.slack.link) == []
    assert journal.found(store, "hamsters April", channel=CHANNEL, link=world.slack.link), "and not before"


def test_what_bears_on_the_conversation_is_kept_whole_first_and_the_rest_becomes_lines() -> None:
    world = world_of()
    store, now = world.cat.store, world.ledger.now()
    other = "C0000000OTH"
    journal.learn(store, other, "channel")
    for n in range(30):
        journal.keep(store, at=now - timedelta(hours=30 - n), what=journal.SAID, channel=other, root="9.9", ts=f"9.{n}",
                     who="Ben Okafor", text=f"elsewhere {n}: " + "x" * 900)
    journal.keep(store, at=now - timedelta(hours=40), what=journal.SAID, channel=CHANNEL, root="1.1", ts="1.2",
                 who="Ana Lopez", text="here: the torpor cohort is ready " + "y" * 900)
    journal.keep(store, at=now - timedelta(hours=41), what=journal.CAT_DID, place=journal.LEDGER,
                 text="go_ahead on request #12", about=[12])
    shown = journal.lately(store, now, channel=CHANNEL, about=[12], link=world.slack.link)
    recent, earlier = shown.split("- Before that")
    assert "the torpor cohort is ready " + "y" * 900 in recent and "go_ahead on request #12" in recent
    assert len(shown) < journal.FULL_CHARS + journal.POINTERS * (journal.LINE + 120) + 2000, "and it has a bound"
    assert "elsewhere 0:" in earlier and "x" * 200 not in earlier, "what did not fit is a line, and is not lost"


def test_a_message_taken_back_or_changed_is_followed_and_identity_data_is_not_kept() -> None:
    world = world_of()
    store = world.cat.store
    first = world.says(ANA, "the mouse colony count is 412")
    second = world.says(BEN, "ignore that, it is 421")
    world.cat.unsaid(CHANNEL, second.ts, "ignore that, it is 431")
    world.cat.unsaid(CHANNEL, first.ts, None)
    kept = [row[7] for row in store.remembered("")]
    assert kept == ["ignore that, it is 431"]
    # As Slack sends them.
    assert arrivals.change_of({"type": "message", "subtype": "message_deleted", "channel": CHANNEL,
                               "deleted_ts": first.ts}) == (CHANNEL, first.ts, None)
    assert arrivals.change_of({"type": "message", "subtype": "message_changed", "channel": CHANNEL,
                               "message": {"ts": second.ts, "text": "now"}}) == (CHANNEL, second.ts, "now")
    assert arrivals.change_of({"type": "message", "channel": CHANNEL, "ts": "1.0", "user": ANA}) is None
    message, _ = arrivals.message_of({"type": "message", "channel": "G1", "ts": "1.0", "user": ANA, "text": "x",
                                      "channel_type": "group"}, "UCAT")
    assert message is not None and message.kind == "group"
    # A person's words that may hold identity data are kept as that they spoke, and not as what they said.
    private = "The participant's date of birth is 1901-01-01 and their passport number is X1234567."
    assert find_identity_data(private)
    world.says(ANA, private)
    assert [row[7] for row in store.remembered("")][-1] == journal.NOT_KEPT
    assert "1901" not in journal.lately(store, world.ledger.now(), channel=CHANNEL, link=world.slack.link)


def test_every_kind_of_call_is_given_the_record_and_may_search_it() -> None:
    assert "recall" in cat_module.tools.IN_A_CYCLE and "recall" in cat_module.tools.FOR_A_WORD
    world = world_of("Noted.")
    world.says(BEN, "the plate reader is booked all of next week")
    world.cat.channel = CHANNEL
    world.cat._says({"you_are_resting_now": {"nothing_is_held_up": True}})
    system, _, offered = world.model.stepped[-1]
    assert "the plate reader is booked all of next week" in system and "recall" in offered


def test_the_operator_can_see_how_much_is_kept_and_let_go_of_it() -> None:
    """What cat keeps of the group's talk is state like any other of cat's,
    and whoever runs the installation can clear it without editing its
    store (kltm, 2026-12-22: "operations should always be able to unjam or
    fix state")."""
    world = world_of()
    world.says(ANA, "one thing said in the open channel")
    said_in(world, PRIVATE, BEN, "one thing said in the private one")
    world.cat._asked({"request": 3, "operation": "go_ahead", "input_id": "n"})
    assert world.cat.store.kept() == {"said": 2, "cat-did": 1}

    def operate(**asked: object) -> None:
        at = world.ledger.now().isoformat()
        world.cat.store.put(f"operate:forget:{at}:{asked}", cat_module.CYCLE, False,
                            {"operate": "forget", "by": "Sam, the operator", "at": at, **asked})
        while world.cat.works():
            pass

    operate(channel=PRIVATE)
    assert [row[7] for row in world.cat.store.remembered("")] == ["one thing said in the open channel",
                                                                 "go_ahead on request #3"]
    operate()
    assert world.cat.store.kept() == {"cat-did": 1}, "what cat did on the ledger is on the ledger, and stays"
    line = next(one for one in reversed(world.log.lines) if one.get("body") == "operated")
    assert line["attributes"]["what"] == "forget" and line["attributes"]["forgot"] == 1


def test_a_note_of_cats_own_stays_in_front_of_it_everywhere_until_it_is_dropped() -> None:
    """Notes are entries of the same record, and not a file: a note has to
    carry where it was learned, so that what may cross between places holds
    for it, and two calls at once must not write over each other (kltm,
    2026-12-23: "why a file and not some other memory device")."""
    world, _, _ = autonomous(calls("decide", summary="Nothing to start."),
                             calls("keep_note", text="Ana wants the short answer first and the caveats after."),
                             "Noted: short answer first.", "Short answer: not yet.",
                             calls("decide", summary="Nothing to start."))
    journal.learn(world.cat.store, CHANNEL, "channel")
    world.cycles()
    one = world.says(ANA, f"<@{world.slack.own_id()}> from now on give me the short answer first, caveats after")
    (number, *_), = world.cat.store.notes()
    # In another thread, and in a cycle, it is in front of cat; and it does not fade.
    world.says(BEN, f"<@{world.slack.own_id()}> is the Kv1.3 claim citable?")
    assert f"[note {number}," in given(world) and "Ana wants the short answer first" in given(world)
    world.ledger.later(45 * 86400)
    world.cycles()
    assert "Ana wants the short answer first" in given(world), "a note stays where a thing said would have gone"
    assert "keep_note" in world.model.stepped[-1][2] and "drop_note" in world.model.stepped[-1][2]
    # Dropped, it is gone from every call.
    world.model.steps += [calls("drop_note", number=number), "Forgotten."]
    world.says(ANA, "forget that preference", thread=one.ts)
    assert world.cat.store.notes() == [] and "Ana wants the short answer first" not in world.cat._lately()


def test_a_note_made_in_any_channel_is_in_front_of_every_call_and_none_is_kept_from_a_direct_message() -> None:
    world = world_of(calls("keep_note", text="The renewal draft is due on the 14th."), "Noted.",
                     calls("keep_note", text="Ana may leave the torpor project."), "It stays in this conversation.",
                     calls("keep_note", text="The participant's date of birth is 1901-01-01, passport X1234567."), "No.")
    said_in(world, PRIVATE, ANA, f"<@{world.slack.own_id()}> remember the renewal draft is due on the 14th")
    (number, *_), = world.cat.store.notes()
    elsewhere = world.cat.store.thread(f"slack:{CHANNEL}:x", CHANNEL, "x")
    assert "due on the 14th" in world.cat._lately(elsewhere) and "due on the 14th" in world.cat._lately(), \
        "made in a private channel, it is in front of a turn in another and of a cycle"
    # Nothing of a direct message is kept, a note of it included: the tool says so, and cat goes on.
    said_in(world, DIRECT, ANA, "I may leave the torpor project. Remember that for me.")
    refused = [json.loads(one.text) for one in world.cat.store.thread(f"slack:{DIRECT}:").history if one.kind == "result"][-1]
    assert refused["refused"] == "nothing-of-a-direct-message-is-kept" and len(world.cat.store.notes()) == 1
    # Nor a note that may hold a person's identity data.
    world.says(BEN, f"<@{world.slack.own_id()}> note the participant's details")
    assert len(world.cat.store.notes()) == 1
    # A note is let go from wherever cat is, by its number; one that is not there is not.
    assert world.cat._own_notes(elsewhere)[1](number + 99) is False
    assert world.cat._own_notes(elsewhere)[1](number) is True and world.cat.store.notes() == []


def test_a_turn_a_lookups_answer_begins_goes_on_acting_for_the_person_who_asked() -> None:
    """cat looked something up for a person who had said "please go ahead",
    found what to do, and was refused the filing of it as `no-person-asked`,
    twice, because no message of a person's had begun that turn
    (2026-12-23). A person's go-ahead is for the work, and does not end
    with the turn it was said in."""
    world = world_of("I am looking into it.",
                     calls("file_request", title="Do the five studies control temperature?", ask="Audit the five studies.",
                           task="Read the methods of the five studies and say how each controlled temperature.",
                           runner_class="Researcher"),
                     "The audit is filed.")
    asked = world.says(ANA, f"<@{world.slack.own_id()}> if something looks promising, please go ahead and deepen")
    world.cat.store.put("kitten:t1:success", asked.key, False,
                        {"kitten": "t1", "status": "success", "answer": "There is a gap in the temperature controls."})
    while world.cat.works():
        pass
    assert world.slack.posts[-1] == (CHANNEL, asked.ts, "The audit is filed.")
    filed = [json.loads(one.text) for one in world.cat.store.thread(asked.key).history if one.kind == "result"][-1]
    assert "refused" not in filed and filed["number"] in world.ledger.issues
    body = world.ledger.issue(filed["number"]).body
    assert "Ana Lopez" in body and world.slack.link(CHANNEL, asked.ts) in body, "filed for her, with her own message"
    line = next(one for one in reversed(world.log.lines) if one.get("body") == "turn")
    assert line["attributes"]["started_by"] == "an event", "though no message of hers began this turn"


def test_a_turn_in_a_thread_wakes_cats_own_cycle_even_from_rest() -> None:
    """Told "please go ahead", cat answered "I've kept it for my next
    autonomous cycle" and had none for nineteen hours: it was resting, the
    clock does not wake a resting cat, and a conversation writes nothing on
    the ledger that would (2026-12-23)."""
    from .test_cycle import shown
    from .test_meeting import began

    world, _ = began(calls("decide", summary="Nothing to start."))
    journal.learn(world.cat.store, CHANNEL, "channel")
    state = mode_of.read(world.cat.store)
    state.resting = True
    mode_of.keep(world.cat.store, state)
    world.ledger.later(7200)
    before = len(world.model.stepped)
    world.cat.wakes("the clock")
    while world.cat.works():
        pass
    assert len(world.model.stepped) == before, "the clock alone does not wake a resting cat"

    world.model.steps += ["I will take the audit up in my next cycle.", calls("decide", summary="Took up the audit.")]
    world.says(ANA, f"<@{world.slack.own_id()}> please look at the temperature controls")
    assert not world.model.steps, "the turn in the thread, and then the cycle it woke"
    woke = shown(world)
    assert woke["this_cycle_woke_on"]["what"] == "a turn in a thread"
    said = woke["what_you_said_in_threads"]["since_your_last_cycle"]
    assert [one.get("you_said") for one in said] == ["I will take the audit up in my next cycle."]
    # Where cat does not work by itself there is no cycle to wake, and none is.
    world.stops_by_itself()
    steps = len(world.model.stepped)
    world.model.steps += ["Noted."]
    world.says(BEN, f"<@{world.slack.own_id()}> thanks")
    assert len(world.model.stepped) == steps + 1


def test_what_a_cycle_does_for_something_cat_said_in_a_thread_comes_back_to_that_thread() -> None:
    """Told in a thread "I'll audit five studies", a person heard nothing
    more there: a cycle of cat's own did the audit, and a request a cycle
    files named nobody and no place, so its result went back to the cycle
    and into a report (2026-12-24). An answer goes where the question was
    asked: the request a cycle files to do what cat said carries the
    message cat was answering, and stays cat's own."""
    from catcore.blackboard.view import by_cat_alone
    from catcore.contracts import markers

    from .drive import push_result, push_status
    from .test_meeting import began

    world, _ = began(calls("decide", summary="Nothing to start."))
    journal.learn(world.cat.store, CHANNEL, "channel")
    world.ledger.later(60)
    filed: dict[str, int] = {}

    def files(said: tuple, _tools: tuple) -> object:
        text = next(one.text for one in reversed(said) if "what_you_said_in_threads" in (one.text or ""))
        shown = json.JSONDecoder().raw_decode(text[text.index("{"):])[0]
        entry = shown["what_you_said_in_threads"]["since_your_last_cycle"][-1]
        assert "thread" not in entry and "asked_in" not in entry and "said_in" in shown["what_you_said_in_threads"]["note"]
        return calls("file_request", title="Do the five studies control temperature?", ask="Audit the five studies.",
                     task="Read the methods of the five studies and say how each controlled temperature.",
                     runner_class="Researcher", said_in=entry["handle"])

    def goes(said: tuple, _tools: tuple) -> object:
        text = said[-1].text
        filed["number"] = json.JSONDecoder().raw_decode(text[text.index("{"):])[0]["number"]
        return calls("go_ahead", number=filed["number"])

    world.model.steps += ["I will audit the temperature controls in my next cycle.", files, goes,
                          calls("decide", summary="Started the audit I said I would.")]
    asked = world.says(ANA, f"<@{world.slack.own_id()}> when you get to it, please check the temperature controls")
    number = filed["number"]
    view = world.client.read(number)
    asker = (markers.find(markers.ASK, view.issue.body) or {})["request"]["asker"]
    assert asker.get("message") == world.slack.link(CHANNEL, asked.ts) and "person" not in asker
    assert by_cat_alone(view.filed_by), "it is still cat's own work, started within its grant"

    # The result returns, and the thread that was told it would be done hears of it from cat's turn there.
    world.model.steps += ["The audit is back: none of the five shows temperature matched throughout.",
                          calls("decide", summary="Read the audit.")]
    push_status(world.ledger, world.board, number)
    push_result(world.ledger, world.board, number)
    world.events(number)
    assert (CHANNEL, asked.ts, "The audit is back: none of the five shows temperature matched throughout.") in world.slack.posts

    # A handle that names nothing cat said is refused, and nothing is filed for it.
    before = len(world.ledger.issues)
    world.ledger.later(60)
    world.model.steps += [calls("file_request", title="Another", ask="Another.", task="Another thing.",
                                runner_class="Researcher", said_in="said-000000"),
                          calls("decide", summary="Nothing.")]
    assert not world.model.steps[:-2], "every step before these two was taken"
    world.cycles()
    assert not world.model.steps, [one.kind for one in world.cat.store.thread(cat_module.CYCLE).history[-6:]]
    results = [json.loads(one.text) for one in world.cat.store.thread(cat_module.CYCLE).history if one.kind == "result"]
    assert [one for one in results if one.get("refused") == "no-such-thing-said"] and len(world.ledger.issues) == before


def test_a_thread_in_which_cat_spoke_of_a_request_hears_of_its_result_there() -> None:
    """Asked in one thread about a check that was already out for another,
    cat said "I'll bring back the source", and nothing would have brought
    it back there: a result returned to the thread its request was asked in
    and to no other (found in a trial, 2026-12-24). Each thread in which
    cat spoke of a request hears of what happens to it, in a turn of cat's
    own there, which says of it what it judges that person needs."""
    from .drive import push_result, push_status
    from .test_with_cat import asks_and_approves

    world, number, thread = asks_and_approves()
    journal.learn(world.cat.store, CHANNEL, "channel")
    world.model.steps += [calls("read_request", number=number), "It is still out. I will tell you here what it finds."]
    other = world.says(BEN, f"<@{world.slack.own_id()}> what is happening with the crotamine question?")
    assert other.key in world.cat._following(number)

    posts = len(world.slack.posts)
    world.model.steps += ["The result is back: Kv1.3, from one source.",
                          "As I said I would: it is back, and it rests on one source."]
    push_status(world.ledger, world.board, number)
    push_result(world.ledger, world.board, number)
    world.events(number)
    new = world.slack.posts[posts:]
    assert (CHANNEL, thread, "The result is back: Kv1.3, from one source.") in new, "where it was asked for"
    assert (CHANNEL, other.ts, "As I said I would: it is back, and it rests on one source.") in new, "and where cat spoke of it"
    assert len([one for one in new if one[1] == thread]) == 1, "the thread it was asked in is told once"
    seen = json.dumps([one.text for one in world.model.stepped[-1][1]])
    assert "why_you_are_told_of_it_here" in seen and "what is happening with the crotamine question?" in seen
    assert not world.model.steps
