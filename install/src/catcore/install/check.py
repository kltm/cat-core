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
from datetime import date
from typing import Any

import yaml
from catcore.contracts import model, validate

from . import machines, manifest, setup
from .organization import Organization
from .slack import SCOPES as SLACK_SCOPES

#: (url) -> (HTTP status, parsed JSON or None)
Fetch = Callable[[str], tuple[int, Any]]

#: A credential that expires within this many days is listed.
EXPIRES_SOON_DAYS = 30

#: What the group grants cat to do by itself, in `lab-intent`. The service
#: reads it with `catcore.blackboard.documents`; `install` depends on the
#: contracts alone, so the few lines it needs of that reading are here.
RESOURCES = "RESOURCES.md"


def _front_matter(text: str) -> dict | None:
    """The data between the two `---` lines at the top of a document. None
    when there is none, or it is not a mapping. The service's own copy of
    this is `documents.front_matter`."""
    lines = text.lstrip("﻿").splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    end = next((at for at, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if end is None:
        return None
    try:
        data = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else None


def fetch(url: str) -> tuple[int, Any]:
    request = urllib.request.Request(url, headers={"User-Agent": "cat-core-install"})
    try:
        with urllib.request.urlopen(request, timeout=15) as reply:
            return reply.status, json.loads(reply.read() or b"null")
    except urllib.error.HTTPError as err:
        return err.code, None
    except (urllib.error.URLError, TimeoutError, ValueError):
        return 0, None


def _behind(kept: str, shipped: str) -> tuple[str, str] | None:
    """The version of a class definition the installation holds and the one
    this release ships, when the installation's is the older; None when it
    is the same or newer.

    A class is the group's to edit, so a difference in the file says
    nothing by itself. What says the definition has moved on is the number
    the release raises, and until the installation has it a rule that reads
    a field the newer definition carries does nothing at all: C-BRAIN ran
    `Researcher` at version 2 for a day after version 3 added the field
    that refuses a Brief naming no page, and two runs were spent on Briefs
    that could never be carried out (2026-12-13, requests 84 and 85).
    """
    try:
        here, ships = yaml.safe_load(kept), yaml.safe_load(shipped)
    except yaml.YAMLError:
        return None
    if not isinstance(here, dict) or not isinstance(ships, dict):
        return None
    one, two = str(here.get("version", "")), str(ships.get("version", ""))
    try:
        return (one, two) if int(one) < int(two) else None
    except ValueError:
        # A version that is not a number is the group's own; only an
        # unequal pair of numbers is read as behind.
        return None


def reporting_rhythm(settings: model.Settings, org: Organization) -> list[str]:
    """Whether how long cat works before reporting can hold a run the grant
    permits.

    They are set in two places by two people and nothing in the system
    relates them: `cat.report_every_s` is in the settings, and how long a run
    may take is in the group's RESOURCES, bounded by `limits.run_time_s`.
    C-BRAIN kept two hours from its first small grant while the grant moved
    to a day's window with six-hour runs, so cat called a meeting on itself
    two hours into a stretch of live work, with nobody having asked for one
    (2026-12-16). A stretch shorter than one run it is allowed to start ends
    on the clock whatever the work is doing."""
    cat = settings.cat
    if cat is None or not getattr(cat, "report_every_s", None):
        # Left out, a stretch has no length: cat reports when the work wraps
        # or a person asks, and there is nothing to read against the grant.
        return []
    raw = org.read_file(setup.DOCUMENTS, RESOURCES)
    if raw is None:
        return []
    front = _front_matter(raw)
    if front is None or not validate(front, kind="Resources").ok:
        # A grant that cannot be read is the blackboard's to refuse by name,
        # and `check` says nothing a person could not act on here.
        return []
    granted = model.Resources.model_validate(front)
    longest = min(x for x in (granted.run_time_s, settings.limits.run_time_s) if x)
    if cat.report_every_s < longest:
        return [(f"cat reports every {cat.report_every_s}s and a run may take {longest}s: "
                 f"a stretch is shorter than one run it may start, so cat reports and holds "
                 f"while the work it started is still going ({setup.DOCUMENTS}/{RESOURCES} "
                 f"grants the run time; cat.report_every_s is in the settings)")]
    return []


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
    for name in (setup.DOCUMENTS, setup.NOTEBOOK) if settings.cat is not None else ():
        if org.repository(name) is None:
            out.append(f"the repository {name} does not exist")
    out += reporting_rhythm(settings, org)
    for listed in settings.kit_repositories or []:
        owner, _, name = listed.partition("/")
        if owner == settings.organization and org.repository(name) is None:
            out.append(f"the kit repository {name} does not exist")
    if settings.services:
        # A run at an outside service is given the service's key by the name of an organization secret.
        secrets = set(org.secret_names())
        out += [f"the organization has no secret {one.key_secret}, the key of the outside service {one.name}"
                for one in settings.services if one.key_secret not in secrets]
    if settings.web_search is not None and settings.web_search.key_secret not in set(org.secret_names()):
        out.append(f"the organization has no secret {settings.web_search.key_secret}, the key of runs' web search")
    if settings.cloud is not None and org.repository(setup.OPERATIONS) is not None:
        # What the lines that handle run machines need beside them.
        kept = org.read_file(setup.OPERATIONS, machines.WORKFLOW)
        if kept is None:
            out.append(f"{setup.OPERATIONS} has no {machines.WORKFLOW}")
        elif kept != machines.calling_lines(settings):
            out.append(f"{setup.OPERATIONS}/{machines.WORKFLOW} differs from what the settings give")
        named = org.cloud_name(setup.OPERATIONS)
        if not machines.named_by_the_workflow(named):
            out.append(f"{setup.OPERATIONS}'s jobs are not named to the cloud by the workflow they run")
        variables = set(org.variable_names())
        out += [f"the organization has no variable {name}, an id of the cloud sign-in"
                for name in machines.SIGN_IN if name not in variables]
        if machines.APP_ID not in set(org.repository_variable_names(setup.OPERATIONS)):
            out.append(f"{setup.OPERATIONS} has no variable {machines.APP_ID}, the id of the App a run's token is minted from")
        if machines.APP_KEY not in set(org.repository_secret_names(setup.OPERATIONS)):
            out.append(f"{setup.OPERATIONS} has no secret {machines.APP_KEY}, the key of the App a run's token is minted from")
    if org.repository(setup.OPERATIONS) is not None:
        kept = org.read_file(setup.OPERATIONS, "settings.yaml")
        if kept is None:
            out.append(f"{setup.OPERATIONS} holds no settings.yaml")
        elif not validate(kept, kind="Settings").ok:
            out.append(f"{setup.OPERATIONS}/settings.yaml is not a valid Settings")
        elif kept != setup.operations_files(settings)["settings.yaml"]:
            out.append(f"{setup.OPERATIONS}/settings.yaml differs from the settings given")
    if org.repository(setup.TEMPLATES) is not None:
        for path, shipped in setup.templates_files().items():
            if not path.startswith("classes/"):
                continue
            kept = org.read_file(setup.TEMPLATES, path)
            if kept is None:
                out.append(f"{setup.TEMPLATES} has no {path}")
            elif not validate(kept, kind="RunnerClassDefinition").ok:
                out.append(f"{setup.TEMPLATES}/{path} is not a valid class definition")
            elif (behind := _behind(kept, shipped)) is not None:
                here, ships = behind
                out.append(f"{setup.TEMPLATES}/{path} is version {here} and this release ships version {ships}: "
                           f"a rule that reads what the newer definition says does nothing here "
                           f"(`update --refresh-classes` writes it, over any edit of the group's)")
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


def credentials(settings: model.Settings, org: Organization, health: dict[str, Any] | None,
                today: date | None = None) -> list[str]:
    """Where the installation's credentials differ from its inventory: one
    that is listed and not there, and one that has expired or is about to.
    `health` is the blackboard's own answer, which names the files it
    holds; without it the host's files are not checked."""
    kept = org.read_file(setup.OPERATIONS, setup.INVENTORY)
    if kept is None:
        return [f"{setup.OPERATIONS} holds no {setup.INVENTORY}"]
    if not validate(kept, kind="CredentialInventory").ok:
        return [f"{setup.OPERATIONS}/{setup.INVENTORY} is not a valid inventory"]
    inventory = model.CredentialInventory.model_validate(yaml.safe_load(kept))
    today = today or date.today()
    secrets = set(org.secret_names())
    on_host = set(health.get("credentials") or []) if health else None
    out: list[str] = []
    for item in inventory.credentials:
        if item.kind == "organization-secret" and item.name not in secrets:
            out.append(f"the organization has no secret {item.name}")
        if item.kind == "host-file" and item.used_by == "blackboard" and on_host is not None and item.name not in on_host:
            out.append(f"the blackboard's host has no {item.name}")
        if item.expires is not None:
            days = (item.expires - today).days
            if days < 0:
                out.append(f"{item.name} expired on {item.expires}")
            elif days <= EXPIRES_SOON_DAYS:
                out.append(f"{item.name} expires on {item.expires}, in {days} day(s)")
    return out


def app(settings: model.Settings, facts: dict[str, Any], role: str = "blackboard", since: str = "") -> list[str]:
    """`facts` is what GitHub says of an App: its installation on the
    organization, its webhook's address, and its last deliveries. With the
    role `cat` it is checked as cat's own App, and each line says so.
    `since` is when cat's service started: cat asks the blackboard on start
    for what was said while it was not running, so a delivery from before
    then is not one it still needs."""
    cat = role == "cat"
    out: list[str] = []
    installation = facts.get("installation")
    if installation is None:
        out.append(f"the App is not installed on {settings.organization}")
    else:
        if installation.get("repository_selection") != "all":
            out.append("the App is installed on selected repositories, not on all")
        have = installation.get("permissions") or {}
        for name, level in (manifest.CAT_PERMISSIONS if cat else manifest.PERMISSIONS).items():
            if have.get(name) != level and not (level == "read" and have.get(name) == "write"):
                out.append(f"the App's permission {name} is {have.get(name) or 'absent'}, not {level}")
        for event in manifest.CAT_EVENTS if cat else manifest.EVENTS:
            if event not in (installation.get("events") or []):
                out.append(f"the App is not told of {event} events")
        if settings.host is not None:
            address = (f"https://{settings.host.address}{manifest.CAT_WEBHOOK_PATH}" if cat
                       else manifest.webhook_url(settings))
            if facts.get("webhook_url") != address:
                out.append("the App's webhook address differs from the settings")
        deliveries = [d for d in facts.get("deliveries") or []
                      if not since or str(d.get("delivered_at") or "")[:19] >= since[:19]]
        refused = unaccepted(deliveries)
        if refused:
            sent = len({d.get("guid") for d in deliveries})
            which = f"{sent} deliveries since cat started" if since else f"last {sent} deliveries"
            out.append(f"{len(refused)} of the App's {which} were not accepted")
    return [f"cat's App: {line}" for line in out] if cat else out


#: Where cat answers about itself, on the installation's host.
CAT_HEALTH_PATH = "/cat/health"


def cat_started(settings: model.Settings, get: Fetch = fetch) -> str:
    """When cat's service started, by its own account; empty when it gave none."""
    if settings.host is None:
        return ""
    status, body = get(f"https://{settings.host.address}{CAT_HEALTH_PATH}")
    return str(body.get("started_at") or "") if status == 200 and isinstance(body, dict) else ""


def cat_host(settings: model.Settings, get: Fetch = fetch, settings_sha256: str = "",
             inventory: str | None = None) -> list[str]:
    """Where cat's own service differs: whether it answers, the release it
    runs, the settings it holds, and, given the installation's inventory of
    credentials, the files it should hold and does not."""
    if settings.host is None:
        return ["the settings name no host"]
    status, body = get(f"https://{settings.host.address}{CAT_HEALTH_PATH}")
    if status != 200 or not isinstance(body, dict):
        return [f"cat's health address did not answer (HTTP {status})"]
    out = []
    if not body.get("ok"):
        out.append("cat's service has not started"
                   + (f" ({body.get('start_error')})" if body.get("start_error") else ""))
    if body.get("release") and body["release"] != settings.core.tag:
        out.append(f"cat runs {body['release']}; the settings name {settings.core.tag}")
    if settings_sha256 and body.get("settings_sha256") and body["settings_sha256"] != settings_sha256:
        out.append("cat's settings are not the settings given")
    if inventory is not None and validate(inventory, kind="CredentialInventory").ok:
        held = set(body.get("credentials") or [])
        for item in model.CredentialInventory.model_validate(yaml.safe_load(inventory)).credentials:
            if item.kind == "host-file" and item.used_by == "cat" and item.name not in held:
                out.append(f"cat's host has no {item.name}")
    return out


#: Where Slack says whom a token belongs to.
SLACK_AUTH_TEST = "https://slack.com/api/auth.test"
#: How Slack's tokens begin. The signing secret is not a token.
SLACK_TOKEN_PREFIXES = ("xoxb-", "xoxp-", "xapp-", "xoxe")


def slack_facts(token: str) -> dict[str, Any]:
    """What Slack says of cat's token: whether it accepts it, and the scopes
    the token carries. Names the kind of failure, never the token."""
    request = urllib.request.Request(
        SLACK_AUTH_TEST, data=b"", headers={"Authorization": f"Bearer {token}", "User-Agent": "cat-core-install"})
    try:
        with urllib.request.urlopen(request, timeout=15) as reply:
            body = json.loads(reply.read() or b"null") or {}
            scopes = reply.headers.get("x-oauth-scopes") or ""
    except (urllib.error.URLError, TimeoutError, ValueError) as err:
        return {"ok": False, "error": type(err).__name__}
    return {"ok": bool(body.get("ok")), "error": str(body.get("error") or ""),
            "scopes": [one.strip() for one in scopes.split(",") if one.strip()]}


def slack_token(facts: dict[str, Any], signing_secret: str = "") -> list[str]:
    """Where cat's two Slack files differ from the app the manifest
    describes. `facts` is what Slack says of the token."""
    out: list[str] = []
    if not facts.get("ok"):
        out.append(f"Slack does not accept cat's token ({facts.get('error') or 'no reason given'})")
    else:
        have = set(facts.get("scopes") or [])
        out += [f"cat's Slack token lacks the scope {scope}" for scope in SLACK_SCOPES if scope not in have]
        beyond = sorted(have - set(SLACK_SCOPES))
        if beyond:
            out.append(f"cat's Slack token carries more than the manifest asks for: {', '.join(beyond)}")
    if signing_secret.startswith(SLACK_TOKEN_PREFIXES):
        out.append("cat's slack-signing-secret holds a Slack token, not the app's signing secret")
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


def health(settings: model.Settings, get: Fetch = fetch) -> dict[str, Any] | None:
    """The blackboard's own answer about itself, or None when it gave none."""
    if settings.host is None:
        return None
    prefix = settings.host.webhook_path.rsplit("/", 1)[0]
    status, body = get(f"https://{settings.host.address}{prefix}/health")
    return body if status == 200 and isinstance(body, dict) else None


def host(settings: model.Settings, get: Fetch = fetch, settings_sha256: str = "") -> list[str]:
    """`settings_sha256` is the checksum of the settings file given; with
    it, a host that holds other settings is listed."""
    if settings.host is None:
        return ["the settings name no host"]
    prefix = settings.host.webhook_path.rsplit("/", 1)[0]
    status, body = get(f"https://{settings.host.address}{prefix}/health")
    if status != 200 or not isinstance(body, dict) or not body.get("ok"):
        return [f"the service's health address did not answer (HTTP {status})"]
    out = []
    if body.get("release") and body["release"] != settings.core.tag:
        out.append(f"the host runs {body['release']}; the settings name {settings.core.tag}")
    if settings_sha256 and body.get("settings_sha256") and body["settings_sha256"] != settings_sha256:
        out.append("the host's settings are not the settings given")
    if not body.get("recovered"):
        out.append("the service has not listed what arrived while it was stopped"
                   + (f" ({body.get('recovery_error')})" if body.get("recovery_error") else ""))
    return out


def notebook_app(facts: dict[str, Any]) -> list[str]:
    """`facts` is what GitHub says of the App cat's notebook is written
    with: it writes contents, on chosen repositories and not on all."""
    installation = facts.get("installation")
    if installation is None:
        return ["the notebook's App is not installed on the organization"]
    out = []
    if installation.get("repository_selection") != "selected":
        out.append("the notebook's App is installed on all repositories, not on cat-notebook alone")
    have = installation.get("permissions") or {}
    if have.get("contents") != "write":
        out.append(f"the notebook's App's permission contents is {have.get('contents') or 'absent'}, not write")
    more = sorted(set(have) - set(manifest.NOTEBOOK_PERMISSIONS))
    if more:
        out.append("the notebook's App may do more than write contents: " + ", ".join(more))
    return out


def app_facts(app_id: str, private_key: str, organization_name: str, *, hook: bool = True) -> dict[str, Any]:
    """Ask GitHub, as the App, about its installation, webhook, and deliveries."""
    from github import Auth, GithubIntegration, UnknownObjectException

    integration = GithubIntegration(auth=Auth.AppAuth(app_id, private_key))
    facts: dict[str, Any] = {}
    try:
        found = integration.get_org_installation(organization_name)
        facts["installation"] = found.raw_data
    except UnknownObjectException:
        facts["installation"] = None
    if not hook:
        return facts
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
