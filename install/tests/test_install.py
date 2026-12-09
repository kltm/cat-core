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
    descriptions: dict[str, str] = field(default_factory=dict)
    policy: dict[str, Any] = field(default_factory=lambda: {"enabled_repositories": "all", "allowed_actions": "all"})

    def repository(self, name: str) -> Repository | None:
        return self.repositories.get(name)

    def create_repository(self, name: str, description: str) -> None:
        self.repositories[name] = Repository(name=name, private=True, has_issues=True)
        self.descriptions[name] = description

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

    running: list[int] = field(default_factory=list)

    def in_progress(self, repository: str) -> list[int]:
        return list(self.running)

    secrets: list[str] = field(default_factory=list)

    def secret_names(self) -> list[str]:
        return list(self.secrets)


# ----- setup ------------------------------------------------------------------


def test_setup_creates_the_installation_and_a_second_run_changes_nothing() -> None:
    org = FakeOrganization()
    did = setup.setup(SETTINGS, org)
    assert "created the repository cat-operations" in did and "created the repository ledger" in did
    assert "created the repository runner-templates" in did
    assert validate(org.files[("runner-templates", "classes/Researcher.yaml")], kind="RunnerClassDefinition").ok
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
        "the repository runner-templates does not exist",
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
    "deliveries": [{"guid": "a", "status_code": 202}, {"guid": "b", "status_code": 202}],
}


def test_check_of_the_app() -> None:
    assert check.app(SETTINGS, GOOD_APP) == []
    assert check.app(SETTINGS, {"installation": None}) == ["the App is not installed on example-org"]
    worse = json.loads(json.dumps(GOOD_APP))
    worse["installation"]["repository_selection"] = "selected"
    worse["installation"]["permissions"]["administration"] = "read"
    worse["installation"]["events"].remove("push")
    worse["webhook_url"] = "https://elsewhere.example.org/hook"
    worse["deliveries"].append({"guid": "c", "status_code": 502})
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


# ----- found by review ------------------------------------------------------------

CONVERSION = {"id": 12345, "slug": "example-blackboard", "pem": "-----BEGIN KEY-----\nx\n-----END KEY-----",
              "webhook_secret": "not-a-real-secret"}


def test_the_apps_files_are_never_written_over_or_followed(tmp_path: Path) -> None:
    import pytest

    directory = tmp_path / "app"
    directory.mkdir(mode=0o755)
    elsewhere = tmp_path / "elsewhere"
    (directory / "app-key.pem").symlink_to(elsewhere)
    with pytest.raises(FileExistsError, match="app-key.pem"):
        manifest.save(directory, CONVERSION)
    assert not elsewhere.exists() and not (directory / "app-id").exists()
    (directory / "app-key.pem").unlink()
    manifest.save(directory, CONVERSION)
    assert directory.stat().st_mode & 0o777 == 0o700
    with pytest.raises(FileExistsError):
        manifest.save(directory, CONVERSION)


def _browser(answers: list[int], *, wrong_first: bool = False):
    """Stands in for the operator's browser: reads the page it is given, as
    GitHub would be sent it, and comes back with a code."""
    import threading
    import urllib.error
    import urllib.parse
    import urllib.request

    def open_page(uri: str) -> None:
        path = Path(urllib.parse.urlparse(uri).path)
        assert path.stat().st_mode & 0o777 == 0o600 and path.parent.stat().st_mode & 0o777 == 0o700
        text = path.read_text()
        state = re.search(r"apps/new\?state=([A-Za-z0-9_-]+)", text).group(1)
        made = json.loads(html.unescape(re.search(r'name="manifest" value="([^"]*)"', text).group(1)))

        def come_back() -> None:
            for given in (["wrong"] if wrong_first else []) + [state]:
                url = f"{made['redirect_url']}?code=abc123&state={given}"
                try:
                    with urllib.request.urlopen(url, timeout=5) as reply:
                        answers.append(reply.status)
                except urllib.error.HTTPError as err:
                    answers.append(err.code)

        threading.Thread(target=come_back, daemon=True).start()

    return open_page


def test_registration_from_the_page_to_the_files(tmp_path: Path) -> None:
    answers: list[int] = []
    exchanged: list[str] = []

    def convert(code: str) -> dict:
        exchanged.append(code)
        return CONVERSION

    done = manifest.register(SETTINGS, tmp_path / "app", name="example-blackboard", port=8793,
                             open_page=_browser(answers, wrong_first=True), convert=convert)
    # An answer with another state is not taken; the right one is.
    assert answers == [404, 200] and exchanged == ["abc123"]
    assert done == {
        "slug": "example-blackboard",
        "install_at": "https://github.com/organizations/example-org/settings/apps/example-blackboard/installations",
    }
    assert (tmp_path / "app" / "webhook-secret").read_text() == "not-a-real-secret\n"


