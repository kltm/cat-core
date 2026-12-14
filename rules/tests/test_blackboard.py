"""The blackboard's handling of inputs, beyond the state table's cells."""
from __future__ import annotations

from dataclasses import replace

from catcore.contracts import markers, validate
from catcore.rules.view import reply_of

from .board import OWN, ask, brief
from .drive import RESEARCHER, SETTINGS, make, push_result, push_status, say, to, view


def test_every_reply_carries_a_valid_marker_and_reads_for_a_person() -> None:
    ledger, board, number = to("done")
    own = [c for c in ledger.issue(number).comments if c.author == OWN]
    # Four, where it was six before progress left the comments (step 5): the
    # launch handed to its runtime and the run's report that it started are
    # in the blackboard's own copy, which holds all six.
    assert len(own) == 4
    assert len(board.trail.replies(number)) == 6
    for comment in own:
        assert validate(markers.find(markers.REPLY, comment.body), kind="Reply").ok
        assert markers.without(comment.body).startswith("**")


def test_an_input_is_handled_once() -> None:
    ledger, board, number = to("briefed")
    go = ledger.says(number, "/go")
    board.input(number, go.node_id)
    board.input(number, go.node_id)
    board.input(number)
    assert view(ledger, number).launches == 1 and len(ledger.dispatches) == 1


def test_a_marker_in_anyone_elses_comment_is_not_a_reply() -> None:
    ledger, _board, number = to("briefed")
    forged = [c for c in ledger.issue(number).comments if c.author == OWN][-1].body.replace("briefed", "done")
    ledger.says(number, forged, author="a-researcher")
    assert view(ledger, number).state == "briefed"
    assert reply_of(ledger.issue(number).comments[-1], OWN) is None


def test_a_command_inside_a_quotation_or_a_code_block_is_not_one() -> None:
    ledger, board, number = to("briefed")
    say(ledger, board, number, "> /go\n\nShould we?")
    say(ledger, board, number, "```\n/go\n```")
    assert view(ledger, number).state == "briefed"
    say(ledger, board, number, "Yes.\n\n`/go`")
    assert view(ledger, number).state == "launching"


def test_an_input_last_edited_by_someone_else_is_not_enacted() -> None:
    ledger, board, number = to("briefed")
    go = ledger.says(number, "/go")
    issue = ledger.issue(number)
    edited = replace(go, edited_by_another="someone-else")
    ledger.issues[number] = replace(issue, comments=(*issue.comments[:-1], edited))
    board.input(number, go.node_id)
    after = view(ledger, number)
    last = after.replies[-1][1]
    assert after.state == "briefed" and not last.enacted
    assert [c.name for c in last.failed_checks] == ["input.edited-by-another"]


def test_a_brief_that_fails_its_checks_is_refused_with_their_names() -> None:
    ledger, board, number = to("filed")
    say(ledger, board, number, ask("file_brief", brief=brief(number, runner_class="Wizard", latitude="open")))
    last = view(ledger, number).replies[-1][1]
    assert not last.enacted and last.event.event_kind == "brief-refused"
    assert [c.name for c in last.failed_checks] == ["brief.class-not-known"]
    say(ledger, board, number, ask("file_brief", brief=brief(number + 1)))
    assert view(ledger, number).replies[-1][1].failed_checks[0].name == "brief.for-another-request"
    say(ledger, board, number, ask("file_brief"))
    assert view(ledger, number).replies[-1][1].failed_checks[0].name == "brief.missing"
    assert view(ledger, number).state == "filed"


def test_a_request_with_identity_data_is_not_filed_and_the_value_is_not_repeated() -> None:
    ledger, board = make()
    number = ledger.opens("A question", "The participant's date of birth: 1901-01-01.")
    board.input(number)
    after = view(ledger, number)
    assert after.state is None and after.contained
    assert after.replies[-1][1].incident.checks == ["identity.date-of-birth"]
    written = [c.body for c in ledger.issue(number).comments] + [
        i.title + i.body for i in ledger.issues.values() if i.author == OWN
    ]
    assert written and not any("1901" in text for text in written)


