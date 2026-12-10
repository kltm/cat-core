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
    def __init__(self, **replies: object) -> None:
        self.replies, self.asked = replies, []

    def __call__(self, address: str) -> bytes | None:
        self.asked.append(address)
        asked = parse_qs(urlsplit(address).query)
        if address.startswith(finders.ARTICLES):
            reply = self.replies.get("articles", ARTICLES)
        elif "list" in asked:
            reply = self.replies.get("search", SEARCH)
        else:
            reply = self.replies.get("extract", EXTRACT)
        return None if reply is None else reply if isinstance(reply, bytes) else json.dumps(reply).encode()


def test_articles_are_found_by_every_keyword_most_cited_first_and_read_as_text() -> None:
    places = Places()
    pages = finders.articles(["glymphatic", "sleep"], places, lambda: NOW)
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
    assert finders.articles(['") OR ("'], places) == [] and places.asked == []


def test_a_place_that_is_not_reached_is_told_from_one_that_found_nothing() -> None:
    assert finders.articles(["glymphatic"], Places(articles=None)) is None
    assert finders.articles(["glymphatic"], Places(articles=b"<html>an error page</html>")) is None
    assert finders.articles(["glymphatic"], Places(articles={"resultList": {"result": []}})) == []
    assert finders.articles(["glymphatic"], Places(articles={"hitCount": 0})) == []
    assert finders.encyclopedia("glymphatic system", Places(search=None)) is None
    assert finders.encyclopedia("glymphatic system", Places(extract=None)) is None
    assert finders.encyclopedia("glymphatic system", Places(search={"query": {"search": []}})) == []
    assert finders.encyclopedia("glymphatic system", Places(extract={"query": {"pages": [{"missing": True}]}})) == []


def test_the_encyclopedia_gives_the_article_a_phrase_finds_first() -> None:
    places = Places()
    pages = finders.encyclopedia("glymphatic system", places, lambda: NOW)
    first, second = (parse_qs(urlsplit(address).query) for address in places.asked)
    assert first["srsearch"] == ["glymphatic system"] and first["srlimit"] == ["1"]
    assert second["titles"] == ["Glymphatic system"] and second["explaintext"] == ["1"]
    assert pages[0].reference == "https://en.wikipedia.org/wiki/Glymphatic_system"
    assert pages[0].text == "Glymphatic system\n\nThe glymphatic system is a system for waste clearance."


def test_a_plan_is_carried_out_within_its_limits_and_each_search_is_noted() -> None:
    places = Places()
    plan = {"articles": [["glymphatic", "sleep"], ["glymphatic"], ['") OR ("'], ["aqp4"], ["one too many"]],
            "encyclopedia": ["Glymphatic system", "Sleep", "A third"]}
    pages, notes = finders.find(plan, places, lambda: NOW)
    # Three searches of articles at most (one of the three had no usable keyword), and two of the encyclopedia.
    assert [(note["place"], note["asked"], note["found"]) for note in notes] == [
        ("articles", ["glymphatic", "sleep"], 1), ("articles", ["glymphatic"], 1),
        ("encyclopedia", "Glymphatic system", 1), ("encyclopedia", "Sleep", 1)]
    # A source found twice is read once.
    assert [page.reference for page in pages] == ["https://europepmc.org/article/MED/25947369",
                                                  "https://en.wikipedia.org/wiki/Glymphatic_system"]
    assert finders.find({"articles": "not a list", "encyclopedia": None}, places) == ([], [])
    _, notes = finders.find({"articles": [["glymphatic"]]}, Places(articles=None))
    assert notes == [{"place": "articles", "asked": ["glymphatic"], "found": None}]
