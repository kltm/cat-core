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


# ----- the web, where a run was given a search --------------------------------

FOUND_ON_THE_WEB = {"results": [
    {"title": "What the glymphatic system does", "url": "https://example.org/glymphatic",
     "content": "A line the search engine chose.", "raw_content": "The page's own text, as the search read it."},
    {"title": "No text", "url": "https://example.org/none", "content": "Only what the engine says.", "raw_content": None},
    {"title": "Not an address", "url": "javascript:alert(1)", "raw_content": "Text."},
    {"title": "Blank", "url": "https://example.org/blank", "raw_content": "  \n "},
    "not a mapping",
]}


class Web:
    def __init__(self, reply: object = FOUND_ON_THE_WEB) -> None:
        self.reply, self.sent = reply, []

    def __call__(self, address: str, body: dict) -> tuple[int, bytes]:
        self.sent.append((address, body))
        return (self.reply, b"") if isinstance(self.reply, int) else (200, json.dumps(self.reply).encode())


def test_the_web_gives_the_text_of_the_pages_a_search_finds_and_never_the_engines_own_words() -> None:
    sent = Web()
    pages = finders.web("  what does the\nglymphatic system do  ", finders.Asking(post=sent), lambda: NOW)
    assert sent.sent == [(finders.WEB, {"query": "what does the glymphatic system do", "max_results": 3,
                                        "search_depth": "basic", "include_raw_content": "text"})]
    assert [(page.reference, page.text, page.standing) for page in pages] == [
        ("https://example.org/glymphatic",
         "What the glymphatic system does\n\nThe page's own text, as the search read it.", "open-web")]
    assert finders.web("x", finders.Asking(post=Web(503), sleep=lambda _: None)) is None
    assert finders.web("x", finders.Asking(post=Web({"results": []}))) == []
    # Nothing is asked for what is not one line of text, and nothing can be asked with no way to send.
    assert finders.web(7, finders.Asking(post=sent)) == [] and finders.web(" \n ", finders.Asking(post=sent)) == []
    assert len(sent.sent) == 1 and finders.web_query("x" * 500) == "x" * finders.MAX_WEB_QUERY
    assert finders.web("x", finders.Asking(sleep=lambda _: None)) is None


def test_the_web_is_searched_only_when_the_run_was_given_a_search_and_twice_at_most() -> None:
    places, sent = Places(), Web()
    plan = {"articles": [["glymphatic"]], "web": ["one", "two", "three"]}
    pages, notes = finders.find(plan, places, lambda: NOW, lambda _: None)
    assert [note["place"] for note in notes] == ["articles"] and len(pages) == 1
    pages, notes = finders.find(plan, places, lambda: NOW, lambda _: None, post=sent)
    assert [(note["place"], note["asked"], note["found"]) for note in notes] == [
        ("articles", ["glymphatic"], 1), ("web", "one", 1), ("web", "two", 1)]
    assert [page.reference for page in pages] == ["https://europepmc.org/article/MED/25947369",
                                                  "https://example.org/glymphatic"]


def test_no_place_crowds_out_another() -> None:
    many = {"resultList": {"result": [{"id": str(n), "source": "MED", "title": f"Article {n}", "abstractText": "Text."}
                                      for n in range(1, 5)]}}
    more = {"resultList": {"result": [{"id": str(n), "source": "MED", "title": f"Article {n}", "abstractText": "Text."}
                                      for n in range(5, 9)]}}
    places = Places(articles=[many, more])
    pages, _ = finders.find({"articles": [["a"], ["b"]], "encyclopedia": ["Glymphatic system"], "web": ["one"]},
                            places, lambda: NOW, lambda _: None, post=Web())
    kinds = ["web" if "example.org" in page.reference else "encyclopedia" if "wikipedia" in page.reference
             else "articles" for page in pages]
    assert (kinds.count("articles"), kinds.count("encyclopedia"), kinds.count("web")) == (
        finders.MOST_FROM["articles"], 1, 1)


