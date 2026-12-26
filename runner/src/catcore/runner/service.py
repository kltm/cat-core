"""An outside service's wrapper: the Brief's task as one job at the service,
and what the service made as the run's deliverable.

The wrapper sends the task as text, waits while the service works, and
takes the service's report and its own record of how it got there. It
writes no claim of its own: the report is the service's, and is returned as
a document, not as findings with receipts. The service is told nothing of
the files given with the request, since it takes a question as text; the
Result says so.

One service is spoken to here, OpenScientist (its API as read 2026-05-26
and used since): `POST /jobs`, `GET /jobs/{id}/status`,
`GET /jobs/{id}/artifacts` (a zip), `POST /jobs/{id}/cancel`.

The key reaches this module as a value and is put in one header. Nothing
here prints it, logs it, or writes it to a file.
"""
from __future__ import annotations

import html
import io
import json
import re
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable
from typing import Any

from catcore.contracts import model

from .engines import EngineFailure, Guide, Page, Work

#: (method, path, body) -> (HTTP status, the reply's bytes). Status 0: the
#: service was not reached.
Call = Callable[[str, str, dict[str, Any] | None], tuple[int, bytes]]

POLL_S = 45
#: How many polls in a row may fail before the run gives up on the service.
POLLS_LOST = 8
#: How many times the job's files are asked for before the run gives them up.
FILES_ATTEMPTS = 4
ENDED = ("completed", "failed", "cancelled")
ARTIFACTS_MAX_BYTES = 60_000_000
#: The most the run keeps of the service's own record, in files and in bytes.
RECORD_MAX_FILES = 150
RECORD_MAX_BYTES = 30_000_000
#: The most one kept file may hold: each is sent to the repository in one request.
FILE_MAX_BYTES = 10_000_000
REPORT_MAX_BYTES = 2_000_000
#: How much of the run's kits the service is sent.
KITS_MAX_CHARS = 12_000
_JOB_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")

#: Asked of the service with every task: a diagram a page can draw.
FORMAT_NOTE = ("Formatting: where a diagram helps, write it as a Mermaid code block (a fenced block marked "
               "`mermaid`). Do not draw diagrams, boxes or arrows with text characters.")

REPORT_MD, REPORT_HTML, REPORT_PDF = "final_report.md", "final_report.html", "final_report.pdf"
RECORD = "provenance/"
LOGS = ("agent-container.log", "claude_iterations.log")


def http(address: str, key: str, client_name: str | None = None) -> Call:
    base = address.rstrip("/")

    def call(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, bytes]:
        request = urllib.request.Request(
            f"{base}{path}", method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Authorization": f"Bearer {key}", "User-Agent": client_name or "cat-core-runner",
                     **({"Content-Type": "application/json"} if body is not None else {})},
        )
        try:
            with urllib.request.urlopen(request, timeout=300 if path.endswith("/artifacts") else 60) as reply:
                return reply.status, reply.read(ARTIFACTS_MAX_BYTES + 1)
        except urllib.error.HTTPError as err:
            return err.code, b""
        except (urllib.error.URLError, TimeoutError, OSError):
            return 0, b""

    return call


def _json(raw: bytes) -> dict[str, Any]:
    try:
        found = json.loads(raw or b"{}")
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def _refused(code: int) -> str:
    """The cause, for a reply that is not the one asked for."""
    if code in (401, 403):
        return "setup"  # the key, or the name the runner gives, is not admitted
    if code == 429:
        return "rate-limit"
    return "service-error"


def question(brief: model.Brief, kits: list[Guide] | None) -> tuple[str, bool]:
    """What the service is asked, as text; and whether the kits were cut
    to fit."""
    parts = [brief.task.strip()]
    if brief.context:
        parts.append("Context:\n" + brief.context.strip())
    returns = [one.name for one in brief.required_returns or []]
    if returns:
        parts.append("What must come back:\n" + "\n".join(f"- {name}" for name in returns))
    pages = list((brief.limits.may_read if brief.limits else None) or [])
    if pages:
        parts.append("Sources to start from:\n" + "\n".join(f"- {page}" for page in pages))
    cut = False
    if kits:
        text = "\n\n".join(f"## {one.name}\n{one.body.strip()}" for one in kits)
        cut = len(text) > KITS_MAX_CHARS
        parts.append("How the group that asks wants this kind of work done, and what it treats as "
                     "hazardous:\n\n" + text[:KITS_MAX_CHARS])
    parts.append(FORMAT_NOTE)
    return "\n\n".join(parts), cut


