"""The web service: it receives GitHub's webhooks.

Every webhook's signature is checked before its body is read as anything.
What arrives is put in one queue and taken from it by one worker, in order,
so that the service does one thing at a time.

The worker first lists what happened while the service was stopped, and
tries again until it can: it takes nothing from the queue before then,
because until it has reached GitHub it does not know which account is its
own. What was received and not yet taken when the service stops is not
lost: it is on GitHub, and the next start lists it.

In this form the worker records each arrival and enacts nothing.
"""
from __future__ import annotations

import json
import queue
import threading
from collections import deque
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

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
    retry_s: float = RETRY_S,
) -> FastAPI:
    """`ledger_factory` is called by the worker, so that a ledger that cannot
    be reached at start does not stop the service from receiving."""
    state = State()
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
            ledger = ledger_factory()
            own = ledger.own_login()
            found = recover.missed(ledger, look_back_s=look_back_s)
        except Exception as err:  # noqa: BLE001 -- tried again after a wait
            name = type(err).__name__
            if name != state.recovery_error:
                record("recovery-failed", error=name)
            state.recovery_error = name
            return False
        own_login[0] = own
        for arrival in found:
            state.found_on_start.append(arrival)
            record("found-on-start", arrival=arrival.as_dict())
        state.recovered = True
        state.recovery_error = ""
        record("recovered", found=len(found))
        return True

    def work() -> None:
        state.worker_alive = True
        try:
            record("started")
            while not list_what_was_missed():
                if stop.wait(retry_s):
                    return
            while (item := inbox.get()) is not None:
                arrival, payload = item
                if arrival.sender == own_login[0] and not arrival.own:
                    arrival = Arrival(**{**arrival.as_dict(), "own": True})
                if record("received", arrival=arrival.as_dict(), input=payload):
                    state.recent.append(arrival)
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
            "enacts": "nothing",
            "started_at": state.started_at,
            "recovered": state.recovered,
            "recovery_error": state.recovery_error,
            "received": state.received,
            "refused": state.refused,
            "handled": state.handled,
            "waiting": inbox.qsize(),
            "lost": state.lost,
            "worker_alive": state.worker_alive,
            "found_on_start": len(state.found_on_start),
        }

    # What arrived is not served here: it names people and issues of a private
    # organization. Maintainers read it on the host, from the journal.

    return app
