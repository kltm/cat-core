"""A kit: expertise for a runner, in the form of a skill.

A kit is a directory whose `SKILL.md` begins with YAML front matter and
goes on with the expertise itself, in the Agent Skills format
(agentskills.io/specification, read 2026-12-09): `name`, in lower-case
letters, digits, and single hyphens, the same as the directory's name;
`description`, what the kit is for and when to use it, which is what cat or
a person chooses it by. Other files may sit beside it. What this system
adds is kept in the format's own `metadata` map, whose keys and values are
text: `cat-core.classes` names the runner classes the kit is for, separated
by spaces.

Nothing here reads a repository or a disk: it is given text.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import yaml

from .validator import CONTRACT_VERSION, Failed

#: The file every kit has, and the directory kits are kept under in a repository.
MAIN = "SKILL.md"
DIRECTORY = "kits"
#: A repository's index of its kits, at its root.
INDEX = "index.json"
#: The key, in a kit's `metadata`, for the runner classes it is for.
CLASSES = "cat-core.classes"

NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
MAX_NAME = 64
MAX_DESCRIPTION = 1024
_FRONT = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)


@dataclass(frozen=True)
class Kit:
    name: str
    description: str
    #: The runner classes it is for; none named means any.
    classes: tuple[str, ...]
    #: The expertise: everything after the front matter.
    body: str


def is_name(name: Any) -> bool:
    return isinstance(name, str) and len(name) <= MAX_NAME and NAME.fullmatch(name) is not None


def parse(text: str, directory: str | None = None) -> tuple[Kit | None, list[Failed]]:
    """A kit from the text of its `SKILL.md`, or what is wrong with it.
    `directory` is the name of the directory it is in, which its own name
    must be."""
    found = _FRONT.match(text or "")
    if found is None:
        return None, [Failed("kit.no-front-matter", MAIN)]
    try:
        front = yaml.safe_load(found.group(1))
    except yaml.YAMLError:
        front = None
    if not isinstance(front, dict):
        return None, [Failed("kit.front-matter-not-readable", MAIN)]
    failed: list[Failed] = []
    name, description, metadata = front.get("name"), front.get("description"), front.get("metadata") or {}
    if not is_name(name):
        failed.append(Failed("kit.name-not-valid", "name"))
    elif directory is not None and name != directory:
        failed.append(Failed("kit.name-not-its-directory", "name"))
    if not isinstance(description, str) or not description.strip():
        failed.append(Failed("kit.description-missing", "description"))
    elif len(description) > MAX_DESCRIPTION:
        failed.append(Failed("kit.description-too-long", "description"))
    if not isinstance(metadata, dict) or not all(
            isinstance(key, str) and isinstance(value, str) for key, value in metadata.items()):
        failed.append(Failed("kit.metadata-not-text", "metadata"))
        metadata = {}
    if failed:
        return None, failed
    return Kit(name=str(name), description=str(description).strip(),
               classes=tuple(str(metadata.get(CLASSES) or "").split()), body=text[found.end():].strip()), []


def entry(kit: Kit, path: str) -> dict[str, Any]:
    """A kit as its repository's index lists it."""
    made: dict[str, Any] = {"name": kit.name, "description": kit.description, "path": path}
    if kit.classes:
        made["classes"] = list(kit.classes)
    return made


def index(entries: list[dict[str, Any]]) -> dict[str, Any]:
    """A repository's index of its kits, in the order of their names."""
    return {"kind": "KitIndex", "contract_version": CONTRACT_VERSION,
            "kits": sorted(entries, key=lambda one: one["name"])}
