"""`check`: compare the real state with the settings and list the differences.

Each check asks the thing that consumes a change whether it accepted it: the
organization for its repositories and policy, GitHub for the App and for
what became of its last deliveries, the service for its own health. An empty
list means nothing differs.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from catcore.contracts import model, validate

from . import manifest, setup
from .organization import Organization

#: (url) -> (HTTP status, parsed JSON or None)
Fetch = Callable[[str], tuple[int, Any]]


def fetch(url: str) -> tuple[int, Any]:
    request = urllib.request.Request(url, headers={"User-Agent": "cat-core-install"})
    try:
        with urllib.request.urlopen(request, timeout=15) as reply:
            return reply.status, json.loads(reply.read() or b"null")
    except urllib.error.HTTPError as err:
        return err.code, None
    except (urllib.error.URLError, TimeoutError, ValueError):
        return 0, None


def organization(settings: model.Settings, org: Organization) -> list[str]:
    out: list[str] = []
    for name in (setup.OPERATIONS, settings.ledger, setup.TEMPLATES):
        repo = org.repository(name)
        if repo is None:
            out.append(f"the repository {name} does not exist")
            continue
        if not repo.private:
            out.append(f"the repository {name} is not private")
        if name == settings.ledger:
            if not repo.has_issues:
                out.append(f"the ledger {name} has issues turned off")
            for label in setup.labels():
                if label["name"] not in repo.labels:
                    out.append(f"the ledger has no label {label['name']}")
    if org.repository(setup.OPERATIONS) is not None:
        kept = org.read_file(setup.OPERATIONS, "settings.yaml")
        if kept is None:
            out.append(f"{setup.OPERATIONS} holds no settings.yaml")
        elif not validate(kept, kind="Settings").ok:
            out.append(f"{setup.OPERATIONS}/settings.yaml is not a valid Settings")
        elif kept != setup.operations_files(settings)["settings.yaml"]:
            out.append(f"{setup.OPERATIONS}/settings.yaml differs from the settings given")
    if org.repository(setup.TEMPLATES) is not None:
        for path in setup.templates_files():
            if not path.startswith("classes/"):
                continue
            kept = org.read_file(setup.TEMPLATES, path)
            if kept is None:
                out.append(f"{setup.TEMPLATES} has no {path}")
            elif not validate(kept, kind="RunnerClassDefinition").ok:
                out.append(f"{setup.TEMPLATES}/{path} is not a valid class definition")
    policy = org.actions_policy()
    allowed = policy.get("allowed_actions")
    pattern = setup.workflow_pattern(settings)
    if policy.get("enabled_repositories") == "none":
        out.append("Actions is turned off for the organization's repositories")
    if allowed == "local_only":
        out.append("the organization allows only its own actions and reusable workflows")
    elif allowed == "selected" and pattern not in policy.get("patterns_allowed", []):
        out.append(f"the organization's allowed list lacks {pattern}")
    return out


def app(settings: model.Settings, facts: dict[str, Any]) -> list[str]:
    """`facts` is what GitHub says of the App: its installation on the
    organization, its webhook's address, and its last deliveries."""
    out: list[str] = []
    installation = facts.get("installation")
    if installation is None:
        return [f"the App is not installed on {settings.organization}"]
    if installation.get("repository_selection") != "all":
        out.append("the App is installed on selected repositories, not on all")
    have = installation.get("permissions") or {}
    for name, level in manifest.PERMISSIONS.items():
        if have.get(name) != level and not (level == "read" and have.get(name) == "write"):
            out.append(f"the App's permission {name} is {have.get(name) or 'absent'}, not {level}")
    for event in manifest.EVENTS:
        if event not in (installation.get("events") or []):
            out.append(f"the App is not told of {event} events")
    if settings.host is not None and facts.get("webhook_url") != manifest.webhook_url(settings):
        out.append("the App's webhook address differs from the settings")
    refused = unaccepted(facts.get("deliveries") or [])
    if refused:
        sent = len({d.get("guid") for d in facts["deliveries"]})
        out.append(f"{len(refused)} of the App's last {sent} deliveries were not accepted")
    return out


def unaccepted(deliveries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The deliveries the service never accepted. GitHub lists each attempt
    at a delivery, all with one `guid`; a delivery is accepted when any of
    its attempts was. For each one that was not, its latest attempt."""
    latest: dict[str, dict[str, Any]] = {}
    accepted: set[str] = set()
    for attempt in deliveries:
        guid = str(attempt.get("guid"))
        if 200 <= int(attempt.get("status_code") or 0) < 300:
            accepted.add(guid)
        if guid not in latest or str(attempt.get("delivered_at")) > str(latest[guid].get("delivered_at")):
            latest[guid] = attempt
    return [attempt for guid, attempt in latest.items() if guid not in accepted]


def host(settings: model.Settings, get: Fetch = fetch) -> list[str]:
    if settings.host is None:
        return ["the settings name no host"]
    prefix = settings.host.webhook_path.rsplit("/", 1)[0]
    status, body = get(f"https://{settings.host.address}{prefix}/health")
    if status != 200 or not isinstance(body, dict) or not body.get("ok"):
        return [f"the service's health address did not answer (HTTP {status})"]
    out = []
    if not body.get("recovered"):
        out.append("the service has not listed what arrived while it was stopped"
                   + (f" ({body.get('recovery_error')})" if body.get("recovery_error") else ""))
    return out


def app_facts(app_id: str, private_key: str, organization_name: str) -> dict[str, Any]:
    """Ask GitHub, as the App, about its installation, webhook, and deliveries."""
    from github import Auth, GithubIntegration, UnknownObjectException

    integration = GithubIntegration(auth=Auth.AppAuth(app_id, private_key))
    facts: dict[str, Any] = {}
    try:
        found = integration.get_org_installation(organization_name)
        facts["installation"] = found.raw_data
    except UnknownObjectException:
        facts["installation"] = None
    requester = integration.requester
    _, hook = requester.requestJsonAndCheck("GET", "/app/hook/config")
    facts["webhook_url"] = hook.get("url")
    _, deliveries = requester.requestJsonAndCheck("GET", "/app/hook/deliveries", parameters={"per_page": 50})
    facts["deliveries"] = list(deliveries)
    return facts


def redeliver(app_id: str, private_key: str) -> int:
    """Ask GitHub to send again each recent delivery the service never
    accepted (it was stopped, or not yet installed). Returns how many."""
    from github import Auth, GithubIntegration

    requester = GithubIntegration(auth=Auth.AppAuth(app_id, private_key)).requester
    _, deliveries = requester.requestJsonAndCheck("GET", "/app/hook/deliveries", parameters={"per_page": 100})
    again = unaccepted(list(deliveries))
    for attempt in again:
        requester.requestJsonAndCheck("POST", f"/app/hook/deliveries/{attempt['id']}/attempts")
    return len(again)
