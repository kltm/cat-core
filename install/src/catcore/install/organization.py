"""The organization as `setup` and `check` see it, through one small interface.

`GitHubOrganization` acts with the operator's own token. Tests use a fake.
"""
from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Repository:
    name: str
    private: bool
    has_issues: bool
    labels: dict[str, str] = field(default_factory=dict)  # name -> color


class Organization(Protocol):
    def repository(self, name: str) -> Repository | None: ...
    def create_repository(self, name: str, description: str) -> None: ...
    def set_label(self, repository: str, name: str, color: str, description: str) -> None: ...
    def read_file(self, repository: str, path: str) -> str | None: ...
    def write_file(self, repository: str, path: str, content: str, message: str) -> None: ...
    def actions_policy(self) -> dict[str, Any]: ...
    def allow_reusable_workflows(self, pattern: str) -> None: ...
    def in_progress(self, repository: str) -> list[int]: ...
    def secret_names(self) -> list[str]: ...
    def variable_names(self) -> list[str]: ...
    def repository_secret_names(self, repository: str) -> list[str]: ...
    def repository_variable_names(self, repository: str) -> list[str]: ...
    def cloud_name(self, repository: str) -> dict[str, Any]: ...
    def set_cloud_name(self, repository: str, keys: list[str]) -> None: ...
    def deploy_keys(self, repository: str) -> list[str]: ...
    def add_deploy_key(self, repository: str, title: str, key: str) -> None: ...


def operator_token() -> str:
    """The operator's token, from the GitHub command line they are signed in to."""
    done = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=False)
    if done.returncode != 0 or not done.stdout.strip():
        raise RuntimeError("no operator token: sign in with `gh auth login`")
    return done.stdout.strip()


class GitHubOrganization:
    def __init__(self, organization: str, token: str | None = None) -> None:
        from github import Auth, Github

        self._github = Github(auth=Auth.Token(token or operator_token()))
        self._name = organization
        self._org = self._github.get_organization(organization)

    def _repo(self, name: str) -> Any:
        return self._github.get_repo(f"{self._name}/{name}")

    def repository(self, name: str) -> Repository | None:
        from github import UnknownObjectException

        try:
            repo = self._repo(name)
        except UnknownObjectException:
            return None
        labels = {label.name: label.color for label in repo.get_labels()}
        return Repository(name=name, private=repo.private, has_issues=repo.has_issues, labels=labels)

    def deploy_keys(self, repository: str) -> list[str]:
        """The public keys that may reach one repository, and no other."""
        return [str(key.key) for key in self._repo(repository).get_keys()]

    def add_deploy_key(self, repository: str, title: str, key: str) -> None:
        """Give a public key the right to read and write one repository."""
        self._repo(repository).create_key(title, key, read_only=False)

    def create_repository(self, name: str, description: str) -> None:
        from github import GithubException

        repo = self._org.create_repo(
            name, description=description, private=True, has_issues=True, has_wiki=False,
            has_projects=False, auto_init=True,
        )
        # A repository made a moment ago may not answer for its contents yet.
        for _ in range(10):
            try:
                repo.get_contents("README.md")
                return
            except GithubException:
                time.sleep(3)

    def secret_names(self) -> list[str]:
        """The names of the organization's Actions secrets. Never a value:
        GitHub does not give one back."""
        return sorted(secret.name for secret in self._org.get_secrets())

    def variable_names(self) -> list[str]:
        """The names of the organization's Actions variables."""
        return sorted(variable.name for variable in self._org.get_variables())

    def repository_secret_names(self, repository: str) -> list[str]:
        """The names of one repository's own Actions secrets. Never a value."""
        return sorted(secret.name for secret in self._repo(repository).get_secrets())

    def repository_variable_names(self, repository: str) -> list[str]:
        """The names of one repository's own Actions variables."""
        return sorted(variable.name for variable in self._repo(repository).get_variables())

    def cloud_name(self, repository: str) -> dict[str, Any]:
        """How GitHub names this repository's jobs to a cloud: whether by
        its default, the claims the name is made of when not, and the
        repository's own part of the name."""
        _, found = self._repo(repository).requester.requestJsonAndCheck(
            "GET", f"/repos/{self._name}/{repository}/actions/oidc/customization/sub")
        return dict(found or {})

    def set_cloud_name(self, repository: str, keys: list[str]) -> None:
        """Have this repository's jobs named to a cloud by these claims,
        with the repository named by its number and its owner's."""
        self._repo(repository).requester.requestJsonAndCheck(
            "PUT", f"/repos/{self._name}/{repository}/actions/oidc/customization/sub",
            input={"use_default": False, "include_claim_keys": list(keys), "use_immutable_subject": True})

    def in_progress(self, repository: str) -> list[int]:
        """The ledger's open requests whose status says a run is in progress."""
        repo = self._repo(repository)
        found: set[int] = set()
        for label in ("status:launching", "status:running"):
            found |= {i.number for i in repo.get_issues(state="open", labels=[label]) if "/pull/" not in i.html_url}
        return sorted(found)

    def set_label(self, repository: str, name: str, color: str, description: str) -> None:
        from github import UnknownObjectException

        repo = self._repo(repository)
        try:
            repo.get_label(name).edit(name, color, description)
        except UnknownObjectException:
            repo.create_label(name, color, description)

    def read_file(self, repository: str, path: str) -> str | None:
        from github import UnknownObjectException

        try:
            found = self._repo(repository).get_contents(path)
        except UnknownObjectException:
            return None
        return found.decoded_content.decode()  # type: ignore[union-attr]

    def write_file(self, repository: str, path: str, content: str, message: str) -> None:
        from github import UnknownObjectException

        repo = self._repo(repository)
        try:
            found = repo.get_contents(path)
        except UnknownObjectException:
            repo.create_file(path, message, content)
        else:
            repo.update_file(path, message, content, found.sha)  # type: ignore[union-attr]

    def actions_policy(self) -> dict[str, Any]:
        _, data = self._org.requester.requestJsonAndCheck("GET", f"{self._org.url}/actions/permissions")
        policy = dict(data)
        if policy.get("allowed_actions") == "selected":
            _, selected = self._org.requester.requestJsonAndCheck(
                "GET", f"{self._org.url}/actions/permissions/selected-actions"
            )
            policy["patterns_allowed"] = list(selected.get("patterns_allowed") or [])
        return policy

    def allow_reusable_workflows(self, pattern: str) -> None:
        requester = self._org.requester
        _, current = requester.requestJsonAndCheck(
            "GET", f"{self._org.url}/actions/permissions/selected-actions"
        )
        patterns = sorted({*(current.get("patterns_allowed") or []), pattern})
        requester.requestJsonAndCheck(
            "PUT",
            f"{self._org.url}/actions/permissions/selected-actions",
            input={
                "github_owned_allowed": bool(current.get("github_owned_allowed", True)),
                "verified_allowed": bool(current.get("verified_allowed", False)),
                "patterns_allowed": patterns,
            },
        )
