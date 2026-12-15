"""One validator: a structure in, the failed checks out, each by name.

The blackboard runs it on every input and every Result. A runner runs the
same code on its draft before it pushes. cat runs it on what it is about to
ask for.

A failed check has a name and the place it failed at, and nothing else: the
value that failed is never returned, because it may be the thing a check
exists to keep out. The place is a field's name or an item's position, never
text taken from the structure.

Some checks need more than the structure itself (the class definitions, the
Brief a run was launched with, the files beside a manifest). They run when a
`Context` supplies it, and are listed as not run when it does not, so that a
pass never hides a check that was skipped.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError

from . import causes, identity
from .generated import model

#: The version of the contracts this package writes.
CONTRACT_VERSION = "0.1"

#: Versions this package can validate.
KNOWN_VERSIONS: frozenset[str] = frozenset({CONTRACT_VERSION})

#: The classes that stand alone, by the name their `kind` carries.
KINDS: dict[str, type[BaseModel]] = {
    cls.__name__: cls
    for cls in (
        model.Ask,
        model.Request,
        model.Brief,
        model.Result,
        model.Manifest,
        model.Tests,
        model.ReplayReport,
        model.Acceptance,
        model.Pin,
        model.Kept,
        model.Mode,
        model.Report,
        model.Task,
        model.Resources,
        model.Spending,
        model.Known,
        model.Stretch,
        model.Synthesis,
        model.Procedure,
        model.Running,
        model.Change,
        model.Decision,
        model.KitIndex,
        model.MachineReport,
        model.StatusRecord,
        model.Event,
        model.Reply,
        model.LaunchEnvelope,
        model.RunnerClassDefinition,
        model.Settings,
        model.LogEntry,
        model.Incident,
        model.Removal,
        model.Repair,
        model.Assessment,
        model.Correction,
        model.Answer,
        model.EarlierRuns,
        model.Interpretation,
        model.HazardDirective,
        model.CredentialInventory,
    )
}

#: The pairs of the results policy that are accepted. A Pages site is
#: readable by anyone with its address, and a run's repository is private.
RESULTS_POLICIES: frozenset[tuple[str, str]] = frozenset({("public", "pages"), ("org", "files")})

#: A structure nested deeper than this is refused.
MAX_DEPTH = 32


@dataclass(frozen=True, order=True)
class Failed:
    """One failed check: its name, and the field or item it failed at."""

    check: str
    where: str = ""


@dataclass
class Report:
    kind: str | None = None
    failed: list[Failed] = field(default_factory=list)
    not_run: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failed

    def names(self) -> list[str]:
        return sorted({f.check for f in self.failed})

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "ok": self.ok,
            "failed": [{"check": f.check, "where": f.where} for f in sorted(self.failed)],
            "not_run": sorted(self.not_run),
        }


@dataclass
class Context:
    """What a check may need beside the structure itself."""

    #: The runner classes that can be launched, by name.
    classes: Mapping[str, model.RunnerClassDefinition] | None = None
    #: The Brief a run was launched with, as pinned.
    brief: model.FileRef | None = None
    #: Reads a file beside the structure (a path in the run's repository),
    #: or returns None when it is not there.
    read_file: Callable[[str], bytes | None] | None = None


# ---------------------------------------------------------------------------
# Reading, and the place of a failure
# ---------------------------------------------------------------------------

_FORM_CHECKS = {
    "missing": "form.required",
    "extra_forbidden": "form.unknown-field",
    "value_error": "form.pattern",
    "enum": "form.value",
    "literal_error": "form.value",
    "greater_than_equal": "form.range",
    "less_than_equal": "form.range",
    "greater_than": "form.range",
    "less_than": "form.range",
}

_FIELD_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")


def _form_check(error_type: str) -> str:
    if error_type in _FORM_CHECKS:
        return _FORM_CHECKS[error_type]
    if error_type.endswith(("_type", "_parsing", "_from_date_parsing")):
        return "form.type"
    return "form.invalid"


def _step(where: str, part: Any) -> str:
    """One step further into a structure. A key that is not a plain field
    name is the writer's own text, and is not repeated."""
    if isinstance(part, int):
        return f"{where}[{part}]"
    name = part if isinstance(part, str) and _FIELD_NAME.fullmatch(part) else "?"
    return f"{where}.{name}" if where else name


def _where(loc: tuple[Any, ...], *, unknown_field: bool = False) -> str:
    # The last step of an unknown field is its name, which the writer chose.
    parts = loc[:-1] if unknown_field else loc
    out = ""
    for part in parts:
        out = _step(out, part)
    return out


class _Loader(yaml.SafeLoader):
    """YAML with no aliases. A few lines of aliases can stand for a structure
    of any size, and the text may be a runner's."""

    def compose_node(self, parent: Any, index: Any) -> Any:
        if self.check_event(yaml.events.AliasEvent):
            raise yaml.YAMLError("an alias")
        return super().compose_node(parent, index)


