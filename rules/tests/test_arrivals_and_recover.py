from __future__ import annotations

from datetime import UTC, datetime

from catcore.rules import recover
from catcore.rules.arrivals import from_webhook

from .fakes import OWN, FakeLedger, arrival


def test_a_comment_a_label_and_a_workflow_run() -> None:
    comment = from_webhook("issue_comment", "d-1", {
        "action": "edited",
        "issue": {"number": 12},
        "comment": {"node_id": "IC_x", "updated_at": "2026-12-07T18:00:00Z"},
        "repository": {"full_name": "example-org/ledger"},
        "sender": {"login": "a-researcher"},
    }, OWN)
    assert (comment.subject, comment.action, comment.own) == ("comment 12/IC_x", "edited", False)
    label = from_webhook("issues", "d-2", {
        "action": "labeled", "issue": {"number": 12}, "label": {"name": "status:running"},
        "repository": {"full_name": "example-org/ledger"}, "sender": {"login": OWN}}, OWN)
    assert (label.subject, label.own) == ("issue 12 label status:running", True)
    run = from_webhook("workflow_run", "d-3", {
        "action": "completed",
        "workflow_run": {"id": 7, "status": "completed", "conclusion": "success"},
        "repository": {"full_name": "example-org/r-0012"}, "sender": {"login": OWN}}, OWN)
    assert run.subject == "workflow run 7 completed/success"


def test_a_payload_with_parts_missing_is_still_an_arrival() -> None:
    odd = from_webhook("ping", "d-9", {"zen": "Keep it logically awesome."}, OWN)
    assert (odd.event, odd.repository, odd.sender, odd.own) == ("ping", "", "", False)


def test_the_listing_reads_back_the_set_time_and_orders_what_it_finds() -> None:
    ledger = FakeLedger(
        changed=[arrival("issue 2", "2026-12-07T10:00:00Z")],
        pushed=[arrival("push a", "2026-12-07T09:00:00Z", event="push")],
    )
    now = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
    found = recover.missed(ledger, now=now, look_back_s=7200)
    assert [a.subject for a in found] == ["push a", "issue 2"]
    assert ledger.asked_since == [datetime(2026, 12, 7, 10, 0, tzinfo=UTC)]
