"""The web service: it receives GitHub's webhooks.

Every webhook's signature is checked before its body is read as anything.
What arrives is put in one queue and taken from it by one worker, in order,
so that the service does one thing at a time. On start the worker first
lists what arrived while the service was stopped.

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
    #: Arrivals the worker could not record (the journal could not be written).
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
) -> FastAPI:
    """`ledger_factory` is called by the worker, so that a ledger that cannot
    be reached at start does not stop the service from receiving."""
    state = State()
    inbox: queue.Queue[tuple[Arrival, dict[str, Any]] | None] = queue.Queue()
    own_login: list[str] = [""]

    def work() -> None:
        state.worker_alive = True
        try:
            _work()
        finally:
            state.worker_alive = False

    def _work() -> None:
        try:
            journal.write("started")
            ledger = ledger_factory()
            own_login[0] = ledger.own_login()
            for arrival in recover.missed(ledger, look_back_s=look_back_s):
                state.found_on_start.append(arrival)
                journal.write("found-on-start", arrival=arrival.as_dict())
            state.recovered = True
            journal.write("recovered", found=len(state.found_on_start))
        except Exception as err:  # noqa: BLE001 -- a failed listing never stops receiving
            state.recovery_error = type(err).__name__
            journal.write("recovery-failed", error=type(err).__name__)
        while (item := inbox.get()) is not None:
            arrival, payload = item
            # A webhook received before the listing finished was read without
            # the service's own account known.
            if own_login[0] and arrival.sender == own_login[0] and not arrival.own:
                arrival = Arrival(**{**arrival.as_dict(), "own": True})
            try:
                journal.write("received", arrival=arrival.as_dict(), input=payload)
            except Exception:  # noqa: BLE001 -- one arrival never stops the worker
                state.lost += 1
                continue
            state.recent.append(arrival)
            state.handled += 1

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        state.started_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        worker = threading.Thread(target=work, name="blackboard-worker", daemon=True)
        worker.start()
        yield
        inbox.put(None)
        worker.join(timeout=30)

    app = FastAPI(title="cat-core blackboard", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.blackboard = state

    @app.post(webhook_path)
    async def webhook(request: Request) -> Response:
        declared = request.headers.get("Content-Length", "")
        if not declared.isdigit() or int(declared) > MAX_BODY:
            state.refused += 1
            return Response(status_code=413 if declared.isdigit() else 411)
        body = await request.body()
        if not signature.is_valid(webhook_secret, body, request.headers.get("X-Hub-Signature-256")):
            state.refused += 1
            journal.write("refused", reason="signature", delivery=request.headers.get("X-GitHub-Delivery", ""))
            return Response(status_code=401)
        try:
            payload = json.loads(body)
        except ValueError:
            state.refused += 1
            return Response(status_code=400)
        if not isinstance(payload, dict):
            state.refused += 1
            return Response(status_code=400)
        arrival = from_webhook(
            request.headers.get("X-GitHub-Event", ""),
            request.headers.get("X-GitHub-Delivery", ""),
            payload,
            own_login[0],
        )
        state.received += 1
        inbox.put((arrival, payload))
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
            "lost": state.lost,
            "worker_alive": state.worker_alive,
            "found_on_start": len(state.found_on_start),
        }

    # What arrived is not served here: it names people and issues of a private
    # organization. Maintainers read it on the host, from the journal.

    return app