def cancel(call: Call, job_id: str) -> bool:
    """Tell the service to stop a job. True when it said it did."""
    if not _JOB_ID.fullmatch(job_id or ""):
        return False
    code, _ = call("POST", f"/jobs/{job_id}/cancel", None)
    return 200 <= code < 300


# The service's report names its figures by the path they had where the
# service made them (`file:///…/provenance/x.png`), and in its Markdown by a
# placeholder. Both are made paths beside the report, where the figures are kept.
_FIGURE_PATH = re.compile(r"file://[^\"'\s>)]*?/provenance/")
_FIGURE_MARK = re.compile(r"\{\{figure:([^|}]+?)(?:\|caption=([^}]*))?\}\}")


def beside(text: str) -> str:
    return _FIGURE_PATH.sub("provenance/", text)


def figures(markdown: str) -> str:
    return _FIGURE_MARK.sub(lambda m: f"![{(m.group(2) or '').strip()}](provenance/{m.group(1).strip()})",
                            markdown)


# A page that has a Mermaid block is given the script that draws it: each
# block drawn in place, its source kept beneath, and a block that does not
# draw left as the code it was. The script is loaded by the reader's
# browser from a public address at a pinned version.
MERMAID_VERSION = "11.4.1"
MERMAID_MARK = "cat-mermaid-renderer"
_MERMAID_KINDS = ("flowchart", "graph", "sequenceDiagram", "classDiagram", "stateDiagram", "erDiagram", "gantt",
                  "pie", "journey", "gitGraph", "mindmap", "timeline", "quadrantChart")
_MERMAID_SCRIPT = """
<style id="__MARK__-style">
  figure.cat-mermaid { margin: 1.2em 0; text-align: center; }
  figure.cat-mermaid svg { max-width: 100%; height: auto; }
  details.cat-mermaid-source { margin: 0 0 1.2em 0; font-size: 0.85em; }
  @media print {
    details.cat-mermaid-source { display: none; }
    figure.cat-mermaid { break-inside: avoid; page-break-inside: avoid; }
  }
</style>
<script type="module" id="__MARK__">
  const kinds = /^(__KINDS__)\\b/;
  try {
    const blocks = [...document.querySelectorAll("pre > code")].filter((code) =>
      code.classList.contains("language-mermaid") || kinds.test(code.textContent.trim()));
    if (blocks.length) {
      const { default: mermaid } = await import("https://cdn.jsdelivr.net/npm/mermaid@__VERSION__/dist/mermaid.esm.min.mjs");
      mermaid.initialize({ startOnLoad: false, securityLevel: "strict" });
      let n = 0;
      for (const code of blocks) {
        const pre = code.parentElement;
        try {
          const { svg } = await mermaid.render("cat-mermaid-" + (n++), code.textContent.trim());
          const figure = document.createElement("figure");
          figure.className = "cat-mermaid";
          figure.innerHTML = svg;
          const source = document.createElement("details");
          source.className = "cat-mermaid-source";
          const label = document.createElement("summary");
          label.textContent = "Diagram source (Mermaid)";
          source.append(label, pre.cloneNode(true));
          pre.replaceWith(figure, source);
        } catch (err) {
          document.querySelectorAll("[id^='dcat-mermaid-']").forEach((el) => el.remove());
        }
      }
    }
  } catch (err) { /* the code blocks stay as they are */ }
</script>
""".replace("__MARK__", MERMAID_MARK).replace("__VERSION__", MERMAID_VERSION).replace(
    "__KINDS__", "|".join(_MERMAID_KINDS))
_PRE_CODE = re.compile(r"<pre[^>]*>\s*<code([^>]*)>(.*?)</code>", re.DOTALL | re.IGNORECASE)


