"""Reading a page.

Two tools that look alike and are not: one reads the open web as it stands
now, and one serves a page the group has already mirrored into its corpus
and never goes to the network for it.

**Why the second exists.** A page behind a sign-in cannot be fetched by a
service, and a site that rate-limits must be read at the group's pace and
not at cat's. The group mirrors such pages into a corpus repository, each
carrying the address it was taken from in its front matter, and cat reads
the mirror. The rule from the system this replaces, kept: **a page the
corpus holds is served from the corpus, never live** — otherwise the mirror
exists and is bypassed by whichever tool the model happens to pick.

Reading the open web never fills the corpus. What the group keeps is the
group's to decide, and a page cat looked at once is not that.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

#: How much of a page is kept, and how long cat waits for one.
MAX_CHARS = 20_000
MAX_BYTES = 2_000_000
TIMEOUT_S = 20
#: What cat calls itself to a site it reads.
AGENT = "cat-core (+https://github.com/berkeleybop/cat-core)"

_SOURCE = re.compile(r"^(?:---\s*\n)?(?:[^\n]*\n)*?\s*source:\s*(\S+)", re.MULTILINE)
_SPACE = re.compile(r"[ \t]*\n[ \t]*")


class PageNotRead(Exception):
    """A page that could not be read, with why in a word."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


#: What each reason means, said to cat so it can say it to a person.
WHY = {
    "refused": "The site refused to serve it.",
    "not-found": "There is no such page.",
    "unreachable": "The site did not answer.",
    "not-a-page": "That address is not a page cat can read.",
    "too-large": "The page is larger than cat reads.",
    "needs-a-sign-in": "It asks for a sign-in, which cat does not have. If the group mirrors the page into its "
                       "corpus, cat reads it from there.",
}


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript") and self._skip:
            self._skip -= 1
        if tag in ("p", "div", "li", "tr", "h1", "h2", "h3", "h4", "br"):
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip and data.strip():
            self.parts.append(data.strip() + " ")


def as_text(html: str) -> str:
    """A page's words, without its markup."""
    reader = _Text()
    try:
        reader.feed(html)
    except Exception:  # noqa: BLE001 -- a page that cannot be parsed is read as what it is
        return _SPACE.sub("\n", html).strip()
    return _SPACE.sub("\n", "".join(reader.parts)).strip()


def source_of(text: str) -> str:
    """The address a mirrored page says it was taken from, or empty."""
    found = _SOURCE.search(text[:2000])
    return found.group(1).strip().strip("'\"") if found else ""


def mirrored(files: dict[str, str]) -> dict[str, str]:
    """Every page the corpus holds, by the address it was taken from."""
    out: dict[str, str] = {}
    for where, text in sorted(files.items()):
        address = source_of(text)
        if address:
            out.setdefault(address, where)
    return out


@dataclass(frozen=True)
class Read:
    address: str
    text: str
    #: `the corpus` or `the open web`, so that cat can say which it read.
    from_where: str


def of_the_corpus(address: str, files: dict[str, str]) -> Read | None:
    """The page as the corpus holds it, where it holds it."""
    where = mirrored(files).get(address.strip())
    if where is None:
        return None
    return Read(address=address.strip(), text=files[where][:MAX_CHARS], from_where=f"the corpus, at {where}")


def live(address: str, *, agent: str = AGENT) -> Read:
    """The page as the open web has it now. Nothing of it is kept."""
    at = address.strip()
    if not at.lower().startswith(("http://", "https://")):
        raise PageNotRead("not-a-page")
    try:
        with urlopen(Request(at, headers={"User-Agent": agent}), timeout=TIMEOUT_S) as answer:
            kind = str(answer.headers.get("Content-Type") or "").lower()
            raw = answer.read(MAX_BYTES + 1)
    except HTTPError as err:
        if err.code in (401, 403):
            raise PageNotRead("needs-a-sign-in" if err.code == 401 else "refused") from None
        raise PageNotRead("not-found" if err.code == 404 else "unreachable") from None
    except (URLError, TimeoutError, ValueError):
        raise PageNotRead("unreachable") from None
    if len(raw) > MAX_BYTES:
        raise PageNotRead("too-large")
    if not ("text/" in kind or "html" in kind or "json" in kind or "xml" in kind or not kind):
        raise PageNotRead("not-a-page")
    body = raw.decode("utf-8", errors="replace")
    text = as_text(body) if "html" in kind else body
    return Read(address=at, text=text[:MAX_CHARS], from_where="the open web, read just now")