def _depth(value: Any, limit: int = MAX_DEPTH) -> bool:
    """True when `value` nests no deeper than `limit`."""
    if limit < 0:
        return False
    if isinstance(value, Mapping):
        return all(_depth(item, limit - 1) for item in value.values())
    if isinstance(value, (list, tuple)):
        return all(_depth(item, limit - 1) for item in value)
    return True


def _load(data: Any) -> Any:
    if isinstance(data, (bytes, bytearray)):
        data = data.decode("utf-8", errors="strict")
    if isinstance(data, str):
        return yaml.load(data, Loader=_Loader)
    return data


def _strings(value: Any, where: str = "") -> Iterator[tuple[str, str]]:
    if isinstance(value, str):
        yield where, value
    elif isinstance(value, Mapping):
        for key, item in value.items():
            yield from _strings(item, _step(where, key))
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            yield from _strings(item, _step(where, index))


def identity_failures(data: Any) -> list[Failed]:
    """The identity guard, on every string of a structure."""
    out: list[Failed] = []
    for where, text in _strings(data):
        out.extend(Failed(f"identity.{label}", where) for label in identity.find_identity_data(text))
    return out


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

#: The classes whose `path` names a file in a repository.
_WITH_A_PATH = (model.FileRef, model.ManifestEntry, model.SourceRead, model.Artifact, model.KitRef,
                model.GivenFile, model.KeptFile)


def unsafe_path(path: str) -> bool:
    """True for a path that is not plainly inside the repository it is
    relative to. A path must be relative and written in its plainest form:
    no `..`, no empty or `.` step, no backslash, no control character, and
    none of the characters an address gives a meaning to."""
    if not path or any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
        return True
    if any(ch in path for ch in "\\%?#") or path.startswith("~"):
        return True
    p = PurePosixPath(path)
    return p.is_absolute() or ".." in p.parts or str(p) != path


def _paths(value: Any, where: str = "") -> Iterator[tuple[str, str]]:
    """Every path a structure carries, with its place."""
    if isinstance(value, _WITH_A_PATH):
        if value.path is not None:
            yield _step(where, "path"), value.path
    elif isinstance(value, model.ReportPaths):
        for name in ("status", "result", "manifest", "verdict"):
            yield _step(where, name), getattr(value, name)
    if isinstance(value, BaseModel):
        for name in type(value).model_fields:
            yield from _paths(getattr(value, name), _step(where, name))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _paths(item, _step(where, index))


# ---------------------------------------------------------------------------
# Checks of one class
# ---------------------------------------------------------------------------

Check = Callable[[Any, Context, Report], None]
_CHECKS: dict[str, list[Check]] = {}


def _check(kind: str) -> Callable[[Check], Check]:
    def register(fn: Check) -> Check:
        _CHECKS.setdefault(kind, []).append(fn)
        return fn

    return register


def _repeats(values: list[str]) -> list[int]:
    """The positions of values that already appeared earlier in the list."""
    seen: set[str] = set()
    out = []
    for index, value in enumerate(values):
        if value in seen:
            out.append(index)
        seen.add(value)
    return out


def _utc(moment: datetime) -> datetime:
    """A time with no zone is read as UTC."""
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _policy(policy: model.ResultsPolicy, where: str, report: Report) -> None:
    if (policy.audience, policy.delivery) not in RESULTS_POLICIES:
        report.failed.append(Failed("results-policy.pair-not-accepted", where))


def _outcome_and_cause(obj: Any, name: str, report: Report) -> None:
    if obj.outcome == "failed" and obj.cause is None:
        report.failed.append(Failed(f"{name}.failed-without-cause", "cause"))
    if obj.cause is not None and obj.outcome != "failed":
        report.failed.append(Failed(f"{name}.cause-without-failed", "cause"))


#: Where the blackboard keeps what was given with a request, in its repository.
GIVEN_DIRECTORY = "request"


def _given(files: list[Any] | None, where: str, report: Report) -> None:
    """Files given, or kept: each under a name of its own, and a rendering
    named as the text of another file in the same list."""
    names = [one.name for one in files or []]
    for index in _repeats(names):
        report.failed.append(Failed("files.name-repeated", f"{where}[{index}].name"))
    for index, one in enumerate(files or []):
        if one.text_of is not None and (one.text_of == one.name or one.text_of not in names):
            report.failed.append(Failed("files.text-of-nothing", f"{where}[{index}].text_of"))


@_check("Request")
def _request(request: model.Request, ctx: Context, report: Report) -> None:
    _given(request.files, "files", report)
    if request.after and request.part_of is None:
        report.failed.append(Failed("request.after-without-a-whole", "after"))
    for index in _repeats([str(number) for number in request.after or []]):
        report.failed.append(Failed("request.after-repeated", f"after[{index}]"))
    for index, number in enumerate(request.after or []):
        if number < 1:
            report.failed.append(Failed("request.after-not-a-number-of-the-ledger", f"after[{index}]"))


