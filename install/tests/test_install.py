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

    #: The example settings name one outside service, whose key is this secret.
    secrets: list[str] = field(default_factory=lambda: ["OUTSIDE_SERVICE_KEY", "WEB_SEARCH_KEY"])

    def secret_names(self) -> list[str]:
        return list(self.secrets)

    #: The example settings name a cloud: these are what its machines' workflow needs beside it.
    variables: list[str] = field(default_factory=lambda: ["AZURE_CLIENT_ID", "AZURE_TENANT_ID", "AZURE_SUBSCRIPTION_ID"])
    repository_secrets: dict[str, list[str]] = field(
        default_factory=lambda: {"cat-operations": ["CAT_BLACKBOARD_APP_KEY"]})
    repository_variables: dict[str, list[str]] = field(
        default_factory=lambda: {"cat-operations": ["CAT_BLACKBOARD_APP_ID"]})

    #: How GitHub names each repository's jobs to a cloud; its default until it is set.
    cloud_names: dict[str, dict[str, Any]] = field(default_factory=dict)

    def cloud_name(self, repository: str) -> dict[str, Any]:
        return {"use_default": True, "sub_claim_prefix": f"repo:example-org@1/{repository}@2",
                **self.cloud_names.get(repository, {})}

    def set_cloud_name(self, repository: str, keys: list[str]) -> None:
        self.cloud_names[repository] = {"use_default": False, "include_claim_keys": list(keys),
                                        "use_immutable_subject": True}

    def variable_names(self) -> list[str]:
        return list(self.variables)

    def repository_secret_names(self, repository: str) -> list[str]:
        return list(self.repository_secrets.get(repository, []))

    def repository_variable_names(self, repository: str) -> list[str]:
        return list(self.repository_variables.get(repository, []))

    keys: dict[str, list[str]] = field(default_factory=dict)

    def deploy_keys(self, repository: str) -> list[str]:
        return list(self.keys.get(repository, []))

    def add_deploy_key(self, repository: str, title: str, key: str) -> None:
        self.keys.setdefault(repository, []).append(key)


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


def test_setup_makes_the_place_for_lab_and_intent_and_never_writes_either() -> None:
    org = FakeOrganization()
    did = setup.setup(SETTINGS, org)
    assert "created the repository lab-intent" in did and "wrote lab-intent/README.md" in did
    assert [path for name, path in org.files if name == "lab-intent"] == ["README.md"]
    # What the group wrote, its own words about the place included, stays.
    org.files[("lab-intent", "LAB.md")] = "who we are"
    org.files[("lab-intent", "README.md")] = "the group's own words"
    assert setup.setup(SETTINGS, org) == []
    assert org.files[("lab-intent", "LAB.md")] == "who we are"
    assert org.files[("lab-intent", "README.md")] == "the group's own words"
    del org.files[("lab-intent", "README.md")]
    assert setup.setup(SETTINGS, org) == ["wrote lab-intent/README.md"]


def test_an_installation_with_no_cat_gets_no_place_for_lab_and_intent() -> None:
    org = FakeOrganization()
    alone = SETTINGS.model_copy(update={"cat": None})
    assert not [line for line in setup.setup(alone, org) if "lab-intent" in line]
    assert "lab-intent" not in org.repositories
    assert check.organization(alone, org) == []


def test_the_place_setup_makes_is_the_one_cat_reads() -> None:
    from catcore.blackboard import documents

    assert setup.DOCUMENTS == documents.REPOSITORY
    said = setup.documents_files()["README.md"]
    assert all(name in said for name in documents.FILES.values())
    assert f"{documents.LIMIT:,}" in said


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
        "the repository lab-intent does not exist",
        "the repository cat-notebook does not exist",
        "the kit repository kits does not exist",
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
    # The removal names its target so that an empty name stops the script and removes nothing.
    assert 'cmp -s "$here/$f" /etc/cat-blackboard/$f; then rm -f -- "${here:?}/${f:?}"' in script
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


def test_a_class_older_than_the_one_shipped_is_reported() -> None:
    # C-BRAIN ran Researcher at version 2 for a day after version 3 added the
    # field that refuses a Brief naming no page; nothing said so, and two runs
    # were spent on Briefs that could never be carried out. Version 4 is the
    # one that gave the class a machine to work on, which an installation
    # also does not get until the class is written.
    org = FakeOrganization()
    setup.setup(SETTINGS, org)
    shipped = org.files[("runner-templates", "classes/Researcher.yaml")]
    assert 'version: "4"' in shipped
    assert check.organization(SETTINGS, org) == []
    org.files[("runner-templates", "classes/Researcher.yaml")] = shipped.replace(
        'version: "4"', 'version: "2"').replace("runtimes: [cloud-vm, actions-job]", "runtimes: [actions-job]")
    noted = check.organization(SETTINGS, org)
    assert len(noted) == 1
    assert noted[0].startswith("runner-templates/classes/Researcher.yaml is version 2 and this release ships "
                              "version 4")
    assert "--refresh-classes" in noted[0]
    # A version of the group's own is not a number, and is not read as behind.
    org.files[("runner-templates", "classes/Researcher.yaml")] = shipped.replace('version: "4"', 'version: "ours"')
    assert check.organization(SETTINGS, org) == []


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


def test_an_update_looks_at_cats_service_too() -> None:
    from catcore.install import update

    def answers(**body: Any):
        return lambda url: (200, {"ok": True, **body}) if url.endswith("/cat/health") else (404, None)

    # cat at an older release, or with other settings, is to be updated; at this one, not.
    old = update.look_at_cat(SETTINGS, answers(release="v0.0.9"))
    assert old is not None and old.host_release == "v0.0.9" and old.host_differs
    same = update.look_at_cat(SETTINGS, answers(release="v0.1.0", settings_sha256="a"), settings_sha256="a")
    assert same is not None and not same.host_differs
    other = update.look_at_cat(SETTINGS, answers(release="v0.1.0", settings_sha256="a"), settings_sha256="b")
    assert other is not None and other.settings_differ and other.host_differs
    # A cat that does not answer has no release: not installed, or down.
    silent = update.look_at_cat(SETTINGS, lambda url: (404, None))
    assert silent is not None and silent.host_release is None
    # An installation whose settings name no cat has none to look at.
    without = SETTINGS.model_copy(update={"cat": None})
    assert update.look_at_cat(without, answers(release="v0.1.0")) is None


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


