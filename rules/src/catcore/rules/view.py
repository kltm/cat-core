"""A request as the blackboard reads it from its issue.

The service keeps nothing between events. What it knows of a request it
reads from the blackboard's own replies on the issue, each of which ends in
a marker: the state, the current run, whether that run's Result was sent
back, whether the blackboard already started it again by itself, and which
comment holds the accepted Brief.

A reply counts only when the blackboard's own account wrote it. A marker in
anyone else's comment is text.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from catcore.contracts import markers, model, validate

from .ledger import Comment, Issue


@dataclass
class View:
    issue: Issue
    #: The blackboard's replies, in order, each with its marker.
    replies: list[tuple[Comment, model.Reply]] = field(default_factory=list)
    #: None until the blackboard has answered the issue at all.
    state: str | None = None
    #: The current run, or the last one.
    run_id: str | None = None
    #: How many launches have been recorded.
    launches: int = 0
    #: The current run's Result was sent back once.
    sent_back: bool = False
    #: The blackboard started the current run again by itself.
    automatic: bool = False
    #: The comment or issue that holds the accepted Brief.
    brief_source: str | None = None
    #: The launch of the current run: its pin, once the runner was started.
    launch_pin: model.Pin | None = None
    #: The inputs that already have a reply.
    answered: set[str] = field(default_factory=set)
    contained: bool = False

    @property
    def number(self) -> int:
        return self.issue.number

    def source(self, node_id: str) -> Issue | Comment | None:
        """The issue itself or one of its comments, by its id."""
        if node_id == self.issue.node_id:
            return self.issue
        return next((c for c in self.issue.comments if c.node_id == node_id), None)


def reply_of(comment: Comment, own_login: str) -> model.Reply | None:
    """The reply a comment carries, when the blackboard wrote it and its
    marker is a valid one."""
    if comment.author != own_login:
        return None
    data = markers.find(markers.REPLY, comment.body)
    if data is None or not validate(data, kind="Reply").ok:
        return None
    return model.Reply.model_validate(data)


def read(issue: Issue, own_login: str) -> View:
    """The request's state, from the blackboard's replies in order."""
    view = View(issue=issue)
    for comment in issue.comments:
        reply = reply_of(comment, own_login)
        if reply is None:
            continue
        view.replies.append((comment, reply))
        view.answered.add(reply.answers)
        if reply.contained is not None:
            view.contained = reply.contained
        if not reply.enacted:
            continue
        if reply.brief_source:
            view.brief_source = reply.brief_source
        if reply.state:
            view.state = reply.state
        kind = reply.event.event_kind
        if kind == "launch-recorded" and reply.pin is None:
            # A new run: what was true of the last one no longer is.
            view.launches += 1
            view.run_id = reply.run_id
            view.sent_back = False
            view.launch_pin = None
            view.automatic = bool(reply.automatic)
        elif kind == "launch-recorded" and reply.run_id == view.run_id:
            view.launch_pin = reply.pin
        elif kind == "result-sent-back" and reply.run_id == view.run_id:
            view.sent_back = True
    return view
