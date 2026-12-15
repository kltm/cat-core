"""The group's corpus: what it has written that cat may read.

A manifest in the installation's `cat-operations` names the sources, and
each source is a repository of the organization, or a directory inside one.
Cat reads the files through the same adapter it reads everything else with,
at the commit each repository is at, so nothing is mirrored and nothing
goes stale without being seen.

What a source's **standing** says is how far what it holds may be leaned on:

- `knowledge-base` — the group's own settled statements. Its word stands.
- `corpus` — the group's documents. What they say is the group's position
  at the time they were written.
- `preferred` — sources the group trusts but did not write.
- `open-web` — anything else. Quoted, never asserted.

**C-BRAIN has no corpus** (kltm, 2026-12-15: "no repos besides things
available in the org and no documents to speak of ... we may add these
things later"). So the one thing this can be shown doing there is the
honest negative: saying that the corpus holds nothing on a question, and
what was looked through. That is worth having by itself — the group's
earlier cat's standing failure was saying the corpus lacked something it
held, which is the same sentence told wrongly.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

import yaml

#: The manifest, beside the settings in the installation's cat-operations.
PATH = "corpus.yaml"
#: What a standing may be, strongest first.
STANDINGS = ("knowledge-base", "corpus", "preferred", "open-web")
#: What a file is read as text from. Anything else is named and not read.
SUFFIXES = (".md", ".txt", ".yaml", ".yml", ".json", ".csv", ".rst")
#: How much of one file is held, and how long a passage of it is.
MAX_FILE_CHARS = 400_000
PASSAGE_CHARS = 6_000
#: How many files one source holds, and how many lines a grep returns.
MAX_FILES = 2_000
GREP_LINES = 80


@dataclass(frozen=True)
class Source:
    """One thing the group has told cat it may read."""

    name: str
    repository: str
    #: The directory inside it, or empty for the whole of it.
    directory: str = ""
    standing: str = "corpus"
    #: What it is, in the group's words, for cat to know what it is reading.
    about: str = ""

    @property
    def where(self) -> str:
        return f"{self.repository}/{self.directory}".rstrip("/")


@dataclass
class Corpus:
    """The sources, and what has been read of them."""

    sources: tuple[Source, ...] = ()
    #: The text of each file read, by `<source>/<path>`.
    files: dict[str, str] = field(default_factory=dict)
    #: The commit each source's repository was read at.
    read_at: dict[str, str] = field(default_factory=dict)
    #: Why a source could not be read, by name.
    failed: dict[str, str] = field(default_factory=dict)

    @property
    def empty(self) -> bool:
        return not self.files

    def source(self, name: str) -> Source | None:
        return next((one for one in self.sources if one.name == name), None)


def read_manifest(text: str | bytes | None) -> tuple[Source, ...]:
    """The sources a manifest names. A manifest that cannot be read names
    none: cat then has no corpus, which is the state that claims least."""
    if not text:
        return ()
    try:
        data = yaml.safe_load(text if isinstance(text, str) else text.decode("utf-8", errors="replace"))
    except yaml.YAMLError:
        return ()
    if not isinstance(data, dict):
        return ()
    out: list[Source] = []
    for one in data.get("sources") or []:
        if not isinstance(one, dict):
            continue
        name = str(one.get("name") or "").strip()
        repository = str(one.get("repository") or "").strip()
        if not name or "/" not in repository:
            continue
        standing = str(one.get("standing") or "corpus").strip()
        out.append(Source(name=name, repository=repository,
                          directory=str(one.get("directory") or "").strip("/"),
                          standing=standing if standing in STANDINGS else "corpus",
                          about=str(one.get("about") or "").strip()[:300]))
    return tuple(out)


def _readable(path: str) -> bool:
    return path.lower().endswith(SUFFIXES)


def load(sources: Iterable[Source], *, files: Callable[[str, str, str | None], Mapping[str, int]],
         read: Callable[[str, str, str | None], bytes | None],
         head: Callable[[str], str]) -> Corpus:
    """Read every source, each at the commit its repository is at now."""
    made = Corpus(sources=tuple(sources))
    for one in made.sources:
        try:
            at = head(one.repository)
            held = files(one.repository, one.directory, at)
        except Exception as err:  # noqa: BLE001 -- a source that cannot be read is said, and the rest are read
            made.failed[one.name] = type(err).__name__
            continue
        made.read_at[one.name] = at
        for path in sorted(held)[:MAX_FILES]:
            if not _readable(path):
                continue
            # What a listing gives is each path *within* the directory, and
            # what a read wants is the path from the repository's root.
            whole = f"{one.directory}/{path}".lstrip("/") if one.directory else path
            try:
                raw = read(one.repository, whole, at)
            except Exception as err:  # noqa: BLE001
                made.failed[f"{one.name}/{whole}"] = type(err).__name__
                continue
            if raw is None:
                continue
            made.files[f"{one.name}/{whole}"] = raw.decode("utf-8", errors="replace")[:MAX_FILE_CHARS]
    return made


def passages(corpus: Corpus, *, chars: int = PASSAGE_CHARS) -> dict[str, tuple[str, str, str]]:
    """The corpus as units for the index: each passage by its id, with its
    text, what a reader is shown of it, and its source's standing.

    A long file is cut at a blank line rather than mid-sentence, so a
    passage reads as something written.
    """
    out: dict[str, tuple[str, str, str]] = {}
    for where, text in sorted(corpus.files.items()):
        name = where.partition("/")[0]
        source = corpus.source(name)
        standing = source.standing if source is not None else "corpus"
        parts = _cut(text, chars)
        for at, part in enumerate(parts, start=1):
            which = f"corpus:{where}" + (f"#{at}" if len(parts) > 1 else "")
            shown = where + (f" (part {at} of {len(parts)})" if len(parts) > 1 else "")
            out[which] = (part, shown, standing)
    return out


def _cut(text: str, chars: int) -> list[str]:
    if len(text) <= chars:
        return [text] if text.strip() else []
    parts: list[str] = []
    rest = text
    while len(rest) > chars:
        room = rest[:chars]
        at = room.rfind("\n\n")
        if at < chars // 2:
            at = room.rfind("\n")
        if at < chars // 2:
            at = chars
        parts.append(rest[:at].strip())
        rest = rest[at:]
    if rest.strip():
        parts.append(rest.strip())
    return [one for one in parts if one]


def grep(corpus: Corpus, words: str, *, most: int = GREP_LINES) -> list[dict[str, Any]]:
    """Every line of the corpus holding the words given, as they stand."""
    wanted = words.strip().lower()
    if not wanted:
        return []
    out: list[dict[str, Any]] = []
    for where, text in sorted(corpus.files.items()):
        for number, line in enumerate(text.splitlines(), start=1):
            if wanted in line.lower():
                out.append({"source": where, "line": number, "text": line.strip()[:400]})
                if len(out) >= most:
                    return out
    return out


def described(corpus: Corpus) -> dict[str, Any]:
    """What the corpus holds, for cat to say when asked and to know what its
    silence means."""
    by_source: dict[str, int] = {}
    for where in corpus.files:
        by_source[where.partition("/")[0]] = by_source.get(where.partition("/")[0], 0) + 1
    return {
        "sources": [{"name": one.name, "where": one.where, "standing": one.standing,
                     "about": one.about or None, "files": by_source.get(one.name, 0),
                     "read_at": corpus.read_at.get(one.name, "")[:7] or None}
                    for one in corpus.sources],
        "files_in_all": len(corpus.files),
        "could_not_read": corpus.failed or None,
        "note": ("This installation's group has written no corpus: there is nothing of its own for cat to read, "
                 "and an answer must come from somewhere else and say so."
                 if not corpus.sources else
                 "What the corpus does not hold, cat does not know from the group's own documents."),
    }
