"""The host's keeper of the spending: a file the blackboard reads and cannot
write, which holds back what cat starts by itself and nothing else."""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from catcore.blackboard import spending
from catcore.contracts import CONTRACT_VERSION, dump, model

from .board import MemoryLedger, ask
from .drive import SETTINGS, grant, make, say, view
from .test_resources import autonomous, briefed, own, refused

CAT = SETTINGS.cat.account
GO = ask("approve_launch")


def written(at: Path, state: str = "ok", good_for_s: int = 3600, *, now=None, **changes: object) -> Path:
    """The keeper's state, as a file."""
    moment = now or MemoryLedger().now()
    record = {"kind": "Spending", "contract_version": CONTRACT_VERSION, "state": state,
              "good_until": (moment + timedelta(seconds=good_for_s)).isoformat(), "keeper": "a-test", **changes}
    at.write_text(dump(model.Spending.model_validate(record)))
    return at


def test_a_state_is_read_and_what_cannot_be_read_stops_cat(tmp_path: Path) -> None:
    ledger = MemoryLedger()
    now = ledger.now()
    # An installation that names no file is not watched, and nothing of this kind holds cat back.
    unwatched = spending.read(None, now)
    assert (unwatched.ok, unwatched.watched, unwatched.check) == (True, False, "not-watched")
    # A state that says ok, and holds.
    allowed = spending.read(written(tmp_path / "ok.yaml", now=now), now)
    assert (allowed.ok, allowed.watched, allowed.check) == (True, True, "")
    # Stopped, with what the keeper said.
    stopped = spending.read(written(tmp_path / "no.yaml", "stopped", now=now,
                                    reason="The month's budget is spent."), now)
    assert (stopped.ok, stopped.check, stopped.said) == (False, "spending.stopped", "The month's budget is spent.")
    # Past its own good_until: the state is not trusted, whatever it says.
    stale = spending.read(written(tmp_path / "stale.yaml", good_for_s=-1, now=now), now)
    assert (stale.ok, stale.check) == (False, "spending.stale")
    # Missing, and unreadable as a record: both stop cat.
    assert spending.read(tmp_path / "nothing-here.yaml", now).check == "spending.not-said"
    (bad := tmp_path / "bad.yaml").write_text("state: perhaps\n")
    assert spending.read(bad, now).check == "spending.not-valid"


@pytest.mark.parametrize("state,good_for_s,check", [
    ("stopped", 3600, "spending.stopped"),
    ("ok", -1, "spending.stale"),
])
def test_cat_starts_nothing_by_itself_while_spending_is_stopped(tmp_path: Path, state: str, good_for_s: int,
                                                                check: str) -> None:
    at = tmp_path / "spending.yaml"
    ledger, board = make(spending_path=at)
    written(at, state, good_for_s, now=ledger.now())
    grant(ledger)
    board.tick()
    mode = board.mode_number()
    say(ledger, board, mode, "/autonomous")
    assert board.mode() == "autonomous"
    assert board.spending().check == check
    # cat's own request, with its own go-ahead: refused, by name.
    number = own(ledger, board)
    say(ledger, board, number, GO, author=CAT)
    assert refused(ledger, number) == ["resources.spending-stopped"]
    assert view(ledger, number).state == "briefed"


def test_a_persons_request_goes_on_while_spending_is_stopped(tmp_path: Path) -> None:
    at = tmp_path / "spending.yaml"
    ledger, board = make(spending_path=at)
    written(at, "stopped", now=ledger.now())
    grant(ledger)
    board.tick()
    say(ledger, board, board.mode_number(), "/autonomous")
    number = briefed(ledger, board)
    say(ledger, board, number, GO)
    # A stop of the spending holds back only what cat starts by itself.
    assert view(ledger, number).state in ("launching", "running")


def test_a_file_that_goes_missing_stops_cat_and_coming_back_lets_it_go_on(tmp_path: Path) -> None:
    at = tmp_path / "spending.yaml"
    ledger, board, mode = autonomous()
    board.spending_path = at
    written(at, now=ledger.now())
    first = own(ledger, board)
    say(ledger, board, first, GO, author=CAT)
    assert view(ledger, first).state in ("launching", "running")
    # The keeper dies and its file is taken away: cat stops, without anything else changing.
    at.unlink()
    second = own(ledger, board)
    say(ledger, board, second, GO, author=CAT)
    assert refused(ledger, second) == ["resources.spending-stopped"]
    # It says ok again: cat goes on, within what RESOURCES grants.
    written(at, now=ledger.now())
    third = own(ledger, board)
    say(ledger, board, third, GO, author=CAT)
    assert view(ledger, third).state in ("launching", "running")
    assert mode == board.mode_number()


def test_the_spending_is_read_before_the_grant_so_a_stop_is_what_a_person_is_told(tmp_path: Path) -> None:
    at = tmp_path / "spending.yaml"
    ledger, board, _ = autonomous(run_time_s=60)
    board.spending_path = at
    # A run that RESOURCES would refuse anyway, with the spending stopped:
    # the stop is what is said, because it is what a person must act on and
    # the grant's own refusals are not cat's to work around meanwhile.
    written(at, "stopped", now=ledger.now())
    number = own(ledger, board, limits={"time_s": 1800})
    say(ledger, board, number, GO, author=CAT)
    assert refused(ledger, number) == ["resources.spending-stopped"]
    # With spending allowed again, the grant's own refusal is what is said.
    written(at, now=ledger.now())
    again = own(ledger, board, limits={"time_s": 1800})
    say(ledger, board, again, GO, author=CAT)
    assert refused(ledger, again) == ["resources.run-time"]
