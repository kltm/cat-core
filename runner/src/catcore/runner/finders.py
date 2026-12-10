"""Finding a few sources for a small question, with no key.

Two public places are asked, each through its own open interface: the
titles and abstracts of scholarly articles (Europe PMC's search, most cited
first), and a general encyclopedia (Wikipedia). What comes back is text to
read and quote, each with the address a person can open to see the same
text. Both interfaces were asked for their form on 2026-12-10; the fields
read here are the ones they returned then.

A run asks each place a handful of times at most, and names itself.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from .engines import Page, text_of

#: An address -> the reply's HTTP status and bytes. Status 0: the place was not reached.
Get = Callable[[str], tuple[int, bytes]]

ARTICLES = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
ENCYCLOPEDIA = "https://en.wikipedia.org/w/api.php"
CLIENT = "cat-core-runner/0.1 (https://github.com/kltm/cat-core)"
MAX_REPLY_BYTES = 3_000_000
#: How many searches of each kind one run makes, and how much it keeps.
MAX_ARTICLE_SEARCHES, ARTICLES_A_SEARCH = 3, 4
MAX_ENCYCLOPEDIA = 2
MAX_FOUND = 8
MAX_FOUND_CHARS = 20_000
#: A keyword or phrase a search is made of: plain words, so that nothing
#: the model wrote is read as the search's own syntax.
_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .'-]{0,59}")


def get(address: str) -> tuple[int, bytes]:
    try:
        with urlopen(Request(address, headers={"User-Agent": CLIENT}), timeout=60) as reply:
            raw = reply.read(MAX_REPLY_BYTES + 1)
            return (reply.status, raw) if len(raw) <= MAX_REPLY_BYTES else (0, b"")
    except urllib.error.HTTPError as err:
        return err.code, b""
    except (OSError, ValueError):
        return 0, b""


def _stamp() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


#: How long a place that did not answer is left before it is asked once more.
AGAIN_AFTER_S = 3.0


class Asking:
    """Asking a place, once more after a wait when it does not answer with
    what was asked for; and the status of the last reply that was not."""

    def __init__(self, fetch: Get = get, sleep: Callable[[float], None] = time.sleep) -> None:
        self._fetch, self._sleep = fetch, sleep
        self.failed: int | None = None

    def __call__(self, address: str) -> dict[str, Any] | None:
        for attempt in (1, 2):
            status, raw = self._fetch(address)
            if status == 200:
                try:
                    made = json.loads(raw)
                except ValueError:
                    made = None
                if isinstance(made, dict):
                    return made
            self.failed = status
            if attempt == 1:
                self._sleep(AGAIN_AFTER_S)
        return None


def words(given: Any, most: int) -> list[str]:
    """The plain keywords or phrases among what a model gave, at most so many."""
    if isinstance(given, str):
        given = [given]
    kept = [one.strip() for one in given or [] if isinstance(one, str) and _WORD.fullmatch(one.strip())]
    return kept[:most]


def article_query(keywords: Any) -> str | None:
    """A search of titles and abstracts for articles that have every
    keyword, most cited first. None when no keyword is a plain one."""
    kept = words(keywords, 4)
    if not kept:
        return None
    return "TITLE_ABS:(" + " AND ".join(f'"{one}"' for one in kept) + ") sort_cited:y"


def articles(keywords: Any, ask: Asking | None = None, now: Callable[[], str] = _stamp) -> list[Page] | None:
    """Articles whose title or abstract has every keyword, each as its
    title, where it appeared, and its abstract. None when the place was
    not reached; empty when nothing was found or no keyword was usable."""
    query = article_query(keywords)
    if query is None:
        return []
    ask = ask or Asking()
    found = ask(ARTICLES + "?" + urlencode({"query": query, "format": "json", "resultType": "core",
                                            "pageSize": ARTICLES_A_SEARCH}))
    if found is None:
        return None
    listed = (found.get("resultList") or {}).get("result") if isinstance(found.get("resultList"), dict) else None
    pages: list[Page] = []
    for one in listed if isinstance(listed, list) else []:
        if not isinstance(one, dict):
            continue
        source, number = str(one.get("source") or ""), str(one.get("id") or "")
        abstract = text_of(str(one.get("abstractText") or ""))
        if not re.fullmatch(r"[A-Z]{2,6}", source) or not re.fullmatch(r"[A-Za-z0-9.]{1,40}", number) or not abstract:
            continue
        info = one.get("journalInfo") if isinstance(one.get("journalInfo"), dict) else {}
        journal = info["journal"].get("title") if isinstance(info.get("journal"), dict) else None
        year = f"({one['pubYear']})" if one.get("pubYear") else ""
        heading = [text_of(str(one.get("title") or "")), str(one.get("authorString") or "").rstrip("."),
                   " ".join(part for part in (str(journal or ""), year) if part)]
        text = "\n".join([*(line for line in heading if line), "", abstract])
        pages.append(Page(reference=f"https://europepmc.org/article/{source}/{number}",
                          text=text[:MAX_FOUND_CHARS], read_at=now()))
    return pages


def encyclopedia(phrase: Any, ask: Asking | None = None, now: Callable[[], str] = _stamp) -> list[Page] | None:
    """The encyclopedia's article that a phrase finds first, as plain
    text. None when the place was not reached; empty when nothing was found."""
    kept = words(phrase, 1)
    if not kept:
        return []
    ask = ask or Asking()
    found = ask(ENCYCLOPEDIA + "?" + urlencode({"action": "query", "list": "search", "srsearch": kept[0],
                                                "srlimit": 1, "format": "json", "formatversion": 2}))
    if found is None:
        return None
    hits = (found.get("query") or {}).get("search") if isinstance(found.get("query"), dict) else None
    title = hits[0].get("title") if isinstance(hits, list) and hits and isinstance(hits[0], dict) else None
    if not isinstance(title, str) or not title:
        return []
    found = ask(ENCYCLOPEDIA + "?" + urlencode({"action": "query", "prop": "extracts", "explaintext": 1,
                                                "titles": title, "redirects": 1, "format": "json",
                                                "formatversion": 2}))
    if found is None:
        return None
    listed = (found.get("query") or {}).get("pages") if isinstance(found.get("query"), dict) else None
    page = listed[0] if isinstance(listed, list) and listed and isinstance(listed[0], dict) else {}
    text, title = str(page.get("extract") or "").strip(), str(page.get("title") or title)
    if not text:
        return []
    return [Page(reference="https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_")),
                 text=f"{title}\n\n{text}"[:MAX_FOUND_CHARS], read_at=now())]


def find(plan: dict[str, Any], fetch: Get = get, now: Callable[[], str] = _stamp,
         sleep: Callable[[float], None] = time.sleep) -> tuple[list[Page], list[dict[str, Any]]]:
    """What a plan of searches finds: the pages, each once, and a note of
    each search made: what was asked, and how many it found, or that the
    place did not answer and with what status."""
    pages: dict[str, Page] = {}
    notes: list[dict[str, Any]] = []

    def looked(place: str, asked: Any, search: Callable[[Any, Asking, Callable[[], str]], list[Page] | None]) -> None:
        ask = Asking(fetch, sleep)
        found = search(asked, ask, now)
        notes.append({"place": place, "asked": asked, "found": None if found is None else len(found),
                      **({"status": ask.failed} if found is None else {})})
        for page in found or []:
            pages.setdefault(page.reference, page)

    searches = plan.get("articles") if isinstance(plan.get("articles"), list) else []
    for keywords in searches[:MAX_ARTICLE_SEARCHES]:
        kept = words(keywords, 4)
        if kept:
            looked("articles", kept, articles)
    phrases = plan.get("encyclopedia") if isinstance(plan.get("encyclopedia"), list) else []
    for phrase in phrases[:MAX_ENCYCLOPEDIA]:
        kept = words(phrase, 1)
        if kept:
            looked("encyclopedia", kept[0], encyclopedia)
    return list(pages.values())[:MAX_FOUND], notes
