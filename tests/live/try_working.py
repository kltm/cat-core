"""Try the working phase with an installation's real model, inside the
runner image and with no repository: the agent that reads, fetches and
computes, and then the engine that composes the answer from what it read.

It is run in the image, as the image's own user, so that the agent's
commands are run apart from it as they are on a machine. No
`--security-opt no-new-privileges`: that flag blocks `sudo`, which the
agent's user has on a machine.

    docker build -f runner/Dockerfile -t cat-core-runner:dev .
    docker run --rm \\
      -v SETTINGS.yaml:/run/settings.yaml:ro -v MODEL_KEY_FILE:/run/model-key:ro \\
      -v "$PWD/tests/live/try_working.py:/try_working.py:ro" -v OUT_DIR:/out \\
      --entrypoint python cat-core-runner:dev /try_working.py "TASK" MINUTES [reader|explorer]

With `-v DATA_DIR:/data:ro` beside these, every file in that directory is
given to the run as a document a person gave with the request, which is how
a table is tried: the agent finds it in `given/` and computes on it.

With `-e CAT_SEARCH_KEY=...`, the run may also search the open web.

With `-v BRIEF.yaml:/run/brief.yaml:ro`, the Brief is that file and TASK is
not read (give `-`): it is how a request that went wrong on an installation
is tried again as it was, with the pages it named. A request's Brief is in
its repository, at `brief/RUN_ID/brief.yaml`.

Each step of the work is printed as it is taken, with the seconds since the
start: what stopped a phase is then on the screen with what the model
service said of it.

It asks the model (which costs what a short run costs), and changes nothing
anywhere but OUT_DIR, where it leaves the pages it read, the data it kept,
and the Result. The key is read from its file and printed nowhere.

**Read the output.** The point of the trial is the last three sections: what
the agent did, what the answer says, and whether a finding's quotation is in
the page the run kept. The system's own checks pass on an answer that says
nothing.
"""
from __future__ import annotations

import functools
import json
import os
import sys
import time
from pathlib import Path

import yaml
from catcore.contracts import model as contracts
from catcore.contracts import parse, validate
from catcore.model import make
from catcore.runner import builder, engines, finders, inquiry, investigate
from catcore.runner.workshop import Workshop, metadata_closed

RUN = "r-0001-01"
RUN_DIR = f"runs/{RUN}"


