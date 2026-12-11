"""On start: what arrived while the service was stopped.

The service keeps no cursor of its own: the point to read from is a set
time back (`look_back_s` in the settings). Reading further back than needed
costs time but changes nothing, since each input is handled once.

Two things are done with that point, and only the first is on the way in:

- **The sweep**, which handles what has no answer yet. It reads the issues
  changed since the point, and the runs in progress.
- **A list of each thing that arrived**, for the journal. On C-BRAIN's
  ledger that list cost 190 seconds of the five-minute start (893 changes
  and 666 pushes, read one issue's events at a time), for lines that say
  nothing the sweep's own lines do not. So it is made only when it is
  asked for, after the service is already serving.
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
