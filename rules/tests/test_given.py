"""What is given with a request: read where it was put, checked, copied into
the request's repository, and vouched for from the issue."""
from __future__ import annotations

import yaml
from catcore.contracts import model, validate
from catcore.rules import given
from catcore.rules.view import incident_of

from .board import ORG, OWN, MemoryLedger, ask, brief, place, request, sha
from .drive import EXAMPLES, SETTINGS, make, say, to, view
from .test_containment import PLANTED, the_incident, written

SETTINGS_DIRECTIVE = EXAMPLES / "hazard-directive.yaml"
TEXT = "Find what is known of crotamine and the Kv1.3 channel.\n"


def file_with(ledger: MemoryLedger, board, *files: dict) -> int:
    number = ledger.opens("Carry out the crotamine brief", ask("submit_request", request=request(files=list(files))))
    board.input(number)
    return number


def test_a_request_filed_with_a_file_has_it_copied_and_named_in_the_reply() -> None:
    ledger, board = make()
    number = file_with(ledger, board, place(ledger, "brief.md", TEXT, origin="https://example.org/doc/1",
                                            origin_version="rev-7"))
    after = view(ledger, number)
    repository = board.repository(number)
    assert after.state == "filed"
    assert (after.kept.repository, [one.path for one in after.kept.files]) == (repository, ["request/brief.md"])
    one = after.kept.files[0]
    assert (one.sha256, one.bytes, one.origin, one.origin_version) == (sha(TEXT), len(TEXT), "https://example.org/doc/1",
                                                                      "rev-7")
    # The copy is in the request's repository, at the commit the reply names.
    assert ledger.read(repository, "request/brief.md", after.kept.commit) == TEXT.encode()
    comment, reply = after.replies[-1]
    assert reply.event.event_kind == "request-filed" and validate(reply.model_dump(mode="json"), kind="Reply").ok
    assert f"https://github.com/{repository}/blob/{after.kept.commit}/request/brief.md" in comment.body
    assert "from https://example.org/doc/1 at `rev-7`" in comment.body


def test_a_request_with_no_file_has_no_repository_until_it_launches() -> None:
    ledger, board, number = to("briefed")
    assert view(ledger, number).kept is None and not ledger.repository_exists(board.repository(number))


def test_what_is_not_as_named_is_refused_and_nothing_is_kept_or_filed() -> None:
    for change, check in (
        ({"sha256": "0" * 64}, "files.differs"),
        ({"path": "given/another.md"}, "files.not-found"),
        ({"commit": "f" * 40}, "files.not-found"),
        ({"repository": "elsewhere/plans"}, "files.elsewhere"),
        ({"repository": f"{ORG}/no-such-repository"}, "files.not-found"),
    ):
        ledger, board = make()
        number = file_with(ledger, board, {**place(ledger, "brief.md", TEXT), **change})
        after = view(ledger, number)
        last = after.replies[-1][1]
        assert (after.state, last.enacted, [c.name for c in last.failed_checks]) == (None, False, [check]), change
        assert [c.where for c in last.failed_checks] == ["files[0]"]
        assert not ledger.repository_exists(board.repository(number))


def test_a_gift_past_the_set_size_is_refused_unread() -> None:
    ledger, board = make()
    board.settings = SETTINGS.model_copy(update={"limits": SETTINGS.limits.model_copy(update={"given_max_bytes": 40})})
    read: list[str] = []
    really = ledger.read
    ledger.read = lambda repository, path, ref=None: (read.append(path), really(repository, path, ref))[1]  # type: ignore[method-assign]
    ledger.size = lambda repository, path, ref=None: len(really(repository, path, ref))  # type: ignore[method-assign]
    number = file_with(ledger, board, place(ledger, "small.md", "A few words.\n"), place(ledger, "large.md", "x" * 60))
    last = view(ledger, number).replies[-1][1]
    assert [(c.name, c.where) for c in last.failed_checks] == [("files.too-large", "files[1]")]
    assert "given/large.md" not in read and not ledger.repository_exists(board.repository(number))


def test_more_files_than_a_request_may_hold_are_refused() -> None:
    ledger, board = make()
    files = [place(ledger, f"part-{n}.md", f"Part {n}.\n") for n in range(given.MAX_FILES + 1)]
    number = file_with(ledger, board, *files)
    assert [c.name for c in view(ledger, number).replies[-1][1].failed_checks] == ["files.too-many"]