def main(task: str, minutes: float, which: str = "reader", out: Path = Path("/out")) -> int:
    settings = parse(Path("/run/settings.yaml").read_text(), "Settings").model
    key = Path("/run/model-key").read_text().strip()
    asked = make(settings, key, retries=engines.RUN_RETRIES)
    chat = builder.chat_model(provider=str(settings.provider), endpoint=settings.endpoint,
                             deployment=settings.deployment, api_version=settings.api_version, key=key)
    brief = contracts.Brief(
        kind="Brief", contract_version="0.1", id="brief-1-1",
        request=contracts.IssueRef(repository="example-org/ledger", number=1), task=task,
        runner_class="Researcher" if which == "reader" else "Explorer", latitude="narrow",
        limits=contracts.Limits(time_s=int(minutes * 60)),
        written_by=contracts.Actor(actor_class="cat", account="example-cat[bot]"))
    if Path("/run/brief.yaml").is_file():
        brief = parse(Path("/run/brief.yaml").read_text(), "Brief")

    search_key = os.environ.get("CAT_SEARCH_KEY", "").strip()
    find = (functools.partial(finders.find, post=finders.poster(search_key)) if search_key else finders.find)
    given = []
    for path in sorted(Path("/data").glob("*")) if Path("/data").is_dir() else []:
        if path.is_file():
            try:
                given.append(engines.Page(reference=f"{engines.GIVEN}{path.name}", text=path.read_text(),
                                          read_at="2026-12-15T00:00:00Z", standing="given"))
            except (OSError, UnicodeDecodeError):
                print(f"given: {path.name} is not text, and is left out", flush=True)
    print(f"the cloud's address for a machine's data is closed here: {metadata_closed()}; "
          f"given: {[one.reference for one in given]}; web search: {bool(search_key)}", flush=True)

    shop = Workshop()
    began = time.monotonic()
    notes: list[dict] = []

    def noted(step: str, **said: object) -> None:
        notes.append({"step": step, **said})
        print(f"{time.monotonic() - began:6.0f}s {step} {json.dumps(said, ensure_ascii=False)[:600]}", flush=True)

    found = investigate.investigate(
        brief, chat=chat, workshop=shop, read_page=engines.fetch, find=find,
        over=lambda: time.monotonic() - began > 0.5 * minutes * 60,
        given=given, web=bool(search_key), asked=asked, noted=noted)
    print(f"\n=== the working phase, in {time.monotonic() - began:.0f}s ===", flush=True)
    print(f"stopped={found.stopped!r} pages_read={len(found.pages)} data_kept={len(found.artifacts)} "
          f"model_calls={found.model_calls} tokens_in={found.tokens_in} tokens_out={found.tokens_out}", flush=True)
    print(f"steps noted: {len(notes)}", flush=True)
    print("pages:", [one.reference for one in found.pages], flush=True)
    print("data kept:", json.dumps(found.artifacts), flush=True)
    print("\n--- its own account of what it did ---\n" + (found.account or "(it said nothing)"), flush=True)

    composed = time.monotonic()
    pages, did = list(found.pages), investigate.did(found)
    try:
        if which == "explorer":
            work = inquiry.explorer(brief, engines.fetch, RUN_DIR, asked, find, given, worked=pages, did=did)
        else:
            work = engines.reader(brief, engines.fetch, RUN_DIR, asked, given=given, found=pages, did=did)
    except engines.EngineFailure as failure:
        print(f"\n=== the answer could not be composed: {failure.cause} {failure.detail}", flush=True)
        return 1
    found.merge_into(work)
    print(f"\n=== the answer, composed in {time.monotonic() - composed:.0f}s ===", flush=True)
    print("summary:", work.summary, flush=True)
    for one in work.statements:
        print(f"\n[{one['label']}] {one['text']}", flush=True)
        for receipt in one.get("receipts") or []:
            print(f"    quoting {receipt['reference']}: {receipt['quote'][:200]!r}", flush=True)
    print("\ncould not:", json.dumps(work.could_not, indent=1), flush=True)
    print("artifacts:", json.dumps(work.artifacts), flush=True)

    # Every quotation is checked against the page the run kept, which is what
    # the blackboard will do. A finding whose quotation is not in its own kept
    # page is the failure this phase could have introduced.
    kept = {one["reference"]: work.files.get(one["path"].removeprefix(f"{RUN_DIR}/"), b"") for one in work.read}
    wrong = [receipt["quote"][:80] for one in work.statements for receipt in one.get("receipts") or []
             if receipt["quote"] not in kept.get(receipt["reference"], b"").decode("utf-8", "replace")]
    findings = [one for one in work.statements if one["label"] == "finding"]
    print(f"\n=== {len(findings)} finding(s), {len(work.statements) - len(findings)} idea(s); "
          f"quotations not in their kept page: {wrong}", flush=True)

    for name, content in work.files.items():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        (out / name).write_bytes(content)
    result = {"kind": "Result", "contract_version": "0.1", "run_id": RUN,
              "brief": {"path": "brief/r-0001-01/brief.yaml", "sha256": "a" * 64},
              "runner_class": brief.runner_class, "engine": which,
              "image_digest": "sha256:" + "0" * 64,
              "summary": work.summary, "statements": work.statements, "read": work.read,
              "could_not": work.could_not or None,
              "artifacts": [{**one, "path": f"{RUN_DIR}/{one['path']}"} for one in work.artifacts] or None,
              "spent": {"seconds": int(time.monotonic() - began), "model_calls": work.model_calls}}
    result = {name: value for name, value in result.items() if value is not None}
    (out / "result.yaml").write_text(yaml.safe_dump(result, sort_keys=False))
    report = validate(result, kind="Result")
    print(f"the Result is one: {report.ok} {report.names()}", flush=True)
    return 0 if report.ok and not wrong and work.statements else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], float(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "reader"))
