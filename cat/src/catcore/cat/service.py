"""cat as a service: what it listens at, and the workers on its queue.

Two senders reach it, each checked by its signature before anything is read:
GitHub, with the comments of the ledger, among them the blackboard's replies
that carry its events; and Slack, with people's messages. What arrives goes
into the queue and is answered at once; the workers handle the queue. On
start, what was in hand is taken up again and what the blackboard said
meanwhile is asked for.
"""
from __future__ import annotations

import json
import threading
import time
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from catcore.blackboard import signature
from fastapi import FastAPI, Request, Response

from . import arrivals
from . import kittens as kittens_of
from .cat import Cat

WEBHOOK = "/cat/webhook"
SLACK = "/cat/slack/events"
HEALTH = "/cat/health"
#: Where cat's own kittens are served. It is not under `/cat/`, which is the part of this service a host's
#: front door lets in: this is for cat alone, on its own host.
KITTENS = "/kittens"

MAX_BODY = 5 * 1024 * 1024
#: How long a worker waits for an arrival before it looks at the queue again.
IDLE_S = 2.0
#: How often the runner classes and the group's documents are read again; the group may change them.
CLASSES_S = 600.0


@dataclass
class State:
    started_at: str = ""
    received: int = 0
    refused: int = 0
    handled: int = 0
    workers: int = 0
    ready: bool = False
    start_error: str = ""