# ----- cat's part of an installation ------------------------------------------------


def test_cats_files_for_the_host_are_its_own_and_touch_nothing_of_the_blackboards() -> None:
    files = host.render_cat(SETTINGS)
    unit, script = files["cat-cat.service"], files["install-cat.sh"]
    assert "User=cat-cat" in unit and "--host 127.0.0.1 --port 8792" in unit
    assert "ReadWritePaths=/var/log/cat-cat /var/lib/cat-cat" in unit and "ReadOnlyPaths=/etc/cat-cat" in unit
    assert "handle /cat/*" in files["Caddyfile.cat.lines"] and "127.0.0.1:8792" in files["Caddyfile.cat.lines"]
    assert script.splitlines()[1].startswith("# Installs cat's service at v0.1.0")
    # A release of cat's own, so that updating cat does not move what the blackboard runs.
    assert 'release="/opt/cat-core/cat/v0.1.0"' in script and "ln -sfn \"$release\" /opt/cat-core/cat/current" in script
    assert "#subdirectory=cat" in script and "#subdirectory=rules" not in script
    assert "for f in app-key.pem webhook-secret slack-bot-token slack-signing-secret model-key; do" in script
    assert "install -m 0640 -o root -g cat-cat" in script
    assert "cat-blackboard" not in script and "cat-blackboard" not in unit
    # The key of cat's web search is installed when it is brought and removed
    # from the staging directory after, and the script never asks for it.
    assert script.count("web-search-key") == 2
    assert "model-key web-search-key notebook-key notebook-app-key.pem drive-key.json; do" in script
    assert script.count("notebook-key") == 2 and script.count("notebook-app-id") == 1
    assert not any(("web-search-key" in line or "notebook-key" in line) and "missing" in line
                   for line in script.splitlines())
    assert 'then rm -f -- "${here:?}/${f:?}"' in script
    # The blackboard's files are as they were.
    assert set(host.render(SETTINGS)) == {"cat-blackboard.service", "Caddyfile.lines", "install-blackboard.sh"}


def test_the_installation_and_cats_service_name_the_same_places() -> None:
    from catcore.cat import config as cat_config
    from catcore.cat import service as cat_service
    from catcore.install import slack

    assert manifest.CAT_WEBHOOK_PATH == cat_service.WEBHOOK
    assert slack.EVENTS_PATH == cat_service.SLACK
    assert check.CAT_HEALTH_PATH == cat_service.HEALTH
    assert host.CAT_CONFIG == cat_config.DEFAULT_DIRECTORY
    assert cat_config.DEFAULT_LOG.startswith(host.CAT_LOG + "/") and cat_config.DEFAULT_STATE.startswith(host.CAT_STATE + "/")
    assert set(host.CAT_SECRETS) == set(cat_config.CREDENTIAL_FILES)
    assert {one["name"] for one in setup.cat_credentials()} == set(cat_config.CREDENTIAL_FILES)


def test_the_slack_apps_manifest_asks_for_what_cat_needs_and_no_more() -> None:
    from catcore.install import slack

    made = yaml.safe_load(slack.manifest(SETTINGS, "cat"))
    assert made["display_information"]["name"] == "cat" and made["features"]["bot_user"]["display_name"] == "cat"
    assert made["oauth_config"]["scopes"]["bot"] == [
        "app_mentions:read", "chat:write", "channels:history", "groups:history", "im:history", "users:read",
        "reactions:write", "files:read"]
    events = made["settings"]["event_subscriptions"]
    assert events["request_url"] == "https://cat.example.org/cat/slack/events"
    assert events["bot_events"] == ["app_mention", "message.channels", "message.groups", "message.im"]
    assert made["settings"]["socket_mode_enabled"] is False
    # A person can write to cat directly.
    assert made["features"]["app_home"]["messages_tab_read_only_enabled"] is False


def test_every_slack_method_cat_calls_has_its_scope_in_the_manifest() -> None:
    """The test above compares the manifest with itself, which is why it
    passed while cat called `reactions_add` and the manifest asked for no
    `reactions:write`. These are the methods whose scope is not in doubt."""
    import inspect

    from catcore.cat import web
    from catcore.install import slack

    needs = {"chat_postMessage": "chat:write", "users_info": "users:read", "reactions_add": "reactions:write"}
    source = inspect.getsource(web)
    assert {method for method in needs if f".{method}(" in source} == set(needs), "correct the map: a method moved"
    assert [scope for scope in needs.values() if scope not in slack.SCOPES] == []


def test_check_of_cats_slack_files() -> None:
    from catcore.install import slack

    good = {"ok": True, "error": "", "scopes": list(slack.SCOPES)}
    assert check.slack_token(good, "0123456789abcdef0123456789abcdef") == []
    assert check.slack_token({"ok": False, "error": "invalid_auth"}) == [
        "Slack does not accept cat's token (invalid_auth)"]
    assert check.slack_token({**good, "scopes": [s for s in slack.SCOPES if s != "users:read"]}) == [
        "cat's Slack token lacks the scope users:read"]
    assert check.slack_token({**good, "scopes": [*slack.SCOPES, "files:write"]}) == [
        "cat's Slack token carries more than the manifest asks for: files:write"]
    # An app-level token put where the signing secret belongs.
    assert check.slack_token(good, "xapp-1-A0-1-abc") == [
        "cat's slack-signing-secret holds a Slack token, not the app's signing secret"]


