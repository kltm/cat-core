"""The hidden markers on the ledger: a typed input, and the blackboard's reply.

A marker is an HTML comment at the end of an issue's body or of a comment:

    <!-- cat:ask {"kind": "Ask", ...} -->       what its writer asks for
    <!-- cat:reply {"kind": "Reply", ...} -->   what the blackboard did
    <!-- cat:incident {"kind": "Incident", ...} -->   an item under containment,
                                                in the body of the issue the
                                                blackboard opens for it

The text above a marker is for people. Inside a marker `<`, `>`, and `&` are
written as JSON escapes, so the marker's end cannot occur within it.

A marker, or a command, inside a quotation or a fenced block is quoted
material and is not read: only its writer's own words count.
"""
from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel

ASK = "cat:ask"
REPLY = "cat:reply"
INCIDENT = "cat:incident"
MODE = "cat:mode"
STRETCH = "cat:stretch"

#: The commands that need no marker: a line that is one of these. The last
#: two answer an incident, on the incident's own issue.
COMMANDS = ("/go", "/stop", "/retry", "/dismiss", "/remove")

_MARKER = re.compile(r"<!--\s*(cat:[a-z]+)\s+(\{.*?\})\s*-->", re.DOTALL)
_FENCE = re.compile(r"^(```|~~~)")
_ESCAPES = str.maketrans({"<": "\\u003c", ">": "\\u003e", "&": "\\u0026"})


def encode(tag: str, obj: BaseModel | dict[str, Any]) -> str:
    """The marker for a structure."""
    data = json.loads(obj.model_dump_json(exclude_none=True)) if isinstance(obj, BaseModel) else obj
    text = json.dumps(data, sort_keys=True, separators=(",", ":")).translate(_ESCAPES)
    return f"<!-- {tag} {text} -->"


def own_words(text: str) -> str:
    """A text without its quotations and fenced blocks."""
    out: list[str] = []
    fenced = False
    for line in (text or "").splitlines():
        stripped = line.lstrip()
        if _FENCE.match(stripped):
            fenced = not fenced
            continue
        if fenced or stripped.startswith(">"):
            continue
        out.append(line)
    return "\n".join(out)


def quoted(text: str) -> str:
    """What a text quotes: its quotations and its fenced blocks, without the
    marks. The complement of `own_words`."""
    out: list[str] = []
    fenced = False
    for line in (text or "").splitlines():
        stripped = line.lstrip()
        if _FENCE.match(stripped):
            fenced = not fenced
            continue
        if fenced:
            out.append(line)
        elif stripped.startswith(">"):
            out.append(stripped.lstrip("> "))
    return "\n".join(out)


def find(tag: str, text: str) -> dict[str, Any] | None:
    """The last marker of this kind in a text's own words, or None. A marker
    whose content is not a JSON object is not one."""
    found = None
    for match in _MARKER.finditer(own_words(text)):
        if match.group(1) != tag:
            continue
        try:
            data = json.loads(match.group(2))
        except ValueError:
            continue
        if isinstance(data, dict):
            found = data
    return found


def without(text: str) -> str:
    """A text with its markers taken out: the part people read."""
    return _MARKER.sub("", text or "").rstrip()


#: The commands of the issue that holds the installation's mode, each with the
#: operation it asks for and, for a change of mode, the mode. They mean
#: something on that issue only.
MODE_COMMANDS = {"/autonomous": ("set_mode", "autonomous"), "/event-driven": ("set_mode", "event-driven"),
                 "/meeting": ("interrupt", None), "/report": ("request_report", None), "/clear": ("clear_report", None)}


def mode_command(text: str) -> str | None:
    """The command of the mode's issue a text gives in its own words, or
    None. When a text gives several, the one that stops the most counts:
    event-driven, then a meeting."""
    seen = {line.strip().strip("`").strip() for line in own_words(text).splitlines()} & set(MODE_COMMANDS)
    return next((word for word in ("/event-driven", "/meeting", "/clear", "/autonomous", "/report") if word in seen), None)


#: The commands that mark a record, or the line that descends from it: each
#: with the mark and, for heat, how far it moves. What else the comment
#: says is the reason.
MARK_COMMANDS = {"/keep": ("keep", None), "/avoid": ("avoid", None), "/hotter": ("heat", 2), "/cooler": ("heat", -2),
                 "/unmark": ("clear", None)}
#: The commands a person answers a record of what is known not to be so with.
KNOWN_COMMANDS = {"/confirm": "confirmed", "/withdraw": "withdrawn"}


def worded(text: str, commands: dict[str, Any]) -> tuple[str, str] | None:
    """One of a set of commands, when a text gives it on a line by itself
    in its own words, with what else the text says. None when it gives
    none of them. Of several, the first counts."""
    found = None
    rest: list[str] = []
    for line in own_words(without(text)).splitlines():
        word = line.strip().strip("`").strip()
        if found is None and word in commands:
            found = word
        else:
            rest.append(line)
    return (found, "\n".join(rest).strip()) if found is not None else None


def command(text: str) -> str | None:
    """The command a text gives in its own words, or None. A command is a
    line by itself, plain or as inline code. When a text gives several, a
    stop is the one that counts; of the two answers to an incident, the one
    that destroys nothing."""
    seen = set()
    for line in own_words(text).splitlines():
        word = line.strip().strip("`").strip()
        if word in COMMANDS:
            seen.add(word)
    for word in ("/stop", "/retry", "/go", "/dismiss", "/remove"):
        if word in seen:
            return word
    return None
