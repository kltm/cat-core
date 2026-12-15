"""The account of one record: its issue as a reader who arrives late finds it.

kltm, 2026-12-12, on what such a reader expects: "a summary and then a
semi-chronological brief of details and points of interest. After that, and
scattered within as necessary to make things clear, would be cross-references
and other important meta-information. Finally, might be more detailed
references, etc."

The blackboard writes only what the records fix: a sentence that can be
written in only one way from them. Why the work was asked, and which of its
acts are the points of interest, are a choice among true things; a choice
carries intent, so those are cat's. They are placed here under cat's name and
never mixed into the rendered sentences. The blackboard keeps cat's words in
their place and does not read them for truth.

An account holds no bookkeeping. A run handed to its runtime, or reporting
that it has started, is the machinery advancing: that belongs to the
blackboard's own store. What someone did or said belongs here.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from catcore.blackboard.view import View, incident_of, mode_of, report_of, stretch_of, task_of
from catcore.contracts import CONTRACT_VERSION, causes, markers, model

if TYPE_CHECKING:
    from .blackboard import Blackboard

#: What the account says of each state, in the summary. The eight are the
#: whole of `RequestState`: a state absent here would be a contract change.
_STANDING = {
    "filed": "Filed, with no Brief yet",
    "briefed": "Briefed, waiting for a go-ahead",
    "launching": "A go-ahead is given, and the run is being started",
    "running": "A run is under way",
    "done": "Done: a result was accepted",
    "failed": "The run failed",
    "cancelled": "Stopped",
    "timed-out": "The run reached its time",
}

_COUNTS = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven", 8: "Eight"}

_MARKS = {"heat": "marked for attention", "keep": "marked to keep", "avoid": "marked to avoid"}

#: The last line of every account, so that a reader knows who wrote what.
KEPT_BY = ("_This account is kept by the blackboard from this record's own acts, and is rewritten as they "
           "happen. What is marked as cat's reading is cat's._")

#: The region of an issue's body the blackboard owns. What a person or cat
#: wrote above it is theirs and is never touched; the markers that carry the
#: request stay at the end, where they were.
OPENS = "<!-- cat:account -->"
CLOSES = "<!-- /cat:account -->"


def filed_text(body: str) -> str:
    """What the record's writer wrote: everything above the account's own
    region, without the markers."""
    return markers.without((body or "").split(OPENS, 1)[0]).strip()


def in_body(body: str, text: str) -> str:
    """An issue's body with the account in the region the blackboard owns,
    put in for the first time or rewritten in place."""
    body = body or ""
    region = f"{OPENS}\n\n{text.strip()}\n\n{CLOSES}"
    if OPENS in body:
        head, _, rest = body.partition(OPENS)
        tail = rest.partition(CLOSES)[2] if CLOSES in rest else ""
    else:
        # The first time: the account goes below the writer's words and
        # above the markers, which the blackboard reads the request from.
        at = body.find("<!-- cat:")
        head, tail = (body, "") if at < 0 else (body[:at], body[at:])
    return "\n\n".join(one for one in (head.strip(), region, tail.strip()) if one) + "\n"

_KNOWN = {
    "refuted": "what is known not to be so",
    "attempted": "a line already attempted",
    "avoid": "a line to avoid",
    "unknown": "a question left open",
}


def _value(one: Any) -> str:
    return str(getattr(one, "value", one) or "")


def who(actor: model.Actor | None) -> str:
    """Who acted, as the account names them. Never an account name alone
    where a person is named: a reader wants the person."""
    if actor is None:
        return "someone"
    kind, person = _value(actor.actor_class), (actor.person or "").strip()
    if kind == "person":
        if person:
            return person
        return f"`{actor.account}`" if actor.account else "a person"
    if kind == "cat":
        # No commas: this is read inside a sentence ("cat by itself filed
        # this request"), not as an attribution standing on its own.
        return f"cat for {person}" if person else "cat by itself"
    if kind == "runner":
        return "the run"
    if kind == "other-agent":
        return f"`{actor.account}`" if actor.account else "another agent"
    return "the blackboard"


def _link(address: str, number: int) -> str:
    return f"[#{number}]({address}/{number})"


def _quoted(text: str, most: int = 1200) -> list[str]:
    """Someone's own words, as a block quote. Quoted and never paraphrased:
    the account may say what was asked only in the words it was asked in."""
    body = " ".join(str(text or "").split())
    if not body:
        return []
    if len(body) > most:
        body = body[:most].rsplit(" ", 1)[0] + " […]"
    return ["> " + body, ""]


def _a(name: str) -> str:
    """"a" or "an" before a runner class's name, which the installation
    chooses: `Explorer` and `Antagonist` are both in the ones shipped."""
    return "an" if name[:1].upper() in "AEIOU" else "a"


def _act(view: View, reply: model.Reply, address: str) -> str | None:
    """One line of the work in order, or None where the reply records the
    machinery advancing rather than an act of someone's."""
    kind, actor = _value(reply.event.event_kind), reply.event.asked_by
    name, run = who(actor), reply.run_id or ""
    if kind == "request-filed":
        return f"{name} filed this request."
    if kind == "brief-accepted":
        said = _brief_class(view, reply)
        return f"{name} filed a Brief" + (f" for {_a(said)} `{said}`." if said else ".")
    if kind == "brief-refused":
        return f"{name} filed a Brief, which was refused: {_checks(reply)}."
    if kind == "request-refused":
        return f"{name} asked for {_operation(reply)}, which was refused: {_checks(reply)}."
    if kind == "launch-recorded":
        if reply.automatic:
            return f"The blackboard started the work again by itself, as run `{run}`."
        # Otherwise the act is the go-ahead, which names an operation. The
        # blackboard's own reply of the same kind is the launch written down.
        if reply.operation is None:
            return None
        return f"{name} gave the go-ahead, and run `{run}` was started." if run else f"{name} gave the go-ahead."
    if kind == "launch-held":
        waits = ", ".join(_link(address, one) for one in (reply.waits_for or []))
        if reply.waits_for_room:
            return f"{name} gave the go-ahead, which is held until a run ends and there is room."
        return f"{name} gave the go-ahead, which is held until {waits or 'what it comes after'} is done."
    if kind == "result-accepted":
        return f"Run `{run}` returned a result, which passed every check."
    if kind == "result-rejected":
        return f"Run `{run}` returned a result, which was rejected: {_checks(reply)}."
    if kind == "result-sent-back":
        return f"Run `{run}` returned a result that failed a check; it was sent back to answer once."
    if kind == "run-ended-without-result":
        why = causes.SENTENCES.get(_value(reply.cause), "") if reply.cause else ""
        if not why and _value(reply.outcome) == "timed-out":
            why = "It reached its time."
        return f"Run `{run}` ended without a result." + (f" {why}" if why else "")
    if kind == "run-cancelled":
        return f"{name} stopped run `{run}`." if run else f"{name} stopped this work."
    if kind == "assessment-recorded":
        return _assessment(reply)
    if kind == "outcome-corrected":
        return (f"{name} corrected the recorded outcome of run `{run}` to "
                f"`{_value(getattr(reply.correction, 'outcome', ''))}`.")
    if kind == "comment-by-person":
        return f"{name} wrote here."
    if kind == "question-asked":
        return f"{name} wrote something the blackboard could not read as one request, and was asked about it."
    if kind == "request-edited":
        return f"{name} edited this request's text after its Brief was accepted."
    if kind == "files-kept":
        return "The files given with this request were copied into its repository."
    if kind == "part-filed":
        return f"{name} filed {_link(address, reply.part)} as a part of this request." if reply.part else None
    if kind == "repository-made":
        return f"{name} asked for a repository for this record, and one was made."
    if kind == "mark-set":
        return _mark(reply, name)
    if kind == "incident-opened":
        return "Something here was contained for a person to answer: " + _item(reply)
    if kind == "incident-dismissed":
        return f"{name} said the contained item is not hazardous, and containment was lifted."
    if kind == "content-removed":
        return f"{name} confirmed a removal, and what it named was taken out."
    if kind == "incident-closed":
        return "What the removal left for a person to do is done."
    if kind == "synthesis-recorded":
        return f"{name} recorded what several records found, joined."
    if kind == "state-recorded":
        return f"{name} recorded {_KNOWN.get(view.known or '', 'what is known')}."
    if kind == "state-confirmed":
        return f"{name} confirmed this record."
    if kind == "state-withdrawn":
        return f"{name} withdrew this record."
    if kind == "answer-recorded":
        return f"{name} kept this as an answer."
    if kind == "answer-superseded":
        return (f"A newer answer, {_link(address, reply.superseded_by)}, replaces this one."
                if reply.superseded_by else None)
    if kind == "repair-made":
        return f"The ledger was put back as the rules have it: {_repair(reply)}."
    # run-started, part-ended and no-change are the machinery advancing, or a
    # restatement of what another act already says. cat writing a reading is
    # an act, but the reading itself is in this account: saying that it was
    # written adds nothing a reader of the account needs. A cycle choosing
    # this line is the same: its reason is below, under cat's name, with the
    # cycle and the day in it.
    return None


