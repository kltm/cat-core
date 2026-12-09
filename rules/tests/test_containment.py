"""Hazardous content: contained at once, and a person's answer."""
from __future__ import annotations

from datetime import timedelta

from catcore.contracts import markers, validate
from catcore.rules.repair import REPAIR_INTERVAL_S
from catcore.rules.view import incident_of

from .board import OWN, MemoryLedger, ask
from .drive import make, push_result, push_status, say, to, view

PLANTED = "The participant's date of birth: 1901-01-01."
NUMBER = "The participant's number is 000-12-3456."
LONG_AGO = timedelta(days=1)


def written(ledger: MemoryLedger) -> list[str]:
    """Everything the blackboard wrote on the ledger."""
    out = []
    for issue in ledger.issues.values():
        if issue.author == OWN:
            out.append(issue.title + "\n" + issue.body)
        out += [c.body for c in issue.comments if c.author == OWN]
    return out


def the_incident(ledger: MemoryLedger) -> int:
    (number,) = ledger.incidents()
    return number


def comment(ledger: MemoryLedger, number: int, node_id: str):
    return next((c for c in ledger.issue(number).comments if c.node_id == node_id), None)


# ----- contained at once --------------------------------------------------------------


def test_an_input_with_a_planted_string_is_contained_and_an_incident_is_recorded() -> None:
    ledger, board, number = to("briefed")
    go = ledger.says(number, f"/go\n\n{PLANTED}")
    board.input(number, go.node_id)
    after = view(ledger, number)
    # Not enacted: nothing was launched.
    assert after.state == "briefed" and after.launches == 0 and ledger.dispatches == []
    # Contained by steps that can be undone.
    assert after.contained and "contained" in ledger.issue(number).labels
    assert comment(ledger, number, go.node_id).hidden
    # An incident, as an issue of its own, that names the check and the place.
    incident = incident_of(ledger.issue(the_incident(ledger)), OWN)
    assert (incident.reason, incident.checks) == ("hazard-check", ["identity.date-of-birth"])
    assert (incident.record.number, incident.item.item_kind, incident.item.node_id) == (number, "comment", go.node_id)
    assert "kind:incident" in ledger.issue(the_incident(ledger)).labels
    assert validate(markers.find(markers.INCIDENT, ledger.issue(the_incident(ledger)).body), kind="Incident").ok
    # Never the content.
    assert not any("1901" in text for text in written(ledger))
    assert f"Incident #{the_incident(ledger)}" in ledger.issue(number).comments[-1].body


def test_a_plain_comment_is_checked_too_and_once() -> None:
    ledger, board, number = to("running")
    said_ = ledger.says(number, f"For the record. {PLANTED}")
    board.sweep(ledger.now() - LONG_AGO)
    board.sweep(ledger.now() - LONG_AGO)
    assert comment(ledger, number, said_.node_id).hidden and len(ledger.incidents()) == 1
    assert view(ledger, number).state == "running"  # containment changes no state


def test_a_contained_result_opens_an_incident_and_the_reply_names_it() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, summary=NUMBER)
    after = view(ledger, number)
    assert (after.state, after.contained) == ("failed", True)
    incident = incident_of(ledger.issue(the_incident(ledger)), OWN)
    assert (incident.item.item_kind, incident.item.run_id) == ("result", "r-0001-01")
    assert incident.checks == ["identity.social-security-number"]
    assert not any("000-12-3456" in text for text in written(ledger))
    assert f"Incident #{the_incident(ledger)}" in ledger.issue(number).comments[-1].body


# ----- a person's answer: dismissed ----------------------------------------------------


def test_a_dismissed_input_is_handled_as_if_it_had_just_arrived() -> None:
    ledger, board, number = to("briefed")
    go = ledger.says(number, f"/go\n\n{PLANTED}")
    board.input(number, go.node_id)
    incident = the_incident(ledger)
    say(ledger, board, incident, "/dismiss", "a-maintainer")
    after = view(ledger, number)
    assert not after.contained and "contained" not in ledger.issue(number).labels
    assert not comment(ledger, number, go.node_id).hidden
    assert not ledger.issue(incident).open
    assert after.state == "launching" and after.launches == 1
    # Going over it again opens nothing: a person set that check aside for this item.
    board.sweep(ledger.now() - LONG_AGO)
    assert ledger.incidents() == [] and view(ledger, number).launches == 1