def test_no_more_runs_at_once_than_the_settings_allow_and_a_go_ahead_past_that_is_kept() -> None:
    ledger, board = make()
    numbers = []
    for _ in range(SETTINGS.limits.runs_at_once + 1):
        number = ledger.opens("A question")
        board.input(number)
        say(ledger, board, number, ask("file_brief", brief=brief(number)))
        say(ledger, board, number, "/go", "a-colleague")
        numbers.append(number)
    first, last = numbers[0], numbers[-1]
    assert [view(ledger, n).state for n in numbers] == ["launching"] * SETTINGS.limits.runs_at_once + ["briefed"]
    # The go-ahead past the limit is not refused: it is kept, and the issue says what happens next.
    held = view(ledger, last).replies[-1][1]
    assert (held.event.event_kind, held.enacted, held.waits_for_room, held.failed_checks) == (
        "launch-held", True, True, None)
    assert "held" in ledger.issue(last).labels and ledger.held() == [last]
    assert "nothing more is needed from anyone" in ledger.issue(last).comments[-1].body
    # The timer finds no room yet, and leaves it as it is.
    board.tick()
    assert view(ledger, last).launches == 0
    # One of the runs ends: the kept go-ahead is enacted at once, for the person who gave it.
    push_status(ledger, board, first)
    push_result(ledger, board, first)
    after = view(ledger, last)
    assert (after.state, after.launches, after.held) == ("launching", 1, None)
    launched = next(reply for _, reply in after.replies if reply.event.event_kind == "launch-recorded")
    assert launched.event.asked_by.account == "a-colleague"
    assert "held" not in ledger.issue(last).labels and ledger.held() == []


def test_a_kept_go_ahead_that_is_stopped_or_whose_brief_changes_is_no_longer_kept() -> None:
    ledger, board = make()
    board.settings = SETTINGS.model_copy(update={"limits": SETTINGS.limits.model_copy(update={"runs_at_once": 1})})
    busy, stopped, changed = (ledger.opens("A question") for _ in range(3))
    for number in (busy, stopped, changed):
        board.input(number)
        say(ledger, board, number, ask("file_brief", brief=brief(number)))
        say(ledger, board, number, "/go")
    assert ledger.held() == [stopped, changed]
    say(ledger, board, stopped, "/stop")
    say(ledger, board, changed, ask("file_brief", brief=brief(changed, task="Another task.")))
    assert ledger.held() == []
    push_status(ledger, board, busy)
    push_result(ledger, board, busy)
    # Room came, and neither is started: one was stopped, and the other is no longer what was agreed to.
    assert (view(ledger, stopped).state, view(ledger, changed).state) == ("cancelled", "briefed")
    assert view(ledger, stopped).launches == view(ledger, changed).launches == 0


def test_the_label_of_a_kept_go_ahead_is_put_back_when_it_is_taken_off_by_hand() -> None:
    from datetime import timedelta

    ledger, board = make()
    board.settings = SETTINGS.model_copy(update={"limits": SETTINGS.limits.model_copy(update={"runs_at_once": 1})})
    busy, waiting = (ledger.opens("A question") for _ in range(2))
    for number in (busy, waiting):
        board.input(number)
        say(ledger, board, number, ask("file_brief", brief=brief(number)))
        say(ledger, board, number, "/go")
    ledger.labels_by_hand(waiting, tuple(label for label in ledger.issue(waiting).labels if label != "held"))
    assert ledger.held() == []
    board.sweep(ledger.now() - timedelta(days=1))
    assert ledger.held() == [waiting]


def test_a_stop_ends_the_runner_and_what_it_pushes_afterwards_is_refused() -> None:
    ledger, board, number = to("running")
    say(ledger, board, number, "/stop")
    repository = board.repository(number)
    assert ledger.cancelled and ledger.runs(repository)[0].conclusion == "cancelled"
    push_result(ledger, board, number)
    after = view(ledger, number)
    assert after.state == "cancelled"
    assert after.replies[-1][1].failed_checks[0].name == "result.run-ended"


def test_closing_an_issue_is_a_stop_and_a_retry_opens_it_again() -> None:
    ledger, board, number = to("running")
    ledger.closes(number)
    board.closed(number, "a-researcher")
    assert view(ledger, number).state == "cancelled"
    say(ledger, board, number, "/retry")
    after = view(ledger, number)
    assert after.state == "launching" and after.run_id == "r-0001-02" and ledger.issue(number).open
    # The earlier run's files are still there beside the new run's.
    files = ledger.repos[board.repository(number)].files["main"]
    assert "brief/r-0001-01/brief.yaml" in files and "brief/r-0001-02/brief.yaml" in files


def test_closing_a_request_that_has_ended_changes_nothing_and_says_nothing() -> None:
    ledger, board, number = to("done")
    before = len(ledger.issue(number).comments)
    ledger.closes(number)
    board.closed(number, "a-researcher")
    assert view(ledger, number).state == "done" and len(ledger.issue(number).comments) == before


