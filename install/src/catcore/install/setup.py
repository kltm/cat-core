"""`setup`: create what an installation needs. Safe to run twice.

Each step looks at what is there and changes only what differs; the list it
returns says what it did.
"""
from __future__ import annotations

from importlib import resources
from pathlib import Path

import yaml
from catcore.contracts import CONTRACT_VERSION, dump, model

from . import machines
from .organization import Organization

OPERATIONS = "cat-operations"
TEMPLATES = "runner-templates"
#: Where the group keeps its LAB and INTENT; cat reads them under this name.
DOCUMENTS = "lab-intent"
#: The one repository cat itself writes.
NOTEBOOK = "cat-notebook"
#: Where the group keeps its kits.
KITS = "kits"


def _root() -> Path:
    """Where forms/ and skeleton/ are: inside the installed package, or at
    the repository's root when run from a checkout."""
    here = Path(str(resources.files("catcore.install")))
    for candidate in (here / "data", *here.parents):
        if (candidate / "forms" / "labels.yaml").exists():
            return candidate
    raise RuntimeError("forms/ and skeleton/ were not found beside the code")


def labels() -> list[dict[str, str]]:
    return yaml.safe_load((_root() / "forms" / "labels.yaml").read_text())


def ledger_files() -> dict[str, str]:
    return {".github/ISSUE_TEMPLATE/request.yml": (_root() / "forms" / "request.yml").read_text()}


def operations_files(settings: model.Settings) -> dict[str, str]:
    skeleton = _root() / "skeleton"
    files = {p.name: p.read_text() for p in sorted(skeleton.glob("*.md"))}
    files["settings.yaml"] = dump(settings)
    if settings.cloud is not None:
        # An installation with a cloud has the few lines that handle its run machines.
        files[machines.WORKFLOW] = machines.calling_lines(settings)
    return files


#: The file in an installation's cat-operations that lists its credentials.
INVENTORY = "credentials.yaml"


def inventory(settings: model.Settings) -> str:
    """The inventory an installation starts with: what the blackboard holds
    on its host, and the secret a run's job is given. The group adds to it
    (cat's credentials, expiry dates); it is never written over."""
    listed = [
        {"name": "app-key.pem", "kind": "host-file", "used_by": "blackboard",
         "purpose": "The key of the blackboard's GitHub App.",
         "scope": "What the App may do on the organization's repositories."},
        {"name": "webhook-secret", "kind": "host-file", "used_by": "blackboard",
         "purpose": "What GitHub signs each webhook to the blackboard with."},
    ]
    if settings.model is not None:
        listed.append({"name": "model-key", "kind": "host-file", "used_by": "blackboard",
                       "purpose": "The key the blackboard asks the model with."})
        listed.append({"name": settings.model.key_secret, "kind": "organization-secret", "used_by": "runner",
                       "purpose": "The key a run's job asks the model with."})
    if settings.cat is not None:
        listed += cat_credentials()
    made = {"kind": "CredentialInventory", "contract_version": CONTRACT_VERSION, "credentials": listed}
    return ("# Every credential this installation depends on, by name: never a value.\n"
            "# Add what cat holds, and each expiry date; `cat-install check` reads this file.\n"
            + yaml.safe_dump(made, sort_keys=False))


def cat_credentials() -> list[dict[str, str]]:
    """What cat holds on its host. An installation that had no cat when its
    inventory was written adds these to it by hand."""
    return [
        {"name": "app-key.pem", "kind": "host-file", "used_by": "cat",
         "purpose": "The key of cat's own GitHub App.",
         "scope": "Read on the organization's repositories; write on issues and comments."},
        {"name": "webhook-secret", "kind": "host-file", "used_by": "cat",
         "purpose": "What GitHub signs each webhook to cat with."},
        {"name": "slack-bot-token", "kind": "host-file", "used_by": "cat",
         "purpose": "The token cat reads and posts in Slack with.",
         "scope": "The scopes of the Slack app's manifest, in the workspace it is installed in."},
        {"name": "slack-signing-secret", "kind": "host-file", "used_by": "cat",
         "purpose": "What Slack signs each event to cat with."},
        {"name": "model-key", "kind": "host-file", "used_by": "cat",
         "purpose": "The key cat asks the model with."},
    ]


def templates_files(extra_classes: dict[str, str] | None = None) -> dict[str, str]:
    """What `runner-templates` starts with: the default classes, and any the
    installation adds of its own. A class the group has edited since is not
    written over: only a file that is missing is written."""
    root = _root() / "skeleton" / TEMPLATES
    files = {"README.md": (root / "README.md").read_text()}
    for path in sorted((root / "classes").glob("*.yaml")):
        files[f"classes/{path.name}"] = path.read_text()
    for name, text in (extra_classes or {}).items():
        files[f"classes/{name}"] = text
    return files


def documents_files() -> dict[str, str]:
    """What `lab-intent` starts with: a file that says what belongs there.
    The group's LAB and INTENT are its own to write, and are never written
    here."""
    return {"README.md": (_root() / "skeleton" / DOCUMENTS / "README.md").read_text()}