def _operation(reply: model.Reply) -> str:
    return f"`{_value(reply.operation)}`" if reply.operation else "something"


def _checks(reply: model.Reply) -> str:
    names = [f"`{one.name}`" for one in (reply.failed_checks or []) if not one.passed]
    return ", ".join(names[:4]) or "a check did not pass"


def _brief_class(view: View, reply: model.Reply) -> str:
    """The class the accepted Brief names, read from the input that carried
    it. The Brief itself is the caller's; only its class is said here."""
    if not reply.brief_source:
        return ""
    body = getattr(view.source(reply.brief_source), "body", "") or ""
    asked = markers.find(markers.ASK, body) or {}
    brief = asked.get("brief") if isinstance(asked.get("brief"), dict) else {}
    name = str((brief or {}).get("runner_class") or "")
    return name if name.isidentifier() else ""


def _assessment(reply: model.Reply) -> str | None:
    one = reply.assessment
    if one is None:
        return None
    where = f" of run `{one.run_id}`" if one.run_id else ""
    if one.withdrawn:
        return f"{who(one.assessed_by)} withdrew their assessment{where}."
    return f"{who(one.assessed_by)} {_value(one.value) or 'assessed'} the result{where}."


def _mark(reply: model.Reply, name: str) -> str:
    mark = reply.mark
    if mark is None:
        return f"{name} changed the marks on this record."
    kind = _value(mark.mark)
    if kind == "clear":
        return f"{name} took the marks off this record."
    whole = " and everything that descends from it" if mark.whole_line is not False else ""
    return f"{name} {_MARKS.get(kind, 'marked this record')}{whole}."


