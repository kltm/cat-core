"""cat: it talks with a group's people in Slack, and asks the blackboard on
their behalf.

A turn starts with a person's message or with an event from the blackboard.
Both wait in one queue, people's first, and the queue is kept across a
restart. In a turn a model reads the thread and may call tools; what cat does
on the ledger it does through the blackboard's API, as its own account, and
an input it carries for a person names that person and links their message.

    cat = Cat(client, slack, model, store, classes=("Researcher",))
    cat.hears(message)          # a person's message, from Slack
    cat.learns(number, reply)   # an event, from the blackboard
    cat.works()                 # one item of the queue
"""
from __future__ import annotations

from .cat import Cat
from .slack import Message, Slack
from .store import Store

__all__ = ["Cat", "Message", "Slack", "Store"]
