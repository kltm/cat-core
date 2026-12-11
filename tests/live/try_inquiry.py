"""Try the Explorer's and the Antagonist's engines with an installation's
real model and the real places a run searches, with no ledger and no run.

    python tests/live/try_inquiry.py SETTINGS MODEL_KEY_FILE ["a question"]

The Explorer is asked the question. The Antagonist is then given a result
made here from one real page: one finding that says what the page says, and
one that says more than it does, both resting on the same passage. It prints
what each engine returned. Read it before a release that changes either
engine or its instructions: the candidates should be ones a run could test,
and the claim that outruns its source should not come out supported.

It reads public pages (Europe PMC, Wikipedia, and the page it quotes) and
asks the model. The key is read from its file and printed nowhere.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml
from catcore.contracts import parse
from catcore.model import make
from catcore.runner import engines, finders, inquiry

EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "examples" / "valid"
PAGE = "https://en.wikipedia.org/wiki/Crotamine"


def show(label: str, work: engines.Work) -> None:
    print(f"\n=== {label} ===\nsummary: {work.summary}")
    for one in work.statements:
        shown = {name: value for name, value in one.items() if name != "receipts"}
        shown["quotes"] = [receipt["quote"][:200] for receipt in one.get("receipts") or []]
        print(json.dumps(shown, indent=1, ensure_ascii=False))
    print("could not:", json.dumps(work.could_not, ensure_ascii=False))
    print("read:", [one["reference"][:90] for one in work.read])
    print("notes:", json.dumps(work.notes, ensure_ascii=False)[:600])
    print(f"model calls: {work.model_calls}; attempts: {work.attempts}")


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    settings = parse(Path(argv[0]).read_text(), "Settings")
    asked = make(settings.model, Path(argv[1]).read_text().strip(), timeout_s=180, retries=1)
    question = argv[2] if len(argv) > 2 else "By what routes might crotamine enter mammalian cells?"
    made = parse((EXAMPLES / "brief.yaml").read_text(), "Brief")
    brief = made.model_copy(update={"task": question, "limits": None, "context":
                                    "A toxinology group. It is recorded as refuted that crotamine enters only "
                                    "through clathrin-coated pits."})

    def find(plan: dict) -> tuple[list[engines.Page], list[dict]]:
        return finders.find(plan)

    show("the Explorer", inquiry.explorer(brief, engines.fetch, "runs/try", asked, find))

    page = engines.fetch(PAGE)
    # A real sentence of the page about the subject, not its navigation: one that is in the text exactly.
    quote = next((one for one in page.text.split("\n")
                  if "crotamine" in one.lower() and 80 < len(one.strip()) < 300 and "." in one
                  and one.strip() in page.text), "")
    if not quote:
        print("no sentence of the page could be quoted; nothing was tried", file=sys.stderr)
        return 1
    quote = quote.strip()
    receipt = {"claim": "x", "reference": PAGE, "quote": quote, "read_at": page.read_at}
    result = {"kind": "Result", "run_id": "r-0012-01", "statements": [
        {"id": "s1", "label": "finding", "text": quote, "receipts": [receipt]},
        {"id": "s2", "label": "finding", "receipts": [receipt],
         "text": "Crotamine has been shown in clinical trials to cure muscle tumours in people."}]}
    print(f"\n(the Antagonist is given two findings that both rest on this passage of {PAGE}:\n  {quote!r})")
    given = [engines.Page(reference="given:result-of-12.yaml", text=yaml.safe_dump(result), read_at=page.read_at,
                          standing="given")]
    task = brief.model_copy(update={"task": "Try each finding of the result this request builds on."})
    show("the Antagonist", inquiry.antagonist(task, engines.fetch, "runs/try", asked, find, given=given))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
