"""A ledger held in memory, and the hands that write on it in tests."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

import yaml
from catcore.blackboard.ledger import RUNS, RUNS_OF_ONE, NoSuchIssue
from catcore.contracts import CONTRACT_VERSION, markers
from catcore.rules.arrivals import Arrival
from catcore.rules.ledger import (
    Comment,
    Issue,
    LabelChange,
    NotKnownYet,
    Revision,
    WorkflowRun,
)
from catcore.rules.trail import Trail

OWN = "example-blackboard[bot]"
ORG = "example-org"
LEDGER = f"{ORG}/ledger"


def sha(content: bytes | str) -> str:
    return hashlib.sha256(content.encode() if isinstance(content, str) else content).hexdigest()


@dataclass
class Repo:
    files: dict[str, dict[str, bytes]] = field(default_factory=lambda: {"main": {}})
    commits: dict[str, dict[str, bytes]] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)
    #: Each commit's parent.
    parents: dict[str, str | None] = field(default_factory=dict)
    #: When each commit was made.
    made: dict[str, str] = field(default_factory=dict)
    tags: dict[str, str] = field(default_factory=dict)
    logs_deleted: list[str] = field(default_factory=list)
    runs: list[WorkflowRun] = field(default_factory=list)


@dataclass
class MemoryLedger:
    clock: datetime = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
    issues: dict[int, Issue] = field(default_factory=dict)
    #: The ledger's own repository is there from the start, as on GitHub.
    repos: dict[str, Repo] = field(default_factory=lambda: {LEDGER: Repo()})
    dispatches: list[tuple[str, str, str, dict[str, str]]] = field(default_factory=list)
    #: The workflow each run is of.
    of_workflow: dict[int, str] = field(default_factory=dict)
    #: What workflow runs left when they ended.
    left: dict[tuple[str, int, str, str], bytes] = field(default_factory=dict)
    cancelled: list[tuple[str, int]] = field(default_factory=list)
    #: How many dispatches fail before GitHub "knows" the workflow.
    unknown_for: int = 0
    #: GitHub's own history: every text a comment has had, and every label change.
    history: dict[str, list[Revision]] = field(default_factory=dict)
    label_log: dict[int, list[LabelChange]] = field(default_factory=dict)
    deleted: list[int] = field(default_factory=list)
    #: The blackboard's own copy of its replies, kept beside the ledger and
    #: not in it. On a host it is a directory that outlives the service, so
    #: every board a test builds against one ledger is given this one: a
    #: second board is a restart, and a restart does not lose the store.
    #: Since step 5 the comments alone no longer give a record's progress,
    #: so this is where a test reads the state of the work from.
    trail: Trail = field(default_factory=Trail)
    _ids: int = 0

    # ----- helpers -------------------------------------------------------------

    def now(self) -> datetime:
        return self.clock

    def later(self, seconds: float) -> None:
        self.clock += timedelta(seconds=seconds)

    def _stamp(self) -> str:
        self.clock += timedelta(seconds=1)
        return self.clock.strftime("%Y-%m-%dT%H:%M:%SZ")

    def _id(self) -> int:
        self._ids += 1
        return self._ids

    def _comment(self, number: int, author: str, body: str) -> Comment:
        issue = self.issues[number]
        ident = self._id()
        made = Comment(node_id=f"IC_{ident}", id=ident, author=author, body=body, created_at=self._stamp())
        self.issues[number] = replace(issue, comments=(*issue.comments, made))
        return made

    # ----- what people and runners do ------------------------------------------

    def opens(self, title: str, body: str = "", author: str = "a-researcher") -> int:
        number = len(self.issues) + 1
        self.issues[number] = Issue(number=number, node_id=f"I_{number}", title=title, body=body, author=author,
                                    open=True, labels=(), comments=(), created_at=self._stamp())
        return number

    def says(self, number: int, body: str, author: str = "a-researcher") -> Comment:
        return self._comment(number, author, body)

    def closes(self, number: int) -> None:
        self.issues[number] = replace(self.issues[number], open=False)

    def labels_by_hand(self, number: int, labels: tuple[str, ...], actor: str = "a-researcher") -> None:
        before = set(self.issues[number].labels)
        self.issues[number] = replace(self.issues[number], labels=labels)
        for name in sorted(before ^ set(labels)):
            self._label_change(number, actor, name, name in labels)

    def _label_change(self, number: int, actor: str, name: str, added: bool) -> None:
        self.label_log.setdefault(number, []).append(LabelChange(at=self._stamp(), actor=actor, name=name, added=added))

    def _find(self, node_id: str) -> tuple[int, Comment]:
        for number, issue in self.issues.items():
            for comment in issue.comments:
                if comment.node_id == node_id:
                    return number, comment
        raise KeyError(node_id)

    def _swap(self, number: int, node_id: str, **changes: object) -> None:
        issue = self.issues[number]
        comments = tuple(replace(c, **changes) if c.node_id == node_id else c for c in issue.comments)  # type: ignore[arg-type]
        self.issues[number] = replace(issue, comments=comments)

    def _edit(self, node_id: str, text: str, editor: str) -> None:
        number, comment = self._find(node_id)
        stamp = self._stamp()
        kept = self.history.setdefault(node_id, [Revision(edited_at=comment.created_at, editor=comment.author,
                                                          text=comment.body)])
        kept.insert(0, Revision(edited_at=stamp, editor=editor, text=text))
        self._swap(number, node_id, body=text, edited_at=stamp,
                   edited_by_another="" if editor == comment.author else editor)

    def edits_by_hand(self, node_id: str, text: str, editor: str = "a-maintainer") -> None:
        """Someone with rights in GitHub edits a comment that is not theirs."""
        self._edit(node_id, text, editor)

    def deletes_by_hand(self, node_id: str) -> None:
        number, _ = self._find(node_id)
        issue = self.issues[number]
        self.issues[number] = replace(issue, comments=tuple(c for c in issue.comments if c.node_id != node_id))

    def shows_by_hand(self, node_id: str) -> None:
        number, _ = self._find(node_id)
        self._swap(number, node_id, hidden=False)

    def runner_writes(self, repository: str, files: dict[str, str | bytes], branch: str = "main") -> str:
        """A runner's push: the commit's id."""
        return self._commit(repository, files, branch)

    def job(self, repository: str, name: str, status: str, conclusion: str | None = None) -> None:
        repo = self.repos[repository]
        repo.runs = [replace(r, status=status, conclusion=conclusion) if r.name == name else r for r in repo.runs]

    # ----- the Ledger protocol: the ledger's issues -----------------------------

    def own_login(self) -> str:
        return OWN

    def issue(self, number: int) -> Issue:
        if number not in self.issues:
            raise NoSuchIssue(number)  # as GitHub's adapter says it
        return self.issues[number]

    def reply(self, number: int, text: str) -> Comment:
        return self._comment(number, OWN, text)

    def rewrite(self, comment_id: int, text: str) -> None:
        for issue in list(self.issues.values()):
            for comment in issue.comments:
                if comment.id == comment_id:
                    self._edit(comment.node_id, text, OWN)

    def set_status(self, number: int, status: str | None) -> None:
        issue = self.issues[number]
        before = {label for label in issue.labels if label.startswith("status:")}
        kept = tuple(label for label in issue.labels if not label.startswith("status:"))
        self.issues[number] = replace(issue, labels=(*kept, status) if status else kept)
        for name in sorted(before ^ ({status} if status else set())):
            self._label_change(number, OWN, name, name == status)

    def set_label(self, number: int, name: str, on: bool) -> None:
        issue = self.issues[number]
        if (name in issue.labels) == on:
            return
        kept = tuple(label for label in issue.labels if label != name)
        self.issues[number] = replace(issue, labels=(*kept, name) if on else kept)
        self._label_change(number, OWN, name, on)

    def reopen(self, number: int) -> None:
        self.issues[number] = replace(self.issues[number], open=True)

    def open_issue(self, title: str, body: str, labels: list[str]) -> int:
        number = self.opens(title, body, author=OWN)
        self.issues[number] = replace(self.issues[number], labels=tuple(labels))
        return number

    def close(self, number: int) -> None:
        self.issues[number] = replace(self.issues[number], open=False)

    def edit_issue(self, number: int, title: str, body: str) -> None:
        issue = self.issues[number]
        self.issues[number] = replace(issue, title=title, body=body,
                                      edited_by_another="" if issue.author == OWN else OWN)

    def body_by_hand(self, number: int, body: str, editor: str = "a-maintainer") -> None:
        issue = self.issues[number]
        kept = self.history.setdefault(issue.node_id, [Revision(edited_at=issue.created_at, editor=issue.author,
                                                                text=issue.body)])
        kept.insert(0, Revision(edited_at=self._stamp(), editor=editor, text=body))
        self.issues[number] = replace(issue, body=body, edited_by_another="" if editor == issue.author else editor)

    def hide(self, comment_node_id: str) -> None:
        number, _ = self._find(comment_node_id)
        self._swap(number, comment_node_id, hidden=True)

    def show(self, comment_node_id: str) -> None:
        number, _ = self._find(comment_node_id)
        self._swap(number, comment_node_id, hidden=False)

    def acknowledge(self, comment_node_id: str) -> None:
        number, _ = self._find(comment_node_id)
        self._swap(number, comment_node_id, acknowledged=True)

    def delete_comment(self, comment_id: int) -> None:
        for number, issue in list(self.issues.items()):
            if any(c.id == comment_id for c in issue.comments):
                self.issues[number] = replace(issue, comments=tuple(c for c in issue.comments if c.id != comment_id))
                self.deleted.append(comment_id)

    def label_changes(self, number: int) -> list[LabelChange]:
        return list(self.label_log.get(number, []))

    def incidents(self) -> list[int]:
        return [n for n, issue in self.issues.items() if issue.open and "kind:incident" in issue.labels]

    def labelled(self, label: str) -> list[int]:
        return [n for n, issue in self.issues.items() if label in issue.labels]

    def open_issues(self) -> list[int]:
        return [n for n, issue in self.issues.items() if issue.open]

    def search(self, query: str) -> list[int]:
        words = query.lower().split()
        return [n for n, issue in self.issues.items()
                if all(word in (issue.title + " " + issue.body).lower() for word in words)]

    def in_progress(self) -> list[int]:
        wanted = {"status:launching", "status:running"}
        return [n for n, issue in self.issues.items() if issue.open and wanted & set(issue.labels)]

    def held(self) -> list[int]:
        return [n for n, issue in self.issues.items() if issue.open and "held" in issue.labels]

    # ----- the Ledger protocol: repositories -------------------------------------

    def repository_exists(self, repository: str) -> bool:
        return repository in self.repos

    def create_repository(self, name: str) -> str:
        self.repos[f"{ORG}/{name}"] = Repo()
        return f"{ORG}/{name}"

    def _commit(self, repository: str, files: dict[str, str | bytes], branch: str = "main") -> str:
        repo = self.repos[repository]
        tree = repo.files.setdefault(branch, {})
        for path, content in files.items():
            tree[path] = content.encode() if isinstance(content, str) else content
        ident = sha(f"{repository}:{self._id()}")[:40]
        repo.commits[ident] = dict(tree)
        repo.made[ident] = self._stamp()
        if branch == "main":
            repo.parents[ident] = repo.order[-1] if repo.order else None
            repo.order.append(ident)
        return ident

    def tag_commit(self, repository: str, name: str) -> str | None:
        return self.repos[repository].tags.get(name)

    def delete_tag(self, repository: str, name: str) -> None:
        self.repos[repository].tags.pop(name, None)

    def commit_exists(self, repository: str, commit: str) -> bool:
        return repository in self.repos and commit in self.repos[repository].commits

    def _touched(self, repository: str, path: str) -> list[str]:
        """The commits of the branch in which a path came to be, changed, or went."""
        repo = self.repos[repository]
        out, before = [], None
        for ident in repo.order:
            now = repo.commits[ident].get(path)
            if now != before:
                out.append(ident)
            before = now
        return out

    def first_commit(self, repository: str, path: str) -> str | None:
        return next(iter(self._touched(repository, path)), None)

    def last_commit(self, repository: str, path: str) -> str | None:
        return next(iter(reversed(self._touched(repository, path))), None)

    def plan_rewrite(self, repository: str, prefixes: list[str]) -> dict[str, str]:
        repo = self.repos[repository]
        replaced: dict[str, str] = {}
        for old in repo.order:
            tree = repo.commits[old]
            parent = repo.parents[old]
            if not any(path.startswith(tuple(prefixes)) for path in tree) and parent not in replaced:
                continue
            # The same content gives the same commit, as in git.
            new = sha(f"rewritten:{old}:{sorted(prefixes)}")[:40]
            repo.commits[new] = {p: c for p, c in tree.items() if not p.startswith(tuple(prefixes))}
            repo.parents[new] = replaced.get(parent, parent) if parent else None
            replaced[old] = new
        return replaced

    def move_branch(self, repository: str, commit: str) -> None:
        repo = self.repos[repository]
        order: list[str] = []
        at: str | None = commit
        while at is not None:
            order.insert(0, at)
            at = repo.parents[at]
        # The commits the branch leaves stay reachable by their ids, as on GitHub.
        repo.order = order
        repo.files["main"] = dict(repo.commits[commit])

    def delete_logs(self, repository: str, run_name: str) -> int:
        repo = self.repos[repository]
        found = [run for run in repo.runs if run.name == run_name]
        repo.logs_deleted += [run.name for run in found]
        return len(found)

    def commit(self, repository: str, files: dict[str, str | bytes], message: str) -> str:
        return self._commit(repository, dict(files))

    def write_file(self, repository: str, path: str, content: str, message: str) -> str:
        return self._commit(repository, {path: content})

    def read(self, repository: str, path: str, ref: str | None = None) -> bytes | None:
        repo = self.repos.get(repository)
        if repo is None:
            return None
        if ref is None:
            return repo.files["main"].get(path)
        if ref in repo.files:
            return repo.files[ref].get(path)
        return repo.commits.get(ref, {}).get(path)

    def size(self, repository: str, path: str, ref: str | None = None) -> int | None:
        found = self.read(repository, path, ref)
        return None if found is None else len(found)

    def changed(self, since: datetime) -> list[int]:
        return sorted(self.issues)

    def changed_at(self, since: datetime) -> dict[int, str]:
        # An issue's stamp changes when anything about it does.
        return {number: sha(repr(self.issues[number])) for number in sorted(self.issues)}

    def head(self, repository: str) -> str:
        return self.repos[repository].order[-1]

    def names(self, repository: str, directory: str) -> list[str]:
        repo = self.repos.get(repository)
        prefix = directory.rstrip("/") + "/"
        return sorted(p.removeprefix(prefix) for p in (repo.files["main"] if repo else {}) if p.startswith(prefix))

    def files(self, repository: str, directory: str, ref: str | None = None) -> dict[str, int]:
        repo = self.repos.get(repository)
        if repo is None:
            return {}
        tree = repo.files.get("main", {}) if ref is None else repo.commits.get(ref, {})
        prefix = directory.strip("/") + "/"
        return {path.removeprefix(prefix): len(content) for path, content in tree.items() if path.startswith(prefix)}

    def default_branch(self, repository: str) -> str:
        return "main"

    def tag(self, repository: str, name: str, commit: str) -> None:
        self.repos[repository].tags[name] = commit

    def dispatch(self, repository: str, workflow: str, ref: str, inputs: dict[str, str]) -> None:
        self.dispatches.append((repository, workflow, ref, inputs))
        if len(self.dispatches) <= self.unknown_for:
            raise NotKnownYet(workflow)
        repo = self.repos[repository]
        # A workflow that handles machines names its runs by what they do and for which run;
        # one that runs a product's tests again, for the run and the commit it checks.
        if "commit" in inputs:
            name = f"replay {inputs['run_id']} {inputs['commit']}"
        else:
            name = f"{inputs['use']} {inputs['run_id']}".strip() if "use" in inputs else inputs["run_id"]
        run = WorkflowRun(id=self._id(), name=name, status="queued", conclusion=None, created_at=self._stamp())
        repo.runs.insert(0, run)
        self.of_workflow[run.id] = workflow

    def runs(self, repository: str, workflow: str | None = None) -> list[WorkflowRun]:
        # As GitHub's adapter: the newest of every workflow, or more of one workflow alone.
        listed = [run for run in self.repos[repository].runs if workflow is None or self.of_workflow.get(run.id) == workflow]
        return listed[:RUNS if workflow is None else RUNS_OF_ONE]

    def left_by(self, repository: str, run: int, artifact: str, name: str) -> bytes | None:
        return self.left.get((repository, run, artifact, name))

    def ends(self, repository: str, run: int, conclusion: str = "success", report: dict[str, Any] | None = None,
             replayed: dict[str, Any] | None = None) -> None:
        """A workflow run completes, and leaves a machine report when one is
        given, or the report of a product's tests run again."""
        repo = self.repos[repository]
        repo.runs = [replace(r, status="completed", conclusion=conclusion) if r.id == run else r for r in repo.runs]
        if replayed is not None:
            self.left[(repository, run, "replay-report", "report.json")] = json.dumps(replayed).encode()
        if report is not None:
            self.left[(repository, run, "machine-report", "report.json")] = json.dumps(
                {"kind": "MachineReport", "contract_version": "0.1", **report}).encode()

    def commit_time(self, repository: str, commit: str) -> str | None:
        return self.repos[repository].made.get(commit)

    def run_timing(self, repository: str, run: int) -> tuple[float, int | None]:
        return 66.0, 66000

    def cancel(self, repository: str, run: int) -> None:
        self.cancelled.append((repository, run))
        repo = self.repos[repository]
        repo.runs = [replace(r, status="completed", conclusion="cancelled") if r.id == run else r for r in repo.runs]

    # ----- as in the first slice ---------------------------------------------------

    def changed_since(self, since: datetime) -> list[Arrival]:
        return []

    def pushed_since(self, since: datetime) -> list[Arrival]:
        return []

    def revisions(self, comment_node_id: str) -> list[Revision]:
        return list(self.history.get(comment_node_id, []))


