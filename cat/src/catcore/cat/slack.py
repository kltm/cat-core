"""Slack, as cat needs it: a message that arrived, and four things cat asks.

The adapter to Slack's own API implements `Slack`; so does the Slack held in
memory that the tests use.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import parse_qs, urlparse

MENTION = re.compile(r"<@([A-Z0-9]+)>")
_ARCHIVE = re.compile(r"^/archives/([A-Z0-9]+)/p(\d{10})(\d+)$")


@dataclass(frozen=True)
class Attached:
    """A file a person attached to a message."""

    id: str
    name: str
    kind: str = ""
    size: int = 0


@dataclass(frozen=True)
class Earlier:
    """A message that stood in a thread before the one cat was given."""

    ts: str
    #: Who said it, by their Slack id. Another program's id where one did.
    user: str
    text: str
    files: tuple[Attached, ...] = ()


def attached(files: Any) -> list[Attached]:
    """The files Slack lists on a message, each with a name."""
    return [Attached(id=str(one["id"]), name=str(one["name"]), kind=str(one.get("mimetype") or ""),
                     size=int(one.get("size") or 0))
            for one in files or [] if isinstance(one, dict) and one.get("id") and one.get("name")]


@dataclass(frozen=True)
class Message:
    channel: str
    ts: str
    user: str
    text: str
    #: The first message of the thread it is in. Empty when it starts one.
    thread: str = ""
    #: It was sent to cat alone, and not in a channel.
    direct: bool = False
    #: The names of the files attached to it, as the event that brought it said.
    files: tuple[str, ...] = ()
    #: What Slack said the channel is, where the event said: `channel` for
    #: one anybody may read, `group` or `mpim` for one only its members may,
    #: `im` for a direct message. Empty where the event did not say.
    kind: str = ""

    @property
    def root(self) -> str:
        """The thread cat answers in. The top level of a direct message is
        one conversation, with no thread."""
        return self.thread if self.direct else (self.thread or self.ts)

    @property
    def key(self) -> str:
        return thread_key(self.channel, self.root)


class Slack(Protocol):
    def own_id(self) -> str:
        """cat's own user id, as a mention of it carries."""

    def post(self, channel: str, thread: str | None, text: str) -> str:
        """Post, in a thread or at the channel's top level. The message's time."""

    def seen(self, channel: str, ts: str) -> None:
        """Mark a person's message as taken up, so that they know it was,
        before the answer that may be minutes away. Does nothing where the
        app has not been given the right to react."""

    def link(self, channel: str, ts: str) -> str:
        """The lasting address of one message."""

    def name(self, user: str) -> str:
        """A person's name, from their id."""

    def files(self, channel: str, ts: str, thread: str = "") -> list[Attached]:
        """The files attached to one message, as Slack now lists them."""

    def download(self, file_id: str, most: int) -> bytes | None:
        """A file's content. None when Slack does not give it to cat, or
        it holds more than `most` bytes."""

    def earlier(self, channel: str, root: str, before: str, most: int = 40) -> list[Earlier]:
        """What was said in a thread before one of its messages, oldest
        first and at most `most` of them. Empty where Slack does not give
        it."""


def thread_key(channel: str, root: str) -> str:
    return f"slack:{channel}:{root}"


def where(link: str) -> tuple[str, str] | None:
    """The channel and thread a message's address points into, or None for
    an address that is not one of Slack's. A reply's address names its
    thread's first message; any other message is taken to start its own."""
    parsed = urlparse(link or "")
    found = _ARCHIVE.match(parsed.path)
    if parsed.scheme != "https" or not parsed.netloc.endswith(".slack.com") or found is None:
        return None
    thread = parse_qs(parsed.query).get("thread_ts", [""])[0]
    return found.group(1), thread or f"{found.group(2)}.{found.group(3)}"


class Memory:
    """A Slack held in memory, for tests and for trying cat with no network:
    what cat posted is kept, and a person's message is made with `says`."""

    def __init__(self, own: str = "UCAT00001", names: dict[str, str] | None = None,
                 workspace: str = "example") -> None:
        self._own, self._names, self._workspace = own, dict(names or {}), workspace
        self._count = 0
        self._threads: dict[str, str] = {}
        #: What cat posted: the channel, the thread or None, and the text.
        self.posts: list[tuple[str, str | None, str]] = []
        #: The messages marked as taken up: (channel, the message's time).
        self.reacted: list[tuple[str, str]] = []
        #: The files people attached: by message time, and each one's content by its id.
        self._attached: dict[str, list[Attached]] = {}
        self._contents: dict[str, bytes] = {}
        #: Everything said, by anyone, whether or not cat was given it: the
        #: channel, the thread's first message, the time, who, and the words.
        self._said: list[tuple[str, str, Earlier]] = []

    def _ts(self) -> str:
        self._count += 1
        return f"{1765300000 + self._count}.{self._count:06d}"

    def says(self, channel: str, user: str, text: str, thread: str = "", direct: bool = False,
             files: dict[str, bytes] | None = None) -> Message:
        ts = self._ts()
        listed = []
        for number, (name, content) in enumerate((files or {}).items(), start=1):
            one = Attached(id=f"F{ts.replace('.', '')}{number}", name=name, size=len(content))
            listed.append(one)
            self._contents[one.id] = content
        self._attached[ts] = listed
        made = Message(channel=channel, ts=ts, user=user, text=text, thread=thread, direct=direct,
                       files=tuple(one.name for one in listed))
        self._threads[made.ts] = thread
        self._said.append((channel, thread or ts, Earlier(ts=ts, user=user, text=text, files=tuple(listed))))
        return made

    def earlier(self, channel: str, root: str, before: str, most: int = 40) -> list[Earlier]:
        return [one for at, first, one in self._said
                if at == channel and first == root and float(one.ts) < float(before)][-most:]

    def files(self, channel: str, ts: str, thread: str = "") -> list[Attached]:
        return list(self._attached.get(ts, []))

    def download(self, file_id: str, most: int) -> bytes | None:
        content = self._contents.get(file_id)
        return content if content is not None and len(content) <= most else None

    def own_id(self) -> str:
        return self._own

    def seen(self, channel: str, ts: str) -> None:
        self.reacted.append((channel, ts))

    def post(self, channel: str, thread: str | None, text: str) -> str:
        ts = self._ts()
        self._threads[ts] = thread or ""
        self.posts.append((channel, thread, text))
        self._said.append((channel, thread or ts, Earlier(ts=ts, user=self._own, text=text)))
        return ts

    def link(self, channel: str, ts: str) -> str:
        made = f"https://{self._workspace}.slack.com/archives/{channel}/p{ts.replace('.', '')}"
        thread = self._threads.get(ts, "")
        return f"{made}?thread_ts={thread}&cid={channel}" if thread and thread != ts else made

    def name(self, user: str) -> str:
        return self._names.get(user, "")
