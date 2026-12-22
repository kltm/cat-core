"""Before a turn in a thread, cat reads what was said in it that it was not
given: what stood above the message that called it in, and what people said
to each other past it since."""
from __future__ import annotations

from .test_document_for_cat import BRIEF, results
from .test_with_cat import ANA, BEN, CHANNEL, World, calls


def said_to(world: World, step: int) -> list[str]:
    """What one step of the model was shown, each without its time."""
    return [one.text.split("] ", 1)[-1] for one in world.model.stepped[step][1]]


def test_called_into_a_thread_cat_reads_what_stood_above_the_call() -> None:
    world = World("I will start on the stimulation parameters.")
    cat = f"<@{world.slack.own_id()}>"
    asked = world.slack.says(CHANNEL, BEN, "Could someone work out the stimulation parameters for the stroke mice?")
    world.cat.hears(asked)
    world.cat.works()
    more = world.slack.says(CHANNEL, BEN, "Closed-loop and acoustic, during slow-wave sleep.", thread=asked.ts)
    world.cat.hears(more)
    world.cat.works()
    assert world.posted() == []
    world.says(ANA, f"{cat} can you look at the above and start working on this?", thread=asked.ts)
    assert said_to(world, 0) == [
        "Ben Okafor: Could someone work out the stimulation parameters for the stroke mice?",
        "Ben Okafor: Closed-loop and acoustic, during slow-wave sleep.",
        "Ana Lopez: can you look at the above and start working on this?",
    ]
    assert world.posted() == ["I will start on the stimulation parameters."]
    (read,) = [line for line in world.log.lines if line["body"] == "thread read"]
    assert read["attributes"]["messages"] == 2
    # Said again in the thread, cat reads nothing twice.
    world.model.steps.append("Yes.")
    world.says(ANA, "is that under way?", thread=asked.ts)
    assert len([line for line in world.log.lines if line["body"] == "thread read"]) == 1
    assert said_to(world, 1)[:2] == said_to(world, 0)[:2] and len(said_to(world, 1)) == 5


def test_what_people_said_past_cat_is_read_where_it_was_said_and_parts_no_call_from_its_result() -> None:
    world = World(calls("search_ledger", query="mice"), "Here.", calls("search_ledger", query="strain"), "Yes.",
                  "Back.")
    cat = f"<@{world.slack.own_id()}>"
    first = world.says(ANA, f"{cat} are you there?")
    world.says(BEN, f"<@{ANA}> the mice are C57BL/6", thread=first.ts)
    # Slack does not give the thread at the next turn, and cat goes on with what it was given.
    real = world.slack.earlier

    def refused(*_given: object, **_named: object) -> list:
        raise RuntimeError("slack")

    world.slack.earlier = refused  # type: ignore[method-assign]
    world.says(ANA, "is that enough to go on?", thread=first.ts)
    assert [line["attributes"]["error_class"] for line in world.log.lines if line["body"] == "thread not read"] == [
        "RuntimeError"]
    assert world.posted() == ["Here.", "Yes."]
    world.slack.earlier = real  # type: ignore[method-assign]
    world.says(ANA, f"{cat} and now?", thread=first.ts)

    history = world.cat.store.thread(first.key).history
    # What was missed is where it was said, with the person it was said to by name.
    assert [one.text for one in history if one.kind == "person"] == [
        "are you there?", "@Ana Lopez the mice are C57BL/6", "is that enough to go on?", "and now?"]
    # cat's own words are in the thread once, and each call is still followed by what it returned.
    assert [one.text for one in history if one.kind in ("cat", "posted")] == ["Here.", "Yes.", "Back."]
    called = [at for at, one in enumerate(history) if one.kind == "call"]
    assert len(called) == 2 and all(history[at + 1].kind == "result" for at in called)


def test_a_file_attached_above_in_the_thread_is_taken() -> None:
    world = World(calls("take_attachment"), "Taken.", notebook=True)
    asked = world.slack.says(CHANNEL, BEN, "Here is the brief for the stimulation work.",
                             files={"brief.md": BRIEF.encode()})
    world.cat.hears(asked)
    world.cat.works()
    called = world.says(ANA, f"<@{world.slack.own_id()}> please take the brief above", thread=asked.ts)
    history = world.cat.store.thread(called.key).history
    assert history[0].text == "Here is the brief for the stimulation work.\n[files attached to this message: brief.md]"
    taken = results(world, called.key)[0]
    # Kept under the message it was attached to, which is where it is from.
    assert (taken["names"], taken["text"]) == (["brief.md"], BRIEF)
    assert taken["path_of_the_text"] == f"given/{CHANNEL}-{asked.ts.replace('.', '')}/brief.md"