def test_check_of_cats_app_and_of_cats_service() -> None:
    good = {"installation": {"repository_selection": "all",
                             "permissions": {"issues": "write", "contents": "read", "metadata": "read"},
                             "events": ["issues", "issue_comment"]},
            "webhook_url": "https://cat.example.org/cat/webhook", "deliveries": []}
    assert check.app(SETTINGS, good, role="cat") == []
    # What is right for the blackboard's App is not what cat's is checked against.
    assert check.app(SETTINGS, good) != []
    assert check.app(SETTINGS, {**good, "installation": None}, role="cat") == [
        "cat's App: the App is not installed on example-org"]
    wide = {**good, "installation": {**good["installation"], "events": ["issues"]}}
    assert check.app(SETTINGS, wide, role="cat") == ["cat's App: the App is not told of issue_comment events"]

    # What GitHub sent before cat's service started is not counted: cat asks
    # the blackboard, on start, for what was said meanwhile.
    early = {"guid": "a", "status_code": 404, "delivered_at": "2026-01-01T10:00:00Z"}
    late = {"guid": "b", "status_code": 502, "delivered_at": "2026-01-01T12:00:00.250Z"}
    taken = {"guid": "c", "status_code": 202, "delivered_at": "2026-01-01T12:00:01Z"}
    started = "2026-01-01T11:00:00Z"
    assert check.app(SETTINGS, {**good, "deliveries": [early, taken]}, role="cat", since=started) == []
    assert check.app(SETTINGS, {**good, "deliveries": [early, taken]}, role="cat") == [
        "cat's App: 1 of the App's last 2 deliveries were not accepted"]
    assert check.app(SETTINGS, {**good, "deliveries": [early, late, taken]}, role="cat", since=started) == [
        "cat's App: 1 of the App's 2 deliveries since cat started were not accepted"]
    assert check.cat_started(SETTINGS, lambda url: (200, {"started_at": started})) == started
    assert check.cat_started(SETTINGS, lambda url: (404, None)) == ""

    inventory = setup.inventory(SETTINGS)
    held = ["app-key.pem", "webhook-secret", "slack-bot-token", "slack-signing-secret", "model-key"]

    def answers(**body: Any):
        return lambda url: (200, {"ok": True, "release": "v0.1.0", "credentials": held, **body})

    assert check.cat_host(SETTINGS, answers(), inventory=inventory) == []
    assert check.cat_host(SETTINGS, lambda url: (404, None)) == ["cat's health address did not answer (HTTP 404)"]
    assert check.cat_host(SETTINGS, answers(ok=False, start_error="ConnectionError")) == [
        "cat's service has not started (ConnectionError)"]
    assert check.cat_host(SETTINGS, answers(release="v0.0.9")) == ["cat runs v0.0.9; the settings name v0.1.0"]
    assert check.cat_host(SETTINGS, answers(settings_sha256="a"), settings_sha256="b") == [
        "cat's settings are not the settings given"]
    assert check.cat_host(SETTINGS, answers(credentials=held[:2]), inventory=inventory) == [
        "cat's host has no slack-bot-token", "cat's host has no slack-signing-secret", "cat's host has no model-key"]


def test_a_new_inventory_lists_what_cat_holds_beside_what_the_blackboard_holds() -> None:
    listed = yaml.safe_load(setup.inventory(SETTINGS))["credentials"]
    assert validate(setup.inventory(SETTINGS), kind="CredentialInventory").ok
    assert [(one["name"], one["used_by"]) for one in listed if one["name"] == "app-key.pem"] == [
        ("app-key.pem", "blackboard"), ("app-key.pem", "cat")]
    assert "slack-bot-token" in {one["name"] for one in listed}
    # With no cat named in the settings, nothing of cat's is listed.
    without = yaml.safe_load(setup.inventory(SETTINGS.model_copy(update={"cat": None})))["credentials"]
    assert all(one["used_by"] != "cat" for one in without)


# ----- cat's notebook -------------------------------------------------------------------


def test_setup_makes_cats_notebook_and_says_in_it_what_cat_puts_there() -> None:
    org = FakeOrganization()
    did = setup.setup(SETTINGS, org)
    assert "created the repository cat-notebook" in did and "wrote cat-notebook/README.md" in did
    assert "files people gave cat that were in no repository" in org.files[("cat-notebook", "README.md")]
    assert setup.setup(SETTINGS, org) == []
    # An installation with no cat has no notebook.
    none = FakeOrganization()
    setup.setup(SETTINGS.model_copy(update={"cat": None}), none)
    assert "cat-notebook" not in none.repositories


def test_the_notebooks_key_is_made_once_kept_to_its_owner_and_given_the_right_to_write(tmp_path) -> None:
    from catcore.cat import notebook as cats
    from catcore.install import notebook

    assert notebook.REPOSITORY == cats.REPOSITORY == setup.NOTEBOOK
    org = FakeOrganization()
    setup.setup(SETTINGS, org)
    did = notebook.ensure(org, tmp_path)
    assert did == ["made notebook-key in cat's directory of credentials",
                   "gave the key the right to write cat-notebook"]
    path = tmp_path / "notebook-key"
    assert path.stat().st_mode & 0o777 == 0o600 and path.read_bytes().startswith(b"-----BEGIN OPENSSH PRIVATE KEY-----")
    (given,) = org.keys["cat-notebook"]
    assert given.startswith("ssh-ed25519 ") and notebook.same(given, notebook.public_of(path.read_bytes()))
    # Nothing of the private half is said, and a second run changes nothing.
    assert path.read_text().split("\n")[1] not in " ".join(did)
    kept = path.read_bytes()
    assert notebook.ensure(org, tmp_path) == [] and path.read_bytes() == kept
    # A key GitHub no longer holds is given again; the file is never made again.
    org.keys["cat-notebook"] = ["ssh-ed25519 AAAAanother someone@example"]
    assert notebook.differences(org, tmp_path) == ["notebook-key is not a key of cat-notebook"]
    assert notebook.ensure(org, tmp_path) == ["gave the key the right to write cat-notebook"]
    assert notebook.differences(org, tmp_path) == [] and path.read_bytes() == kept
    # A directory with no key has nothing to differ; a file that is no key is said not to be one.
    empty = tmp_path / "empty"
    empty.mkdir()
    assert notebook.differences(org, empty) == []
    (empty / "notebook-key").write_text("not a key\n")
    assert notebook.differences(org, empty) == ["notebook-key is not a key"]


