"""Web search for cat: where to look on the open web.

One backend, Tavily's search API, asked with the installation's own key.
It is carried from the system this one replaces, without that system's
keyless fallback (a public page read with no key, which is often refused)
and without its second route to the same search through one institution's
gateway.

A result is a place to look: a title, an address, and a few lines the
search engine chose. It is not a finding, and what ranks first is not what
is right. cat uses it to choose the pages a Brief names for a runner to
read, or to tell a person where something may be.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

URL = "https://api.tavily.com/search"
TIMEOUT_S = 20
#: How much of what the search engine quotes of a page is kept.
SNIPPET = 600
#: The most results one search gives.
MOST = 8

#: (key, body) -> the service's reply, parsed.
Post = Callable[[str, dict[str, Any]], dict[str, Any]]
#: (query, domain) -> results
Search = Callable[[str, str], list[dict[str, str]]]


class SearchFailed(Exception):
    """Names the kind of failure, never the key or the service's own text."""


def _post(key: str, body: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(
        URL, data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}",
                 "User-Agent": "cat-core (web search)"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply:
            found = json.loads(reply.read() or b"null")
    except urllib.error.HTTPError as err:
        raise SearchFailed(f"http-{err.code}") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as err:
        raise SearchFailed(type(err).__name__) from None
    return found if isinstance(found, dict) else {}


def results(payload: dict[str, Any], limit: int) -> list[dict[str, str]]:
    """The service's reply as a list of places to look."""
    out: list[dict[str, str]] = []
    for item in (payload.get("results") or [])[:limit]:
        if isinstance(item, dict) and str(item.get("url") or "").startswith(("https://", "http://")):
            out.append({"title": str(item.get("title") or ""), "address": str(item["url"]),
                        "quoted_by_the_search": str(item.get("content") or "")[:SNIPPET]})
    return out


def search(key: str, query: str, *, domain: str = "", limit: int = 5, post: Post = _post) -> list[dict[str, str]]:
    """Places to look for `query`, best first by the search engine's own
    ranking. `domain` keeps the search to one site."""
    query = (query or "").strip()
    if not query:
        return []
    limit = max(1, min(int(limit), MOST))
    body: dict[str, Any] = {"query": query, "max_results": limit, "search_depth": "basic"}
    if domain.strip():
        body["include_domains"] = [domain.strip()]
    return results(post(key, body), limit)


def make(key: str, post: Post = _post) -> Search:
    """A search that holds the installation's key."""
    return lambda query, domain="": search(key, query, domain=domain, post=post)
