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

    def changed(self, since: datetime) -> list[int]:
        """The issues changed since a time, open or closed, oldest change first."""

    # ----- a request's repository ---------------------------------------------

    def repository_exists(self, repository: str) -> bool:
        """Whether the repository is there."""

    def commit(self, repository: str, files: dict[str, str], message: str) -> str:
        """One commit on the default branch holding these files; its id."""

    def read(self, repository: str, path: str, ref: str | None = None) -> bytes | None:
        """A file at a commit or branch, or None when it is not there."""

    def size(self, repository: str, path: str, ref: str | None = None) -> int | None:
        """A file's size in bytes, without reading it; None when it is not there."""

    def head(self, repository: str) -> str:
        """The newest commit of the default branch."""

    def names(self, repository: str, directory: str) -> list[str]:
        """The names of the files in a directory; empty when it is not there."""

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

_ISSUE = """
query($owner: String!, $name: String!, $number: Int!, $after: String) {
  repository(owner: $owner, name: $name) {
    issue(number: $number) {
      id title body state createdAt
      author { login __typename }
      editor { login __typename }
      labels(first: 100) { nodes { name } }
      comments(first: 100, after: $after) {
        pageInfo { hasNextPage endCursor }
        nodes { id databaseId body createdAt author { login __typename } editor { login __typename } }
      }
    }
  }
}
"""


