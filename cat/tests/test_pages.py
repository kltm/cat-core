"""Reading a page: the corpus's copy, or the open web, and never the one
when the other was asked for."""
from __future__ import annotations

import pytest
from catcore.cat import pages as pages_of

MIRRORED = """---
source: https://commons.example.org/handbook/visits
fetched_at: '2026-12-01T00:00:00Z'
sso: true
---

# Hosting a visitor

Every visitor needs a pass.
"""


def test_a_mirrored_page_says_the_address_it_was_taken_from() -> None:
    assert pages_of.source_of(MIRRORED) == "https://commons.example.org/handbook/visits"
    assert pages_of.source_of("# Just a document\n\nWith no front matter.") == ""


def test_a_page_the_corpus_holds_is_served_from_the_corpus() -> None:
    """The rule kept from the system this replaces: the mirror exists
    because the page cannot be fetched or should not be, so nothing goes
    live for it."""
    files = {"handbook/docs/visits.md": MIRRORED}
    found = pages_of.of_the_corpus("https://commons.example.org/handbook/visits", files)
    assert found is not None
    assert "Every visitor needs a pass." in found.text
    assert found.from_where == "the corpus, at handbook/docs/visits.md"
    assert pages_of.of_the_corpus("https://example.org/not-mirrored", files) is None


def test_every_mirrored_page_is_found_by_its_address() -> None:
    files = {"a/one.md": MIRRORED, "a/two.md": "# No front matter", "a/three.md": "---\nsource: https://b.example\n---\nx"}
    assert pages_of.mirrored(files) == {
        "https://commons.example.org/handbook/visits": "a/one.md",
        "https://b.example": "a/three.md",
    }


def test_a_page_read_live_is_turned_into_its_words() -> None:
    html = "<html><head><style>p{color:red}</style></head><body><h1>Title</h1>" \
           "<script>ignore()</script><p>One thing.</p><p>Another.</p></body></html>"
    text = pages_of.as_text(html)
    assert "ignore()" not in text and "color:red" not in text
    assert "Title" in text and "One thing." in text and "Another." in text


def test_an_address_that_is_not_a_page_is_refused_without_a_request() -> None:
    for address in ("ftp://example.org/a", "not-an-address", ""):
        with pytest.raises(pages_of.PageNotRead) as raised:
            pages_of.live(address)
        assert raised.value.why == "not-a-page"


def test_every_reason_a_page_was_not_read_has_a_sentence() -> None:
    for why in ("refused", "not-found", "unreachable", "not-a-page", "too-large", "needs-a-sign-in"):
        assert pages_of.WHY[why].endswith(".")


def test_soul_reaches_cat_as_context_with_lab_and_intent() -> None:
    """The fourth document, settled to live in lab-intent because cat must
    not be able to rewrite its own stance (kltm, 2026-12-15)."""
    from catcore.blackboard import documents
    from catcore.cat import prompt

    assert documents.FILES["SOUL"] == "SOUL.md"

    class Held:
        def __init__(self, name: str, text: str) -> None:
            self.name, self.text, self.version, self.cut = name, text, "a1b2c3d4e5f6", False

    said = prompt.system("Example Lab", {"Researcher": ""}, documents={
        "LAB": Held("LAB", "Who we are."),
        "INTENT": Held("INTENT", "What we are after."),
        "SOUL": Held("SOUL", "Say what you do not know."),
    })
    assert "[SOUL, as of version a1b2c3d4e5f6]" in said and "Say what you do not know." in said
    assert "LAB and INTENT and SOUL" in said and "[SOUL, as this system ships it]" not in said
    # A group that has written no SOUL is not left without a stance: the one
    # the system ships is given as a document, where a group's own would be,
    # and is not rules in the instructions (kltm, 2026-12-22: "there is too
    # much code and not enough SOUL").
    plain = prompt.system("Example Lab", {"Researcher": ""})
    assert "[SOUL, as this system ships it]" in plain and "The group has written no SOUL of its own" in plain
    assert "Say what it means, not what was done." in plain and "Cut the noise." in plain
    assert "@Eric" not in prompt.SOUL and "the lab" not in prompt.SOUL
    for instructions in (plain, prompt.cycle("Example Lab", {}, "", {}, ""), prompt.report("Example Lab", "meeting", "", {})):
        assert "[SOUL, as this system ships it]" in instructions
    # The instructions say who cat is, and leave how it speaks to SOUL.
    assert plain.startswith("You are cat, a member of the research group Example Lab.")
    assert "Where the two seem to differ on how you speak, SOUL is what you follow." in plain
    assert "end with a question" in plain, "the one place it is still said: when cat is not working by itself"
    assert "Tell the thread what came back, how well supported it is, and the options" not in plain
