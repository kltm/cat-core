"""RESOURCES, as the limits the blackboard holds a consumer of it to.

cat is one consumer of the blackboard, beside people, runners and other
agents. A group writes what it grants in `RESOURCES.md` of its `lab-intent`
repository; cat reads it to plan within, and the blackboard reads the same
file, at its newest commit, each time cat starts a run with no person named,
and refuses what goes past it, by name.

It bounds only what cat starts by itself. What a person asks for, directly
or through cat, is bounded by the installation's settings, which hold for
cat's own work as well. With no RESOURCES, or one that is not valid, cat is
granted nothing and a run cat would start by itself is refused.

**The counts are over a window that ends now, never over a stretch.** A
stretch is cat's own concept — the span before it writes a report — and
nothing here knows about it. A count per stretch could never bound a span of
time, because a stretch begins again whenever a person clears a report
(kltm, 2026-12-11); and a limit the blackboard enforces must not depend on a
state only cat holds (kltm, 2026-12-13: "the control of the ledger and runner
resources is the blackboard api, of which cat is another consumer").

What the blackboard counts is what it dispatches: runs, and the time each
may take. It reads them from the ledger at the moment they are needed, and
keeps no count of its own.

Money is not here and is not in RESOURCES. What an installation spends is
watched by a keeper of the host, which writes a state to a file the
blackboard reads and cannot write (`catcore.blackboard.spending`). That
state is read before the grant, because it holds whatever RESOURCES allows.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from catcore.blackboard import documents, lines
from catcore.blackboard import spending as spending_of
from catcore.contracts import Failed, model

from .view import View

if TYPE_CHECKING:
    from .blackboard import Blackboard

def time_of(limits: model.Limits, definition: model.RunnerClassDefinition, longest_s: int) -> int:
    """How long a run may take, in seconds: the time its Brief names, else
    its class's own, else the installation's longest.

    A class that works at an outside service keeps its own time where a
    Brief names a shorter one. Nothing of this system's stops a job at the
    service when a run's time is up, so a shorter time bounds no work: it
    only makes the run give up on a job that goes on. A Brief gave such a
    run one hour, the service's queue alone was longer, and two runs gave
    up on a job that then finished (2026-12-25)."""
    own = definition.default_limits.time_s if definition.default_limits else None
    time_s = limits.time_s or own or longest_s
    if definition.service is not None and own:
        time_s = max(time_s, own)
    return int(time_s)


class Resourced:
    """The part of the blackboard that holds cat to what RESOURCES grants."""

    def resources(self: Blackboard) -> documents.Granted:
        """RESOURCES as it stands now."""
        return documents.resources(self.ledger, self.ledger_name.partition("/")[0])

    def window_since(self: Blackboard, window_s: int) -> datetime:
        """When the window the grant's counts are reckoned over began."""
        return self.now() - timedelta(seconds=window_s)

    def _cats_own(self: Blackboard, since: datetime, but: int) -> lines.Drawn:
        """What cat started by itself since a time, read from the ledger.

        The records are gathered from further back than the window: a run
        that is still out was started when it was started, and a window
        shorter than the longest run would lose such a run from the count of
        what is out at once. What counts as *started* is still only what the
        window holds, which is what `since` is given for."""
        longest = timedelta(seconds=self.settings.limits.run_time_s)
        gather = min(since, self.now() - longest)
        return lines.drawn(self.ledger.changed(gather), self._view_or_none, since, but)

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
        time_s = min(time_of(limits, definition, self.settings.limits.run_time_s), self.settings.limits.run_time_s)
        if grant.run_time_s is not None and time_s > grant.run_time_s:
            return no("resources.run-time")
        since = self.window_since(grant.window_s)
        drawn = self._cats_own(since, view.number)
        if drawn.started >= grant.runs_per_window:
            return no("resources.runs-per-window")
        if drawn.out >= grant.runs_at_once:
            return no("resources.runs-at-once")
        # People's lines come first: a line cat started itself has the share the grant gives such lines.
        share = grant.own_lines_share
        if (share is not None and drawn.on_its_own_lines >= int(share * grant.runs_per_window)
                and self._cats_own_line(view.number)):
            return no("resources.own-lines-share")
        return None, granted.version


def _value(given: object) -> object:
    return getattr(given, "value", given)
