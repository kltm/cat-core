"""Slack, as cat needs it: a message that arrived, and four things cat asks.

The adapter to Slack's own API implements `Slack`; so does the Slack held in
memory that the tests use.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import parse_qs, urlparse

MENTION = re.compile(r"<@([A-Z0-9]+)>")
_ARCHIVE = re.compile(r"^/archives/([A-Z0-9]+)/p(\d{10})(\d+)$")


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

    def link(self, channel: str, ts: str) -> str:
        """The lasting address of one message."""

    def name(self, user: str) -> str:
        """A person's name, from their id."""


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

    def _ts(self) -> str:
        self._count += 1
        return f"{1765300000 + self._count}.{self._count:06d}"

    def says(self, channel: str, user: str, text: str, thread: str = "", direct: bool = False) -> Message:
        made = Message(channel=channel, ts=self._ts(), user=user, text=text, thread=thread, direct=direct)
        self._threads[made.ts] = thread
        return made

    def own_id(self) -> str:
        return self._own

    def post(self, channel: str, thread: str | None, text: str) -> str:
        ts = self._ts()
        self._threads[ts] = thread or ""
        self.posts.append((channel, thread, text))
        return ts

    def link(self, channel: str, ts: str) -> str:
        made = f"https://{self._workspace}.slack.com/archives/{channel}/p{ts.replace('.', '')}"
        thread = self._threads.get(ts, "")
        return f"{made}?thread_ts={thread}&cid={channel}" if thread and thread != ts else made

    def name(self, user: str) -> str:
        return self._names.get(user, "")
