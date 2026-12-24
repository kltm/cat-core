"""What cat keeps on its host: each thread's conversation, and the queue.

One SQLite file, one statement at a time. Neither is a record: a thread's
conversation is what the model is shown again on the thread's next turn, and
the queue is what has arrived and is not yet handled. What cat did is on the
ledger.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from collections.abc import Sequence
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
    (what one of them returned), `event` (something the blackboard said),
    `kitten` (a lookup's answer), `own` (what cat did by itself, in its
    cycles, on the work of this thread), or `posted` (words that code
    posted, not the model)."""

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


#: The form of the store this code keeps, as the store itself records it
#: (SQLite's `user_version`). A store made before forms were numbered reads
#: as 0 and is in form 1 already.
SCHEMA = 2
#: What brings a store from each form to the next: MIGRATIONS[n] is the
#: SQL that takes form n to form n + 1. The first is empty: form 0 is form 1.
MIGRATIONS: tuple[str, ...] = ("", """
    CREATE TABLE IF NOT EXISTS journal (
        id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT UNIQUE, at TEXT NOT NULL, what TEXT NOT NULL,
        place TEXT NOT NULL, channel TEXT NOT NULL, root TEXT NOT NULL, ts TEXT NOT NULL,
        who TEXT NOT NULL, text TEXT NOT NULL, about TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS journal_at ON journal (at);
""")
TABLES = ("threads", "items", "facts", "journal")
#: How long a write waits, in seconds, for another process that has the store open.
BUSY_S = 15.0


class StoreIsNewer(Exception):
    """The store was last kept by a later release than this one. It is
    left as it is: an earlier release does not know what a later one
    wrote."""


def copy(source: Path, directory: Path, label: str, stamp: str | None = None) -> tuple[Path, dict[str, int]]:
    """A copy of a store, taken while it may be in use: the whole of it as
    of one moment. Returns where the copy is and how many rows each table
    of the copy holds. The source is opened for reading only."""
    stamp = stamp or datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", label) or not re.fullmatch(r"[A-Za-z0-9]{1,32}", stamp):
        raise ValueError("a copy's label and stamp are plain words")
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{source.name}.{label}.{stamp}"
    if target.exists():
        raise FileExistsError(str(target))
    kept = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    try:
        made = sqlite3.connect(str(target))
        try:
            kept.backup(made)
            made.commit()
            if made.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise sqlite3.DatabaseError("the copy does not pass its own check")
            present = {row[0] for row in made.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            counts = {name: made.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]  # the names are this module's own
                      for name in TABLES if name in present}
        finally:
            made.close()
    finally:
        kept.close()
    target.chmod(0o600)
    return target, counts