@_check("Ask")
def _ask(ask: model.Ask, ctx: Context, report: Report) -> None:
    if ask.operation == "give_files" and not ask.files:
        report.failed.append(Failed("files.missing", "files"))
    if ask.files and ask.operation != "give_files":
        report.failed.append(Failed("files.not-asked-this-way", "files"))
    _given(ask.files, "files", report)
    if ask.request is not None:
        _given(ask.request.files, "request.files", report)
        if ask.request.after and ask.request.part_of is None:
            report.failed.append(Failed("request.after-without-a-whole", "request.after"))


def _kept_files(files: list[model.KeptFile] | None, where: str, report: Report) -> None:
    _given(files, where, report)
    for index, one in enumerate(files or []):
        if one.path != f"{GIVEN_DIRECTORY}/{one.name}":
            report.failed.append(Failed("kept.path-not-its-name", f"{where}[{index}].path"))


@_check("Kept")
def _kept(kept: model.Kept, ctx: Context, report: Report) -> None:
    _kept_files(kept.files, "files", report)


@_check("Brief")
def _brief(brief: model.Brief, ctx: Context, report: Report) -> None:
    for index in _repeats([kit.name for kit in brief.kits or []]):
        report.failed.append(Failed("brief.kit-repeated", f"kits[{index}]"))
    added = {kit.name for kit in brief.kits or []}
    for index, left in enumerate(brief.kits_left_off or []):
        if left.name in added:
            report.failed.append(Failed("brief.kit-added-and-left-off", f"kits_left_off[{index}]"))
    if ctx.classes is None:
        report.not_run += ["brief.class-not-known", "brief.latitude-not-allowed"]
        return
    definition = ctx.classes.get(brief.runner_class)
    if definition is None:
        report.failed.append(Failed("brief.class-not-known", "runner_class"))
    elif brief.latitude not in definition.latitudes:
        report.failed.append(Failed("brief.latitude-not-allowed", "latitude"))


@_check("Result")
def _result(result: model.Result, ctx: Context, report: Report) -> None:
    statements = result.statements or []
    if not statements and not result.artifacts and result.deliverable is None and result.failure is None:
        report.failed.append(Failed("result.empty"))
    _deliverable(result, ctx, report)
    for index in _repeats([s.id for s in statements]):
        report.failed.append(Failed("result.statement-id-repeated", f"statements[{index}]"))
    read = {entry.reference for entry in result.read or []}
    for i, statement in enumerate(statements):
        if statement.label == "finding" and not statement.receipts:
            report.failed.append(Failed("result.finding-without-receipt", f"statements[{i}]"))
        if (statement.verdict is None) != (statement.about is None):
            # A verdict names the claim it is on, and a claim is named only for a verdict.
            report.failed.append(Failed("result.verdict-and-its-claim-go-together", f"statements[{i}]"))
        for j, receipt in enumerate(statement.receipts or []):
            where = f"statements[{i}].receipts[{j}]"
            if receipt.reference not in read:
                report.failed.append(Failed("receipt.source-not-in-read-record", where))
            _quoted_in_its_source(receipt, where, ctx, report)
    failure = result.failure
    if failure is not None:
        if failure.cause not in causes.RUNNER_REPORTABLE:
            report.failed.append(Failed("failure.cause-not-a-runner's", "failure.cause"))
        elif failure.exit_code is not None and failure.exit_code != causes.EXIT_CODES[failure.cause]:
            report.failed.append(Failed("failure.exit-code-disagrees", "failure.exit_code"))
    if ctx.brief is None:
        report.not_run.append("result.answers-another-brief")
    elif (result.brief.path, result.brief.sha256) != (ctx.brief.path, ctx.brief.sha256):
        report.failed.append(Failed("result.answers-another-brief", "brief"))
    if ctx.classes is None:
        report.not_run.append("result.class-not-known")
    elif result.runner_class not in ctx.classes:
        report.failed.append(Failed("result.class-not-known", "runner_class"))
    _built(result, ctx, report)


#: Where a run that builds something keeps things, under its own directory
#: (`runs/<run id>/`): the product, the tests' record, and the tests' files.
PRODUCT_DIRECTORY = "product"
TESTS_FILE = "tests/tests.yaml"
TEST_FILES_DIRECTORY = "tests/files"
#: The directory of the product in which the tests' files are placed before the tests are run.
ACCEPTANCE_DIRECTORY = "acceptance"
#: Where a picture of a product's page is kept, under the run's directory; and the most one may hold.
LOOKS_DIRECTORY = "looks"
PICTURE_MAX_BYTES = 2_000_000


def run_directory(run_id: str) -> str:
    return f"runs/{run_id}"


