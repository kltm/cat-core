"""Procedures: the steps of a piece of the group's business, which cat keeps."""
from __future__ import annotations

import json

from catcore.cat import procedure
from catcore.contracts import markers

from .board import ORG
from .drive import say, view
from .test_repositories import CHANNEL, World, calling, calls


def shown(world: World, thread: str) -> list[dict]:
    history = world.cat.store.thread(f"slack:{CHANNEL}:{thread}").history
    return [json.loads(one.text) for one in history if one.kind == "result"]


def test_the_built_in_procedure_ships_with_cat_core_and_says_what_cat_cannot_do() -> None:
    found = {one.procedure.name: one for one in procedure.built_in()}
    visit = found["lab-visit"]
    assert visit.whose == "built-in" and not visit.draft
    assert [one.key for one in visit.procedure.steps][:3] == ["host", "foreign-nationals", "site-access"]
    assert any("own sign-in" in one for one in visit.procedure.cannot)
    # The order is the order of the work: the longest step is not left to last.
    assert [one.key for one in visit.procedure.steps].index("foreign-nationals") < 2


def test_a_group_writes_its_own_and_cat_drafts_one_which_a_person_makes_the_groups() -> None:
    world = World(notebook=True)
    ledger = world.ledger
    # A group's own procedure, in its settings repository: it wins over a built-in one of the same name.
    ledger.create_repository("cat-operations")
    theirs = ("kind: Procedure\ncontract_version: \"0.1\"\nname: lab-visit\nversion: \"2\"\n"
              "description: How we host a visitor here.\nsteps:\n  - key: ask\n    task: Ask the visitor the dates.\n")
    ledger._commit(f"{ORG}/cat-operations", {"procedures/lab-visit.yaml": theirs,
                                             "procedures/not-one.yaml": "nothing: here\n"})
    found, wrong = procedure.find(ledger, ORG)
    assert (found["lab-visit"].whose, found["lab-visit"].procedure.version) == ("the group's", "2")
    assert wrong == ["procedures/not-one.yaml"]
    # A draft of cat's wins over both, and is marked as a draft.
    ledger.create_repository("cat-notebook")
    draft = theirs.replace('version: "2"', 'version: draft').replace("name: lab-visit", "name: purchasing")
    ledger._commit(f"{ORG}/cat-notebook", {"procedures/purchasing.yaml": draft})
    found, _ = procedure.find(ledger, ORG, notebook=f"{ORG}/cat-notebook")
    assert found["purchasing"].draft and sorted(found) == ["lab-visit", "purchasing"]


def test_cat_keeps_the_record_of_one_piece_of_work_and_it_holds_status_only() -> None:
    world = World(
        calls("find_procedures"),
        calling("read_procedure", {"name": "lab-visit"}),
        calling("start_procedure", {"name": "lab-visit", "steps": ["host", "foreign-nationals", "site-access"],
                                    "about": "A visit by two researchers, 14 to 16 January."}),
        "I opened a record for the visit. The access request for the two who are not citizens is the long one.",
        calls("update_record", number=1, done=["host"], note="The host's training is current."),
        "Noted: the host's training is current.",
        calls("update_record", number=1, added=[{"key": "parking", "task": "Ask for a parking pass."}],
              note="One visitor's passport number is 123456789."),
        "Please send the passport number to the access office, not to me: I keep status only.",
        notebook=True)
    world.cat.channel = CHANNEL
    first = world.says("U0000000ANA", f"<@{world.slack.own_id()}> we have two visitors coming 14 to 16 January")
    listed, read, started = shown(world, first.ts)
    assert [one["name"] for one in listed["procedures"]] == ["lab-visit"]
    assert "own sign-in" in read["what_you_cannot_do"][0] and len(read["steps"]) == 8
    number = started["number"]
    assert started["record"]["enacted"] is True

    # The record: labelled, open, with the checklist and the log, and the procedure it is under.
    issue = world.ledger.issue(number)
    assert issue.open and "kind:procedure" in issue.labels
    assert view(world.ledger, number).procedure == "lab-visit"
    assert markers.find(markers.ASK, issue.body)["running"]["procedure_version"] == "1"
    assert "- [ ] **host**" in issue.body and "## What has happened" in issue.body
    assert "status only" in issue.body

    # cat marks a step done and writes the log; the text is kept, and the blackboard answers.
    world.says("U0000000ANA", "the host's training is current", first.ts)
    issue = world.ledger.issue(number)
    assert "- [x] **host**" in issue.body and "(1 of 3 done)" in issue.body
    assert "The host's training is current." in issue.body
    assert view(world.ledger, number).replies[-1][1].event.event_kind == "procedure-updated"

    # Identity data is refused before anything is written, and a step added lands on the checklist.
    world.says("U0000000ANA", "one of them gave me a passport number: 123456789", first.ts)
    told = shown(world, first.ts)[-1]
    assert told["refused"] == "identity-data" and "status only" in told["note"]
    assert told["classes"] == ["identity.passport-or-licence-number"]
    issue = world.ledger.issue(number)
    assert "123456789" not in issue.body and "parking" not in issue.body


def test_only_cat_opens_and_keeps_such_a_record_and_a_closed_one_takes_no_more() -> None:
    world = World(
        calling("start_procedure", {"name": "lab-visit", "about": "A visit.", "steps": ["host"]}),
        "Opened.",
        calls("update_record", number=1, note="It went well.", close=True),
        "Closed.",
        notebook=True)
    world.cat.channel = CHANNEL
    first = world.says("U0000000ANA", f"<@{world.slack.own_id()}> a visit")
    number = shown(world, first.ts)[0]["number"]
    ledger, board = world.ledger, world.board
    # A person's change to it is refused by name; so is another agent's.
    say(ledger, board, number, markers.encode(markers.ASK, {
        "kind": "Ask", "contract_version": "0.1", "operation": "update_procedure",
        "change": {"kind": "Change", "contract_version": "0.1", "note": "Mine."}}))
    reply = view(ledger, number).replies[-1][1]
    assert [one.name for one in reply.failed_checks] == ["procedure.not-yours-to-change"]
    # cat closes it; then nothing more is taken, and a reopening by hand is put back.
    world.says("U0000000ANA", "that is done", first.ts)
    assert not ledger.issue(number).open
    ledger.reopen(number)
    board.sweep(ledger.now().replace(year=2026, month=11))
    assert not ledger.issue(number).open
