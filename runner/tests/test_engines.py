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
    for why in ("refused", "not-found", "unreachable", "not-a-page", "too-large", "not-text"):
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


def _a_pdf(*lines: str) -> bytes:
    """A PDF of one page that says these lines, written out by hand."""
    shown = " ".join(f"({line}) Tj 0 -14 Td" for line in lines)
    stream = f"BT /F1 12 Tf 72 720 Td {shown} ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
         b"/Resources << /Font << /F1 5 0 R >> >> >>"),
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    made, at = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        at.append(len(made))
        made += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    table = len(made)
    made += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    made += b"".join(f"{one:010d} 00000 n \n".encode() for one in at)
    return made + f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{table}\n%%EOF\n".encode()


def test_a_pdf_and_a_spreadsheet_are_read_as_a_page_is_and_what_is_not_text_is_said_to_be() -> None:
    """A source is as often a PDF as it is a page. A run could read none:
    a browser with no window takes a PDF as a download, which was read as
    "not reached", and the plain request that followed refused the file as
    too large or decoded its bytes as text. Of five addresses tried in the
    image (three PDFs among them), none of the PDFs was read, and a Brief
    that asked for "original papers and supplements" had only the article's
    own page to go on (C-BRAIN, requests 170 and 172, 2026-12-25).

    What an address gave is read by what its bytes are. A line end inside
    a paragraph of a PDF is the page's layout, and is read as a space, so
    that a sentence can be quoted as a sentence."""
    import io

    from openpyxl import Workbook

    text = engines.text_of_file("https://example.org/a.pdf",
                                _a_pdf("Core temperature fell to 33 degrees", "within two hours of stimulation."))
    assert "Core temperature fell to 33 degrees within two hours of stimulation." in text

    book = Workbook()
    sheet = book.active
    sheet.title = "Fig 4b"
    sheet.append(["group", "infarct volume"])
    sheet.append(["DBS at 36.5", 41.5])
    held = io.BytesIO()
    book.save(held)
    assert engines.text_of_file("https://example.org/source-data.xlsx", held.getvalue()) == (
        "Sheet: Fig 4b\ngroup\tinfarct volume\nDBS at 36.5\t41.5")

    assert engines.text_of_file("https://example.org/a", b"<html><body><p>A page.</p></body></html>") == "A page."
    for raw, why in ((b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "not-text"),          # a picture
                     (b"%PDF-1.4\nnot really one", "not-text"),                      # a PDF with no text to take
                     (b"x" * (engines.MAX_PAGE_BYTES + 1), "too-large"),             # a page too long to read
                     (b"%PDF-" + b"x" * engines.MAX_FILE_BYTES, "too-large")):       # a file too large to take
        with pytest.raises(engines.PageNotRead) as caught:
            engines.text_of_file("https://example.org/it", raw)
        assert caught.value.why == why
    assert "not-text" in engines.WHY_NOT_READ


def test_a_sites_notice_that_it_is_checking_the_client_is_not_kept_as_the_page(monkeypatch) -> None:
    """A site that will not serve an automated client often answers with
    a notice and a status that says all is well. Six of the 22 pages one run
    listed as read were the same 131 characters of one, and the run went on
    asking for the same files under other addresses (C-BRAIN, r-0172-02,
    2026-12-25). It is the site refusing, and is said as that."""
    notice = ("Checking your browser before accessing pmc.ncbi.nlm.nih.gov ... Click here if you are not "
              "automatically redirected after 5 seconds.")
    monkeypatch.setattr(engines, "_by_browser", lambda reference: notice)
    with pytest.raises(engines.PageNotRead) as caught:
        engines.fetch("https://example.org/supplement.pdf")
    assert caught.value.why == "refused"
    for other in ("europepmc.org Performing security verification This website uses a security service",
                  "Just a moment... Enable JavaScript and cookies to continue"):
        assert engines.a_check(other)
    # An article that says one of these things is an article.
    article = "Checking your browser history is a common way to study recall. " * 40
    assert not engines.a_check(article)
    monkeypatch.setattr(engines, "_by_browser", lambda reference: article)
    assert engines.fetch("https://example.org/article").text == article


def test_a_run_waits_on_the_model_service_where_a_persons_turn_would_give_up(monkeypatch) -> None:
    """The service limits the tokens a deployment takes in a minute, and
    one run's work took in about 300,000 a minute: with a second run beside
    it, the work of one ended 65 seconds in on that limit, after the two
    retries every client here was made with (tried 2026-12-25). A run has
    hours and nobody waiting on its next step, so both of its clients ask
    again more times than that, waiting as long as the service says to."""
    pytest.importorskip("langchain_openai")
    from catcore.runner import builder, cli

    assert engines.RUN_RETRIES >= 6
    chat = builder.chat_model(provider="azure-openai", endpoint="https://example.invalid", deployment="a-deployment",
                              api_version="2024-12-01-preview", key="not-a-real-key")
    assert chat.max_retries == engines.RUN_RETRIES
    for name, value in (("CAT_MODEL_PROVIDER", "azure-openai"), ("CAT_MODEL_ENDPOINT", "https://example.invalid"),
                        ("CAT_MODEL_DEPLOYMENT", "a-deployment"), ("CAT_MODEL_API_VERSION", "2024-12-01-preview"),
                        ("CAT_MODEL_KEY", "not-a-real-key")):
        monkeypatch.setenv(name, value)
    assert cli._model()._client.max_retries == engines.RUN_RETRIES
