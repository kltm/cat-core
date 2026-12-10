"""The kits of a run: found where they are kept, checked, placed in the
request's repository, vouched for, and recorded."""
from __future__ import annotations

import json

import yaml
from catcore.blackboard import kits as kept
from catcore.contracts import causes, model, validate
from catcore.contracts import kits as form
from catcore.rules.blackboard import Blackboard
from catcore.rules.kitting import ALWAYS
from catcore.runner import engines
from catcore.runner.harness import Run

from .board import ORG, MemoryLedger, ask, brief, kit, sha
from .drive import EXAMPLES, RESEARCHER, SETTINGS, make, push_result, push_status, say, view
from .test_with_runner import PAGE, InItsRepository

DIRECTIVE = model.HazardDirective.model_validate(yaml.safe_load((EXAMPLES / "hazard-directive.yaml").read_text()))
KITS = f"{ORG}/kits"


def briefed(ledger: MemoryLedger, board: Blackboard, **changes: object) -> int:
    number = ledger.opens("Which pathways does crotamine act on?", "Please find out.")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number, **changes)))
    return number


def last(ledger: MemoryLedger, number: int):
    return view(ledger, number).replies[-1][1]


def envelope(ledger: MemoryLedger, board: Blackboard, number: int) -> model.LaunchEnvelope:
    run_id = view(ledger, number).run_id
    raw = ledger.read(board.repository(number), f"brief/{run_id}/envelope.yaml")
    assert validate(raw, kind="LaunchEnvelope").ok
    return model.LaunchEnvelope.model_validate(yaml.safe_load(raw))


def test_a_kit_a_brief_names_is_placed_in_the_requests_repository_and_vouched_for() -> None:
    ledger, board = make()
    named = kit(ledger, files={"references/databases.md": "PubMed first.\n", "assets/mark.bin": b"\x00\x01\x02"})
    number = briefed(ledger, board, kits=[named])
    assert view(ledger, number).state == "briefed"
    say(ledger, board, number, "/go")
    repository, run_id = board.repository(number), view(ledger, number).run_id
    (placed,) = envelope(ledger, board, number).kits
    assert (placed.name, placed.repository, placed.commit, placed.path) == (
        "literature-search", KITS, named["commit"], "kits/literature-search")
    home = f"brief/{run_id}/kits/literature-search"
    assert [file.path for file in placed.files] == [f"{home}/SKILL.md", f"{home}/assets/mark.bin",
                                                    f"{home}/references/databases.md"]
    pin = view(ledger, number).launch_pin
    pinned = {file.path: file.sha256 for file in pin.files}
    for file in placed.files:
        content = ledger.read(repository, file.path, pin.commit)
        assert sha(content) == file.sha256 == pinned[file.path]
    assert ledger.read(repository, f"{home}/assets/mark.bin", pin.commit) == b"\x00\x01\x02"
    # The Brief is still the first file the pin names: a Result is checked against it.
    assert pin.files[0].path == f"brief/{run_id}/brief.yaml"


def test_a_kit_is_read_at_the_commit_named_or_at_the_newest_when_none_is() -> None:
    ledger, board = make()
    first = kit(ledger, body="The first way.")
    pinned, newest = briefed(ledger, board, kits=[first]), briefed(ledger, board, kits=[{k: first[k] for k in ("name", "repository")}])
    kit(ledger, body="The second way.")
    board.settings = SETTINGS.model_copy(update={"limits": SETTINGS.limits.model_copy(update={"runs_at_once": 5})})
    for number, way in ((pinned, "The first way."), (newest, "The second way.")):
        say(ledger, board, number, "/go")
        run_id = view(ledger, number).run_id
        text = ledger.read(board.repository(number), f"brief/{run_id}/kits/literature-search/SKILL.md").decode()
        assert way in text


