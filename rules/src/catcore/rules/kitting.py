"""The kits of a run: found, checked, and placed in the request's repository.

A run's kits are those its Brief names, those its class always brings
unless the Brief leaves one off, and, where the installation has a hazard
directive, the directive's wording for a runner, which every run carries
and no Brief can leave off. Each is read where it is kept, at the commit
named or the newest one, and copied into `brief/<run-id>/kits/<name>/`;
the envelope says what was placed, and the launch pin vouches for each
file. A kit is the group's own reviewed writing: it is not passed through
the hazard checkpoint, which reads what arrives from outside it.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from catcore.blackboard import kits as kept
from catcore.contracts import Failed, model
from catcore.contracts import kits as form

if TYPE_CHECKING:
    from .blackboard import Blackboard

#: The kit every run carries where the installation has a hazard directive.
ALWAYS = "hazard-directive"


def directive_kit(directive: model.HazardDirective) -> kept.Found:
    """The directive's wording for a runner, as a kit the blackboard writes."""
    text = (f"---\nname: {ALWAYS}\n"
            "description: What this group treats as hazardous, and what a runner does about it. "
            "It applies to every run.\n---\n\n" + (directive.for_runner or "").strip() + "\n")
    made, _ = form.parse(text, ALWAYS)
    assert made is not None
    return kept.Found(kit=made, repository=None, commit=None, path=None, files={form.MAIN: text.encode()})


#: cat's notebook, the one repository cat itself writes, where it keeps its drafts.
NOTEBOOK = "cat-notebook"


class Kitting:
    def _notebook(self: Blackboard) -> str | None:
        """cat's notebook, where cat keeps its drafts: a repository of the
        installation's organization, named after cat's own. None for an
        installation whose cat has none."""
        if self.settings.cat is None:
            return None
        return f"{self.settings.organization}/{NOTEBOOK}"

    def _kits(self: Blackboard, brief: model.Brief) -> tuple[list[Failed], list[kept.Found]]:
        """The kits a run of this Brief carries, each read where it is
        kept; and why the Brief cannot be run with them, when it cannot.

        A kit of cat's notebook is a draft of cat's own: it may be named
        only by a Brief cat wrote, and the run carries it as a draft."""
        failed: list[Failed] = []
        found: list[kept.Found] = []
        listed = list(self.settings.kit_repositories or [])
        draft = self._notebook()
        if draft is not None and brief.written_by.actor_class == "cat":
            listed = [*listed, draft]
        left_off = [one.name for one in brief.kits_left_off or []]
        wanted: list[tuple[str, model.KitRef]] = [(f"kits[{i}]", one) for i, one in enumerate(brief.kits or [])]
        named = {one.name for _, one in wanted}
        definition = self.classes.get(brief.runner_class)
        for one in (definition.default_kits or []) if definition is not None else []:
            if one.name not in named and one.name not in left_off:
                wanted.append((f"class {definition.name}", one))  # type: ignore[union-attr]
        if self.directive is not None:
            if ALWAYS in left_off:
                failed.append(Failed("brief.kit-always-applied", f"kits_left_off[{left_off.index(ALWAYS)}]"))
            found.append(directive_kit(self.directive))
        for where, one in wanted:
            if one.name == ALWAYS:
                failed.append(Failed("brief.kit-name-reserved", where))
                continue
            if one.repository is not None and one.repository == self._notebook() and (
                    brief.written_by.actor_class != "cat"):
                # A draft of cat's own, named by a Brief that is not cat's.
                failed.append(Failed("brief.kit-is-cats-draft", where))
                continue
            if one.repository is not None and one.repository not in listed:
                failed.append(Failed("brief.kit-repository-not-listed", where))
                continue
            made, wrong = None, [Failed("kit.not-found")]
            for repository in [one.repository] if one.repository is not None else listed:
                made, wrong = kept.read(self.ledger, repository, one.name, commit=one.commit, path=one.path)
                if made is not None or wrong[0].check != "kit.not-found":
                    break
            if made is None:
                check = wrong[0].check if wrong[0].check in ("kit.not-found", "kit.too-large") else "kit.not-valid"
                failed.append(Failed("brief." + check.replace(".", "-"), where))
                continue
            found.append(made)
        return sorted(set(failed)), found

    def _kits_differ(self: Blackboard, view: object, repository: str, run_id: str, result: model.Result) -> bool:
        """Whether a Result names other kits than its run was launched
        with, by the envelope the launch pinned."""
        pin = getattr(view, "launch_pin", None)
        raw = self.ledger.read(repository, f"brief/{run_id}/envelope.yaml", pin.commit) if pin is not None else None
        if raw is None:
            return False
        import yaml

        envelope = yaml.safe_load(raw)
        launched = {(one.get("name"), one.get("commit"))
                    for one in (envelope.get("kits") if isinstance(envelope, dict) else None) or []}
        return launched != {(one.name, one.commit) for one in result.kits or []}

    def _render(self: Blackboard, run_id: str, found: list[kept.Found]) -> tuple[dict[str, bytes], list[model.RenderedKit]]:
        """Where each kit's files go in the request's repository, and what
        the envelope says was placed."""
        files: dict[str, bytes] = {}
        rendered: list[model.RenderedKit] = []
        for one in found:
            placed = {f"brief/{run_id}/kits/{one.kit.name}/{name}": content for name, content in one.files.items()}
            files.update(placed)
            rendered.append(model.RenderedKit(
                name=one.kit.name, repository=one.repository, commit=one.commit, path=one.path,
                files=[model.FileRef(path=path, sha256=_sha(content)) for path, content in sorted(placed.items())]))
        return files, rendered


def _sha(content: bytes) -> str:
    import hashlib

    return hashlib.sha256(content).hexdigest()
