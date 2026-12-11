"""The one adapter through which the service reaches the ledger.

Everything the service reads from GitHub or writes to it goes through the
`Ledger` protocol, so that a store other than GitHub can replace it later
and so that the rules can be tested with no network.

`GitHubLedger` acts as a GitHub App: the blackboard's, or cat's.
"""
from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from .arrivals import Arrival

#: The most a file a workflow run left may be, and the archive it is in, to be read as a report.
LEFT_MAX_BYTES = 1_000_000


#: How many of a repository's workflow runs are read, the newest first: of
#: every workflow, and of one workflow alone.
RUNS, RUNS_OF_ONE = 50, 100


class NotKnownYet(Exception):
    """GitHub does not know the thing yet (a workflow committed seconds ago)."""


class NoSuchIssue(LookupError):
    """The ledger has no issue of this number: not one that could not be read."""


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
class LabelChange:
    """A label put on an issue or taken off, from GitHub's own history."""

    at: str
    actor: str
    name: str
    added: bool


@dataclass(frozen=True)
class Comment:
    node_id: str
    id: int
    author: str
    body: str
    created_at: str
    #: Who last edited it, when that is not its author; otherwise empty.
    edited_by_another: str = ""
    #: When it was last edited; empty for a comment never edited.
    edited_at: str = ""
    #: Collapsed ("hidden") in GitHub's view. Anyone can open it again.
    hidden: bool = False
    #: The blackboard marked it as read: it asked for nothing.
    acknowledged: bool = False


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
        """An issue as it stands, with its comments in order. Raises a
        LookupError when the ledger has no issue of this number."""

    def reply(self, number: int, text: str) -> Comment:
        """Write a comment, as the account this adapter acts as."""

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

    def held(self) -> list[int]:
        """The open issues labelled as holding a go-ahead that is kept."""

    def open_issue(self, title: str, body: str, labels: list[str]) -> int:
        """Open an issue as the blackboard; its number."""

    def close(self, number: int) -> None:
        """Close an issue."""

    def edit_issue(self, number: int, title: str, body: str) -> None:
        """Replace an issue's title and body."""

    def hide(self, comment_node_id: str) -> None:
        """Collapse a comment. This can be undone, by anyone who can read it."""

    def show(self, comment_node_id: str) -> None:
        """Show a collapsed comment again."""

    def delete_comment(self, comment_id: int) -> None:
        """Delete a comment, and with it its edit history. Not undone."""

    def acknowledge(self, comment_node_id: str) -> None:
        """Mark a comment as read by the blackboard, without a reply."""

    def label_changes(self, number: int) -> list[LabelChange]:
        """Every label put on the issue or taken off, oldest first."""

    def incidents(self) -> list[int]:
        """The open issues that are incidents."""

    def labelled(self, label: str) -> list[int]:
        """Every issue that carries a label, open or closed."""

    def open_issues(self) -> list[int]:
        """Every open issue of the ledger, of whatever kind."""

    def search(self, query: str) -> list[int]:
        """The ledger's issues that match a query, open and closed, best first."""

    def changed(self, since: datetime) -> list[int]:
        """The issues changed since a time, open or closed, oldest change first."""

    def changed_at(self, since: datetime) -> dict[int, str]:
        """The same issues, each with GitHub's stamp of its last change."""

    # ----- a request's repository ---------------------------------------------

    def repository_exists(self, repository: str) -> bool:
        """Whether the repository is there."""

    def commit(self, repository: str, files: Mapping[str, str | bytes], message: str) -> str:
        """One commit on the default branch holding these files; its id."""

    def read(self, repository: str, path: str, ref: str | None = None) -> bytes | None:
        """A file at a commit or branch, or None when it is not there."""

    def size(self, repository: str, path: str, ref: str | None = None) -> int | None:
        """A file's size in bytes, without reading it; None when it is not there."""

    def head(self, repository: str) -> str:
        """The newest commit of the default branch."""

    def names(self, repository: str, directory: str) -> list[str]:
        """The names of the files in a directory; empty when it is not there."""

    def files(self, repository: str, directory: str, ref: str | None = None) -> dict[str, int]:
        """Every file under a directory at a commit or the newest one, by
        its path within the directory, with its size. Empty when the
        directory is not there."""

    def tag(self, repository: str, name: str, commit: str) -> None:
        """Name a commit, so that it stays listed."""

    def tag_commit(self, repository: str, name: str) -> str | None:
        """The commit a tag names, or None when the tag is not there."""

    def delete_tag(self, repository: str, name: str) -> None:
        """Take a tag away. One that is not there is left alone."""

    def commit_exists(self, repository: str, commit: str) -> bool:
        """Whether the repository still has the commit."""

    def first_commit(self, repository: str, path: str) -> str | None:
        """The oldest commit of the default branch that touched a path."""

    def last_commit(self, repository: str, path: str) -> str | None:
        """The newest commit of the default branch that touched a path."""

    def plan_rewrite(self, repository: str, prefixes: list[str]) -> dict[str, str]:
        """Make the commits of a default branch on which no file is under
        these directories, and move nothing: the replaced commits, old id to
        new, oldest first. Empty when no commit holds such a file."""

    def move_branch(self, repository: str, commit: str) -> None:
        """Make the default branch end at this commit, whatever it ended at.
        The commits it leaves stay reachable by their ids on GitHub until
        its Support removes them. Not undone."""

    def delete_logs(self, repository: str, run_name: str) -> int:
        """Delete the logs GitHub keeps of the workflow runs with this
        name; how many runs."""

    def runs(self, repository: str, workflow: str | None = None) -> list[WorkflowRun]:
        """The repository's newest workflow runs, newest first: of every
        workflow, or of the one whose file is named. A workflow GitHub does
        not know has none."""

    def cancel(self, repository: str, run: int) -> None:
        """Ask GitHub to end a workflow run."""

    def left_by(self, repository: str, run: int, artifact: str, name: str) -> bytes | None:
        """One file a workflow run left when it ended, from what it kept
        under this artifact's name; None when the run left none, or one
        too large to be a report."""

    def commit_time(self, repository: str, commit: str) -> str | None:
        """When a commit was made, or None when it is not there."""

    def run_timing(self, repository: str, run: int) -> tuple[float, int | None]:
        """How long a workflow run took, in seconds, and the milliseconds
        GitHub bills for it; None when GitHub does not say."""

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
      userContentEdits(first: 100) { nodes { editedAt diff editor { login __typename } } }
    }
    ... on Issue {
      userContentEdits(first: 100) { nodes { editedAt diff editor { login __typename } } }
    }
  }
}
"""

_ISSUE_EVENTS = {"closed", "reopened", "labeled", "unlabeled"}

_HIDE = """
mutation($id: ID!) {
  minimizeComment(input: {subjectId: $id, classifier: OFF_TOPIC}) { minimizedComment { isMinimized } }
}
"""

_ACKNOWLEDGE = """
mutation($id: ID!) {
  addReaction(input: {subjectId: $id, content: EYES}) { reaction { content } }
}
"""

_SHOW = """
mutation($id: ID!) {
  unminimizeComment(input: {subjectId: $id}) { unminimizedComment { isMinimized } }
}
"""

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
        nodes {
          id databaseId body createdAt lastEditedAt isMinimized
          reactionGroups { content viewerHasReacted }
          author { login __typename } editor { login __typename }
        }
      }
    }
  }
}
"""