def _built(result: model.Result, ctx: Context, report: Report) -> None:
    """A product with its tests, or a report that it does not pass them.
    The runner's own account of its tests is held to agree with itself and
    with the tests' file; whether the tests pass is found by running them
    again, which is not done here."""
    failure = result.failure
    not_passed = failure is not None and failure.cause in causes.OF_ITS_TESTS
    if ctx.classes is None:
        report.not_run.append("result.tests-missing")
    elif (getattr(ctx.classes.get(result.runner_class), "builds", None) and result.tests is None
          and (failure is None or not_passed)):
        report.failed.append(Failed("result.tests-missing", "tests"))
    tested = result.tested or []
    for index in _repeats([one.id for one in tested]):
        report.failed.append(Failed("result.test-repeated", f"tested[{index}]"))
    _picture(result, ctx, report)
    if result.tests is None:
        if not_passed:
            report.failed.append(Failed("failure.tests-not-passed-without-tests", "tests"))
        return
    home = run_directory(result.run_id)
    if result.tests.path != f"{home}/{TESTS_FILE}":
        report.failed.append(Failed("result.tests-out-of-place", "tests"))
    for index, one in enumerate(result.artifacts or []):
        if not one.path.startswith(f"{home}/{PRODUCT_DIRECTORY}/"):
            report.failed.append(Failed("result.product-out-of-place", f"artifacts[{index}]"))
    if not_passed and all(one.passed for one in tested):
        report.failed.append(Failed("failure.no-test-fails", "tested"))
    if failure is None:
        if not result.artifacts:
            report.failed.append(Failed("result.product-missing", "artifacts"))
        report.failed.extend(Failed("result.test-not-passed", f"tested[{index}]")
                             for index, one in enumerate(tested) if not one.passed)
    names = ("tests.missing", "tests.not-as-named", "tests.not-valid", "tests.for-another-run",
             "tests.file-missing", "tests.file-differs", "result.test-not-run", "result.test-not-known")
    if ctx.read_file is None:
        report.not_run += names
        return
    raw = ctx.read_file(result.tests.path) if not unsafe_path(result.tests.path) else None
    if raw is None:
        report.failed.append(Failed("tests.missing", "tests"))
        return
    if hashlib.sha256(raw).hexdigest() != result.tests.sha256:
        report.failed.append(Failed("tests.not-as-named", "tests"))
        return
    if not validate(raw, kind="Tests").ok:
        report.failed.append(Failed("tests.not-valid", "tests"))
        return
    tests = model.Tests.model_validate(_load(raw))
    if tests.run_id != result.run_id or (tests.brief.path, tests.brief.sha256) != (result.brief.path, result.brief.sha256):
        report.failed.append(Failed("tests.for-another-run", "tests"))
    for index, file in enumerate(tests.files or []):
        content = ctx.read_file(file.path)
        if content is None:
            report.failed.append(Failed("tests.file-missing", f"tests.files[{index}]"))
        elif hashlib.sha256(content).hexdigest() != file.sha256:
            report.failed.append(Failed("tests.file-differs", f"tests.files[{index}]"))
    known = {one.id for one in tests.tests}
    report.failed.extend(Failed("result.test-not-known", f"tested[{index}]")
                         for index, one in enumerate(tested) if one.id not in known)
    if failure is None and known - {one.id for one in tested}:
        report.failed.append(Failed("result.test-not-run", "tested"))


def _picture(result: model.Result, ctx: Context, report: Report) -> None:
    """A picture of a product's page is a PNG file in its place, the one
    the Result names, and no larger than a picture may be."""
    named = result.picture
    if named is None:
        return
    if not named.path.startswith(f"{run_directory(result.run_id)}/{LOOKS_DIRECTORY}/") or not named.path.endswith(".png"):
        report.failed.append(Failed("result.picture-out-of-place", "picture"))
    if ctx.read_file is None:
        report.not_run += ["result.picture-missing", "result.picture-not-as-named", "result.picture-not-a-picture"]
        return
    raw = ctx.read_file(named.path) if not unsafe_path(named.path) else None
    if raw is None:
        report.failed.append(Failed("result.picture-missing", "picture"))
    elif hashlib.sha256(raw).hexdigest() != named.sha256:
        report.failed.append(Failed("result.picture-not-as-named", "picture"))
    elif len(raw) > PICTURE_MAX_BYTES or not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        report.failed.append(Failed("result.picture-not-a-picture", "picture"))


@_check("Tests")
def _tests(tests: model.Tests, ctx: Context, report: Report) -> None:
    if not tests.tests:
        report.failed.append(Failed("tests.none", "tests"))
    for index in _repeats([one.id for one in tests.tests]):
        report.failed.append(Failed("tests.id-repeated", f"tests[{index}]"))
    for index in _repeats([one.path for one in tests.files or []]):
        report.failed.append(Failed("tests.file-repeated", f"files[{index}]"))
    # Each a plain name in the one directory: a file further down would take another's place by
    # its name where the tests are laid out.
    under = f"{run_directory(tests.run_id)}/{TEST_FILES_DIRECTORY}/"
    for index, one in enumerate(tests.files or []):
        if not one.path.startswith(under) or "/" in one.path[len(under):]:
            report.failed.append(Failed("tests.file-out-of-place", f"files[{index}]"))


@_check("ReplayReport")
def _replay_report(replay: model.ReplayReport, ctx: Context, report: Report) -> None:
    for index in _repeats([one.id for one in replay.ran or []]):
        report.failed.append(Failed("replay.test-repeated", f"ran[{index}]"))