def test_the_installation_and_cat_name_the_notebooks_key_alike() -> None:
    from catcore.cat import config as cat_config
    from catcore.install import notebook

    assert notebook.KEY_FILE in cat_config.OPTIONAL_FILES and notebook.KEY_FILE in host.CAT_OPTIONAL_SECRETS


def test_the_notebooks_app_writes_contents_of_chosen_repositories_and_is_told_of_nothing() -> None:
    made = manifest.manifest(SETTINGS, name="example-cat-notebook", redirect_url="http://127.0.0.1:1/registered",
                             role="notebook")
    assert made["default_permissions"] == {"contents": "write", "metadata": "read"}
    assert made["default_events"] == [] and made["hook_attributes"]["active"] is False and made["public"] is False
    assert "cat-notebook and on no other" in made["description"]
    # The other two are as they were.
    assert manifest.manifest(SETTINGS, name="x", redirect_url="http://127.0.0.1:1/registered")[
        "default_permissions"] == manifest.PERMISSIONS
    good = {"installation": {"repository_selection": "selected", "permissions": {"contents": "write",
                                                                                 "metadata": "read"}}}
    assert check.notebook_app(good) == []
    assert check.notebook_app({"installation": None}) == ["the notebook's App is not installed on the organization"]
    assert check.notebook_app({"installation": {"repository_selection": "all", "permissions": {
        "contents": "read", "metadata": "read", "issues": "write"}}}) == [
        "the notebook's App is installed on all repositories, not on cat-notebook alone",
        "the notebook's App's permission contents is read, not write",
        "the notebook's App may do more than write contents: issues"]


# ----- the group's kits --------------------------------------------------------------------


def test_setup_makes_the_kits_repository_with_an_example_that_is_a_valid_kit_and_never_writes_over_one() -> None:
    from catcore.contracts import kits

    org = FakeOrganization()
    did = setup.setup(SETTINGS, org)
    assert "created the repository kits" in did and "wrote kits/kits/example-kit/SKILL.md" in did
    made, failed = kits.parse(org.files[("kits", "kits/example-kit/SKILL.md")], "example-kit")
    assert failed == [] and "example of a kit's form" in made.description
    assert "cat-kits index ." in org.files[("kits", "README.md")]
    # The group rewrites the example: it is theirs, and a second setup leaves it.
    org.files[("kits", "kits/example-kit/SKILL.md")] = "---\nname: example-kit\ndescription: Ours now.\n---\n"
    assert setup.setup(SETTINGS, org) == []
    assert "Ours now." in org.files[("kits", "kits/example-kit/SKILL.md")]
    # The settings list it, and check says when a listed repository of the organization is missing.
    assert SETTINGS.kit_repositories == ["example-org/kits"]
    del org.repositories["kits"]
    assert "the kit repository kits does not exist" in check.organization(SETTINGS, org)


def test_check_says_when_the_organization_lacks_an_outside_services_key() -> None:
    org = FakeOrganization(secrets=[])
    setup.setup(SETTINGS, org)
    assert check.organization(SETTINGS, org) == [
        "the organization has no secret OUTSIDE_SERVICE_KEY, the key of the outside service openscientist",
        "the organization has no secret WEB_SEARCH_KEY, the key of runs' web search"]
    # An installation that names no outside service and no web search is asked for no such secret.
    assert check.organization(SETTINGS.model_copy(update={"services": None, "web_search": None}), org) == [
        "cat-operations/.github/workflows/machines.yml differs from what the settings give",
        "cat-operations/settings.yaml differs from the settings given"]


def test_setup_gives_the_class_that_wraps_the_outside_service_and_the_one_for_small_questions() -> None:
    org = FakeOrganization()
    setup.setup(SETTINGS, org)
    for name in ("OpenScientist", "Lightweight"):
        assert validate(org.files[("runner-templates", f"classes/{name}.yaml")], kind="RunnerClassDefinition").ok


def test_cats_install_script_copies_what_cat_keeps_before_it_switches_the_release() -> None:
    script = host.cat_install_script(SETTINGS)
    copy = script.index('"$release/bin/cat-cat" copy-store --to /var/lib/cat-cat/copies')
    # The copy is made with the new release's command, as cat's user, only where a store is,
    # after the release is installed and before anything is switched or restarted.
    assert script.index("uv pip install") < copy < script.index('ln -sfn "$release" /opt/cat-core/cat/current')
    assert copy < script.index("systemctl restart cat-cat.service")
    assert "if [ -s /var/lib/cat-cat/cat.db ]; then" in script and "runuser -u cat-cat -- " in script
    assert f'--label "before-{SETTINGS.core.tag}"' in script
    # The script stops at the first command that fails, so a copy that cannot be made switches nothing.
    assert "set -euo pipefail" in script


