"""A caller of the blackboard keeps its picture of the ledger between
readings, and reads again only what changed.

Until 2026-12-21 cat read every open record and every record changed in
thirty days, with all its comments, at each cycle and at each tick of its
clock: about three minutes of an installation with a hundred and fifty
records, before cat thought about anything. The operator asked why
anything would work that way, and no document gave a reason. A picture that
holds only what the ledger holds, and can be thrown away and read again, is
not a second record of the work.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from catcore.blackboard import client as client_module
from catcore.blackboard.client import Client

from .board import OWN, As
from .drive import make, say
from .test_with_cat import CAT

AT = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
LONG_AGO = AT - timedelta(days=30)


class Counting:
    """A ledger that says which issues were read, and whose stamps of the
    last change can be set as the ledger's own would be: a time."""

    def __init__(self, ledger: object) -> None:
        self._ledger = ledger
        self.read: list[int] = []
        self.stamps: dict[int, str] | None = None

    def __getattr__(self, name: str):
        return getattr(self._ledger, name)

    def issue(self, number: int):
        self.read.append(number)
        return self._ledger.issue(number)

    def changed_at(self, since: datetime) -> dict[int, str]:
        return dict(self.stamps) if self.stamps is not None else self._ledger.changed_at(since)


def world() -> tuple[Counting, Client, object, list[int]]:
    ledger, board = make()
    numbers = []
    for title in ("Which pathways?", "Which channels?", "Which cells?"):
        number = ledger.opens(title, "Please find what is reported.")
        board.input(number)
        numbers.append(number)
    counting = Counting(As(ledger, CAT))
    return counting, Client(counting, blackboard=OWN), board, numbers  # type: ignore[arg-type]


def test_a_record_is_read_again_only_when_it_has_changed() -> None:
    ledger, client, board, numbers = world()
    first = client.records(LONG_AGO, now=AT)
    assert sorted(first) == numbers and sorted(ledger.read) == numbers
    assert client.picture == {"records": 3, "read": 3, "checked": True, "differed": []}

    # Nothing changed: nothing is read, and what is given is what was kept.
    ledger.read.clear()
    again = client.records(LONG_AGO, now=AT + timedelta(minutes=5))
    assert ledger.read == [] and all(again[number] is first[number] for number in numbers)
    assert client.picture == {"records": 3, "read": 0, "checked": False, "differed": []}

    # One record changes, and that one is read.
    say(ledger._ledger._ledger, board, numbers[1], "A word more on this one.")
    after = client.records(LONG_AGO, now=AT + timedelta(minutes=10))
    assert ledger.read == [numbers[1]] and after[numbers[1]] is not first[numbers[1]]
    assert after[numbers[0]] is first[numbers[0]]
    assert len(after[numbers[1]].issue.comments) == len(first[numbers[1]].issue.comments) + 1


def test_a_reading_made_in_the_moment_of_a_change_is_not_kept() -> None:
    """The ledger stamps a change to the second. A reading made in the
    second of one change may miss another that shares it, and the stamp
    would never say so."""
    ledger, client, _, numbers = world()
    settled = (AT - timedelta(minutes=1)).isoformat()
    ledger.stamps = {numbers[0]: settled, numbers[1]: (AT - timedelta(seconds=2)).isoformat(), numbers[2]: settled}
    client.records(LONG_AGO, now=AT)
    ledger.read.clear()
    client.records(LONG_AGO, now=AT + timedelta(seconds=30))
    assert ledger.read == [numbers[1]], "the one read as it changed is read again, and then kept"
    ledger.read.clear()
    client.records(LONG_AGO, now=AT + timedelta(seconds=60))
    assert ledger.read == []


def test_every_record_is_read_once_in_a_while_and_a_drift_is_named() -> None:
    ledger, client, board, numbers = world()
    stamp = (AT - timedelta(hours=1)).isoformat()
    ledger.stamps = dict.fromkeys(numbers, stamp)
    first = client.records(LONG_AGO, now=AT)
    # A record changes and its stamp does not: the fault the check is for.
    say(ledger._ledger._ledger, board, numbers[2], "Written without the stamp moving.")
    ledger.read.clear()
    soon = client.records(LONG_AGO, now=AT + timedelta(minutes=5))
    assert ledger.read == [] and soon[numbers[2]] is first[numbers[2]], "the stamp is believed between checks"
    later = client.records(LONG_AGO, now=AT + timedelta(seconds=client_module.CHECK_EVERY_S + 1))
    assert sorted(ledger.read) == numbers
    assert client.picture == {"records": 3, "read": 3, "checked": True, "differed": [numbers[2]]}
    assert len(later[numbers[2]].issue.comments) == len(first[numbers[2]].issue.comments) + 1
    # And the picture is right again from there.
    ledger.read.clear()
    client.records(LONG_AGO, now=AT + timedelta(seconds=client_module.CHECK_EVERY_S + 60))
    assert ledger.read == []


def test_a_reading_a_person_waits_for_never_starts_the_reading_of_every_record() -> None:
    """Reading every record again takes minutes on a ledger of any size:
    239 seconds for C-BRAIN's hundred and sixty, measured 2026-12-23,
    against 7.6 with the picture kept. A person who asks cat about the work
    is answered from the picture; the clock's next reading pays for the
    check."""
    ledger, client, _, numbers = world()
    ledger.stamps = dict.fromkeys(numbers, (AT - timedelta(hours=1)).isoformat())
    client.records(LONG_AGO, now=AT)
    due = AT + timedelta(seconds=client_module.CHECK_EVERY_S + 1)
    ledger.read.clear()
    client.records(LONG_AGO, now=due, may_check=False)
    assert ledger.read == [] and client.picture["checked"] is False
    # The check was not spent by it: the next reading that may make it does.
    client.records(LONG_AGO, now=due + timedelta(seconds=30))
    assert sorted(ledger.read) == numbers and client.picture["checked"] is True
    # A picture nothing has been kept in is read in full whoever asks, and that reading is the check.
    _, cold, _, more = world()
    cold.records(LONG_AGO, now=AT, may_check=False)
    assert cold.picture["read"] == len(more) and cold.picture["checked"] is True


def test_an_open_record_nothing_has_touched_in_the_span_is_read_each_time() -> None:
    ledger, client, _, numbers = world()
    stamp = (AT - timedelta(hours=1)).isoformat()
    ledger.stamps = {numbers[0]: stamp, numbers[1]: stamp}   # the third has no stamp: open, and unchanged for longer
    client.records(LONG_AGO, now=AT)
    ledger.read.clear()
    client.records(LONG_AGO, now=AT + timedelta(minutes=5))
    assert ledger.read == [numbers[2]]