def kits_files() -> dict[str, str]:
    """What `kits` starts with: a file that says what a kit is, and one
    example of the form. A kit the group wrote is never written over: only
    a file that is missing is written."""
    root = _root() / "skeleton" / KITS
    return {str(path.relative_to(root)): path.read_text() for path in sorted(root.rglob("*")) if path.is_file()}


def notebook_files() -> dict[str, str]:
    """What `cat-notebook` starts with: a file that says what cat puts there."""
    return {"README.md": (_root() / "skeleton" / NOTEBOOK / "README.md").read_text()}


def workflow_pattern(settings: model.Settings) -> str:
    core = settings.core
    return f"{core.owner}/{core.repository}/.github/workflows/*@*"


def _ensure_repository(org: Organization, name: str, description: str, did: list[str]) -> None:
    if org.repository(name) is None:
        org.create_repository(name, description)
        did.append(f"created the repository {name}")


def _ensure_files(org: Organization, repository: str, files: dict[str, str], did: list[str]) -> None:
    for path, content in files.items():
        if org.read_file(repository, path) != content:
            org.write_file(repository, path, content, f"setup: {path}")
            did.append(f"wrote {repository}/{path}")


def setup(
    settings: model.Settings,
    org: Organization,
    *,
    note: str = "",
    extra_classes: dict[str, str] | None = None,
    refresh_classes: bool = False,
) -> list[str]:
    """Create the installation's repositories and what they hold. Returns
    what was done; an empty list means nothing differed. `note` is added to
    the description of each repository it creates (an installation on trial
    beside an older system says so there)."""
    did: list[str] = []
    note = f" ({note})" if note else ""
    _ensure_repository(org, OPERATIONS, "This group's installation of the CAT System" + note, did)
    _ensure_files(org, OPERATIONS, operations_files(settings), did)
    if org.read_file(OPERATIONS, INVENTORY) is None:
        org.write_file(OPERATIONS, INVENTORY, inventory(settings), f"setup: {INVENTORY}")
        did.append(f"wrote {OPERATIONS}/{INVENTORY}")

    if settings.cloud is not None:
        # The repository's jobs are named to the cloud by the workflow they
        # run, so that the cloud can trust the machines workflow and not
        # whoever can write here.
        named = org.cloud_name(OPERATIONS)
        if named.get("use_default", True) or list(named.get("include_claim_keys") or []) != machines.SUBJECT_KEYS:
            org.set_cloud_name(OPERATIONS, machines.SUBJECT_KEYS)
            did.append(f"set how {OPERATIONS}'s jobs are named to the cloud")

    _ensure_repository(
        org, settings.ledger, "The ledger: requests, and the blackboard's replies" + note, did
    )
    ledger = org.repository(settings.ledger)
    have = ledger.labels if ledger else {}
    for label in labels():
        if have.get(label["name"]) != label["color"]:
            org.set_label(settings.ledger, label["name"], label["color"], label["description"])
            did.append(f"set the label {label['name']}")
    _ensure_files(org, settings.ledger, ledger_files(), did)

    _ensure_repository(org, TEMPLATES, "The runner classes this installation can launch" + note, did)
    for path, content in templates_files(extra_classes).items():
        kept = org.read_file(TEMPLATES, path)
        # A class the group edited is left as it is, unless the operator
        # asks for the classes as this release ships them.
        if kept is None or (refresh_classes and kept != content):
            org.write_file(TEMPLATES, path, content, f"setup: {path}")
            did.append(f"wrote {TEMPLATES}/{path}")

    new = org.repository(KITS) is None
    _ensure_repository(org, KITS, "This group's kits: its own ways of doing a kind of work, which a runner follows" + note,
                       did)
    for path, content in kits_files().items():
        if (new and path == "README.md") or org.read_file(KITS, path) is None:
            org.write_file(KITS, path, content, f"setup: {path}")
            did.append(f"wrote {KITS}/{path}")

    if settings.cat is not None:
        new = org.repository(DOCUMENTS) is None
        _ensure_repository(
            org, DOCUMENTS, "What this group has written about itself: its LAB and INTENT, which cat reads" + note, did
        )
        for path, content in documents_files().items():
            # A repository is made with a file of this name already in it.
            if new or org.read_file(DOCUMENTS, path) is None:
                org.write_file(DOCUMENTS, path, content, f"setup: {path}")
                did.append(f"wrote {DOCUMENTS}/{path}")
        new = org.repository(NOTEBOOK) is None
        _ensure_repository(org, NOTEBOOK, "What cat itself writes: files given to it that are in no repository" + note,
                           did)
        for path, content in notebook_files().items():
            if new or org.read_file(NOTEBOOK, path) is None:
                org.write_file(NOTEBOOK, path, content, f"setup: {path}")
                did.append(f"wrote {NOTEBOOK}/{path}")

    policy = org.actions_policy()
    pattern = workflow_pattern(settings)
    if policy.get("allowed_actions") == "selected" and pattern not in policy.get("patterns_allowed", []):
        org.allow_reusable_workflows(pattern)
        did.append(f"allowed the reusable workflows {pattern}")
    return did
