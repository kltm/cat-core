"""What cat keeps on its host: each thread's conversation, and the queue.

One SQLite file, one statement at a time. Neither is a record: a thread's
conversation is what the model is shown again on the thread's next turn, and
the queue is what has arrived and is not yet handled. What cat did is on the
ledger.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

#: How long a handled item's key is kept, so that the same item sent again
#: is known.
KEEP_DAYS = 7


@dataclass
class Entry:
    """One thing in a thread's conversation. `kind` is `person` (a message),
    `cat` (what cat posted), `call` (tools the model asked for), `result`
    (what one of them returned), `event` (something the blackboard said), or
    `posted` (words that code posted, not the model)."""

    kind: str
    text: str = ""
    at: str = ""
    #: The message or event it is, so that one delivered twice is kept once.
    id: str = ""
    #: A person, by their Slack id.
    who: str = ""
    #: For `call`: each as {id, name, arguments}.
    calls: list[dict[str, Any]] = field(default_factory=list)
    #: For `result`: the call it answers, and the tool's name.
    call_id: str = ""
    name: str = ""


@dataclass
class Thread:
    key: str
    channel: str
    #: The thread's first message. Empty for the top level of a direct message.
    root: str
    history: list[Entry] = field(default_factory=list)
    #: cat was called on here, or started the thread itself.
    summoned: bool = False
    #: cat was told to leave. A mention calls it back.
    dismissed: bool = False
    #: Steps used by the turns of one question that stopped at a limit.
    question_steps: int = 0


@dataclass(frozen=True)
class Item:
    id: int
    key: str
    thread: str
    people: bool
    payload: dict[str, Any]


class Store:
    def __init__(self, path: Path | None = None) -> None:
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path) if path is not None else ":memory:", check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock, self._db:
            self._db.executescript(
                """
                CREATE TABLE IF NOT EXISTS threads (
                    key TEXT PRIMARY KEY, channel TEXT NOT NULL, root TEXT NOT NULL, history TEXT NOT NULL,
                    summoned INTEGER NOT NULL, dismissed INTEGER NOT NULL, question_steps INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT UNIQUE NOT NULL, thread TEXT NOT NULL,
                    people INTEGER NOT NULL, payload TEXT NOT NULL, state TEXT NOT NULL, at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS facts (name TEXT PRIMARY KEY, value TEXT NOT NULL);
                """
            )

    # ------------------------------------------------------------------
    # Threads
    # ------------------------------------------------------------------

    def thread(self, key: str, channel: str = "", root: str = "") -> Thread:
        """A thread's conversation as kept, or a new one."""
        with self._lock:
            row = self._db.execute(
                "SELECT channel, root, history, summoned, dismissed, question_steps FROM threads WHERE key = ?",
                (key,)).fetchone()
        if row is None:
            return Thread(key=key, channel=channel, root=root)
        return Thread(key=key, channel=row[0], root=row[1], history=[Entry(**one) for one in json.loads(row[2])],
                      summoned=bool(row[3]), dismissed=bool(row[4]), question_steps=row[5])

    def save(self, thread: Thread) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO threads (key, channel, root, history, summoned, dismissed, question_steps) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(key) DO UPDATE SET history = excluded.history, "
                "summoned = excluded.summoned, dismissed = excluded.dismissed, "
                "question_steps = excluded.question_steps",
                (thread.key, thread.channel, thread.root, json.dumps([asdict(one) for one in thread.history]),
                 int(thread.summoned), int(thread.dismissed), thread.question_steps))

    # ------------------------------------------------------------------
    # The queue
    # ------------------------------------------------------------------

    def put(self, key: str, thread: str, people: bool, payload: dict[str, Any]) -> bool:
        """Add an item. False when an item with this key was already added:
        the same message or event, sent again."""
        with self._lock, self._db:
            added = self._db.execute(
                "INSERT OR IGNORE INTO items (key, thread, people, payload, state, at) VALUES (?, ?, ?, ?, ?, ?)",
                (key, thread, int(people), json.dumps(payload), "waiting", _now()))
            return added.rowcount == 1

    def take(self) -> Item | None:
        """The next item to handle: a person's before an event, the oldest
        first, and none from a thread that has an item being handled."""
        with self._lock, self._db:
            row = self._db.execute(
                "SELECT id, key, thread, people, payload FROM items WHERE state = 'waiting' AND thread NOT IN "
                "(SELECT thread FROM items WHERE state = 'working') ORDER BY people DESC, id ASC LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            self._db.execute("UPDATE items SET state = 'working' WHERE id = ?", (row[0],))
        return Item(id=row[0], key=row[1], thread=row[2], people=bool(row[3]), payload=json.loads(row[4]))

    def done(self, item: Item) -> None:
        cutoff = (datetime.now(UTC) - timedelta(days=KEEP_DAYS)).isoformat()
        with self._lock, self._db:
            self._db.execute("UPDATE items SET state = 'done', payload = '{}' WHERE id = ?", (item.id,))
            self._db.execute("DELETE FROM items WHERE state = 'done' AND at < ?", (cutoff,))

    def recover(self) -> int:
        """On start: what was being handled when the service stopped is
        handled again. How many."""
        with self._lock, self._db:
            return self._db.execute("UPDATE items SET state = 'waiting' WHERE state = 'working'").rowcount

    def waiting(self) -> int:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM items WHERE state != 'done'").fetchone()[0]

    # ------------------------------------------------------------------
    # Single facts
    # ------------------------------------------------------------------

    def fact(self, name: str) -> str | None:
        with self._lock:
            row = self._db.execute("SELECT value FROM facts WHERE name = ?", (name,)).fetchone()
        return row[0] if row else None

    def note(self, name: str, value: str) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO facts (name, value) VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET value = excluded.value",
                (name, value))


def _now() -> str:
    return datetime.now(UTC).isoformat()
