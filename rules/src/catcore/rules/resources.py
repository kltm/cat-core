"""RESOURCES, as the limits the blackboard holds cat to.

A group grants cat what it may do by itself in `RESOURCES.md` of its
`lab-intent` repository. cat reads it to plan; the blackboard reads the same
file, at its newest commit, each time cat starts a run with no person named,
and refuses what goes past it, by name.

It bounds only what cat starts by itself. What a person asks for, directly
or through cat, is bounded by the installation's settings, which hold for
cat's own work as well. With no RESOURCES, or one that is not valid, cat is
granted nothing: autonomous mode is not turned on, and a run cat would
start by itself is refused.

What the blackboard counts is what it dispatches: runs, and the time each
may take. It reads them from the ledger at the moment they are needed, and
keeps no count of its own.

Money is not here and is not in RESOURCES. What an installation spends is
watched by a keeper of the host, which writes a state to a file the
blackboard reads and cannot write (`catcore.blackboard.spending`). That
state is read before the grant, because it holds whatever RESOURCES allows.
"""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from catcore.blackboard import documents, lines
from catcore.blackboard import spending as spending_of
from catcore.contracts import Failed, model

from .view import View, stretch_began

if TYPE_CHECKING:
    from .blackboard import Blackboard

class Resourced:
    """The part of the blackboard that holds cat to what RESOURCES grants."""

    def resources(self: Blackboard) -> documents.Granted:
        """RESOURCES as it stands now."""
        return documents.resources(self.ledger, self.ledger_name.partition("/")[0])

    def stretch_since(self: Blackboard) -> datetime | None:
        """When the stretch that is under way began. None outside autonomous mode."""
        number = self.mode_number()
        return stretch_began(self._view(number)) if number is not None else None

    def _cats_own(self: Blackboard, since: datetime, but: int) -> lines.Drawn:
        """What cat started by itself since a time, read from the ledger."""
        return lines.drawn(self.ledger.changed(since), self._view_or_none, since, but)

    def spending(self: Blackboard) -> spending_of.Allowed:
        """Whether what cat starts by itself may spend, as the host's keeper
        says. An installation that names no file is not watched."""
        return spending_of.read(self.spending_path, self.now())

    def _not_granted(self: Blackboard, view: View, brief: model.Brief) -> tuple[Failed | None, str]:
        """Why RESOURCES does not allow cat to start this run by itself: the
        check that fails, or None. With it, the commit RESOURCES was read at."""
        # The host's keeper of the spending comes first: it holds whatever
        # RESOURCES grants, and a stop of it is not cat's to reason about.
        allowed = self.spending()
        if not allowed.ok:
            return Failed("resources.spending-stopped", allowed.check), ""
        granted = self.resources()
        grant = granted.record
        if grant is None:
            return Failed(granted.check, ", ".join(granted.failed)), granted.version

        def no(check: str) -> tuple[Failed, str]:
            return Failed(check), granted.version

        if brief.runner_class not in grant.classes:
            return no("resources.class-not-granted")
        definition = self.classes[brief.runner_class]
        limits = brief.limits or definition.default_limits or model.Limits()
        time_s = min(limits.time_s or (definition.default_limits.time_s if definition.default_limits else None)
                     or self.settings.limits.run_time_s, self.settings.limits.run_time_s)
        if grant.run_time_s is not None and time_s > grant.run_time_s:
            return no("resources.run-time")
        since = self.stretch_since()
        if since is None:
            return no("launch.not-autonomous")
        if (self.now() - since).total_seconds() > grant.stretch_s:
            return no("resources.stretch-over")
        drawn = self._cats_own(since, view.number)
        if drawn.started >= grant.runs_per_stretch:
            return no("resources.runs-per-stretch")
        if drawn.out >= grant.runs_at_once:
            return no("resources.runs-at-once")
        # People's lines come first: a line cat started itself has the share the grant gives such lines.
        share = grant.own_lines_share
        if (share is not None and drawn.on_its_own_lines >= int(share * grant.runs_per_stretch)
                and self._cats_own_line(view.number)):
            return no("resources.own-lines-share")
        return None, granted.version


def _value(given: object) -> object:
    return getattr(given, "value", given)
