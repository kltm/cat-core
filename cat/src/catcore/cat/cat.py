"""cat: what a person's message starts, and what an event from the
blackboard starts.

Both go into the queue and are handled from it, a person's first. A message
passes the gate or is left alone with its reason logged. An event belongs to
the thread its request was asked in, which the request itself names on the
ledger, so that nothing cat keeps is needed to find it again.
"""
from __future__ import annotations

import html
import json
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from catcore.blackboard.client import Client
from catcore.contracts import markers
from catcore.contracts import model as contracts
from catcore.contracts.log import Log
from catcore.model import Model

from . import gate, tools, turn
from .prompt import system
from .slack import Message, Slack, thread_key, where
from .store import Entry, Item, Store, Thread
from .web_search import Search

#: The events after which cat holds a mini-meeting in the request's thread.
MEETING = frozenset({"result-accepted", "result-rejected", "run-ended-without-result", "outcome-corrected"})
#: The events cat tells the thread of in fixed words, with no model.
TOLD = frozenset({"incident-opened", "run-cancelled"})

INCIDENT = ("Something on request #{number} was set aside as possibly hazardous, and incident #{incident} "
            "was opened for it. A person answers on that incident's issue, with `/remove` or `/dismiss` on a "
            "line by itself. Until then it stays collapsed, and I will not repeat what it said.")
CANCELLED = "Run `{run}` of request #{number} was stopped."