#: The most a deliverable that is read as text may hold.
DELIVERABLE_MAX_BYTES = 2_000_000


def deliverable_text(raw: bytes) -> str | None:
    """A deliverable as text, or None when it is not text."""
    if b"\x00" in raw:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _deliverable(result: model.Result, ctx: Context, report: Report) -> None:
    """The document a run returns is the file its Result names, is text,
    and holds nothing the identity guard finds."""
    named = result.deliverable
    if named is None:
        return
    if ctx.read_file is None:
        report.not_run += ["result.deliverable-missing", "result.deliverable-not-as-named",
                           "result.deliverable-not-text"]
        return
    raw = ctx.read_file(named.path) if not unsafe_path(named.path) else None
    if raw is None:
        report.failed.append(Failed("result.deliverable-missing", "deliverable"))
    elif len(raw) > DELIVERABLE_MAX_BYTES:
        report.failed.append(Failed("result.deliverable-too-large", "deliverable"))
    elif hashlib.sha256(raw).hexdigest() != named.sha256:
        report.failed.append(Failed("result.deliverable-not-as-named", "deliverable"))
    else:
        text = deliverable_text(raw)
        if text is None:
            report.failed.append(Failed("result.deliverable-not-text", "deliverable"))
        else:
            report.failed.extend(Failed(f"identity.{label}", "deliverable")
                                 for label in sorted(set(identity.find_identity_data(text))))


def _quoted_in_its_source(receipt: model.Receipt, where: str, ctx: Context, report: Report) -> None:
    """The quotation is in the source as the run read it: the kept copy is
    the one the receipt names, by its checksum, and holds the quoted text
    exactly."""
    names = ("receipt.source-not-kept", "receipt.source-differs", "receipt.quote-not-in-source")
    if ctx.read_file is None:
        report.not_run += [name for name in names if name not in report.not_run]
        return
    if receipt.source is None or unsafe_path(receipt.source.path):
        report.failed.append(Failed(names[0], where))
        return
    kept = ctx.read_file(receipt.source.path)
    if kept is None:
        report.failed.append(Failed(names[0], where))
    elif hashlib.sha256(kept).hexdigest() != receipt.source.sha256:
        report.failed.append(Failed(names[1], where))
    elif receipt.quote not in kept.decode("utf-8", errors="replace"):
        report.failed.append(Failed(names[2], where))


@_check("Manifest")
def _manifest(manifest: model.Manifest, ctx: Context, report: Report) -> None:
    for index in _repeats([entry.path for entry in manifest.files]):
        report.failed.append(Failed("manifest.path-repeated", f"files[{index}]"))
    if ctx.read_file is None:
        report.not_run += ["manifest.file-missing", "manifest.checksum-differs"]
        return
    for index, entry in enumerate(manifest.files):
        if unsafe_path(entry.path):
            continue
        content = ctx.read_file(entry.path)
        if content is None:
            report.failed.append(Failed("manifest.file-missing", f"files[{index}]"))
        elif hashlib.sha256(content).hexdigest() != entry.sha256:
            report.failed.append(Failed("manifest.checksum-differs", f"files[{index}]"))


@_check("Ask")
def _ask_of_the_mode(ask: model.Ask, ctx: Context, report: Report) -> None:
    """What is asked of the mode carries what it needs, and nothing of another's."""
    if ask.operation == "set_mode" and ask.mode not in ("event-driven", "autonomous"):
        # A meeting and a clearance are reached by what happens, and are not set.
        report.failed.append(Failed("mode.not-one-a-person-sets", "mode"))
    if ask.operation != "set_mode" and ask.mode is not None:
        report.failed.append(Failed("mode.with-another-operation", "mode"))
    if ask.operation == "record_report" and ask.report_kind is None:
        report.failed.append(Failed("report.kind-missing", "report_kind"))
    if ask.operation != "record_report" and (ask.report_kind is not None or ask.meeting_reason is not None):
        report.failed.append(Failed("report.with-another-operation", "report_kind"))
    if ask.operation == "record_report" and (ask.report_kind == "meeting-call") != (ask.meeting_reason is not None):
        report.failed.append(Failed("report.call-and-reason-disagree", "meeting_reason"))


