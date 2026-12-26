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
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from catcore.blackboard import lines as lines_of
from catcore.blackboard import spending
from catcore.blackboard.client import Client
from catcore.blackboard.view import by_cat_alone, starts_again
from catcore.contracts import markers
from catcore.contracts import model as contracts
from catcore.contracts.log import Log
from catcore.model import Model

from . import activity as activity_of
from . import corpus as corpus_of
from . import cycle, gate, journal, tools, turn
from . import index as index_of
from . import kittens as kittens_of
from . import mode as mode_of
from . import pages as pages_of
from . import tasks as tasks_of
from .notebook import REPOSITORY as NOTEBOOK
from .prompt import LOOKUPS, right_now, system
from .prompt import cycle as cycle_system
from .prompt import report as report_system
from .prompt import say as say_system
from .slack import Message, Slack, thread_key, where
from .store import Entry, Item, Store, Thread
from .web_search import Search

#: The fact a kitten's task is kept under while it is out: its text, and empty once it is back.
KITTEN_OUT = "kitten-out:"
#: The events a request's thread hears of from cat, in a turn of its own.
MEETING = frozenset({"result-accepted", "result-rejected", "run-ended-without-result", "outcome-corrected",
                     "run-cancelled"})
#: The event cat tells the thread of in fixed words, with no model (`INCIDENT`).
TOLD = frozenset({"incident-opened"})
#: The queue's name for the cycles of autonomous mode: one at a time, and after people's messages.
CYCLE = "cycle"
#: cat is one mind in its threads and in its cycles, and these two facts of
#: its store are what makes it so. What cat said and wrote in threads is
#: kept for its next cycle; what its cycles did on the work of a thread is
#: kept for its next turn in that thread. How many of each are kept.
SAID, SAID_KEPT, SAID_SHOWN = "said-in-threads", 20, 8
#: The threads in which cat spoke of a request, by the request's number: each hears, in a turn of
#: cat's there, when something happens to it. How many requests are kept, and threads for each.
FOLLOWING, FOLLOWING_KEPT, FOLLOWING_EACH = "threads-following", 80, 6
#: How often the data of the page people read of cat's activity is written.
ACTIVITY_EVERY_S = 300
OWN, OWN_KEPT = "own-work:", 6
#: How long cat goes without a cycle, in autonomous mode, when no event wakes it.
CYCLE_EVERY_S = 900
#: With nothing new on the ledger, how long cat leaves between two looks, as
#: a multiple of the cycle: an hour at the cycle above.
QUIET_IN_CYCLES = 4
#: How far back cat's index of the records reads. A record older than this
#: and unchanged stays in the index until it is pruned by a pass that no
#: longer sees it, so this is how far back a change is noticed.
INDEX_DAYS = 120
#: How far back a task watching the ledger looks for a new record.
TASK_DAYS = 30
#: How much of one message that stood in a thread before cat was called into it is kept.
EARLIER_TEXT = 4000
#: A cycle's limits: more steps than a message's, since it reads before it chooses, and no ceiling across cycles.
CYCLE_LIMITS = turn.Limits(steps=60, seconds=600, question_steps=10_000, context=40_000)

#: What follows a report, as a fact cat is given when it tells the group of
#: one (`mode.after_report`). cat's words about it are its own.
FOLLOWS = {
    "holds": "you are holding: you start nothing by yourself until any person tells you to carry on, or what "
             "to do differently",
    "carries-on": "nothing is held up by it: you are carrying on with what it proposes",
    "rests": "nothing is held up by it, and you have nothing to take up: you start again when something "
             "happens - a result, a request, or a person's word on what is next",
    "holds-unanswered": "you are holding: with this one, as many of your reports stand unanswered as RESOURCES "
                        "allows, until any person tells you to carry on, or what to do differently",
}
#: A turn that says something happened is short: a read or two, and its words.
SAY_LIMITS = turn.Limits(steps=8, seconds=180, question_steps=10_000, context=40_000)

#: The one thing cat's code says to people in fixed words. cat's tools can
#: read an item that is under containment (containment "does not hide it
#: from the group"), so a turn of the model's at the moment an incident
#: opens could repeat what was set aside. Everything else that code used
#: to say in sentences of its own is given to cat as facts (`Cat._says`):
#: a sentence code composes cannot be changed by a group's SOUL (kltm,
#: 2026-12-23: "why do we want to have these 13 message templates at all?").
INCIDENT = ("Something on request #{number} was set aside as possibly hazardous, and incident #{incident} "
            "was opened for it. A person answers on that incident's issue, with `/remove` or `/dismiss` on a "
            "line by itself. Until then it stays collapsed, and I will not repeat what it said.")