def test_nothing_is_registered_when_the_apps_files_are_already_there(tmp_path: Path) -> None:
    import pytest

    directory = tmp_path / "app"
    manifest.save(directory, CONVERSION)
    opened: list[str] = []
    with pytest.raises(FileExistsError):
        manifest.register(SETTINGS, directory, name="x", port=8794, open_page=opened.append)
    assert opened == []


def test_the_script_removes_the_copies_it_was_given_and_quotes_what_it_is_given() -> None:
    script = host.render(SETTINGS)["install-blackboard.sh"]
    assert 'release="/opt/cat-core/v0.1.0"' in script
    assert 'cmp -s "$here/$f" /etc/cat-blackboard/$f; then rm -f "$here/$f"' in script
    assert "useradd --system --user-group" in script
    assert "PrivateDevices=true" in host.render(SETTINGS)["cat-blackboard.service"]
    assert "max_size 26MB" in host.render(SETTINGS)["Caddyfile.lines"]


def test_a_note_is_added_to_the_description_of_what_setup_creates() -> None:
    org = FakeOrganization()
    setup.setup(SETTINGS, org, note="on trial")
    assert org.descriptions["ledger"] == "The ledger: requests, and the blackboard's replies (on trial)"
    assert org.descriptions["cat-operations"].endswith("(on trial)")


def test_a_delivery_is_accepted_when_any_attempt_at_it_was() -> None:
    attempts = [
        {"id": 3, "guid": "x", "status_code": 202, "delivered_at": "2026-12-09T02:00:00Z", "redelivery": True},
        {"id": 1, "guid": "x", "status_code": 404, "delivered_at": "2026-12-09T01:00:00Z"},
        {"id": 2, "guid": "y", "status_code": 404, "delivered_at": "2026-12-09T01:00:00Z"},
        {"id": 4, "guid": "y", "status_code": 502, "delivered_at": "2026-12-09T01:30:00Z", "redelivery": True},
        {"id": 5, "guid": "z", "status_code": 202, "delivered_at": "2026-12-09T01:40:00Z"},
    ]
    # Only y was never accepted, and it is named by its latest attempt.
    assert [a["id"] for a in check.unaccepted(attempts)] == [4]
    facts = json.loads(json.dumps(GOOD_APP)) | {"deliveries": attempts}
    assert check.app(SETTINGS, facts) == ["1 of the App's last 3 deliveries were not accepted"]


def test_a_class_the_group_edited_is_not_written_over_and_a_broken_one_is_reported() -> None:
    org = FakeOrganization()
    setup.setup(SETTINGS, org, extra_classes={"Careless.yaml": "kind: RunnerClassDefinition\n"})
    assert ("runner-templates", "classes/Careless.yaml") in org.files
    org.files[("runner-templates", "classes/Researcher.yaml")] = "edited by the group"
    assert setup.setup(SETTINGS, org) == []
    assert org.files[("runner-templates", "classes/Researcher.yaml")] == "edited by the group"
    assert check.organization(SETTINGS, org) == [
        "runner-templates/classes/Researcher.yaml is not a valid class definition"]


def test_the_classes_as_shipped_are_written_over_only_when_asked() -> None:
    org = FakeOrganization()
    setup.setup(SETTINGS, org)
    org.files[("runner-templates", "classes/Researcher.yaml")] = "an older version of the class"
    assert setup.setup(SETTINGS, org) == []
    assert setup.setup(SETTINGS, org, refresh_classes=True) == ["wrote runner-templates/classes/Researcher.yaml"]
    assert "engine: reader" in org.files[("runner-templates", "classes/Researcher.yaml")]


def test_the_host_script_installs_the_model_package_and_the_models_key_when_there_is_one() -> None:
    script = host.render(SETTINGS)["install-blackboard.sh"]
    assert "#subdirectory=model" in script
    assert "for f in settings.yaml app-id app-key.pem webhook-secret model-key; do" in script