def _item(reply: model.Reply) -> str:
    note = reply.incident
    if note is None:
        return "an item, for a reason the reply names."
    return f"{_value(note.item_kind) or 'an item'}, for `{_value(note.reason)}`."


def _repair(reply: model.Reply) -> str:
    one = reply.repair
    return f"rule {one.rule}" if one is not None else "an output of the blackboard was restored"


# ----------------------------------------------------------------------
# The four sections
# ----------------------------------------------------------------------


def summary(view: View, request: Mapping[str, Any] | None, said: Mapping[str, Any]) -> list[str]:
    """What was asked, how it is being done, and where it stands. Every
    sentence here is the only one the records allow, but for cat's."""
    out = ["## Summary", ""]
    # What was asked, in the words it was asked in and never paraphrased. A
    # request filed as prose has those words immediately above the account,
    # so they are not repeated; a structured request's `ask` is quoted here,
    # since the structure itself is in a marker a reader does not see.
    asked = str((request or {}).get("ask") or "").strip()
    if asked and asked != filed_text(view.issue.body):
        out += ["**What was asked.**", "", *_quoted(asked)]
    said_class = _standing_class(view)
    if said_class:
        out += [f"**How it is being done.** Briefed as {_a(said_class)} `{said_class}`.", ""]
    standing = _STANDING.get(view.state or "", "Not yet answered by the blackboard")
    count = _COUNTS.get(view.launches, str(view.launches))
    runs = f" {count} run{'s' if view.launches != 1 else ''} in all." if view.launches else ""
    out += [f"**Where it stands.** {standing}.{runs}", ""]
    why = str(said.get("why") or "").strip()
    if why:
        out += ["**Why it matters** — cat's reading:", "", *_quoted(why, 2000)]
    return out


def _standing_class(view: View) -> str:
    for _, reply in reversed(view.replies):
        if reply.enacted and _value(reply.event.event_kind) == "brief-accepted":
            return _brief_class(view, reply)
    return ""


