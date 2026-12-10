"""What Slack sends cat: checked to be Slack's, and read as a message.

Slack signs each request with the app's signing secret: an HMAC-SHA256 of
`v0:<timestamp>:<body>`, sent as `v0=<hex>` in `X-Slack-Signature`, with the
timestamp in `X-Slack-Request-Timestamp`; a request more than five minutes
old is refused, so that one cannot be sent again later. (Slack's
documentation, "Verifying requests from Slack".)
"""
from __future__ import annotations

import hashlib
import hmac
from typing import Any

from .slack import Message, attached

#: How far a request's time may be from this host's, in seconds.
TOLERANCE_S = 300

#: Messages with a subtype that are still a person's turn: one with a file,
#: and a reply in a thread that was also sent to the channel.
_A_PERSONS = frozenset({"file_share", "thread_broadcast"})
#: Changes to a message, which are not a turn. Left alone without a line in the log.
_NOT_A_TURN = frozenset({"message_changed", "message_deleted"})


def is_slacks(secret: bytes, body: bytes, timestamp: str | None, signature: str | None, now: float) -> bool:
    """True when the request is signed by Slack with this secret, lately."""
    if not secret or not timestamp or not signature or not signature.isascii() or not timestamp.isdigit():
        return False
    if abs(now - int(timestamp)) > TOLERANCE_S:
        return False
    made = "v0=" + hmac.new(secret, b"v0:" + timestamp.encode() + b":" + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(made, signature)


def message_of(event: dict[str, Any], own_id: str) -> tuple[Message | None, str]:
    """The message an event from Slack brings, or None with the reason it
    brings none. A mention in a channel arrives twice, as a mention and as a
    message; both give the same message, and the queue takes it once."""
    kind = event.get("type")
    if kind not in ("message", "app_mention"):
        return None, "not a message"
    subtype = event.get("subtype")
    if subtype in _NOT_A_TURN:
        return None, ""
    if event.get("bot_id") or event.get("user") == own_id:
        return None, ""  # cat's own post, or another program's
    if subtype is not None and subtype not in _A_PERSONS:
        return None, f"subtype {str(subtype)[:40]}"
    channel, ts, user = event.get("channel"), event.get("ts"), event.get("user")
    if not (isinstance(channel, str) and isinstance(ts, str) and isinstance(user, str)):
        return None, "not whole"
    thread = event.get("thread_ts")
    return Message(channel=channel, ts=ts, user=user, text=str(event.get("text") or ""),
                   thread=thread if isinstance(thread, str) and thread != ts else "",
                   direct=event.get("channel_type") == "im",
                   files=tuple(one.name for one in attached(event.get("files")))), ""
