"""On start: list what arrived while the service was stopped.

The service keeps no cursor of its own. In later slices the point to read
from is the newest of the blackboard's own replies on the ledger; until it
writes replies, the point is a set time back (`look_back_s` in the
settings). Reading further back than needed is harmless.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from .arrivals import Arrival
from .ledger import Ledger

DEFAULT_LOOK_BACK_S = 7 * 24 * 3600


def missed(ledger: Ledger, *, now: datetime | None = None, look_back_s: int | None) -> list[Arrival]:
    """Everything on the ledger and in the other repositories since the point
    to read from, in the order it happened."""
    now = now or datetime.now(UTC)
    since = now - timedelta(seconds=look_back_s or DEFAULT_LOOK_BACK_S)
    found = ledger.changed_since(since) + ledger.pushed_since(since)
    return sorted(found, key=lambda a: a.at)