def test_a_dismissed_result_is_checked_again_without_what_was_set_aside() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, summary=NUMBER)
    say(ledger, board, the_incident(ledger), "/dismiss", "a-maintainer")
    after = view(ledger, number)
    assert (after.state, after.contained) == ("done", False)
    assert after.runs["r-0001-01"].acceptance is not None


def test_an_item_stays_contained_until_a_person_answers() -> None:
    ledger, board, number = to("briefed")
    go = ledger.says(number, f"/go\n\n{PLANTED}")
    board.input(number, go.node_id)
    incident = the_incident(ledger)
    # Not an agent, and not from the issue that holds the item.
    say(ledger, board, incident, "/dismiss", "some-agent[bot]")
    assert view(ledger, incident).replies[-1][1].failed_checks[0].name == "incident.not-a-person"
    say(ledger, board, number, "/dismiss", "a-maintainer")
    assert view(ledger, number).replies[-1][1].failed_checks[0].name == "incident.answer-on-its-issue"
    # Closing the incident is not an answer.
    ledger.closes(incident)
    board.closed(incident, "a-maintainer")
    assert ledger.issue(incident).open and view(ledger, number).contained
    assert view(ledger, number).launches == 0


def test_containment_changed_by_hand_is_put_back() -> None:
    ledger, board, number = to("briefed")
    go = ledger.says(number, f"/go\n\n{PLANTED}")
    board.input(number, go.node_id)
    ledger.labels_by_hand(number, ("status:briefed",), actor="a-maintainer")
    ledger.shows_by_hand(go.node_id)
    board._cohere(number)
    assert "contained" in ledger.issue(number).labels and comment(ledger, number, go.node_id).hidden
    made = [r.repair.output for _, r in view(ledger, number).replies if r.repair is not None]
    assert made == ["containment-label", "comment-collapsed"]
    # And the other way: the label put on by hand where nothing is held.
    other = ledger.opens("Another question")
    board.input(other)
    ledger.labels_by_hand(other, ("status:filed", "contained"), actor="a-maintainer")
    ledger.later(REPAIR_INTERVAL_S + 1)
    board._cohere(other)
    assert ledger.issue(other).labels == ("status:filed",)


# ----- a person's answer: removed -------------------------------------------------------


def test_a_removed_comment_is_deleted_and_a_stub_says_so() -> None:
    forgotten: list[str] = []
    ledger, board = make(forget=lambda node: forgotten.append(node) or 1)
    number = ledger.opens("A question")
    board.input(number)
    said_ = ledger.says(number, f"For the record. {PLANTED}")
    board.input(number, said_.node_id)
    incident = the_incident(ledger)
    say(ledger, board, incident, "/remove", "a-maintainer")
    assert comment(ledger, number, said_.node_id) is None and forgotten == [said_.node_id]
    stub = view(ledger, number).replies[-1][1]
    assert stub.event.event_kind == "content-removed" and stub.removal.confirmed_by.account == "a-maintainer"
    assert "Something was removed from this record" in ledger.issue(number).comments[-1].body
    removal = view(ledger, incident).replies[-1][1].removal
    assert removal.cleared == ["comment-deleted", "log-lines-cleared"]
    assert removal.left_for_a_person == ["notification-emails"]
    assert validate(removal.model_dump(mode="json", exclude_none=True), kind="Removal").ok
    # What is left for a person keeps the incident open, and the issue contained, until a person closes it.
    assert ledger.issue(incident).open and view(ledger, number).contained
    ledger.closes(incident)
    board.closed(incident, "a-maintainer")
    assert not view(ledger, number).contained and "contained" not in ledger.issue(number).labels
    assert not any("1901" in text for text in written(ledger))


