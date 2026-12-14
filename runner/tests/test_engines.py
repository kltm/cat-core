"""The engines that exist for trying the system: here, the one that only waits."""
from __future__ import annotations

from pathlib import Path

import pytest
from catcore.contracts import parse
from catcore.runner import engines

EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "examples" / "valid"


def brief(time_s: int | None, *, limits: bool = True):  # type: ignore[no-untyped-def]
    made = parse((EXAMPLES / "brief.yaml").read_text(), "Brief")
    if not limits:
        return made.model_copy(update={"limits": None})
    kept = made.limits.model_copy(update={"time_s": time_s}) if made.limits is not None else None
    return made.model_copy(update={"limits": kept})


def test_the_engine_that_only_waits_does_so_for_a_quarter_of_its_briefs_time_and_ten_minutes_at_most() -> None:
    assert engines.slow_for(brief(None)) == 600 and engines.slow_for(brief(None, limits=False)) == 600
    assert engines.slow_for(brief(360)) == 90
    assert engines.slow_for(brief(1200)) == 300
    assert engines.slow_for(brief(7200)) == 600
    assert engines.slow_for(brief(2)) == 1
    waited: list[float] = []
    engine = engines.Engine("slow", sleep=waited.append)
    # It waits first, whatever its work then comes to (here the Brief names no page, which it then says).
    with pytest.raises(engines.EngineFailure):
        engine.work(brief(360), lambda url: "", "runs/r-0001-01")
    assert waited == [90]


# ----------------------------------------------------------------------
# Reading pages: a site that refuses one does not end work that has others
# ----------------------------------------------------------------------


def test_a_page_a_site_refuses_is_said_and_is_not_a_model_failure() -> None:
    """`fetch` used to turn every page failure into `service-error` -- "the
    model service returned an error" -- which is false, retryable, and sent
    two stretches of autonomous mode into a meeting over two publisher
    sites answering 403 (found live, 2026-12-12)."""
    refused = {"https://example.com/open": "The whole of the page.",
               "https://example.com/blocked": engines.PageNotRead("https://example.com/blocked", "refused"),
               "https://example.com/gone": engines.PageNotRead("https://example.com/gone", "not-found")}

    def read_page(reference: str) -> engines.Page:
        got = refused[reference]
        if isinstance(got, Exception):
            raise got
        return engines.Page(reference=reference, text=got, read_at="2026-12-12T00:00:00Z")

    pages, could_not = engines.read_all(list(refused), read_page)
    assert [p.reference for p in pages] == ["https://example.com/open"]
    assert [one["what"] for one in could_not] == ["Read https://example.com/blocked.", "Read https://example.com/gone."]
    assert "refused an automated client" in could_not[0]["why"]
    assert "Europe PMC" in could_not[0]["why"], "it says where the same work is likely to be open"
    assert "no such page" in could_not[1]["why"]


def test_a_status_is_read_as_refused_or_missing_or_unreachable() -> None:
    assert engines._why_of(403) == "refused"
    assert engines._why_of(401) == "refused"
    assert engines._why_of(429) == "refused"
    assert engines._why_of(404) == "not-found"
    assert engines._why_of(410) == "not-found"
    assert engines._why_of(503) == "unreachable"


def test_an_address_that_is_not_a_page_is_said_of_that_reference_alone() -> None:
    with pytest.raises(engines.PageNotRead) as raised:
        engines.fetch("ftp://example.com/a-file")
    assert raised.value.why == "not-a-page"


def test_every_reason_a_page_was_not_read_has_a_sentence() -> None:
    for why in ("refused", "not-found", "unreachable", "not-a-page", "too-large"):
        assert engines.WHY_NOT_READ[why].endswith(".")


def test_what_a_model_wrote_is_bounded_at_a_sentence_or_a_word_and_never_mid_word() -> None:
    """What C-BRAIN's request 90 showed: a bound that cuts at the character
    leaves a result reading "...peri-infarct NREM delta/SWA wi"."""
    assert engines.cut("  Short enough.  ", 80) == "Short enough."
    assert engines.cut(None, 80) == ""
    whole = "The first sentence is here. The second one runs past the bound and is dropped."
    assert engines.cut(whole, 40) == "The first sentence is here."
    # No sentence ends inside the bound, so the last whole word is where it stops.
    assert engines.cut("supercalifragilistic expialidocious antidisestablishmentarianism", 45) == (
        "supercalifragilistic expialidocious [...]")
    # Nor a word: one unbroken run is cut where the bound is, and still says so.
    assert engines.cut("x" * 100, 20) == "x" * 20 + " [...]"
    for limit in (20, 45, 400, 800, 2000):
        for text in ("word " * 500, "Sentence here. " * 100, "y" * 3000):
            assert len(engines.cut(text, limit)) <= limit + len(" [...]")
