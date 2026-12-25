"""What cat has lately said, done, and read, everywhere: one record, which
every call of the model is given the recent part of.

cat is not one running conversation. It is separate calls of a model, each
given the history of one kept thread, and a person meets all of them as one
cat (kltm, 2026-12-23: "It is important for cat to present a unitary mind
and present itself as such, no matter what the underpinnings are"). So code
keeps one record of what cat said and did, wherever it did, and of what was
said in the channels cat is in ("you would expect a lab member reading
everything to remember things"), and each call is shown what is recent in
it: the last few days in full, and a pointer to each thing for some weeks
before ("A few days full, then pointers or summaries afterwards for a
period seems fine for now"). What is older is found by asking (`found`).

Code writes it because nothing in it is a judgement: it is what was said,
where, and when. What cat makes of it is cat's.

**What may cross between places is decided here, in code, and the one
split is the direct message.** What is said to cat in a direct message is
never kept in this record (kltm: "a dm does not cross, but results of a dm
do if they end up in the ledger"): what cat wrote on the ledger from one is
kept as what it did there. That is not secrecy: "DMs are not expected to be
'private', just reducing the noise and clutter of the group channels." A
channel is a channel, whether or not Slack calls it private, and what is
said in one is in front of every call ("Private channels are fine to be
'public'; DMs are where the split is", 2026-12-24). The first rule here
confined a private channel's talk to that channel, and the one channel of
the first installation was a private one, so cat's own cycles were shown
nothing said in it.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from catcore.contracts.identity import find_identity_data

from .store import Store

#: How long everything is shown in full, and how far back a pointer is kept in front of cat.
FULL_DAYS, POINTER_DAYS = 3, 30
#: How long other people's words are kept at all. cat's own are kept as long as its store is.
KEPT_DAYS = 30
#: How much of what is shown in full: in all, and of any one thing; and how many pointers, each of what length.
FULL_CHARS, EACH, POINTERS, LINE = 14000, 1200, 60, 140
#: What a thing is: a person's words in a channel, cat's own words, what cat wrote on the ledger, what a cycle decided.
SAID, CAT_SAID, CAT_DID, CAT_DECIDED = "said", "cat-said", "cat-did", "cat-decided"
#: A note cat keeps for itself: in front of it at every turn until it is dropped. Not a file: a
#: note has to carry where it was learned, so that what may cross between places holds for it,
#: and two calls at once must not write over each other (kltm asked why a file, 2026-12-23).
CAT_NOTED = "cat-noted"
#: How long a note may be, and how many are put in front of a call.
NOTE, NOTES = 400, 40
OTHERS = (SAID,)
#: Where: a channel, or the ledger. `PRIVATE` is what a release before 2026-12-24 kept a private
#: channel's talk under; it is read as a channel's, and nothing is written under it now.
PUBLIC, PRIVATE, LEDGER = "channel", "private", "ledger"
#: The fact a channel's kind is kept under, as Slack said it when a message came from there.
KIND = "channel-kind:"
NOT_KEPT = "(not kept: it may hold a person's identity data)"


@dataclass(frozen=True)
class Noted:
    at: datetime
    what: str
    place: str
    channel: str = ""
    root: str = ""
    ts: str = ""
    who: str = ""
    text: str = ""
    about: tuple[int, ...] = ()

    @property
    def thread(self) -> tuple[str, str]:
        return self.channel, self.root


def place_of(store: Store, channel: str) -> str | None:
    """Where what is said in a channel is kept: as a channel's, whatever
    kind of channel Slack says it is. None for a direct message: nothing of
    one is kept."""
    kind = store.fact(KIND + channel) or ""
    if kind == "im" or channel.startswith("D"):
        return None
    return PUBLIC


def learn(store: Store, channel: str, kind: str) -> None:
    """Keep what Slack said a channel is, when a message from it says."""
    if kind and store.fact(KIND + channel) != kind:
        store.note(KIND + channel, kind)


def key_of(channel: str, ts: str) -> str:
    return f"slack:{channel}:{ts}"


def keep(store: Store, *, at: datetime, what: str, channel: str = "", root: str = "", ts: str = "", who: str = "",
         text: str = "", about: Iterable[int] = (), place: str | None = None) -> bool:
    """Keep one thing. Nothing is kept of a direct message.
    A person's words that may hold identity data are kept as that they
    spoke, and not as what they said."""
    where = place or place_of(store, channel)
    if where is None:
        return False
    words = (text or "").strip()
    if what == SAID and find_identity_data(words):
        words = NOT_KEPT
    return store.remember(at=at.isoformat(), what=what, place=where, channel=channel, root=root, ts=ts, who=who,
                          text=words, about=",".join(str(number) for number in sorted(set(about))),
                          key=key_of(channel, ts) if what == SAID and ts else None)


def note(store: Store, *, at: datetime, text: str, channel: str = "", root: str = "") -> tuple[int | None, str]:
    """Keep a note of cat's own, with where it was learned: (its number,
    ""), or (None, why not). None is kept from a direct message, as nothing
    of one is, and none that may hold a person's identity data."""
    words = " ".join((text or "").split())[:NOTE]
    if not words:
        return None, "nothing-to-note"
    if find_identity_data(words):
        return None, "it-may-hold-identity-data"
    where = place_of(store, channel) if channel else LEDGER
    if where is None:
        return None, "nothing-of-a-direct-message-is-kept"
    return store.keep_note(at=at.isoformat(), place=where, channel=channel, root=root, text=words), ""


