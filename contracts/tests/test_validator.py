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
    assert report.ok and "result.answers-another-brief" not in report.not_run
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
    assert validate(manifest, context=ctx).failed == [Failed("manifest.checksum-differs", "files[1]")]
    del files["runs/r-1/result.yaml"]
    assert Failed("manifest.file-missing", "files[0]") in validate(manifest, context=ctx).failed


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
    assert set(runner_text_fields(model.Statement)) == {"text", "would_support", "would_refute", "ran"}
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


@pytest.mark.parametrize(
    "path",
    ["/etc/passwd", "../x", "a/../../x", "", "a\\b", "a\nb", "a\x00b", "%2e%2e/x", "~/x", "a//b",
     "./a", "a/", "a?b", "a#b"],
)
def test_paths_that_are_not_plainly_inside_the_repository(path: str) -> None:
    manifest = load("manifest.yaml")
    manifest["files"][0]["path"] = path
    assert Failed("path.not-inside-repository", "files[0].path") in validate(manifest).failed


def test_a_plain_path_with_spaces_or_other_scripts_is_accepted() -> None:
    manifest = load("manifest.yaml")
    manifest["files"][0]["path"] = "runs/r-0012-01/notes/r\u00e9sum\u00e9 (final) v2.md"
    assert validate(manifest).ok


def test_every_path_a_structure_carries_is_checked() -> None:
    acceptance = load("acceptance.yaml")
    acceptance["result"]["path"] = "/etc/hostname"
    assert validate(acceptance).failed == [Failed("path.not-inside-repository", "result.path")]
    envelope = load("launch-envelope.yaml")
    envelope["paths"]["verdict"] = "../blackboard/acceptance.yaml"
    assert validate(envelope).failed == [Failed("path.not-inside-repository", "paths.verdict")]
    result = load("result.yaml")
    result["statements"][0]["receipts"][0]["source"]["path"] = "a/../../b"
    assert Failed("path.not-inside-repository", "statements[0].receipts[0].source.path") in (
        validate(result).failed
    )


def test_parse_refuses_whatever_validate_fails() -> None:
    request = load("request.yaml") | {"ask": "The number is 000-12-3456."}
    with pytest.raises(ValueError, match="identity.social-security-number at ask") as caught:
        parse(request, "Request")
    assert "000-12-3456" not in str(caught.value)
    settings = load("settings.yaml")
    settings["results_policy"] = {"audience": "org", "delivery": "pages"}
    with pytest.raises(ValueError, match="results-policy.pair-not-accepted"):
        parse(settings, "Settings")


def test_a_key_the_writer_chose_is_never_repeated() -> None:
    request = load("request.yaml")
    request["000-12-3456"] = "x"
    report = validate(request)
    assert report.failed == [Failed("form.unknown-field", "")]
    request = load("request.yaml")
    request["asker"]["a key with words"] = "date of birth: 1901-01-01"
    assert Failed("identity.date-of-birth", "asker.?") in validate(request).failed
    assert "a key with words" not in json.dumps(validate(request).as_dict())


def test_a_repeated_id_is_named_by_its_position() -> None:
    result = load("result.yaml")
    result["statements"][1]["id"] = "s1"
    assert validate(result).failed == [Failed("result.statement-id-repeated", "statements[1]")]


def test_a_time_with_no_zone_is_read_as_utc_and_nothing_is_raised() -> None:
    status = load("status-record.yaml") | {"updated_at": "2026-12-07T17:52:00"}
    assert validate(status).ok
    status["updated_at"] = "2026-12-07T17:00:00"
    assert validate(status).names() == ["status.updated-before-started"]


# ----- a receipt against the page as the run read it --------------------------


def test_a_quotation_is_checked_against_the_kept_copy_of_its_source() -> None:
    result = load("result.yaml")
    receipt = result["statements"][0]["receipts"][0]
    page = b"We found that crotamine selectively inhibits Kv1.3 channels in these cells."
    receipt["source"]["sha256"] = hashlib.sha256(page).hexdigest()
    files = {receipt["source"]["path"]: page}
    ctx = Context(read_file=files.get)
    where = "statements[0].receipts[0]"
    assert not [f for f in validate(result, context=ctx).failed if f.check.startswith("receipt.")]

    receipt["quote"] = "crotamine cures everything"
    assert Failed("receipt.quote-not-in-source", where) in validate(result, context=ctx).failed
    files[receipt["source"]["path"]] = page + b" Changed since."
    assert Failed("receipt.source-differs", where) in validate(result, context=ctx).failed
    files.clear()
    assert Failed("receipt.source-not-kept", where) in validate(result, context=ctx).failed
    del receipt["source"]
    assert Failed("receipt.source-not-kept", where) in validate(result, context=ctx).failed
    # With no files to read, the three checks are named as not run.
    assert "receipt.quote-not-in-source" in validate(result).not_run


def _returning(document: bytes, **changes: object) -> tuple[dict, dict[str, bytes]]:
    result = load("result-document.yaml")
    path = result["deliverable"]["path"]
    result["deliverable"]["sha256"] = hashlib.sha256(document).hexdigest()
    result.update(changes)
    return result, {path: document}


def test_a_document_a_result_returns_is_the_file_it_names_and_is_text() -> None:
    result, files = _returning(b"# A report\n\nWhat is known of crotamine.\n")
    assert validate(result, kind="Result", context=Context(read_file=files.get)).names() == []
    # With no way to read the run's files, the checks are said not to have been run.
    assert "result.deliverable-missing" in validate(result, kind="Result").not_run
    assert validate(result, kind="Result", context=Context(read_file={}.get)).names() == ["result.deliverable-missing"]
    changed = {path: content + b"more" for path, content in files.items()}
    assert validate(result, kind="Result", context=Context(read_file=changed.get)).names() == [
        "result.deliverable-not-as-named"]
    for not_text in (b"\x00\x01binary", b"\xff\xfe not utf-8"):
        result, files = _returning(not_text)
        assert validate(result, kind="Result", context=Context(read_file=files.get)).names() == [
            "result.deliverable-not-text"]