class Cat:
    def __init__(self, client: Client, slack: Slack, model: Model, store: Store, *, account: str, ledger: str,
                 classes: Mapping[str, str] | Sequence[str], group: str = "", directive: str = "",
                 log: Log | None = None, limits: turn.Limits | None = None,
                 answered: tools.Answered | None = None, zone: str = "America/Los_Angeles",
                 now: Callable[[], datetime] = lambda: datetime.now(UTC),
                 documents: Mapping[str, Any] | None = None, search: Search | None = None,
                 notebook: Any = None, drive: Any = None, kit_repositories: Sequence[str] = ()) -> None:
        self.client, self.slack, self.model, self.store = client, slack, model, store
        self.account, self.ledger = account, ledger
        self._group, self._directive = group, directive
        self.documents: dict[str, Any] = dict(documents or {})
        #: The installation's web search, when it has one.
        self.search = search
        #: cat's notebook, when the installation gave cat a key for one.
        self.notebook = notebook
        #: cat's reading of Google Drive, when the installation gave cat an account for it.
        self.drive = drive
        #: The repositories the installation keeps its kits in.
        self.kit_repositories = tuple(kit_repositories)
        self.knows(classes)
        self.log = log or Log(None, "cat")
        self.limits = limits or turn.Limits()
        self.answered = answered or tools.waiting(client)
        self.zone, self.now = zone, now
        self._names: dict[str, str] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def knows(self, classes: Mapping[str, str] | Sequence[str]) -> None:
        """The runner classes a Brief may name here, each with what it is
        for when that is known. The group may change them while cat runs."""
        self.classes = dict(classes) if isinstance(classes, Mapping) else dict.fromkeys(classes, "")
        self.system = system(self._group, self.classes, self._directive, self.documents, self.search is not None)

    def reads(self, documents: Mapping[str, Any]) -> None:
        """The group's LAB and INTENT as they now stand, each at the commit
        it was read at. cat carries them as context on every turn; the
        group may change them while cat runs."""
        self.documents = dict(documents)
        self.system = system(self._group, self.classes, self._directive, self.documents, self.search is not None)

    # ------------------------------------------------------------------
    # Arrivals
    # ------------------------------------------------------------------

    def hears(self, message: Message) -> bool:
        """A person's message arrived. False when it was already taken."""
        return self.store.put(f"slack:{message.channel}:{message.ts}", message.key, True,
                              {"message": asdict(message)})

    def learns(self, number: int, reply: contracts.Reply) -> bool:
        """The blackboard said something on a request. False when it is
        nothing cat acts on, or was already taken."""
        kind = _value(reply.event.event_kind)
        if kind not in MEETING | TOLD:
            return False
        return self.store.put(f"event:{reply.event.id}", f"request:{number}", False,
                              {"number": number, "seq": reply.event.seq, "kind": kind})

    def starts(self, since: datetime) -> int:
        """On start: take up again what was being handled, and take in what
        the blackboard said while cat was not running. How many items."""
        again = self.store.recover()
        return again + sum(1 for number, reply in self.client.list_events(since) if self.learns(number, reply))

    def works(self) -> bool:
        """Handle the next item of the queue. False when there is none."""
        item = self.store.take()
        if item is None:
            return False
        self.log.begin()
        try:
            if item.people:
                self._message(Message(**item.payload["message"]))
            else:
                self._event(item)
        except Exception as err:  # noqa: BLE001 -- one item that fails does not stop the ones after it
            self.log.write("item failed", item=item.key, error_class=type(err).__name__)
        finally:
            self.store.done(item)
        return True

    # ------------------------------------------------------------------
    # A person's message
    # ------------------------------------------------------------------

    def _message(self, message: Message) -> None:
        with self._lock(message.key):
            thread = self.store.thread(message.key, message.channel, message.root)
            engage, why = gate.decide(message, thread, self.slack.own_id())
            if not engage:
                self.log.write("message left alone", reason=why)
                return
            if why == "mentioned":
                thread.dismissed = False
            thread.summoned = True
            entry = f"slack:{message.channel}:{message.ts}"
            if _answered(thread, entry):
                return
            if not any(one.id == entry for one in thread.history):
                said = self._words(message.text)
                if message.files:
                    said += "\n[files attached to this message: " + ", ".join(message.files) + "]"
                thread.history.append(Entry(kind="person", id=entry, who=message.user, at=_at(message.ts),
                                            text=said.strip()))
            self._turn(thread, message, None)

    def _words(self, text: str) -> str:
        """A message as the person typed it, without the mention of cat."""
        return html.unescape((text or "").replace(f"<@{self.slack.own_id()}>", "")).strip()

    # ------------------------------------------------------------------
    # An event from the blackboard
    # ------------------------------------------------------------------

    def _event(self, item: Item) -> None:
        number, kind = item.payload["number"], item.payload["kind"]
        view = self.client.read(number)
        request = {"repository": self.ledger, "number": number}
        found = next(((comment, reply) for comment, reply in view.replies
                      if reply.event.seq == item.payload["seq"]), None)
        place = self._place(view.issue)
        if found is None or place is None:
            self.log.write("event left alone", request=request, event=kind,
                           reason="no reply" if found is None else "no thread")
            return
        comment, reply = found
        key = thread_key(*place)
        with self._lock(key):
            thread = self.store.thread(key, *place)
            if _answered(thread, item.key):
                return
            thread.summoned = True
            if kind in TOLD:
                if kind == "run-cancelled" and reply.event.asked_by.account == self.account:
                    return  # cat carried the stop in this thread, and said so there
                text = (INCIDENT.format(number=number, incident=reply.incident.issue)
                        if kind == "incident-opened" and reply.incident is not None
                        else CANCELLED.format(run=reply.run_id, number=number))
                self.slack.post(thread.channel, thread.root or None, text)
                thread.history.append(Entry(kind="posted", id=item.key, text=text, at=self.now().isoformat()))
                self.store.save(thread)
                self.log.write("told the thread", request=request, run_id=reply.run_id, event=kind)
                return
            if not any(one.id == item.key for one in thread.history):
                thread.history.append(Entry(kind="event", id=item.key, at=self.now().isoformat(), text=json.dumps({
                    "request": number, "address": f"https://github.com/{self.ledger}/issues/{number}",
                    "title": view.issue.title, "event": kind, "run": reply.run_id,
                    "outcome": _value(reply.outcome), "cause": _value(reply.cause),
                    "the_blackboard_said": tools.plain(comment.body, 6000)})))
            self._turn(thread, None, request, reply.run_id)

    def _place(self, issue: Any) -> tuple[str, str] | None:
        """The thread a request was asked in: the request names the person's
        message, when cat's own account filed it."""
        if issue.author != self.account:
            return None
        asked = markers.find(markers.ASK, issue.body) or {}
        return where(str(((asked.get("request") or {}).get("asker") or {}).get("message") or ""))

    # ------------------------------------------------------------------
    # The turn, and what comes of it
    # ------------------------------------------------------------------

    def _asked(self, made: dict[str, Any]) -> None:
        """One line for each input cat writes on the ledger, under the
        request's own name: the same field the blackboard and a runner use,
        so that one piece of work is found in all three logs. `input_id` is
        what the blackboard's reply names as `answers`."""
        self.log.write("asked", request={"repository": self.ledger, "number": made["request"]},
                       operation=made["operation"], input_id=made["input_id"])

    def _turn(self, thread: Thread, message: Message | None, request: dict[str, Any] | None,
              run_id: str | None = None) -> None:
        ctx = tools.Context(client=self.client, slack=self.slack, thread=thread, account=self.account,
                            ledger=self.ledger, classes=tuple(self.classes), answered=self.answered, now=self.now,
                            message=message, on_write=self._asked, search=self.search, notebook=self.notebook,
                            drive=self.drive, kit_repositories=self.kit_repositories)
        # What the turn is given is fixed here: the group may change a document while it runs.
        system_now, documents = self.system, dict(self.documents)
        out = turn.run(thread, system_now, self.model, ctx, self.limits, names=self._name, zone=self.zone,
                       keep=lambda: self.store.save(thread))
        if out.text:
            self.slack.post(thread.channel, thread.root or None, out.text)
            thread.history.append(Entry(kind="cat", text=out.text, at=self.now().isoformat()))
        self.store.save(thread)
        self.log.write("turn", request=request, run_id=run_id,
                       started_by="a person" if message is not None else "an event",
                       said="something" if out.text else "nothing", reason=out.silent, stopped=out.stopped,
                       steps=out.steps, tokens_in=out.tokens_in, tokens_out=out.tokens_out,
                       read=ctx.reads, wrote=ctx.writes,
                       context={name: one.version for name, one in documents.items()})

    def _name(self, user: str) -> str:
        if user not in self._names:
            self._names[user] = self.slack.name(user) or "someone"
        return self._names[user]

    def _lock(self, key: str) -> threading.Lock:
        """One turn at a time in a thread."""
        with self._guard:
            return self._locks.setdefault(key, threading.Lock())


def _answered(thread: Thread, entry: str) -> bool:
    """Whether a message or an event, taken up again after a stop, was
    already answered: something was posted after it, or the thread went on.
    One that was only begun is gone on with, from what its turn had done."""
    at = next((i for i, one in enumerate(thread.history) if one.id == entry), None)
    if at is None:
        return False
    # Words that code posted for an event are themselves its answer.
    return thread.history[at].kind == "posted" or any(
        one.kind in ("cat", "posted", "person", "event") for one in thread.history[at + 1:])


def _value(given: Any) -> Any:
    return getattr(given, "value", given)


def _at(ts: str) -> str:
    """Slack's time of a message, as a time."""
    try:
        return datetime.fromtimestamp(float(ts), UTC).isoformat()
    except ValueError:
        return datetime.now(UTC).isoformat()
