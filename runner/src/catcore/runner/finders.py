"""Finding a few sources for a small question.

Two public places are asked with no key, each through its own open
interface: the titles and abstracts of scholarly articles (Europe PMC's
search, most cited first), and a general encyclopedia (Wikipedia). Both
interfaces were asked for their form on 2026-12-10; the fields read here
are the ones they returned then.

Where the installation gives its runs a web search, the web is asked too
(Tavily's search, with the pages' text; its documentation was read on
2026-12-10). It is for a look-up: two searches a run at most, three pages
a search.

What comes back from each place is text to read and quote, with the
address a person can open to see the same text. A run asks each place a
handful of times at most, and names itself. The search's key is put in one
header and is printed, logged, and written nowhere.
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

from .engines import MAX_PAGE_BYTES, Page, text_of

#: An address -> the reply's HTTP status and bytes. Status 0: the place was not reached.
Get = Callable[[str], tuple[int, bytes]]
#: An address and what is sent to it -> the reply's HTTP status and bytes.
Post = Callable[[str, dict[str, Any]], tuple[int, bytes]]

ARTICLES = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
#: The whole text of an article the same place holds openly, by the article's number there.
FULL_TEXT = "https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
#: The addresses of one record at that place: the form a search here gives
#: (`article_address`), and the forms people give for the same record.
_A_RECORD = re.compile(r"https?://(?:www\.)?europepmc\.org/(?:article|abstract)/([A-Za-z]{2,6})/([A-Za-z0-9.]{1,40})/?"
                       r"(?:[?#]\S*)?")
_AN_OPEN_ARTICLE = re.compile(r"https?://(?:www\.)?europepmc\.org/articles?/(PMC[0-9]{1,12})/?(?:[?#]\S*)?")
ENCYCLOPEDIA = "https://en.wikipedia.org/w/api.php"
WEB = "https://api.tavily.com/search"
CLIENT = "cat-core-runner/0.1 (https://github.com/kltm/cat-core)"
MAX_REPLY_BYTES = 3_000_000
#: How many searches of each kind one run makes, and how much it keeps.
MAX_ARTICLE_SEARCHES, ARTICLES_A_SEARCH = 3, 4
MAX_ENCYCLOPEDIA = 2
MAX_WEB_SEARCHES, PAGES_A_WEB_SEARCH = 2, 3
#: The most pages a run keeps from each place, so that none crowds out another.
MOST_FROM = {"articles": 6, "encyclopedia": 2, "web": 4}
MAX_WEB_QUERY = 200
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


def poster(key: str) -> Post:
    """Sending to the web search, with the installation's key."""

    def post(address: str, body: dict[str, Any]) -> tuple[int, bytes]:
        request = Request(address, data=json.dumps(body).encode(), method="POST",
                          headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}",
                                   "User-Agent": CLIENT})
        try:
            with urlopen(request, timeout=60) as reply:
                raw = reply.read(MAX_REPLY_BYTES + 1)
                return (reply.status, raw) if len(raw) <= MAX_REPLY_BYTES else (0, b"")
        except urllib.error.HTTPError as err:
            return err.code, b""
        except (OSError, ValueError):
            return 0, b""

    return post


def _stamp() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


#: How long a place that did not answer is left before it is asked once more.
AGAIN_AFTER_S = 3.0


class Asking:
    """Asking a place, once more after a wait when it does not answer with
    what was asked for; and the status of the last reply that was not."""

    def __init__(self, fetch: Get = get, sleep: Callable[[float], None] = time.sleep,
                 post: Post | None = None) -> None:
        self._fetch, self._sleep, self._post = fetch, sleep, post
        self.failed: int | None = None

    def __call__(self, address: str, body: dict[str, Any] | None = None) -> dict[str, Any] | None:
        """What the place answers to an address, or, with `body`, to what is sent to it."""
        for attempt in (1, 2):
            if body is None:
                status, raw = self._fetch(address)
            elif self._post is not None:
                status, raw = self._post(address, body)
            else:
                status, raw = 0, b""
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
        text = _record_text(one)
        if not re.fullmatch(r"[A-Z]{2,6}", source) or not re.fullmatch(r"[A-Za-z0-9.]{1,40}", number) or not text:
            continue
        pages.append(Page(reference=f"https://europepmc.org/article/{source}/{number}",
                          text=text[:MAX_FOUND_CHARS], read_at=now()))
    return pages


def _record_text(one: dict[str, Any]) -> str:
    """One record as text: its title, who wrote it, where it appeared, and
    its abstract. Nothing where it has no abstract."""
    abstract = text_of(str(one.get("abstractText") or ""))
    if not abstract:
        return ""
    info = one.get("journalInfo") if isinstance(one.get("journalInfo"), dict) else {}
    journal = info["journal"].get("title") if isinstance(info.get("journal"), dict) else None
    year = f"({one['pubYear']})" if one.get("pubYear") else ""
    heading = [text_of(str(one.get("title") or "")), str(one.get("authorString") or "").rstrip("."),
               " ".join(part for part in (str(journal or ""), year) if part)]
    return "\n".join([*(line for line in heading if line), "", abstract])