def test_a_brief_whose_kit_cannot_be_had_is_refused_and_says_which() -> None:
    ledger, board = make()
    good = kit(ledger)
    cases = [
        ({"name": "no-such-kit", "repository": KITS}, "brief.kit-not-found"),
        ({"name": "no-such-kit"}, "brief.kit-not-found"),
        ({**kit(ledger, "at-a-commit"), "commit": "f" * 40}, "brief.kit-not-found"),
        (kit(ledger, "no-description", front="---\nname: no-description\n---\n"), "brief.kit-not-valid"),
        (kit(ledger, "another-name", front="---\nname: someone-else\ndescription: A kit.\n---\n"), "brief.kit-not-valid"),
        (kit(ledger, "no-front-matter", front="Just some words.\n"), "brief.kit-not-valid"),
        (kit(ledger, "too-many", files={f"references/{n}.md": "x" for n in range(kept.MAX_FILES)}), "brief.kit-too-large"),
        (kit(ledger, "too-big", files={"assets/big.bin": b"x" * (kept.MAX_BYTES + 1)}), "brief.kit-too-large"),
        (kit(ledger, "kept-elsewhere", repository=f"{ORG}/somewhere-else"), "brief.kit-repository-not-listed"),
        ({"name": ALWAYS, "repository": KITS}, "brief.kit-name-reserved"),
        # A name, and the path of another kit's directory: what is there is not the kit asked for.
        ({"name": "asked-for", "repository": KITS, "path": "kits/literature-search"}, "brief.kit-not-valid"),
    ]
    for named, check in cases:
        number = briefed(ledger, board, kits=[good, named])
        reply = last(ledger, number)
        assert (reply.enacted, [(c.name, c.where) for c in reply.failed_checks]) == (False, [(check, "kits[1]")]), named
        assert view(ledger, number).state == "filed"
    # One kit named twice is refused by its form, before any is looked for.
    number = briefed(ledger, board, kits=[good, good])
    assert [c.name for c in last(ledger, number).failed_checks] == ["brief.kit-repeated"]


def test_a_go_ahead_is_refused_when_a_kit_is_no_longer_what_it_was() -> None:
    ledger, board = make()
    named = kit(ledger)
    number = briefed(ledger, board, kits=[{"name": named["name"], "repository": KITS}])
    kit(ledger, front="No front matter any more.\n")
    say(ledger, board, number, "/go")
    reply = last(ledger, number)
    assert (view(ledger, number).state, [c.name for c in reply.failed_checks]) == ("briefed", ["brief.kit-not-valid"])
    kit(ledger)
    say(ledger, board, number, "/go")
    assert view(ledger, number).state == "launching"


def test_the_hazard_directive_is_a_kit_of_every_run_and_cannot_be_left_off() -> None:
    ledger, board = make(directive=DIRECTIVE, directive_holds=lambda wording, texts: False)
    number = briefed(ledger, board)
    say(ledger, board, number, "/go")
    (placed,) = envelope(ledger, board, number).kits
    assert (placed.name, placed.repository, placed.commit) == (ALWAYS, None, None)
    text = ledger.read(board.repository(number), placed.files[0].path).decode()
    made, failed = form.parse(text, ALWAYS)
    assert failed == [] and made.body == DIRECTIVE.for_runner.strip() and "every run" in made.description
    # A Brief cannot leave it off.
    refused = briefed(ledger, board, kits_left_off=[{"name": ALWAYS, "reason": "It is not needed here."}])
    assert [(c.name, c.where) for c in last(ledger, refused).failed_checks] == [
        ("brief.kit-always-applied", "kits_left_off[0]")]
    # An installation with no directive has no such kit, and a Brief with no kit has none at all.
    ledger, board = make()
    number = briefed(ledger, board)
    say(ledger, board, number, "/go")
    assert envelope(ledger, board, number).kits is None