@_check("Ask")
def _ask_of_a_mark_or_a_state(ask: model.Ask, ctx: Context, report: Report) -> None:
    """A mark says what it is and why; a record of what is known not to be
    so is given whole, or is a person's word on one that exists."""
    marking = ask.operation == "set_mark"
    if marking and ask.mark is None:
        report.failed.append(Failed("mark.kind-missing", "mark"))
    if marking and ask.mark == "heat" and not ask.heat:
        report.failed.append(Failed("mark.heat-missing", "heat"))
    if marking and ask.mark != "heat" and ask.heat is not None:
        report.failed.append(Failed("mark.heat-with-another-mark", "heat"))
    if marking and ask.mark in ("heat", "avoid") and not (ask.rationale or "").strip():
        report.failed.append(Failed("mark.no-rationale", "rationale"))
    if not marking and any(one is not None for one in (ask.mark, ask.heat, ask.rationale, ask.whole_line)):
        report.failed.append(Failed("mark.with-another-operation", "mark"))
    if (ask.operation == "start_procedure") != (ask.running is not None):
        report.failed.append(Failed("procedure.record-with-its-operation-only", "running"))
    if (ask.operation == "update_procedure") != (ask.change is not None):
        report.failed.append(Failed("procedure.change-with-its-operation-only", "change"))
    if (ask.operation == "request_repository") != (ask.repository is not None):
        report.failed.append(Failed("repository.with-its-operation-only", "repository"))
    if (ask.operation == "record_synthesis") != (ask.synthesis is not None):
        report.failed.append(Failed("synthesis.with-its-operation-only", "synthesis"))
    if (ask.operation == "record_decision") != (ask.decision is not None):
        report.failed.append(Failed("decision.with-its-operation-only", "decision"))
    recording = ask.operation == "record_state"
    if recording and (ask.known is None) == (ask.standing is None):
        report.failed.append(Failed("state.one-of-record-or-standing", "known"))
    if not recording and (ask.known is not None or ask.standing is not None):
        report.failed.append(Failed("state.with-another-operation", "known"))


@_check("Known")
def _known(known: model.Known, ctx: Context, report: Report) -> None:
    if not known.evidence:
        report.failed.append(Failed("state.no-evidence", "evidence"))
    if known.known == "avoid" and not (known.condition or "").strip():
        # What is to be avoided is so only until something changes: the record says what.
        report.failed.append(Failed("state.avoid-without-condition", "condition"))
    for index in _repeats(list(known.about or [])):
        report.failed.append(Failed("state.about-repeated", f"about[{index}]"))


@_check("Synthesis")
def _synthesis(synthesis: model.Synthesis, ctx: Context, report: Report) -> None:
    if len(set(synthesis.joins or [])) < 2:
        report.failed.append(Failed("synthesis.joins-fewer-than-two", "joins"))
    for index in _repeats(list(synthesis.joins or [])):
        report.failed.append(Failed("synthesis.part-repeated", f"joins[{index}]"))


@_check("Procedure")
def _procedure(procedure: model.Procedure, ctx: Context, report: Report) -> None:
    if not procedure.steps:
        report.failed.append(Failed("procedure.no-steps", "steps"))
    for index in _repeats([step.key for step in procedure.steps or []]):
        report.failed.append(Failed("procedure.step-repeated", f"steps[{index}]"))


@_check("Running")
def _running(running: model.Running, ctx: Context, report: Report) -> None:
    for index in _repeats([step.key for step in running.steps or []]):
        report.failed.append(Failed("procedure.step-repeated", f"steps[{index}]"))


@_check("Change")
def _change(change: model.Change, ctx: Context, report: Report) -> None:
    both = sorted(set(change.done or []) & set(change.undone or []))
    if both:
        report.failed.append(Failed("procedure.step-done-and-undone", "done"))
    if not any([change.done, change.undone, change.added, (change.note or "").strip(), change.close]):
        report.failed.append(Failed("procedure.change-is-empty"))


@_check("Decision")
def _decision(decision: model.Decision, ctx: Context, report: Report) -> None:
    for index in _repeats([lead.line for lead in decision.leads or []]):
        report.failed.append(Failed("decision.line-repeated", f"leads[{index}]"))


@_check("Pin")
def _pin(pin: model.Pin, ctx: Context, report: Report) -> None:
    for index in _repeats([f.path for f in pin.files]):
        report.failed.append(Failed("pin.path-repeated", f"files[{index}]"))


@_check("Acceptance")
def _acceptance(acc: model.Acceptance, ctx: Context, report: Report) -> None:
    _outcome_and_cause(acc, "acceptance", report)
    expected = {"accepted": "done", "rejected": "failed", "sent-back": None}[acc.verdict]
    if acc.outcome != expected:
        report.failed.append(Failed("acceptance.verdict-and-outcome-disagree", "outcome"))
    any_failed = any(not c.passed for c in acc.checks)
    if acc.verdict == "accepted" and any_failed:
        report.failed.append(Failed("acceptance.accepted-with-a-failed-check", "checks"))
    if acc.verdict != "accepted" and not any_failed:
        report.failed.append(Failed("acceptance.refused-without-a-failed-check", "checks"))


@_check("Reply")
def _reply(reply: model.Reply, ctx: Context, report: Report) -> None:
    _outcome_and_cause(reply, "reply", report)
    if not reply.enacted and not reply.failed_checks:
        report.failed.append(Failed("reply.refused-without-a-failed-check", "failed_checks"))
    if reply.kept is not None:
        _kept_files(reply.kept.files, "kept.files", report)


#: The event kinds whose reply carries the note of an incident.
_ABOUT_AN_INCIDENT = frozenset({"incident-opened", "incident-dismissed", "content-removed", "incident-closed"})


