"""What people, and cat, say about a result, and the records cat keeps.

An outcome is the blackboard's: did the run work and meet the basics. An
assessment is a person's, or cat's: is the result right, and is it worth
anything. Each assessor's stands beside the others', with its reason; nobody's
replaces anybody else's, and all of them go to the next run of the request.

A correction is for the case in which the blackboard's own record of how a
run ended is wrong. It is made visibly: the original stays, and the
correction says what the outcome should have been, who says so, and why.

An answer record is an issue of its own: a question cat answered, kept
closed for the group to find again.
"""
from __future__ import annotations

import hashlib
import re
from typing import TYPE_CHECKING, Any

import yaml
from catcore.contracts import CONTRACT_VERSION, dump, markers, model, states, validate

from .ledger import Comment, Issue
from .view import View, assessor

if TYPE_CHECKING:
    from .blackboard import Blackboard

#: Labels that read as an assessment or a correction. The blackboard sets
#: none of them: one of these on a request was put there by hand.
LOOKS_LIKE = ("accepted", "disputed", "corrected")
_SLUG = re.compile(r"[^a-z0-9]+")


def _sha(content: bytes | str) -> str:
    return hashlib.sha256(content.encode() if isinstance(content, str) else content).hexdigest()


def _file_name(key: str) -> str:
    """A name for an assessor's file: readable, and one for each assessor."""
    return f"{_SLUG.sub('-', key.lower()).strip('-')[:40] or 'assessor'}-{_sha(key)[:8]}"


