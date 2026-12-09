"""Whether a message is cat's to answer.

cat answers when it is called on, and in a thread it was called into or
started itself. It stays out of a message addressed to somebody else and out
of a thread it was told to leave, until a mention calls it back. Each
decision has a reason, which is logged when cat stays out.
"""
from __future__ import annotations

from .slack import MENTION, Message
from .store import Thread


def decide(message: Message, thread: Thread, own_id: str) -> tuple[bool, str]:
    mentioned = set(MENTION.findall(message.text or ""))
    if own_id and own_id in mentioned:
        return True, "mentioned"
    if message.direct:
        return True, "direct"
    if mentioned:
        return False, "addresses-another-user"
    if thread.dismissed:
        return False, "dismissed"
    if thread.summoned:
        return True, "summoned-before"
    return False, "not-summoned"