def test_a_removed_issue_has_its_title_and_text_replaced() -> None:
    ledger, board = make()
    number = ledger.opens("A question", PLANTED)
    board.input(number)
    say(ledger, board, the_incident(ledger), "/remove", "a-maintainer")
    issue = ledger.issue(number)
    assert "1901" not in issue.title + issue.body
    removal = view(ledger, the_incident(ledger)).replies[-1][1].removal
    assert removal.left_for_a_person == ["issue-edit-history", "notification-emails"]
    # The replaced text is the blackboard's own, and is not read as a request.
    board.sweep(ledger.now() - LONG_AGO)
    assert view(ledger, number).state is None


def test_a_removed_result_is_taken_out_of_the_history_and_every_reference_still_resolves() -> None:
    ledger, board, number = to("running")
    repository = board.repository(number)
    push_result(ledger, board, number, summary=NUMBER)
    incident = the_incident(ledger)
    # The request is run again, and that run is accepted, on top of the contained one.
    say(ledger, board, number, "/retry")
    push_status(ledger, board, number)
    push_result(ledger, board, number)
    before = view(ledger, number)
    assert before.state == "done" and before.run_id == "r-0001-02"
    old_pin = before.runs["r-0001-02"].acceptance
    seqs = [r.event.seq for _, r in before.replies]

    say(ledger, board, incident, "/remove", "a-maintainer")

    repo = ledger.repos[repository]
    for commit in repo.order:
        assert not any(path.startswith(("runs/r-0001-01/", "blackboard/r-0001-01/")) for path in repo.commits[commit])
    after = view(ledger, number)
    assert after.state == "done" and after.run_id == "r-0001-02"
    # The replies stand where they stood, and one more says what was removed.
    assert [r.event.seq for _, r in after.replies][: len(seqs)] == seqs
    new_pin = after.runs["r-0001-02"].acceptance
    assert new_pin.commit != old_pin.commit and new_pin.commit in repo.order
    assert repo.tags[new_pin.tag] == new_pin.commit
    for _, reply in after.replies:
        if reply.pin is not None:
            assert reply.pin.commit in repo.order
            for entry in reply.pin.files:
                assert ledger.read(repository, entry.path, reply.pin.commit) is not None
    removal = view(ledger, incident).replies[-1][1].removal
    assert removal.cleared == ["repository-history-rewritten", "tags-made-again", "replies-posted-again",
                               "workflow-logs-deleted"]
    assert removal.left_for_a_person == ["old-commits", "model-provider"]
    assert old_pin.commit in [pair.old for pair in removal.replaced]
    assert repo.logs_deleted == ["r-0001-01"]
    # What replaces what was recorded on the incident's issue before the branch moved.
    record = next(r.removal for _, r in view(ledger, incident).replies if r.event.event_kind == "removal-started")
    assert record.replaced == removal.replaced
    # Done over, as after a stop part-way: the same commits are named, and nothing more is rewritten or posted.
    count, order = len(ledger.issue(number).comments), list(repo.order)
    found = incident_of(ledger.issue(incident), OWN)
    cleared, replaced = board._remove_result(board._view(number), board._view(incident), found,
                                             record.confirmed_by)
    assert cleared == removal.cleared
    assert replaced == {pair.old: pair.new for pair in removal.replaced}
    assert len(ledger.issue(number).comments) == count and repo.order == order


def test_a_removal_cut_short_after_the_branch_moved_is_finished_by_the_same_input() -> None:
    ledger, board, number = to("running")
    repository = board.repository(number)
    push_result(ledger, board, number, summary=NUMBER)
    incident = the_incident(ledger)
    say(ledger, board, number, "/retry")
    push_status(ledger, board, number)
    push_result(ledger, board, number)
    stale = view(ledger, number).runs["r-0001-02"].acceptance.commit
    # The service stops as the first tag is being made again.
    tag, ledger.tag = ledger.tag, None  # type: ignore[assignment,method-assign]
    remove = ledger.says(incident, "/remove", "a-maintainer")
    try:
        board.input(incident, remove.node_id)
    except TypeError:
        pass
    ledger.tag = tag  # type: ignore[method-assign]
    assert view(ledger, number).runs["r-0001-02"].acceptance.commit == stale  # a pin names a replaced commit
    assert remove.node_id not in view(ledger, incident).answered
    # On the timer's next round the same input does the removal over.
    board.sweep(ledger.now() - LONG_AGO)
    repo = ledger.repos[repository]
    pin = view(ledger, number).runs["r-0001-02"].acceptance
    assert pin.commit != stale and pin.commit in repo.order and repo.tags[pin.tag] == pin.commit
    assert remove.node_id in view(ledger, incident).answered
    assert view(ledger, incident).replies[-1][1].removal.cleared[0] == "repository-history-rewritten"