def article(reference: str, fetch: Get = get, now: Callable[[], str] = _stamp,
            sleep: Callable[[float], None] = time.sleep) -> Page | None:
    """The record an address at the articles' place names, read through the
    place's own interface for programs: what a search here gives of it, and
    after that the article's whole text where the place holds it openly.
    None when the address is not one of its records, or the place gave
    nothing for it: the address is then read as any other is.

    A search here gives each article the address of its record at that
    place, and that site refuses a browser with no window. So an address
    this system handed out could not be read back by it: a Brief written
    from one run's findings named such an address for the next run to read,
    which was refused it (C-BRAIN, request 170, 2026-12-25; the site's page
    was asked from the image the same day and answered with its check)."""
    record, open_one = _A_RECORD.fullmatch(reference), _AN_OPEN_ARTICLE.fullmatch(reference)
    if record is not None and record.group(1).upper() != "PMC":
        query = f"EXT_ID:{record.group(2)} AND SRC:{record.group(1).upper()}"
    elif record is not None or open_one is not None:
        number = record.group(2) if record is not None else open_one.group(1)  # type: ignore[union-attr]
        query = "PMCID:" + (number if number.upper().startswith("PMC") else f"PMC{number}").upper()
    else:
        return None
    found = Asking(fetch, sleep)(ARTICLES + "?" + urlencode({"query": query, "format": "json", "resultType": "core",
                                                              "pageSize": 1}))
    listed = (found.get("resultList") or {}).get("result") if found and isinstance(found.get("resultList"), dict) else None
    one = listed[0] if isinstance(listed, list) and listed and isinstance(listed[0], dict) else {}
    text = _record_text(one)
    held = str(one.get("pmcid") or "")
    if re.fullmatch(r"PMC[0-9]{1,12}", held):
        status, raw = fetch(FULL_TEXT.format(pmcid=held))
        if status != 200:
            # The place answers with an error (500) for an article it does not hold openly, and
            # now and then for one it does (asked 2026-12-25): asked once more, as a search is.
            sleep(AGAIN_AFTER_S)
            status, raw = fetch(FULL_TEXT.format(pmcid=held))
        whole = text_of(raw.decode("utf-8", errors="replace")) if status == 200 else ""
        if whole:
            text = "\n\n".join(part for part in (text, whole) if part)
    return Page(reference=reference, text=text[:MAX_PAGE_BYTES], read_at=now()) if text else None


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


def web_query(given: Any) -> str | None:
    """A search of the web as one line of plain text, or None."""
    if not isinstance(given, str):
        return None
    line = " ".join(given.split())[:MAX_WEB_QUERY]
    return line if line and line.isprintable() else None


def web(query: Any, ask: Asking, now: Callable[[], str] = _stamp) -> list[Page] | None:
    """The pages a web search finds first, each as the text the search
    read of it. A result the search gives no text for is left: what the
    search engine says of a page is not the page. None when the search did
    not answer; empty when it found nothing or the query was not usable."""
    line = web_query(query)
    if line is None:
        return []
    found = ask(WEB, {"query": line, "max_results": PAGES_A_WEB_SEARCH, "search_depth": "basic",
                      "include_raw_content": "text"})
    if found is None:
        return None
    pages: list[Page] = []
    for one in found.get("results") if isinstance(found.get("results"), list) else []:
        address, text = (one.get("url"), one.get("raw_content")) if isinstance(one, dict) else (None, None)
        if (isinstance(address, str) and address.startswith(("https://", "http://")) and len(address) <= 2000
                and isinstance(text, str) and text.strip()):
            title = str(one.get("title") or "").strip()
            pages.append(Page(reference=address, read_at=now(),
                              text=(f"{title}\n\n" if title else "") + text.strip()[:MAX_FOUND_CHARS]))
    return pages


def find(plan: dict[str, Any], fetch: Get = get, now: Callable[[], str] = _stamp,
         sleep: Callable[[float], None] = time.sleep, post: Post | None = None
         ) -> tuple[list[Page], list[dict[str, Any]]]:
    """What a plan of searches finds: the pages, each once, and a note of
    each search made: what was asked, and how many it found, or that the
    place did not answer and with what status. The web is searched only
    when the run was given a way to (`post`)."""
    pages: dict[str, Page] = {}
    taken: dict[str, int] = {}
    notes: list[dict[str, Any]] = []

    def looked(place: str, asked: Any, search: Callable[[Any, Asking, Callable[[], str]], list[Page] | None]) -> None:
        ask = Asking(fetch, sleep, post)
        found = search(asked, ask, now)
        notes.append({"place": place, "asked": asked, "found": None if found is None else len(found),
                      **({"status": ask.failed} if found is None else {})})
        for page in found or []:
            if page.reference not in pages and taken.get(place, 0) < MOST_FROM[place]:
                pages[page.reference] = page
                taken[place] = taken.get(place, 0) + 1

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
    queries = plan.get("web") if post is not None and isinstance(plan.get("web"), list) else []
    for query in queries[:MAX_WEB_SEARCHES]:
        line = web_query(query)
        if line is not None:
            looked("web", line, web)
    return list(pages.values()), notes