def test_the_host_script_brings_the_hazard_directive_when_the_settings_name_one() -> None:
    named = SETTINGS.model_copy(update={"hazard_directive": "hazard-directive.yaml"})
    script = host.render(named)["install-blackboard.sh"]
    assert "for f in settings.yaml app-id cat-blackboard.service hazard-directive.yaml; do" in script
    assert "for f in settings.yaml app-id app-key.pem webhook-secret model-key hazard-directive.yaml; do" in script


# ----- update, and cat's App -------------------------------------------------------


def test_an_update_waits_for_runs_unless_told_not_to() -> None:
    from catcore.install import update

    org = FakeOrganization()
    setup.setup(SETTINGS, org)
    org.running = [7]

    def health(url: str) -> tuple[int, Any]:
        return 200, {"ok": True, "release": "v0.0.9", "recovered": True}

    plan, did = update.update(SETTINGS, org, get=health)
    assert (plan.host_release, plan.release, plan.running, plan.host_differs) == ("v0.0.9", SETTINGS.core.tag, [7], True)
    assert did is None  # nothing was changed
    plan, did = update.update(SETTINGS, org, wait=False, get=health)
    assert did == []  # the organization was already as this release sets it up
    org.repositories[SETTINGS.ledger].labels.pop("kind:incident")
    org.running = []
    assert update.update(SETTINGS, org, get=health)[1] == ["set the label kind:incident"]


def test_check_says_when_the_host_runs_another_release() -> None:
    def health(url: str) -> tuple[int, Any]:
        return 200, {"ok": True, "release": "v0.0.9", "recovered": True}

    assert check.host(SETTINGS, health) == [f"the host runs v0.0.9; the settings name {SETTINGS.core.tag}"]


def test_cats_app_reads_everything_and_writes_only_issues() -> None:
    made = manifest.manifest(SETTINGS, name="example-cat", redirect_url="http://127.0.0.1:1/registered", role="cat")
    assert made["default_permissions"] == {"issues": "write", "contents": "read", "metadata": "read"}
    assert made["default_events"] == ["issues", "issue_comment"]
    assert made["hook_attributes"]["url"] == "https://cat.example.org/cat/webhook"
    blackboard = manifest.manifest(SETTINGS, name="example-blackboard", redirect_url="http://127.0.0.1:1/registered")
    assert blackboard["default_permissions"]["contents"] == "write"


def test_the_inventory_of_credentials_is_written_once_and_checked() -> None:
    from datetime import date

    org = FakeOrganization()
    assert "wrote cat-operations/credentials.yaml" in setup.setup(SETTINGS, org)
    kept = org.files[("cat-operations", "credentials.yaml")]
    assert validate(kept, kind="CredentialInventory").ok and "MODEL_API_KEY" in kept
    # The group adds to it, and a second setup leaves it as they made it.
    edited = kept + ("- name: slack-token\n  kind: host-file\n  used_by: cat\n"
                     "  purpose: The token cat reaches Slack with.\n  expires: 2026-12-20\n")
    org.files[("cat-operations", "credentials.yaml")] = edited
    assert setup.setup(SETTINGS, org) == [] and org.files[("cat-operations", "credentials.yaml")] == edited

    health = {"credentials": ["app-key.pem", "webhook-secret"]}
    found = check.credentials(SETTINGS, org, health, today=date(2026, 12, 9))
    assert found == ["the blackboard's host has no model-key", "the organization has no secret MODEL_API_KEY",
                     "slack-token expires on 2026-12-20, in 11 day(s)"]
    org.secrets = ["MODEL_API_KEY"]
    health["credentials"].append("model-key")
    assert check.credentials(SETTINGS, org, health, today=date(2027, 1, 5)) == ["slack-token expired on 2026-12-20"]
    # Without the service's answer the host's files are not judged.
    assert check.credentials(SETTINGS, org, None, today=date(2026, 11, 1)) == []


def test_a_host_that_holds_other_settings_is_listed_and_updated() -> None:
    from catcore.install import update

    def health(url: str) -> tuple[int, Any]:
        return 200, {"ok": True, "release": SETTINGS.core.tag, "recovered": True, "settings_sha256": "a" * 64}

    assert check.host(SETTINGS, health, settings_sha256="a" * 64) == []
    assert check.host(SETTINGS, health, settings_sha256="b" * 64) == ["the host's settings are not the settings given"]
    org = FakeOrganization()
    setup.setup(SETTINGS, org)
    same, _ = update.update(SETTINGS, org, get=health, settings_sha256="a" * 64)
    other, _ = update.update(SETTINGS, org, get=health, settings_sha256="b" * 64)
    assert (same.host_differs, other.host_differs, other.settings_differ) == (False, True, True)
