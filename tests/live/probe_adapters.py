"""Try each reading of the ledger's adapter against an installation's own
GitHub organization, before a release is made.

    python tests/live/probe_adapters.py SETTINGS BLACKBOARD_CREDENTIALS

It reads and changes nothing. It acts as the blackboard's App, whose id and
key are in the credential directory, and prints counts and kinds, never a
title, a text, or a credential. A stand-in for GitHub cannot show what
GitHub refuses; these few seconds can.
"""
from __future__ import annotations

import sys
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from catcore.blackboard.ledger import GitHubLedger, NoSuchIssue
from catcore.blackboard.view import read
from catcore.contracts import parse, validate

OPERATIONS, MACHINES = "cat-operations", "machines.yml"


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    settings = parse(Path(argv[0]).read_text(), "Settings")
    credentials = Path(argv[1])
    organization = settings.organization
    ledger = GitHubLedger(app_id=(credentials / "app-id").read_text().strip(),
                          private_key=(credentials / "app-key.pem").read_text(),
                          organization=organization, ledger=settings.ledger)
    name, operations = f"{organization}/{settings.ledger}", f"{organization}/{OPERATIONS}"
    failed: list[str] = []

    def probe(what: str, ask: Callable[[], Any]) -> Any:
        try:
            said = ask()
        except Exception as err:  # noqa: BLE001 -- each reading is tried, whatever another did
            failed.append(what)
            print(f"FAILED {what}: {type(err).__name__}: {str(err)[:160]}")
            return None
        print(f"ok     {what}: {said[1] if isinstance(said, tuple) else said}")
        return said[0] if isinstance(said, tuple) else said

    def counted(found: Any) -> tuple[Any, str]:
        return found, str(len(found))

    def missing() -> str:
        try:
            ledger.issue(999_999_999)
        except NoSuchIssue:
            return "said to be missing"
        raise AssertionError("an issue that is not there was read")

    now = datetime.now(UTC)
    own = probe("the account it acts as", lambda: (ledger.own_login(), "an App's"))
    opened = probe("open issues", lambda: counted(ledger.open_issues())) or []
    recent = probe("issues changed in 14 days", lambda: counted(ledger.changed_at(now - timedelta(days=14)))) or {}
    probe("runs in progress", lambda: f"{len(ledger.in_progress())}")
    probe("go-aheads kept", lambda: f"{len(ledger.held())}")
    probe("incidents open", lambda: f"{len(ledger.incidents())}")
    probe("issues that hold the mode", lambda: f"{len(ledger.labelled('kind:mode'))}")
    probe("issues with a label the ledger does not have", lambda: f"{len(ledger.labelled('kind:no-such-label-probe'))}")
    numbers = sorted({*opened, *recent})
    if numbers and own:
        newest = numbers[-1]
        def one() -> tuple[Any, str]:
            issue = ledger.issue(newest)
            return issue, f"{len(issue.comments)} comments"

        seen = probe("an issue, with its comments", one)
        if seen is not None:
            probe("the same, as the blackboard reads it", lambda: f"state {read(seen, own).state}")
            probe("its labels' history", lambda: f"{len(ledger.label_changes(newest))} changes")
    probe("an issue that is not there", missing)
    probe("the ledger's repository", lambda: f"there: {ledger.repository_exists(name)}, "
                                             f"branch {ledger.default_branch(name)}, head {ledger.head(name)[:7]}")
    probe("a repository that is not there",
          lambda: f"there: {ledger.repository_exists(f'{organization}/no-such-repository-probe')}")
    probe("a file of the ledger's repository",
          lambda: f"{len(ledger.read(name, 'DASHBOARD.md') or b'')} bytes of the page of the state of the work")
    probe("workflow runs of the installation's repository", lambda: f"{len(ledger.runs(operations))}")
    of_machines = probe("the machines workflow's own runs", lambda: counted(ledger.runs(operations, MACHINES))) or []
    probe("the runs of a workflow that is not there", lambda: f"{len(ledger.runs(operations, 'no-such-workflow.yml'))}")
    left = next((run for run in of_machines if run.status == "completed" and run.conclusion == "success"), None)
    if left is not None:
        def report() -> str:
            raw = ledger.left_by(operations, left.id, "machine-report", "report.json")
            return "nothing left" if raw is None else f"a report, valid: {validate(raw, kind='MachineReport').ok}"
        probe("what a run of the machines workflow left", report)
    print()
    print(f"{len(failed)} reading(s) failed: {', '.join(failed)}" if failed else "every reading answered")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