def has_mermaid(page: str) -> bool:
    for attributes, body in _PRE_CODE.findall(page or ""):
        first = html.unescape(body).strip().split("\n", 1)[0].strip().split(" ", 1)[0]
        if "language-mermaid" in attributes or first in _MERMAID_KINDS or first.startswith("stateDiagram"):
            return True
    return False


def drawn(page: str) -> str:
    """The page with the script that draws its Mermaid blocks, when it has
    one and has not the script already."""
    if not page or MERMAID_MARK in page or not has_mermaid(page):
        return page
    at = page.lower().rfind("</body>")
    return page[:at] + _MERMAID_SCRIPT + page[at:] if at >= 0 else page + _MERMAID_SCRIPT


def _opening(markdown: str) -> str:
    """The report's first paragraph of prose, as plain text."""
    for block in re.split(r"\n\s*\n", markdown):
        text = block.strip()
        if not text or text.startswith(("#", "```", "|", "![", "<", "---", "{{")):
            continue
        text = re.sub(r"[*_`>#]+", "", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text))
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) >= 40:
            return text[:500]
    return ""


def unpack(raw: bytes) -> tuple[dict[str, bytes], int]:
    """The files the run keeps from the service's zip, by their path under
    the run's directory; and how many of the service's record were left
    out as past what a run keeps. Nothing else in the zip is kept (the
    service's own tooling is in it)."""
    kept: dict[str, bytes] = {}
    left = 0
    size = 0
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            for info in sorted(archive.infolist(), key=lambda one: one.filename):
                name = info.filename
                if info.is_dir() or name.startswith("/") or ".." in name.split("/") or "\\" in name:
                    continue
                if name in (REPORT_MD, REPORT_HTML, REPORT_PDF):
                    if info.file_size <= (REPORT_MAX_BYTES if name != REPORT_PDF else FILE_MAX_BYTES):
                        kept["report" + name[len("final_report"):]] = archive.read(info)
                    elif name == REPORT_PDF:
                        left += 1
                    continue
                if name in LOGS:
                    name = RECORD + name
                if not name.startswith(RECORD) or not re.fullmatch(r"[A-Za-z0-9._/ +()-]{1,200}", name):
                    continue
                if (len(kept) >= RECORD_MAX_FILES or info.file_size > FILE_MAX_BYTES
                        or size + info.file_size > RECORD_MAX_BYTES):
                    left += 1
                    continue
                size += info.file_size
                kept[name] = archive.read(info)
    except (zipfile.BadZipFile, OSError, RuntimeError, ValueError):
        raise EngineFailure("outside-job-failed") from None
    return kept, left


