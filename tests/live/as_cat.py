"""Live checks through the blackboard's API, as an installation's own cat.

    python tests/live/as_cat.py file --class Lightweight --task "..." [--latitude narrow] [--title "..."]
    python tests/live/as_cat.py watch N [SECONDS]     # where request N stands; waits for its end
    python tests/live/as_cat.py result N              # what came back
    python tests/live/as_cat.py go N [N ...]          # go-aheads, one after another with no wait between
    python tests/live/as_cat.py stop N                # a stop, carried for the person
    python tests/live/as_cat.py retry N               # run it again, carried for the person

`CAT_LIVE_CREDENTIALS` names cat's credential directory (its settings and
its App's id and key). `CAT_LIVE_PERSON` names the person the inputs are
carried for. Each request it files is marked as a test in its title. It
prints facts about the ledger and never a credential.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import yaml
from catcore.blackboard.client import Client
from catcore.blackboard.ledger import GitHubLedger
from catcore.contracts import CONTRACT_VERSION, parse, states


def installation() -> tuple[Client, Any, dict[str, str]]:
    home = Path(os.environ["CAT_LIVE_CREDENTIALS"])
    settings = parse((home / "settings.yaml").read_text(), "Settings")
    ledger = GitHubLedger(app_id=(home / "app-id").read_text().strip(), private_key=(home / "app-key.pem").read_text(),
                          organization=settings.organization, ledger=settings.ledger)
    person = {"actor_class": "person", "person": os.environ.get("CAT_LIVE_PERSON", "an operator"),
              "message": "https://example.com/a-live-check"}
    return Client(ledger, blackboard=settings.blackboard.account), settings, person


def answered(client: Client, number: int, node_id: str, seconds: int = 120):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        reply = client.answer_to(number, node_id)
        if reply is not None:
            return reply
        time.sleep(5)
    return None


def said(reply) -> str:
    if reply is None:
        return "no reply yet"
    failed = [check.name for check in (reply.failed_checks or [])]
    return (f"seq {reply.event.seq} {reply.event.event_kind} enacted={reply.enacted} state={reply.state} "
            f"run={reply.run_id}{' cause=' + reply.cause if reply.cause else ''}"
            f"{' failed=' + ','.join(failed) if failed else ''}")


def file(client: Client, settings: Any, person: dict[str, str], args: argparse.Namespace) -> int:
    title = "TEST: " + (args.title or f"a run of the class {args.runner_class}")
    request = {"kind": "Request", "contract_version": CONTRACT_VERSION, "title": title,
               "ask": "A live check of the system. Nothing here is a person's own question.",
               "asker": {"actor_class": "cat", "account": client.ledger.own_login(), "person": person["person"],
                         "message": person["message"]}}
    number = client.submit_request(request["title"], request["ask"], request=request)
    print(f"request #{number}:", said(answered(client, number, client.read(number).issue.node_id)))
    brief = {"kind": "Brief", "contract_version": CONTRACT_VERSION, "id": f"brief-{number}-1",
             "request": {"repository": f"{settings.organization}/{settings.ledger}", "number": number},
             "task": args.task, "runner_class": args.runner_class, "latitude": args.latitude,
             "written_by": {"actor_class": "cat", "account": client.ledger.own_login()}}
    limits = {**({"may_read": args.may_read} if args.may_read else {}),
              **({"time_s": args.time_s} if args.time_s else {})}
    if limits:
        brief["limits"] = limits
    asked = client.file_brief(number, brief)
    print("brief:", said(answered(client, number, asked.node_id)))
    if args.no_go:
        return 0
    asked = (client.retry if args.by_retry else client.approve_launch)(number, asked_for=person)
    print("retry:" if args.by_retry else "go-ahead:", said(answered(client, number, asked.node_id)))
    return 0


def show(client: Client, number: int, *, result: bool) -> int:
    view = client.read(number)
    print(f"#{number} state={view.state} run={view.run_id} held={view.held is not None}")
    for _, reply in view.replies:
        print("  " + said(reply), reply.event.time.strftime("%H:%M:%SZ"))
    pin = view.launch_pin
    if pin is not None:
        envelope = yaml.safe_load(client.ledger.read(pin.repository, f"brief/{view.run_id}/envelope.yaml", pin.commit))
        print("envelope:", envelope.get("runtime"), envelope.get("service") or "")
        # A run on a machine is started by the installation's own workflow: its repository holds no calling lines.
        lines = (client.ledger.read(pin.repository, ".github/workflows/run.yml", pin.commit) or b"").decode()
        print("calling lines:", [line.strip() for line in lines.splitlines()
                                 if "secrets" in line or "_provider" in line or "_key" in line])
        status = client.ledger.read(pin.repository, f"status/{view.run_id}.json", "run-status")
        if status is not None:
            record = yaml.safe_load(status)
            print("status:", record.get("runtime"), record.get("state"), record.get("phase"), "seq", record.get("seq"),
                  record.get("updated_at"), record.get("outside_job") or "")
    if not result:
        return 0
    found = client.result(number)
    if found is None:
        print("no accepted result")
        return 0
    print("summary:", found.get("summary"))
    for one in found.get("statements") or []:
        print(f"- [{one['label']}] {one['text'][:160]}")
        for receipt in one.get("receipts") or []:
            print(f"    {receipt['reference']} | {receipt['quote'][:90]!r}")
    print("read:", [(one["reference"], one.get("standing")) for one in found.get("read") or []])
    print("outside_job:", found.get("outside_job"), "| deliverable:", (found.get("deliverable") or {}).get("path"))
    print("artifacts:", len(found.get("artifacts") or []), "| could_not:", found.get("could_not"))
    if found.get("tests"):
        # A product: its files, and how each of its tests ended when the run ran them.
        print("product:", [one["path"].rsplit("/product/", 1)[-1] for one in found.get("artifacts") or []])
        print("tested:", [(one["id"], one["passed"]) for one in found.get("tested") or []])
    print("spent:", found.get("spent"))
    document = client.returned_document(number)
    if document is not None:
        print(f"document: {len(document):,} characters; begins {document[:160]!r}")
    accepted = view.runs[view.run_id].acceptance
    log = client.ledger.read(accepted.repository, f"runs/{view.run_id}/logs/run.jsonl", accepted.commit)
    for line in (log or b"").decode().splitlines():
        entry = json.loads(line)
        if entry["body"] == "searched" or entry["body"].startswith(("outside-job", "tests-", "sent-back")):
            print(f"log: {entry['body']}", entry.get("attributes"))
    verdict = yaml.safe_load(client.ledger.read(accepted.repository, f"blackboard/{view.run_id}/acceptance.yaml",
                                                accepted.commit))
    print("checks passed:", [one["name"] for one in verdict["checks"] if one["passed"]])
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    filing = sub.add_parser("file")
    filing.add_argument("--class", dest="runner_class", required=True)
    filing.add_argument("--task", required=True)
    filing.add_argument("--latitude", default="narrow")
    filing.add_argument("--title", default="")
    filing.add_argument("--may-read", action="append", default=[])
    filing.add_argument("--time-s", type=int, default=0, help="the run's own time limit, in seconds")
    filing.add_argument("--by-retry", action="store_true", help="start it with a retry in place of a go-ahead")
    filing.add_argument("--no-go", action="store_true", help="file the request and its Brief, and give no go-ahead")
    going = sub.add_parser("go", help="go-aheads for several requests, one after another with no wait between")
    going.add_argument("numbers", type=int, nargs="+")
    for name in ("watch", "result", "stop", "retry"):
        one = sub.add_parser(name)
        one.add_argument("number", type=int)
        if name == "watch":
            one.add_argument("seconds", type=int, nargs="?", default=0)
    args = parser.parse_args(argv)
    client, settings, person = installation()
    if args.command == "file":
        return file(client, settings, person, args)
    if args.command == "go":
        asked = [(number, client.approve_launch(number, asked_for=person)) for number in args.numbers]
        for number, one in asked:
            print(f"go-ahead for #{number}:", said(answered(client, number, one.node_id)))
        return 0
    if args.command == "retry":
        asked = client.retry(args.number, asked_for=person)
        print("retry:", said(answered(client, args.number, asked.node_id)))
        return 0
    if args.command == "stop":
        asked = client.cancel_run(args.number, asked_for=person)
        print("stop:", said(answered(client, args.number, asked.node_id)))
        return 0
    if args.command == "watch":
        end = time.monotonic() + args.seconds
        while client.read(args.number).state not in states.FINAL and time.monotonic() < end:
            time.sleep(20)
    return show(client, args.number, result=args.command == "result")


if __name__ == "__main__":
    sys.exit(main())