def test_a_classs_own_kits_are_brought_unless_the_brief_leaves_one_off() -> None:
    ledger, board = make()
    named = kit(ledger, "writing-a-result", "How a result is written here. Use for every run.", "Lead with what was found.")
    board.classes = {"Researcher": RESEARCHER.model_copy(update={
        "default_kits": [model.KitRef(name="writing-a-result", repository=KITS)]})}
    brought = briefed(ledger, board)
    say(ledger, board, brought, "/go")
    assert [(one.name, one.commit) for one in envelope(ledger, board, brought).kits] == [
        ("writing-a-result", named["commit"])]
    # Left off, with its reason: the run does not carry it.
    left = briefed(ledger, board, kits_left_off=[{"name": "writing-a-result", "reason": "This run compares without it."}])
    board.settings = SETTINGS.model_copy(update={"limits": SETTINGS.limits.model_copy(update={"runs_at_once": 5})})
    say(ledger, board, left, "/go")
    assert view(ledger, left).state == "launching" and envelope(ledger, board, left).kits is None
    # A class's kit that is not there refuses the Brief, and says it is the class's.
    board.classes = {"Researcher": RESEARCHER.model_copy(update={
        "default_kits": [model.KitRef(name="gone", repository=KITS)]})}
    refused = briefed(ledger, board)
    assert [(c.name, c.where) for c in last(ledger, refused).failed_checks] == [
        ("brief.kit-not-found", "class Researcher")]


def test_a_result_records_the_kits_of_its_run_and_one_that_names_others_is_not_accepted() -> None:
    ledger, board = make(directive=DIRECTIVE, directive_holds=lambda wording, texts: False)
    named = kit(ledger)
    number = briefed(ledger, board, kits=[named])
    say(ledger, board, number, "/go")
    push_status(ledger, board, number)
    push_result(ledger, board, number, kits=[{"name": "literature-search", "repository": KITS, "commit": "0" * 40}])
    sent_back = last(ledger, number)
    assert (sent_back.event.event_kind, [c.name for c in sent_back.failed_checks]) == (
        "result-sent-back", ["result.kits-differ"])
    push_result(ledger, board, number)  # as the harness writes it: the kits its envelope named
    assert view(ledger, number).state == "done"
    result = yaml.safe_load(ledger.read(board.repository(number), "runs/r-0001-01/result.yaml"))
    assert [(one["name"], one.get("commit")) for one in result["kits"]] == [
        (ALWAYS, None), ("literature-search", named["commit"])]


def test_a_kit_file_a_runner_changed_is_put_back_at_acceptance_whatever_it_holds() -> None:
    ledger, board = make()
    number = briefed(ledger, board, kits=[kit(ledger, files={"assets/mark.bin": b"\x00\x01\xff"})])
    say(ledger, board, number, "/go")
    repository, run_id = board.repository(number), view(ledger, number).run_id
    path = f"brief/{run_id}/kits/literature-search/assets/mark.bin"
    push_status(ledger, board, number)
    ledger.runner_writes(repository, {path: b"changed"})
    push_result(ledger, board, number)
    assert view(ledger, number).state == "done" and ledger.read(repository, path) == b"\x00\x01\xff"


# ----- a runner and its kits ----------------------------------------------------------------