class Store:
    def __init__(self, path: Path | None = None) -> None:
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path) if path is not None else ":memory:", check_same_thread=False,
                                   timeout=BUSY_S)
        self._lock = threading.Lock()
        found = self._db.execute("PRAGMA user_version").fetchone()[0]
        if found > SCHEMA:
            self._db.close()
            raise StoreIsNewer(f"the store is in form {found}; this release keeps form {SCHEMA}")
        #: The form the store was in when it was opened, and is in now.
        self.schema_found, self.schema = found, SCHEMA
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
            # Each step a store has not had, in order, and then its form's number.
            for step in MIGRATIONS[found:]:
                if step:
                    self._db.executescript(step)
            self._db.execute(f"PRAGMA user_version = {SCHEMA}")
        if path is not None:
            # Kept as a write-ahead log, so that a reader in another process
            # (the operator's command, a copy being taken, somebody looking)
            # does not hold up this one's writes, nor it theirs. In SQLite's
            # default form a read elsewhere blocks a write here: cat's clock
            # failed to write twice on 2026-12-22 while the store was open in
            # a second process. Every thread of this process still writes in
            # turn, through one connection and one lock.
            self._db.execute("PRAGMA journal_mode=WAL")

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

    def take(self, last: str = "") -> Item | None:
        """The next item to handle: a person's before an event, the oldest
        first, and none from a thread that has an item being handled. An
        item of the thread `last` is taken only when nothing of any other
        thread waits or is being handled."""
        with self._lock, self._db:
            row = self._db.execute(
                "SELECT id, key, thread, people, payload FROM items WHERE state = 'waiting' AND thread NOT IN "
                "(SELECT thread FROM items WHERE state = 'working') AND NOT (thread = ? AND EXISTS "
                "(SELECT 1 FROM items WHERE state IN ('waiting', 'working') AND thread != ?)) "
                "ORDER BY people DESC, id ASC LIMIT 1", (last, last)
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

    def queue(self) -> list[dict[str, Any]]:
        """What waits or is being handled, the oldest first, each without
        what it carries: for a person looking at what cat has before it."""
        with self._lock:
            rows = self._db.execute(
                "SELECT key, thread, people, state, at FROM items WHERE state != 'done' ORDER BY id ASC").fetchall()
        return [{"key": key, "thread": thread, "from_a_person": bool(people), "state": state, "since": at}
                for key, thread, people, state, at in rows]

    # ------------------------------------------------------------------
    # Single facts
    # ------------------------------------------------------------------

    def fact(self, name: str) -> str | None:
        with self._lock:
            row = self._db.execute("SELECT value FROM facts WHERE name = ?", (name,)).fetchone()
        return row[0] if row else None

    def facts(self, prefix: str) -> dict[str, str]:
        """Every fact whose name begins with `prefix`, by its name."""
        with self._lock:
            rows = self._db.execute("SELECT name, value FROM facts WHERE substr(name, 1, ?) = ?",
                                    (len(prefix), prefix)).fetchall()
        return {name: value for name, value in rows}

    def note(self, name: str, value: str) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO facts (name, value) VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET value = excluded.value",
                (name, value))

    # ------------------------------------------------------------------
    # The journal: what cat has said, done, and read (`journal.py`)
    # ------------------------------------------------------------------

    _JOURNAL = "at, what, place, channel, root, ts, who, text, about"

    def remember(self, *, at: str, what: str, place: str, channel: str = "", root: str = "", ts: str = "",
                 who: str = "", text: str = "", about: str = "", key: str | None = None) -> bool:
        """Keep one thing said, done, or read. False when one with this key is kept already."""
        with self._lock, self._db:
            made = self._db.execute(
                f"INSERT OR IGNORE INTO journal (key, {self._JOURNAL}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (key, at, what, place, channel, root, ts, who, text, about))
            return made.rowcount == 1

    def remembered(self, since: str, until: str | None = None) -> list[tuple[Any, ...]]:
        """What is kept from a time on, the oldest first."""
        with self._lock:
            return self._db.execute(
                f"SELECT {self._JOURNAL} FROM journal WHERE at >= ? AND at < ? ORDER BY at, id",
                (since, until or "9999")).fetchall()

    def recalled(self, terms: Sequence[str], most: int = 200) -> list[tuple[Any, ...]]:
        """What is kept whose words hold every one of some terms, the newest first."""
        if not terms:
            return []
        held = " AND ".join("(text LIKE ? ESCAPE '\\' OR who LIKE ? ESCAPE '\\')" for _ in terms)
        given: list[str] = []
        for term in terms:
            like = "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            given += [like, like]
        with self._lock:
            return self._db.execute(
                f"SELECT {self._JOURNAL} FROM journal WHERE {held} ORDER BY at DESC, id DESC LIMIT ?",
                (*given, most)).fetchall()

    def rewrite(self, key: str, text: str) -> bool:
        """A person changed what they said: what is kept of it is what it says now."""
        with self._lock, self._db:
            return self._db.execute("UPDATE journal SET text = ? WHERE key = ?", (text, key)).rowcount == 1

    def unremember(self, key: str) -> bool:
        """A person took back what they said: nothing is kept of it."""
        with self._lock, self._db:
            return self._db.execute("DELETE FROM journal WHERE key = ?", (key,)).rowcount == 1

    def unremember_all(self, channel: str | None = None) -> int:
        """Let go of everything kept from a channel, or from every channel:
        what was said there and what cat said there. What cat did on the
        ledger is on the ledger, and stays. How many."""
        with self._lock, self._db:
            if channel:
                return self._db.execute("DELETE FROM journal WHERE channel = ?", (channel,)).rowcount
            return self._db.execute("DELETE FROM journal WHERE channel != ''").rowcount

    def kept(self) -> dict[str, int]:
        """How many things are kept, by what each is."""
        with self._lock:
            return dict(self._db.execute("SELECT what, COUNT(*) FROM journal GROUP BY what").fetchall())

    def keep_note(self, *, at: str, place: str, channel: str = "", root: str = "", text: str = "") -> int:
        """Keep a note of cat's own. Its number, by which it is let go."""
        with self._lock, self._db:
            return int(self._db.execute(
                f"INSERT INTO journal (key, {self._JOURNAL}) VALUES (NULL, ?, 'cat-noted', ?, ?, ?, '', '', ?, '')",
                (at, place, channel, root, text)).lastrowid or 0)

    def notes(self) -> list[tuple[Any, ...]]:
        """cat's own notes, the oldest first, each with its number."""
        with self._lock:
            return self._db.execute(
                f"SELECT id, {self._JOURNAL} FROM journal WHERE what = 'cat-noted' ORDER BY at, id").fetchall()

    def drop_note(self, number: int) -> bool:
        with self._lock, self._db:
            return self._db.execute("DELETE FROM journal WHERE id = ? AND what = 'cat-noted'",
                                    (number,)).rowcount == 1

    def forget(self, before: str, whats: Sequence[str]) -> int:
        """Let go of what is older than a time, of some kinds. How many."""
        marks = ", ".join("?" for _ in whats)
        with self._lock, self._db:
            return self._db.execute(f"DELETE FROM journal WHERE at < ? AND what IN ({marks})",
                                    (before, *whats)).rowcount


def _now() -> str:
    return datetime.now(UTC).isoformat()
