"""Try the builder's parts with an installation's real model, inside the
runner image and with no repository: the tests written from a task, the
building to them, and the tests run again on the product alone.

It is run in the image, as the image's own user, so that the builder's
commands are run apart from it as they are on a machine. No
`--security-opt no-new-privileges` here: that flag blocks `sudo`, which the
builder's user has on a machine, so with it a product that installs a system
package would fail here and pass there.

    docker build -f runner/Dockerfile -t cat-core-runner:dev .
    docker run --rm \\
      -v SETTINGS.yaml:/run/settings.yaml:ro -v MODEL_KEY_FILE:/run/model-key:ro \\
      -v "$PWD/tests/live/try_builder.py:/try_builder.py:ro" -v OUT_DIR:/out \\
      --entrypoint python cat-core-runner:dev /try_builder.py "TASK" MINUTES

With `-v TESTS_DIR:/tests:ro` beside these, the tests are not written: the
ones in that directory are used (a `tests.yaml` and its `files/`, as a run
keeps them), so that a builder can be tried on tests an earlier run had.

It asks the model (which costs what a short run costs), and changes nothing
anywhere but OUT_DIR, where it leaves the tests and the product. The key is
read from its file and printed nowhere.
"""
import json
import sys
import time
from pathlib import Path

import yaml
from catcore.contracts import model as contracts
from catcore.contracts import parse, validate
from catcore.model import make
from catcore.runner import acceptance, builder
from catcore.runner.workshop import Workshop, metadata_closed

RUN, BRIEF = "r-0001-01", {"path": "brief/r-0001-01/brief.yaml", "sha256": "a" * 64}


def main(task: str, minutes: float, out: Path = Path("/out")) -> int:
    settings = parse(Path("/run/settings.yaml").read_text(), "Settings").model
    key = Path("/run/model-key").read_text().strip()
    asked = make(settings, key)
    chat = builder.chat_model(provider=str(settings.provider), endpoint=settings.endpoint,
                              deployment=settings.deployment, api_version=settings.api_version, key=key)
    brief = contracts.Brief(kind="Brief", contract_version="0.1", id="brief-1-1",
                            request=contracts.IssueRef(repository="example-org/ledger", number=1), task=task,
                            runner_class="Builder", latitude="narrow",
                            written_by=contracts.Actor(actor_class="cat", account="example-cat[bot]"))
    print("the cloud's address for a machine's data is closed here:", metadata_closed(), flush=True)
    shop = Workshop()
    if not shop.open():
        print("the workshop could not be made ready")
        return 1
    began = time.monotonic()
    kept = Path("/tests/tests.yaml")
    if kept.is_file():
        # The tests of an earlier run, as it kept them; only its own run's id and Brief are not this trial's.
        record = {**yaml.safe_load(kept.read_text()), "run_id": RUN, "brief": BRIEF}
        files = {path.name: path.read_bytes() for path in sorted((kept.parent / "files").glob("*")) if path.is_file()}
        record["files"] = [{"path": f"runs/{RUN}/tests/files/{name}", "sha256": __import__("hashlib").sha256(content).hexdigest()}
                           for name, content in files.items()]
        written = acceptance.Written(record=record, files=files)
    else:
        written = acceptance.write(brief, asked, run_id=RUN, brief_ref=BRIEF)
    written, hollow = acceptance.sound(shop, written)
    first = [one["id"] for one in hollow]
    if hollow:
        try:
            written, hollow = acceptance.sound(shop, acceptance.write(brief, asked, run_id=RUN, brief_ref=BRIEF,
                                                                     so_far=written, hollow=hollow))
        except acceptance.NoTests:
            pass
    print(f"tests written in {time.monotonic() - began:.0f}s: {len(written.tests)} kept; passed with nothing built "
          f"at first: {first}; left out in the end: {[one['id'] for one in hollow]}", flush=True)
    print(yaml.safe_dump(written.record["tests"], sort_keys=False, width=140), flush=True)
    start = time.monotonic()
    built = builder.build(brief, chat=chat, workshop=shop, written=written, asked=asked,
                          over=lambda: time.monotonic() - start > minutes * 60)
    print("what the builder's steps noted:", json.dumps(built.notes), "| an objection upheld:", built.objection, flush=True)
    print(f"built in {time.monotonic() - start:.0f}s: rounds={built.rounds} stopped={built.stopped!r} "
          f"passed={built.tried.passed} model_calls={built.model_calls} tokens_in={built.tokens_in} "
          f"tokens_out={built.tokens_out}", flush=True)
    print("how the tests ended:", built.tried.ran, flush=True)
    print("the product:", {name: len(content) for name, content in built.files.items()},
          "left out:", built.left_out, flush=True)
    work = builder.as_work(built, written, brief, asked, f"runs/{RUN}")
    if work.failure:
        print("the failure report:", json.dumps(work.failure, indent=1)[:3000], flush=True)
    # The checkout a replay is given: the product and the tests, and nothing else.
    checkout = Path("/tmp/checkout")
    for name, content in {**work.files, **written.to_push()}.items():
        for root in (checkout / "runs" / RUN, out):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(content)
    report = acceptance.replay(checkout, RUN, "0" * 40, Workshop(Path("/work-again")))
    again = [one["passed"] for one in report.get("ran") or []]
    print(f"run again on the product alone: prepared={report['prepared']}, {sum(again)} of {len(again)} passed; "
          f"the report is one: {validate(report, kind='ReplayReport').ok}", flush=True)
    return 0 if built.tried.passed and report["prepared"] and all(again) and again else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], float(sys.argv[2])))
