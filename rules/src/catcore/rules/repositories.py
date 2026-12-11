"""A repository asked for after a launch.

A run may need somewhere to put something it built, or its working notes,
that is not its own repository: a product the group will read and keep, or
notes a person may follow. No agent holds the right to create a repository,
and a credential cannot be handed back through the ledger, so the asking and
the making are apart: cat, or a runner by a file in its own repository, asks
on the record the repository is to belong to, and the blackboard makes it and
copies in the files the caller names by pointer (the plan's D8b).

Every such repository has a record on the ledger from the moment it exists:
the blackboard's reply says its name, what it is for, and what was copied
into it. How many may be asked for on one record is in RESOURCES; with
nothing said there, none may be.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from catcore.contracts import Failed, model, validate

from .view import View, by_a_person

if TYPE_CHECKING:
    from .blackboard import Blackboard

#: Where a runner asks, in its own repository: one file for each repository it asks for.
ASKED = "blackboard/asked"
#: What goes in a new repository, beside what was copied in.
README = """# {name}

{purpose}

Made by the blackboard of this installation for [{ledger}#{number}]({address}), on the ask of {who}.
It holds {what}. The record on the ledger says what was copied in and when.
"""
_WHAT = {"product": "something a run built", "notes": "the working notes of a piece of work"}


def name_of(ledger: str, number: int, kind: str, at: int) -> str:
    """What a repository asked for is called: the record it belongs to, what
    it is for, and which one it is. One scheme, so nothing is guessed."""
    return f"{ledger.partition('/')[0]}/r-{number:04d}-{kind}-{at:02d}"


class Repositories:
    """The part of the blackboard that makes a repository for a record."""

    def _repositories_of(self: Blackboard, view: View) -> list[model.Made]:
        """Every repository the blackboard has made for a record."""
        return [reply.made for _, reply in view.replies if reply.enacted and reply.made is not None]

    def _repository_asked(self: Blackboard, view: View, answers: str, who: model.Actor, ask: model.Ask,
                          aside: set[str]) -> None:
        """Make a repository for this record, as the caller asked."""
        operation = "request_repository"
        asked = ask.repository
        if asked is None:
            self._refuse(view, answers, who, operation, "repository.not-said")
            return
        if by_a_person(who) or who.actor_class not in ("cat", "runner"):
            # A person makes one themselves; this is for an agent that cannot.
            self._refuse(view, answers, who, operation, "repository.not-yours-to-ask")
            return
        if view.state is None or view.launches == 0:
            self._refuse(view, answers, who, operation, "repository.before-a-launch")
            return
        grant = self.resources().record
        allowed = grant.repositories if grant is not None and grant.repositories is not None else 0
        made = self._repositories_of(view)
        if len(made) >= allowed:
            self._refuse(view, answers, who, operation,
                         "repository.none-granted" if not allowed else "repository.as-many-as-granted")
            return
        kind = str(_value(asked.kind))
        files = list(asked.files or [])
        code = set(self.settings.code_repositories or [])
        where = self.repository(view.number)
        outside = [at for at, one in enumerate(files) if one.repository not in {where, *code}]
        if outside:
            self._refuse(view, answers, who, operation, [Failed("repository.file-elsewhere", f"files[{at}]")
                                                         for at in outside])
            return
        failed, contents = self._read_given(files)
        if failed:
            self._refuse(view, answers, who, operation, sorted(set(failed)))
            return
        if self._hazardous(view, answers, who, operation, contents, aside):
            return

        name = name_of(self.ledger_name, view.number, kind, len(made) + 1)
        if not self.ledger.repository_exists(name):
            self.ledger.create_repository(name.partition("/")[2])
        write: dict[str, str | bytes] = {
            "README.md": README.format(name=name.partition("/")[2], purpose=asked.purpose.strip(),
                                       ledger=self.ledger_name, number=view.number,
                                       address=f"https://github.com/{self.ledger_name}/issues/{view.number}",
                                       who="cat" if who.actor_class == "cat" else f"run {view.run_id}",
                                       what=_WHAT.get(kind, "what a run made")),
        }
        for one in files:
            write[one.name] = contents[one.name]
        commit = self.ledger.commit(name, write, f"What {self.ledger_name}#{view.number} asked for")
        self._say(view, "repository-made", answers=answers, who=who, operation=operation,
                  made=model.Made(repository=name, kind=kind, commit=commit, files=sorted(write)))

    def _runner_asked(self: Blackboard, view: View, repository: str, paths: list[str]) -> None:
        """A runner asks by a file in its own repository, under
        `blackboard/asked/`. Each is answered once."""
        for path in sorted(paths):
            if not path.startswith(f"{ASKED}/") or path.count("/") != 2:
                continue
            answers = f"asked:{path}"
            if answers in view.answered:
                continue
            raw = self.ledger.read(repository, path)
            data: Any = None
            if raw is not None:
                import yaml

                try:
                    data = yaml.safe_load(raw)
                except yaml.YAMLError:
                    data = None
            who = self._who("github-actions[bot]")
            if not isinstance(data, dict):
                self._refuse(view, answers, who, "request_repository", "repository.not-said")
                continue
            data = {"kind": "Ask", "contract_version": data.get("contract_version", "0.1"),
                    "operation": "request_repository", "repository": data.get("repository", data)}
            failed = list(validate(data, kind="Ask").failed)
            if failed:
                self._refuse(view, answers, who, "request_repository", failed)
                continue
            self._repository_asked(self._view(view.number), answers, who, model.Ask.model_validate(data),
                                   self._set_aside(view, answers))


def _value(given: object) -> object:
    return getattr(given, "value", given)