# ----- structures a script or a runner would write ---------------------------------


def brief(number: int, **changes: object) -> dict:
    made = {
        "kind": "Brief",
        "contract_version": CONTRACT_VERSION,
        "id": f"brief-{number}",
        "request": {"repository": LEDGER, "number": number},
        "task": "List the pathways crotamine is reported to act on.",
        "runner_class": "Researcher",
        "latitude": "narrow",
        "written_by": {"actor_class": "person", "account": "a-researcher"},
    }
    made.update(changes)
    return made


def place(ledger: MemoryLedger, name: str = "brief.md", content: str | bytes = "Find what is known of crotamine.\n",
          *, repository: str = f"{ORG}/plans", **more: object) -> dict:
    """A file a person has in a repository of the organization, named as
    a request gives it."""
    if not ledger.repository_exists(repository):
        ledger.create_repository(repository.partition("/")[2])
    path = f"given/{name}"
    commit = ledger._commit(repository, {path: content})
    return {"name": name, "repository": repository, "commit": commit, "path": path, "sha256": sha(content), **more}


def kit(ledger: MemoryLedger, name: str = "literature-search",
        description: str = "How this group searches the literature. Use for any request that asks what is known.",
        body: str = "Search the publisher's own pages first. Say which searches found nothing.",
        *, repository: str = f"{ORG}/kits", classes: str = "", files: dict[str, str | bytes] | None = None,
        front: str | None = None) -> dict:
    """A kit in a repository of the organization, named as a Brief names it."""
    if not ledger.repository_exists(repository):
        ledger.create_repository(repository.partition("/")[2])
    metadata = f"metadata:\n  cat-core.classes: {classes}\n" if classes else ""
    main = (front if front is not None else f"---\nname: {name}\ndescription: {description}\n{metadata}---\n") + f"\n{body}\n"
    made = {f"kits/{name}/SKILL.md": main, **{f"kits/{name}/{path}": content for path, content in (files or {}).items()}}
    commit = ledger._commit(repository, made)
    return {"name": name, "repository": repository, "commit": commit}


