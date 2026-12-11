"""Whether what cat starts by itself may spend, read from a file of the host.

Money is kept out of this system. What an installation spends is watched by a
service of its own, outside cat and outside the blackboard, which holds the
provider's credentials and can stop the spending at the provider. All it tells
this system is a state: spending is `ok`, or it is `stopped`.

It says so by writing a `Spending` record to a file both cat and the
blackboard can read and neither can write, which on a host is a directory of
its own outside both services' `ReadWritePaths`. Two readers, as with
RESOURCES: cat sees it so that it does not plan work it cannot start, and the
blackboard refuses a run cat would start by itself when spending is stopped.
A run a person asks for is not touched: a stop of this kind holds back only
what cat starts on its own.

The state carries `good_until`, and a file that is missing, unreadable,
malformed, or past that time stops cat. So a keeper that dies, a host that
loses its network, or a credential that lapses all stop the spending they
were watching, rather than leaving it unwatched. An installation that names
no file is not watched at all, and behaves as it did before this existed.

Nothing here reads an amount, and no amount is in the record. A sentence the
keeper writes may say why, for a person to read.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from catcore.contracts import model, parse

#: The file, where a host's unit names none.
DEFAULT_PATH = "/var/lib/cat-spending/spending.yaml"
#: The most of the file that is read. It holds one small record.
LIMIT = 8_000


@dataclass(frozen=True)
class Allowed:
    """Whether cat may start work of its own, and why not when it may not."""

    ok: bool
    #: The check that fails, for the blackboard's refusal. Empty when `ok`.
    check: str = ""
    #: What the keeper said, as it wrote it. For a person to read.
    said: str = ""
    #: What wrote the file, as it named itself.
    keeper: str = ""
    #: The state as read, when the file could be read at all.
    record: model.Spending | None = None

    @property
    def watched(self) -> bool:
        """Whether an installation watches its spending at all."""
        return self.check != "not-watched"


#: What an installation that names no file is given: no stop of this kind.
NOT_WATCHED = Allowed(ok=True, check="not-watched")


def read(path: str | Path | None, now: datetime) -> Allowed:
    """The state of spending as it stands. `None` for an installation that
    names no file, which is not watched."""
    if path is None:
        return NOT_WATCHED
    try:
        text = Path(path).read_text()[:LIMIT]
    except OSError:
        # Missing or unreadable: a keeper that cannot say is a keeper that
        # has not said it is well.
        return Allowed(ok=False, check="spending.not-said")
    try:
        record = parse(text, "Spending")
    except ValueError:
        return Allowed(ok=False, check="spending.not-valid")
    assert isinstance(record, model.Spending)
    said = (record.reason or "").strip()[:600]
    keeper = (record.keeper or "").strip()[:120]
    good_until = record.good_until
    if good_until.tzinfo is None:
        good_until = good_until.replace(tzinfo=now.tzinfo)
    if good_until <= now:
        return Allowed(ok=False, check="spending.stale", said=said, keeper=keeper, record=record)
    if str(getattr(record.state, "value", record.state)) != "ok":
        return Allowed(ok=False, check="spending.stopped", said=said, keeper=keeper, record=record)
    return Allowed(ok=True, said=said, keeper=keeper, record=record)
