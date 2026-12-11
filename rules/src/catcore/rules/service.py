"""The web service: it receives GitHub's webhooks.

Every webhook's signature is checked before its body is read as anything.
What arrives is put in one queue and taken from it by one worker, in order,
so that the service does one thing at a time.

The worker first lists what happened while the service was stopped, and
tries again until it can: it takes nothing from the queue before then,
because until it has reached GitHub it does not know which account is its
own. What was received and not yet taken when the service stops is not
lost: it is on GitHub, and the next start lists it.

Given a blackboard, the worker hands it each arrival, and wakes it on a
timer for what no arrival announces: a run that went silent, a launch to
complete, an input whose webhook was lost. Given none, it records each
arrival and enacts nothing.
"""
from __future__ import annotations

import json
import queue
import threading
import time
from collections import deque
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from fastapi import FastAPI, Request, Response

from . import recover, signature
from .arrivals import Arrival, from_webhook
from .journal import Journal
from .ledger import Ledger

KEPT = 200

#: GitHub sends no webhook larger than 25 MB.
MAX_BODY = 26 * 1024 * 1024

#: Arrivals that may wait for the worker. Past this the service answers 503,
#: which GitHub records as a failed delivery.
MAX_WAITING = 5000

#: Seconds between attempts to list what happened while stopped.
RETRY_S = 30.0

#: Seconds between the timer's rounds.
TICK_S = 60.0

#: How far back a round of the timer looks for an input with no answer.
LOOK_BACK_ON_TICK_S = 3600


class Board(Protocol):
    """What the worker asks of a blackboard."""

    def handle(self, arrival: Arrival, payload: dict[str, Any]) -> None: ...

    def sweep(self, since: datetime) -> None: ...


#: What the worker holds when nothing arrived before the timer's round was due.
NOTHING: Any = object()


def health_path(webhook_path: str) -> str:
    """The health route sits beside the webhook's, so that the service can
    share a host name with cat: /blackboard/webhook, /blackboard/health."""
    return webhook_path.rsplit("/", 1)[0] + "/health"


@dataclass
class State:
    started_at: str = ""
    recovered: bool = False
    recovery_error: str = ""
    received: int = 0
    refused: int = 0
    handled: int = 0
    #: Arrivals whose handling raised; the timer's round goes over them again.
    failed: int = 0
    rounds: int = 0
    #: Entries the journal could not be given (it could not be written).
    lost: int = 0
    worker_alive: bool = False
    found_on_start: list[Arrival] = field(default_factory=list)
    recent: deque[Arrival] = field(default_factory=lambda: deque(maxlen=KEPT))