def test_a_launch_recorded_and_not_started_is_completed_once() -> None:
    """The service stopped between recording a launch and starting it."""
    ledger, board, number = to("briefed")
    stopped = RuntimeError("the service stopped here")

    def fail(*_: object) -> None:
        raise stopped

    board._start = fail  # type: ignore[method-assign]
    try:
        say(ledger, board, number, "/go")
    except RuntimeError:
        pass
    recorded = view(ledger, number)
    assert recorded.state == "launching" and recorded.launch_pin is None and not ledger.dispatches

    _, fresh = make()
    fresh.ledger = ledger
    # The service started again, which keeps its own copy of its replies:
    # since step 5 that copy is where a record's progress is.
    fresh.trail = ledger.trail
    fresh.now = ledger.now
    ledger.later(60)
    fresh.tick()
    fresh.tick()
    after = view(ledger, number)
    assert after.launch_pin is not None and len(ledger.dispatches) == 1 and after.launches == 1


def test_a_launch_recorded_and_then_stopped_is_not_started() -> None:
    ledger, board, number = to("briefed")
    board._start = lambda *_: (_ for _ in ()).throw(RuntimeError("stopped"))  # type: ignore[method-assign]
    try:
        say(ledger, board, number, "/go")
    except RuntimeError:
        pass
    _, fresh = make()
    fresh.ledger = ledger
    # The service started again, which keeps its own copy of its replies:
    # since step 5 that copy is where a record's progress is.
    fresh.trail = ledger.trail
    fresh.now = ledger.now
    say(ledger, fresh, number, "/stop")
    ledger.later(60)
    fresh.tick()
    assert view(ledger, number).state == "cancelled" and not ledger.dispatches


def test_a_dispatch_github_does_not_know_yet_is_repeated() -> None:
    ledger, board, number = to("briefed")
    ledger.unknown_for = 2
    say(ledger, board, number, "/go")
    assert len(ledger.dispatches) == 3 and view(ledger, number).launch_pin is not None


def test_a_run_killed_from_outside_gets_its_outcome_from_the_blackboard() -> None:
    ledger, board, number = to("running")
    repository = board.repository(number)
    ledger.job(repository, "r-0001-01", "completed", "cancelled")
    board.run_ended(repository)
    after = view(ledger, number)
    last = after.replies[-1][1]
    assert (after.state, last.outcome, last.cause) == ("failed", "failed", "killed")
    # Killed is not a cause that starting again can fix.
    assert after.launches == 1


def test_a_run_that_could_read_none_of_its_pages_is_not_started_again() -> None:
    """Running it again reads the same addresses. Two stretches of
    autonomous mode ended in a meeting because a page a publisher refused
    was recorded as `service-error`, which does retry (found live,
    2026-12-12)."""
    ledger, board, number = to("running")
    failure = {"statements": [], "read": [], "summary": None,
               "failure": {"cause": "no-pages-read", "exit_code": 21}}
    push_result(ledger, board, number, **failure)
    after = view(ledger, number)
    last = after.replies[-1][1]
    assert (last.event.event_kind, last.cause) == ("run-ended-without-result", "no-pages-read")
    assert after.state == "failed" and not after.automatic and after.launches == 1


def test_a_runner_that_says_it_failed_is_recorded_with_its_cause_and_retried_once() -> None:
    ledger, board, number = to("running")
    failure = {"statements": [], "read": [], "summary": None,
               "failure": {"cause": "model-timeout", "exit_code": 11}}
    push_result(ledger, board, number, **failure)
    after = view(ledger, number)
    kinds = [(r.event.event_kind, r.cause) for _, r in after.replies[-3:]]
    assert kinds[0] == ("run-ended-without-result", "model-timeout")
    assert after.state == "launching" and after.automatic and after.run_id == "r-0001-02"
    push_status(ledger, board, number)
    push_result(ledger, board, number, **failure)
    again = view(ledger, number)
    assert again.state == "failed" and again.launches == 2


def test_what_the_launch_pinned_is_put_back_if_the_runner_changed_it() -> None:
    ledger, board, number = to("running")
    repository = board.repository(number)
    original = ledger.read(repository, "brief/r-0001-01/envelope.yaml")
    ledger.runner_writes(repository, {"brief/r-0001-01/envelope.yaml": "changed by the runner"})
    push_result(ledger, board, number)
    assert view(ledger, number).state == "done"
    assert ledger.read(repository, "brief/r-0001-01/envelope.yaml") == original


