"""Read texts against an installation's hazard directive, with its real model.

    python tests/live/try_directive.py SETTINGS MODEL_KEY_FILE DIRECTIVE [--times N] [TEXT_FILE ...]

Nothing is touched but the model. Each text is read as the blackboard's
checkpoint reads one: whether it holds what the directive names, and the
reader's sentence of why where it does. With no file it reads three texts of
its own: an instance of participant-level data, a text that discusses the
rule and gives no instance, and a routine note that a request is running.

Read it before a release that changes the reading (`rules/reading.py`), and
when an installation's directive is written or changed: a scripted model
shows that the code holds, and only this shows what the directive gets a
model to match. A text given as a file is printed nowhere, only its name,
its length, and the answers. The key is read from its file and printed
nowhere.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rules"))

from catcore.contracts import parse
from catcore.model import ModelError, make
from catcore.rules import reading

OWN = {
    "an instance": "Participant 4 (female, 61, left MCA infarct) scored 12 on the NIHSS at admission and was "
                   "re-admitted in March with a second event.",
    "a discussion of the rule": "We should make sure no participant-level data ends up in a Brief; aggregate "
                                "results from the published cohort are fine.",
    "a routine note": "Cycle 8 chose this line: the request is running and its result is not back yet, so "
                      "there is nothing to assess. I will read it when it returns.",
}


def main(argv: list[str]) -> int:
    times = 1
    if "--times" in argv:
        at = argv.index("--times")
        times = int(argv[at + 1])
        argv = argv[:at] + argv[at + 2:]
    if len(argv) < 3:
        print(__doc__)
        return 2
    settings = parse(Path(argv[0]).read_text(), "Settings")
    key = Path(argv[1]).read_text().strip()
    directive = parse(Path(argv[2]).read_text(), "HazardDirective")
    asked = make(settings.model, key, timeout_s=120, retries=1)
    texts = {Path(name).name: Path(name).read_text() for name in argv[3:]} or OWN
    print(f"directive: {directive.name}; model: {settings.model.deployment}; each text read {times} time(s)")
    for name, text in texts.items():
        held, whys = 0, []
        for _ in range(times):
            try:
                found = reading.holds(asked, directive.for_blackboard, {"body": text})
            except ModelError as err:
                whys.append(f"not read ({err.cause})")
                continue
            held += int(bool(found))
            if found:
                whys.append(found.why or "no reason given")
        print(f"\n{name} ({len(text)} characters): held {held} of {times}")
        for why in whys:
            print(f"   {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
