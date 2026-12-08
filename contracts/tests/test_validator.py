from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from catcore.contracts import (
    CONTRACT_VERSION,
    Context,
    Failed,
    causes,
    dump,
    model,
    parse,
    runner_text_fields,
    validate,
)
from catcore.contracts.cli import main as cli_main

ROOT = Path(__file__).resolve().parent.parent
VALID = ROOT / "examples" / "valid"


def load(name: str) -> dict:
    return yaml.safe_load((VALID / name).read_text())


# ----- the answer names the check and the place, never the value -----------


def test_a_failed_check_never_carries_the_value() -> None:
    data = load("result.yaml")
    data["summary"] = "The participant's number is 000-12-3456."
    data["brief"]["sha256"] = "SECRET-LOOKING-VALUE"
    report = validate(data)
    assert Failed("identity.social-security-number", "summary") in report.failed
    assert Failed("form.pattern", "brief.sha256") in report.failed
    text = json.dumps(report.as_dict())
    assert "000-12-3456" not in text and "SECRET-LOOKING-VALUE" not in text


def test_where_names_the_item_of_a_list() -> None:
    data = load("result.yaml")
    del data["statements"][0]["receipts"][0]["quote"]
    report = validate(data)
    assert report.failed == [Failed("form.required", "statements[0].receipts[0].quote")]


def test_the_expected_kind_is_enforced() -> None:
    assert validate(load("brief.yaml"), kind="Result").names() == ["form.kind"]
    assert validate(load("brief.yaml"), kind="Brief").ok


def test_text_that_is_not_yaml() -> None:
    assert validate("kind: [unclosed").names() == ["form.not-readable"]
    assert validate(b"\xff\xfe").names() == ["form.not-readable"]


def test_json_text_is_read_too() -> None:
    assert validate(json.dumps(load("request.yaml"))).ok


# ----- checks that need a context -------------------------------------------


def test_checks_that_need_a_context_are_listed_as_not_run() -> None:
    assert validate(load("brief.yaml")).not_run == [
        "brief.class-not-known",
        "brief.latitude-not-allowed",
    ]
    assert "result.answers-another-brief" in validate(load("result.yaml")).not_run
    assert "manifest.checksum-differs" in validate(load("manifest.yaml")).not_run


def classes() -> dict[str, model.RunnerClassDefinition]:
    definition = parse(load("runner-class-definition.yaml"), "RunnerClassDefinition")
    return {definition.name: definition}


def test_a_brief_against_the_class_definitions() -> None:
    ctx = Context(classes=classes())
    assert validate(load("brief.yaml"), context=ctx).ok
    brief = load("brief.yaml") | {"runner_class": "Wizard"}
    assert validate(brief, context=ctx).names() == ["brief.class-not-known"]
    brief = load("brief.yaml") | {"latitude": "open"}
    assert validate(brief, context=ctx).names() == ["brief.latitude-not-allowed"]


def test_a_result_must_answer_the_pinned_brief() -> None:
    result = load("result.yaml")
    pinned = model.FileRef(**result["brief"])
    ctx = Context(brief=pinned, classes=classes())
    report = validate(result, context=ctx)
    assert report.ok and report.not_run == []
    other = model.FileRef(path=pinned.path, sha256="0" * 64)
    assert validate(result, context=Context(brief=other, classes=classes())).names() == [
        "result.answers-another-brief"
    ]


def test_a_manifest_against_the_files() -> None:
    files = {"runs/r-1/result.yaml": b"one", "runs/r-1/notes/a.md": b"two"}
    manifest = {
        "kind": "Manifest",
        "contract_version": CONTRACT_VERSION,
        "run_id": "r-1-01",
        "files": [
            {"path": p, "sha256": hashlib.sha256(c).hexdigest(), "bytes": len(c), "role": "other"}
            for p, c in files.items()
        ],
    }
    ctx = Context(read_file=files.get)
    assert validate(manifest, context=ctx).ok
    files["runs/r-1/notes/a.md"] = b"changed"
    assert validate(manifest, context=ctx).failed == [
        Failed("manifest.checksum-differs", "runs/r-1/notes/a.md")
    ]
    del files["runs/r-1/result.yaml"]
    assert Failed("manifest.file-missing", "runs/r-1/result.yaml") in validate(
        manifest, context=ctx
    ).failed


# ----- the tables beside the schema agree with it ---------------------------


