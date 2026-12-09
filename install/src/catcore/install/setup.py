"""`setup`: create what an installation needs. Safe to run twice.

Each step looks at what is there and changes only what differs; the list it
returns says what it did.
"""
from __future__ import annotations

from importlib import resources
from pathlib import Path

import yaml
from catcore.contracts import dump, model

from .organization import Organization

OPERATIONS = "cat-operations"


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
    return files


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


def setup(settings: model.Settings, org: Organization, *, note: str = "") -> list[str]:
    """Create the installation's repositories and what they hold. Returns
    what was done; an empty list means nothing differed. `note` is added to
    the description of each repository it creates (an installation on trial
    beside an older system says so there)."""
    did: list[str] = []
    note = f" ({note})" if note else ""
    _ensure_repository(org, OPERATIONS, "This group's installation of the CAT System" + note, did)
    _ensure_files(org, OPERATIONS, operations_files(settings), did)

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

    policy = org.actions_policy()
    pattern = workflow_pattern(settings)
    if policy.get("allowed_actions") == "selected" and pattern not in policy.get("patterns_allowed", []):
        org.allow_reusable_workflows(pattern)
        did.append(f"allowed the reusable workflows {pattern}")
    return did
