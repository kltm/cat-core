"""Read addresses as a run reads a page, in the runner image, and print
what came back of each: how much text and how it begins, or why not.

    docker build -f runner/Dockerfile -t cat-core-runner:dev .
    docker run --rm -v "$PWD/tests/live/try_fetch.py:/try_fetch.py:ro" \\
      --entrypoint python cat-core-runner:dev /try_fetch.py ADDRESS [ADDRESS ...]

It is run in the image because that is where the browser is: outside it a
page is read by a plain request alone, which is not how a run reads one.
Nothing is asked of a model and nothing is written.

Read it before a release that changes how a page is read
(`runner/.../engines.py`, `fetch` and what it calls; `finders.article`),
with one address of each kind a run is sent after: an article's page, a PDF,
a spreadsheet, a record at Europe PMC, and a site known to refuse an
automated client. **What a site answers depends on where it is asked
from**: a refusal here may be a page from an installation's cloud, and the
other way about.
"""
from __future__ import annotations

import sys

from catcore.runner import engines

for address in sys.argv[1:]:
    try:
        page = engines.fetch(address)
    except engines.PageNotRead as err:
        print(f"NOT READ ({err.why}): {address}", flush=True)
        continue
    print(f"READ {len(page.text)} characters: {address}\n     {' '.join(page.text.split())[:240]!r}", flush=True)
