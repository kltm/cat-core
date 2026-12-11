"""Where the blackboard keeps what a pass found nothing to do on.

A pass over the ledger reads each issue changed since the point it starts
from. An issue it found nothing to do on is remembered with GitHub's stamp
of its last change, and is not read again until that stamp changes. That
memory was in the process only, so every restart read every issue again:
on C-BRAIN's ledger, fifty issues at about two seconds each, at every
release.

So it is kept in a file where the service has one. Nothing is decided from
it: an issue it does not name, or names with another stamp, is simply read
again, and a file that cannot be read or written is no reason to stop.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

#: How many issues are kept. The newest by stamp win, so a long-running
#: installation keeps what it has lately looked at.
MOST = 2000


class Settled:
    """The stamps, kept in a file. Without a path it is kept in memory
    only, which is what a test and a one-off command want."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        #: Why the file could not be read or written, for the journal.
        self.error = ""

    def read(self) -> dict[int, str]:
        if self.path is None or not self.path.is_file():
            return {}
        try:
            data = json.loads(self.path.read_text())
        except (OSError, ValueError) as err:
            self.error = type(err).__name__
            return {}
        if not isinstance(data, dict):
            return {}
        return {int(number): stamp for number, stamp in data.items()
                if str(number).isdigit() and isinstance(stamp, str)}

    def write(self, settled: dict[int, str]) -> None:
        if self.path is None:
            return
        kept = dict(sorted(settled.items(), key=lambda one: (one[1], one[0]))[-MOST:])
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile("w", dir=self.path.parent, delete=False) as handle:
                json.dump({str(number): stamp for number, stamp in kept.items()}, handle)
                beside = Path(handle.name)
            os.replace(beside, self.path)
            self.error = ""
        except OSError as err:
            # The next pass tries again; until then the stamps are in the process only.
            self.error = type(err).__name__
