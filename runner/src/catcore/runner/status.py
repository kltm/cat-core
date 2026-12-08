"""A runner's status: a record in its own repository, on the `run-status` branch.

The record is written with GitHub's contents API to `status/<run-id>.json`
on that branch, never to the default branch, so a status write cannot
collide with the run's own pushes. It holds fixed fields only.
"""
from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from catcore.contracts import CONTRACT_VERSION, validate

API = "https://api.github.com"
BRANCH = "run-status"

#: (method, path, body) -> (HTTP status, parsed reply)
Api = Callable[[str, str, dict[str, Any] | None], tuple[int, dict[str, Any]]]


def github_api(token: str) -> Api:
    def call(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        request = urllib.request.Request(
            f"{API}{path}",
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "cat-core-runner",
                **({"Content-Type": "application/json"} if body is not None else {}),
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as reply:
                raw = reply.read()
                return reply.status, (json.loads(raw) if raw else {})
        except urllib.error.HTTPError as err:
            try:
                return err.code, json.loads(err.read() or b"{}")
            except ValueError:
                return err.code, {}
        except (urllib.error.URLError, TimeoutError, ValueError):
            # GitHub could not be reached, or did not answer with JSON.
            return 0, {}

    return call


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def started(run_id: str, runtime: str, *, interval_s: int = 120, at: str | None = None) -> dict[str, Any]:
    """The first record of a run."""
    at = at or now()
    return {
        "kind": "StatusRecord",
        "contract_version": CONTRACT_VERSION,
        "run_id": run_id,
        "runtime": runtime,
        "state": "running",
        "phase": "starting",
        "started_at": at,
        "phase_started_at": at,
        "updated_at": at,
        "heartbeat_interval_s": interval_s,
        "seq": 0,
    }


def ensure_branch(api: Api, repository: str) -> bool:
    code, _ = api("GET", f"/repos/{repository}/git/ref/heads/{BRANCH}", None)
    if code == 200:
        return True
    code, info = api("GET", f"/repos/{repository}", None)
    default = info.get("default_branch", "main") if code == 200 and isinstance(info, dict) else "main"
    code, ref = api("GET", f"/repos/{repository}/git/ref/heads/{default}", None)
    # A list comes back when several branches begin with that name.
    if code != 200 or not isinstance(ref, dict) or not isinstance(ref.get("object"), dict):
        return False
    code, _ = api(
        "POST",
        f"/repos/{repository}/git/refs",
        {"ref": f"refs/heads/{BRANCH}", "sha": ref["object"]["sha"]},
    )
    # 422: another writer made the branch between the two calls.
    return code in (201, 422)


def publish(api: Api, repository: str, record: dict[str, Any]) -> bool:
    """Write the record to the status branch. False when it could not be
    written, or when the record is not a valid StatusRecord."""
    if not validate(record, kind="StatusRecord").ok:
        return False
    if not ensure_branch(api, repository):
        return False
    path = f"/repos/{repository}/contents/status/{record['run_id']}.json"
    code, current = api("GET", f"{path}?ref={BRANCH}", None)
    body: dict[str, Any] = {
        "message": f"status {record['run_id']} #{record['seq']} {record['state']}/{record['phase']}",
        "content": base64.b64encode(
            (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()
        ).decode(),
        "branch": BRANCH,
    }
    if code == 200 and isinstance(current, dict) and current.get("sha"):
        body["sha"] = current["sha"]
    code, _ = api("PUT", path, body)
    return code in (200, 201)