def test_a_document_past_what_is_read_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    from catcore.contracts import validator

    monkeypatch.setattr(validator, "DELIVERABLE_MAX_BYTES", 20)
    result, files = _returning(b"x" * 21)
    assert validate(result, kind="Result", context=Context(read_file=files.get)).names() == [
        "result.deliverable-too-large"]
    result, files = _returning(b"x" * 20)
    assert validate(result, kind="Result", context=Context(read_file=files.get)).ok


def test_the_identity_guard_reads_a_returned_document() -> None:
    result, files = _returning(b"The subject's social security number is 078-05-1120.\n")
    report = validate(result, kind="Result", context=Context(read_file=files.get))
    assert [(f.check, f.where) for f in report.failed] == [("identity.social-security-number", "deliverable")]


def test_a_document_alone_is_something_returned() -> None:
    result, files = _returning(b"# A report\n", artifacts=None)
    del result["artifacts"]
    assert validate(result, kind="Result", context=Context(read_file=files.get)).ok


def test_settings_name_an_outside_service_once() -> None:
    settings = load("settings.yaml")
    settings["services"].append(dict(settings["services"][0]))
    assert validate(settings, kind="Settings").names() == ["settings.service-repeated"]


# ----- a product with its tests ---------------------------------------------------

def _product(**changes: object) -> tuple[dict, dict[str, bytes]]:
    """A product's Result, with the files beside it: the tests' record and its one file."""
    test_file = b"import sys\nsys.exit(0)\n"
    tests = {"kind": "Tests", "contract_version": "0.1", "run_id": "r-0046-01",
             "brief": {"path": "brief/r-0046-01/brief.yaml", "sha256": "a" * 64},
             "tests": [{"id": "t1", "checks": "It counts.", "command": "python acceptance/t.py"},
                       {"id": "t2", "checks": "It ends well.", "command": "python count.py x"}],
             "files": [{"path": "runs/r-0046-01/tests/files/t.py", "sha256": hashlib.sha256(test_file).hexdigest()}]}
    raw = yaml.safe_dump(tests).encode()
    files = {"runs/r-0046-01/tests/tests.yaml": raw, "runs/r-0046-01/tests/files/t.py": test_file}
    result = {"kind": "Result", "contract_version": "0.1", "run_id": "r-0046-01",
              "brief": {"path": "brief/r-0046-01/brief.yaml", "sha256": "a" * 64},
              "runner_class": "Builder", "engine": "builder",
              "artifacts": [{"path": "runs/r-0046-01/product/count.py"}],
              "tests": {"path": "runs/r-0046-01/tests/tests.yaml", "sha256": hashlib.sha256(raw).hexdigest()},
              "tested": [{"id": "t1", "passed": True}, {"id": "t2", "passed": True}], **changes}
    return result, files


def test_a_product_is_held_to_the_tests_file_it_names() -> None:
    result, files = _product()
    assert validate(result, context=Context(read_file=files.get)).failed == []
    # The tests are not there; are not the file named; or one of their own files is not what the record names.
    assert "tests.missing" in validate(result, context=Context(read_file={}.get)).names()
    assert "tests.not-as-named" in validate(
        result, context=Context(read_file={**files, "runs/r-0046-01/tests/tests.yaml": b"kind: Tests\n"}.get)).names()
    assert "tests.file-differs" in validate(
        result, context=Context(read_file={**files, "runs/r-0046-01/tests/files/t.py": b"other"}.get)).names()
    del files["runs/r-0046-01/tests/files/t.py"]
    assert "tests.file-missing" in validate(result, context=Context(read_file=files.get)).names()


def test_a_product_says_how_each_of_its_tests_ended_and_of_no_other() -> None:
    result, files = _product(tested=[{"id": "t1", "passed": True}])
    assert validate(result, context=Context(read_file=files.get)).names() == ["result.test-not-run"]
    result, files = _product(tested=[{"id": "t1", "passed": True}, {"id": "t2", "passed": True}, {"id": "t9", "passed": True}])
    assert validate(result, context=Context(read_file=files.get)).names() == ["result.test-not-known"]
    # A report that the product does not pass need not have run every test, and names one that fails.
    result, files = _product(tested=[{"id": "t1", "passed": False}], failure={"cause": "tests-not-passed", "exit_code": 18})
    assert validate(result, context=Context(read_file=files.get)).failed == []


def test_a_class_that_builds_returns_its_tests_and_another_class_need_not() -> None:
    examples = Path(__file__).resolve().parent.parent / "examples"
    builder = parse((examples / "valid" / "runner-class-definition-builds.yaml").read_text(), "RunnerClassDefinition")
    result, files = _product()
    del result["tests"], result["tested"]
    assert validate(result, context=Context(classes={"Builder": builder}, read_file=files.get)).names() == ["result.tests-missing"]
    # A failure for a cause that is not of its tests names none: nothing was built to test.
    bare = {key: value for key, value in result.items() if key != "artifacts"} | {"failure": {"cause": "model-timeout"}}
    assert validate(bare, context=Context(classes={"Builder": builder})).failed == []
    other = builder.model_copy(update={"builds": None})
    assert validate(result, context=Context(classes={"Builder": other}, read_file=files.get)).failed == []