def create_app(*, cat_factory: Callable[[], Cat], webhook_secret: bytes, signing_secret: bytes, ledger: str,
               workers: int = 2, release: str = "", credentials: tuple[str, ...] = (),
               settings_sha256: str = "", classes: Callable[[Cat], tuple[str, ...]] | None = None,
               documents: Callable[[Cat], Any] | None = None,
               places: Mapping[str, str] | None = None,
               now: Callable[[], float] = time.time) -> FastAPI:
    """`cat_factory` is called by the first worker, so that a ledger or a
    Slack that cannot be reached at start does not stop the service from
    listening; until it succeeds, what arrives is refused and sent again by
    its sender."""
    state = State()
    held: list[Cat | None] = [None]
    stop = threading.Event()
    arrived = threading.Event()

    def begin() -> Cat | None:
        while not stop.is_set():
            try:
                cat = cat_factory()
                cat.slack.own_id()  # asked once, here, and kept
                # A cat with nothing kept has told nobody anything: what the
                # blackboard said before it first started is not its to tell.
                # A second cat with the same accounts would otherwise tell
                # every thread again.
                since = cat.store.fact("heard")
                if not since:
                    since = datetime.fromtimestamp(now(), UTC).isoformat()
                    cat.store.note("heard", since)
                cat.starts(datetime.fromisoformat(since))
                held[0], state.ready, state.start_error = cat, True, ""
                return cat
            except Exception as err:  # noqa: BLE001 -- tried again after a wait
                state.start_error = type(err).__name__
                stop.wait(15)
        return None

    def work(first: bool) -> None:
        state.workers += 1
        try:
            cat = begin() if first else None
            read_at = time.monotonic()
            while not stop.is_set():
                cat = cat or held[0]
                if cat is None:
                    stop.wait(1)
                    continue
                if first and classes is not None and time.monotonic() - read_at > CLASSES_S:
                    read_at = time.monotonic()
                    try:
                        cat.knows(classes(cat))
                    except Exception as err:  # noqa: BLE001 -- the classes cat has stay as they are
                        cat.log.write("classes not read", error_class=type(err).__name__)
                    if documents is not None:
                        try:
                            cat.reads(documents(cat))
                        except Exception as err:  # noqa: BLE001 -- the documents cat has stay as they are
                            cat.log.write("documents not read", error_class=type(err).__name__)
                if first:
                    try:
                        cat.ticks()
                    except Exception as err:  # noqa: BLE001 -- the clock comes round again
                        cat.log.write("clock not read", error_class=type(err).__name__)
                if cat.works():
                    state.handled += 1
                else:
                    arrived.wait(IDLE_S)
                    arrived.clear()
        finally:
            state.workers -= 1

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        state.started_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        threads = [threading.Thread(target=work, args=(i == 0,), name=f"cat-worker-{i}", daemon=True)
                   for i in range(max(1, workers))]
        for thread in threads:
            thread.start()
        yield
        stop.set()
        arrived.set()
        for thread in threads:
            thread.join(timeout=30)

    app = FastAPI(title="cat-core cat", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.cat = state
    kittens_of.routes(app, KITTENS, lambda: getattr(held[0], "kittens", None))

    def refuse(status: int) -> Response:
        state.refused += 1
        return Response(status_code=status)

    async def body_of(request: Request) -> bytes | None:
        declared = request.headers.get("Content-Length", "")
        if not declared.isdigit() or int(declared) > MAX_BODY:
            return None
        return await request.body()

    def taken() -> Response:
        cat = held[0]
        if cat is not None:
            cat.store.note("heard", datetime.now(UTC).isoformat())
        state.received += 1
        arrived.set()
        return Response(status_code=202)

    @app.post(WEBHOOK)
    async def webhook(request: Request) -> Response:
        body = await body_of(request)
        if body is None:
            return refuse(413)
        if not signature.is_valid(webhook_secret, body, request.headers.get("X-Hub-Signature-256")):
            return refuse(401)
        cat = held[0]
        if cat is None:
            return refuse(503)
        try:
            payload = json.loads(body)
        except (ValueError, RecursionError):
            return refuse(400)
        if not isinstance(payload, dict):
            return refuse(400)
        # Only the ledger's comments carry the blackboard's events.
        if (request.headers.get("X-GitHub-Event") == "issue_comment"
                and (payload.get("repository") or {}).get("full_name") == ledger):
            found = cat.client.event_of(payload)
            if found is not None:
                cat.learns(*found)
        return taken()

    @app.post(SLACK)
    async def slack(request: Request) -> Response:
        body = await body_of(request)
        if body is None:
            return refuse(413)
        if not arrivals.is_slacks(signing_secret, body, request.headers.get("X-Slack-Request-Timestamp"),
                                  request.headers.get("X-Slack-Signature"), now()):
            return refuse(401)
        try:
            payload = json.loads(body)
        except (ValueError, RecursionError):
            return refuse(400)
        if not isinstance(payload, dict):
            return refuse(400)
        if payload.get("type") == "url_verification":
            # Slack asks, once, whether this address is the app's.
            return Response(content=str(payload.get("challenge") or ""), media_type="text/plain")
        cat = held[0]
        if cat is None:
            return refuse(503)
        event = payload.get("event")
        if payload.get("type") == "event_callback" and isinstance(event, dict):
            message, why = arrivals.message_of(event, cat.slack.own_id())
            change = arrivals.change_of(event)
            if change is not None:
                cat.unsaid(*change)
            if message is not None:
                cat.hears(message)
            elif why:
                cat.log.write("arrival left alone", reason=why)
        return taken()

    def _spending_said(cat: Any) -> dict[str, Any] | None:
        """What the keeper of the spending says, for health. None where this
        installation names no keeper, so that it reads as not watched."""
        if cat is None or getattr(cat, "spending_path", None) is None:
            return None
        from catcore.blackboard import spending as spending_of

        try:
            allowed = spending_of.read(cat.spending_path, cat.now())
        except Exception:  # noqa: BLE001 -- health answers even when the file is odd
            return {"readable": False}
        return {"may_start": allowed.ok, "check": allowed.check or "ok",
                **({"said": allowed.said} if allowed.said else {}),
                **({"keeper": allowed.keeper} if allowed.keeper else {})}

    @app.get(HEALTH)
    async def health() -> dict[str, Any]:
        cat = held[0]
        return {
            "ok": state.ready and state.workers > 0,
            "release": release,
            "settings_sha256": settings_sha256,
            "credentials": list(credentials),
            "documents": {name: one.version for name, one in dict(cat.documents).items()} if cat is not None else {},
            # What the host's keeper of the spending says, so that a person
            # can see a stop without reading the file themselves.
            "spending": _spending_said(cat),
            "places": dict(places or {}),
            "started_at": state.started_at,
            "ready": state.ready,
            "start_error": state.start_error,
            "received": state.received,
            "refused": state.refused,
            "handled": state.handled,
            "waiting": cat.store.waiting() if cat is not None else 0,
            # The form of what cat keeps, and the form it was in when this release opened it.
            "store": ({"form": cat.store.schema, "found_in_form": cat.store.schema_found}
                      if cat is not None and hasattr(cat.store, "schema") else {}),
            "workers": state.workers,
        }

    return app