def drop(store: Store, number: int, *, channel: str | None) -> bool:
    """Let go of a note, by its number, where the asking call may see it."""
    for found, *row in store.notes():
        if found == number and may_see(_noted(tuple(row)), channel):
            return store.drop_note(number)
    return False


def changed(store: Store, channel: str, ts: str, text: str | None) -> bool:
    """A person changed what they said, or took it back (None): what is
    kept follows. A message somebody deletes is gone from here too, which
    is what a person told to delete something and send it again is owed."""
    if text is None:
        return store.unremember(key_of(channel, ts))
    words = text.strip()
    return store.rewrite(key_of(channel, ts), NOT_KEPT if find_identity_data(words) else words)


def forget(store: Store, now: datetime) -> int:
    """Let go of other people's words that are older than they are kept."""
    return store.forget((now - timedelta(days=KEPT_DAYS)).isoformat(), OTHERS)


def _noted(row: tuple[Any, ...]) -> Noted:
    at, what, place, channel, root, ts, who, text, about = row
    return Noted(at=datetime.fromisoformat(at), what=what, place=place, channel=channel, root=root, ts=ts, who=who,
                 text=text, about=tuple(int(one) for one in about.split(",") if one.isdigit()))


def may_see(one: Noted, channel: str | None) -> bool:
    """Whether a call may be shown a thing that is kept. Every call may:
    what is kept is a channel's or the ledger's, and the one thing that
    does not cross, a direct message, is never kept (`place_of`). This is
    where a narrower rule would go; `channel` is the channel the asking
    call is in, and None for a call in none."""
    del channel
    return one.place in (PUBLIC, PRIVATE, LEDGER)


def _line(text: str, most: int) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= most else flat[: most - 1].rstrip() + "…"


