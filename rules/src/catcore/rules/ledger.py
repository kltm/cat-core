"""The one adapter through which the service reaches the ledger.

Everything the service reads from GitHub or writes to it goes through the
`Ledger` protocol, so that a store other than GitHub can replace it later
and so that the rules can be tested with no network.

`GitHubLedger` acts as the blackboard's GitHub App.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from .arrivals import Arrival


class NotKnownYet(Exception):
    """GitHub does not know the thing yet (a workflow committed seconds ago)."""


@dataclass(frozen=True)
class Revision:
    """One text a comment has had. GitHub keeps one for the comment as first
    written and one for each edit."""

    #: When this text was written.
    edited_at: str
    editor: str
    #: The whole text of the comment as it stood from then.
    text: str


@dataclass(frozen=True)
class Comment:
    node_id: str
    id: int
    author: str
    body: str
    created_at: str
    #: Who last edited it, when that is not its author; otherwise empty.
    edited_by_another: str = ""


@dataclass(frozen=True)
class Issue:
    number: int
    node_id: str
    title: str
    body: str
    author: str
    open: bool
    labels: tuple[str, ...]
    comments: tuple[Comment, ...]
    created_at: str = ""
    #: Who last edited the body, when that is not its author; otherwise empty.
    edited_by_another: str = ""


@dataclass(frozen=True)
class WorkflowRun:
    id: int
    #: The run's name, which is the id of the run of work it carries.
    name: str
    #: queued, in_progress, or completed.
    status: str
    #: success, failure, cancelled, timed_out, ...; None until it completes.
    conclusion: str | None
    created_at: str


class Ledger(Protocol):
    def own_login(self) -> str:
        """The account the blackboard writes as."""

    # ----- the ledger's issues ------------------------------------------------

    def issue(self, number: int) -> Issue:
        """An issue as it stands, with its comments in order."""

    def reply(self, number: int, text: str) -> Comment:
        """Write a comment as the blackboard."""

    def rewrite(self, comment_id: int, text: str) -> None:
        """Replace the text of one of the blackboard's own comments."""

    def set_status(self, number: int, status: str | None) -> None:
        """Leave the issue with exactly this status label, or with none."""

    def set_label(self, number: int, name: str, on: bool) -> None:
        """Put a label on the issue, or take it off."""

    def reopen(self, number: int) -> None:
        """Open a closed issue again."""

    def in_progress(self) -> list[int]:
        """The open issues whose status label says a run is in progress."""

    # ----- a request's repository ---------------------------------------------

    def repository_exists(self, repository: str) -> bool:
        """Whether the repository is there."""

    def commit(self, repository: str, files: dict[str, str], message: str) -> str:
        """One commit on the default branch holding these files; its id."""

    def read(self, repository: str, path: str, ref: str | None = None) -> bytes | None:
        """A file at a commit or branch, or None when it is not there."""

    def head(self, repository: str) -> str:
        """The newest commit of the default branch."""

    def tag(self, repository: str, name: str, commit: str) -> None:
        """Name a commit, so that it stays listed."""

    def runs(self, repository: str) -> list[WorkflowRun]:
        """The repository's workflow runs, newest first."""

    def cancel(self, repository: str, run: int) -> None:
        """Ask GitHub to end a workflow run."""

    # ----- as in the first slice ----------------------------------------------

    def changed_since(self, since: datetime) -> list[Arrival]:
        """What happened on the ledger since `since`: issues opened, closed,
        reopened, or labelled, and comments written, open issues and closed."""

    def pushed_since(self, since: datetime) -> list[Arrival]:
        """Pushes to the installation's other repositories since `since`."""

    def create_repository(self, name: str) -> str:
        """Create a private repository in the organization; its full name."""

    def write_file(self, repository: str, path: str, content: str, message: str) -> str:
        """Commit one file; the commit's id."""

    def default_branch(self, repository: str) -> str:
        """The branch a repository's first commit went to."""

    def dispatch(self, repository: str, workflow: str, ref: str, inputs: dict[str, str]) -> None:
        """Start a workflow. Raises NotKnownYet when GitHub does not know it yet."""

    def revisions(self, comment_node_id: str) -> list[Revision]:
        """Every text a comment has had, newest first; the last is the
        comment as first written. Empty for a comment never edited."""


_REVISIONS = """
query($id: ID!) {
  node(id: $id) {
    ... on IssueComment {
      userContentEdits(first: 100) { nodes { editedAt diff editor { login } } }
    }
  }
}
"""

_ISSUE_EVENTS = {"closed", "reopened", "labeled", "unlabeled"}