def _fetched(address: str) -> Any:
    """The bytes at an address that needs no credential, in pieces."""
    import requests

    with requests.get(address, stream=True, timeout=60) as got:
        got.raise_for_status()
        yield from got.iter_content(65536)


def _says_not_found(answer: Any) -> bool:
    """Whether GitHub's answer to a query says the thing asked for is not there."""
    errors = answer.get("errors") if isinstance(answer, dict) else None
    return isinstance(errors, list) and any(isinstance(one, dict) and one.get("type") == "NOT_FOUND" for one in errors)


def _actor(node: dict[str, Any] | None) -> str:
    """An account's login. GitHub's GraphQL interface leaves `[bot]` off an
    App's login, where its other interface and its webhooks put it on."""
    if not node:
        return ""
    return node["login"] + ("[bot]" if node.get("__typename") == "Bot" else "")


def _is_issue(listed: Any) -> bool:
    """Whether an entry of an issue listing is an issue and not a pull
    request. Read from the address, which every entry has: asking an entry
    for a field the listing left out makes one more call for each entry."""
    return "/pull/" not in (listed.html_url or "")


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
        self._repos: dict[str, Any] = {}

    def _repo(self, name: str) -> Any:
        """A repository's handle. Asking GitHub for it is a call of its own,
        so it is asked for once."""
        if name not in self._repos:
            self._repos[name] = self._github.get_repo(name)
        return self._repos[name]

    def own_login(self) -> str:
        return self._own_login

    def _arrival(self, **fields: Any) -> Arrival:
        return Arrival(own=fields["sender"] == self._own_login, found_on_start=True, **fields)

    def changed_since(self, since: datetime) -> list[Arrival]:
        repo = self._repo(self._ledger)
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
                made = self._repo(repository).create_file(path, message, content)
                return made["commit"].sha
            except GithubException as err:
                if err.status not in (404, 409) or attempt == 5:
                    raise
                time.sleep(3)
        raise AssertionError("unreachable")

    def default_branch(self, repository: str) -> str:
        return self._repo(repository).default_branch

    def dispatch(self, repository: str, workflow: str, ref: str, inputs: dict[str, str]) -> None:
        repo = self._repo(repository)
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
                editor=_actor(node.get("editor")),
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
            try:
                _, data = self._github.requester.graphql_query(
                    _ISSUE, {"owner": owner, "name": name, "number": number, "after": after}
                )
            except Exception as err:
                if _says_not_found(getattr(err, "data", None)):
                    raise NoSuchIssue(number) from None
                raise
            if _says_not_found(data):
                raise NoSuchIssue(number)
            found = ((data.get("data") or {}).get("repository") or {}).get("issue")
            if found is None:
                raise NoSuchIssue(number)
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
                        edited_at=node.get("lastEditedAt") or "",
                        hidden=bool(node.get("isMinimized")),
                        acknowledged=any(group.get("content") == "EYES" and group.get("viewerHasReacted")
                                         for group in node.get("reactionGroups") or []),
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
        return self._repo(self._ledger).get_issue(number)

    def reply(self, number: int, text: str) -> Comment:
        made = self._issue(number).create_comment(text)
        return Comment(node_id=made.node_id, id=made.id, author=self._own_login, body=text,
                       created_at=_iso(made.created_at))

    def rewrite(self, comment_id: int, text: str) -> None:
        repo = self._repo(self._ledger)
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
        repo = self._repo(self._ledger)
        found: set[int] = set()
        for label in ("status:launching", "status:running"):
            found |= {i.number for i in repo.get_issues(state="open", labels=[label]) if _is_issue(i)}
        return sorted(found)

    def held(self) -> list[int]:
        repo = self._repo(self._ledger)
        return sorted(i.number for i in repo.get_issues(state="open", labels=["held"]) if _is_issue(i))

    def changed(self, since: datetime) -> list[int]:
        return list(self.changed_at(since))

    def changed_at(self, since: datetime) -> dict[int, str]:
        repo = self._repo(self._ledger)
        issues = repo.get_issues(state="all", since=since, sort="updated", direction="asc")
        return {i.number: _iso(i.updated_at) for i in issues if _is_issue(i)}

    def open_issue(self, title: str, body: str, labels: list[str]) -> int:
        return self._repo(self._ledger).create_issue(title=title, body=body, labels=labels).number

    def close(self, number: int) -> None:
        self._issue(number).edit(state="closed")

    def edit_issue(self, number: int, title: str, body: str) -> None:
        self._issue(number).edit(title=title, body=body)

    def hide(self, comment_node_id: str) -> None:
        self._github.requester.graphql_query(_HIDE, {"id": comment_node_id})

    def show(self, comment_node_id: str) -> None:
        self._github.requester.graphql_query(_SHOW, {"id": comment_node_id})

    def acknowledge(self, comment_node_id: str) -> None:
        self._github.requester.graphql_query(_ACKNOWLEDGE, {"id": comment_node_id})

    def delete_comment(self, comment_id: int) -> None:
        from github import GithubException

        repo = self._repo(self._ledger)
        try:
            repo.requester.requestJsonAndCheck("DELETE", f"{repo.url}/issues/comments/{comment_id}")
        except GithubException as err:
            if err.status != 404:  # already gone
                raise

    def label_changes(self, number: int) -> list[LabelChange]:
        out = [
            LabelChange(at=_iso(event.created_at), actor=event.actor.login if event.actor else "",
                        name=event.label.name, added=event.event == "labeled")
            for event in self._issue(number).get_events()
            if event.event in ("labeled", "unlabeled") and event.label is not None
        ]
        return sorted(out, key=lambda change: change.at)

    def search(self, query: str) -> list[int]:
        found = self._github.search_issues(f"repo:{self._ledger} is:issue {query}")
        out: list[int] = []
        for issue in found:
            out.append(issue.number)
            if len(out) == 30:
                break
        return out

    def incidents(self) -> list[int]:
        repo = self._repo(self._ledger)
        return sorted(i.number for i in repo.get_issues(state="open", labels=["kind:incident"]) if _is_issue(i))

    def labelled(self, label: str) -> list[int]:
        repo = self._repo(self._ledger)
        return sorted(i.number for i in repo.get_issues(state="all", labels=[label]) if _is_issue(i))

    def open_issues(self) -> list[int]:
        return sorted(i.number for i in self._repo(self._ledger).get_issues(state="open") if _is_issue(i))

    # ----- a request's repository -------------------------------------------------

    def tag_commit(self, repository: str, name: str) -> str | None:
        from github import GithubException

        try:
            return self._repo(repository).get_git_ref(f"tags/{name}").object.sha
        except GithubException as err:
            if err.status == 404:
                return None
            raise

    def delete_tag(self, repository: str, name: str) -> None:
        from github import GithubException

        try:
            self._repo(repository).get_git_ref(f"tags/{name}").delete()
        except GithubException as err:
            if err.status not in (404, 422):
                raise

    def commit_exists(self, repository: str, commit: str) -> bool:
        from github import GithubException

        try:
            self._repo(repository).get_git_commit(commit)
        except GithubException as err:
            if err.status in (404, 409, 422):
                return False
            raise
        return True

    def last_commit(self, repository: str, path: str) -> str | None:
        repo = self._repo(repository)
        for commit in repo.get_commits(sha=repo.default_branch, path=path):
            return commit.sha  # newest first
        return None

    def first_commit(self, repository: str, path: str) -> str | None:
        repo = self._repo(repository)
        found = None
        for commit in repo.get_commits(sha=repo.default_branch, path=path):
            found = commit.sha  # newest first: the last one seen is the oldest
        return found

    def plan_rewrite(self, repository: str, prefixes: list[str]) -> dict[str, str]:
        from github import InputGitAuthor, InputGitTreeElement

        repo = self._repo(repository)
        commits = list(repo.get_commits(sha=repo.default_branch))
        commits.reverse()  # oldest first
        under = tuple(prefix.rstrip("/") + "/" for prefix in prefixes)
        replaced: dict[str, str] = {}

        def stamp(who: Any) -> InputGitAuthor:
            return InputGitAuthor(who.name, who.email, who.date.strftime("%Y-%m-%dT%H:%M:%SZ"))

        for commit in commits:
            git = commit.commit
            held = [entry for entry in repo.get_git_tree(git.tree.sha, recursive=True).tree
                    if entry.type == "blob" and entry.path.startswith(under)]
            if not held and not any(parent.sha in replaced for parent in git.parents):
                continue
            tree = git.tree
            if held:
                # A file given with no object id is taken out of the tree.
                gone = [InputGitTreeElement(entry.path, entry.mode, "blob", sha=None) for entry in held]
                tree = repo.create_git_tree(gone, git.tree)
            parents = [repo.get_git_commit(replaced.get(parent.sha, parent.sha)) for parent in git.parents]
            made = repo.create_git_commit(git.message, tree, parents, stamp(git.author), stamp(git.committer))
            replaced[commit.sha] = made.sha
        return replaced

    def move_branch(self, repository: str, commit: str) -> None:
        repo = self._repo(repository)
        repo.get_git_ref(f"heads/{repo.default_branch}").edit(commit, force=True)

    def delete_logs(self, repository: str, run_name: str) -> int:
        from github import GithubException

        repo = self._repo(repository)
        done = 0
        for run in repo.get_workflow_runs():
            if run.display_title != run_name:
                continue
            try:
                repo.requester.requestJsonAndCheck("DELETE", f"{run.url}/logs")
                done += 1
            except GithubException as err:
                if err.status not in (404, 410):  # no logs, or already gone
                    raise
        return done

    def repository_exists(self, repository: str) -> bool:
        from github import UnknownObjectException

        try:
            self._repos[repository] = self._github.get_repo(repository)
        except UnknownObjectException:
            self._repos.pop(repository, None)
            return False
        return True

    def commit(self, repository: str, files: Mapping[str, str | bytes], message: str) -> str:
        import base64

        from github import InputGitTreeElement

        repo = self._repo(repository)
        ref = repo.get_git_ref(f"heads/{repo.default_branch}")
        parent = repo.get_git_commit(ref.object.sha)
        elements = []
        for path, content in sorted(files.items()):
            if isinstance(content, str):
                elements.append(InputGitTreeElement(path, "100644", "blob", content=content))
            else:
                # Bytes go up as a blob of their own: a tree's own content is text.
                blob = repo.create_git_blob(base64.b64encode(content).decode(), "base64")
                elements.append(InputGitTreeElement(path, "100644", "blob", sha=blob.sha))
        tree = repo.create_git_tree(elements, parent.tree)
        made = repo.create_git_commit(message, tree, [parent])
        ref.edit(made.sha)
        return made.sha

    def _contents(self, repository: str, path: str, ref: str | None) -> Any:
        from github import GithubException

        repo = self._repo(repository)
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
        blob = self._repo(repository).get_git_blob(found.sha)
        return base64.b64decode(blob.content)

    def size(self, repository: str, path: str, ref: str | None = None) -> int | None:
        found = self._contents(repository, path, ref)
        return None if found is None else int(found.size)

    def head(self, repository: str) -> str:
        repo = self._repo(repository)
        return repo.get_git_ref(f"heads/{repo.default_branch}").object.sha

    def names(self, repository: str, directory: str) -> list[str]:
        from github import GithubException

        try:
            found = self._repo(repository).get_contents(directory)
        except GithubException as err:
            if err.status == 404:
                return []
            raise
        return sorted(entry.name for entry in found) if isinstance(found, list) else []

    def files(self, repository: str, directory: str, ref: str | None = None) -> dict[str, int]:
        from github import GithubException

        repo = self._repo(repository)
        try:
            tree = repo.get_git_tree(ref or repo.get_git_ref(f"heads/{repo.default_branch}").object.sha,
                                     recursive=True)
        except GithubException as err:
            if err.status in (404, 409, 422):
                return {}
            raise
        prefix = directory.strip("/") + "/"
        return {entry.path.removeprefix(prefix): int(entry.size or 0) for entry in tree.tree
                if entry.type == "blob" and entry.path.startswith(prefix)}

    def tag(self, repository: str, name: str, commit: str) -> None:
        from github import GithubException

        try:
            self._repo(repository).create_git_ref(f"refs/tags/{name}", commit)
        except GithubException as err:
            if err.status != 422:  # the tag is already there
                raise

    def runs(self, repository: str, workflow: str | None = None) -> list[WorkflowRun]:
        from github import GithubException

        repo = self._repo(repository)
        if workflow is not None:
            try:
                _, listed = repo.requester.requestJsonAndCheck(
                    "GET", f"{repo.url}/actions/workflows/{workflow}/runs", parameters={"per_page": RUNS_OF_ONE})
            except GithubException as err:
                if err.status == 404:  # GitHub does not know the workflow (yet)
                    return []
                raise
            return [WorkflowRun(id=int(run["id"]), name=str(run.get("display_title") or ""), status=str(run["status"]),
                                conclusion=run.get("conclusion"), created_at=str(run["created_at"]))
                    for run in (listed or {}).get("workflow_runs") or []][:RUNS_OF_ONE]
        out: list[WorkflowRun] = []
        # Walked, not sliced: a slice of an empty listing raises.
        for run in repo.get_workflow_runs():
            out.append(WorkflowRun(id=run.id, name=run.display_title, status=run.status,
                                   conclusion=run.conclusion, created_at=_iso(run.created_at)))
            if len(out) == RUNS:
                break
        return out

    def cancel(self, repository: str, run: int) -> None:
        self._repo(repository).get_workflow_run(run).cancel()

    def left_by(self, repository: str, run: int, artifact: str, name: str) -> bytes | None:
        import io
        import zipfile
        import zlib

        repo = self._repo(repository)
        _, listed = repo.requester.requestJsonAndCheck("GET", f"{repo.url}/actions/runs/{run}/artifacts")
        for one in (listed or {}).get("artifacts") or []:
            if one.get("name") != artifact or one.get("expired") or int(one.get("size_in_bytes") or 0) > LEFT_MAX_BYTES:
                continue
            # GitHub answers with another address, good for a minute, to fetch the archive from. It is asked
            # for as any other answer is (asked for as a file, GitHub refuses: seen 2026-12-10), and the
            # App's token is not sent to that address.
            status, headers, _ = repo.requester.requestJson("GET", f"{repo.url}/actions/artifacts/{one['id']}/zip")
            where = {key.lower(): value for key, value in (headers or {}).items()}.get("location")
            if status != 302 or not where:
                raise RuntimeError(f"the archive a run of {repository} left: HTTP {status}")
            packed = bytearray()
            for piece in _fetched(where):
                packed += piece
                if len(packed) > LEFT_MAX_BYTES:
                    return None
            try:
                with zipfile.ZipFile(io.BytesIO(bytes(packed))) as archive:
                    inside = next((info for info in archive.infolist() if info.filename == name), None)
                    if inside is None or inside.file_size > LEFT_MAX_BYTES:
                        return None
                    # No more is unpacked than the archive says the file holds.
                    return archive.read(inside)
            except (zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError):
                # Not an archive, or one that does not unpack as it says: nothing was left that can be read.
                return None
        return None

    def commit_time(self, repository: str, commit: str) -> str | None:
        from github import GithubException

        try:
            return _iso(self._repo(repository).get_git_commit(commit).committer.date)
        except GithubException as err:
            if err.status in (404, 409, 422):
                return None
            raise

    def run_timing(self, repository: str, run: int) -> tuple[float, int | None]:
        found = self._repo(repository).get_workflow_run(run)
        timing = found.timing()
        billable = getattr(timing, "billable", None) or {}
        billed = sum(int(part.get("total_ms") or 0) for part in billable.values()) if billable else None
        took = getattr(timing, "run_duration_ms", None)
        if took is None:
            took = (found.updated_at - found.run_started_at).total_seconds() * 1000
        return float(took) / 1000, billed

