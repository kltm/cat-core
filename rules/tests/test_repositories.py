"""A repository asked for after a launch, and cat's own draft kits."""
from __future__ import annotations

import json

import yaml
from catcore.contracts import CONTRACT_VERSION, markers
from catcore.model import Call, Step
from catcore.rules.repositories import ASKED, name_of

from .board import ORG, MemoryLedger, ask, brief, place
from .drive import SETTINGS, grant, push_result, push_status, say, to, view
from .test_lines import last, refused
from .test_with_cat import CAT, CHANNEL, World, calls

ANA = {"actor_class": "person", "person": "Ana Lopez", "message": "https://example.slack.com/archives/C1/p1"}


def drafts(name: str, what_it_is_for: str, body: str) -> Step:
    """A call of `draft_kit`, whose own first argument is called `name`."""
    return Step(calls=(Call(id="call-draft", name="draft_kit",
                            arguments={"name": name, "what_it_is_for": what_it_is_for, "body": body}),))


def asked(kind: str = "product", **changes: object) -> str:
    made = {"kind": kind, "purpose": "The page the run built, for the group to read.", **changes}
    return ask("request_repository", repository=made)


def done() -> tuple[MemoryLedger, object, int, dict]:
    """A request whose run is done, with a file in its repository to copy."""
    ledger, board, number = to("done")
    grant(ledger, repositories=2)
    repository = board.repository(number)
    commit = ledger.runner_writes(repository, {"runs/r-0001-01/product/index.html": "<p>What it built.</p>"})
    content = ledger.read(repository, "runs/r-0001-01/product/index.html")
    import hashlib
    file = {"name": "index.html", "repository": repository, "path": "runs/r-0001-01/product/index.html",
            "commit": commit, "sha256": hashlib.sha256(content).hexdigest()}
    return ledger, board, number, file


def test_the_blackboard_makes_the_repository_and_copies_in_what_was_named() -> None:
    ledger, board, number, file = done()
    say(ledger, board, number, asked(files=[file]), author=CAT)
    reply, made = last(ledger, number), last(ledger, number).made
    assert reply.event.event_kind == "repository-made"
    assert made.repository == name_of(board.ledger_name, number, "product", 1) == f"{ORG}/r-0001-product-01"
    assert sorted(made.files) == ["README.md", "index.html"]
    # It is there, with what was copied in and a README that names the record it belongs to.
    assert ledger.read(made.repository, "index.html") == b"<p>What it built.</p>"
    readme = ledger.read(made.repository, "README.md").decode()
    assert f"issues/{number}" in readme and "something a run built" in readme and "on the ask of cat" in readme
    assert f"[{made.repository}]" in ledger.issue(number).comments[-1].body
    # A second is made with a name of its own; a third is past what RESOURCES grants.
    say(ledger, board, number, asked("notes"), author=CAT)
    assert last(ledger, number).made.repository == f"{ORG}/r-0001-notes-02"
    say(ledger, board, number, asked(), author=CAT)
    assert refused(ledger, number) == ["repository.as-many-as-granted"]


def test_nobody_asks_for_one_who_should_not_and_nothing_is_copied_from_elsewhere() -> None:
    ledger, board, number, _ = done()
    # A person makes one themselves; a runner and cat may ask.
    say(ledger, board, number, asked())
    assert refused(ledger, number) == ["repository.not-yours-to-ask"]
    say(ledger, board, number, asked(), author="another-agent[bot]")
    assert refused(ledger, number) == ["repository.not-yours-to-ask"]
    # A file of another repository of the organization that is not this record's, and is not listed as code.
    elsewhere = place(ledger, "plan.md", "Something else.\n")
    say(ledger, board, number, asked(files=[{name: value for name, value in elsewhere.items()}]), author=CAT)
    assert refused(ledger, number) == ["repository.file-elsewhere"]
    # Listed as code, it may be copied in.
    board.settings = SETTINGS.model_copy(update={"code_repositories": [f"{ORG}/plans"]})
    say(ledger, board, number, asked(files=[elsewhere]), author=CAT)
    assert sorted(last(ledger, number).made.files) == ["README.md", "plan.md"]


