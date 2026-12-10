"""Updating an installation to the release its settings name.

An update changes two things: what `setup` writes in the organization
(labels, forms, the runbook), and the release the host runs. The second is
done by a person on the host, with the script `host` writes; this module
says what will change, does the first, and names the commands for the
second.

A run that is out when the service is updated is not harmed: the runner
works from the release it was launched with, and its Result is checked by
the release the host runs when it arrives. An update still waits for runs
to end unless it is told not to, so that an operator who does not know this
is not surprised by it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from catcore.contracts import model

from . import check as check_module
from . import setup as setup_module
from .organization import Organization


@dataclass
class Plan:
    #: The release the settings name.
    release: str
    #: The release the host's service says it runs; None when it did not answer.
    host_release: str | None
    #: The requests with a run in progress.
    running: list[int] = field(default_factory=list)
    #: The host holds other settings than the ones given. None when that
    #: cannot be told.
    settings_differ: bool | None = None

    @property
    def host_differs(self) -> bool:
        return self.host_release != self.release or bool(self.settings_differ)


def look(settings: model.Settings, org: Organization, get: Any = check_module.fetch,
         settings_sha256: str = "") -> Plan:
    """What an update would meet: the release and the settings on the
    host, and the runs out."""
    host_release, differ = None, None
    body = check_module.health(settings, get)
    if body is not None:
        host_release = str(body.get("release") or "") or None
        if settings_sha256 and body.get("settings_sha256"):
            differ = body["settings_sha256"] != settings_sha256
    return Plan(release=settings.core.tag, host_release=host_release, running=org.in_progress(settings.ledger),
                settings_differ=differ)


def look_at_cat(settings: model.Settings, get: Any = check_module.fetch, settings_sha256: str = "") -> Plan | None:
    """What an update would meet of cat's own service, which runs beside
    the blackboard's from a release of its own. None when the settings name
    no cat. A cat that does not answer has no release: it is not installed,
    or it is down."""
    if settings.cat is None or settings.host is None:
        return None
    status, body = get(f"https://{settings.host.address}{check_module.CAT_HEALTH_PATH}")
    if status != 200 or not isinstance(body, dict):
        return Plan(release=settings.core.tag, host_release=None)
    differ = None
    if settings_sha256 and body.get("settings_sha256"):
        differ = body["settings_sha256"] != settings_sha256
    return Plan(release=settings.core.tag, host_release=str(body.get("release") or "") or None,
                settings_differ=differ)


def update(settings: model.Settings, org: Organization, *, wait: bool = True, refresh_classes: bool = False,
           get: Any = check_module.fetch, settings_sha256: str = "") -> tuple[Plan, list[str] | None]:
    """Look, and unless runs are out and the update is to wait for them,
    bring the organization to what this release sets up. Returns the plan,
    and what was changed, or None when nothing was done because runs are
    out."""
    plan = look(settings, org, get, settings_sha256)
    if plan.running and wait:
        return plan, None
    return plan, setup_module.setup(settings, org, refresh_classes=refresh_classes)