def in_order(view: View, address: str, said: Mapping[str, Any]) -> list[str]:
    """The acts, in the order they happened. Progress is not an act."""
    rows = []
    for _, reply in view.replies:
        if not reply.enacted and _value(reply.event.event_kind) not in (
            "request-refused", "brief-refused", "result-rejected", "question-asked"
        ):
            continue
        line = _act(view, reply, address)
        if line:
            rows.append(f"- **{reply.event.time.strftime('%Y-%m-%d %H:%M')}** {line}")
    out = ["## The work, in order", "", *(rows or ["- Nothing has happened yet."]), ""]
    points = [str(one).strip() for one in (said.get("points") or []) if str(one).strip()]
    if points:
        out += ["### Points of interest — cat's reading", "", *(f"- {one}" for one in points), ""]
    chosen = _chosen(view)
    if chosen:
        out += ["### Why cat chose this work — cat's reading", "", *chosen, ""]
    return out


def _chosen(view: View) -> list[str]:
    """Why each cycle of autonomous mode gave this line of work its
    attention, in cat's own words. Every cycle that chose it is kept: they
    are a record of attention over time, and the newest does not replace
    the one before it, as a reading of the record does."""
    rows = []
    for _, reply in view.replies:
        if not reply.enacted or reply.lead is None or _value(reply.event.event_kind) != "line-chosen":
            continue
        when = reply.event.time.strftime("%Y-%m-%d")
        rows.append(f"- **Cycle {reply.cycle}**, {when} — {' '.join(reply.lead.why.split())}")
    return rows


def cross_references(view: View, address: str, said: Mapping[str, Any]) -> list[str]:
    """The links the records already hold, and relevance cat states itself."""
    rows = []
    if view.parents:
        rows.append("Builds on " + ", ".join(_link(address, one) for one in view.parents) + ".")
    if view.parts:
        rows.append("Its parts: " + ", ".join(
            f"{_link(address, number)} (`{_value(note.state)}`)" for number, note in sorted(view.parts.items())) + ".")
    for name, mark in sorted(view.marks.items()):
        whole = ", and everything that descends from it" if mark.whole_line else ""
        rows.append(f"{_MARKS.get(mark.mark, mark.mark).capitalize()}{whole}.")
    if view.known is not None:
        rows.append(f"A record of {_KNOWN.get(view.known, view.known)}"
                    + (", recorded by cat and not yet confirmed by a person" if view.provisional else "")
                    + (", since withdrawn" if view.withdrawn else "") + ".")
    if view.synthesis:
        rows.append("A record that joins what several records found.")
    if view.procedure is not None:
        rows.append(f"Work under the procedure `{view.procedure}`.")
    if view.contained:
        rows.append("An item on this record is contained, and a person has been asked about it.")
    said_rows = [str(one).strip() for one in (said.get("relevance") or []) if str(one).strip()]
    if not rows and not said_rows:
        return []
    out = ["## Cross-references", ""]
    if rows:
        out += [*(f"- {one}" for one in rows), ""]
    if said_rows:
        out += ["### Also relevant — cat's reading", "", *(f"- {one}" for one in said_rows), ""]
    return out


def references(view: View) -> list[str]:
    """Where everything this account rests on can be read. Pins only: a file
    a pin does not name is not vouched for."""
    rows = []
    for run_id, facts in sorted(view.runs.items()):
        for pin, what in ((facts.launch, "launched from"), (facts.acceptance, "returned"),
                          (facts.report, "reported failure in")):
            if pin is None:
                continue
            files = ", ".join(f"`{one.path}`" for one in (pin.files or [])[:8])
            lost = " (the commit is no longer in the repository)" if pin.lost else ""
            rows.append(f"Run `{run_id}` {what} `{pin.repository}` at `{pin.commit[:7]}`"
                        + (f": {files}" if files else "") + f"{lost}.")
        if facts.removed:
            rows.append(f"What run `{run_id}` returned was taken out by a removal.")
    kept = view.kept
    if kept is not None and kept.files:
        names = ", ".join(f"`{one.path}`" for one in kept.files[:8])
        rows.append(f"The files given with this request are kept at `{kept.repository}` "
                    f"`{kept.commit[:7]}`: {names}.")
    if not rows:
        return []
    return ["## References", "", *(f"- {one}" for one in rows), ""]


def account_text(view: View, request: Mapping[str, Any] | None, address: str,
                 said: Mapping[str, Any] | None = None) -> str:
    """The whole account, in the four sections a reader expects.

    `said` carries cat's sentences, each under its own heading: `why` for
    the summary, `points` for the work in order, `relevance` for the
    cross-references. With none of them the account still reads correctly,
    which is required: the blackboard keeps working when cat is stopped.
    """
    said = said or {}
    out = [*summary(view, request, said), *in_order(view, address, said),
           *cross_references(view, address, said), *references(view)]
    out += ["---", "", KEPT_BY]
    return "\n".join(out).rstrip() + "\n"