def test_an_installation_with_a_cloud_gets_the_lines_that_handle_its_run_machines() -> None:
    from catcore.install import machines

    org = FakeOrganization()
    setup.setup(SETTINGS, org)
    lines = org.files[("cat-operations", machines.WORKFLOW)]
    made = yaml.safe_load(lines)
    job = made["jobs"]["machines"]
    # Called at the branch the cloud trusts it at, which a release does not move.
    assert job["uses"] == "example-owner/cat-core/.github/workflows/machines.yml@machines"
    # The repository's jobs are named to the cloud by the workflow they run, and that name is what the cloud must trust.
    assert org.cloud_names["cat-operations"] == {"use_default": False, "include_claim_keys": ["repo", "job_workflow_ref"],
                                                 "use_immutable_subject": True}
    assert machines.subject(SETTINGS, org.cloud_name("cat-operations")["sub_claim_prefix"]) == (
        "repo:example-org@1/cat-operations@2:job_workflow_ref:example-owner/cat-core/"
        ".github/workflows/machines.yml@refs/heads/machines")
    # What the cloud's directory is to be told, said whole; and not said while the jobs are named otherwise.
    assert machines.trust(SETTINGS, org.cloud_name("cat-operations")) == {
        "issuer": "https://token.actions.githubusercontent.com",
        "subject": ("repo:example-org@1/cat-operations@2:job_workflow_ref:example-owner/cat-core/"
                    ".github/workflows/machines.yml@refs/heads/machines"),
        "audience": "api://AzureADTokenExchange"}
    import pytest

    for named in ({"use_default": True, "sub_claim_prefix": "repo:example-org@1/cat-operations@2"},
                  {"use_default": True, "include_claim_keys": ["repo", "job_workflow_ref"],
                   "sub_claim_prefix": "repo:example-org@1/cat-operations@2"},
                  {"use_default": False, "include_claim_keys": ["repo"],
                   "sub_claim_prefix": "repo:example-org@1/cat-operations@2"},
                  # Named by the workflow, and by names alone: a repository made later under the name would pass.
                  {"use_default": False, "include_claim_keys": ["repo", "job_workflow_ref"],
                   "use_immutable_subject": False, "sub_claim_prefix": "repo:example-org/cat-operations"}):
        with pytest.raises(ValueError):
            machines.trust(SETTINGS, named)
    assert made["permissions"] == {"id-token": "write", "contents": "read"}
    # A run of these lines is named by its use and its run, and a list by its use alone.
    assert made["run-name"] == "${{ inputs.run_id && format('{0} {1}', inputs.use, inputs.run_id) || inputs.use }}"
    assert sorted(made[True]["workflow_dispatch"]["inputs"]) == ["run_id", "search", "use"]
    # The cloud's settings are written in; the sign-in's ids and every key are named, never written.
    # Nothing that names a machine, its network, or a repository is given: the workflow makes those.
    assert job["with"]["resource_group"] == "example-runs" and job["with"]["machine_size"] == "Standard_D2als_v7"
    assert sorted(job["with"]) == sorted([
        "use", "run_id", "image", "resource_group", "machine_size", "client_id", "tenant_id", "subscription_id",
        "app_id", "model_provider", "model_endpoint", "model_deployment", "model_api_version", "search_provider"])
    called = yaml.safe_load((Path(__file__).resolve().parents[2] / ".github/workflows/machines.yml").read_text())
    takes = called[True]["workflow_call"]
    assert set(job["with"]) <= set(takes["inputs"]) and set(job["secrets"]) <= set(takes["secrets"])
    assert {name for name, given in takes["inputs"].items() if given.get("required")} <= set(job["with"])
    assert job["with"]["image"] == "ghcr.io/example-owner/cat-core-runner@" + SETTINGS.core.image_digest
    assert job["with"]["client_id"] == "${{ vars.AZURE_CLIENT_ID }}"
    assert job["with"]["app_id"] == "${{ vars.CAT_BLACKBOARD_APP_ID }}"
    assert job["with"]["search_provider"] == "${{ inputs.search == 'yes' && 'tavily' || '' }}"
    assert job["secrets"] == {"app_key": "${{ secrets.CAT_BLACKBOARD_APP_KEY }}",
                              "model_key": "${{ secrets.MODEL_API_KEY }}",
                              "search_key": "${{ secrets.WEB_SEARCH_KEY }}"}
    assert check.organization(SETTINGS, org) == []
    # An installation with no cloud gets no such lines, and is asked for nothing of the kind.
    plain = SETTINGS.model_copy(update={"cloud": None})
    bare = FakeOrganization(variables=[], repository_secrets={}, repository_variables={})
    setup.setup(plain, bare)
    assert ("cat-operations", machines.WORKFLOW) not in bare.files and check.organization(plain, bare) == []
    import pytest

    with pytest.raises(ValueError):
        machines.calling_lines(plain)


def test_check_names_each_thing_the_machines_workflow_lacks() -> None:
    from catcore.install import machines

    org = FakeOrganization(variables=["AZURE_CLIENT_ID"], repository_secrets={}, repository_variables={})
    setup.setup(SETTINGS, org)
    org.files[("cat-operations", machines.WORKFLOW)] += "# changed by hand\n"
    org.cloud_names["cat-operations"] = {"use_default": False, "include_claim_keys": ["repo"]}
    assert check.organization(SETTINGS, org) == [
        "cat-operations/.github/workflows/machines.yml differs from what the settings give",
        "cat-operations's jobs are not named to the cloud by the workflow they run",
        "the organization has no variable AZURE_TENANT_ID, an id of the cloud sign-in",
        "the organization has no variable AZURE_SUBSCRIPTION_ID, an id of the cloud sign-in",
        "cat-operations has no variable CAT_BLACKBOARD_APP_ID, the id of the App a run's token is minted from",
        "cat-operations has no secret CAT_BLACKBOARD_APP_KEY, the key of the App a run's token is minted from"]
    del org.files[("cat-operations", machines.WORKFLOW)]
    assert check.organization(SETTINGS, org)[0] == "cat-operations has no .github/workflows/machines.yml"
    # Named by the workflow, and by names alone and not by numbers: not as the trust needs; setup puts it right.
    whole = FakeOrganization()
    setup.setup(SETTINGS, whole)
    whole.cloud_names["cat-operations"] = {"use_default": False, "include_claim_keys": ["repo", "job_workflow_ref"],
                                           "use_immutable_subject": False}
    assert check.organization(SETTINGS, whole) == [
        "cat-operations's jobs are not named to the cloud by the workflow they run"]
    assert "set how cat-operations's jobs are named to the cloud" in setup.setup(SETTINGS, whole)
    assert check.organization(SETTINGS, whole) == []


