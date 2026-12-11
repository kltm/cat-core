"""What is given with a request: copied into its repository, and vouched for.

A request may carry files: a document to carry out, and what belongs with
it. The one who asks names each exactly: a repository of the organization,
a commit, a path, and a checksum. The blackboard reads each at that commit,
checks it, passes its text through the hazard checkpoint, copies it to
`request/<name>` in the request's repository, and names in its reply the
commit that holds the copies. From then the copy is what a run is given:
the launch pins it, and a runner reads only what its envelope names.

A file whose text cannot be read is kept only when its text is given with
it, as another file that names it: the checkpoint reads text, and nothing
is kept that it did not read.
"""
from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

from catcore.contracts import CONTRACT_VERSION, GIVEN_DIRECTORY, Failed, model, states

from . import hazard
from .ledger import Comment, Issue
from .view import View

if TYPE_CHECKING:
    from .blackboard import Blackboard

#: The most files one request may be given.
MAX_FILES = 20
#: The most they may hold together, where the settings do not say.
DEFAULT_MAX_BYTES = 5_000_000


def _sha(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def text_of(content: bytes) -> str | None:
    """A file's text, when it is text."""
    if b"\x00" in content:
        return None
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return None


class Given:
    def _read_given(self: Blackboard, files: list[model.GivenFile]) -> tuple[list[Failed], dict[str, bytes]]:
        """Each file as it is at the commit named, by its name; and what
        failed. A gift past the set size is refused unread."""
        failed: list[Failed] = []
        contents: dict[str, bytes] = {}
        if len(files) > MAX_FILES:
            return [Failed("files.too-many", "files")], contents
        limit = self.settings.limits.given_max_bytes or DEFAULT_MAX_BYTES
        total = 0
        for index, one in enumerate(files):
            where = f"files[{index}]"
            if one.repository.partition("/")[0] != self.settings.organization:
                failed.append(Failed("files.elsewhere", where))
                continue
            size = (self.ledger.size(one.repository, one.path, one.commit)
                    if self.ledger.repository_exists(one.repository) else None)
            if size is None:
                failed.append(Failed("files.not-found", where))
                continue
            total += size
            if total > limit:
                return [*failed, Failed("files.too-large", where)], {}
            content = self.ledger.read(one.repository, one.path, one.commit)
            if content is None:
                failed.append(Failed("files.not-found", where))
            elif _sha(content) != one.sha256:
                failed.append(Failed("files.differs", where))
            else:
                contents[one.name] = content
        named = {one.text_of for one in files if one.text_of}
        for index, one in enumerate(files):
            content = contents.get(one.name)
            if content is not None and text_of(content) is None and one.name not in named:
                failed.append(Failed("files.unreadable-without-text", f"files[{index}]"))
        return failed, contents

    def _hazardous(self: Blackboard, view: View, answers: str, who: model.Actor, operation: str,
                   contents: dict[str, bytes], aside: set[str]) -> bool:
        """Whether what is in these files is hazardous, read as a text: the
        item is then contained and nothing more is said of what was asked.
        True also when it could not be decided."""
        texts = {name: text for name, content in contents.items() if (text := text_of(content)) is not None}
        found = set(hazard.check(texts)) - aside
        if not found and self.directive is not None and f"directive.{self.directive.name}" not in aside:
            held = self._directive_holds(view, texts)
            if held is None:
                return True
            if held:
                found.add(f"directive.{self.directive.name}")
        if found:
            self._contain(view, model.ItemRef(item_kind="comment", node_id=answers), sorted(found),
                          "hazard-check", self._who(self.own))
            return True
        return False

    def _keep(
        self: Blackboard, view: View, source: Issue | Comment, who: model.Actor, operation: str,
        files: list[model.GivenFile], aside: set[str], answers: str | None = None,
    ) -> model.Kept | None:
        """Copy what was given into the request's repository. None when it
        was refused, contained, or could not be decided: the caller then
        says nothing more."""
        failed, contents = self._read_given(files)
        if failed:
            self._refuse(view, answers or source.node_id, who, operation, sorted(set(failed)))
            return None
        texts = {name: text for name, content in contents.items() if (text := text_of(content)) is not None}
        found = set(hazard.check(texts)) - aside
        if not found and self.directive is not None and f"directive.{self.directive.name}" not in aside:
            held = self._directive_holds(view, texts)
            if held is None:
                return None
            if held:
                found.add(f"directive.{self.directive.name}")
        if found:
            kind = "issue" if isinstance(source, Issue) else "comment"
            item = model.ItemRef(item_kind=kind, node_id=source.node_id)
            self._contain(view, item, sorted(found), "hazard-check", self._who(self.own))
            return None

        repository = self.repository(view.number)
        if not self.ledger.repository_exists(repository):
            self.ledger.create_repository(repository.partition("/")[2])
        given = {one.name: one for one in files}
        write: dict[str, str | bytes] = {}
        kept: list[model.KeptFile] = []
        for earlier in (view.kept.files if view.kept is not None else []):
            if earlier.name in given:
                continue
            # What was kept before stays, as it was kept.
            content = self._kept_content(view.kept, earlier)  # type: ignore[arg-type]
            if content is None:
                self.note("kept-file-lost", request={"repository": self.ledger_name, "number": view.number},
                          path=earlier.path)
                continue
            if self.ledger.read(repository, earlier.path) != content:
                write[earlier.path] = content
            kept.append(earlier)
        for one in files:
            content = contents[one.name]
            path = f"{GIVEN_DIRECTORY}/{one.name}"
            if self.ledger.read(repository, path) != content:
                write[path] = content
            kept.append(model.KeptFile(name=one.name, path=path, sha256=one.sha256, bytes=len(content),
                                       origin=one.origin, origin_version=one.origin_version, text_of=one.text_of))
        commit = (self.ledger.commit(repository, write, f"Keep what was given with request {view.number}")
                  if write else self.ledger.head(repository))
        return model.Kept(kind="Kept", contract_version=CONTRACT_VERSION, repository=repository, commit=commit,
                          files=kept)

    def _give(
        self: Blackboard, view: View, source: Issue | Comment, who: model.Actor, ask: model.Ask, aside: set[str]
    ) -> None:
        """Files given after the request was filed: kept with it, in place
        of any of the same name."""
        cell = states.cell(view.state or "filed", "give")
        if cell.effect == "refuse":
            self._refuse(view, source.node_id, who, "give_files", cell.check or "")
            return
        kept = self._keep(view, source, who, "give_files", list(ask.files or []), aside)
        if kept is not None:
            self._say(view, "files-kept", answers=source.node_id, who=who, operation="give_files", kept=kept)

    def _kept_content(self: Blackboard, kept: model.Kept, one: model.KeptFile) -> bytes | None:
        """A kept file as the blackboard vouched for it: from the
        repository as it stands when that is still it, and otherwise from
        the commit it was kept at. None when neither holds it."""
        for ref in (None, kept.commit):
            content = self.ledger.read(kept.repository, one.path, ref)
            if content is not None and _sha(content) == one.sha256:
                return content
        return None

    def _kept_contents(self: Blackboard, view: View) -> dict[str, bytes] | None:
        """Every kept file by its path, or None when one is lost."""
        out: dict[str, bytes] = {}
        for one in (view.kept.files if view.kept is not None else []):
            content = self._kept_content(view.kept, one)  # type: ignore[arg-type]
            if content is None:
                return None
            out[one.path] = content
        return out