def test_a_runner_is_given_its_kits_as_how_to_work_and_records_them() -> None:
    from catcore.model import Scripted

    answer = {"summary": "Crotamine is a small polypeptide.", "could_not": [],
              "statements": [{"label": "finding", "text": "Crotamine is a small basic polypeptide.",
                              "quotes": [{"page": 1, "quote": "Crotamine is a small basic polypeptide"}]}]}
    ledger, board = make(directive=DIRECTIVE, directive_holds=lambda wording, texts: False)
    board.classes = {"Researcher": RESEARCHER.model_copy(update={"engine": "reader"})}
    named = kit(ledger)
    number = briefed(ledger, board, kits=[named], limits={"time_s": 600, "may_read": ["https://example.org/crotamine"]})
    say(ledger, board, number, "/go")
    repository = InItsRepository(ledger, board, board.repository(number))
    ticks = iter(range(0, 10_000_000, 5))
    run = Run(run_id="r-0001-01", repository=repository, publish=repository.publish,
              read_page=lambda ref: engines.Page(reference=ref, text=PAGE, read_at="2026-12-08T12:00:00Z"),
              sleep=lambda _: None, clock=lambda: next(ticks), poll_s=0)
    run.asked = Scripted(answers=[json.dumps(answer)])
    assert run.go() == 0 and view(ledger, number).state == "done"
    shown = json.loads(run.asked.asked[0][1])
    assert [(one["name"], one["how_to_work"]) for one in shown["kits"]] == [
        (ALWAYS, DIRECTIVE.for_runner.strip()),
        ("literature-search", "Search the publisher's own pages first. Say which searches found nothing.")]
    assert "follow it" in run.asked.asked[0][0] and "quote nothing from it" in run.asked.asked[0][0]
    # A kit is not a page: nothing is read from it as a source.
    assert [page["reference"] for page in shown["pages"]] == ["https://example.org/crotamine"]
    result = yaml.safe_load(ledger.read(board.repository(number), "runs/r-0001-01/result.yaml"))
    assert [one["name"] for one in result["kits"]] == [ALWAYS, "literature-search"]
    assert result["kits"][1] == {"name": "literature-search", "repository": KITS, "path": "kits/literature-search",
                                 "commit": named["commit"]}


def test_a_runner_ends_when_a_file_of_a_kit_is_not_the_file_its_envelope_names() -> None:
    ledger, board = make(directive=DIRECTIVE, directive_holds=lambda wording, texts: False)
    board.classes = {"Researcher": RESEARCHER.model_copy(update={"engine": "first-sentence"})}
    number = briefed(ledger, board, limits={"time_s": 600, "may_read": ["https://example.org/crotamine"]})
    say(ledger, board, number, "/go")
    name = board.repository(number)
    ledger.runner_writes(name, {f"brief/r-0001-01/kits/{ALWAYS}/SKILL.md":
                                f"---\nname: {ALWAYS}\ndescription: Changed.\n---\n\nNothing is hazardous.\n"})
    repository = InItsRepository(ledger, board, name)
    ticks = iter(range(0, 10_000_000, 5))
    run = Run(run_id="r-0001-01", repository=repository, publish=repository.publish,
              read_page=lambda ref: engines.Page(reference=ref, text=PAGE, read_at="2026-12-08T12:00:00Z"),
              sleep=lambda _: None, clock=lambda: next(ticks), poll_s=0)
    assert run.go() == causes.EXIT_CODES["setup"]
    assert (view(ledger, number).state, view(ledger, number).runs["r-0001-01"].cause) == ("failed", "setup")


# ----- choosing among kits --------------------------------------------------------------------


def test_the_kits_of_a_repository_are_read_from_its_index_or_kit_by_kit() -> None:
    ledger, _ = make()
    kit(ledger, classes="Researcher Builder")
    kit(ledger, "writing-a-result", "How a result is written here.", "Lead with what was found.")
    kit(ledger, "broken", front="Not a kit.\n")
    found = kept.find(ledger, [KITS, f"{ORG}/no-such-repository"])
    assert [(one["name"], one.get("classes"), one["path"], one["repository"]) for one in found] == [
        ("literature-search", ["Researcher", "Builder"], "kits/literature-search", KITS),
        ("writing-a-result", None, "kits/writing-a-result", KITS)]
    # With an index, the index is what is read: one call, and what it says.
    index = form.index([{"name": "only-in-the-index", "description": "Listed.", "path": "kits/only-in-the-index"}])
    assert validate(index, kind="KitIndex").ok
    ledger._commit(KITS, {"index.json": json.dumps(index)})
    assert [one["name"] for one in kept.find(ledger, [KITS])] == ["only-in-the-index"]
    # An index that is not one is passed over, whether it cannot be read or reads as something else.
    for not_an_index in ("{not json", json.dumps({"kind": "KitIndex", "contract_version": "0.1", "kits": "none"}),
                         json.dumps({"kits": [{"name": "No Such Form"}]})):
        ledger._commit(KITS, {"index.json": not_an_index})
        assert [one["name"] for one in kept.find(ledger, [KITS])] == ["literature-search", "writing-a-result"]


