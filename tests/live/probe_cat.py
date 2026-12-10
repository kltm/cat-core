"""Ask a running cat what it accepts.

    python tests/live/probe_cat.py <base address> [<cat's credential directory>]

It sends nothing a real sender would send except Slack's own question
about the address (`url_verification`) and GitHub's `ping`, neither of
which changes anything. It prints statuses and cat's health, and never a
secret. Without the directory only the refusals are tried.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


def main(argv: list[str]) -> int:
    base = argv[0].rstrip("/")
    directory = Path(argv[1]) if len(argv) > 1 else None

    def send(path: str, body: bytes, headers: dict[str, str]) -> int:
        request = urllib.request.Request(base + path, data=body, method="POST",
                                         headers={"Content-Type": "application/json",
                                                  "User-Agent": "cat-core-probe", **headers})
        try:
            with urllib.request.urlopen(request, timeout=20) as reply:
                return reply.status
        except urllib.error.HTTPError as err:
            return err.code

    def slack(secret: bytes, body: bytes, at: int) -> dict[str, str]:
        signed = hmac.new(secret, f"v0:{at}:".encode() + body, hashlib.sha256).hexdigest()
        return {"X-Slack-Request-Timestamp": str(at), "X-Slack-Signature": f"v0={signed}"}

    def github(secret: bytes, body: bytes) -> dict[str, str]:
        return {"X-GitHub-Event": "ping", "X-GitHub-Delivery": "cat-core-probe",
                "X-Hub-Signature-256": "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()}

    try:
        with urllib.request.urlopen(base + "/cat/health", timeout=20) as reply:
            print("health:", reply.status, reply.read().decode()[:1500])
    except (urllib.error.URLError, OSError) as err:
        print("health: not reached", type(err).__name__)
        return 1
    now = int(time.time())
    asked = json.dumps({"type": "url_verification", "challenge": "cat-core-probe"}).encode()
    ping = json.dumps({"zen": "cat-core-probe"}).encode()
    other = b"another secret, not the installation's"
    tried = [
        ("slack, no signature", send("/cat/slack/events", asked, {}), 401),
        ("slack, signed with another secret", send("/cat/slack/events", asked, slack(other, asked, now)), 401),
        ("webhook, no signature", send("/cat/webhook", ping, {"X-GitHub-Event": "ping"}), 401),
        ("webhook, wrong signature", send("/cat/webhook", ping, github(other, ping)), 401),
    ]
    if directory is not None:
        # Each secret is read to sign with, and is printed nowhere.
        signing = (directory / "slack-signing-secret").read_bytes().strip()
        webhook = (directory / "webhook-secret").read_bytes().strip()
        tried += [
            ("slack, real secret, an hour old", send("/cat/slack/events", asked, slack(signing, asked, now - 3600)), 401),
            ("slack, real secret, now", send("/cat/slack/events", asked, slack(signing, asked, now)), 200),
            ("webhook, real secret, a ping", send("/cat/webhook", ping, github(webhook, ping)), 202),
        ]
    for what, got, wanted in tried:
        print("ok   " if got == wanted else "WRONG", f"{what}: {got} (wanted {wanted})")
    return 0 if all(got == wanted for _, got, wanted in tried) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
