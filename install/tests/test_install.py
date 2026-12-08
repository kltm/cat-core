from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from catcore.contracts import parse, validate
from catcore.install import check, host, manifest, setup
from catcore.install.organization import Repository

SETTINGS = parse(
    (Path(__file__).resolve().parents[2] / "contracts/examples/valid/settings.yaml").read_text(),
    "Settings",
)


@dataclass
class FakeOrganization:
    repositories: dict[str, Repository] = field(default_factory=dict)
    files: dict[tuple[str, str], str] = field(default_factory=dict)
    policy: dict[str, Any] = field(default_factory=lambda: {"enabled_repositories": "all", "allowed_actions": "all"})

    def repository(self, name: str) -> Repository | None:
        return self.repositories.get(name)

    def create_repository(self, name: str, description: str) -> None:
        self.repositories[name] = Repository(name=name, private=True, has_issues=True)

    def set_label(self, repository: str, name: str, color: str, description: str) -> None:
        self.repositories[repository].labels[name] = color

    def read_file(self, repository: str, path: str) -> str | None:
        return self.files.get((repository, path))

    def write_file(self, repository: str, path: str, content: str, message: str) -> None:
        self.files[(repository, path)] = content

    def actions_policy(self) -> dict[str, Any]:
        return self.policy

    def allow_reusable_workflows(self, pattern: str) -> None:
        self.policy.setdefault("patterns_allowed", []).append(pattern)


# ----- setup ------------------------------------------------------------------


def test_setup_creates_the_installation_and_a_second_run_changes_nothing() -> None:
    org = FakeOrganization()
    did = setup.setup(SETTINGS, org)
    assert "created the repository cat-operations" in did and "created the repository ledger" in did
    assert set(org.repositories["ledger"].labels) == {label["name"] for label in setup.labels()}
    assert validate(org.files[("cat-operations", "settings.yaml")], kind="Settings").ok
    assert ("ledger", ".github/ISSUE_TEMPLATE/request.yml") in org.files
    assert setup.setup(SETTINGS, org) == []
    assert check.organization(SETTINGS, org) == []


def test_setup_repairs_only_what_differs() -> None:
    org = FakeOrganization()
    setup.setup(SETTINGS, org)
    del org.repositories["ledger"].labels["status:done"]
    org.files[("cat-operations", "RUNBOOK.md")] = "edited"
    assert setup.setup(SETTINGS, org) == ["wrote cat-operations/RUNBOOK.md", "set the label status:done"]


def test_setup_adds_the_reusable_workflows_to_a_selected_list() -> None:
    org = FakeOrganization(policy={"enabled_repositories": "all", "allowed_actions": "selected",
                                   "patterns_allowed": []})
    did = setup.setup(SETTINGS, org)
    assert "allowed the reusable workflows example-owner/cat-core/.github/workflows/*@*" in did
    assert check.organization(SETTINGS, org) == []


def test_the_labels_cover_every_state_of_a_request() -> None:
    from catcore.contracts import model

    names = {label["name"] for label in setup.labels()}
    assert {f"status:{state.value}" for state in model.RequestState} <= names
    assert "contained" in names


# ----- check ------------------------------------------------------------------


def test_check_lists_what_differs_in_the_organization() -> None:
    org = FakeOrganization(policy={"enabled_repositories": "all", "allowed_actions": "local_only"})
    assert check.organization(SETTINGS, org) == [
        "the repository cat-operations does not exist",
        "the repository ledger does not exist",
        "the organization allows only its own actions and reusable workflows",
    ]
    org = FakeOrganization()
    setup.setup(SETTINGS, org)
    org.repositories["ledger"].private = False
    org.repositories["ledger"].has_issues = False
    org.files[("cat-operations", "settings.yaml")] = "kind: Settings\n"
    assert check.organization(SETTINGS, org) == [
        "the repository ledger is not private",
        "the ledger ledger has issues turned off",
        "cat-operations/settings.yaml is not a valid Settings",
    ]


GOOD_APP = {
    "installation": {
        "repository_selection": "all",
        "permissions": dict(manifest.PERMISSIONS),
        "events": list(manifest.EVENTS),
    },
    "webhook_url": "https://cat.example.org/blackboard/webhook",
    "deliveries": [{"status_code": 202}, {"status_code": 202}],
}