@_check("CredentialInventory")
def _inventory(inventory: model.CredentialInventory, ctx: Context, report: Report) -> None:
    # Two services may each hold a file of one name, each in its own directory.
    for index in _repeats([f"{c.kind}:{c.used_by}:{c.name}" for c in inventory.credentials]):
        report.failed.append(Failed("inventory.credential-repeated", f"credentials[{index}]"))


@_check("Interpretation")
def _interpretation(reading: model.Interpretation, ctx: Context, report: Report) -> None:
    if reading.sure and reading.missing:
        report.failed.append(Failed("reading.sure-and-missing", "missing"))
    if any(read.operation == "remove_content" for read in reading.read_as or []):
        # A removal is confirmed with the command, never read from plain words.
        report.failed.append(Failed("reading.removal-from-plain-words", "read_as"))


@_check("Assessment")
def _assessment(assessment: model.Assessment, ctx: Context, report: Report) -> None:
    if assessment.withdrawn:
        return
    if assessment.value is None:
        report.failed.append(Failed("assessment.no-value", "value"))
    if not (assessment.reason or "").strip():
        report.failed.append(Failed("assessment.no-reason", "reason"))


@_check("Correction")
def _correction(correction: model.Correction, ctx: Context, report: Report) -> None:
    if correction.was == correction.outcome:
        report.failed.append(Failed("correction.changes-nothing", "outcome"))
    if not (correction.reason or "").strip():
        report.failed.append(Failed("correction.no-reason", "reason"))


@_check("Answer")
def _answer(answer: model.Answer, ctx: Context, report: Report) -> None:
    if not answer.gap and not answer.sources:
        # An answer with no source is a gap, and says so.
        report.failed.append(Failed("answer.no-source-and-no-gap", "sources"))


@_check("Reply")
def _reply_carries_its_record(reply: model.Reply, ctx: Context, report: Report) -> None:
    kind = reply.event.event_kind
    if kind == "assessment-recorded" and reply.assessment is None:
        report.failed.append(Failed("reply.assessment-without-its-record", "assessment"))
    if kind == "outcome-corrected" and reply.correction is None:
        report.failed.append(Failed("reply.correction-without-its-record", "correction"))
    if kind == "repair-made" and reply.repair is None:
        report.failed.append(Failed("reply.repair-without-its-record", "repair"))
    if kind in _ABOUT_AN_INCIDENT and reply.incident is None:
        report.failed.append(Failed("reply.incident-without-its-note", "incident"))
    if kind in ("part-filed", "part-ended") and (
            reply.part is None or reply.part not in [one.number for one in reply.parts or []]):
        report.failed.append(Failed("reply.part-without-its-record", "part"))
    for index in _repeats([str(one.number) for one in reply.parts or []]):
        report.failed.append(Failed("reply.part-repeated", f"parts[{index}]"))
    if kind == "launch-held" and reply.enacted and not reply.waits_for and not reply.waits_for_room:
        report.failed.append(Failed("reply.held-for-nothing", "waits_for"))


def item_key(item: model.ItemRef) -> str | None:
    """The one name an item goes by on its issue, or None when the item
    does not say enough to have one."""
    kind = item.item_kind
    if kind in ("issue", "comment"):
        return item.node_id or None
    if kind == "result":
        return f"result:{item.run_id}" if item.run_id else None
    if kind == "output" and item.output:
        return f"output:{item.output}" + (f":{item.node_id}" if item.node_id else "")
    return None


def _item(item: model.ItemRef, name: str, report: Report) -> None:
    if item_key(item) is None:
        report.failed.append(Failed(f"{name}.item-incomplete", "item"))


@_check("Incident")
def _incident(incident: model.Incident, ctx: Context, report: Report) -> None:
    _item(incident.item, "incident", report)
    if incident.reason == "hazard-check" and not incident.checks:
        report.failed.append(Failed("incident.hazard-check-without-a-check", "checks"))
    if (incident.reason == "repeated-change") != (incident.item.item_kind == "output"):
        report.failed.append(Failed("incident.reason-and-item-disagree", "reason"))


@_check("Removal")
def _removal(removal: model.Removal, ctx: Context, report: Report) -> None:
    _item(removal.item, "removal", report)
    if removal.item.item_kind == "output":
        report.failed.append(Failed("removal.nothing-to-remove", "item"))
    for index, path in enumerate(removal.paths or []):
        if unsafe_path(path) or not path.startswith(f"{GIVEN_DIRECTORY}/"):
            report.failed.append(Failed("removal.path-not-a-kept-file", f"paths[{index}]"))


@_check("StatusRecord")
def _status(status: model.StatusRecord, ctx: Context, report: Report) -> None:
    if status.error is not None and not causes.is_known_error(status.error):
        report.failed.append(Failed("status.error-not-a-known-sentence", "error"))
    if _utc(status.updated_at) < _utc(status.started_at):
        report.failed.append(Failed("status.updated-before-started", "updated_at"))