def request(**changes: object) -> dict:
    made = {
        "kind": "Request",
        "contract_version": CONTRACT_VERSION,
        "title": "Carry out the crotamine brief",
        "ask": "Carry out the brief given with this request.",
        "asker": {"actor_class": "person", "account": "a-researcher"},
    }
    made.update(changes)
    return made


def ask(operation: str, **carried: object) -> str:
    """A typed input: words for people, then the marker."""
    data = {"kind": "Ask", "contract_version": CONTRACT_VERSION, "operation": operation, **carried}
    return f"A typed {operation}.\n\n" + markers.encode(markers.ASK, data)


def result_files(ledger: MemoryLedger, repository: str, run_id: str, **changes: object) -> dict[str, str]:
    """A Result a Researcher would push for the run, with its manifest and
    the one page it read."""
    page = "Crotamine selectively inhibits Kv1.3 channels in these cells.\n"
    source = f"runs/{run_id}/sources/page.txt"
    reference = "https://example.org/articles/crotamine-kv"
    brief_path = f"brief/{run_id}/brief.yaml"
    made = {
        "kind": "Result",
        "contract_version": CONTRACT_VERSION,
        "run_id": run_id,
        "brief": {"path": brief_path, "sha256": sha(ledger.read(repository, brief_path) or b"")},
        "runner_class": "Researcher",
        "engine": "none",
        "summary": "One pathway is reported, with direct evidence.",
        "statements": [{
            "id": "s1",
            "label": "finding",
            "text": "Crotamine is reported to act on voltage-gated potassium channels.",
            "receipts": [{
                "claim": "Crotamine acts on voltage-gated potassium channels.",
                "reference": reference,
                "quote": "selectively inhibits Kv1.3 channels",
                "read_at": "2026-12-08T12:00:00Z",
                "source": {"path": source, "sha256": sha(page)},
                "standing": "open-web",
            }],
        }],
        "read": [{"reference": reference, "path": source, "sha256": sha(page), "read_at": "2026-12-08T12:00:00Z",
                  "standing": "open-web"}],
        "validation_attempts": 1,
    }
    # As the harness does: the kits the envelope names are the kits the Result records.
    envelope = yaml.safe_load(ledger.read(repository, f"brief/{run_id}/envelope.yaml") or b"{}") or {}
    if isinstance(envelope, dict) and envelope.get("kits"):
        made["kits"] = [{key: one[key] for key in ("name", "repository", "path", "commit") if one.get(key)}
                        for one in envelope["kits"]]
    made.update(changes)
    result_text = yaml.safe_dump(made, sort_keys=False)
    result_path = f"runs/{run_id}/result.yaml"
    manifest = {
        "kind": "Manifest",
        "contract_version": CONTRACT_VERSION,
        "run_id": run_id,
        "files": [
            {"path": result_path, "sha256": sha(result_text), "bytes": len(result_text.encode()), "role": "result"},
            {"path": source, "sha256": sha(page), "bytes": len(page.encode()), "role": "source"},
        ],
    }
    return {result_path: result_text, source: page, f"runs/{run_id}/manifest.yaml": yaml.safe_dump(manifest)}


def status_file(run_id: str, at: str = "2026-12-08T12:00:30Z") -> dict[str, str]:
    record = {"kind": "StatusRecord", "contract_version": CONTRACT_VERSION, "run_id": run_id,
              "runtime": "actions-job", "state": "running", "phase": "starting", "started_at": at,
              "updated_at": at, "heartbeat_interval_s": 120, "seq": 0}
    return {f"status/{run_id}.json": json.dumps(record)}


class As:
    """The same ledger, written on as another account: cat's, in tests of
    the API's caller side."""

    def __init__(self, ledger: MemoryLedger, account: str) -> None:
        self._ledger, self._account = ledger, account

    def own_login(self) -> str:
        return self._account

    def reply(self, number: int, text: str) -> Comment:
        return self._ledger.says(number, text, self._account)

    def open_issue(self, title: str, body: str, labels: list[str]) -> int:
        return self._ledger.opens(title, body, author=self._account)

    def __getattr__(self, name: str):
        return getattr(self._ledger, name)