def _actor(node: dict[str, Any] | None) -> str:
    """An account's login. GitHub's GraphQL interface leaves `[bot]` off an
    App's login, where its other interface and its webhooks put it on."""
    if not node:
        return ""
    return node["login"] + ("[bot]" if node.get("__typename") == "Bot" else "")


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
        from github import GithubException

        org = self._github.get_organization(self._organization)
        # GitHub makes the first commit (a README), so that the launch that
        # follows can be one commit holding every file.
        repo = org.create_repo(name, private=True, has_wiki=False, has_projects=False, auto_init=True)
        for _ in range(10):
            try:
                repo.get_git_ref(f"heads/{repo.default_branch}")
                break
            except GithubException:
                time.sleep(2)
        return repo.full_name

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

    # ----- the ledger's issues ----------------------------------------------------

    def issue(self, number: int) -> Issue:
        owner, name = self._ledger.split("/")
        comments: list[Comment] = []
        after = None
        while True:
            _, data = self._github.requester.graphql_query(
                _ISSUE, {"owner": owner, "name": name, "number": number, "after": after}
            )
            found = data["data"]["repository"]["issue"]
            page = found["comments"]
            for node in page["nodes"]:
                author = _actor(node["author"])
                editor = _actor(node["editor"])
                comments.append(
                    Comment(
                        node_id=node["id"],
                        id=node["databaseId"],
                        author=author,
                        body=node["body"],
                        created_at=node["createdAt"],
                        edited_by_another=editor if editor and editor != author else "",
                    )
                )
            if not page["pageInfo"]["hasNextPage"]:
                break
            after = page["pageInfo"]["endCursor"]
        author = _actor(found["author"])
        editor = _actor(found["editor"])
        return Issue(
            number=number,
            node_id=found["id"],
            title=found["title"],
            body=found["body"],
            author=author,
            open=found["state"] == "OPEN",
            labels=tuple(node["name"] for node in found["labels"]["nodes"]),
            comments=tuple(comments),
            created_at=found["createdAt"],
            edited_by_another=editor if editor and editor != author else "",
        )

    def _issue(self, number: int) -> Any:
        return self._github.get_repo(self._ledger).get_issue(number)

    def reply(self, number: int, text: str) -> Comment:
        made = self._issue(number).create_comment(text)
        return Comment(node_id=made.node_id, id=made.id, author=self._own_login, body=text,
                       created_at=_iso(made.created_at))

    def rewrite(self, comment_id: int, text: str) -> None:
        repo = self._github.get_repo(self._ledger)
        repo.requester.requestJsonAndCheck("PATCH", f"{repo.url}/issues/comments/{comment_id}", input={"body": text})

    def set_status(self, number: int, status: str | None) -> None:
        issue = self._issue(number)
        have = {label.name for label in issue.labels}
        for name in sorted(have):
            if name.startswith("status:") and name != status:
                issue.remove_from_labels(name)
        if status and status not in have:
            issue.add_to_labels(status)

    def set_label(self, number: int, name: str, on: bool) -> None:
        issue = self._issue(number)
        have = {label.name for label in issue.labels}
        if on and name not in have:
            issue.add_to_labels(name)
        elif not on and name in have:
            issue.remove_from_labels(name)

    def reopen(self, number: int) -> None:
        self._issue(number).edit(state="open")

    def in_progress(self) -> list[int]:
        repo = self._github.get_repo(self._ledger)
        found: set[int] = set()
        for label in ("status:launching", "status:running"):
            found |= {i.number for i in repo.get_issues(state="open", labels=[label]) if i.pull_request is None}
        return sorted(found)

    def changed(self, since: datetime) -> list[int]:
        repo = self._github.get_repo(self._ledger)
        issues = repo.get_issues(state="all", since=since, sort="updated", direction="asc")
        return [i.number for i in issues if i.pull_request is None]

    # ----- a request's repository -------------------------------------------------

    def repository_exists(self, repository: str) -> bool:
        from github import UnknownObjectException

        try:
            self._github.get_repo(repository)
        except UnknownObjectException:
            return False
        return True

    def commit(self, repository: str, files: dict[str, str], message: str) -> str:
        from github import InputGitTreeElement

        repo = self._github.get_repo(repository)
        ref = repo.get_git_ref(f"heads/{repo.default_branch}")
        parent = repo.get_git_commit(ref.object.sha)
        elements = [InputGitTreeElement(path, "100644", "blob", content=text) for path, text in sorted(files.items())]
        tree = repo.create_git_tree(elements, parent.tree)
        made = repo.create_git_commit(message, tree, [parent])
        ref.edit(made.sha)
        return made.sha

    def _contents(self, repository: str, path: str, ref: str | None) -> Any:
        from github import GithubException

        repo = self._github.get_repo(repository)
        try:
            found = repo.get_contents(path, ref=ref) if ref else repo.get_contents(path)
        except GithubException as err:
            if err.status == 404:
                return None
            raise
        return None if isinstance(found, list) else found

    def read(self, repository: str, path: str, ref: str | None = None) -> bytes | None:
        import base64

        found = self._contents(repository, path, ref)
        if found is None:
            return None
        if found.encoding == "base64":
            return found.decoded_content
        # Past a megabyte the contents come as a blob.
        blob = self._github.get_repo(repository).get_git_blob(found.sha)
        return base64.b64decode(blob.content)

    def size(self, repository: str, path: str, ref: str | None = None) -> int | None:
        found = self._contents(repository, path, ref)
        return None if found is None else int(found.size)

    def head(self, repository: str) -> str:
        repo = self._github.get_repo(repository)
        return repo.get_git_ref(f"heads/{repo.default_branch}").object.sha

    def names(self, repository: str, directory: str) -> list[str]:
        from github import GithubException

        try:
            found = self._github.get_repo(repository).get_contents(directory)
        except GithubException as err:
            if err.status == 404:
                return []
            raise
        return sorted(entry.name for entry in found) if isinstance(found, list) else []

    def tag(self, repository: str, name: str, commit: str) -> None:
        from github import GithubException

        try:
            self._github.get_repo(repository).create_git_ref(f"refs/tags/{name}", commit)
        except GithubException as err:
            if err.status != 422:  # the tag is already there
                raise

    def runs(self, repository: str) -> list[WorkflowRun]:
        out: list[WorkflowRun] = []
        # Walked, not sliced: a slice of an empty listing raises.
        for run in self._github.get_repo(repository).get_workflow_runs():
            out.append(WorkflowRun(id=run.id, name=run.display_title, status=run.status,
                                   conclusion=run.conclusion, created_at=_iso(run.created_at)))
            if len(out) == 50:
                break
        return out

    def cancel(self, repository: str, run: int) -> None:
        self._github.get_repo(repository).get_workflow_run(run).cancel()

