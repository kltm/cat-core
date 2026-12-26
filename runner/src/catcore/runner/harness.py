"""The harness: one run of work, from its envelope to the blackboard's verdict.

The same steps on every runtime. Read the envelope and the Brief the
blackboard placed in this repository; report status; let the engine work;
write the Result, the pages as read, a log, and a manifest of every file;
check the Result with the validator the blackboard will use; push them as one
commit; then wait for the verdict to appear in this repository, and answer
once if the Result was sent back.

The harness writes to its own repository and nowhere else.
"""
from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import yaml
from catcore.contracts import CONTRACT_VERSION, Context, causes, kits, log, model, validate

from . import engines, finders, service, status
from .github import Repository

#: The process's exit when the blackboard rejected the Result, and when no
#: verdict came within the run's time.
EXIT_REJECTED = 3
EXIT_NO_VERDICT = 4


def _sha(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _stamp() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Run:
    run_id: str
    repository: Repository
    publish: Callable[[dict[str, Any]], bool]
    read_page: engines.Fetch = engines.fetch
    #: The model an engine may ask, when the run was given one.
    asked: Any = None
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    poll_s: float = 10.0
    #: The outside service, for a run whose work is done there: given where
    #: the envelope says it is, a way to call it with the job's key. None
    #: when the job was given no key.
    reach: Callable[[model.ServiceAt], service.Call | None] | None = None
    #: Told the outside job's id when it is known, so that a person's stop
    #: can reach the job after this process is ended; and told "" when the
    #: job has ended at the service.
    job_noted: Callable[[str], None] | None = None
    #: How long before the run's time is used up the outside job is given up.
    margin_s: float = 300.0
    #: How an engine that finds its own sources finds them, and whether
    #: that includes a search of the web (the job was given a key for one).
    find: engines.Find = finders.find
    searches_the_web: bool = False
    #: For a run that builds something: makes the workshop its commands are run in and the model
    #: its agent asks, when the envelope names the engine that builds. Raises EngineFailure when
    #: either cannot be had. None where the run was given no way to build.
    builds: Callable[[], tuple[Any, Any]] | None = None
    #: Stands in for the builder's agent, for a test of everything around it.
    agent: Any = None

    def __post_init__(self) -> None:
        self.record = status.started(self.run_id, "actions-job")
        self.log: list[dict[str, Any]] = []
        self.began = self.clock()

    # ----- status and log ----------------------------------------------------

    def _status(self, *, phase: str | None = None, state: str | None = None) -> None:
        at = _stamp()
        self.record["seq"] += 1
        self.record["updated_at"] = at
        if phase:
            self.record["phase"], self.record["phase_started_at"] = phase, at
        if state:
            self.record["state"] = state
        self.publish(self.record)

    def _note(self, step: str, **fields: Any) -> None:
        # The run's id ties its lines together, and to the blackboard's.
        self.log.append(log.entry("runner", step, trace=self.run_id, run_id=self.run_id, **fields))

    # ----- the run -----------------------------------------------------------

    def go(self) -> int:
        self.publish(self.record)
        loaded = self._load()
        if loaded is None:
            self._status(state="failed")
            return causes.EXIT_CODES["setup"]
        envelope, brief = loaded
        run_dir = envelope.paths.result.rsplit("/", 1)[0]
        self.record["runtime"] = envelope.runtime
        self._status(phase="working")
        self._note("started", engine=envelope.engine, runner_class=envelope.runner_class)

        given, guides = self._given(envelope), self._kits(envelope)
        if given is None or guides is None:
            return self._failed(envelope, run_dir, "setup")
        if envelope.engine == "builder":
            return self._build(envelope, brief, run_dir, given, guides)
        try:
            engine = engines.Engine(envelope.engine, sleep=self.sleep, asked=self.asked,
                                    earlier=self._earlier(envelope), given=given, kits=guides)
            engine.at_service = self._at_service(envelope)
            engine.find, engine.searches_the_web = self.find, self.searches_the_web
            engine.working = self._working(envelope, given, guides)
            work = engine.work(brief, self.read_page, run_dir)
        except engines.EngineFailure as failure:
            return self._failed(envelope, run_dir, failure.cause, failure.detail)

        commit = self._push(envelope, run_dir, work, attempts=1)
        if commit is None:
            self._status(state="failed")
            return causes.EXIT_CODES["unknown"]
        verdict = self._wait(envelope, commit)
        if verdict is not None and verdict.verdict == "sent-back":
            failed = [check.name for check in verdict.checks if not check.passed]
            self._note("sent-back", failed=failed)
            self._status(phase="answering")
            try:
                work = engine.answer(brief, self.read_page, run_dir, failed)
            except engines.EngineFailure as failure:
                return self._failed(envelope, run_dir, failure.cause, failure.detail)
            commit = self._push(envelope, run_dir, work, attempts=2)
            verdict = self._wait(envelope, commit) if commit else None

        if verdict is None:
            self._status(state="failed")
            return EXIT_NO_VERDICT
        accepted = verdict.verdict == "accepted"
        self._status(phase="done", state="finished" if accepted else "failed")
        return 0 if accepted else EXIT_REJECTED

    # ----- a run that builds something ---------------------------------------

    def _build(self, envelope: model.LaunchEnvelope, brief: model.Brief, run_dir: str,
               given: list[engines.Page], guides: list[engines.Guide]) -> int:
        """Tests first, written from the Brief and pushed before anything is
        built; then the building, to those tests; then the product with its
        tests, or the report that it does not pass them. The blackboard has
        the tests run again, and may send the work back once."""
        from . import acceptance, builder

        if self.builds is None or self.asked is None:
            return self._failed(envelope, run_dir, "setup")
        limit = envelope.limits.time_s or 3000
        # The shares of the run's time. The first building has half; one run of the tests, which is
        # what decides and is counted apart, a tenth; an answer to work that was sent back may build
        # until three quarters are used. The rest is for the pushes and for the tests to be run
        # again by the blackboard, twice over.
        tests_s = max(60.0, 0.1 * limit)

        def used() -> float:
            return self.clock() - self.began

        earlier = self._earlier(envelope)
        try:
            workshop, chat = self.builds()
            if not workshop.open():
                raise engines.EngineFailure("setup")
            self._status(phase="writing-tests")
            written = acceptance.write(brief, self.asked, run_id=self.run_id, given=given, kits=guides,
                                       brief_ref={"path": envelope.brief.path, "sha256": envelope.brief.sha256},
                                       earlier=earlier)
            # A test that passes with nothing built checks nothing. Such tests are written again,
            # once, and any that still pass with nothing built are left out.
            written, hollow = acceptance.sound(workshop, written, budget_s=min(120.0, tests_s))
            if hollow:
                self._note("tests-hollow", passing_with_no_product=[one["id"] for one in hollow])
                try:
                    again = acceptance.write(brief, self.asked, run_id=self.run_id, given=given, kits=guides,
                                             brief_ref={"path": envelope.brief.path, "sha256": envelope.brief.sha256},
                                             so_far=written, hollow=hollow)
                    written, hollow = acceptance.sound(workshop, again, budget_s=min(120.0, tests_s))
                except acceptance.NoTests:
                    pass
                if hollow:
                    self._note("tests-left-out", passing_with_no_product=[one["id"] for one in hollow])
            if not written.tests:
                raise acceptance.NoTests("no-output")
        except engines.EngineFailure as failure:
            return self._failed(envelope, run_dir, failure.cause, failure.detail)
        except acceptance.NoTests as failure:
            return self._failed(envelope, run_dir, failure.cause, failure.detail)

        def push_tests() -> str | None:
            # Before the building: what is built is checked against this copy and no other.
            commit = self.repository.commit({f"{run_dir}/{name}": content for name, content in written.to_push().items()},
                                            f"Tests of {self.run_id}")
            self._note("tests-pushed", commit=commit, tests=len(written.tests), files=len(written.files))
            return commit

        pushed = push_tests()
        if pushed is None:
            self._status(state="failed")
            return causes.EXIT_CODES["unknown"]
        # The commit is said in the status before anything is built, which is
        # before the agent's first command runs. The blackboard keeps what it
        # is told here and holds the Result's tests to this commit, so an
        # agent that reaches the run's token and rewrites the repository's
        # history cannot make some later push look like the first one. The
        # order is what closes it: the report goes out before the agent exists.
        self.record["tests_commit"] = pushed
        self._status(phase="building")
        try:
            built = builder.build(brief, chat=chat, workshop=workshop, written=written, beat=self._status,
                                  over=lambda: used() > 0.5 * limit, given=given, kits=guides, earlier=earlier,
                                  agent=self.agent, tests_s=tests_s, asked=self.asked)
        except engines.EngineFailure as failure:
            return self._failed(envelope, run_dir, failure.cause, failure.detail)
        work = builder.as_work(built, written, brief, self.asked, run_dir)
        commit = self._push(envelope, run_dir, work, attempts=1)
        if commit is None:
            self._status(state="failed")
            return causes.EXIT_CODES["unknown"]
        verdict = self._wait(envelope, commit, at_least_s=240)
        if verdict is not None and verdict.verdict == "sent-back":
            failed = sorted({f"{check.name} at {check.where}" if check.where else check.name
                             for check in verdict.checks if not check.passed})
            reasons = [str(reason) for reason in (verdict.conformance.reasons if verdict.conformance else [])
                       if str(reason) != "addresses-the-brief"]
            self._note("sent-back", failed=failed, reasons=reasons or None)
            added = False
            try:
                if "tests-miss-what-was-asked" in reasons:
                    # Something the Brief asks for had no test. Tests are added; none is changed.
                    self._status(phase="writing-tests")
                    try:
                        more = acceptance.write(brief, self.asked, run_id=self.run_id, given=given, kits=guides,
                                                brief_ref={"path": envelope.brief.path, "sha256": envelope.brief.sha256},
                                                so_far=written)
                    except acceptance.NoTests:
                        more = written
                    if len(more.tests) > len(written.tests):
                        # They go with the answer, in its one push: a push of their own would be
                        # taken for the answer itself.
                        written, added = more, True
                        self._note("tests-added", tests=len(written.tests))
                self._status(phase="answering")
                built = builder.build(brief, chat=chat, workshop=workshop, written=written, beat=self._status,
                                      over=lambda: used() > 0.75 * limit, given=given, kits=guides, earlier=earlier,
                                      sent_back=[*failed, *reasons], fresh=False, agent=self.agent, tests_s=tests_s,
                                      asked=self.asked)
            except engines.EngineFailure as failure:
                return self._failed(envelope, run_dir, failure.cause, failure.detail)
            work = builder.as_work(built, written, brief, self.asked, run_dir)
            if added:
                work.files.update({path.removeprefix(f"{run_dir}/"): content for path, content in work.listed.items()})
                work.listed = {}
            commit = self._push(envelope, run_dir, work, attempts=2)
            # The tests are run again before there is a verdict: that is waited for a few minutes
            # at least, however much of the run's time the answer used.
            verdict = self._wait(envelope, commit, at_least_s=240) if commit else None

        if verdict is None:
            self._status(state="failed")
            return EXIT_NO_VERDICT
        accepted = verdict.verdict == "accepted"
        self._status(phase="done", state="finished" if accepted else "failed")
        if accepted:
            return 0
        # A failure report that the blackboard found to be right ends the run with its cause's code.
        return causes.EXIT_CODES[str(verdict.cause)] if str(verdict.cause) in causes.OF_ITS_TESTS else EXIT_REJECTED

    def _working(self, envelope: model.LaunchEnvelope, given: list[engines.Page],
                 guides: list[engines.Guide]) -> Callable[[model.Brief, str], Any] | None:
        """The run's own work before it answers: an agent with a shell, the
        file tools, and the run's own way of reading a page. None where this
        run has no machine to do it on, and the run then answers from the
        pages its Brief names, as every run did before this.

        Half the run's time, as a build's first round has. A workshop that
        cannot be opened on a machine leaves the run answering from pages
        rather than failing: it can still do that, and its result says what
        it could not do."""
        if self.builds is None or self.asked is None or envelope.runtime != "cloud-vm":
            return None

        def working(brief: model.Brief, run_dir: str) -> Any:
            from . import investigate

            limit = envelope.limits.time_s or 3000
            try:
                workshop, chat = self.builds()  # type: ignore[misc]
                self._status(phase="investigating")
                return investigate.investigate(
                    brief, chat=chat, workshop=workshop, read_page=self.read_page, find=self.find,
                    over=lambda: self.clock() - self.began > 0.5 * limit, beat=self._status,
                    given=given, kits=guides, earlier=self._earlier(envelope), web=self.searches_the_web,
                    agent=self.agent, asked=self.asked, noted=self._note)
            except engines.EngineFailure as failure:
                self._note("worked-not", **{**failure.detail, "cause": failure.cause})
                return None

        return working

    def _at_service(self, envelope: model.LaunchEnvelope):
        """The work of a run that is done at an outside service, or None
        when this run is not one or was given no way to reach it."""
        at = envelope.service
        call = self.reach(at) if at is not None and self.reach is not None else None
        if at is None or call is None:
            return None
        limit = envelope.limits.time_s or 3600

        def noted(step: str, **fields: Any) -> None:
            job = fields.get("job")
            if step in ("outside-job-taken", "outside-job-picked-up") and job:
                # Said in the run's status at once: a run that follows this one asks after the job.
                self.record["outside_job"] = {"service": at.name, "id": str(job)}
                if self.job_noted is not None:
                    self.job_noted(str(job))
            elif step == "outside-job-ended" and self.job_noted is not None:
                self.job_noted("")
            self._note(step, outside_service=at.name, **{k: v for k, v in fields.items() if v is not None})

        def at_service(brief: model.Brief, given: list[engines.Page] | None,
                       kits: list[engines.Guide] | None) -> engines.Work:
            self._status(phase="at-the-service")
            return service.work(brief, name=at.name, call=call, sleep=self.sleep,
                                over=lambda: self.clock() - self.began > limit - self.margin_s,
                                beat=self._status, noted=noted, given=given, kits=kits,
                                earlier_job=self._earlier_job(envelope, at.name))

        return at_service

    def _earlier_job(self, envelope: model.LaunchEnvelope, name: str) -> str | None:
        """The job the latest earlier run of this Brief left at this
        service, as the blackboard placed it beside the Brief."""
        if envelope.earlier is None:
            return None
        raw = self.repository.read(envelope.earlier.path)
        if raw is None or _sha(raw) != envelope.earlier.sha256 or not validate(raw, kind="EarlierRuns").ok:
            return None
        left = [run.outside_job for run in model.EarlierRuns.model_validate(yaml.safe_load(raw)).runs
                if run.outside_job is not None and run.outside_job.service == name]
        return left[-1].id if left else None

    def _given(self, envelope: model.LaunchEnvelope) -> list[engines.Page] | None:
        """What was given with the request, as the blackboard kept it in this
        repository: the text of each file that is text, as a page. None
        when a file is not the one the envelope names: the run then ends,
        and nothing is read in its place."""
        pages: list[engines.Page] = []
        for one in envelope.given or []:
            raw = self.repository.read(one.path)
            if raw is None or _sha(raw) != one.sha256:
                self._note("given-file-not-as-named", path=one.path)
                return None
            if b"\x00" in raw:
                continue
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            pages.append(engines.Page(reference=f"{engines.GIVEN}{one.name}", text=text, read_at=_stamp(),
                                      standing="given"))
        return pages

    def _kits(self, envelope: model.LaunchEnvelope) -> list[engines.Guide] | None:
        """The kits of this run, as the blackboard placed them in this
        repository: each one's name and its expertise. None when a file of
        one is not the file the envelope names, or a kit cannot be read as
        one: the run then ends, since a kit may be the group's rule for
        what a result must not hold."""
        guides: list[engines.Guide] = []
        for one in envelope.kits or []:
            main = None
            for file in one.files:
                raw = self.repository.read(file.path)
                if raw is None or _sha(raw) != file.sha256:
                    self._note("kit-file-not-as-named", path=file.path)
                    return None
                if file.path.endswith(f"/kits/{one.name}/{kits.MAIN}"):
                    main = raw
            made, _ = kits.parse(main.decode("utf-8", errors="replace"), one.name) if main is not None else (None, [])
            if made is None:
                self._note("kit-not-readable", kit=one.name)
                return None
            guides.append(engines.Guide(name=made.name, description=made.description, body=made.body,
                                        files=[file.path for file in one.files]))
        return guides

    def _earlier(self, envelope: model.LaunchEnvelope) -> list[dict[str, Any]] | None:
        """How earlier runs of this request ended and what was said of
        their results, as the blackboard placed it beside the Brief. A file
        that is not the one the envelope names is left unread."""
        if envelope.earlier is None:
            return None
        raw = self.repository.read(envelope.earlier.path)
        if raw is None or _sha(raw) != envelope.earlier.sha256 or not validate(raw, kind="EarlierRuns").ok:
            return None
        earlier = model.EarlierRuns.model_validate(yaml.safe_load(raw))
        return [
            {
                "run": run.run_id,
                "ended": run.outcome,
                **({"cause": run.cause} if run.cause else {}),
                "said_of_its_result": [
                    {"by": a.assessed_by.person or a.assessed_by.account or a.assessed_by.actor_class,
                     "assessment": a.value, "reason": a.reason}
                    for a in run.assessments or []
                    if not a.withdrawn
                ],
            }
            for run in earlier.runs
        ]

    def _load(self) -> tuple[model.LaunchEnvelope, model.Brief] | None:
        raw = self.repository.read(f"brief/{self.run_id}/envelope.yaml")
        if raw is None or not validate(raw, kind="LaunchEnvelope").ok:
            return None
        envelope = model.LaunchEnvelope.model_validate(yaml.safe_load(raw))
        raw_brief = self.repository.read(envelope.brief.path)
        if raw_brief is None or _sha(raw_brief) != envelope.brief.sha256 or envelope.run_id != self.run_id:
            return None
        if not validate(raw_brief, kind="Brief").ok:
            return None
        return envelope, model.Brief.model_validate(yaml.safe_load(raw_brief))

    def _result(self, envelope: model.LaunchEnvelope, **parts: Any) -> dict[str, Any]:
        return {
            "kind": "Result",
            "contract_version": CONTRACT_VERSION,
            "run_id": self.run_id,
            "brief": {"path": envelope.brief.path, "sha256": envelope.brief.sha256},
            "runner_class": envelope.runner_class,
            "engine": envelope.engine,
            "image_digest": envelope.image_digest,
            # The job at an outside service the work was done as, so that it can be asked after there.
            **({"outside_job": dict(self.record["outside_job"])} if self.record.get("outside_job") else {}),
            # The kits the run was launched with, so that a result can be told from a kit's part in it.
            **({"kits": [{key: value for key, value in (("name", one.name), ("repository", one.repository),
                                                         ("path", one.path), ("commit", one.commit))
                          if value is not None} for one in envelope.kits]} if envelope.kits else {}),
            **parts,
            "spent": {"seconds": int(self.clock() - self.began)},
        }

    def _files(self, envelope: model.LaunchEnvelope, run_dir: str, result: dict[str, Any],
               extra: dict[str, bytes], listed: dict[str, bytes] | None = None) -> dict[str, bytes]:
        """Everything the run leaves, with the manifest that lists it.
        `listed` are files the run pushed before, by their whole paths: the
        manifest names them, and this push does not hold them again."""
        files = {f"{run_dir}/{name}": content for name, content in extra.items()}
        files[envelope.paths.result] = yaml.safe_dump(result, sort_keys=False).encode()
        files[f"{run_dir}/logs/run.jsonl"] = "".join(json.dumps(e, sort_keys=True) + "\n" for e in self.log).encode()
        roles = {envelope.paths.result: "result", f"{run_dir}/logs/run.jsonl": "log",
                 # Data a run kept so that a later request can work on from it is not
                 # the thing the run delivered, and is not read as one.
                 **{one["path"]: "data" if one.get("kind") == "data" else "deliverable"
                    for one in result.get("artifacts") or []},
                 # The tests of a run that builds something, whichever push holds them.
                 **dict.fromkeys([*(listed or {}), *(path for path in files if path.startswith(f"{run_dir}/tests/"))],
                                 "proof")}
        manifest = {
            "kind": "Manifest",
            "contract_version": CONTRACT_VERSION,
            "run_id": self.run_id,
            "files": [
                {"path": path, "sha256": _sha(content), "bytes": len(content),
                 "role": roles.get(path, "source" if "/sources/" in path else "other")}
                for path, content in sorted({**(listed or {}), **files}.items())
            ],
        }
        files[envelope.paths.manifest] = yaml.safe_dump(manifest, sort_keys=False).encode()
        return files

    def _push(self, envelope: model.LaunchEnvelope, run_dir: str, work: engines.Work, *, attempts: int) -> str | None:
        result = self._result(envelope, summary=work.summary if work.summary or work.failure is None else None,
                              statements=work.statements or None,
                              read=work.read or None, could_not=work.could_not or None,
                              artifacts=[{**one, "path": f"{run_dir}/{one['path']}"}
                                         for one in work.artifacts] or None,
                              deliverable={"path": f"{run_dir}/{work.deliverable}",
                                           "sha256": _sha(work.files[work.deliverable])}
                              if work.deliverable else None,
                              validation_attempts=max(attempts, work.attempts),
                              tests=work.tests, tested=work.tested or None, failure=work.failure,
                              picture=work.picture)
        result["spent"].update({k: v for k, v in (("model_calls", work.model_calls),
                                                  ("tokens_in", work.tokens_in),
                                                  ("tokens_out", work.tokens_out)) if v})
        result = {name: value for name, value in result.items() if value is not None}
        for note in work.notes:
            self._note(str(note.get("step") or "step"), **{k: v for k, v in note.items() if k != "step"})
        # The same validator the blackboard runs, on the files about to be
        # pushed. What it finds is written to the log; the Result is pushed
        # either way, and the blackboard decides.
        kept = {**work.listed, **{f"{run_dir}/{name}": content for name, content in work.files.items()}}
        report = validate(result, kind="Result", context=Context(brief=envelope.brief, read_file=kept.get))
        self._note("validated", ok=report.ok, failed=report.names())
        files = self._files(envelope, run_dir, result, work.files, work.listed)
        self._status(phase="pushing")
        commit = self.repository.commit(files, f"Result of {self.run_id}")
        self._note("pushed", commit=commit)
        return commit

    def _failed(self, envelope: model.LaunchEnvelope, run_dir: str, cause: str,
                detail: dict[str, Any] | None = None) -> int:
        """The engine could not do the work: say so, with the cause. What
        was said of it where it happened goes in the log beside the cause,
        and nowhere else: the Result carries the cause alone."""
        code = causes.EXIT_CODES.get(cause, causes.EXIT_CODES["unknown"])
        cause = cause if cause in causes.EXIT_CODES else "unknown"
        self._note("failed", **{**(detail or {}), "cause": cause})
        result = self._result(envelope, failure={"cause": cause, "exit_code": code,
                                                 "failed_after_s": int(self.clock() - self.began)})
        self.repository.commit(self._files(envelope, run_dir, result, {}), f"Run {self.run_id} could not finish")
        self._status(state="failed")
        return code

    def _wait(self, envelope: model.LaunchEnvelope, commit: str, *, at_least_s: float = 0) -> model.Acceptance | None:
        """Wait for the blackboard's verdict on this push, up to the run's
        own time limit; and for `at_least_s` from now, when that is later."""
        self._status(phase="waiting")
        limit = max(envelope.limits.time_s or 3600, self.clock() - self.began + at_least_s)
        polls = 0
        while self.clock() - self.began < limit:
            raw = self.repository.read(envelope.paths.verdict)
            if raw is not None and validate(raw, kind="Acceptance").ok:
                verdict = model.Acceptance.model_validate(yaml.safe_load(raw))
                if verdict.result_commit == commit:
                    self._note("verdict", verdict=verdict.verdict)
                    return verdict
            self.sleep(self.poll_s)
            polls += 1
            if polls % 6 == 0:
                self._status()
        return None