class Accounts:
    """The part of the blackboard that keeps each record's account true.

    The blackboard owns the account and no more: it writes the region it
    marks in the body, and never the words above it. A record of its own
    (the mode, a stretch, an incident, work under a procedure) has a text
    the blackboard already writes whole, and gets no account.
    """

    def _has_an_account(self: Blackboard, view: View) -> bool:
        return (view.state is not None and not view.answer and view.known is None
                and not view.synthesis and view.procedure is None
                and incident_of(view.issue, self.own) is None
                and mode_of(view.issue, self.own) is None
                and stretch_of(view.issue, self.own) is None
                and report_of(view.issue, self._cat_login) is None
                and task_of(view.issue, self._cat_login) is None)

    def _write_account(self: Blackboard, number: int) -> None:
        """Write the account of a record from its acts, where it differs
        from what is there. A failure here never loses a reply: the reply is
        already written, and the next change writes the account again."""
        try:
            view = self._view(number)
            if not self._has_an_account(view):
                return
            asked = markers.find(markers.ASK, view.issue.body) or {}
            request = asked.get("request") if isinstance(asked.get("request"), dict) else None
            text = account_text(view, request, f"https://github.com/{self.ledger_name}/issues", self._cats_words(view))
            body = in_body(view.issue.body, text)
            if body != view.issue.body:
                self.ledger.edit_issue(number, view.issue.title, body)
        except Exception as err:  # noqa: BLE001 -- said in the log; written again at the next change
            self.note("account-not-written", request={"repository": self.ledger_name, "number": number},
                      error_class=type(err).__name__)

    def _cats_words(self: Blackboard, view: View) -> dict[str, Any]:
        """cat's own sentences for this account: why the work matters, which
        of its acts are the points of interest, and what else is relevant.
        The newest reading on the record is the one it carries; with none,
        the account stands on the rendering alone."""
        for _, reply in reversed(view.replies):
            if reply.enacted and reply.commentary is not None:
                one = reply.commentary
                return {"why": one.why or "", "points": list(one.points or []),
                        "relevance": list(one.relevance or [])}
        return {}

    def _commentary(self: Blackboard, view: View, answers: str, who: model.Actor, ask: model.Ask) -> None:
        """cat's reading of a record, placed in its account. The blackboard
        does not read it for truth: the group is trusted, and cat is not a
        runner. It checks only that there is a record to read and that the
        reading says something."""
        operation = "record_commentary"
        said = ask.commentary
        if who.actor_class == "runner":
            self._refuse(view, answers, who, operation, "commentary.not-for-a-runner")
        elif not self._has_an_account(view):
            self._refuse(view, answers, who, operation, "commentary.no-account")
        elif said is None or not (said.why or said.points or said.relevance):
            self._refuse(view, answers, who, operation, "commentary.says-nothing")
        else:
            kept = said.model_copy(update={"kind": "Commentary", "contract_version": CONTRACT_VERSION,
                                           "written_by": who, "source": answers, "at": self.now()})
            self._say(view, "commentary-recorded", answers=answers, who=who, operation=operation, commentary=kept)

    def _choice(self: Blackboard, view: View, answers: str, who: model.Actor, ask: model.Ask) -> None:
        """Why a cycle of autonomous mode gave this line of work its
        attention, in cat's own words, placed in the account of that work.

        A stretch is cat's own concept and has no record on the ledger: what
        a cycle read, wrote and spent stays with cat, and only the sentence
        that explains a choice is written here, where a reader of the work
        will look for it. Every cycle that chose this line is kept beside the
        others, unlike cat's reading of a record, where the newest replaces
        the one before: attention over time is what a meeting reviews.
        """
        operation = "record_choice"
        lead = ask.lead
        if who.actor_class != "cat":
            self._refuse(view, answers, who, operation, "choice.not-from-cat")
        elif lead is None or not lead.why.strip() or ask.cycle is None:
            self._refuse(view, answers, who, operation, "choice.says-nothing")
        elif not self._has_an_account(view):
            # An incident, work under a procedure: a text the blackboard
            # writes whole, with no account to put a reading in.
            self._refuse(view, answers, who, operation, "choice.no-account")
        else:
            self._say(view, "line-chosen", answers=answers, who=who, operation=operation,
                      cycle=ask.cycle, lead=lead)