def test_the_reusable_workflow_for_machines_chooses_for_itself_what_is_done_with_the_clouds_rights() -> None:
    import re

    from catcore.runner import machine as runner_machine

    made = yaml.safe_load((Path(__file__).resolve().parents[2] / ".github/workflows/machines.yml").read_text())
    job = made["jobs"]["machines"]
    steps = {step["name"]: step for step in job["steps"]}
    # Nothing that names a machine, a network, or a repository is taken from the caller.
    assert not {"repository", "network", "location", "machine_prefix", "tag"} & set(made[True]["workflow_call"]["inputs"])
    assert job["env"]["OWNER_ID"] == "${{ github.repository_owner_id }}"
    assert "^[0-9]{1,12}$" in steps["Hold what was asked to its forms"]["run"]
    # The machine, its network, and the request's repository are made by the workflow's own lines, from
    # the number GitHub gives the calling organization and a run's id held to its form.
    named = steps["Name the machine, its network, and the request's repository"]["run"]
    assert 'echo "machine=cat-o$OWNER_ID-$RUN_ID"' in named and "^r-[0-9]{4,9}-[0-9]{2}$" in named
    assert 'echo "repository=${RUN_ID%-*}"' in named and 'echo "network=cat-o$OWNER_ID-runs"' in named
    assert "docker" not in named
    # As the runner's own code names a machine and reads it back.
    assert runner_machine.name("4242", "r-0012-01") == "cat-o4242-r-0012-01"
    token = steps["A token for the request's repository alone"]
    assert token["if"] == "inputs.use == 'create'"
    assert token["with"]["repositories"] == "${{ steps.named.outputs.repository }}"
    assert token["with"]["permission-contents"] == "write" and token["with"]["owner"] == "${{ github.repository_owner }}"
    assert steps["Look inside the machine"]["env"]["LOOK"] == runner_machine.LOOK
    for name in ("Create the machine, and start the run on it", "Look inside the machine", "Delete the machine"):
        # Every command of the cloud's tool that acts on a machine is given the name made above.
        assert steps[name]["env"]["MACHINE"] == "${{ steps.named.outputs.machine }}"
        rest = steps[name]["run"].replace('--name "$MACHINE"', "").replace('--name "$NETWORK"', "")
        rest = rest.replace('--name "$RG"', "").replace("--name refuse-all-in", "").replace("--query name", "")
        # The network's one subnet and its rule set are named by the workflow too.
        rest = rest.replace('--vnet-name "$NETWORK" --name default', "")
        assert '--name "$MACHINE"' in steps[name]["run"] and "--name" not in rest
        # A network, a subnet, and a rule set are only ever the installation's own.
        assert "--vnet-name" not in rest.replace('--vnet-name "$NETWORK"', "")
        assert "--nsg-name" not in rest.replace('--nsg-name "$NETWORK"', "")
    # The image is held to this repository's own before anything is signed in to, and is pulled then.
    order = [step["name"] for step in job["steps"]]
    held = "Say how this job is named to the cloud, and hold the image to this repository's own"
    assert order.index(held) < order.index("Sign in to the cloud")
    assert 'case "$IMAGE" in "$own@sha256:"*) ;;' in steps[held]["run"] and "job_workflow_ref" in steps[held]["run"]
    # Each time the image is run it has no network and can write one directory, and is not run otherwise.
    for step in job["steps"]:
        script = step.get("run", "")
        runs = re.findall(r"docker run[^\n]*", script)
        # The image's own command is its entry point: the word is not given a second time.
        assert len(runs) == (1 if "own() {" in script else 0) and '"$IMAGE" cat-runner' not in script
        assert ('"$IMAGE" machine ' in script) == bool(runs)
        for run in runs:
            assert run.startswith(
                "docker run --rm --network none --read-only --tmpfs /tmp --cap-drop ALL "
                '--security-opt no-new-privileges --user "$(id -u):$(id -g)" -v "$made:/made" '
                '--entrypoint cat-runner "$@"')
    create = steps["Create the machine, and start the run on it"]
    assert create["env"]["NETWORK"] == "${{ steps.named.outputs.network }}"
    assert create["env"]["REPOSITORY"] == "${{ github.repository_owner }}/${{ steps.named.outputs.repository }}"
    script = create["run"]
    # No public address and no rule set of its own; the network's one rule refuses every connection in,
    # and is there before the network is.
    assert '--public-ip-address ""' in script and '--nsg ""' in script and "--nsg-rule" not in script
    assert "--priority 100 --direction Inbound --access Deny --protocol '*'" in script
    assert script.index("az network nsg rule create") < script.index("az network vnet create") < script.index("az vm create")
    assert '--nsg "$NETWORK"' in script and "--os-disk-delete-option Delete --nic-delete-option Delete" in script
    # The subnet is given a way out (a new network's has none), and the rule that refuses every connection
    # in is looked for again after that change, before any machine is made.
    out = script.index("--default-outbound true")
    assert script.index("az network vnet create") < out < script.index("az vm create")
    assert out < script.index('[ "${guarded##*/}" = "$NETWORK" ]') < script.index("az vm create")
    assert out < script.index('= "Deny Inbound 100" ]') < script.index("az vm create")
    # Where it is made is the resource group's own place.
    assert 'location="$(az group show --name "$RG" --query location -o tsv)"' in script and "LOCATION" not in script
    # The start data, which holds the token and the keys, is removed however the step ends, and is given
    # to the cloud only if it is a plain file.
    assert "trap 'rm -f -- \"$made/start.yaml\"' EXIT" in script
    assert script.index('plain "$made/start.yaml"') < script.index("az vm create")
    assert "[ -f \"$1\" ] && [ ! -L \"$1\" ]" in script
    # The report is left only if it is a plain file.
    assert steps["Leave the report"]["if"] == "always() && steps.report.outputs.plain == 'yes'"
    assert '[ -f "$f" ] && [ ! -L "$f" ]' in steps["Hold the report to a plain file"]["run"]
    assert job["concurrency"] == {"group": "machines-${{ inputs.use == 'list' && 'list' || inputs.run_id }}",
                                  "cancel-in-progress": False}
    assert made["permissions"] == {"id-token": "write", "contents": "read"}


def _step(name: str) -> str:
    made = yaml.safe_load((Path(__file__).resolve().parents[2] / ".github/workflows/machines.yml").read_text())
    return next(step["run"] for step in made["jobs"]["machines"]["steps"] if step["name"] == name)


def _bash(script: str, tmp_path: Path, **env: str) -> tuple[int, str, str]:
    import os
    import subprocess

    out = tmp_path / "out"
    out.unlink(missing_ok=True)
    done = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=False,
                          env={"PATH": f"{tmp_path}:{os.environ['PATH']}", "RUNNER_TEMP": str(tmp_path),
                               "GITHUB_OUTPUT": str(out), **env})
    return done.returncode, out.read_text() if out.exists() else "", done.stdout