class Cat:
    def __init__(self, client: Client, slack: Slack, model: Model, store: Store, *, account: str, ledger: str,
                 classes: Mapping[str, str] | Sequence[str], group: str = "", directive: str = "",
                 log: Log | None = None, limits: turn.Limits | None = None,
                 answered: tools.Answered | None = None, zone: str = "America/Los_Angeles",
                 now: Callable[[], datetime] = lambda: datetime.now(UTC),
                 documents: Mapping[str, Any] | None = None, search: Search | None = None,
                 notebook: Any = None, drive: Any = None, drive_folder: str = "",
                 kit_repositories: Sequence[str] = (),
                 channel: str = "", spending_path: str | None = None,
                 cycle_every_s: int | None = None, report_every_s: int | None = None,
                 index_path: str | None = None, corpus: Sequence[Any] = (),
                 tasks: bool = False, kittens_at: str | None = None,
                 activity_dir: str | None = None) -> None:
        #: How long cat leaves between two cycles. The group's, from the
        #: settings; with none, the figure here.
        self.cycle_every_s = cycle_every_s or CYCLE_EVERY_S
        #: How long cat works before it writes a report of its own accord.
        #: A stretch is cat's own concept and nothing outside cat keeps it;
        #: with none, a stretch has no length and ends when the work wraps.
        self.report_every_s = report_every_s
        #: With nothing new on the ledger, how long cat leaves between two
        #: looks: four cycles' worth, so that a group which quickens the
        #: cycle quickens this with it.
        self.quiet_every_s = self.cycle_every_s * QUIET_IN_CYCLES
        #: Where the host's keeper of the spending says whether cat may
        #: start work of its own. cat reads it and cannot write it. None:
        #: this installation does not watch its spending.
        self.spending_path = spending_path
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
        #: The one Drive folder cat may put a file in. Empty: it writes none.
        self.drive_folder = drive_folder
        #: The repositories the installation keeps its kits in.
        self.kit_repositories = tuple(kit_repositories)
        #: The group's corpus: its sources as the manifest names them, and
        #: what has been read of them. A group may have written none, and
        #: then cat says that rather than being silent about why it knows
        #: nothing of the group's own.
        self.corpus = corpus_of.Corpus(sources=tuple(corpus or ()))
        #: Whether this installation keeps things to come back to. Off
        #: unless the settings say so: a task is a promise to a person, and
        #: a group chooses to be promised to.
        self.tasks = bool(tasks)
        #: cat's index of the records, where the installation names a
        #: deployment that makes vectors. A projection of the ledger: lose
        #: it and it is built again, and nothing reads it back as fact.
        self.index = index_of.Index(path=index_path, deployment=getattr(model, "embeddings", "") or "") \
            if index_path and getattr(model, "embeddings", "") else None
        if self.index is not None:
            self.index = index_of.Index.read(self.index.path, self.index.deployment)
        #: The Slack channel cat reports to in autonomous mode. Empty: a report is on the ledger alone.
        self.channel = channel
        self.knows(classes)
        self.log = log or Log(None, "cat")
        self.limits = limits or turn.Limits()
        self.answered = answered or tools.waiting(client)
        self.zone, self.now = zone, now
        self._names: dict[str, str] = {}
        #: Whether cat works by itself, from its own store. cat's own state,
        #: so it survives a restart and is read without asking anything.
        self._mode: str | None = mode_of.read(self.store).mode
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()
        #: Where the page of cat's activity and its data are written, for
        #: the group's people to read (`activity.py`). None: none is kept.
        self.activity_dir = activity_dir
        self._activity_at: datetime | None = None
        #: The requests a turn in a thread has written to, by number: the
        #: thread it was in, and when. And the turns under way, each by its
        #: thread and when it began. A cycle leaves alone a request that a
        #: turn still under way has written to, or that one wrote to after
        #: the cycle read the ledger (`_in_hand`). Kept in memory: it
        #: matters for minutes.
        self._hands: dict[int, tuple[str, datetime]] = {}
        self._turning: dict[str, datetime] = {}
        #: cat's own kittens (`kittens.py`), where the service has an
        #: address for their server: light, reading-only agents cat starts
        #: and is not held by. None: cat reads and searches in its own turn.
        self.kittens: kittens_of.Kittens | None = None
        self._kitten_tools: tuple[Any, ...] = ()
        if kittens_at:
            self.kittens = kittens_of.Kittens(model=self.model, context=self._kitten_context, group=group,
                                              directive=directive, done=self._kitten_back,
                                              out=self._kitten_out, log=self.log)
            self._kitten_tools = (self.kittens.middleware(kittens_at, LOOKUPS),)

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
        journal.learn(self.store, message.channel, "im" if message.direct else message.kind)
        return self.store.put(f"slack:{message.channel}:{message.ts}", message.key, True,
                              {"message": asdict(message)})

    def unsaid(self, channel: str, ts: str, text: str | None) -> None:
        """A person changed a message, or took it back: what cat keeps of
        what was said in its channels follows (`journal.changed`)."""
        if journal.changed(self.store, channel, ts, text):
            self.log.write("kept words changed", taken_back=text is None)

    def _lately(self, thread: Thread | None = None, about: Sequence[int] = ()) -> str:
        """What a call is given of what cat has lately said, done, and read
        elsewhere (`journal.lately`): for a turn in a thread, what that
        thread's channel may be shown; for a call that is in no thread,
        what the whole group may read."""
        in_a_dm = thread is not None and journal.place_of(self.store, thread.channel) is None
        return journal.lately(self.store, self.now(), channel=None if thread is None or in_a_dm else thread.channel,
                              thread=(thread.channel, thread.root) if thread is not None else None,
                              about=about, link=self.slack.link, zone=self.zone)

    def _own_notes(self, thread: Thread | None) -> tuple[Callable[[str], tuple[int | None, str]],
                                                         Callable[[int], bool]]:
        """A call's two ways with cat's own notes: keep one, under where
        this call is, and let one go that this call may see."""
        in_a_dm = thread is not None and journal.place_of(self.store, thread.channel) is None
        channel = None if thread is None or in_a_dm else thread.channel

        def keep(text: str) -> tuple[int | None, str]:
            if in_a_dm:
                return None, "nothing-of-a-direct-message-is-kept"
            return journal.note(self.store, at=self.now(), text=text, channel=thread.channel if thread else "",
                                root=thread.root if thread else "")

        return keep, lambda number: journal.drop(self.store, number, channel=channel)

    def _recall(self, thread: Thread | None, query: str) -> list[dict[str, Any]]:
        """What cat has kept that holds the words asked for, of what the asking call may see."""
        in_a_dm = thread is not None and journal.place_of(self.store, thread.channel) is None
        return journal.found(self.store, query, channel=None if thread is None or in_a_dm else thread.channel,
                             link=self.slack.link)

    def _seen(self, message: Message) -> None:
        """React to a person's message, to say it was read where cat is not
        going to answer it.

        It used to go on every message cat took up, because a turn of ten
        steps said nothing until it ended and that read as silence (kltm,
        2026-12-12: "Three minute lag threw me"). A turn now says what it is
        about to do before it does it, which is the better answer to that
        (kltm, 2026-12-20), so the reaction went back to meaning what it
        looks like it means: read, and nothing more is coming."""
        try:
            self.slack.seen(message.channel, message.ts)
        except Exception as err:  # noqa: BLE001 -- the answer matters; the emoji does not
            self.log.write("not marked as seen", error_class=type(err).__name__)

    def learns(self, number: int, reply: contracts.Reply) -> bool:
        """The blackboard said something on a request. False when it is
        nothing cat acts on, or was already taken."""
        kind = _value(reply.event.event_kind)
        took = kind in MEETING | TOLD and self.store.put(
            f"event:{reply.event.id}", f"request:{number}", False,
            {"number": number, "seq": reply.event.seq, "kind": kind})
        # In autonomous mode cat also wakes at what happens on the ledger, after the thread it
        # belongs to has heard of it, and never at what cat did itself.
        if kind in MEETING:
            # And each other thread in which cat spoke of this request while it was out: a person
            # told there "I'll bring back what it finds" is told there, by cat's own turn in that thread.
            for key in self._following(number):
                took = self.store.put(f"event:{reply.event.id}:{key}", key, False, {
                    "number": number, "seq": reply.event.seq, "kind": kind, "in_thread": key}) or took
        woke = (kind in cycle.TELLS and not by_cat_alone(reply.event.asked_by)
                and self.wakes("an event", f"{CYCLE}:{reply.event.id}"))
        return bool(took or woke)

    def _following(self, number: int) -> list[str]:
        try:
            kept = json.loads(self.store.fact(FOLLOWING) or "{}")
        except ValueError:
            return []
        return [key for key in (kept.get(str(number)) or []) if isinstance(key, str)] if isinstance(kept, dict) else []

    def _follows(self, key: str, numbers: Sequence[int]) -> None:
        """A thread in which cat spoke of some requests hears of each when
        something happens to it. cat told a person "I'll bring back the
        source" of a check that was already out for another thread, and
        nothing would have brought it back to them (2026-12-24)."""
        if not numbers:
            return
        with self._guard:
            try:
                kept = json.loads(self.store.fact(FOLLOWING) or "{}")
            except ValueError:
                kept = {}
            kept = kept if isinstance(kept, dict) else {}
            for number in numbers:
                held = [one for one in kept.pop(str(number), []) if one != key]
                kept[str(number)] = [*held, key][-FOLLOWING_EACH:]
            self.store.note(FOLLOWING, json.dumps(dict(list(kept.items())[-FOLLOWING_KEPT:])))

    def _the_work(self) -> dict[str, Any]:
        """The whole of the work as it stands, as data, for a turn in a
        thread that a person asked about it (`tools.read_the_work`). The
        turn that was asked answers, in its own words."""
        intent = self.documents.get("INTENT")
        made = cycle.prepare(self.client, self.ledger.partition("/")[0], self.now(), self._state(),
                             intent=getattr(intent, "text", None), whatever_the_mode=True,
                             spending_path=self.spending_path, report_every_s=self.report_every_s,
                             for_a_person=True)
        made.drafts = self._drafts()
        return cycle.standing(made, self.now(), f"https://github.com/{self.ledger}/issues")

    def wakes(self, why: str, key: str | None = None) -> bool:
        """Put a cycle of autonomous mode in the queue. It is handled after
        people's messages, and does nothing unless the mode is autonomous."""
        if self._mode not in ("autonomous", "meeting"):
            return False
        at = self.now()
        return self.store.put(key or f"{CYCLE}:{why}:{at.isoformat()}", CYCLE, False, {"why": why, "at": at.isoformat()})

    def ticks(self) -> bool:
        """On the clock: in autonomous mode, wake for a cycle when none has
        run for a while. The mode is cat's own and is read from its store,
        not asked of anything."""
        now = self.now()
        looked = self.store.fact("cycle-looked")
        every = self.cycle_every_s if self._mode is not None else 60
        if looked and (now - datetime.fromisoformat(looked)).total_seconds() < every:
            return False
        self.store.note("cycle-looked", now.isoformat())
        self._releases(now)
        journal.forget(self.store, now)
        self._mode = self._state().mode
        self._indexes()
        self._delivers()
        self._shows_activity(now)
        last = self.store.fact("cycle-at")
        if last and (now - datetime.fromisoformat(last)).total_seconds() < self.cycle_every_s:
            return False
        return self.wakes("the clock")

    def _shows_activity(self, now: datetime) -> None:
        """Write the page of what cat has been doing, and its data, where
        the installation keeps one: the ledger's records as cat's kept
        picture has them, and cat's own log. Read-only for whoever opens it,
        and nothing of cat's reads it back. It is left for the next look
        when a cycle is reading the ledger: two readings at once would each
        read what the other had."""
        if self.activity_dir is None or (
                self._activity_at is not None and (now - self._activity_at).total_seconds() < ACTIVITY_EVERY_S):
            return
        lock = self._lock(CYCLE)
        if not lock.acquire(blocking=False):
            return
        try:
            self._activity_at = now
            views = self.client.records(now - timedelta(days=activity_of.LEDGER_DAYS), now=now)
            lines = activity_of.lines_of(self.log.kept_in(), now - timedelta(days=activity_of.LOG_DAYS))
            activity_of.write(Path(self.activity_dir), activity_of.whole(
                views, lines, now=now, zone=self.zone, ledger=self.ledger, cat=self.account, state=self._state()))
        except Exception as err:  # noqa: BLE001 -- a page that was not written is written at the next look
            self.log.write("activity not shown", error_class=type(err).__name__)
        finally:
            lock.release()

    def _near(self, about: str, most: int) -> list[dict[str, Any]]:
        """The records nearest a question, from the index as it stands. The
        question itself is embedded by the same deployment the index was."""
        if self.index is None:
            return []
        vector = self.model.vectors([about])
        if not vector:
            return []
        return [{"number": one.number, "address": f"https://github.com/{self.ledger}/issues/{one.number}",
                 "title": one.title, "state": one.state or None, "nearness": one.nearness}
                for one in index_of.search(self.index, vector[0], most=most, kind="record")]

    def _reads_a_page(self, how: str, address: str) -> dict[str, Any] | None:
        """A page, from the corpus or from the open web.

        A page the corpus holds is served from the corpus whichever tool
        asked: the mirror exists because the page cannot be fetched or
        should not be, and a live read would make it pointless.
        """
        held = pages_of.of_the_corpus(address, self.corpus.files)
        if held is not None:
            return {"address": held.address, "from": held.from_where, "text": held.text}
        if how == "corpus":
            return None
        read = pages_of.live(address)
        return {"address": read.address, "from": read.from_where, "text": read.text,
                "note": "Read live and kept nowhere. What the group's corpus holds is the group's to decide."}

    def _of_the_tasks(self, how: str, given: dict[str, Any]) -> dict[str, Any]:
        """Things to come back to, made, listed or called off. Never said
        from here: a tool makes a task and the ticker delivers it, so that
        one cannot be delivered twice."""
        held = self.client.tasks(self.account)
        if how == "list":
            return {"waiting": [{"number": number, "says": one.says,
                                 "due_at": tasks_of.stamp(one.due_at) if one.due_at else None,
                                 "when_files": one.about_person or None,
                                 "asked_by": one.asked_by.person}
                                for number, one in held if one.delivered_at is None],
                    "note": "Closing a task's issue calls it off, with or without cat."}
        if how == "cancel":
            number = int(given["number"])
            if not any(number == one for one, _ in held):
                raise tools.Refused("not-a-task", note="That issue is not a task of mine that is still waiting.")
            self.client.ledger.close(number)
            return {"number": number, "called_off": True}

        person = given["person"]
        if tasks_of.how_many(held, person["person"]) >= tasks_of.MOST_A_PERSON:
            raise tools.Refused("too-many-waiting", most=tasks_of.MOST_A_PERSON)
        at = given.get("at") or ""
        due = None
        if at:
            try:
                due = datetime.fromisoformat(at)
            except ValueError:
                raise tools.Refused("not-a-time", note="Give the time with its date, as 2026-12-16T17:00:00Z.") from None
            if due.tzinfo is None:
                due = due.replace(tzinfo=UTC)
            if due <= self.now():
                raise tools.Refused("a-time-already-past", note="That time has gone. Name one still to come.")
        channel, thread = self._where_of(person["message"])
        record = tasks_of.record(ledger=self.ledger, at=self.now(),
                                 kind="time" if due is not None else "person-record",
                                 channel=channel, thread=thread, asked_by=person,
                                 says=given["says"], due_at=due,
                                 about_person=given.get("when_files") or "")
        said = (f"{person['person']} asked cat to come back to this: {given['says']}\n\n"
                + ("Due " + tasks_of.stamp(due) + "." if due is not None
                   else f"When the next new record of the ledger names {given.get('when_files')}."))
        number = self.client.open_task(f"To come back to: {given['says']}"[:120], said, record)
        return {"number": number, "address": f"https://github.com/{self.ledger}/issues/{number}",
                "kept": True, "note": "Say only that you have kept it. The message comes when it is due."}

    def _where_of(self, message: str) -> tuple[str, str]:
        """The channel and thread a person's message was in, from its own
        address. cat keeps no table of who spoke to it: the ledger is the
        menu, and a message's address is on the record."""
        part = message.rstrip("/").rpartition("/archives/")[2]
        channel, _, rest = part.partition("/")
        thread = ""
        if "thread_ts=" in rest:
            thread = rest.partition("thread_ts=")[2].partition("&")[0]
        elif rest.startswith("p") and rest[1:].split("?")[0].isdigit():
            digits = rest[1:].split("?")[0]
            thread = f"{digits[:-6]}.{digits[-6:]}"
        return channel or self.channel, thread

    def _of_the_corpus(self, how: str, about: str, most: int) -> Any:
        """The group's corpus, asked one of three ways. Passages by meaning
        go through the same index the records do, so one deployment's
        vectors answer both and a group with no deployment still has `grep`
        and what the corpus holds."""
        if how == "describe":
            return corpus_of.described(self.corpus)
        if how == "grep":
            return corpus_of.grep(self.corpus, about)
        if self.index is None:
            return []
        vector = self.model.vectors([about])
        if not vector:
            return []
        parts = corpus_of.passages(self.corpus)
        return [{"source": one.title, "standing": one.state, "nearness": one.nearness,
                 "text": parts[one.id][0][:1500] if one.id in parts else ""}
                for one in index_of.search(self.index, vector[0], most=most, kind="corpus")]

    def _delivers(self) -> None:
        """Say what is due, in the thread the person asked in.

        Only here. A tool makes a task and never says its message, so a task
        cannot be delivered twice — once by the tool and once by the clock.
        The record is written again as said and the issue closed before
        anything is posted, because a task said twice is worse than one said
        late.
        """
        if not self.tasks:
            return
        try:
            held = self.client.tasks(self.account)
        except Exception as err:  # noqa: BLE001 -- the next look tries again
            self.log.write("tasks not read", error_class=type(err).__name__)
            return
        if not held:
            return
        now = self.now()
        filed: dict[int, tuple[str, datetime]] = {}
        if any(tasks_of._value(one.task_kind) == "person-record" for _, one in held):
            for number, view in self.client.records(now - timedelta(days=TASK_DAYS)).items():
                who = getattr(view.filed_by, "person", "") or ""
                when = view.issue.created_at
                if who and when:
                    filed[number] = (who, datetime.fromisoformat(str(when)))
        for one in tasks_of.due(held, now=now, filed=filed):
            try:
                self.client.task_done(one.number, tasks_of.delivered(one.task, at=now))
            except Exception as err:  # noqa: BLE001 -- not said unless it is written as said
                self.log.write("task not closed", task=one.number, error_class=type(err).__name__)
                continue
            address = f"https://github.com/{self.ledger}/issues/{one.record}" if one.record else ""
            self.slack.post(one.task.channel, one.task.thread or None,
                            tasks_of.words(one, address=f"#{one.record}" if one.record else ""))
            self.log.write("task said", task=one.number, kind=tasks_of._value(one.task.task_kind),
                           record=one.record, address=address or None)

    def _reads_the_corpus(self) -> None:
        """Read the group's corpus again, each source at the commit its
        repository is at now. A source that cannot be read is said and the
        others are read: half a corpus is better than none, as long as cat
        knows which half it has."""
        if not self.corpus.sources:
            return
        ledger = self.client.ledger
        try:
            made = corpus_of.load(self.corpus.sources, files=ledger.files, read=ledger.read, head=ledger.head)
        except Exception as err:  # noqa: BLE001 -- the next look tries again
            self.log.write("corpus not read", error_class=type(err).__name__)
            return
        self.corpus = made
        self.log.write("corpus", files=len(made.files), sources=len(made.sources),
                       could_not_read=made.failed or None)

    def _indexes(self) -> None:
        """Bring the index of the records up to the ledger, on the clock.

        Only a record whose account has changed is embedded again, so a
        pass over a settled ledger costs nothing and a pass after a busy
        stretch costs a handful. Nothing waits on this: it runs where the
        clock already looks, and a search of an index that is behind says
        what it has rather than catching up first.
        """
        if self.index is None:
            return
        at = self.now()
        try:
            views = self.client.records(at - timedelta(days=INDEX_DAYS))
            records = {f"record:{number}": (index_of.text_of(view.issue.title, view.issue.body),
                                            view.issue.title, str(view.state or ""))
                       for number, view in views.items()}
            done = index_of.refresh(self.index, records, self.model.vectors, keep=self.index.write,
                                    kind="record")
            # The corpus is read again and indexed on the same look. Only a
            # passage whose text changed is embedded, so a corpus that has
            # not moved costs one read of its repositories and nothing else.
            self._reads_the_corpus()
            of_corpus = index_of.refresh(self.index, corpus_of.passages(self.corpus), self.model.vectors,
                                         keep=self.index.write, kind="corpus")
            done = index_of.Pass(embedded=done.embedded + of_corpus.embedded,
                                 unchanged=done.unchanged + of_corpus.unchanged,
                                 pruned=done.pruned + of_corpus.pruned,
                                 failed={**done.failed, **of_corpus.failed})
        except Exception as err:  # noqa: BLE001 -- the next look tries again
            self.log.write("index not brought up", error_class=type(err).__name__)
            return
        if done.embedded or done.pruned or done.failed:
            self.log.write("index", embedded=done.embedded, unchanged=done.unchanged,
                           pruned=done.pruned, failed=done.failed or None,
                           deployment=self.index.deployment)

    def starts(self, since: datetime) -> int:
        """On start: take up again what was being handled, and take in what
        the blackboard said while cat was not running. How many items."""
        again = self.store.recover() + self._kittens_lost()
        return again + sum(1 for number, reply in self.client.list_events(since) if self.learns(number, reply))

    def works(self) -> bool:
        """Handle the next item of the queue. False when there is none."""
        # A cycle begins only when no turn in a thread waits or is under
        # way: the thread an event belongs to hears of it first, and the
        # cycle then knows everything cat said there.
        item = self.store.take(CYCLE)
        if item is None:
            return False
        self.log.begin()
        try:
            if item.people:
                self._message(Message(**item.payload["message"]))
            elif "report_written" in item.payload and item.thread != CYCLE:
                self._report_returns(item)
            elif "kitten" in item.payload and item.thread != CYCLE:
                self._kitten_returns(item)
            elif item.thread == CYCLE:
                woken = self._operated(item) if "operate" in item.payload else item
                if woken is not None:
                    self._cycle(woken)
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
        # What is said in a channel cat is in is read and remembered, whether
        # or not it is for cat: a member of the group who reads everything
        # remembers it (kltm, 2026-12-23). Nothing of a direct message is kept.
        if not message.direct:
            journal.keep(self.store, at=self.now(), what=journal.SAID,
                         channel=message.channel, root=message.root, ts=message.ts, who=self._name(message.user),
                         text=self._words(message.text))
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
            self._catches_up(thread, message)
            self._recalls(thread)
            if not any(one.id == entry for one in thread.history):
                said = self._words(message.text)
                if message.files:
                    said += "\n[files attached to this message: " + ", ".join(message.files) + "]"
                thread.history.append(Entry(kind="person", id=entry, who=message.user, at=_at(message.ts),
                                            text=said.strip()))
            self._turn(thread, message, None)

    def _catches_up(self, thread: Thread, message: Message) -> None:
        """Before a turn in a thread, cat reads what was said in it that
        it was not given: what stood above the message that called it in,
        and what people said to each other past it since.

        cat is given a thread's messages only from the moment it is called
        into it, and then only those not addressed to someone else. Asked to
        "look at the above and start working on this", of a colleague's
        request that began the thread, it answered that it saw nothing above
        (2026-12-22). What it reads is this thread and nothing else of the
        channel, and it is kept with the thread as what those people said."""
        if not message.thread or message.thread == message.ts:
            return   # the top of a channel has no thread above it
        known = {one.id for one in thread.history}
        first = not thread.history
        try:
            before = self.slack.earlier(message.channel, message.root, message.ts)
        except Exception as err:  # noqa: BLE001 -- cat goes on with what it was given
            self.log.write("thread not read", error_class=type(err).__name__)
            return
        added = 0
        for one in before:
            entry = f"slack:{message.channel}:{one.ts}"
            mine = one.user == self.slack.own_id()
            if entry in known or (mine and not first):
                continue   # cat's own words in a thread it has kept are in it already
            said = tools.plain(gate.MENTION.sub(lambda to: "@" + self._name(to.group(1)), self._words(one.text)),
                               EARLIER_TEXT)
            if one.files:
                said += "\n[files attached to this message: " + ", ".join(file.name for file in one.files) + "]"
            made = Entry(kind="posted" if mine else "person", id=entry, who="" if mine else one.user,
                         at=_at(one.ts), text=said.strip())
            # Before the first thing a later moment began, so that a call
            # and what it returned are never parted.
            after = next((at for at, kept in enumerate(thread.history)
                          if kept.kind in ("person", "event", "kitten") and kept.at and kept.at > made.at),
                         len(thread.history))
            thread.history.insert(after, made)
            added += 1
        if added:
            self.log.write("thread read", messages=added)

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
        followed = str(item.payload.get("in_thread") or "")
        if followed:
            # Told in a thread that spoke of this request, other than the one it was asked in.
            there = self.store.thread(followed)
            if (place is not None and thread_key(*place) == followed) or not there.channel:
                return
            place = (there.channel, there.root)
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
            if kind == "run-cancelled" and reply.event.asked_by.account == self.account:
                return  # cat carried the stop in this thread, and said so there
            if kind in TOLD and reply.incident is not None and not followed:
                text = INCIDENT.format(number=number, incident=reply.incident.issue)
                self.slack.post(thread.channel, thread.root or None, text)
                thread.history.append(Entry(kind="posted", id=item.key, text=text, at=self.now().isoformat()))
                self.store.save(thread)
                self.log.write("told the thread", request=request, run_id=reply.run_id, event=kind)
                return
            self._recalls(thread)
            if not any(one.id == item.key for one in thread.history):
                thread.history.append(Entry(kind="event", id=item.key, at=self.now().isoformat(), text=json.dumps({
                    "request": number, "address": f"https://github.com/{self.ledger}/issues/{number}",
                    "title": view.issue.title, "event": kind, "run": reply.run_id,
                    "outcome": _value(reply.outcome), "cause": _value(reply.cause),
                    **({"the_blackboard_is_starting_it_again": True} if starts_again(view) else {}),
                    **({"why_you_are_told_of_it_here": "you spoke of this request in this thread while it was "
                                                       "out; it was asked for elsewhere"} if followed else {}),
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

    def _asked(self, made: dict[str, Any], by: str = "") -> None:
        """One line for each input cat writes on the ledger, under the
        request's own name: the same field the blackboard and a runner use,
        so that one piece of work is found in all three logs. `input_id` is
        what the blackboard's reply names as `answers`. `by` is the thread
        of the turn that wrote it, where a person's or an event's did."""
        self.log.write("asked", request={"repository": self.ledger, "number": made["request"]},
                       operation=made["operation"], input_id=made["input_id"])
        if isinstance(made.get("request"), int) and made["request"]:
            # What cat does on the ledger is the group's to read wherever it was asked for, a direct
            # message included: it is the act that is kept, and never what was said there.
            journal.keep(self.store, at=self.now(), what=journal.CAT_DID, place=journal.LEDGER,
                         text=f"{made['operation']} on request #{made['request']}", about=[made["request"]])
        if by and isinstance(made.get("request"), int) and made["request"]:
            at = self.now()
            self._hands = {number: (key, when) for number, (key, when) in self._hands.items()
                           if key in self._turning or (at - when).total_seconds() < 3600}
            self._hands[made["request"]] = (by, at)

    def _in_hand(self, number: int, since: datetime) -> str | None:
        """Why a cycle that read the ledger at `since` leaves a request
        alone: a turn of cat's in a thread is working on it now, or wrote to
        it after the cycle read it. None when it is the cycle's to take up.

        A cycle and a turn with a person run at the same time, and both are
        cat. On 2026-12-22 a person asked for work in a thread; the turn
        filed the request, and the filing woke a cycle, which wrote a Brief
        of its own for it while the turn was writing one from the
        conversation. The run was launched on the cycle's."""
        found = self._hands.get(number)
        if found is None:
            return None
        key, at = found
        began = self._turning.get(key)
        if began is not None and at >= began:
            return "a turn of yours in a thread with a person is working on this request now"
        if at >= since:
            return "a turn of yours in a thread with a person wrote to this request after this cycle read the ledger"
        return None

    def _turn(self, thread: Thread, message: Message | None, request: dict[str, Any] | None,
              run_id: str | None = None, answers: Message | None = None) -> None:
        """One turn in a thread. `message` is the person's message that
        began it, where one did; `answers` is the person's message it goes
        on answering where something else began it (`_asked_by`)."""
        ctx = tools.Context(client=self.client, slack=self.slack, thread=thread, account=self.account,
                            ledger=self.ledger, classes=tuple(self.classes), answered=self.answered, now=self.now,
                            message=message or answers, on_write=lambda made: self._asked(made, thread.key),
                            search=self.search, notebook=self.notebook,
                            drive=self.drive, drive_folder=self.drive_folder,
                            kit_repositories=self.kit_repositories,
                            search_index=self._near if self.index is not None else None,
                            corpus=self._of_the_corpus if self.corpus.sources else None,
                            tasks=self._of_the_tasks if self.tasks else None,
                            read_page=self._reads_a_page,
                            the_work=self._the_work, mode=self._state, on_mode=self.told_mode,
                            recall=lambda query: self._recall(thread, query))
        ctx.note, ctx.unnote = self._own_notes(thread)
        # What the turn is given is fixed here: the group may change a document while it runs.
        system_now, documents = self.system, dict(self.documents)
        # Whether cat is working by itself is said last, so that the rest is
        # the same text from turn to turn whatever the mode.
        system_now += right_now(self._state().mode, cycling=self._lock(CYCLE).locked())
        # And what cat has lately said, done, and read elsewhere: one mind, whichever call this is.
        system_now += self._lately(thread, about=[int(request["number"])] if request else ())
        self._turning[thread.key] = self.now()
        try:
            out = turn.run(thread, system_now, self.model, ctx, self.limits, names=self._name, zone=self.zone,
                           keep=lambda: self.store.save(thread),
                           say=lambda text: self.slack.post(thread.channel, thread.root or None, text),
                           more=self._kitten_tools, carried=self._carried(thread.key))
        finally:
            self._turning.pop(thread.key, None)
        self._carries(thread.key, out.carried)
        if out.text:
            self.slack.post(thread.channel, thread.root or None, out.text)
            thread.history.append(Entry(kind="cat", text=out.text, at=self.now().isoformat()))
            journal.keep(self.store, at=self.now(), what=journal.CAT_SAID, channel=thread.channel, root=thread.root,
                         text=out.text, about=[int(request["number"])] if request else ())
        elif message is not None:
            # cat read it and is not answering. This is what the reaction is
            # for (kltm, 2026-12-20: "the cat emoji may be better left for
            # places that cat should acknowledge that it has seen or read
            # something, but it is not expected to respond"); a turn that
            # answers has its answer, and one that is working says so itself.
            self._seen(message)
        self.store.save(thread)
        self.log.write("turn", request=request, run_id=run_id,
                       started_by="a person" if message is not None else "an event",
                       said="something" if out.text else "nothing", reason=out.silent, stopped=out.stopped,
                       model_said=out.model_said or None,
                       steps=out.steps, seconds=out.seconds, asides=out.asides,
                       tokens_in=out.tokens_in, tokens_out=out.tokens_out, tokens_cached=out.tokens_cached,
                       read=ctx.reads, wrote=ctx.writes,
                       context={name: one.version for name, one in documents.items()})
        self._remembers(thread, request, ctx, out.text, asked=message is not None)
        # cat's own cycles take up what it said here that it would. Events
        # on the ledger wake a cycle; a conversation is none, and a cat that
        # was resting told a person "I've kept it for my next autonomous
        # cycle" and then had no cycle for nineteen hours (2026-12-23).
        if ((out.text or ctx.writes) and self._state().mode == "autonomous"
                and journal.place_of(self.store, thread.channel) is not None):
            self.wakes("a turn in a thread")

    # ------------------------------------------------------------------
    # One mind: what a thread and a cycle each know of the other
    # ------------------------------------------------------------------

    def _notes(self, name: str) -> list[dict[str, Any]]:
        try:
            kept = json.loads(self.store.fact(name) or "[]")
        except ValueError:
            return []
        return [one for one in kept if isinstance(one, dict)] if isinstance(kept, list) else []

    def _remembers(self, thread: Thread, request: dict[str, Any] | None, ctx: tools.Context, said: str,
                   asked: bool) -> None:
        """Keep what a turn in a thread said and wrote, for cat's next cycle.

        A cycle knew nothing of what cat had told a person, and a thread
        nothing of what a cycle had done. On 2026-12-22 a result came back:
        in the thread cat asked whether to start a follow-up, and seconds
        later a cycle started one (kltm: "cat should have unitary mind,
        no?"). Nothing said in a direct message is kept: it was said to one
        person, and a cycle's work is the whole group's to read."""
        wrote = [{"request": one["request"], "operation": one["operation"]} for one in ctx.writes
                 if isinstance(one.get("request"), int) and one["request"]]
        if not (said or wrote) or thread.channel.startswith("D") or (ctx.message is not None and ctx.message.direct):
            return
        about = {one["request"] for one in wrote} | ({int(request["number"])} if request else set())
        about |= {named for one in ctx.reads for key in ("request", "result", "whole")
                  if isinstance(named := one.get(key), int)}
        self._follows(thread.key, sorted(about))
        # Where it was said, by a name a cycle can give back: a request a
        # cycle files to do what cat said there it would do carries that
        # place, so that its result returns to the person in that thread.
        answered = ctx.message or self._asked_by(thread)
        note = {"at": self.now().isoformat(), "thread": thread.key, "handle": "said-" + uuid.uuid4().hex[:6],
                "asked_in": self.slack.link(thread.channel, answered.ts if answered is not None else thread.root),
                "after": "a person's message" if asked else "something that happened on the ledger",
                "about_requests": sorted(about), "you_said": tools.plain(said, 1200) or None,
                "you_wrote": wrote or None}
        with self._guard:
            self.store.note(SAID, json.dumps([*self._notes(SAID), note][-SAID_KEPT:]))

    def _said_since(self, last: str | None) -> list[dict[str, Any]]:
        """What cat said and wrote in threads since a cycle last ran, as a cycle is shown it."""
        return [{name: value for name, value in one.items()
                 if name not in ("thread", "asked_in") and value is not None}
                for one in self._notes(SAID) if not last or str(one.get("at") or "") > last][-SAID_SHOWN:]

    def _said_in(self, handle: str) -> str | None:
        """The message of a person's that cat was answering when it said
        something in a thread, by the name a cycle was shown for it."""
        return next((str(one["asked_in"]) for one in reversed(self._notes(SAID))
                     if one.get("handle") == handle and one.get("asked_in")), None)

    def _did(self, made: cycle.Prepared, record: Mapping[str, Any], wrote: list[dict[str, Any]],
             summary: str) -> None:
        """Keep what a cycle did on each line of work that came from a
        thread, for cat's next turn in that thread (`_recalls`): the lines
        it gave its attention, with its reason, and what it wrote on them."""
        lines = {number: line for line in made.lines for number in line.members}
        touched: dict[int, dict[str, Any]] = {}
        for lead in record.get("leads") or []:
            if lead.get("chosen") and lead.get("line") in lines:
                touched.setdefault(lines[lead["line"]].root, {"did": []})["why"] = tools.plain(
                    str(lead.get("why") or ""), 400)
        for one in wrote:
            number = one.get("request")
            if not isinstance(number, int) or not number:
                continue
            line = lines.get(number)
            if line is None:
                # Filed in this cycle: it is of the line of what it came from.
                try:
                    came_from = lines_of.parents_of(self.client.read(number))
                except Exception:  # noqa: BLE001 -- the cycle's work stands; this thread hears of it later
                    came_from = []
                line = next((lines[parent] for parent in came_from if parent in lines), None)
            if line is not None:
                touched.setdefault(line.root, {"did": []})["did"].append(
                    {"request": number, "operation": one.get("operation")})
        at = self.now().isoformat()
        for root, what in touched.items():
            places = {self._place(view.issue) for member in lines[root].members
                      if (view := made.views.get(member)) is not None}
            note = {"at": at, "cycle": made.cycle, "on_the_line_that_starts_at": root,
                    "why_you_took_it_up": what.get("why") or None, "what_you_wrote": what["did"] or None,
                    "what_you_decided": tools.plain(summary, 1000)}
            for place in places - {None}:
                key = OWN + thread_key(*place)
                with self._guard:
                    self.store.note(key, json.dumps([*self._notes(key), note][-OWN_KEPT:]))

    def _recalls(self, thread: Thread) -> None:
        """Put in front of a turn in a thread what cat's cycles did on that
        thread's work since cat last took a turn there. It is kept in the
        thread as cat's own, and shown once."""
        notes = self._notes(OWN + thread.key)
        if not notes:
            return
        entry = f"own:{notes[-1].get('at')}"
        if not any(one.id == entry for one in thread.history):
            shown = [{name: value for name, value in one.items() if value is not None} for one in notes]
            thread.history.append(Entry(kind="own", id=entry, at=self.now().isoformat(), text=json.dumps(shown)))
            self.store.save(thread)
        with self._guard:
            kept = [one for one in self._notes(OWN + thread.key) if one not in notes]
            self.store.note(OWN + thread.key, json.dumps(kept))

    # ------------------------------------------------------------------
    # cat's own kittens
    # ------------------------------------------------------------------

    def _kitten_context(self) -> tools.Context:
        """What a kitten's tools work with: cat's ways of reading, and a
        thread of its own that is kept nowhere. Only the tools that read are
        ever given to one (`kittens.LOOKS`)."""
        return tools.Context(client=self.client, slack=self.slack, thread=Thread(key="kitten", channel="", root=""),
                             account=self.account, ledger=self.ledger, classes=(), answered=self.answered,
                             now=self.now, on_write=self._asked, search=self.search,
                             kit_repositories=self.kit_repositories, alone=True, mode=self._state,
                             drive=self.drive,
                             search_index=self._near if self.index is not None else None,
                             corpus=self._of_the_corpus if self.corpus.sources else None,
                             read_page=self._reads_a_page)

    def _carried(self, key: str) -> dict[str, Any]:
        """What the kittens' middleware kept at the end of this thread's
        last turn: the tasks that are out. The thread is cat's, so cat
        carries it from turn to turn."""
        if self.kittens is None:
            return {}
        try:
            kept = json.loads(self.store.fact(f"kittens:{key}") or "{}")
        except ValueError:
            return {}
        return kept if isinstance(kept, dict) else {}

    def _carries(self, key: str, carried: Mapping[str, Any]) -> None:
        if self.kittens is None or not carried:
            return
        self.store.note(f"kittens:{key}", json.dumps(carried, default=str))
        for task in carried.get("async_tasks") or {}:
            if not self.store.fact(f"kitten:{task}"):
                self.store.note(f"kitten:{task}", key)

    def _kitten_out(self, task: str, what: str) -> None:
        """A kitten was given a task. What is out is kept, so that a start
        of this service can say what the stop before it lost."""
        self.store.note(f"{KITTEN_OUT}{task}", tools.plain(what, 2000) or "a lookup")

    def _kittens_lost(self) -> int:
        """On start: the kittens that were out when this service stopped
        are gone with it, and a kitten's answer is the only thing that
        brings cat back to the thread that asked. Each is told to its
        thread as a lookup that did not finish, so that cat does the
        reading or starts it again, and the person who asked is not left
        with a line saying cat was looking. How many."""
        lost = [name[len(KITTEN_OUT):] for name, what in self.store.facts(KITTEN_OUT).items() if what]
        for task in lost:
            self._kitten_back(task, "lost", "it was out when my service was restarted, and was lost with it",
                              waits=False)
        if lost:
            self.log.write("kittens lost", tasks=len(lost))
        return len(lost)

    def _kitten_back(self, task: str, status: str, answer: str, *, waits: bool = True) -> None:
        """A kitten has finished. Its answer goes to the thread that
        started it, as an item of that thread's own, so that cat takes a
        turn on it there. Called from the kitten's own thread."""
        self.store.note(f"{KITTEN_OUT}{task}", "")
        key = None
        for _ in range(40 if waits else 1):
            # The turn that started it notes where it was started as its
            # round of tools ends, which a quick kitten can beat.
            key = self.store.fact(f"kitten:{task}")
            if key:
                break
            threading.Event().wait(0.25)
        if not key:
            self.log.write("kitten left alone", task=task, reason="no thread")
            return
        if key == CYCLE:
            with self._lock(CYCLE):
                thread = self.store.thread(CYCLE, "", "")
                thread.history.append(Entry(kind="kitten", id=f"kitten:{task}:{status}", at=self.now().isoformat(),
                                            text=json.dumps(_found(task, status, answer))))
                self.store.save(thread)
            self.wakes("a kitten", f"{CYCLE}:kitten:{task}:{status}")
            return
        self.store.put(f"kitten:{task}:{status}", key, False, {"kitten": task, "status": status, "answer": answer})

    def _kitten_returns(self, item: Item) -> None:
        """cat's turn on what a kitten found, in the thread that asked."""
        with self._lock(item.thread):
            thread = self.store.thread(item.thread)
            if _answered(thread, item.key):
                return
            self._recalls(thread)
            if not any(one.id == item.key for one in thread.history):
                thread.history.append(Entry(kind="kitten", id=item.key, at=self.now().isoformat(), text=json.dumps(
                    _found(item.payload["kitten"], item.payload.get("status", ""), item.payload.get("answer", "")))))
            # The lookup was a part of answering a person, and this turn goes on answering them.
            self._turn(thread, None, None, answers=self._asked_by(thread))

    def _asked_by(self, thread: Thread) -> Message | None:
        """The person's message that a turn in this thread goes on
        answering, where something else started the turn: the newest thing
        a person said there.

        A lookup's answer comes back as a turn nobody's message began. cat
        looked something up for a person who had said "please go ahead",
        found what to do, and was refused the filing of it as
        `no-person-asked`, twice (2026-12-23). A person's go-ahead is for
        the work and does not end with the turn it was said in."""
        for one in reversed(thread.history):
            if one.kind == "person" and one.who and one.id.startswith("slack:"):
                ts = one.id.rsplit(":", 1)[1]
                return Message(channel=thread.channel, ts=ts, user=one.who, text=one.text,
                               thread="" if ts == thread.root else thread.root,
                               direct=journal.place_of(self.store, thread.channel) is None)
        return None

    # ------------------------------------------------------------------
    # A cycle of autonomous mode
    # ------------------------------------------------------------------

    def _cycle(self, item: Item) -> None:
        """One cycle: code prepares the state of the work, the model judges
        and acts within what cat is granted, and code writes the decision
        record. Nothing is posted anywhere. When a meeting is due, or is
        called, the cycle is the meeting's: nothing is started, the runs
        that are out are waited for, and the report is written."""
        woke_on, asked_at = str(item.payload.get("why") or "the clock"), str(item.payload.get("at") or "")
        organization = self.ledger.partition("/")[0]
        with self._lock(CYCLE):
            documents = dict(self.documents)
            intent = documents.get("INTENT")
            last = self.store.fact("cycle-at")
            if last and asked_at and last >= asked_at:
                return  # a cycle that began after this one was asked for has seen what it would see
            now = self.now()
            made = cycle.prepare(self.client, organization, now, self._state(),
                                 intent=getattr(intent, "text", None),
                                 since=datetime.fromisoformat(last) if last else None,
                                 spending_path=self.spending_path, report_every_s=self.report_every_s)
            made.drafts = self._drafts()
            self._mode = made.mode
            # The picture of the ledger is kept between readings, and every
            # so often all of it is read to see that it has not drifted. A
            # record found changed under an unchanged stamp is a fault.
            reading = getattr(self.client, "picture", None) or {}
            if reading.get("differed"):
                self.log.write("picture differed", records=reading["differed"])
            if made.mode == "meeting" and made.began is not None:
                self.store.note("cycle-at", now.isoformat())
                self._meeting(made, item, documents)
                return
            if made.mode != "autonomous" or made.began is None:
                self.log.write("cycle left alone", reason=f"mode {made.mode}")
                return
            grant = made.granted.record
            if grant is None:
                self.log.write("cycle left alone", reason=made.granted.check)
                return
            # The host's keeper of the spending says to stop, or has stopped
            # saying: cat starts nothing by itself, and a cycle that cannot
            # start anything is not worth the model call it would cost. What
            # people ask for is handled as always, elsewhere.
            if not made.spending.ok:
                self._spending_changed(made.spending)
                self.log.write("cycle left alone", reason=made.spending.check)
                return
            self._spending_changed(made.spending)
            # A report somebody is still owed, because another person lifted
            # the hold before it was written. It is written first and ends
            # nothing: the hold is already lifted and the work goes on at the
            # next cycle. Anybody may say carry on; only the person who
            # called the meeting may wave the report off (kltm, 2026-12-20).
            owed = self._state()
            if owed.owed_to:
                self.store.note("cycle-at", now.isoformat())
                self._report("status", made, item, documents, None,
                             owed=(owed.owed_to, owed.by or "somebody else"))
                return
            # What code notices about the work is shown to cat, which decides
            # what it means; it does not end the stretch here. The one thing
            # that still does is a bound on cat's own repetition, and it
            # counts cat's judgements rather than making one.
            seen = cycle.noticed(made, self.store.waiting())
            if cycle.must_report(made) is not None:
                # Cycle after cycle cat found nothing to take up. That is
                # said once, in a line, and cat rests: it is not a report.
                self.store.note("cycle-at", now.isoformat())
                self._rests(made)
                return
            quiet = not made.events and woke_on == "the clock"
            if quiet and made.resting:
                # cat said it has nothing to take up. The clock alone does
                # not ask it again; an event or a person does.
                self.log.write("cycle left alone", reason="resting")
                return
            if quiet and last and (now - datetime.fromisoformat(last)).total_seconds() < self.quiet_every_s:
                self.log.write("cycle left alone", reason="nothing new")
                return
            self.store.note("cycle-at", now.isoformat())
            thread = self.store.thread(CYCLE, "", "")
            if not any(one.id == item.key for one in thread.history):
                shown = cycle.shown(made, now, f"https://github.com/{self.ledger}/issues", seen)
                busy = sorted(number for number in self._hands if self._in_hand(number, now))
                said = self._said_since(last)
                shown = {"this_cycle_woke_on": cycle.woke(woke_on, str(item.payload.get("said") or ""),
                                                          str(item.payload.get("by") or "")),
                         **({"what_you_said_in_threads": {
                             "since_your_last_cycle": said,
                             "note": "Your own words to people in Slack, and what you wrote for them there. You "
                                     "are one mind: do what you said you would, and leave to a person's answer "
                                     "what you asked them to decide. When you file a request to do something you "
                                     "told a person there you would do, give that entry's handle as said_in: "
                                     "the result then comes back to them in that thread, where they asked."}}
                            if said else {}),
                         **({"in_hand_in_a_conversation": {
                             "requests": busy,
                             "note": "A turn of yours in a thread with a person is working on these right now, "
                                     "or has just written to them. They are that conversation's work: write "
                                     "nothing to them in this cycle."}} if busy else {}),
                         **shown}
                thread.history.append(Entry(kind="event", id=item.key, at=now.isoformat(),
                                            text=json.dumps(shown, default=str)))
            ctx = tools.Context(client=self.client, slack=self.slack, thread=thread, account=self.account,
                                ledger=self.ledger, classes=tuple(name for name in self.classes if name in grant.classes),
                                answered=self.answered, now=self.now, on_write=self._asked, search=self.search,
                                kit_repositories=self.kit_repositories, alone=True, mode=self._state,
                                search_index=self._near if self.index is not None else None,
                                corpus=self._of_the_corpus if self.corpus.sources else None,
                                read_page=self._reads_a_page,
                                in_hand=lambda number: self._in_hand(number, now),
                                recall=lambda query: self._recall(None, query), said_in=self._said_in)
            ctx.note, ctx.unnote = self._own_notes(None)
            system_now = cycle_system(self._group, {name: what for name, what in self.classes.items()
                                                    if name in grant.classes},
                                      self._directive, documents, made.granted.text) + self._lately()
            out = turn.run(thread, system_now, self.model, ctx, CYCLE_LIMITS,
                           names=self._name, zone=self.zone, keep=lambda: self.store.save(thread),
                           more=self._kitten_tools, carried=self._carried(CYCLE))
            self._carries(CYCLE, out.carried)
            decided = ctx.decided or {}
            summary = str(decided.get("summary") or out.text or
                          f"The cycle ended with no decision of the model's ({out.stopped or 'it said nothing'}).")
            read = [named for one in ctx.reads for key in ("request", "result", "whole")
                    if isinstance(named := one.get(key), int)]
            after = cycle.redrawn(self.client, made, ctx.writes) if ctx.writes else made.drawn
            record = cycle.decision(made, self.now(), woke_on=woke_on, leads=decided.get("leads"), summary=summary,
                                    read=read, wrote=ctx.writes, drawn=after,
                                    intent_version=getattr(intent, "version", "") or "")
            thread.history.append(Entry(kind="cat", text=summary, at=self.now().isoformat()))
            self.store.save(thread)
            journal.keep(self.store, at=self.now(), what=journal.CAT_DECIDED, place=journal.LEDGER, text=summary,
                         about=[*read, *(one["request"] for one in ctx.writes if isinstance(one.get("request"), int))])
            # The cycle's own record is cat's to keep: a stretch has none on
            # the ledger. What goes there is the reason it chose each line,
            # on the first record of that line, where a reader of the work
            # finds it.
            self._keep(made, record, wrote=bool(ctx.writes))
            recorded = 0
            for lead in record.get("leads") or []:
                if not lead.get("chosen") or not str(lead.get("why") or "").strip():
                    continue
                try:
                    written = self.client.record_choice(int(lead["line"]), made.cycle, lead,
                                                        cycle.choice_words(lead, made.cycle))
                    self._asked({"request": int(lead["line"]), "operation": "record_choice",
                                 "input_id": written.node_id})
                    answer = self.answered(int(lead["line"]), written.node_id)
                    recorded += int(answer is not None and bool(answer[1].enacted))
                except Exception as err:  # noqa: BLE001 -- the cycle's work stands; the account goes without it
                    self.log.write("choice not recorded", line=lead.get("line"),
                                   error_class=type(err).__name__)
            self.log.write("cycle", cycle=made.cycle, started_by=woke_on, stopped=out.stopped, steps=out.steps,
                           model_said=out.model_said or None,
                           seconds=out.seconds, picture=reading or None,
                           tokens_in=out.tokens_in, tokens_out=out.tokens_out, tokens_cached=out.tokens_cached,
                           read=ctx.reads, wrote=ctx.writes,
                           decided=bool(ctx.decided), recorded=recorded, decision=record,
                           context={name: one.version for name, one in documents.items()},
                           resources=made.granted.version)
            self._did(made, record, ctx.writes, summary)
            asked = ctx.meeting or {}
            if asked.get("reason") in cycle.CATS_REASONS or asked.get("reason") in cycle.REASONS:
                # The model asked for a meeting at the end of its cycle. It is
                # called and reported here, not left to a later wake: calling
                # one writes nothing to the ledger now, so there is no event
                # to bring cat back, and a wake asked for inside the cycle
                # that is already running would be taken as one it has seen.
                made.drawn = after
                left = self._call_meeting(
                    made, asked["reason"], str(asked.get("why") or ""), wait=bool(asked.get("wait")),
                    own=asked["reason"] not in cycle.CATS_REASONS
                    and not any(one.get("noticed") == asked["reason"] for one in seen))
                if left is not None:
                    self._meeting(made, item, documents, reason=asked["reason"], why=left)

    def _state(self) -> mode_of.State:
        """cat's own state: whether it works by itself, and what the stretch
        under way holds. Nothing on the ledger says any of it."""
        return mode_of.read(self.store)

    def _operated(self, item: Item) -> Item | None:
        """What the installation's operator asked of cat on its host
        (`cat-cat operate`), which reaches cat as an item of the cycle's own
        so that it is taken between two cycles and never during one.

        cat's own state is changed by a person telling cat in a thread, and
        that was the only way: whoever runs the installation, with the host
        in hand and no Slack, could do nothing for a cat that was stuck but
        edit its store (kltm, 2026-12-22: "operations should always be able
        to unjam or fix state"). The operator's acts are the ones a person
        has, by the same rules of `mode`, with a cycle woken after.

        The item to run a cycle on, or None where there is none to run."""
        asked = item.payload
        what, by = str(asked.get("operate") or ""), str(asked.get("by") or "the operator")
        said = tools.plain(str(asked.get("said") or ""), 2000)
        now = self.now()
        state = self._state()
        was, resting = state.mode, state.resting
        if what == "mode" and asked.get("mode") in mode_of.SETTABLE:
            state = self._keep_state(mode_of.set_mode(state, str(asked["mode"]), at=now, by=by, said=said))
        elif what == "carry-on":
            state = self._keep_state(mode_of.carry_on(state, at=now, by=by, said=said))
        elif what == "forget":
            # What cat keeps of what was said in its channels is the operator's to clear, as any of its
            # state is: for one channel, or for all of them.
            gone = self.store.unremember_all(str(asked.get("channel") or "") or None)
            self.log.write("operated", what=what, by=by, done=True, forgot=gone, one_channel=bool(asked.get("channel")))
            return None
        elif what != "wake":
            self.log.write("operated", what=what, by=by, done=False, reason="not known")
            return None
        self._mode = state.mode
        self.log.write("operated", what=what, by=by, done=True, was=was, now=state.mode, resting=resting,
                       said=bool(said))
        if what in ("mode", "carry-on") and (state.mode != was or what == "carry-on"):
            with self._lock(CYCLE):
                self._says({"the_operator_of_this_installation_acted_on_your_host": {
                    "who": by, "what_they_did": (f"set your mode to `{state.mode}`" if what == "mode"
                                                 else "told you to carry on"),
                    "they_said": said or None, "your_mode_now": state.mode, "it_was": was,
                    "where": "on your host, where none of the group's people saw it happen"}})
        if state.mode != "autonomous":
            return None
        return Item(id=item.id, key=item.key, thread=CYCLE, people=False,
                    payload={"why": "operations", "at": now.isoformat(), "by": by,
                             **({"said": said} if what == "wake" and said else {})})

    def _releases(self, now: datetime) -> None:
        """Release a hold an earlier release made (`mode.released`), and
        wake for a cycle, which is shown what released it."""
        state = mode_of.released(self._state(), at=now)
        if state is None:
            return
        self._keep_state(state)
        self.log.write("mode", was="awaiting-clearance", now=state.mode, by="a release")
        # A cycle now, and not at the clock's next quiet look: cat said what
        # it would do next, and it has waited long enough to do it.
        self.wakes("a release")

    def _rests(self, made: cycle.Prepared) -> None:
        """cat has nothing to take up, and rests. Nothing is written on the
        ledger and nothing is held. Whether the group's channel hears of it
        is cat's to judge: it is told that it rests, once."""
        state = mode_of.rests(self._state())
        if not state.resting:
            return
        self._keep_state(state)
        self._says({"you_are_resting_now": {
            "why": "cycle after cycle you found nothing to take up",
            "cycles_with_nothing_to_take_up": made.idle, "nothing_is_held_up": True,
            "what_starts_you_again": "a result, a request, or a person's word on what is next",
            "no_report_is_written_for_this": True}})
        self.log.write("resting", cycle=made.cycle, idle=made.idle)

    def told_mode(self, state: mode_of.State) -> None:
        """A person changed cat's own state in a thread: it is kept, said in
        the log, and, where a stretch begins, a cycle is put in the queue so
        cat does not wait for the clock to start working."""
        was = self._mode
        self._keep_state(state)
        self.log.write("mode", was=was, now=state.mode, by="a person")
        if state.mode == "autonomous":
            self.wakes("a person")

    def _keep_state(self, state: mode_of.State) -> mode_of.State:
        """Write cat's own state, and hold the mode it says."""
        mode_of.keep(self.store, state)
        self._mode = state.mode
        return state

    def _keep(self, made: cycle.Prepared, record: Mapping[str, Any], *, wrote: bool = True) -> None:
        """Keep what this cycle decided, under the stretch it belongs to. A
        stretch that has begun again starts the record again with it.

        `wrote` is whether the cycle started or wrote anything. A cycle's
        own reckoning of why it did nothing is the model's and stays in the
        summary; that it did nothing is what the next cycles reckon with."""
        state = self._state()
        if made.began is None or state.began != made.began:
            return
        self._keep_state(mode_of.cycle_ran(state, made.cycle, str(record.get("summary") or ""), wrote=wrote))

    def _drafts(self) -> list[dict[str, Any]]:
        """cat's own draft kits, which a report lists for a person to promote."""
        if self.notebook is None:
            return []
        from catcore.blackboard import kits as kept

        try:
            return kept.find(self.client.ledger, [f"{self.ledger.partition('/')[0]}/{NOTEBOOK}"])
        except Exception as err:  # noqa: BLE001 -- a report without them is better than none
            self.log.write("drafts not read", error_class=type(err).__name__)
            return []

    def _spending_changed(self, allowed: spending.Allowed) -> None:
        """cat is told when the host's keeper of the spending starts or
        stops allowing what cat begins by itself, and says of it what it
        judges the group needs. Once per change, never per cycle, and never
        with an amount."""
        if not allowed.watched:
            return
        was = self.store.fact("spending")
        now = allowed.check if not allowed.ok else "ok"
        if was == now:
            return
        self.store.note("spending", now)
        if was is None:
            return   # the first reading is not news
        self._says({"what_this_installation_may_spend": {
            "the_keeper_of_the_budget_on_your_host_says": "stop" if not allowed.ok else "spending is allowed again",
            "so": ("you start nothing by yourself until it says otherwise" if not allowed.ok else
                   "you start work by yourself once more, within what RESOURCES grants"),
            "what_people_ask_of_you": "goes on as always", "the_keeper_said": allowed.said or None,
            "this_is_not_yours_to_put_right": True if not allowed.ok else None}})

    def _call_meeting(self, made: cycle.Prepared, reason: str, why: str, wait: bool = False,
                      own: bool = False) -> str | None:
        """cat's own call for a report, with its reason from the fixed list.
        It holds cat only with `wait`, where cat said it cannot go on
        without a person's answer.
        Calling one is a change of cat's own state, which nothing else needs
        to know: it is kept by cat and said in the group's channel, where
        the people who do need to know are.

        None when no stretch was under way to call a meeting of. Otherwise
        what cat said of its reason that still has to reach the thread:
        empty where this said it, because there is a wait to explain.

        `own`: cat named one of the things code looks for, and code did not
        see it this cycle. Code's sentence for that reason is then not true
        as far as anything knows, and cat's own words are what is said. On
        2026-12-22 cat reported an incident under `waiting-on-people`, and
        the report opened by saying that every warm line a person started
        waited on that person's go-ahead, which none did."""
        state = mode_of.call_meeting(self._state(), at=self.now(), reason=reason, wait=wait,
                                     why=tools.plain(why, 600) if own else "")
        if state.mode != "meeting":
            self.log.write("meeting not called", reason=f"mode {state.mode}")
            return None
        self._keep_state(state)
        made.mode, made.reason = "meeting", reason
        # Only a report that holds waits for the runs that are out. One that
        # holds nothing up is written now and says what is still running.
        out = made.drawn.out if self._after(made, state) == "holds" else 0
        # Said only when there is a wait to explain. With no run out the
        # report is written in this same pass, and announcing the meeting
        # first made two messages of procedure around one of substance
        # (kltm, 2026-12-20, reading a channel that was almost all of them).
        if out:
            self._says({"you_called_a_meeting": {
                "your_reason": cycle.because(reason, state.why), "in_your_own_words": tools.plain(why, 600) or None,
                "runs_of_yours_still_out": out, "your_report_is_written_when_they_are_back": True,
                "until_then": "you start nothing more by yourself",
                "what_people_ask_of_you": "goes on as always"}})
        self.log.write("meeting called", reason=reason, runs_out=out, said=bool(out))
        return "" if out else why

    @staticmethod
    def _most_unanswered(made: cycle.Prepared) -> int | None:
        """How many of cat's reports the group lets stand unanswered, where
        its RESOURCES says."""
        return getattr(made.granted.record, "reports_unanswered", None)

    def _after(self, made: cycle.Prepared, state: mode_of.State | None = None) -> str:
        """What follows the report about to be written (`mode.after_report`)."""
        return mode_of.after_report(state or self._state(), self._most_unanswered(made))

    def _meeting(self, made: cycle.Prepared, item: Item, documents: Mapping[str, Any], reason: str = "",
                 why: str = "") -> None:
        """A meeting is called: nothing is started, cat's own runs that are
        out are waited for, and then the report is written. `why` is what cat
        said of its own reason, where announcing the meeting did not say it."""
        if made.drawn.out and self._after(made) == "holds":
            self.log.write("meeting waits", runs_out=made.drawn.out)
            return
        self._report("meeting", made, item, documents, None, reason or made.reason, why=why)

    def _report(self, kind: str, made: cycle.Prepared, item: Item, documents: Mapping[str, Any],
                place: tuple[str, str] | None, reason: str = "",
                owed: tuple[str, str] | None = None, why: str = "") -> None:
        """A report: the model writes its sections from the records it
        reads, code adds what the records themselves say, and the whole
        becomes an issue cat opens for it.

        A report is an artifact cat creates (kltm, 2026-12-13). cat writes
        the body; the blackboard labels the issue and writes nothing in it.
        What the group's channel hears of it is cat's own words, written
        once the report is open and cat is told where it is and what
        follows it (`_says`)."""
        now = self.now()
        # Where a person asked for it, which is where it is told (`_report_returns`).
        asked_in = self._state().asked_in
        # cat's own words for its reason, where they stand in place of code's (`_call_meeting`).
        own = self._state().why if kind == "meeting" else ""
        after = self._after(made) if kind == "meeting" else ""
        address = f"https://github.com/{self.ledger}/issues"
        thread = self.store.thread(CYCLE, "", "")
        if not any(one.id == item.key for one in thread.history):
            thread.history.append(Entry(kind="event", id=item.key, at=now.isoformat(), text=json.dumps(
                cycle.report_shown(made, now, address, kind, after), default=str)))
        ctx = tools.Context(client=self.client, slack=self.slack, thread=thread, account=self.account,
                            ledger=self.ledger, classes=(), answered=self.answered, now=self.now,
                            on_write=self._asked, alone=True, reporting=True, mode=self._state,
                            recall=lambda query: self._recall(None, query))
        out = turn.run(thread, report_system(self._group, kind, self._directive, documents) + self._lately(),
                       self.model, ctx, CYCLE_LIMITS, names=self._name, zone=self.zone,
                       keep=lambda: self.store.save(thread))
        said = ctx.reported or {"found": out.text or
                                f"cat's own account was not written ({out.stopped or 'the model said nothing'})."}
        intent = documents.get("INTENT")
        text = cycle.report_text(made, self.now(), address, kind, said, reason,
                                 getattr(intent, "version", "") or "", after=after or "holds", why=own)
        short = tools.plain(str(said.get("in_short") or ""), 600)
        self.store.save(thread)
        number = None
        try:
            number = self.client.open_report(
                cycle.report_title(made, now, kind), text, ledger=self.ledger, at=now, report_kind=kind,
                began_at=made.began, cycles=made.cycles_so_far or None,
                meeting_reason=reason or None)
        except Exception as err:  # noqa: BLE001 -- said in the log; a meeting's report is tried again at the next cycle
            self.log.write("report not written", error_class=type(err).__name__)
        if kind == "meeting":
            # The stretch closes whether or not the issue was opened. What
            # follows is `after`: a hold, or another stretch at once.
            self._keep_state(mode_of.reported(self._state(), at=now, number=number,
                                              most_unanswered=self._most_unanswered(made)))
        elif owed is not None:
            # A report somebody was owed, written while the work goes on: it
            # ends nothing and holds nothing up.
            self._keep_state(mode_of.report_written(self._state(), number=number))
        if number is not None:
            wrote = {"it_is_at": f"{address}/{number}", "its_first_lines": short or None,
                     "why_it_was_written": cycle.because(reason, own or why) or None}
            if owed is not None:
                wrote |= {"it_was_owed_to": owed[0], "who_told_you_to_carry_on_before_it_was_written": owed[1],
                          "what_follows_it": "nothing is held up by it"}
            elif kind == "meeting":
                wrote |= {"what_follows_it": FOLLOWS.get(after, FOLLOWS["carries-on"])}
            if asked_in:
                # An answer goes where the question was put, and is given by
                # the turn that was asked: it holds the conversation, so it
                # knows what it has already said there.
                self.store.put(f"report-written:{number}", asked_in, False, {"report_written": wrote})
            else:
                self._says({"you_wrote_a_report": wrote}, place, listen=kind == "meeting")
        self.log.write("report", report=kind, recorded=number is not None, at=number, after=after or None,
                       stopped=out.stopped, model_said=out.model_said or None, steps=out.steps, seconds=out.seconds,
                       tokens_in=out.tokens_in, tokens_out=out.tokens_out, tokens_cached=out.tokens_cached,
                       read=ctx.reads,
                       wrote_its_own=bool(ctx.reported))

    def _report_returns(self, item: Item) -> None:
        """A report a person asked for in a thread is written, and that
        thread hears of it from cat's turn there, as it hears of a result.

        The report was said twice: at length by the turn that was asked,
        and again in the group's channel by a pass that had seen none of
        that conversation, because cat's state kept who had asked and not
        where (kltm, 2026-12-23: "The response to something that's asked for
        should always be in the same thread as the query--just like a human
        would expect", and "any unasked for or mistimed repetition is
        distracting")."""
        facts = dict(item.payload.get("report_written") or {})
        with self._lock(item.thread):
            thread = self.store.thread(item.thread)
            if _answered(thread, item.key):
                return
            if thread.channel:
                self._recalls(thread)
                if not any(one.id == item.key for one in thread.history):
                    thread.history.append(Entry(kind="event", id=item.key, at=self.now().isoformat(), text=json.dumps({
                        "the_report_asked_for_in_this_thread_is_written": {
                            **facts, "written_by": "a pass of your own, from the records; it had not seen this "
                                                   "conversation, so it may say again what you said here"}})))
                self._turn(thread, None, None)
                return
        # A thread cat no longer keeps: the group's channel hears of it instead.
        with self._lock(CYCLE):
            self._says({"you_wrote_a_report": facts})

    def _says(self, happened: Mapping[str, Any], place: tuple[str, str] | None = None,
              listen: bool = False) -> None:
        """cat is told of something that happened and says what it judges
        the group's people need of it, in its own words, or says nothing.

        The facts are code's, because code is what knows them for certain:
        that cat is holding, where a report is, that spending has stopped.
        The words are cat's, because how cat speaks is the group's to say
        in its SOUL, and a sentence composed here is one no SOUL can reach.
        It is a turn on cat's own thread, so that its cycles know what it
        told people; whoever calls this holds that thread (a cycle, or an
        item of the cycle's own). Nothing forces cat to speak."""
        thread = self.store.thread(CYCLE, "", "")
        at = self.now().isoformat()
        thread.history.append(Entry(kind="event", at=at, text=json.dumps(
            {"something_happened_that_people_may_need_to_hear_of": dict(happened)}, default=str)))
        ctx = tools.Context(client=self.client, slack=self.slack, thread=thread, account=self.account,
                            ledger=self.ledger, classes=(), answered=self.answered, now=self.now,
                            on_write=self._asked, alone=True, saying=True, mode=self._state,
                            recall=lambda query: self._recall(None, query))
        where_said = ("in the thread it was asked in" if place else
                      "in the group's channel: your first paragraph at the top level, where everybody sees it, and "
                      "whatever you write after a blank line beneath it, as a reply for whoever opens it")
        about = next(iter(happened), "")
        try:
            out = turn.run(thread, say_system(self._group, where_said, self._directive, dict(self.documents))
                           + self._lately(), self.model, ctx, SAY_LIMITS, names=self._name, zone=self.zone,
                           keep=lambda: self.store.save(thread))
        except Exception as err:  # noqa: BLE001 -- what happened stands, and is in the log
            self.log.write("not said", about=about, error_class=type(err).__name__)
            self.store.save(thread)
            return
        # A turn that did not end by itself has no words of cat's: what it
        # holds then is a line of code's for a person waiting in a thread.
        words = "" if out.stopped else out.text
        if words:
            thread.history.append(Entry(kind="cat", text=words, at=self.now().isoformat()))
            self._tell(words, place, listen=listen)
        self.store.save(thread)
        self.log.write("said", about=about, said="something" if words else "nothing", reason=out.silent,
                       stopped=out.stopped, model_said=out.model_said or None, steps=out.steps, seconds=out.seconds,
                       tokens_in=out.tokens_in, tokens_out=out.tokens_out, tokens_cached=out.tokens_cached,
                       read=ctx.reads)

    def _tell(self, text: str, place: tuple[str, str] | None = None, listen: bool = False) -> None:
        """Say something in the thread it was asked in, or in the group's
        channel. With `listen`, cat goes on answering in the thread its
        words begin, with no mention needed: a clearance is given there.

        In the channel, the first paragraph is posted at the top level and
        whatever follows a blank line is posted beneath it, as a reply: what
        everybody sees is the one thing, and the rest is there for whoever
        opens it (kltm, 2026-12-23: "it's okay for cat to just say that it's
        at rest at the top level. Then, if there is anything interesting to
        say, it can be nested underneath")."""
        channel, root = place or (self.channel, "")
        if not channel:
            return
        top, _, beneath = (text.strip(), "", "") if root else text.strip().partition("\n\n")
        try:
            at = self.slack.post(channel, root or None, top)
            if beneath.strip():
                self.slack.post(channel, at, beneath.strip())
        except Exception as err:  # noqa: BLE001 -- what was to be said is on the ledger
            self.log.write("not told", error_class=type(err).__name__)
            return
        journal.keep(self.store, at=self.now(), what=journal.CAT_SAID, channel=channel, root=root or at, text=text)
        key = thread_key(channel, root or at)
        with self._lock(key):
            thread = self.store.thread(key, channel, root or at)
            thread.history.append(Entry(kind="posted", text=text, at=self.now().isoformat()))
            if listen:
                thread.summoned, thread.dismissed = True, False
            self.store.save(thread)

    def _name(self, user: str) -> str:
        if user not in self._names:
            try:
                self._names[user] = self.slack.name(user) or "someone"
            except Exception:  # noqa: BLE001 -- Slack names no such person: another program said it
                self._names[user] = "someone"
        return self._names[user]

    def _lock(self, key: str) -> threading.Lock:
        """One turn at a time in a thread."""
        with self._guard:
            return self._locks.setdefault(key, threading.Lock())


def _found(task: str, status: str, answer: str) -> dict[str, Any]:
    """What a kitten brought back, as cat is given it."""
    if status == "success":
        return {"lookup": task, "what_it_found": answer,
                "note": "This is what the lookup found, not what is true. Weigh it, and answer from it."}
    return {"lookup": task, "it_did_not_finish": answer or status,
            "note": "Say so plainly, and do the reading yourself or start it again if it still matters."}


def _answered(thread: Thread, entry: str) -> bool:
    """Whether a message or an event, taken up again after a stop, was
    already answered: something was posted after it, or the thread went on.
    One that was only begun is gone on with, from what its turn had done."""
    at = next((i for i, one in enumerate(thread.history) if one.id == entry), None)
    if at is None:
        return False
    # Words that code posted for an event are themselves its answer.
    return thread.history[at].kind == "posted" or any(
        one.kind in ("cat", "posted", "person", "event", "kitten") for one in thread.history[at + 1:])


def _value(given: Any) -> Any:
    return getattr(given, "value", given)


def _at(ts: str) -> str:
    """Slack's time of a message, as a time."""
    try:
        return datetime.fromtimestamp(float(ts), UTC).isoformat()
    except ValueError:
        return datetime.now(UTC).isoformat()