def test_an_address_a_search_here_gives_can_be_read_back_through_the_same_interface() -> None:
    """A search of articles gives each one the address of its record at
    Europe PMC, and that site answers a browser with no window with its
    check. A Brief written from one run's findings named such an address
    for the next run to read, and the next run was refused it (C-BRAIN,
    request 170, 2026-12-25). The record is read through the interface the
    search itself uses, with the article's whole text where the place holds
    it openly."""
    asked: list[str] = []
    record = {"hitCount": 1, "resultList": {"result": [{
        "id": "36371436", "source": "MED", "pmcid": "PMC9653397", "pubYear": "2022",
        "title": "Hypothermia evoked by stimulation of medial preoptic nucleus protects the brain.",
        "authorString": "Zhang S, Zhang X, Zhong H.", "journalInfo": {"journal": {"title": "Nature communications"}},
        "abstractText": "Therapeutic hypothermia at 32-34 C is neuroprotective."}]}}
    whole = (b"<article><front><article-title>Hypothermia evoked by stimulation</article-title></front>"
             b"<body><p>Maintaining the core body temperature at normothermia during DBS abolishes "
             b"DBS-mediated brain protection.</p></body></article>")

    def place(address: str) -> tuple[int, bytes]:
        asked.append(address)
        if address.startswith(finders.ARTICLES):
            return 200, json.dumps(record).encode()
        return (200, whole) if address == finders.FULL_TEXT.format(pmcid="PMC9653397") else (500, b"")

    address = "https://europepmc.org/article/MED/36371436"
    page = finders.article(address, place, lambda: NOW)
    assert page is not None and page.reference == address and page.read_at == NOW
    assert page.text.startswith("Hypothermia evoked by stimulation of medial preoptic nucleus protects the brain.\n"
                                "Zhang S, Zhang X, Zhong H\nNature communications (2022)\n\n"
                                "Therapeutic hypothermia at 32-34 C is neuroprotective.")
    assert "Maintaining the core body temperature at normothermia during DBS abolishes" in page.text
    assert parse_qs(urlsplit(asked[0]).query)["query"] == ["EXT_ID:36371436 AND SRC:MED"]
    # The other forms of the same place's addresses, by the article's own number there.
    for other in ("https://europepmc.org/articles/PMC9653397", "https://europepmc.org/article/PMC/9653397",
                  "https://europepmc.org/abstract/pmc/PMC9653397?fromSearch=singleResult"):
        asked.clear()
        assert finders.article(other, place, lambda: NOW) is not None
        assert parse_qs(urlsplit(asked[0]).query)["query"] == ["PMCID:PMC9653397"]

    # A record whose whole text the place does not give is its abstract; one with nothing is not a page.
    def closed(address: str) -> tuple[int, bytes]:
        return (200, json.dumps(record).encode()) if address.startswith(finders.ARTICLES) else (500, b"")

    assert finders.article(address, closed, lambda: NOW, lambda _: None).text.endswith(  # type: ignore[union-attr]
        "is neuroprotective.")
    # An error for the whole text is asked about once more.
    replies = [(500, b""), (200, whole)]
    page = finders.article(address, lambda one: closed(one) if one.startswith(finders.ARTICLES) else replies.pop(0),
                           lambda: NOW, lambda _: None)
    assert page is not None and "abolishes" in page.text and not replies
    assert finders.article(address, lambda _: (200, b'{"hitCount": 0, "resultList": {"result": []}}'), lambda: NOW,
                           lambda _: None) is None
    # Any other address is not this place's, and nothing is asked for it.
    asked.clear()
    for other in ("https://pmc.ncbi.nlm.nih.gov/articles/PMC9653397/", "https://europepmc.org/search?query=torpor",
                  "https://europepmc.org/article/MED/36371436/../x"):
        assert finders.article(other, place) is None
    assert asked == []