@_check("LaunchEnvelope")
def _envelope(envelope: model.LaunchEnvelope, ctx: Context, report: Report) -> None:
    _policy(envelope.results_policy, "results_policy", report)
    _kept_files(envelope.given, "given", report)
    for index in _repeats([kit.name for kit in envelope.kits or []]):
        report.failed.append(Failed("envelope.kit-repeated", f"kits[{index}]"))
    if envelope.runtime == "external-service" and envelope.service is None:
        report.failed.append(Failed("envelope.service-missing", "service"))
    if envelope.runtime != "external-service" and envelope.service is not None:
        report.failed.append(Failed("envelope.service-without-its-runtime", "service"))


@_check("RunnerClassDefinition")
def _class_definition(definition: model.RunnerClassDefinition, ctx: Context, report: Report) -> None:
    if _repeats(list(definition.runtimes)):
        report.failed.append(Failed("class.runtime-repeated", "runtimes"))
    # A class that wraps an outside service runs there and nowhere else, and
    # the service takes no second instruction.
    outside = "external-service" in definition.runtimes
    if outside and definition.service is None:
        report.failed.append(Failed("class.service-missing", "service"))
    if definition.service is not None and list(definition.runtimes) != ["external-service"]:
        report.failed.append(Failed("class.service-with-another-runtime", "runtimes"))
    if (outside or definition.service is not None) and definition.can_answer_sent_back:
        report.failed.append(Failed("class.outside-service-cannot-answer", "can_answer_sent_back"))
    # What an outside service returns is its own: nothing is built here that tests could be run on again.
    if (outside or definition.service is not None) and definition.builds:
        report.failed.append(Failed("class.builds-at-an-outside-service", "builds"))


@_check("Settings")
def _settings(settings: model.Settings, ctx: Context, report: Report) -> None:
    _policy(settings.results_policy, "results_policy", report)
    for index in _repeats([service.name for service in settings.services or []]):
        report.failed.append(Failed("settings.service-repeated", f"services[{index}]"))


# ---------------------------------------------------------------------------
# The validator
# ---------------------------------------------------------------------------


def validate(data: Any, *, kind: str | None = None, context: Context | None = None) -> Report:
    """Check one structure. `data` is a mapping, or YAML or JSON text.

    `kind` is the class the caller expects; a structure of another class
    fails `form.kind`. It never raises for anything in `data`.
    """
    report = Report()
    try:
        data = _load(data)
    except (yaml.YAMLError, UnicodeDecodeError, RecursionError):
        report.failed.append(Failed("form.not-readable"))
        return report
    if not isinstance(data, Mapping):
        report.failed.append(Failed("form.not-a-structure"))
        return report
    if not _depth(data):
        report.failed.append(Failed("form.nested-too-deeply"))
        return report

    report.failed.extend(identity_failures(data))

    stated = data.get("kind")
    report.kind = stated if isinstance(stated, str) and stated in KINDS else None
    if report.kind is None or (kind is not None and stated != kind):
        report.failed.append(Failed("form.kind", "kind"))
        return report
    if data.get("contract_version") not in KNOWN_VERSIONS:
        report.failed.append(Failed("form.version", "contract_version"))
        return report

    try:
        obj = KINDS[report.kind].model_validate(data)
    except ValidationError as err:
        report.failed.extend(
            Failed(
                _form_check(e["type"]),
                _where(e["loc"], unknown_field=e["type"] == "extra_forbidden"),
            )
            for e in err.errors(include_input=False)
        )
        report.failed = sorted(set(report.failed))
        return report

    report.failed.extend(
        Failed("path.not-inside-repository", where) for where, path in _paths(obj) if unsafe_path(path)
    )
    for fn in _CHECKS.get(report.kind, []):
        try:
            fn(obj, context or Context(), report)
        except Exception:  # noqa: BLE001 -- a check that cannot run is a failed check
            report.failed.append(Failed("check.could-not-run", fn.__name__.lstrip("_")))
    report.failed = sorted(set(report.failed))
    return report


def parse(data: Any, kind: str) -> BaseModel:
    """The structure as its class, when it passes every check that could be
    run. Raises ValueError naming the failed checks, and never a value."""
    report = validate(data, kind=kind)
    if not report.ok:
        failed = ", ".join(f"{f.check} at {f.where}" if f.where else f.check for f in report.failed)
        raise ValueError(f"not a valid {kind}: {failed}")
    return KINDS[kind].model_validate(_load(data))


def runner_text_fields(cls: type[BaseModel]) -> list[str]:
    """The fields of a class that hold text a runner wrote."""
    out = []
    for name, info in cls.model_fields.items():
        meta = (info.json_schema_extra or {}).get("linkml_meta", {})  # type: ignore[union-attr]
        if meta.get("annotations", {}).get("written_by", {}).get("value") == "runner":
            out.append(name)
    return out


def dump(obj: BaseModel) -> str:
    """A structure as YAML, in the form the validator reads."""
    return yaml.safe_dump(json.loads(obj.model_dump_json(exclude_none=True)), sort_keys=False)