def test_a_file_that_is_not_text_is_kept_only_with_its_text() -> None:
    picture = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    ledger, board = make()
    number = file_with(ledger, board, place(ledger, "figure.png", picture))
    assert [c.name for c in view(ledger, number).replies[-1][1].failed_checks] == ["files.unreadable-without-text"]

    ledger, board = make()
    number = file_with(ledger, board, place(ledger, "figure.png", picture),
                       place(ledger, "figure.txt", "A plot of current against voltage.\n", text_of="figure.png"))
    after = view(ledger, number)
    assert after.state == "filed" and [(one.name, one.text_of) for one in after.kept.files] == [
        ("figure.png", None), ("figure.txt", "figure.png")]
    # Byte for byte.
    assert ledger.read(board.repository(number), "request/figure.png", after.kept.commit) == picture


def test_a_given_file_that_matches_a_hazard_check_is_contained_and_never_copied() -> None:
    ledger, board = make()
    number = file_with(ledger, board, place(ledger, "brief.md", f"{TEXT}\n{PLANTED}\n"))
    after = view(ledger, number)
    assert after.state is None and after.contained and not ledger.repository_exists(board.repository(number))
    incident = incident_of(ledger.issue(the_incident(ledger)), OWN)
    assert (incident.reason, incident.checks, incident.item.item_kind) == ("hazard-check", ["identity.date-of-birth"],
                                                                         "issue")
    assert not any("1901" in text for text in written(ledger))
    # A person says it is not hazardous: the request is filed, and the file kept.
    say(ledger, board, the_incident(ledger), "/dismiss", "a-maintainer")
    after = view(ledger, number)
    assert after.state == "filed" and [one.name for one in after.kept.files] == ["brief.md"]


def test_an_installations_directive_is_read_against_what_is_given() -> None:
    directive = model.HazardDirective.model_validate(
        yaml.safe_load((SETTINGS_DIRECTIVE).read_text()))
    asked: list[dict] = []
    ledger, board = make(directive=directive,
                         directive_holds=lambda wording, texts: (asked.append(dict(texts)), "cohort" in "".join(texts.values()))[1])
    held = file_with(ledger, board, place(ledger, "brief.md", "Rows of the cohort table, one a participant.\n"))
    assert view(ledger, held).contained and not ledger.repository_exists(board.repository(held))
    assert any("brief.md" in texts for texts in asked)
    kept = file_with(ledger, board, place(ledger, "plan.md", TEXT))
    assert view(ledger, kept).state == "filed" and view(ledger, kept).kept is not None


def test_files_given_later_are_kept_beside_the_first_and_take_the_place_of_a_namesake() -> None:
    ledger, board = make()
    number = file_with(ledger, board, place(ledger, "brief.md", TEXT), place(ledger, "notes.md", "First notes.\n"))
    first = view(ledger, number).kept
    say(ledger, board, number, ask("give_files", files=[place(ledger, "brief.md", TEXT + "And the Kv1.1 channel.\n"),
                                                         place(ledger, "table.csv", "a,b\n1,2\n")]))
    after = view(ledger, number)
    last = after.replies[-1][1]
    assert (last.event.event_kind, last.operation, after.state) == ("files-kept", "give_files", "filed")
    assert {one.name: one.sha256 for one in after.kept.files} == {
        "notes.md": sha("First notes.\n"), "brief.md": sha(TEXT + "And the Kv1.1 channel.\n"),
        "table.csv": sha("a,b\n1,2\n")}
    assert after.kept.commit != first.commit
    # The first copy is still what the first reply names.
    assert ledger.read(first.repository, "request/brief.md", first.commit) == TEXT.encode()
    for one in after.kept.files:
        assert sha(ledger.read(after.kept.repository, one.path, after.kept.commit)) == one.sha256


def test_the_same_files_given_again_make_no_new_commit() -> None:
    ledger, board = make()
    file = place(ledger, "brief.md", TEXT)
    number = file_with(ledger, board, file)
    first = view(ledger, number).kept
    say(ledger, board, number, ask("give_files", files=[file]))
    assert view(ledger, number).kept == first