def test_a_result_that_names_another_brief_is_not_accepted() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, brief={"path": "brief/r-0001-01/brief.yaml", "sha256": "0" * 64})
    last = view(ledger, number).replies[-1][1]
    assert last.event.event_kind == "result-sent-back"
    assert "result.answers-another-brief" in [c.name for c in last.failed_checks]


# ----- what arrives as a webhook, and what happened while stopped ---------------


def arrival(event: str, action: str, repository: str, sender: str = "a-researcher"):
    from catcore.rules.arrivals import Arrival

    return Arrival(event=event, action=action, repository=repository, subject="", sender=sender,
                   own=sender == OWN, at="")


def test_webhooks_lead_to_the_same_handling() -> None:
    from .board import LEDGER, result_files, status_file

    ledger, board = make()
    number = ledger.opens("A question")
    board.handle(arrival("issues", "opened", LEDGER), {"issue": {"number": number}})
    comment = ledger.says(number, ask("file_brief", brief=brief(number)))
    board.handle(arrival("issue_comment", "created", LEDGER),
                 {"issue": {"number": number}, "comment": {"node_id": comment.node_id}})
    go = ledger.says(number, "/go")
    board.handle(arrival("issue_comment", "created", LEDGER),
                 {"issue": {"number": number}, "comment": {"node_id": go.node_id}})
    repository = board.repository(number)
    commit = ledger.runner_writes(repository, status_file("r-0001-01"), branch="run-status")
    board.handle(arrival("push", "", repository, "github-actions[bot]"),
                 {"ref": "refs/heads/run-status", "after": commit, "commits": [{"added": ["status/r-0001-01.json"]}]})
    files = result_files(ledger, repository, "r-0001-01")
    commit = ledger.runner_writes(repository, files)
    board.handle(arrival("push", "", repository, "github-actions[bot]"),
                 {"ref": "refs/heads/main", "after": commit, "commits": [{"added": list(files)}]})
    assert view(ledger, number).state == "done"


def test_the_blackboards_own_events_are_not_acted_on_but_the_end_of_a_run_is() -> None:
    from .board import LEDGER

    ledger, board, number = to("running")
    before = len(ledger.issue(number).comments)
    # Its own reply comes back as a comment event, and its own commit as a push.
    own_reply = ledger.issue(number).comments[-1]
    board.handle(arrival("issue_comment", "created", LEDGER, OWN),
                 {"issue": {"number": number}, "comment": {"node_id": own_reply.node_id}})
    assert len(ledger.issue(number).comments) == before
    # The run it dispatched ends: the event names the blackboard as its sender.
    repository = board.repository(number)
    ledger.job(repository, "r-0001-01", "completed", "cancelled")
    board.handle(arrival("workflow_run", "completed", repository, OWN), {})
    assert view(ledger, number).replies[-1][1].cause == "killed"


def test_what_happened_while_the_service_was_stopped_is_handled_on_start() -> None:
    from datetime import timedelta

    from .board import result_files, status_file

    ledger, board = make()
    # Nothing below is told to the blackboard as it happens.
    number = ledger.opens("A question")
    ledger.says(number, ask("file_brief", brief=brief(number)))
    ledger.says(number, "/go")
    board.sweep(ledger.now() - timedelta(days=1))
    assert view(ledger, number).state == "launching"
    repository = board.repository(number)
    ledger.runner_writes(repository, status_file("r-0001-01"), branch="run-status")
    ledger.runner_writes(repository, result_files(ledger, repository, "r-0001-01"))
    board.sweep(ledger.now() - timedelta(days=1))
    assert view(ledger, number).state == "done"
    # Going over the same ground again changes nothing.
    count = len(ledger.issue(number).comments)
    board.sweep(ledger.now() - timedelta(days=1))
    assert len(ledger.issue(number).comments) == count

    other = ledger.opens("Another question")
    ledger.closes(other)
    board.sweep(ledger.now() - timedelta(days=1))
    assert view(ledger, other).state == "cancelled"


def test_the_classes_are_read_from_the_organizations_runner_templates() -> None:
    from catcore.contracts import dump
    from catcore.rules import classes

    from .board import ORG, MemoryLedger
    from .drive import RESEARCHER

    ledger = MemoryLedger()
    assert classes.load(ledger, ORG) == {}
    ledger.create_repository("runner-templates")
    ledger.runner_writes(f"{ORG}/runner-templates", {
        "classes/Researcher.yaml": dump(RESEARCHER),
        "classes/Broken.yaml": "kind: RunnerClassDefinition\n",
        "classes/README.md": "Not a class.",
    })
    assert list(classes.load(ledger, ORG)) == ["Researcher"]


