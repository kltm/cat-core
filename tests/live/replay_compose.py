"""Compose a Researcher's answer again from the pages a finished run kept,
with an installation's real model, through the runner's own composing path.

    uv run python tests/live/replay_compose.py SETTINGS MODEL_KEY_FILE REQUEST_CLONE RUN_ID [TIMES]

REQUEST_CLONE is a clone of the request's repository (`r-NNNN`), which holds
the run's Brief (`brief/RUN_ID/brief.yaml`), its Result, and each page it
read (`runs/RUN_ID/sources/`). Nothing is fetched and nothing is written:
each time, the same pages are given to the model and what came of it is
printed, or the cause of the failure with what was said of it.

It is how a failure to compose is told from a failure of the work. Two runs
of three on one Brief ended `no-output` after reading their pages, and this,
on the pages the third had kept, showed two calls of four coming back empty
with the whole of their room spent on reasoning (2026-12-25). Read it before
a release that changes the composing call, what it is shown, or the room a
call is given (`model/.../azure.py`). The model's answers differ from call
to call, which is the point of asking more than once. The key is read from
its file and printed nowhere.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import yaml
from catcore.contracts import parse
from catcore.model import make
from catcore.runner import engines


def main(argv: list[str]) -> int:
    if len(argv) < 4:
        print(__doc__, file=sys.stderr)
        return 2
    settings = parse(Path(argv[0]).read_text(), "Settings").model
    asked = make(settings, Path(argv[1]).read_text().strip(), retries=engines.RUN_RETRIES)
    clone, run_id = Path(argv[2]), argv[3]
    times = int(argv[4]) if len(argv) > 4 else 3
    brief = parse((clone / "brief" / run_id / "brief.yaml").read_text(), "Brief")
    run_dir = clone / "runs" / run_id
    result = yaml.safe_load((run_dir / "result.yaml").read_text())
    pages = [engines.Page(reference=one["reference"], read_at=one["read_at"],
                          text=(run_dir / "sources" / f"page-{number}.txt").read_text())
             for number, one in enumerate(result.get("read") or [], start=1)]
    print(f"{len(pages)} page(s), {sum(len(page.text) for page in pages)} characters")

    def none_is_fetched(reference: str) -> engines.Page:
        raise engines.PageNotRead(reference, "unreachable")

    failed = 0
    for turn in range(1, times + 1):
        began = time.monotonic()
        try:
            work = engines.reader(brief, none_is_fetched, f"runs/{run_id}", asked, found=pages)
        except engines.EngineFailure as failure:
            failed += 1
            print(f"{turn}: {time.monotonic() - began:.0f}s FAILED {failure.cause} {failure.detail}", flush=True)
            continue
        findings = sum(1 for one in work.statements if one["label"] == "finding")
        print(f"{turn}: {time.monotonic() - began:.0f}s composed {len(work.statements)} statement(s), {findings} of "
              f"them findings, and {len(work.could_not)} thing(s) it could not do; {work.model_calls} call(s), "
              f"{work.tokens_in} tokens in, {work.tokens_out} out", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