def create_app(
    *,
    webhook_secret: bytes,
    webhook_path: str,
    ledger_factory: Callable[[], Ledger],
    journal: Journal,
    look_back_s: int | None = None,
    list_arrivals: bool = False,
    retry_s: float = RETRY_S,
    board_factory: Callable[[Ledger], Board] | None = None,
    tick_s: float = TICK_S,
    release: str = "",
    credentials: tuple[str, ...] = (),
    settings_sha256: str = "",
) -> FastAPI:
    """`ledger_factory` is called by the worker, so that a ledger that cannot
    be reached at start does not stop the service from receiving.
    `board_factory` makes the blackboard that acts; without one the service
    records and enacts nothing."""
    state = State()
    board: list[Board | None] = [None]
    inbox: queue.Queue[tuple[Arrival, dict[str, Any]] | None] = queue.Queue(maxsize=MAX_WAITING)
    stop = threading.Event()
    own_login: list[str] = [""]

    def record(step: str, **fields: Any) -> bool:
        """Write to the journal. A journal that cannot be written never
        stops the worker; health says so."""
        try:
            journal.write(step, **fields)
        except Exception:  # noqa: BLE001
            state.lost += 1
            return False
        return True

    def list_what_was_missed() -> bool:
        try:
            at = time.monotonic()
            ledger = ledger_factory()
            own = ledger.own_login()
            acting = board_factory(ledger) if board_factory is not None else None
            if acting is not None:
                # What arrived while stopped is handled. Each input is handled once, so
                # the sweep's own lines say what was found; no list of arrivals is made here.
                back = timedelta(seconds=look_back_s or recover.DEFAULT_LOOK_BACK_S)
                acting.sweep(datetime.now(UTC) - back)
            found: list[Arrival] = []
            if list_arrivals:
                found = recover.missed(ledger, look_back_s=look_back_s)
        except Exception as err:  # noqa: BLE001 -- tried again after a wait
            name = type(err).__name__
            if name != state.recovery_error:
                record("recovery-failed", error=name)
            state.recovery_error = name
            return False
        own_login[0] = own
        board[0] = acting
        for arrival in found:
            state.found_on_start.append(arrival)
            record("found-on-start", arrival=arrival.as_dict())
        state.recovered = True
        state.recovery_error = ""
        record("recovered", found=len(found), seconds=round(time.monotonic() - at, 1))
        return True

    def round_of_the_timer() -> None:
        journal.begin()
        try:
            board[0].sweep(datetime.now(UTC) - timedelta(seconds=LOOK_BACK_ON_TICK_S))  # type: ignore[union-attr]
            state.rounds += 1
        except Exception as err:  # noqa: BLE001 -- the next round tries again
            record("round-failed", error=type(err).__name__, detail=str(err)[:300])

    def work() -> None:
        state.worker_alive = True
        try:
            record("started")
            while not list_what_was_missed():
                if stop.wait(retry_s):
                    return
            # The timer's round comes by the clock, whatever arrives: a round
            # that waited for a quiet minute would never come while events did.
            due = time.monotonic() + tick_s
            while True:
                acting = board[0] is not None
                try:
                    item = inbox.get(timeout=max(0.0, due - time.monotonic()) if acting else None)
                except queue.Empty:
                    item = NOTHING
                if acting and time.monotonic() >= due:
                    round_of_the_timer()
                    due = time.monotonic() + tick_s
                if item is NOTHING:
                    continue
                if item is None:
                    return
                arrival, payload = item
                if arrival.sender == own_login[0] and not arrival.own:
                    arrival = Arrival(**{**arrival.as_dict(), "own": True})
                # Every step of handling this input carries its delivery's id.
                journal.begin(arrival.delivery)
                if not record("received", arrival=arrival.as_dict(), input=payload):
                    continue
                state.recent.append(arrival)
                if board[0] is not None:
                    try:
                        board[0].handle(arrival, payload)
                    except Exception as err:  # noqa: BLE001 -- the timer goes over it again
                        state.failed += 1
                        record("handling-failed", delivery=arrival.delivery, error=type(err).__name__,
                               detail=str(err)[:300])
                        continue
                state.handled += 1
        finally:
            state.worker_alive = False

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        state.started_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        worker = threading.Thread(target=work, name="blackboard-worker", daemon=True)
        worker.start()
        yield
        stop.set()
        try:
            inbox.put_nowait(None)
        except queue.Full:
            pass
        worker.join(timeout=30)

    app = FastAPI(
        title="cat-core blackboard",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.blackboard = state

    def refuse(status: int) -> Response:
        # Counted, and not written down: the sender chooses how many there are.
        state.refused += 1
        return Response(status_code=status)

    @app.post(webhook_path)
    async def webhook(request: Request) -> Response:
        declared = request.headers.get("Content-Length", "")
        if not declared.isdigit():
            return refuse(411)
        if int(declared) > MAX_BODY:
            return refuse(413)
        body = await request.body()
        if not signature.is_valid(webhook_secret, body, request.headers.get("X-Hub-Signature-256")):
            return refuse(401)
        try:
            payload = json.loads(body)
        except (ValueError, RecursionError):
            return refuse(400)
        if not isinstance(payload, dict):
            return refuse(400)
        arrival = from_webhook(
            request.headers.get("X-GitHub-Event", ""),
            request.headers.get("X-GitHub-Delivery", ""),
            payload,
            own_login[0],
        )
        try:
            inbox.put_nowait((arrival, payload))
        except queue.Full:
            return refuse(503)
        state.received += 1
        return Response(status_code=202)

    @app.get(health_path(webhook_path))
    async def health() -> dict[str, Any]:
        return {
            "ok": state.worker_alive and state.lost == 0,
            "release": release,
            # So that an installation's check can tell whether the host has
            # the settings it was given. A checksum says nothing of them.
            "settings_sha256": settings_sha256,
            # By name, for the installation's check against its inventory.
            "credentials": list(credentials),
            "enacts": "nothing" if board_factory is None else "the state table",
            "started_at": state.started_at,
            "recovered": state.recovered,
            "recovery_error": state.recovery_error,
            "received": state.received,
            "refused": state.refused,
            "handled": state.handled,
            "failed": state.failed,
            "rounds": state.rounds,
            "waiting": inbox.qsize(),
            "lost": state.lost,
            "worker_alive": state.worker_alive,
            "found_on_start": len(state.found_on_start),
        }

    # What arrived is not served here: it names people and issues of a private
    # organization. Maintainers read it on the host, from the journal.

    return app