class Results:
    """The part of the blackboard that records assessments, corrections,
    and answers."""

    # ------------------------------------------------------------------
    # An assessment
    # ------------------------------------------------------------------

    def _assess(self: Blackboard, view: View, source: Comment | Issue, who: model.Actor, ask: model.Ask) -> None:
        operation, answers = "record_assessment", source.node_id
        cell = states.cell(view.state or "filed", "assess")
        run_id = ask.run_id or view.run_id or ""
        facts = view.runs.get(run_id)
        if who.actor_class == "runner":
            self._refuse(view, answers, who, operation, "assessment.not-for-a-runner")
            return
        if cell.effect == "refuse" and ask.run_id is None:
            self._refuse(view, answers, who, operation, cell.check or "")
            return
        if facts is None or facts.outcome != "done" or facts.removed:
            self._refuse(view, answers, who, operation, "assessment.no-accepted-result")
            return
        key = assessor(who)
        if ask.withdraw:
            if (run_id, key) not in view.assessments:
                self._refuse(view, answers, who, operation, "assessment.nothing-to-withdraw")
                return
            fields: dict[str, Any] = {"withdrawn": True}
        elif ask.value is None:
            self._refuse(view, answers, who, operation, "assessment.no-value")
            return
        elif not (ask.reason or "").strip():
            self._refuse(view, answers, who, operation, "assessment.no-reason")
            return
        else:
            fields = {"value": ask.value, "reason": ask.reason}
        assessment = model.Assessment(kind="Assessment", contract_version=CONTRACT_VERSION, run_id=run_id,
                                      assessed_by=who, source=answers, at=self.now(), **fields)
        # In the request's repository first, then on the issue.
        repository = self.repository(view.number)
        if self.ledger.repository_exists(repository):
            path = f"blackboard/{run_id}/assessments/{_file_name(key)}.yaml"
            self.ledger.commit(repository, {path: dump(assessment)}, f"An assessment of {run_id}")
        # A person's words stay in their own comment: the reply does not repeat them.
        self._say(view, "assessment-recorded", answers=answers, who=who, operation=operation, run_id=run_id,
                  assessment=assessment.model_copy(update={"reason": None}))

    # ------------------------------------------------------------------
    # A correction
    # ------------------------------------------------------------------

    def _correct(self: Blackboard, view: View, source: Comment | Issue, who: model.Actor, ask: model.Ask) -> None:
        operation, answers = "correct_outcome", source.node_id
        cell = states.cell(view.state or "filed", "correct")
        run_id = ask.run_id or view.run_id or ""
        facts = view.runs.get(run_id)
        if who.actor_class == "runner":
            failed = "correction.not-for-a-runner"
        elif cell.effect == "refuse":
            failed = cell.check or ""
        elif facts is None or facts.outcome is None:
            failed = "correction.nothing-ran"
        elif ask.outcome is None:
            failed = "correction.no-outcome"
        elif not (ask.reason or "").strip():
            failed = "correction.no-reason"
        elif ask.outcome == facts.outcome:
            failed = "correction.changes-nothing"
        else:
            failed = ""
        if failed or facts is None or ask.outcome is None:
            self._refuse(view, answers, who, operation, failed)
            return
        repository = self.repository(view.number)
        there = self.ledger.repository_exists(repository)
        result_path = f"runs/{run_id}/result.yaml"
        raw = self.ledger.read(repository, result_path) if there else None
        if ask.outcome == "done" and (
            raw is None or facts.removed or any(f.check.startswith("form.") for f in validate(raw, kind="Result").failed)
        ):
            # To `done` only with a Result that is there and has the form of one.
            self._refuse(view, answers, who, operation, "correction.no-result")
            return
        correction = model.Correction(kind="Correction", contract_version=CONTRACT_VERSION, run_id=run_id,
                                      was=facts.outcome, outcome=ask.outcome, reason=ask.reason or "",
                                      corrected_by=who, source=answers, at=self.now())
        pin = None
        if there:
            path = f"blackboard/{run_id}/correction.yaml"
            text = dump(correction)
            commit = self.ledger.commit(repository, {path: text}, f"A correction of {run_id}")
            if ask.outcome == "done" and raw is not None:
                tag = f"corrected/{run_id}"
                self.ledger.delete_tag(repository, tag)
                self.ledger.tag(repository, tag, commit)
                pin = model.Pin(kind="Pin", contract_version=CONTRACT_VERSION, repository=repository, commit=commit,
                                tag=tag, purpose="correction", run_id=run_id,
                                files=[model.FileRef(path=result_path, sha256=_sha(raw)),
                                       model.FileRef(path=path, sha256=_sha(text))])
        current = run_id == view.run_id
        self._say(view, "outcome-corrected", answers=answers, who=who, operation=operation, run_id=run_id,
                  state=ask.outcome if current else None, outcome=ask.outcome,
                  cause="as-corrected" if ask.outcome == "failed" else None,
                  correction=correction.model_copy(update={"reason": None}), pin=pin)

    # ------------------------------------------------------------------
    # An answer record
    # ------------------------------------------------------------------

    def _record_answer(self: Blackboard, view: View, who: model.Actor, data: dict[str, Any]) -> None:
        """An issue that carries an answer: checked, labelled, closed, and
        said to be recorded. The reply comes last, so that a stop before it
        has the whole of it done over."""
        operation, answers = "record_answer", view.issue.node_id
        failed = list(validate(data, kind="Ask").failed)
        carried = data.get("answer")
        if not failed and carried is None:
            failed = [model_failed("answer.missing")]
        if not failed:
            failed = list(validate(carried, kind="Answer").failed)
        if not failed and who.actor_class != "cat":
            failed = [model_failed("answer.not-from-cat")]
        if failed:
            self._refuse(view, answers, who, operation, failed)
            return
        answer = model.Answer.model_validate(carried)
        replaced = [self._view(number) for number in answer.supersedes or []]
        if any(not earlier.answer for earlier in replaced):
            self._refuse(view, answers, who, operation, "answer.supersedes-what-is-not-an-answer")
            return
        self.ledger.set_label(view.number, "kind:answer", True)
        if answer.gap:
            self.ledger.set_label(view.number, "corpus:gap", True)
        for earlier in replaced:
            self.ledger.set_label(earlier.number, "superseded", True)
            if not any(reply.superseded_by == view.number for _, reply in earlier.replies):
                self._say(self._view(earlier.number), "answer-superseded", answers=f"superseded:{view.number}",
                          who=who, operation=operation, superseded_by=view.number)
        if view.issue.open:
            self.ledger.close(view.number)
        self._say(self._view(view.number), "answer-recorded", answers=answers, who=who, operation=operation)

    # ------------------------------------------------------------------
    # What a later run is told of the earlier ones
    # ------------------------------------------------------------------

    def _left_at(self: Blackboard, view: View, name: str, brief_sha256: str, service: str) -> model.OutsideJob | None:
        """The job an earlier run left at an outside service, as that
        run's own status says, when the run was launched with the Brief a
        new run is about to be: the new run asks after it before it asks
        for another. None for a run of another Brief or another service,
        and whenever the status cannot be read as one."""
        launch = view.runs[name].launch
        if launch is None or not launch.files or launch.files[0].sha256 != brief_sha256:
            return None
        raw = self.ledger.read(launch.repository, f"status/{name}.json", "run-status")
        if raw is None or not validate(raw, kind="StatusRecord").ok:
            return None
        record = model.StatusRecord.model_validate(yaml.safe_load(raw))
        if record.run_id != name or record.outside_job is None or record.outside_job.service != service:
            return None
        return record.outside_job

    def _earlier(self: Blackboard, view: View, run_id: str, brief_sha256: str = "",
                 service: str | None = None) -> model.EarlierRuns | None:
        """How each earlier run of the request ended, and what people, and
        cat, said of its result; and, for a run whose work is done at an
        outside service, the job each earlier run of the same Brief left
        there. None for a first run."""
        def with_its_reason(given: model.Assessment) -> model.Assessment:
            # The reason is read from the comment that gave it, as it stands
            # now: one that was removed, or edited by someone else, gives none.
            said = view.source(given.source or "")
            if said is None or said.edited_by_another:
                return given
            typed = markers.find(markers.ASK, said.body)
            reason = typed.get("reason") if typed is not None else markers.own_words(said.body).strip()[:2000]
            return given.model_copy(update={"reason": reason if isinstance(reason, str) and reason else None})

        runs = [
            model.EarlierRun(
                run_id=name,
                outcome=facts.outcome,
                cause=facts.cause if facts.outcome == "failed" else None,
                assessments=[with_its_reason(a) for (of, _), a in view.assessments.items() if of == name] or None,
                outside_job=self._left_at(view, name, brief_sha256, service) if service else None,
            )
            for name, facts in view.runs.items()
            if name != run_id
        ]
        if not runs:
            return None
        return model.EarlierRuns(kind="EarlierRuns", contract_version=CONTRACT_VERSION,
                                 request=model.IssueRef(repository=self.ledger_name, number=view.number), runs=runs)

    # ------------------------------------------------------------------
    # Rule 4: a label is not an assessment
    # ------------------------------------------------------------------

    def _rule_4(self: Blackboard, view: View) -> bool:
        said = {name for _, reply in view.replies if reply.repair is not None
                and reply.repair.output == "looks-like-an-assessment" for name in reply.repair.found or []}
        wrote = False
        for name in LOOKS_LIKE:
            if name in view.issue.labels and name not in said:
                self._repaired(view, 4, "looks-like-an-assessment", found=[name],
                               changed_by=self._changed_by(view, name))
                wrote = True
        return wrote


def model_failed(check: str) -> Any:
    from catcore.contracts import Failed

    return Failed(check)