def test_the_machines_workflows_own_lines_hold_what_is_asked_to_its_forms(tmp_path: Path) -> None:
    forms = _step("Hold what was asked to its forms")
    good = {"USE": "list", "OWNER_ID": "4242", "RG": "example-runs", "SIZE": "Standard_D2als_v7",
            "IMAGE": "ghcr.io/example-owner/cat-core-runner@sha256:" + "a" * 64,
            "CLIENT_ID": "01234567-89ab-cdef-0123-456789abcdef", "TENANT_ID": "01234567-89ab-cdef-0123-456789abcdef",
            "SUBSCRIPTION_ID": "01234567-89AB-CDEF-0123-456789abcdef"}
    assert _bash(forms, tmp_path, **good)[0] == 0
    for change in ({"RG": "a"}, {"RG": "rg_(1).b-c"}, {"RG": "x" * 90}):
        assert _bash(forms, tmp_path, **{**good, **change})[0] == 0, change
    # What a command of the cloud's tool would read as an option, or the cloud would refuse, is not passed on.
    for change in ({"RG": "-n"}, {"RG": "--debug"}, {"RG": "a."}, {"RG": "a b"}, {"RG": "a\\b"}, {"RG": "x" * 91},
                   {"USE": "reboot"}, {"OWNER_ID": "12a"}, {"OWNER_ID": ""}, {"SIZE": "Standard D2"},
                   {"IMAGE": "ghcr.io/example-owner/cat-core-runner:latest"}, {"CLIENT_ID": "not-an-id"},
                   {"TENANT_ID": ""}, {"SUBSCRIPTION_ID": "01234567-89ab-cdef-0123-456789abcdef; id"}):
        assert _bash(forms, tmp_path, **{**good, **change})[0] == 1, change

    named = _step("Name the machine, its network, and the request's repository")
    code, out, _ = _bash(named, tmp_path, USE="create", RUN_ID="r-0041-02", OWNER_ID="4242")
    assert code == 0 and out.splitlines() == ["machine=cat-o4242-r-0041-02", "repository=r-0041",
                                              "network=cat-o4242-runs", "tag=o4242"]
    code, out, _ = _bash(named, tmp_path, USE="list", RUN_ID="", OWNER_ID="4242")
    assert code == 0 and out.splitlines() == ["network=cat-o4242-runs", "tag=o4242"]
    # A list is of no run, so that every list waits behind the one before it; every other use is of one run.
    for use, run_id in (("list", "r-0041-02"), ("list", "anything"), ("delete", ""), ("look", "r-41-02"),
                        ("create", "r-0041-02; id"), ("create", "q-0000041")):
        assert _bash(named, tmp_path, USE=use, RUN_ID=run_id, OWNER_ID="4242")[0] == 1, (use, run_id)


def test_the_workflow_says_a_machine_is_gone_only_when_the_cloud_says_so(tmp_path: Path) -> None:
    import re

    # A stand-in for the cloud's tool: it answers as its first line says, and never as the real one.
    tool = tmp_path / "az"
    tool.write_text('#!/usr/bin/env bash\ncase "$AZ_SAYS" in\n'
                    '  there) echo the-machine ;;\n'
                    '  gone) echo "ERROR: (ResourceNotFound) The Resource was not found." >&2; exit 3 ;;\n'
                    '  *) echo "ERROR: could not reach the cloud" >&2; exit 1 ;;\nesac\n')
    tool.chmod(0o755)
    for name in ("Create the machine, and start the run on it", "Look inside the machine", "Delete the machine"):
        step = _step(name)
        there = re.search(r"there\(\) \{\n.*?\n\}\n", step, re.DOTALL)
        assert there is not None, name
        for says, found in (("there", "yes"), ("gone", "no"), ("nothing", "")):
            code, _, printed = _bash(there.group(0) + 'echo "found=$(there)"', tmp_path,
                                     AZ_SAYS=says, RG="example-runs", MACHINE="cat-o4242-r-0041-02")
            assert code == 0 and printed.strip() == f"found={found}", (name, says)
    # A look whose question got no answer says nothing of whether the machine is there; a deletion and a
    # creation whose question got none fail, and so are asked for again.
    assert '${found:+--found "$found"}' in _step("Look inside the machine")
    for name in ("Create the machine, and start the run on it", "Delete the machine"):
        assert 'echo "::error::the cloud could not be asked whether the machine is there"; exit 1' in _step(name)



def test_the_spendings_state_is_installed_wedged_to_ok_and_neither_service_can_write_it() -> None:
    files = host.render(SETTINGS)
    both = (files["install-blackboard.sh"], host.render_cat(SETTINGS)["install-cat.sh"])
    for script in both:
        # Root's to write, everyone's to read, and an existing file is left
        # exactly as it is, so an update never re-opens a stop.
        assert "install -d -m 0755 -o root -g root /var/lib/cat-spending" in script
        assert "if [ ! -s /var/lib/cat-spending/spending.yaml ]; then" in script
        assert "chmod 0644 /var/lib/cat-spending/spending.yaml" in script
    # What the install writes is a valid Spending that allows spending, and
    # says in its own words that no keeper is installed yet.
    written = yaml.safe_load(host.wedged_spending())
    assert validate(written, kind="Spending").ok
    assert written["state"] == "ok" and written["keeper"] == "cat-install"
    # Each service names the file and has the directory read-only: the
    # keeper's word cannot be changed by what it holds back.
    for unit, name in ((files["cat-blackboard.service"], "CAT_BLACKBOARD_SPENDING"),
                       (host.render_cat(SETTINGS)["cat-cat.service"], "CAT_SPENDING")):
        assert f'Environment="{name}=/var/lib/cat-spending/spending.yaml"' in unit
        read_only = next(line for line in unit.splitlines() if line.startswith("ReadOnlyPaths="))
        write = next(line for line in unit.splitlines() if line.startswith("ReadWritePaths="))
        assert "/var/lib/cat-spending" in read_only and "/var/lib/cat-spending" not in write