def work(brief: model.Brief, *, name: str, call: Call, sleep: Callable[[float], None],
         over: Callable[[], bool], beat: Callable[[], None], noted: Callable[..., None],
         given: list[Page] | None = None, kits: list[Guide] | None = None,
         earlier_job: str | None = None) -> Work:
    """One job at the service, from the task to its report.

    `over` says whether the run's own time is used up; `beat` is called at
    each poll, so that the run reports that it exists while it waits;
    `noted` records a step, and the job's id when it is known.

    A run that was started again asks after the job an earlier run of the
    same Brief left (`earlier_job`) before it asks for another: a job that
    finished is collected, one still under way is waited for, and only one
    that failed, was stopped, or is not known there is replaced. So
    starting a run again loses nothing and asks for nothing twice.

    Nothing here tells the service to stop a job. A run that gives up
    waiting leaves the job as it is, for the run that follows; only a
    person's stop ends a job at the service (`cli.py`, `stop-outside`)."""
    asked, kits_cut = question(brief, kits)
    job_id = ""
    if earlier_job and _JOB_ID.fullmatch(earlier_job):
        code, raw = call("GET", f"/jobs/{earlier_job}/status", None)
        standing = _json(raw).get("status") if code == 200 else None
        if isinstance(standing, str) and standing and standing not in ("failed", "cancelled"):
            job_id = earlier_job
            noted("outside-job-picked-up", job=job_id, status=standing[:20])
        else:
            noted("outside-job-not-picked-up", status=code, standing=standing[:20] if isinstance(standing, str) else None)
    if not job_id:
        code, raw = call("POST", "/jobs", {"research_question": asked, "max_iterations": 1})
        if not 200 <= code < 300:
            noted("outside-job-not-taken", status=code)
            raise EngineFailure(_refused(code))
        job_id = str(_json(raw).get("id") or "")
        if not _JOB_ID.fullmatch(job_id):
            # Taken, as far as can be told, and not named in a way that can be asked after.
            noted("outside-job-not-named")
            raise EngineFailure("outside-job-failed")
        noted("outside-job-taken", job=job_id)

    lost = polls = 0
    state: dict[str, Any] = {}
    standing_now = ""
    while True:
        code, raw = call("GET", f"/jobs/{job_id}/status", None)
        polls += 1
        if code == 200:
            lost, state = 0, _json(raw)
            if state.get("status") in ENDED:
                break
            # Where the job stands at the service, each time that changes: waiting in its queue
            # and being worked on are different things to somebody reading why a run took long.
            standing = str(state.get("status") or "")[:20]
            if standing != standing_now:
                standing_now = standing
                noted("outside-job-standing", job=job_id, status=standing, polls=polls)
        else:
            lost += 1
            if lost >= POLLS_LOST:
                noted("outside-job-lost", status=code)
                raise EngineFailure("outside-job-failed")
        if over():
            # The run's own time is up, and the job is still at the service. That is not the
            # service's failure, and is not said as one: the run that follows asks after the job.
            noted("outside-job-over-time", job=job_id, status=standing_now or None, polls=polls)
            raise EngineFailure("outside-job-still-out")
        beat()
        sleep(POLL_S)
    iterations = state.get("current_iteration")
    noted("outside-job-ended", job=job_id, status=str(state.get("status"))[:20], polls=polls,
          iterations=iterations if isinstance(iterations, int) else None)
    if state.get("status") != "completed":
        raise EngineFailure("outside-job-failed")

    for attempt in range(1, FILES_ATTEMPTS + 1):
        code, raw = call("GET", f"/jobs/{job_id}/artifacts", None)
        if code == 200 or attempt == FILES_ATTEMPTS:
            break
        beat()
        sleep(POLL_S)
    if code != 200 or len(raw) > ARTIFACTS_MAX_BYTES:
        noted("outside-job-files-not-read", status=code)
        raise EngineFailure("outside-job-failed")
    files, left = unpack(raw)
    report = files.get("report.md", b"").decode("utf-8", errors="replace").strip()
    if not report:
        noted("outside-job-without-a-report")
        raise EngineFailure("outside-job-failed")
    report = figures(report) + "\n"
    files["report.md"] = report.encode()
    if "report.html" in files:
        files["report.html"] = drawn(beside(files["report.html"].decode("utf-8", errors="replace"))).encode()

    record = sorted(path for path in files if path.startswith(RECORD))
    made = Work(summary="", files=files, deliverable="report.md")
    made.artifacts.append({"path": "report.md", "description": f"The report {name} returned, as Markdown."})
    if "report.html" in files:
        made.artifacts.append({"path": "report.html", "description": "The same report as a page."})
    if "report.pdf" in files:
        made.artifacts.append({"path": "report.pdf", "description": "The same report as the service printed it."})
    made.artifacts += [{"path": path} for path in record]
    opening = _opening(report)
    made.summary = (f"The outside service {name} returned a report of {len(report):,} characters"
                    + (f", with {len(record)} file(s) of its own record of the work" if record else "")
                    + ". Nothing in it was checked by this run: it is the service's own account."
                    + (f" It opens: {opening}" if opening else ""))
    if given:
        made.could_not.append({
            "what": f"Give the outside service the {len(given)} file(s) given with the request.",
            "why": "The service takes a question as text. It was sent the task and nothing of the files.",
        })
    if kits_cut:
        made.could_not.append({
            "what": "Send the outside service the whole text of the run's kits.",
            "why": f"Their text is past the {KITS_MAX_CHARS:,} characters the wrapper sends; it was cut there.",
        })
    if left:
        made.could_not.append({
            "what": f"Keep {left} file(s) of what the service returned.",
            "why": "They are past the number or size of files a run keeps.",
        })
    return made