def test_files_are_not_given_while_a_run_is_in_progress_or_in_plain_words() -> None:
    ledger, board, number = to("running")
    say(ledger, board, number, ask("give_files", files=[place(ledger)]))
    last = view(ledger, number).replies[-1][1]
    assert (last.enacted, [c.name for c in last.failed_checks]) == (False, ["files.run-in-progress"])
    assert view(ledger, number).kept is None


def test_a_launch_gives_the_runner_what_was_kept_and_the_pin_vouches_for_it() -> None:
    ledger, board = make()
    number = file_with(ledger, board, place(ledger, "brief.md", TEXT))
    say(ledger, board, number, ask("file_brief", brief=brief(number)))
    say(ledger, board, number, "/go")
    after = view(ledger, number)
    repository, run_id = board.repository(number), after.run_id
    envelope = model.LaunchEnvelope.model_validate(yaml.safe_load(ledger.read(repository, f"brief/{run_id}/envelope.yaml")))
    assert validate(envelope.model_dump(mode="json"), kind="LaunchEnvelope").ok
    assert [(one.path, one.sha256) for one in envelope.given] == [("request/brief.md", sha(TEXT))]
    pinned = {one.path: one.sha256 for one in after.launch_pin.files}
    assert pinned["request/brief.md"] == sha(TEXT)
    assert ledger.read(repository, "request/brief.md", after.launch_pin.commit) == TEXT.encode()


def test_a_kept_file_changed_in_the_repository_is_put_back_at_launch() -> None:
    ledger, board = make()
    number = file_with(ledger, board, place(ledger, "brief.md", TEXT))
    say(ledger, board, number, ask("file_brief", brief=brief(number)))
    ledger.runner_writes(board.repository(number), {"request/brief.md": "Do something else.\n"})
    say(ledger, board, number, "/go")
    after = view(ledger, number)
    assert after.state == "launching"
    assert ledger.read(board.repository(number), "request/brief.md", after.launch_pin.commit) == TEXT.encode()


def test_a_kept_file_that_is_lost_stops_the_launch() -> None:
    ledger, board = make()
    number = file_with(ledger, board, place(ledger, "brief.md", TEXT))
    say(ledger, board, number, ask("file_brief", brief=brief(number)))
    repository = board.repository(number)
    kept = view(ledger, number).kept
    ledger.runner_writes(repository, {"request/brief.md": "Do something else.\n"})
    del ledger.repos[repository].commits[kept.commit]
    say(ledger, board, number, "/go")
    after = view(ledger, number)
    assert after.state == "briefed" and [c.name for c in after.replies[-1][1].failed_checks] == ["launch.given-files-lost"]
    # Given again, it launches.
    say(ledger, board, number, ask("give_files", files=[place(ledger, "brief.md", TEXT)]))
    say(ledger, board, number, "/go")
    assert view(ledger, number).state == "launching"


def test_every_refusal_about_files_has_its_sentence() -> None:
    from catcore.rules import replies

    for check in ("files.missing", "files.not-asked-this-way", "files.name-repeated", "files.text-of-nothing",
                  "files.too-many", "files.elsewhere", "files.not-found", "files.differs", "files.too-large",
                  "files.unreadable-without-text", "files.run-in-progress", "launch.given-files-lost"):
        assert replies.REFUSALS[check]


def test_a_removal_of_what_gave_files_says_their_copies_are_left_for_a_person() -> None:
    ledger, board = make()
    number = file_with(ledger, board, place(ledger, "brief.md", TEXT))
    say(ledger, board, number, ask("report_hazard", reason="The brief names a participant."), "a-maintainer")
    say(ledger, board, the_incident(ledger), "/remove", "a-maintainer")
    removed = view(ledger, the_incident(ledger)).replies[-1]
    assert "given-files" in removed[1].removal.left_for_a_person
    assert "under `request/` in its repository" in removed[0].body
    # A comment that gave nothing leaves no such thing.
    ledger, board, other = to("filed")
    said = ledger.says(other, "Something a person should not have written here.", "a-colleague")
    say(ledger, board, other, ask("report_hazard", item=said.node_id), "a-maintainer")
    say(ledger, board, the_incident(ledger), "/remove", "a-maintainer")
    assert "given-files" not in view(ledger, the_incident(ledger)).replies[-1][1].removal.left_for_a_person