def _granted(**change: object) -> str:
    """RESOURCES.md as a group writes it: the grant in front matter."""
    grant = {"kind": "Resources", "contract_version": "0.1", "window_s": 86400, "runs_at_once": 2,
             "runs_per_window": 12, "run_time_s": 1800, "classes": ["Lightweight"], **change}
    return "---\n" + yaml.safe_dump(grant, sort_keys=False) + "---\n\nWhat the group grants.\n"


def test_check_says_when_cat_reports_sooner_than_a_run_the_grant_permits() -> None:
    """Two places, two people, and nothing in the system relates them.
    C-BRAIN kept two hours from its first small grant while the grant moved to
    six-hour runs, so cat called a meeting on itself two hours into a stretch
    of live work with nobody having asked for one (2026-12-16)."""
    org = FakeOrganization(files={("lab-intent", "RESOURCES.md"): _granted(run_time_s=3600)})
    settings = SETTINGS.model_copy(update={"cat": SETTINGS.cat.model_copy(update={"report_every_s": 1800})})
    said = check.reporting_rhythm(settings, org)
    assert len(said) == 1 and "1800s" in said[0] and "3600s" in said[0]
    # Room for a whole run, and nothing is said.
    assert check.reporting_rhythm(
        settings.model_copy(update={"cat": settings.cat.model_copy(update={"report_every_s": 86400})}), org) == []
    # A run is given the smaller of the grant and the installation's own limit.
    assert check.reporting_rhythm(settings, FakeOrganization(
        files={("lab-intent", "RESOURCES.md"): _granted(run_time_s=600)})) == []
    # Left out, a stretch has no length: there is nothing to read against the grant.
    assert check.reporting_rhythm(
        settings.model_copy(update={"cat": settings.cat.model_copy(update={"report_every_s": None})}), org) == []
    # No grant, or one that cannot be read, is the blackboard's to refuse by name.
    assert check.reporting_rhythm(settings, FakeOrganization()) == []
    assert check.reporting_rhythm(settings, FakeOrganization(
        files={("lab-intent", "RESOURCES.md"): "no front matter here\n"})) == []
    assert check.reporting_rhythm(settings, FakeOrganization(
        files={("lab-intent", "RESOURCES.md"): _granted(window_s="a while")})) == []

def test_the_host_script_rotates_each_services_log_without_compressing_it() -> None:
    """Nothing else bounds the log: the blackboard wrote 89 MB in eleven days
    on its first installation. It is not compressed because a removal rewrites
    every file the log is kept in, and cannot rewrite a compressed one."""
    for script, user, where in ((host.render(SETTINGS)["install-blackboard.sh"], "cat-blackboard", host.LOG),
                               (host.cat_install_script(SETTINGS), "cat-cat", host.CAT_LOG)):
        assert f"cat > /etc/logrotate.d/{user} <<'ROTATE'" in script
        stanza = script.split(f"/etc/logrotate.d/{user} <<'ROTATE'\n", 1)[1].split("ROTATE\n", 1)[0]
        assert stanza.startswith(f"{where}/*.jsonl {{")
        lines = [line.strip() for line in stanza.splitlines()]
        assert "nocompress" in lines and "compress" not in lines
        assert f"su {user} {user}" in stanza and f"create 0640 {user} {user}" in stanza
        # Rotated by renaming, which the log allows because it opens its file for each line.
        assert "copytruncate" not in stanza


def test_the_dashboards_files_serve_one_directory_to_the_organizations_members_and_nothing_else() -> None:
    """The page of what cat has been doing is read-only and for the group's
    people: a sign-in with GitHub that only a member of the installation's
    organization passes, in front of the one directory cat's service writes
    the page into. Nothing is proxied to, so nothing behind it can be asked
    to do anything."""
    files = host.render_dashboard(SETTINGS)
    assert set(files) == {"cat-dashboard.service", "oauth2-proxy.cfg", "Caddyfile.dashboard.lines", "install-dashboard.sh"}
    config = files["oauth2-proxy.cfg"]
    assert f'github_org = "{SETTINGS.organization}"' in config and 'provider = "github"' in config
    assert f'redirect_url = "https://{SETTINGS.host.address}/dashboard/oauth2/callback"' in config
    assert 'upstreams = ["file:///srv/cat-dashboard/#/dashboard/"]' in config and "http://" not in config
    assert 'http_address = "127.0.0.1:8793"' in config and 'cookie_path = "/dashboard"' in config
    # No secret is in a file the operator's machine writes: the id is put in on the host, the rest are read from files.
    assert 'client_id = "@CLIENT_ID@"' in config and "client_secret_file" in config and "cookie_secret_file" in config
    unit = files["cat-dashboard.service"]
    assert "User=cat-dashboard" in unit and "BindReadOnlyPaths=/var/lib/cat-cat/dashboard:/srv/cat-dashboard" in unit
    assert "ProtectSystem=strict" in unit and "ReadWritePaths" not in unit, "it writes nowhere"
    assert "handle /dashboard/*" in files["Caddyfile.dashboard.lines"] and "127.0.0.1:8793" in files["Caddyfile.dashboard.lines"]
    script = files["install-dashboard.sh"]
    # The program is taken at one release, and only where the file is the one that release published.
    assert f"releases/download/{host.OAUTH2_PROXY}/" in script
    assert f'echo "{host.OAUTH2_PROXY_SHA256}  $fetched/o.tar.gz" | sha256sum --check --quiet' in script
    assert script.index("sha256sum --check") < script.index("tar -xzf"), "checked before it is opened"
    assert 'rm -f -- "$here/dashboard-client-id" "$here/dashboard-client-secret"' in script
    assert "cat-cat.service" not in script and "cat-blackboard" not in script, "it restarts nothing but itself"
    assert "systemctl restart cat-dashboard.service" in script
    # It is asked for by name, and is no part of an ordinary update.
    assert not set(files) & (set(host.render(SETTINGS)) | set(host.render_cat(SETTINGS)))
