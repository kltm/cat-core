"""A ledger held in memory, and the hands that write on it in tests."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta

import yaml
from catcore.contracts import CONTRACT_VERSION, markers
from catcore.rules.arrivals import Arrival
from catcore.rules.ledger import Comment, Issue, NotKnownYet, Revision, WorkflowRun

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
    tags: dict[str, str] = field(default_factory=dict)
    runs: list[WorkflowRun] = field(default_factory=list)


@dataclass
class MemoryLedger:
    clock: datetime = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
    issues: dict[int, Issue] = field(default_factory=dict)
    repos: dict[str, Repo] = field(default_factory=dict)
    dispatches: list[tuple[str, str, str, dict[str, str]]] = field(default_factory=list)
    cancelled: list[tuple[str, int]] = field(default_factory=list)
    #: How many dispatches fail before GitHub "knows" the workflow.
    unknown_for: int = 0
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

    def labels_by_hand(self, number: int, labels: tuple[str, ...]) -> None:
        self.issues[number] = replace(self.issues[number], labels=labels)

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
        return self.issues[number]

    def reply(self, number: int, text: str) -> Comment:
        return self._comment(number, OWN, text)

    def rewrite(self, comment_id: int, text: str) -> None:
        for number, issue in self.issues.items():
            comments = tuple(replace(c, body=text) if c.id == comment_id else c for c in issue.comments)
            self.issues[number] = replace(issue, comments=comments)

    def set_status(self, number: int, status: str | None) -> None:
        issue = self.issues[number]
        kept = tuple(label for label in issue.labels if not label.startswith("status:"))
        self.issues[number] = replace(issue, labels=(*kept, status) if status else kept)

    def set_label(self, number: int, name: str, on: bool) -> None:
        issue = self.issues[number]
        kept = tuple(label for label in issue.labels if label != name)
        self.issues[number] = replace(issue, labels=(*kept, name) if on else kept)

    def reopen(self, number: int) -> None:
        self.issues[number] = replace(self.issues[number], open=True)

    def in_progress(self) -> list[int]:
        wanted = {"status:launching", "status:running"}
        return [n for n, issue in self.issues.items() if issue.open and wanted & set(issue.labels)]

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
        if branch == "main":
            repo.order.append(ident)
        return ident

    def commit(self, repository: str, files: dict[str, str], message: str) -> str:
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

    def head(self, repository: str) -> str:
        return self.repos[repository].order[-1]

    def names(self, repository: str, directory: str) -> list[str]:
        repo = self.repos.get(repository)
        prefix = directory.rstrip("/") + "/"
        return sorted(p.removeprefix(prefix) for p in (repo.files["main"] if repo else {}) if p.startswith(prefix))

    def default_branch(self, repository: str) -> str:
        return "main"

    def tag(self, repository: str, name: str, commit: str) -> None:
        self.repos[repository].tags[name] = commit

    def dispatch(self, repository: str, workflow: str, ref: str, inputs: dict[str, str]) -> None:
        self.dispatches.append((repository, workflow, ref, inputs))
        if len(self.dispatches) <= self.unknown_for:
            raise NotKnownYet(workflow)
        repo = self.repos[repository]
        repo.runs.insert(0, WorkflowRun(id=self._id(), name=inputs["run_id"], status="queued", conclusion=None,
                                        created_at=self._stamp()))

    def runs(self, repository: str) -> list[WorkflowRun]:
        return list(self.repos[repository].runs)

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
        return []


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