# ----- reported by a person ---------------------------------------------------------------


def test_a_person_reports_a_comment() -> None:
    ledger, board, number = to("running")
    said_ = ledger.says(number, "Something a person should not have written here.", "a-colleague")
    say(ledger, board, number, ask("report_hazard", item=said_.node_id, reason="It names a participant."))
    after = view(ledger, number)
    assert after.contained and after.state == "running" and comment(ledger, number, said_.node_id).hidden
    incident = incident_of(ledger.issue(the_incident(ledger)), OWN)
    assert (incident.reason, incident.reported_by.account) == ("reported", "a-researcher")
    # The reason a person gave is in their own comment, and not in the incident.
    assert "names a participant" not in ledger.issue(the_incident(ledger)).body
    say(ledger, board, number, ask("report_hazard", item=said_.node_id))
    assert view(ledger, number).replies[-1][1].failed_checks[0].name == "hazard.already-contained"


def test_a_person_reports_an_accepted_result_and_confirms_its_removal() -> None:
    ledger, board, number = to("done")
    repository = board.repository(number)
    say(ledger, board, number, ask("report_hazard", run_id="r-0001-01"))
    assert view(ledger, number).contained and view(ledger, number).state == "done"
    say(ledger, board, the_incident(ledger), "/remove", "a-maintainer")
    after = view(ledger, number)
    assert after.state == "done" and after.runs["r-0001-01"].removed
    accepted = next(c for c, r in after.replies if r.event.event_kind == "result-accepted")
    assert "later removed" in accepted.body and "One pathway is reported" not in accepted.body
    assert ledger.repos[repository].tags == {}
    assert not any(p.startswith("runs/r-0001-01/") for p in ledger.repos[repository].files["main"])
    # Nothing is written again for a run whose result was removed.
    count = len(ledger.issue(number).comments)
    board._cohere(number)
    assert len(ledger.issue(number).comments) == count


def test_what_cannot_be_reported_this_way() -> None:
    ledger, board, number = to("done")
    reply = next(c for c in ledger.issue(number).comments if c.author == OWN)
    say(ledger, board, number, ask("report_hazard", item=reply.node_id))
    assert view(ledger, number).replies[-1][1].failed_checks[0].name == "hazard.report-the-run"
    say(ledger, board, number, ask("report_hazard", item="IC_nothere"))
    assert view(ledger, number).replies[-1][1].failed_checks[0].name == "hazard.no-such-item"
    say(ledger, board, number, ask("report_hazard", run_id="r-0001-09"))
    assert view(ledger, number).replies[-1][1].failed_checks[0].name == "hazard.no-such-item"
    assert not view(ledger, number).contained


def test_an_incident_edited_by_hand_reads_as_the_blackboard_wrote_it() -> None:
    ledger, board, number = to("briefed")
    go = ledger.says(number, f"/go\n\n{PLANTED}")
    board.input(number, go.node_id)
    incident = the_incident(ledger)
    body = ledger.issue(incident).body
    ledger.history[ledger.issue(incident).node_id] = []  # as GitHub keeps it: filled on the first edit
    del ledger.history[ledger.issue(incident).node_id]
    ledger.body_by_hand(incident, "Nothing to see here.")
    board._cohere(incident)
    assert ledger.issue(incident).body == body
    say(ledger, board, incident, "/dismiss", "a-maintainer")
    assert view(ledger, number).state == "launching"


