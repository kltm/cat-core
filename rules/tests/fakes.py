from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from catcore.rules.arrivals import Arrival
from catcore.rules.ledger import NotKnownYet, Revision

OWN = "example-blackboard[bot]"


def arrival(subject: str, at: str, *, event: str = "issues", action: str = "opened",
            sender: str = "a-researcher", repository: str = "example-org/ledger") -> Arrival:
    return Arrival(event=event, action=action, repository=repository, subject=subject,
                   sender=sender, own=sender == OWN, at=at, found_on_start=True)


@dataclass
class FakeLedger:
    changed: list[Arrival] = field(default_factory=list)
    pushed: list[Arrival] = field(default_factory=list)
    #: How many dispatches fail before GitHub "knows" the workflow.
    unknown_for: int = 0
    dispatches: list[tuple[str, str, str, dict[str, str]]] = field(default_factory=list)
    asked_since: list[datetime] = field(default_factory=list)
    fail: bool = False

    def own_login(self) -> str:
        if self.fail:
            raise ConnectionError("no network")
        return OWN

    def changed_since(self, since: datetime) -> list[Arrival]:
        self.asked_since.append(since)
        return list(self.changed)

    def pushed_since(self, since: datetime) -> list[Arrival]:
        return list(self.pushed)

    def create_repository(self, name: str) -> str:
        return f"example-org/{name}"

    def write_file(self, repository: str, path: str, content: str, message: str) -> str:
        return "c" * 40

    def default_branch(self, repository: str) -> str:
        return "main"

    def dispatch(self, repository: str, workflow: str, ref: str, inputs: dict[str, str]) -> None:
        self.dispatches.append((repository, workflow, ref, inputs))
        if len(self.dispatches) <= self.unknown_for:
            raise NotKnownYet(workflow)

    def revisions(self, comment_node_id: str) -> list[Revision]:
        return []