def _iso(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:%SZ") if value else ""


class GitHubLedger:
    """The ledger on GitHub, reached as the blackboard's App."""

    def __init__(self, *, app_id: str, private_key: str, organization: str, ledger: str) -> None:
        from github import Auth, GithubIntegration

        self._organization = organization
        self._ledger = f"{organization}/{ledger}"
        self._integration = GithubIntegration(auth=Auth.AppAuth(app_id, private_key))
        self._installation = self._integration.get_org_installation(organization)
        self._github = self._installation.get_github_for_installation()
        self._own_login = f"{self._integration.get_app().slug}[bot]"

    def own_login(self) -> str:
        return self._own_login

    def _arrival(self, **fields: Any) -> Arrival:
        return Arrival(own=fields["sender"] == self._own_login, found_on_start=True, **fields)

    def changed_since(self, since: datetime) -> list[Arrival]:
        repo = self._github.get_repo(self._ledger)
        out: list[Arrival] = []
        for issue in repo.get_issues(state="all", since=since, sort="updated", direction="asc"):
            if issue.pull_request is not None:
                continue
            if issue.created_at >= since:
                out.append(
                    self._arrival(
                        event="issues",
                        action="opened",
                        repository=self._ledger,
                        subject=f"issue {issue.number}",
                        sender=issue.user.login,
                        at=_iso(issue.created_at),
                    )
                )
            for event in issue.get_events():
                if event.event in _ISSUE_EVENTS and event.created_at >= since:
                    label = f" label {event.label.name}" if event.label else ""
                    out.append(
                        self._arrival(
                            event="issues",
                            action=event.event,
                            repository=self._ledger,
                            subject=f"issue {issue.number}{label}",
                            sender=event.actor.login if event.actor else "",
                            at=_iso(event.created_at),
                        )
                    )
            for comment in issue.get_comments(since=since):
                edited = comment.updated_at > comment.created_at
                out.append(
                    self._arrival(
                        event="issue_comment",
                        action="edited" if edited else "created",
                        repository=self._ledger,
                        subject=f"comment {issue.number}/{comment.node_id}",
                        sender=comment.user.login,
                        at=_iso(comment.updated_at),
                    )
                )
        return sorted(out, key=lambda a: a.at)

    def pushed_since(self, since: datetime) -> list[Arrival]:
        out: list[Arrival] = []
        for repo in self._installation.get_repos():
            if repo.full_name == self._ledger or not repo.pushed_at or repo.pushed_at < since:
                continue
            for branch in repo.get_branches():
                for commit in repo.get_commits(sha=branch.name, since=since):
                    out.append(
                        self._arrival(
                            event="push",
                            action="",
                            repository=repo.full_name,
                            subject=f"push refs/heads/{branch.name} {commit.sha[:12]}",
                            sender=commit.author.login if commit.author else "",
                            at=_iso(commit.commit.committer.date),
                        )
                    )
        return sorted(out, key=lambda a: a.at)

    def create_repository(self, name: str) -> str:
        org = self._github.get_organization(self._organization)
        return org.create_repo(name, private=True, has_wiki=False, has_projects=False).full_name

    def write_file(self, repository: str, path: str, content: str, message: str) -> str:
        from github import GithubException

        # A repository made a moment ago may refuse a write for some seconds.
        for attempt in range(6):
            try:
                made = self._github.get_repo(repository).create_file(path, message, content)
                return made["commit"].sha
            except GithubException as err:
                if err.status not in (404, 409) or attempt == 5:
                    raise
                time.sleep(3)
        raise AssertionError("unreachable")

    def default_branch(self, repository: str) -> str:
        return self._github.get_repo(repository).default_branch

    def dispatch(self, repository: str, workflow: str, ref: str, inputs: dict[str, str]) -> None:
        repo = self._github.get_repo(repository)
        status, _, _ = repo.requester.requestJson(
            "POST",
            f"{repo.url}/actions/workflows/{workflow}/dispatches",
            input={"ref": ref, "inputs": inputs},
        )
        if status in (404, 422):
            raise NotKnownYet(f"dispatch of {workflow} in {repository}: HTTP {status}")
        if status >= 300:
            raise RuntimeError(f"dispatch of {workflow} in {repository}: HTTP {status}")

    def revisions(self, comment_node_id: str) -> list[Revision]:
        _, data = self._github.requester.graphql_query(_REVISIONS, {"id": comment_node_id})
        edits = ((data.get("data") or {}).get("node") or {}).get("userContentEdits") or {}
        return [
            Revision(
                edited_at=str(node.get("editedAt") or ""),
                editor=str((node.get("editor") or {}).get("login") or ""),
                text=str(node.get("diff") or ""),
            )
            for node in edits.get("nodes") or []
        ]