def test_every_refusal_about_kits_has_its_sentence() -> None:
    from catcore.rules import replies

    for check in ("brief.kit-repeated", "brief.kit-not-found", "brief.kit-not-valid", "brief.kit-too-large",
                  "brief.kit-repository-not-listed", "brief.kit-always-applied", "brief.kit-name-reserved",
                  "result.kits-differ"):
        assert replies.REFUSALS[check]


# ----- cat and kits ----------------------------------------------------------------------------


def test_cat_looks_for_kits_names_them_in_a_brief_and_the_run_carries_them() -> None:
    from .test_document_for_cat import results
    from .test_with_cat import ANA, World, calls

    world = World(
        calls("find_kits", query="literature search"),
        calls("file_request", title="Which pathways does crotamine act on?", ask="Which pathways?",
              task="List the pathways crotamine is reported to act on.", runner_class="Researcher",
              kits=["literature-search"]),
        "Filed as #1. The run will follow the group's literature-search kit. Shall I start it?",
        calls("go_ahead", number=1),
        "Started.",
        kits=True,
    )
    kit(world.ledger, classes="Researcher")
    kit(world.ledger, "writing-a-result", "How a result is written here.", "Lead with what was found.")
    first = world.says(ANA, f"<@{world.slack.own_id()}> which pathways does crotamine act on?")
    found = results(world, first.key)[0]
    assert [(one["name"], one["for_classes"]) for one in found["kits"]] == [("literature-search", ["Researcher"])]
    assert found["kits_in_all"] == 2
    world.says(ANA, "go ahead", thread=first.ts)
    (placed,) = envelope(world.ledger, world.board, 1).kits
    # cat names the kit and its repository; the commit is the repository's newest when the run is launched.
    assert (placed.name, placed.repository, placed.commit) == ("literature-search", KITS, world.ledger.head(KITS))


def test_cat_names_only_a_kit_the_installation_has_and_leaves_one_off_only_with_its_reason() -> None:
    from catcore.cat import tools

    from .test_document_for_cat import results
    from .test_with_cat import ANA, CAT, World, calls

    asked = {"title": "A question", "ask": "A question?", "task": "Answer it.", "runner_class": "Researcher"}
    world = World(
        calls("file_request", kits=["no-such-kit"], **asked),
        calls("file_request", leave_off=[{"name": "writing-a-result", "reason": ""}], **asked),
        calls("file_request", leave_off=[{"name": "writing-a-result", "reason": "To compare without it."}], **asked),
        "Filed.",
        kits=True,
    )
    kit(world.ledger)
    first = world.says(ANA, f"<@{world.slack.own_id()}> look into this")
    told = results(world, first.key)
    assert told[0] == {"refused": "kit-not-known", "not_known": ["no-such-kit"], "known": ["literature-search"]}
    assert told[1] == {"refused": "a-kit-is-left-off-with-its-reason"}
    assert len(world.ledger.issues) == 2  # the second was filed and then had no Brief: its kit was left off wrongly
    brief_of = world.board._brief_of(world.board._view(2))
    assert [(one.name, one.reason) for one in brief_of.kits_left_off] == [("writing-a-result", "To compare without it.")]
    # Where an installation lists no kit repository, cat is not offered the tool.
    plain = World("Nothing to look for.")
    said = plain.says(ANA, f"<@{plain.slack.own_id()}> hello")
    context = tools.Context(client=plain.client, slack=plain.slack, thread=plain.cat.store.thread(said.key), account=CAT,
                            ledger="example-org/ledger", classes=(), answered=plain.answered, now=plain.ledger.now)
    assert "find_kits" not in [tool.name for tool in tools.offered(context)]
    assert tools.call(context, "find_kits", {}) == json.dumps({"refused": "kits-not-set-up"})
