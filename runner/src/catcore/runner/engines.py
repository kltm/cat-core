"""Engines: what does a run's work, under a class's contract.

An engine is given the Brief and a way to read a page, and returns
statements with their receipts and the pages as read. The harness around it
is the same for every engine.

`first-sentence` uses no model. It reads each page the Brief allows and
reports the page's first sentence as a finding, quoted exactly. It exists so
that the whole path of a run (launch, receipts, the Result, the verdict) can
be tried before any model is in it. `careless`, `stubborn`, and `slow` are
for trying the blackboard: the first leaves its receipts out until its Result
is sent back, the second leaves them out even then, and the third waits
before it works, so that a run can be ended from outside.
"""
from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Any
from urllib.request import Request, urlopen

from catcore.contracts import model

MAX_PAGE_BYTES = 2_000_000


class EngineFailure(Exception):
    """The engine could not do the work. `cause` is one of the causes a
    runner can report about itself."""

    def __init__(self, cause: str) -> None:
        super().__init__(cause)
        self.cause = cause


@dataclass
class Page:
    reference: str
    text: str
    read_at: str


@dataclass
class Work:
    summary: str
    statements: list[dict[str, Any]] = field(default_factory=list)
    read: list[dict[str, Any]] = field(default_factory=list)
    #: Files the run leaves, by their path under the run's directory.
    files: dict[str, bytes] = field(default_factory=dict)


Fetch = Callable[[str], Page]


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in ("script", "style", "noscript", "svg", "head"):
            self._skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript", "svg", "head") and self._skip:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def text_of(html: str) -> str:
    parser = _Text()
    parser.feed(html)
    return re.sub(r"[ \t\r\f\v]+", " ", re.sub(r"\s*\n\s*", "\n", " ".join(parser.parts))).strip()


def fetch(reference: str) -> Page:
    """Read a public page: its text, and when it was read."""
    if not reference.startswith(("https://", "http://")):
        raise EngineFailure("setup")
    request = Request(reference, headers={"User-Agent": "cat-core-runner"})
    try:
        with urlopen(request, timeout=30) as reply:
            raw = reply.read(MAX_PAGE_BYTES + 1)
    except OSError as err:
        raise EngineFailure("service-error") from err
    if len(raw) > MAX_PAGE_BYTES:
        raise EngineFailure("unknown")
    text = text_of(raw.decode("utf-8", errors="replace"))
    return Page(reference=reference, text=text, read_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))


# A sentence may run over line ends: the quote is taken as it stands in the
# text as read, line ends included, so that it is found there exactly.
_SENTENCE = re.compile(r"[A-Z][^.!?]{40,400}[.!?](?=\s)")


def first_sentence(brief: model.Brief, read_page: Fetch, run_dir: str, *, receipts: bool = True) -> Work:
    references = list((brief.limits.may_read if brief.limits else None) or [])
    if not references:
        raise EngineFailure("setup")
    import hashlib

    work = Work(summary="")
    for index, reference in enumerate(references, start=1):
        page = read_page(reference)
        match = _SENTENCE.search(page.text)
        if match is None:
            continue
        quote = match.group(0)
        name = f"sources/page-{index}.txt"
        content = page.text.encode()
        digest = hashlib.sha256(content).hexdigest()
        work.files[name] = content
        work.read.append({"reference": reference, "path": f"{run_dir}/{name}", "sha256": digest,
                          "read_at": page.read_at, "standing": "open-web"})
        statement: dict[str, Any] = {"id": f"s{index}", "label": "finding",
                                     "text": f"The page at {reference} opens by saying: {quote}"}
        if receipts:
            statement["receipts"] = [{
                "claim": f"The page says: {quote}",
                "reference": reference,
                "quote": quote,
                "read_at": page.read_at,
                "source": {"path": f"{run_dir}/{name}", "sha256": digest},
                "standing": "open-web",
            }]
        work.statements.append(statement)
    if not work.statements:
        raise EngineFailure("no-output")
    count = len(work.statements)
    work.summary = f"Read {len(work.read)} page(s) and report the first sentence of {count}, each quoted exactly."
    return work


class Engine:
    """An engine by name. `work` does the run's work; `answer` does it again
    once, knowing the checks its Result failed."""

    def __init__(self, name: str, sleep: Callable[[float], None] = time.sleep) -> None:
        if name not in ("first-sentence", "careless", "stubborn", "slow"):
            raise EngineFailure("setup")
        self.name = name
        self._sleep = sleep

    def work(self, brief: model.Brief, read_page: Fetch, run_dir: str) -> Work:
        if self.name == "slow":
            self._sleep(600)
        return first_sentence(brief, read_page, run_dir, receipts=self.name not in ("careless", "stubborn"))

    def answer(self, brief: model.Brief, read_page: Fetch, run_dir: str, failed: list[str]) -> Work:
        return first_sentence(brief, read_page, run_dir, receipts=self.name != "stubborn")