def test_nothing_is_made_before_a_launch_or_where_resources_grants_none() -> None:
    ledger, board, number = to("briefed")
    grant(ledger, repositories=1)
    say(ledger, board, number, asked(), author=CAT)
    assert refused(ledger, number) == ["repository.before-a-launch"]
    ledger, board, number, _ = done()
    grant(ledger)  # the grant says nothing of repositories
    say(ledger, board, number, asked(), author=CAT)
    assert refused(ledger, number) == ["repository.none-granted"]
    assert "Whoever may write it decides" in ledger.issue(number).comments[-1].body


def test_a_run_asks_by_a_file_of_its_own_repository_and_is_answered_once() -> None:
    ledger, board, number, file = done()
    repository = board.repository(number)
    text = yaml.safe_dump({"kind": "product", "purpose": "What the run built.", "files": [file]})
    commit = ledger.runner_writes(repository, {f"{ASKED}/notes.yaml": text})
    board.pushed(repository, "refs/heads/main", commit, [f"{ASKED}/notes.yaml"])
    reply = last(ledger, number)
    assert (reply.event.event_kind, reply.event.asked_by.actor_class) == ("repository-made", "runner")
    assert sorted(reply.made.files) == ["README.md", "index.html"]
    assert "run r-0001-01" in ledger.read(reply.made.repository, "README.md").decode()
    # The same file again changes nothing; one that is not readable is refused by name.
    board.pushed(repository, "refs/heads/main", commit, [f"{ASKED}/notes.yaml"])
    assert last(ledger, number).event.event_kind == "repository-made"
    commit = ledger.runner_writes(repository, {f"{ASKED}/second.yaml": "not a mapping"})
    board.pushed(repository, "refs/heads/main", commit, [f"{ASKED}/second.yaml"])
    assert refused(ledger, number) == ["repository.not-said"]


def test_cat_writes_a_draft_kit_in_its_notebook_and_only_its_own_runs_carry_it() -> None:
    body = ("## How to do this work\n\n" + "Read the group's own pages before the open web. " * 10)
    world = World(
        drafts("venom-literature", "How this group reads the venom literature.", body),
        calls("find_kits"),
        "I wrote a draft kit.",
        notebook=True)
    world.cat.channel = CHANNEL
    world.says("U0000000ANA", f"<@{world.slack.own_id()}> write down how we do venom literature")
    history = world.cat.store.thread(f"slack:{CHANNEL}:1765300001.000001").history
    wrote, found = (json.loads(one.text) for one in history if one.kind == "result")
    assert wrote["kit"] == "venom-literature" and wrote["where"].endswith("kits/venom-literature")
    assert found["kits"][0]["your_own_draft"] is True
    # It is in the notebook, in the form of a kit, and says it is a draft.
    text = world.ledger.read(f"{ORG}/cat-notebook", "kits/venom-literature/SKILL.md").decode()
    assert text.startswith("---\nname: venom-literature") and "a draft cat wrote" in text

    # A Brief of a person's may not name it; one cat wrote by itself may.
    ledger, board = world.ledger, world.board
    number = ledger.opens("A question", "Please.")
    board.input(number)
    kit = [{"name": "venom-literature", "repository": f"{ORG}/cat-notebook"}]
    say(ledger, board, number, ask("file_brief", brief=brief(number, kits=kit)))
    assert refused(ledger, number) == ["brief.kit-is-cats-draft"]
    own = {"actor_class": "cat", "account": CAT}
    say(ledger, board, number, ask("file_brief", brief=brief(number, kits=kit, written_by=own)), author=CAT)
    assert view(ledger, number).state == "briefed"
    say(ledger, board, number, "/go")
    # The run carries it, placed in the request's repository like any kit.
    run = view(ledger, number).run_id
    envelope = yaml.safe_load(ledger.read(board.repository(number), f"brief/{run}/envelope.yaml"))
    assert [one["name"] for one in envelope["kits"]] == ["venom-literature"]
    assert ledger.read(board.repository(number), f"brief/{run}/kits/venom-literature/SKILL.md") is not None
    assert push_status and push_result and markers and CONTRACT_VERSION and ANA