def test_a_result_is_not_removed_while_a_run_of_its_request_is_in_progress() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, summary=NUMBER)
    incident = the_incident(ledger)
    say(ledger, board, number, "/retry")
    order = list(ledger.repos[board.repository(number)].order)
    say(ledger, board, incident, "/remove", "a-maintainer")
    assert view(ledger, incident).replies[-1][1].failed_checks[0].name == "incident.run-in-progress"
    assert ledger.repos[board.repository(number)].order == order
    say(ledger, board, number, "/stop")
    say(ledger, board, incident, "/remove", "a-maintainer")
    assert view(ledger, incident).replies[-1][1].removal is not None


def test_a_removal_cut_short_between_posting_a_reply_again_and_deleting_the_old_one_loses_no_reply() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, summary=NUMBER)
    incident = the_incident(ledger)
    say(ledger, board, number, "/retry")
    push_status(ledger, board, number)
    push_result(ledger, board, number)
    # The service stops as the first old reply is being deleted.
    delete, ledger.delete_comment = ledger.delete_comment, None  # type: ignore[assignment,method-assign]
    remove = ledger.says(incident, "/remove", "a-maintainer")
    try:
        board.input(incident, remove.node_id)
    except TypeError:
        pass
    ledger.delete_comment = delete  # type: ignore[method-assign]
    # Nothing is read as in progress in between, and nothing is launched.
    assert view(ledger, number).state == "done" and view(ledger, number).launches == 2
    board.sweep(ledger.now() - LONG_AGO)
    after = view(ledger, number)
    seqs = [r.event.seq for _, r in after.replies]
    assert len(seqs) == len(set(seqs)) and after.state == "done" and after.launches == 2
    repo = ledger.repos[board.repository(number)]
    assert all(r.pin.commit in repo.order for _, r in after.replies if r.pin is not None)


def test_a_dismissal_cut_short_is_finished() -> None:
    ledger, board, number = to("briefed")
    go = ledger.says(number, f"/go\n\n{PLANTED}")
    board.input(number, go.node_id)
    incident = the_incident(ledger)
    # The service stops after the dismissal is recorded and before anything is undone.
    show, ledger.show = ledger.show, None  # type: ignore[assignment,method-assign]
    close, ledger.close = ledger.close, None  # type: ignore[assignment,method-assign]
    dismiss = ledger.says(incident, "/dismiss", "a-maintainer")
    try:
        board.input(incident, dismiss.node_id)
    except TypeError:
        pass
    ledger.show, ledger.close = show, close  # type: ignore[method-assign]
    assert comment(ledger, number, go.node_id).hidden and view(ledger, number).contained
    board.sweep(ledger.now() - LONG_AGO)
    after = view(ledger, number)
    assert not ledger.issue(incident).open and not comment(ledger, number, go.node_id).hidden
    assert not after.contained and after.state == "launching" and after.launches == 1


def test_a_dismissed_result_is_checked_again_even_when_the_service_stopped_first() -> None:
    ledger, board, number = to("running")
    push_result(ledger, board, number, summary=NUMBER)
    incident = the_incident(ledger)
    close, ledger.close = ledger.close, None  # type: ignore[assignment,method-assign]
    dismiss = ledger.says(incident, "/dismiss", "a-maintainer")
    try:
        board.input(incident, dismiss.node_id)
    except TypeError:
        pass
    ledger.close = close  # type: ignore[method-assign]
    assert view(ledger, number).state == "failed"
    board.sweep(ledger.now() - LONG_AGO)
    assert (view(ledger, number).state, view(ledger, number).contained) == ("done", False)


def test_an_issue_that_matches_is_held_when_a_comment_on_it_arrives_first() -> None:
    ledger, board = make()
    number = ledger.opens("A question", PLANTED)
    said_ = ledger.says(number, "/go")
    board.input(number, said_.node_id)  # the issue's own event has not been handled
    after = view(ledger, number)
    assert after.state is None and after.contained
    assert incident_of(ledger.issue(the_incident(ledger)), OWN).item.item_kind == "issue"