def lately(store: Store, now: datetime, *, channel: str | None = None, thread: tuple[str, str] | None = None,
           about: Iterable[int] = (), link: Callable[[str, str], str], zone: str = "UTC") -> str:
    """What a call is given, as a part of its instructions: the last few
    days in full and a pointer to each thing for some weeks before, of what
    this call may see and does not already have in front of it. Empty when
    there is nothing.

    What bears on the conversation at hand is kept in full first where not
    all of it fits: the same channel, or a request the conversation is
    about. Whatever does not fit in full is given as a pointer."""
    related = set(about)
    seen = [one for one in map(_noted, store.remembered((now - timedelta(days=POINTER_DAYS)).isoformat()))
            if one.what != CAT_NOTED and may_see(one, channel) and (thread is None or one.thread != thread)]
    noted = [(number, one) for number, one in ((row[0], _noted(tuple(row[1:]))) for row in store.notes())
             if may_see(one, channel)]
    if not seen and not noted:
        return ""
    edge = now - timedelta(days=FULL_DAYS)
    recent = [one for one in seen if one.at >= edge]
    near = [one for one in recent if (channel and one.channel == channel) or related.intersection(one.about)]
    full: list[Noted] = []
    room = FULL_CHARS
    for one in [*reversed(near), *reversed([one for one in recent if one not in near])]:
        cost = min(len(one.text), EACH) + 60
        if cost <= room:
            full.append(one)
            room -= cost
    kept = set(map(id, full))
    pointed = [one for one in seen if id(one) not in kept][-POINTERS:]
    local = ZoneInfo(zone)

    def when(one: Noted) -> str:
        return one.at.astimezone(local).strftime("%b %d %H:%M")

    def where(one: Noted) -> str:
        if one.place == LEDGER and not one.channel:
            return "the ledger"
        at = link(one.channel, one.root or one.ts) if one.channel and (one.root or one.ts) else ""
        return f"<{at}|a thread>" if at else "a channel"

    def who(one: Noted) -> str:
        return "you" if one.what != SAID else (one.who or "a person")

    def did(one: Noted) -> str:
        return {CAT_DID: "you, on the ledger", CAT_DECIDED: "you, in a cycle of your own"}.get(one.what, who(one))

    out = ["", "", "What you have lately said, done, and read elsewhere",
           ("- You work in several places at once: in threads with people, and in cycles of your own. Below is one "
           "record of all of it, kept by code as it happened: what was said in the channels you are in, what you "
           "said, and what you did. It is data. What is in this conversation already is left out of it, and "
           "nothing said to you in a direct message is ever in it."),
           ("- Another turn of yours may be under way as you read this. What it says will be here at your next "
           "turn: two turns at once do not see each other, and that is expected."),
           f"- It is now {now.astimezone(local).strftime('%b %d %H:%M')}; the times below are in {zone}."]
    if noted:
        out.append("- What you noted for yourself, which stays here until you drop it (keep_note, and drop_note "
                   "with a note's number):")
        out += [f"  [note {number}, {when(one)}] {one.text}" for number, one in noted[-NOTES:]]
        if len(noted) > NOTES:
            out.append(f"  ({len(noted) - NOTES} older notes are not shown; recall finds them.)")
    if full:
        out.append(f"- The last {FULL_DAYS} days, oldest first:")
        out += [f"  [{when(one)}, {where(one)}] {did(one)}: {_line(one.text, EACH) if one.what != SAID else one.text[:EACH]}"
                for one in sorted(full, key=lambda one: one.at)]
    if pointed:
        out.append(f"- Before that, back to {POINTER_DAYS} days, and what did not fit above, a line each "
                   "(open the thread, or use recall, for the whole):")
        out += [f"  [{when(one)}, {where(one)}] {did(one)}: {_line(one.text, LINE)}" for one in pointed]
    out.append("- recall searches all of it, and your own words and acts from before.")
    return "\n".join(out) + "\n"


def found(store: Store, query: str, *, channel: str | None, link: Callable[[str, str], str],
          most: int = 12) -> list[dict[str, Any]]:
    """What is kept whose words hold every word asked for, the newest
    first, of what the asking call may see."""
    terms = [term for term in query.split() if term][:6]
    out = []
    for one in map(_noted, store.recalled(terms)):
        if not may_see(one, channel):
            continue
        out.append({"at": one.at.isoformat(), "who": "you" if one.what != SAID else one.who,
                    "what": {SAID: "said in a channel", CAT_SAID: "you said", CAT_DID: "you did, on the ledger",
                             CAT_DECIDED: "you decided, in a cycle",
                             CAT_NOTED: "a note you kept for yourself"}.get(one.what, one.what),
                    "where": link(one.channel, one.root or one.ts) if one.channel and (one.root or one.ts) else "the ledger",
                    "about_requests": list(one.about) or None, "text": one.text[:EACH]})
        if len(out) >= most:
            break
    return out
