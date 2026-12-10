"""The two places a run finds sources in, against replies of the form each
gave when it was asked on 2026-12-10."""
from __future__ import annotations

import json
from urllib.parse import parse_qs, urlsplit

from catcore.runner import finders

NOW = "2026-12-10T10:00:00Z"
ARTICLES = {"hitCount": 750, "resultList": {"result": [
    {"id": "25947369", "source": "MED", "pmid": "25947369", "title": "The Glymphatic System: A Beginner's Guide.",
     "authorString": "Jessen NA, Munk AS, Lundgaard I, Nedergaard M.", "pubYear": "2015",
     "journalInfo": {"journal": {"title": "Neurochemical research"}},
     "abstractText": "<h4>Background</h4>The glymphatic system is a recently discovered macroscopic waste "
                     "clearance system."},
    {"id": "33004510", "source": "MED", "title": "No abstract here.", "abstractText": ""},
    {"id": "../../x", "source": "MED", "title": "A bad id.", "abstractText": "Text."},
    "not a mapping",
]}}
SEARCH = {"query": {"search": [{"title": "Glymphatic system", "pageid": 37185825}]}}
EXTRACT = {"query": {"pages": [{"pageid": 37185825, "title": "Glymphatic system",
                                "extract": "The glymphatic system is a system for waste clearance."}]}}


class Places:
    """The two places, as stand-ins. A reply given as a number is that
    HTTP status with nothing; one given as a list is what each asking in
    turn gets."""

    def __init__(self, **replies: object) -> None:
        self.replies, self.asked, self.waits = replies, [], []

    def __call__(self, address: str) -> tuple[int, bytes]:
        self.asked.append(address)
        asked = parse_qs(urlsplit(address).query)
        kind = "articles" if address.startswith(finders.ARTICLES) else "search" if "list" in asked else "extract"
        reply = self.replies.get(kind, {"articles": ARTICLES, "search": SEARCH, "extract": EXTRACT}[kind])
        if isinstance(reply, list):
            reply = reply.pop(0) if len(reply) > 1 else reply[0]
        if isinstance(reply, int):
            return reply, b""
        status, reply = reply if isinstance(reply, tuple) else (200, reply)
        return status, reply if isinstance(reply, bytes) else json.dumps(reply).encode()

    def ask(self) -> finders.Asking:
        return finders.Asking(self, self.waits.append)


def test_articles_are_found_by_every_keyword_most_cited_first_and_read_as_text() -> None:
    places = Places()
    pages = finders.articles(["glymphatic", "sleep"], places.ask(), lambda: NOW)
    asked = parse_qs(urlsplit(places.asked[0]).query)
    assert asked["query"] == ['TITLE_ABS:("glymphatic" AND "sleep") sort_cited:y']
    assert asked["resultType"] == ["core"] and asked["pageSize"] == ["4"]
    # One article has an abstract and an id that can be one; the others are left.
    assert [page.reference for page in pages] == ["https://europepmc.org/article/MED/25947369"]
    assert pages[0].text == ("The Glymphatic System: A Beginner's Guide.\n"
                             "Jessen NA, Munk AS, Lundgaard I, Nedergaard M\n"
                             "Neurochemical research (2015)\n\n"
                             "Background The glymphatic system is a recently discovered macroscopic waste "
                             "clearance system.")
    assert (pages[0].read_at, pages[0].standing) == (NOW, "open-web")


def test_a_keyword_is_plain_words_or_it_is_not_used() -> None:
    assert finders.article_query(['sleep") OR (x', "glymphatic", "aqp4:", "", 7]) == 'TITLE_ABS:("glymphatic") sort_cited:y'
    assert finders.article_query(['a" OR "b', "x" * 61]) is None
    assert finders.article_query(["Alzheimer's disease", "amyloid-beta", "Kv1.3"]) == (
        'TITLE_ABS:("Alzheimer\'s disease" AND "amyloid-beta" AND "Kv1.3") sort_cited:y')
    assert len(finders.words(["a1", "b2", "c3", "d4", "e5"], 4)) == 4
    places = Places()
    assert finders.articles(['") OR ("'], places.ask()) == [] and places.asked == []


def test_a_place_that_is_not_reached_is_told_from_one_that_found_nothing() -> None:
    assert finders.articles(["glymphatic"], Places(articles=0).ask()) is None
    assert finders.articles(["glymphatic"], Places(articles=b"<html>an error page</html>").ask()) is None
    assert finders.articles(["glymphatic"], Places(articles={"resultList": {"result": []}}).ask()) == []
    assert finders.articles(["glymphatic"], Places(articles={"hitCount": 0}).ask()) == []
    assert finders.encyclopedia("glymphatic system", Places(search=503).ask()) is None
    assert finders.encyclopedia("glymphatic system", Places(extract=0).ask()) is None
    assert finders.encyclopedia("glymphatic system", Places(search={"query": {"search": []}}).ask()) == []
    assert finders.encyclopedia("glymphatic system",
                                Places(extract={"query": {"pages": [{"missing": True}]}}).ask()) == []


def test_a_place_that_does_not_answer_is_asked_once_more_after_a_wait() -> None:
    places = Places(articles=[429, ARTICLES])
    assert len(finders.articles(["glymphatic"], places.ask())) == 1
    assert len(places.asked) == 2 and places.waits == [finders.AGAIN_AFTER_S]
    # A reply that is not the one asked for is not read, whatever it carries.
    assert finders.articles(["glymphatic"], Places(articles=(500, ARTICLES)).ask()) is None
    places = Places(articles=[429, 503, ARTICLES])
    ask = places.ask()
    assert finders.articles(["glymphatic"], ask) is None and len(places.asked) == 2 and ask.failed == 503


def test_the_encyclopedia_gives_the_article_a_phrase_finds_first() -> None:
    places = Places()
    pages = finders.encyclopedia("glymphatic system", places.ask(), lambda: NOW)
    first, second = (parse_qs(urlsplit(address).query) for address in places.asked)
    assert first["srsearch"] == ["glymphatic system"] and first["srlimit"] == ["1"]
    assert second["titles"] == ["Glymphatic system"] and second["explaintext"] == ["1"]
    assert pages[0].reference == "https://en.wikipedia.org/wiki/Glymphatic_system"
    assert pages[0].text == "Glymphatic system\n\nThe glymphatic system is a system for waste clearance."


def test_a_plan_is_carried_out_within_its_limits_and_each_search_is_noted() -> None:
    places = Places()
    plan = {"articles": [["glymphatic", "sleep"], ["glymphatic"], ['") OR ("'], ["aqp4"], ["one too many"]],
            "encyclopedia": ["Glymphatic system", "Sleep", "A third"]}
    pages, notes = finders.find(plan, places, lambda: NOW, places.waits.append)
    # Three searches of articles at most (one of the three had no usable keyword), and two of the encyclopedia.
    assert [(note["place"], note["asked"], note["found"]) for note in notes] == [
        ("articles", ["glymphatic", "sleep"], 1), ("articles", ["glymphatic"], 1),
        ("encyclopedia", "Glymphatic system", 1), ("encyclopedia", "Sleep", 1)]
    # A source found twice is read once.
    assert [page.reference for page in pages] == ["https://europepmc.org/article/MED/25947369",
                                                  "https://en.wikipedia.org/wiki/Glymphatic_system"]
    assert finders.find({"articles": "not a list", "encyclopedia": None}, places) == ([], [])
    _, notes = finders.find({"articles": [["glymphatic"]]}, Places(articles=429), sleep=lambda _: None)
    assert notes == [{"place": "articles", "asked": ["glymphatic"], "found": None, "status": 429}]