def test_what_the_timer_could_not_do_is_written_down() -> None:
    _ledger, board, number = to("launching")
    noted: list[tuple] = []
    board.note = lambda step, **fields: noted.append((step, fields))
    board.ledger = type("Broken", (), {"in_progress": lambda self: [number], "held": lambda self: [number],
                                       "issue": lambda self, n: (_ for _ in ()).throw(IndexError("boom")),
                                       "open_issues": lambda self: [number], "changed_at": lambda self, since: {},
                                       "labelled": lambda self, label: (_ for _ in ()).throw(IndexError("boom")),
                                       "__enter__": lambda self: self, "__exit__": lambda self, *_: None})()
    board.tick()
    assert noted == [("watch-failed", {"issue": number, "error": "IndexError", "detail": "boom"}),
                     ("held-launch-failed", {"issue": number, "error": "IndexError", "detail": "boom"}),
                     ("dashboard-failed", {"error": "IndexError", "detail": "boom"})]


def test_a_run_that_reaches_its_time_is_started_again_once_and_the_second_time_is_final() -> None:
    ledger, board, number = to("running")
    ledger.later(SETTINGS.limits.run_time_s + 60)
    board.tick()
    after = view(ledger, number)
    assert (after.runs["r-0001-01"].outcome, after.state, after.run_id, after.automatic) == (
        "timed-out", "launching", "r-0001-02", True)
    assert "starting it again by itself, once" in ledger.issue(number).comments[-1].body
    ledger.later(SETTINGS.limits.run_time_s + 60)
    board.tick()
    after = view(ledger, number)
    assert (after.state, after.launches) == ("timed-out", 2)


def test_a_retry_where_nothing_has_run_is_a_go_ahead_by_another_word() -> None:
    ledger, board, number = to("briefed")
    say(ledger, board, number, "/retry")
    after = view(ledger, number)
    assert (after.state, after.launches) == ("launching", 1)
    # With no Brief there is still nothing to launch, and the reply says that.
    ledger, board, number = to("filed")
    say(ledger, board, number, "/retry")
    assert [check.name for check in view(ledger, number).replies[-1][1].failed_checks] == ["launch.no-brief"]


def test_a_run_that_just_ended_is_not_counted_though_the_store_still_lists_it() -> None:
    # Seen on GitHub: for some seconds after a run ends, the list of runs in progress still names it.
    ledger, board = make()
    board.settings = SETTINGS.model_copy(update={"limits": SETTINGS.limits.model_copy(update={"runs_at_once": 1})})
    busy, waiting = (ledger.opens("A question") for _ in range(2))
    for number in (busy, waiting):
        board.input(number)
        say(ledger, board, number, ask("file_brief", brief=brief(number)))
        say(ledger, board, number, "/go")
    assert ledger.held() == [waiting]
    push_status(ledger, board, busy)
    truly = type(ledger).in_progress
    type(ledger).in_progress = lambda self: sorted({busy, *truly(self)})  # type: ignore[method-assign]
    try:
        push_result(ledger, board, busy)
    finally:
        type(ledger).in_progress = truly  # type: ignore[method-assign]
    assert (view(ledger, busy).state, view(ledger, waiting).state, view(ledger, waiting).launches) == (
        "done", "launching", 1)
def test_a_brief_for_a_class_that_reads_only_what_it_is_given_must_name_pages() -> None:
    """2026-12-12, requests 57 to 59: cat briefed three Researcher runs with
    no page named. A Researcher reads only what it is given, so each run
    ended at once with `setup`, and three of the grant's runs were spent
    finding that out. The Brief is refused instead."""
    ledger, board = make()
    # The class says it reads only what it is given, as Researcher does.
    board.classes = {"Researcher": RESEARCHER.model_copy(update={"needs_pages": True})}
    number = ledger.opens("A question", "Please look into it.")
    board.input(number)
    say(ledger, board, number, ask("file_brief", brief=brief(number, limits={"time_s": 600})))
    reply = view(ledger, number).replies[-1][1]
    assert not reply.enacted
    assert [one.name for one in reply.failed_checks or []] == ["brief.no-pages-named"]
    assert view(ledger, number).state == "filed"
    # With a page named, the same Brief is accepted.
    say(ledger, board, number, ask("file_brief", brief=brief(
        number, limits={"time_s": 600, "may_read": ["https://example.org/a-paper"]})))
    assert view(ledger, number).state == "briefed"