def test_check_of_the_app() -> None:
    assert check.app(SETTINGS, GOOD_APP) == []
    assert check.app(SETTINGS, {"installation": None}) == ["the App is not installed on example-org"]
    worse = json.loads(json.dumps(GOOD_APP))
    worse["installation"]["repository_selection"] = "selected"
    worse["installation"]["permissions"]["administration"] = "read"
    worse["installation"]["events"].remove("push")
    worse["webhook_url"] = "https://elsewhere.example.org/hook"
    worse["deliveries"].append({"status_code": 502})
    assert check.app(SETTINGS, worse) == [
        "the App is installed on selected repositories, not on all",
        "the App's permission administration is read, not write",
        "the App is not told of push events",
        "the App's webhook address differs from the settings",
        "1 of the App's last 3 deliveries were not accepted",
    ]


def test_check_asks_the_service_itself() -> None:
    asked: list[str] = []

    def answering(body: Any, status: int = 200):
        def get(url: str) -> tuple[int, Any]:
            asked.append(url)
            return status, body
        return get

    assert check.host(SETTINGS, answering({"ok": True, "recovered": True})) == []
    assert asked == ["https://cat.example.org/blackboard/health"]
    assert check.host(SETTINGS, answering(None, 502)) == [
        "the service's health address did not answer (HTTP 502)"]
    assert check.host(SETTINGS, answering({"ok": True, "recovered": False, "recovery_error": "X"})) == [
        "the service has not listed what arrived while it was stopped (X)"]


# ----- the App's manifest, and the host's files ---------------------------------


def test_the_manifest_asks_for_what_the_blackboard_needs_and_no_more() -> None:
    made = manifest.manifest(SETTINGS, name="example-blackboard", redirect_url="http://127.0.0.1:8792/registered")
    assert made["public"] is False
    assert made["hook_attributes"] == {"url": "https://cat.example.org/blackboard/webhook", "active": True}
    assert made["default_permissions"] == {
        "issues": "write", "contents": "write", "workflows": "write", "actions": "write",
        "administration": "write", "metadata": "read"}
    assert made["default_events"] == ["issues", "issue_comment", "push", "workflow_run"]


def test_the_page_posts_the_manifest_to_the_organization() -> None:
    made = manifest.manifest(SETTINGS, name='an "odd" name', redirect_url="http://127.0.0.1:8792/registered")
    page = manifest.page("example-org", made, "state123")
    assert 'action="https://github.com/organizations/example-org/settings/apps/new?state=state123"' in page
    # The manifest survives the page: what the browser sends is what was made.
    value = re.search(r'name="manifest" value="([^"]*)"', page).group(1)
    assert json.loads(html.unescape(value)) == made


def test_the_apps_secrets_are_written_for_their_owner_only(tmp_path: Path) -> None:
    written = manifest.save(tmp_path / "app", {
        "id": 12345, "slug": "example-blackboard", "pem": "-----BEGIN KEY-----\nx\n-----END KEY-----",
        "webhook_secret": "not-a-real-secret"})
    assert sorted(p.name for p in written) == sorted(manifest.FILES)
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in written)
    assert (tmp_path / "app").stat().st_mode & 0o777 == 0o700
    assert (tmp_path / "app" / "app-id").read_text() == "12345\n"


def test_the_hosts_files() -> None:
    files = host.render(SETTINGS)
    unit = files["cat-blackboard.service"]
    assert "User=cat-blackboard" in unit and "--host 127.0.0.1 --port 8791" in unit
    assert "handle /blackboard/*" in files["Caddyfile.lines"]
    script = files["install-blackboard.sh"]
    assert "git+https://github.com/example-owner/cat-core@v0.1.0#subdirectory=rules" in script
    assert "install -m 0640 -o root -g cat-blackboard" in script
    # The script names what it changes, in its first lines.
    assert script.splitlines()[1].startswith("# Installs the blackboard service at v0.1.0")


def test_the_issue_form_is_a_form() -> None:
    form = yaml.safe_load(setup.ledger_files()[".github/ISSUE_TEMPLATE/request.yml"])
    assert form["name"] == "Request" and form["body"][0]["type"] == "textarea"