def test_every_cause_has_a_sentence_and_the_tables_name_only_causes() -> None:
    listed = {cause.value for cause in model.FailureCause}
    assert set(causes.SENTENCES) == listed
    assert set(causes.EXIT_CODES) <= listed
    assert causes.RETRYABLE <= listed
    codes = list(causes.EXIT_CODES.values())
    assert len(codes) == len(set(codes))
    assert all(causes.EXIT_MIN <= code <= causes.EXIT_MAX for code in codes)
    assert causes.cause_for_exit_code(11) == "model-timeout"
    assert causes.cause_for_exit_code(0) is None


def test_outcome_has_four_values() -> None:
    assert [o.value for o in model.Outcome] == ["done", "failed", "cancelled", "timed-out"]


def test_text_a_runner_wrote_is_marked_in_the_schema() -> None:
    assert runner_text_fields(model.Result) == ["summary"]
    assert runner_text_fields(model.Statement) == ["text"]
    assert set(runner_text_fields(model.Receipt)) == {"claim", "quote", "searched"}
    assert runner_text_fields(model.StatusRecord) == []
    assert runner_text_fields(model.LaunchEnvelope) == []


def test_a_known_error_sentence_is_accepted_in_a_status_record() -> None:
    status = load("status-record.yaml") | {
        "state": "failed",
        "error": "the run's workflow job ended with: cancelled",
    }
    assert validate(status).ok


# ----- round trip, the command, and the generated files ---------------------


@pytest.mark.parametrize("path", sorted(VALID.glob("*.yaml")), ids=lambda p: p.name)
def test_a_structure_written_out_reads_back_the_same(path: Path) -> None:
    data = yaml.safe_load(path.read_text())
    obj = parse(data, data["kind"])
    again = parse(dump(obj), data["kind"])
    assert again == obj


def test_the_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli_main([str(VALID / "result.yaml")]) == 0
    bad = ROOT / "examples" / "invalid" / "result-finding-without-receipt.yaml"
    assert cli_main(["--json", str(bad)]) == 1
    out = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert out["failed"] == [{"check": "result.finding-without-receipt", "where": "statements[0]"}]


def test_the_generated_files_match_the_schema(tmp_path: Path) -> None:
    """`make gen` was run after the last change to the schema."""
    bin_dir = Path(sys.executable).parent
    schema = "schema/cat_core.yaml"  # relative, as the Makefile runs it: the output names it
    generated = ROOT / "src" / "catcore" / "contracts" / "generated"
    for tool, name in (("gen-pydantic", "model.py"), ("gen-json-schema", "cat_core.schema.json")):
        if not (bin_dir / tool).exists():
            pytest.skip("linkml is not installed")
        fresh = subprocess.run(
            [str(bin_dir / tool), schema], capture_output=True, text=True, check=True, cwd=ROOT
        ).stdout
        assert fresh == (generated / name).read_text(), f"{name} is stale: run `make gen`"


# ----- inputs made to get past a check ---------------------------------------


def test_an_id_with_a_trailing_newline_does_not_pass_its_pattern() -> None:
    status = load("status-record.yaml") | {"run_id": "r-0012-01\n"}
    assert validate(status).failed == [Failed("form.pattern", "run_id")]
    result = load("result.yaml")
    result["brief"]["sha256"] = "a" * 64 + "\n"
    assert Failed("form.pattern", "brief.sha256") in validate(result).failed


def test_yaml_aliases_are_not_read() -> None:
    text = "kind: Request\ncontract_version: '0.1'\na: &a [x, x]\nb: [*a, *a]\n"
    assert validate(text).names() == ["form.not-readable"]


def test_a_structure_nested_too_deeply_is_refused() -> None:
    deep: dict = {"kind": "Request", "contract_version": "0.1"}
    inner = deep
    for _ in range(40):
        inner["x"] = {}
        inner = inner["x"]
    assert validate(deep).names() == ["form.nested-too-deeply"]
    assert validate("[" * 5000 + "]" * 5000).names() == ["form.not-readable"]


@pytest.mark.parametrize("path", ["/etc/passwd", "../x", "a/../../x", "", "a\\b", "a\nb", "a\x00b"])
def test_paths_that_are_not_plainly_inside_the_repository(path: str) -> None:
    manifest = load("manifest.yaml")
    manifest["files"][0]["path"] = path
    assert "manifest.path-not-inside-run" in validate(manifest).names()
