"""The blackboard's replies: written for a person, and produced by code.

A reply's readable part is made from the fields of its marker and from the
pinned files, in fixed wording, so that it can be made again at any time and
compared with what is on the issue. The only free text in it is quoted: a
run's own summary, from its pinned Result.
"""
from __future__ import annotations

import json

from catcore.contracts import causes, markers, model, states

_OPERATIONS = {
    "record_commentary": "the reading of this record",
    "submit_request": "the request",
    "file_brief": "the Brief",
    "approve_launch": "the go-ahead",
    "submit_result": "the result",
    "cancel_run": "the stop",
    "retry": "the retry",
    "report_hazard": "the hazard report",
    "remove_content": "the removal",
    "dismiss_incident": "the dismissal",
    "record_assessment": "the assessment",
    "correct_outcome": "the correction",
    "record_answer": "the answer record",
    "give_files": "the files given",
    "set_mode": "the change of mode",
    "interrupt": "the call of a meeting",
    "request_report": "the request for a report",
    "record_report": "the report",
    "clear_report": "the clearance",
    "set_mark": "the mark",
    "request_repository": "the repository asked for",
    "start_procedure": "the record of this work",
    "update_procedure": "the change to this record",
    "record_decision": "the decision record",
    "record_synthesis": "the record that joins others",
    "record_state": "the record of what is known not to be so",
}

#: What each named refusal means, in a sentence.
REFUSALS = {
    "launch.no-brief": "There is no accepted Brief to launch.",
    "launch.under-way": "A launch for this request is already under way.",
    "launch.run-in-progress": "A run is in progress.",
    "launch.already-done": "The request is done. `/retry` runs it again.",
    "launch.limit-runs-at-once": "As many runs are in progress as the settings allow at once.",
    "launch.no-runtime": "The Brief's class has no runtime this installation can start.",
    "launch.service-not-set-up": "The Brief's class sends its work to an outside service this installation's "
                                 "settings do not name.",
    "retry.run-in-progress": "A run is in progress.",
    "brief.run-in-progress": "A run is in progress; a Brief can be filed when it has ended.",
    "brief.for-another-request": "The Brief names another request.",
    "brief.missing": "The input names a Brief and carries none.",
    "request.missing": "The input names a request and carries none.",
    "result.no-run": "No run exists for this request; the pushed file was not read.",
    "result.already-accepted": "A result was already accepted for this request.",
    "result.run-ended": "The run has ended; the pushed file was not read.",
    "result.too-large": "The pushed result is larger than the set size; it was not read.",
    "result.for-another-run": "The pushed result names another run.",
    "result.not-readable": "The pushed result could not be read.",
    "input.edited-by-another": "The input was last edited by someone other than its author.",
    "incident.answer-on-its-issue": "An incident is answered on its own issue, with `/remove` or `/dismiss`.",
    "incident.not-a-person": "Only a person confirms a removal or dismisses an incident.",
    "incident.already-answered": "The incident was already answered.",
    "incident.nothing-to-remove": "This incident holds no content. `/dismiss` closes it.",
    "incident.run-in-progress": "A run of this request is in progress. Stop it, or wait for it to end, and confirm the removal again.",
    "hazard.no-such-item": "The report names an item that is not on this issue.",
    "hazard.report-the-run": "A reply of the blackboard's quotes a run's result: report the run, by its id.",
    "hazard.not-for-a-runner": "A runner does not report through the ledger.",
    "hazard.already-contained": "The item is already under containment.",
    "assessment.no-accepted-result": "An assessment is of an accepted result, and this request has none for that run.",
    "assessment.no-value": "An assessment says `accepted` or `disputed`.",
    "assessment.no-reason": "An assessment gives its reason.",
    "assessment.nothing-to-withdraw": "There is no assessment of yours on that run to take back.",
    "assessment.not-for-a-runner": "A runner does not assess a result.",
    "correction.nothing-ran": "Nothing has run, so there is no outcome to correct.",
    "correction.run-in-progress": "A run is in progress; its outcome is not yet recorded.",
    "correction.no-outcome": "A correction names the outcome the run should have.",
    "correction.no-reason": "A correction gives its reason.",
    "correction.changes-nothing": "That is the outcome already recorded.",
    "correction.no-result": "A correction to `done` needs a Result in the request's repository that has the form of one.",
    "correction.not-for-a-runner": "A runner does not correct an outcome.",
    "incident.confirm-with-the-command": "A removal is confirmed with `/remove` on a line by itself, and not read from plain words.",
    "answer.missing": "The input names an answer and carries none.",
    "answer.not-from-cat": "An answer record is written by cat.",
    "answer.supersedes-what-is-not-an-answer": "It names as replaced an issue that is not an answer record.",
    "files.missing": "The input gives files and carries none.",
    "files.not-asked-this-way": "Files are given with a request, or by `give_files`.",
    "files.name-repeated": "Two of the files given have one name.",
    "files.text-of-nothing": "A file is named as the text of another, and no other file given has that name.",
    "files.too-many": "More files were given than one request may hold.",
    "files.elsewhere": "A file is named in a repository outside this organization.",
    "files.not-found": "A file is not at the repository, commit, and path named.",
    "files.differs": "A file at the place named is not the one its checksum names.",
    "files.too-large": "The files given hold more than the set size; they were not read.",
    "files.unreadable-without-text": "A file is not text, and its text was not given with it as another file.",
    "files.run-in-progress": "A run is in progress; files can be given when it has ended.",
    "launch.given-files-lost": "A file given with the request is no longer in its repository as it was kept. Give it again.",
    "request.part-of-another-ledger": "The request names as its whole an issue that is not on this ledger.",
    "request.part-of-nothing": "The request names as its whole an issue that is not a request.",
    "request.part-of-a-part": "The request names as its whole a request that is itself a part. A part has no parts.",
    "request.after-not-a-part": "The request is to come after an issue that is not a part of the same request.",
    "brief.kit-repeated": "The Brief names one kit twice.",
    "brief.kit-not-found": "A kit the Brief names, or its class brings, is not in a repository this installation lists.",
    "brief.kit-not-valid": "A kit is there and is not a valid kit: its `SKILL.md` lacks its name or its description, or names another kit.",
    "brief.kit-too-large": "A kit holds more than a kit may.",
    "brief.kit-repository-not-listed": "A kit is named in a repository that is not on this installation's list of kit repositories.",
    "brief.kit-always-applied": "The Brief leaves off the kit that carries this installation's hazard directive. Every run carries it.",
    "brief.kit-name-reserved": "The Brief names the kit the blackboard itself writes for every run.",
    "launch.nothing-to-attack": "This class tries to break the claims of other results, and none of the records its "
                                "Brief came from has an accepted result. Name the request whose result it is to try.",
    "result.candidate-given-as-a-finding": "This class proposes candidates: nothing it returns is a finding.",
    "result.candidate-not-testable": "A candidate does not say what would count for it and what against it.",
    "result.verdict-missing": "A statement gives no verdict, or does not name the claim it is a verdict on.",
    "result.verdict-on-another-record": "A verdict is on a claim of a record the run was not given.",
    "result.verdict-and-its-claim-go-together": "A verdict names the claim it is on, and a claim is named only for "
                                                "a verdict.",
    "launch.a-persons-to-start": "A person filed this request, so a person starts it. cat works on a person's idea "
                                 "by itself in a request of its own that builds on this one.",
    "launch.not-autonomous": "cat gave this go-ahead by itself, and the mode is event-driven: a person gives it, "
                             "directly or through cat.",
    "launch.meeting-uncleared": "cat gave this go-ahead by itself, and a meeting is called or its report awaits "
                                "clearance: cat starts nothing by itself until a person clears it.",
    "commentary.not-for-a-runner": "A reading of a record is a judgement of what the work means, which is not a "
                                   "runner's to make. A runner returns its result and says no more.",
    "commentary.no-account": "This record has no account to place a reading in: either the blackboard has not "
                             "answered it yet, or it is a record the blackboard writes whole.",
    "commentary.says-nothing": "A reading must say something: why the work matters, which of its acts are the "
                               "points of interest, or what else bears on it.",
    "brief.no-pages-named": "This runner class reads only what it is given, and this Brief names no page in "
                            "`may_read` and its request gave no file. There would be nothing to read: name the "
                            "pages the run is to read, or give the work to a class that finds its own sources.",
    "resources.spending-stopped": "What this installation may spend is watched by a keeper of its host, and that "
                                  "keeper says to stop, or has stopped saying. cat starts nothing by itself until "
                                  "it says otherwise; what a person asks for goes on as always. This is not cat's "
                                  "to put right, and starting the run again will not.",
    "resources.not-written": "This group has written no RESOURCES (`RESOURCES.md` in its `lab-intent` repository), "
                             "so cat is granted nothing to start by itself.",
    "resources.not-valid": "The group's RESOURCES cannot be read as a grant: the lines between the two `---` at "
                           "its top are missing or fail a check. cat is granted nothing until it is put right.",
    "resources.class-not-granted": "RESOURCES does not grant cat this runner class to start by itself.",
    "resources.run-time": "The run would be given more time than RESOURCES grants one that cat starts by itself.",
    "resources.stretch-over": "The longest stretch RESOURCES grants has run: cat starts nothing more by itself "
                              "until a meeting's report is cleared.",
    "resources.runs-per-stretch": "cat has started as many runs by itself in this stretch as RESOURCES grants.",
    "resources.runs-at-once": "As many runs that cat started by itself are out, or kept to be started, as "
                              "RESOURCES grants at once.",
    "resources.own-lines-share": "As much of this stretch has gone to lines of work cat started itself as RESOURCES "
                                 "grants them. A line a person takes up, by marking it, is no longer counted so.",
    "descent.not-a-record-here": "What this names as where it came from is not a record of this ledger.",
    "descent.names-itself": "It names itself as where it came from.",
    "mark.not-yours-to-set": "A mark is a person's to set, directly or through cat, or cat's own.",
    "mark.a-persons-stands": "A person's mark stands here. cat's own never replaces it.",
    "mark.nothing-to-take-off": "There is no mark here to take off.",
    "mark.kind-missing": "The mark does not say what it is: heat, keep, or avoid.",
    "mark.heat-missing": "A mark of heat says how far it moves the heat, up or down.",
    "mark.no-rationale": "A mark of heat or of avoid gives its reason: write it in the same comment.",
    "state.no-evidence": "A record of what is known not to be so needs its evidence, as a finding does: a wrong one "
                         "stops good work.",
    "state.avoid-without-condition": "What is to be avoided is so only until something changes: the record says "
                                     "what it depends on.",
    "state.not-yours-to-record": "Such a record is a person's to make, directly or through cat, or cat's own.",
    "state.a-persons-to-confirm": "Only a person confirms it.",
    "state.not-provisional": "It is not provisional: a person made it or already confirmed it.",
    "state.a-persons-stands": "A person made or confirmed this record. cat withdraws only its own.",
    "state.withdrawn": "This record was withdrawn. What is known now is recorded anew.",
    "brief.kit-is-cats-draft": "A kit of cat's notebook is a draft of cat's own. It is carried only by a run cat "
                               "started itself; a person promotes a draft by a pull request in the kits repository.",
    "procedure.not-yours-to-start": "The record of work under a procedure is cat's to open, for a person who asked.",
    "procedure.not-yours-to-change": "Such a record is cat's to keep. Tell cat what has happened, and it changes it.",
    "procedure.record-cannot-be-read": "The work this record holds cannot be read: nothing was changed.",
    "procedure.step-not-in-this-record": "A step named is not on this record's checklist.",
    "procedure.step-repeated": "A step added has the name of one that is already on the checklist.",
    "procedure.record-is-closed": "This work is over. Its record takes no more; start another.",
    "repository.not-said": "What is asked for does not say what it is for, or is not readable.",
    "repository.not-yours-to-ask": "This is for an agent that cannot make a repository itself. A person makes one.",
    "repository.before-a-launch": "Nothing has run on this record yet: there is nothing to keep.",
    "repository.none-granted": "RESOURCES grants no repository on a record. Whoever may write it decides that.",
    "repository.as-many-as-granted": "As many repositories have been made on this record as RESOURCES grants.",
    "repository.file-elsewhere": "A file named is in neither this record's own repository nor one the "
                                 "installation lists as its code.",
    "synthesis.not-from-cat": "A record that joins what others found is cat's to write.",
    "synthesis.joins-fewer-than-two": "It joins fewer than two records.",
    "decision.not-from-cat": "A decision record is cat's to write.",
    "decision.stretch-ended": "This stretch is over, or is not the one under way: its record takes no more.",
    "mode.a-persons-to-ask": "The mode, a meeting, a report asked for, and a clearance are a person's to ask, "
                             "directly or through cat with the person named.",
    "report.not-from-cat": "A report is cat's to record.",
    "result.kits-differ": "The result names other kits than the run was launched with.",
    "result.outside-job-of-another-service": "The result names a job at another outside service than its class's.",
    "result.deliverable-missing": "The document the result returns is not among the run's files, or a class "
                                  "that returns a document returned none.",
    "result.deliverable-not-as-named": "The document the result returns is not the file the result names.",
    "result.deliverable-not-text": "The document the result returns is not text.",
    "result.deliverable-too-large": "The document the result returns is larger than a document that is read.",
    "manifest.returned-file-not-listed": "A file the result returns is not in the run's list of its files.",
    "result.tests-missing": "A run that builds something returned nothing of its tests.",
    "result.product-missing": "A run that builds something returned no product, and no report of why not.",
    "result.test-not-passed": "The run returned a product, and says itself that a test of it does not pass.",
    "result.test-not-run": "The run returned a product without having run each of its tests.",
    "result.picture-missing": "The picture of the product's page that the result names is not among the run's files.",
    "result.picture-not-as-named": "The picture of the product's page is not the file the result names.",
    "result.picture-not-a-picture": "What the result names as a picture of the product's page is not one, or is too large.",
    "tests.missing": "The tests the result names are not among the run's files.",
    "tests.not-as-named": "The tests' file is not the one the result names.",
    "builder.tests-not-pushed-before": "The tests were not pushed before the result that names them.",
    "builder.tests-changed": "A test was changed, moved, or left out after it was first pushed. Tests may be added, never changed.",
    "builder.tests-added-unasked": "Tests were added to the ones first pushed, and not with an answer to a result that was sent back.",
    "builder.replay-not-made": "The tests could not be run again: the job that runs them left no report, each time it was asked for.",
    "builder.not-prepared": "Run again, the product and its tests could not be laid out, or the packages the "
                            "product names could not be installed.",
    "builder.test-fails-when-run-again": "A test of the product did not pass when the blackboard had the tests run again.",
    "builder.failure-not-found": "The run reported that its product does not pass its tests. Run again, every test passed.",
}

#: What code cleared in a removal, and what it leaves for a person.
CLEARED = {
    "comment-deleted": "The comment was deleted, and its edit history with it.",
    "issue-text-replaced": "The issue's title and text were replaced.",
    "repository-history-rewritten": "The request's repository was rewritten so that no commit on its branch holds the run's files.",
    "tags-made-again": "The removed result's tag was deleted, and each tag that named a replaced commit was made again.",
    "replies-posted-again": "The replies that pinned replaced commits, or quoted the result, were deleted and posted again.",
    "workflow-logs-deleted": "The logs GitHub kept of the run's job were deleted.",
    "log-lines-cleared": "The lines of the blackboard's own log that held the input were cleared.",
    "kept-copies-removed": "The copies of the files it gave were taken out of the request's repository, with what each run that was given them returned.",
}
LEFT = {
    "issue-edit-history": "The issue's earlier title and text stay in its edit history. Deleting the issue removes them; an organization's admin can do that where the organization allows it.",
    "old-commits": "The replaced commits stay reachable by their ids until GitHub Support removes them. Ask Support, naming the repository and these commits.",
    "notification-emails": "GitHub already sent the text by e-mail to the people watching the issue.",
    "model-provider": "What the model's provider retains of what it was sent.",
    "given-files-elsewhere": "Each file where the one who gave it had put it, and any copy given on to another request, such as a part of this one: report that request too.",
}

MODE_TITLE = "The mode of this installation"
_MODES = {
    "event-driven": "cat acts when a person asks, and starts nothing by itself.",
    "autonomous": "cat also starts work by itself, within RESOURCES. People's requests go on as always.",
    "meeting": "A meeting is called. cat starts nothing more by itself, and the runs that are out are waited "
               "for. People's requests go on as always.",
    "awaiting-clearance": "The meeting's report is recorded. cat starts nothing by itself until a person clears "
                          "it. People's requests go on as always.",
}
_MODE_HELP = ("What can be said here, each on a line by itself: `/autonomous` or `/event-driven` turns "
              "autonomous mode on or off; `/meeting` calls a meeting; `/report` asks cat for a status report, "
              "which stops nothing; `/clear` clears a meeting's report. While a report awaits clearance, any "
              "comment a person writes here clears it, and their words are the go-ahead or the change of "
              "direction. The same can be said to cat in a channel thread.")
REFUSALS["mode.nothing-asked"] = "Nothing was asked for that this issue takes. " + _MODE_HELP
_REASONS = {
    "a-period": "the longest stretch that RESOURCES allows has run",
    "all-lines-cold": "no line of work is warm",
    "only-cats-own-lines-warm": "every line a person started or marked is cold, and only cat's own are warm",
    "overwhelmed": "more arrived than cat could take in",
    "resources-nearly-spent": "what RESOURCES grants is nearly spent",
    "waiting-on-people": "every warm line a person started waits on that person's own go-ahead",
    "a-failure-repeated": "the same failure happened again",
    "a-key-claim-refuted": "a claim the work rested on was refuted",
    "intent-unclear": "the work reached a point the INTENT does not speak to",
}


def stretch_title(record: model.Stretch) -> str:
    return f"A stretch of autonomous mode, from {record.began_at.strftime('%Y-%m-%d %H:%M')} UTC"


def stretch_body(record: model.Stretch) -> str:
    """The body of the issue that is the record of one stretch."""
    what = ("This issue is the record of one stretch of autonomous mode: the time from when the mode was turned on, "
            "or a meeting's report was cleared, to the next meeting. In it cat leaves a decision record for each "
            "cycle: the lines of work it considered, what it chose and what it left, and one line of why for each. "
            "What it read, what it wrote, and what it had started against the grant are written by code. A decision "
            "record shows what a decision rested on. It is not a record of how the model reasoned.")
    how = "Nothing is asked here. The mode is changed, and a meeting called, on the issue that holds the mode."
    return "\n\n".join([what, how, markers.encode(markers.STRETCH, record)])


def mode_body(record: model.Mode) -> str:
    """The body of the issue that holds the installation's mode."""
    what = ("This issue holds the mode of this installation of the CAT System. There is one mode for the whole "
            "of it. The blackboard's newest reply below says what it is.")
    states = "\n".join(f"- **{name.replace('-', ' ') if name == 'awaiting-clearance' else name}**: {says}"
                       for name, says in _MODES.items())
    return "\n\n".join([what, states, _MODE_HELP, markers.encode(markers.MODE, record)])


_KNOWN = {"refuted": "refuted: a claim that was tested and found false",
          "attempted": "attempted: a line of work that was tried",
          "avoid": "to be avoided: judged not worth pursuing now",
          "unknown": "unknown: looked for and not found"}


def _alone(reply: model.Reply) -> bool:
    who = reply.event.asked_by
    return who.actor_class == "cat" and not who.person


def _came_from(reply: model.Reply, words: str = "It came from") -> list[str]:
    named = ", ".join(f"#{number}" for number in reply.descends_from or [])
    return [f"{words} {named}."] if named else []


def running_body(running: model.Running, log: list[str], for_whom: str = "") -> str:
    """The text of the record of work under a procedure: what the work is,
    its checklist, and the log of what has happened. The blackboard writes
    it from the record it holds, so that the two never differ."""
    done = sum(1 for one in running.steps if one.done)
    out = [running.about, "",
           f"Under the procedure `{running.procedure}` (version {running.procedure_version}), kept by cat"
           + (f" for {for_whom}." if for_whom else "."), "",
           f"## Steps ({done} of {len(running.steps)} done)", ""]
    out += [f"- [{'x' if one.done else ' '}] **{one.key}** — {one.task}" for one in running.steps]
    out += ["", "## What has happened", ""]
    out += [f"- {one}" for one in log] or ["- Nothing yet."]
    out += ["", _STATUS_ONLY, "", markers.encode(markers.ASK, {
        "kind": "Ask", "contract_version": running.contract_version, "operation": "start_procedure",
        "running": json.loads(running.model_dump_json(exclude_none=True))})]
    return "\n".join(out)


_STATUS_ONLY = ("This record holds status only: no passport or identity number, no date of birth, and no home "
                "address. Those go to whoever needs them, directly, and never here.")

REMOVED_TITLE = "[removed]"
REMOVED_BODY = "This issue's title and text were removed. The blackboard's reply below says when, and by whom."

_ITEMS = {"issue": "this issue's title or text", "comment": "a comment on this issue", "output": "an output of the blackboard"}


def _item(note: model.IncidentNote) -> str:
    if note.item_kind == "result":
        return f"the result of run `{note.run_id}`" if note.run_id else "a run's result"
    return _ITEMS[note.item_kind]


def _named(names: list[str] | None) -> str:
    return ", ".join(f"`{name}`" for name in names or [])


def _listed(names: list[str] | None, sentences: dict[str, str]) -> str:
    return "\n".join(f"- {sentences[name]}" for name in names or [])


#: What a reading could not tell, as the blackboard asks it.
MISSING = {
    "what-is-asked": "Whether this asks for something, and what.",
    "which-run": "Which run it is about.",
    "accepted-or-disputed": "Whether the result is accepted or disputed.",
    "which-outcome": "What the run's outcome should be.",
    "which-item": "Which item it is about.",
}


def _read_as(reading: model.Interpretation) -> str:
    """The line a reply carries when its input was plain words."""
    names = [_OPERATIONS.get(read.operation, read.operation) for read in reading.read_as or []]
    if not reading.sure and reading.could_be_a_stop:
        return ("Read from plain words. It was not clear what was meant, and one way of reading it is a stop: "
                "a stop is never held up.")
    return "Read from plain words, as " + (", then ".join(names) if names else "asking for nothing") + "."


def _who(actor: model.Actor) -> str:
    """An asker, for a person to read."""
    if actor.actor_class == "cat":
        return f"cat, for {actor.person}" if actor.person else "cat"
    return f"@{actor.account}" if actor.account else actor.actor_class


def _about_a_result(reply: model.Reply) -> list[str]:
    kind = reply.event.event_kind
    run = f"`{reply.run_id}`" if reply.run_id else "the run"
    if kind == "assessment-recorded" and reply.assessment is not None:
        given = reply.assessment
        by = _who(given.assessed_by)
        if given.withdrawn:
            return [f"**Assessment withdrawn.** {by} took back their assessment of the result of run {run}."]
        verb = "accepts" if given.value == "accepted" else "disputes"
        return [f"**Assessment recorded:** {by} {verb} the result of run {run}.",
                ("The reason is in the comment this answers. Each person's assessment stands beside the others'; "
                "all of them go to the next run of this request.")]
    if kind == "outcome-corrected" and reply.correction is not None:
        made = reply.correction
        parts = [(f"**Outcome corrected after the fact:** run {run} was recorded as `{made.was}` and is "
                 f"`{made.outcome}`."),
                 (f"Corrected by {_who(made.corrected_by)}; the reason is in the comment this answers. "
                 "The first record stays where it is.")]
        if reply.pin is not None:
            parts.append(_references(reply.pin))
        return parts
    if kind == "answer-superseded":
        return [f"**Superseded:** the answer record #{reply.superseded_by} replaces this one."]
    return ["**Answer recorded.** This issue is the record, and is closed."]


def _incident(reply: model.Reply) -> list[str]:
    """A reply about an incident: on the issue that holds the item, or on
    the incident's own issue."""
    note = reply.incident
    assert note is not None
    kind = reply.event.event_kind
    here = reply.event.record.number == note.issue
    what = _item(note)
    about = f"incident #{note.issue}"
    if kind == "incident-opened" and note.reason == "repeated-change":
        return ["**An output of the blackboard on this issue is being changed over and over.**",
                f"It is put back at most once in a set interval. {about.capitalize()} is open for a person."]
    if kind == "incident-opened":
        why = (f"matched at the hazard checkpoint ({_named(note.checks)})" if note.reason == "hazard-check"
               else "was reported as hazardous")
        return [f"**Contained.** {what.capitalize()} {why}.",
                "It is not acted on, and it is not to be relayed, published, or quoted. Nothing has been removed.",
                f"{about.capitalize()}: a person answers there, with `/remove` or `/dismiss`."]
    if kind == "incident-dismissed" and note.reason == "repeated-change":
        return ["**Dismissed.**"]
    if kind == "incident-dismissed" and here:
        return ["**Dismissed.** A person said the item is not hazardous. Containment is lifted, and the item is handled as if it had just arrived."]
    if kind == "incident-dismissed":
        return [f"**Containment lifted** for {what}: {about} was dismissed. It is handled as if it had just arrived."]
    if kind == "content-removed":
        removal = reply.removal
        when = reply.event.time.strftime("%Y-%m-%d")
        who = f" by @{reply.event.asked_by.account}" if reply.event.asked_by.account else ""
        under = f", under {_named(note.checks)}" if note.checks else ""
        stub = f"Something was removed from this record on {when}{who}{under}. What it was is not recorded."
        if not here:
            return [f"**Removed.** {stub}", f"{about.capitalize()} lists what was cleared, and what is left for a person."]
        parts = [f"**Removed.** {stub}"]
        if removal is not None and removal.cleared:
            parts.append("Cleared by code:\n" + _listed(removal.cleared, CLEARED))
        if removal is not None and removal.left_for_a_person:
            parts.append("Left for a person:\n" + _listed(removal.left_for_a_person, LEFT))
            if removal.replaced:
                parts.append("The replaced commits: " + ", ".join(f"`{pair.old}`" for pair in removal.replaced) + ".")
            parts.append("Close this issue when those are done.")
        else:
            parts.append("Nothing is left for a person.")
        return parts
    if here:
        return ["**Closed.** What the removal left for a person is done."]
    return [f"**{about.capitalize()} is closed.**"]


def _repair(reply: model.Reply) -> list[str]:
    repair = reply.repair
    assert repair is not None
    by = f" by @{repair.changed_by}" if repair.changed_by else ""
    rule = f"(Coherency rule {repair.rule}.)"
    run = f"`{reply.run_id}`" if reply.run_id else "a run"
    output = repair.output
    if output == "status-label":
        found = f" It carried {_named(repair.found)}." if repair.found else " It carried none."
        return [f"**Repaired: the status label.** It was changed by hand{by}.{found} It is `{repair.restored}` again.",
                f"A request's state is in the blackboard's replies, not in its labels. {rule}"]
    if output == "containment-label":
        how = "It is on again" if repair.restored else "It is off again"
        return [f"**Repaired: the containment label.** It was changed by hand{by}. {how}: it is on exactly while an incident holds an item of this issue. {rule}"]
    if output == "kind-label":
        return [f"**Repaired: the label `{repair.restored}`** was taken off{by}; it is on again. {rule}"]
    if output == "reply-edited":
        return [f"**Repaired: a reply of the blackboard's.** It was edited{by}; its own text is put back. {rule}"]
    if output == "reply-deleted":
        parts = [f"**Repaired: a reply of the blackboard's was deleted** (its number {repair.seq}). {rule}"]
        if repair.not_enacted:
            parts.append("It answered an input that is still on the issue. That input is not enacted a second time; ask again if it is still wanted.")
        return parts
    if output == "launch-pin":
        parts = [f"**Repaired: the pin of run {run}'s launch** was deleted; it is written again from the repository. {rule}"]
        if reply.pin is not None:
            parts.append(_references(reply.pin))
        return parts
    if output == "run-outcome":
        cause = f", cause `{reply.cause}`. {causes.SENTENCES[reply.cause]}" if reply.cause else "."
        return [f"**Repaired: how run {run} ended** was deleted. {rule}",
                f"As far as the repository says, it ended `{reply.outcome}`{cause}"]
    if output == "tag":
        return [f"**Repaired: the tag `{repair.restored}`** was deleted; it is made again. {rule}"]
    if output == "pin-lost":
        return [f"**A pinned commit is gone.** The references of a reply here are marked as lost. {rule}"]
    if output == "looks-like-an-assessment":
        return [f"**A label is not an assessment.** {_named(repair.found)} was put on by hand{by}. {rule}",
                ("An assessment of a result, and a correction of an outcome, each have an author and a reason: "
                "they are made through the API (`record_assessment`, `correct_outcome`), and the blackboard "
                "records them here. The label is left as it is and counts for nothing.")]
    if output == "comment-collapsed":
        return [f"**Repaired: a contained comment** was shown again; it is collapsed again. {rule}"]
    return [f"**Reopened.** An incident is answered with `/remove` or `/dismiss`; closing it does not lift containment. {rule}"]


def incident_title(incident: model.Incident) -> str:
    number = incident.record.number
    if incident.reason == "repeated-change":
        return f"Incident: an output of the blackboard on #{number} is being changed repeatedly"
    return f"Incident: an item on #{number} is under containment"


def incident_body(incident: model.Incident) -> str:
    """The body of the issue the blackboard opens for an incident."""
    number = incident.record.number
    item = incident.item
    since = incident.opened_at.strftime("%Y-%m-%d %H:%M UTC")
    if incident.reason == "repeated-change":
        parts = [
            f"**An output of the blackboard on #{number} is being changed over and over.**",
            f"- What: `{item.output}`\n- Since: {since}",
            ("The blackboard puts the output back at most once in a set interval, and says so on that issue each time. "
            "If something automatic is changing it, that is the thing to stop."),
            "A person closes this incident with `/dismiss`, on a line by itself.",
        ]
    else:
        what = {"issue": f"the title or text of #{number}", "comment": f"a comment on #{number}",
                "result": f"the result of run `{item.run_id}`, in the repository of #{number}"}[item.item_kind]
        why = (f"it matched at the hazard checkpoint: {_named(incident.checks)}" if incident.reason == "hazard-check"
               else "it was reported as hazardous")
        parts = [
            f"**An item on #{number} is under containment.**",
            f"- What: {what}\n- Why: {why}\n- Since: {since}",
            ("The issue is labelled `contained`, and a contained comment is collapsed. The item can still be read "
            "by the group, and nothing has been removed. It is not to be relayed, published, or quoted."),
            ("A person answers here, with one of these on a line by itself:\n"
            "- `/remove` confirms the removal. The content is cleared from every place code can reach, a stub says "
            "that something was removed, and what code cannot clear is listed here for a person.\n"
            "- `/dismiss` says the item is not hazardous. Containment is lifted and the item is handled as if it "
            "had just arrived."),
            "This record names where the item is and never what it says.",
        ]
    return "\n\n".join(parts) + "\n\n" + markers.encode(markers.INCIDENT, incident)


def _checks(items: list[model.CheckResult] | None) -> str:
    lines = []
    for item in items or []:
        if item.passed:
            continue
        meaning = REFUSALS.get(item.name, "")
        where = f" at `{item.where}`" if item.where else ""
        lines.append(f"- `{item.name}`{where}" + (f": {meaning}" if meaning else ""))
    return "\n".join(lines)


def _outside(job: model.OutsideJob) -> str:
    """Where the work was done, so that it can be asked after there."""
    return f"The work was done at the outside service `{job.service}`, as its job `{job.id}`."


def _link(pin: model.Pin, path: str, label: str) -> str:
    return f"[{label}](https://github.com/{pin.repository}/blob/{pin.commit}/{path})"


def _references(pin: model.Pin) -> str:
    if pin.lost:
        return (f"The references of this reply are lost: commit `{pin.commit[:12]}` is no longer in "
                f"`{pin.repository}`.")
    run = f"https://github.com/{pin.repository}/tree/{pin.commit}/runs/{pin.run_id}"
    lines = [f"Pinned at commit `{pin.commit[:12]}` of `{pin.repository}`:"]
    lines += [f"- {_link(pin, entry.path, entry.path)}" for entry in pin.files]
    if pin.purpose == "acceptance":
        lines.append(f"- [everything the run left]({run})")
    return "\n".join(lines)


_GIVEN_REMOVED = "A file given here was later removed from this record, on a person's confirmation."


def _kept(kept: model.Kept) -> str:
    """The files given with a request, each as a link to its copy."""
    lines = [f"What was given with it is kept at commit `{kept.commit[:12]}` of `{kept.repository}`:"]
    for one in kept.files:
        link = f"[{one.name}](https://github.com/{kept.repository}/blob/{kept.commit}/{one.path})"
        said = [f"{one.bytes:,} bytes"]
        if one.text_of:
            said.append(f"the text of `{one.text_of}`")
        if one.origin:
            said.append(f"from {one.origin}" + (f" at `{one.origin_version[:40]}`" if one.origin_version else ""))
        lines.append(f"- {link} ({'; '.join(said)})")
    return "\n".join(lines)


def _parts(notes: list[model.PartNote]) -> str:
    """Where each part of a request stands, and how many have ended."""
    ended = sum(1 for one in notes if one.state in states.FINAL)
    lines = [f"The parts of this request ({ended} of {len(notes)} ended):"]
    lines += [f"- #{one.number}: `{one.state}`" for one in notes]
    return "\n".join(lines)


def _quoted(text: str) -> str:
    return "\n".join(f"> {line}" for line in text.strip().splitlines())


def text(reply: model.Reply, *, summary: str | None = None, acceptance: model.Acceptance | None = None) -> str:
    """The readable part of a reply."""
    kind = reply.event.event_kind
    run = f"`{reply.run_id}`" if reply.run_id else "the run"
    parts: list[str] = []

    if kind == "request-edited":
        parts.append("**The request's text was edited.** A run follows the Brief, and the Brief is unchanged. "
                     "File a new Brief if a run should follow the new text.")
    elif kind == "question-asked":
        parts.append("**Not clear what is asked.** Nothing was done. What could not be told:")
        parts.append("\n".join(f"- {MISSING.get(item.where or '', MISSING['what-is-asked'])}"
                               for item in reply.failed_checks or []))
        parts.append("Say it in a new comment; or use a command on a line by itself: `/go`, `/stop`, `/retry`.")
    elif reply.enacted and kind == "repair-made":
        parts += _repair(reply)
    elif reply.enacted and kind in ("assessment-recorded", "outcome-corrected", "answer-recorded", "answer-superseded"):
        parts += _about_a_result(reply)
    elif reply.enacted and kind == "removal-started":
        count = len(reply.removal.replaced or []) if reply.removal is not None else 0
        parts.append(f"**The removal is confirmed and under way.** {count} commit(s) of the request's repository "
                     "are being replaced; which replaces which is recorded here, so that the removal can be "
                     "finished if it is cut short.")
    elif reply.enacted and reply.incident is not None and kind != "result-rejected":
        parts += _incident(reply)
    elif not reply.enacted:
        what = _OPERATIONS.get(reply.operation or "", "the input")
        parts.append(f"**Refused: {what}.** Nothing was changed.")
        parts.append(_checks(reply.failed_checks))
    elif kind == "request-filed":
        parts.append("**Request filed.** It needs a Brief before anything can run.")
        if reply.removed:
            parts.append(_GIVEN_REMOVED)
        if reply.kept is not None:
            parts.append(_kept(reply.kept))
    elif kind in ("part-filed", "part-ended"):
        about = next((one for one in reply.parts or [] if one.number == reply.part), None)
        if kind == "part-filed":
            parts.append(f"**Part #{reply.part} was filed.** It is a request of its own: its Brief, its go-ahead, "
                         "and its result are on its own issue.")
        else:
            ended = about.state if about is not None else "ended"
            parts.append(f"**Part #{reply.part} ended: `{ended}`.**")
        parts.append(_parts(reply.parts or []))
    elif kind == "launch-held" and not reply.waits_for:
        parts.append("**Go-ahead recorded.** As many runs are in progress as this installation runs at once. "
                     "The blackboard starts this one when one of them ends; nothing more is needed from anyone.")
    elif kind == "launch-held":
        named = ", ".join(f"#{number}" for number in reply.waits_for or [])
        parts.append(f"**Go-ahead recorded.** This part comes after {named}. The blackboard starts it when each of "
                     "those is done, and gives it what each returned.")
    elif kind == "files-kept":
        parts.append("**Kept what was given.** A run launched from here on is given these files.")
        if reply.removed:
            parts.append(_GIVEN_REMOVED)
        if reply.kept is not None:
            parts.append(_kept(reply.kept))
    elif kind == "brief-accepted" and reply.state == "briefed":
        parts.append("**Brief accepted.** `/go` launches it.")
        parts += _came_from(reply)
    elif kind == "brief-accepted":
        parts.append(f"**Brief kept for the next run.** The request has ended as `{reply.state}`; `/retry` runs it again with this Brief.")
        parts += _came_from(reply)
    elif kind == "mark-set" and reply.mark is not None:
        note = reply.mark
        mark = str(getattr(note.mark, "value", note.mark))
        where = "this record and what descends from it" if note.whole_line is not False else "this record alone"
        whose = "cat's own mark" if _alone(reply) else "A person's mark"
        if mark == "clear":
            parts.append("**The marks here were taken off.**" if not _alone(reply)
                         else "**cat took its own marks off.** A person's stay.")
        elif mark == "heat":
            way = "raised" if (note.heat or 0) > 0 else "lowered"
            parts.append(f"**Heat {way} by {abs(note.heat or 0)}** on {where}. {whose}; the reason is in the comment "
                         "this answers.")
        elif mark == "keep":
            parts.append(f"**Marked to keep:** {where} is not to go without attention. {whose}.")
        else:
            parts.append(f"**Marked to avoid:** {where} is given nothing, on purpose. {whose}; the reason is in "
                         "the comment this answers.")
    elif kind == "state-recorded":
        what = _KNOWN.get(str(getattr(reply.known, "value", reply.known)), "known not to be so")
        parts.append(f"**Recorded as {what}.** It is kept closed, and the ledger's search finds it.")
        if reply.provisional:
            parts.append("cat recorded it by itself, so it is provisional: a person confirms it with `/confirm`, or "
                         "withdraws it with `/withdraw`.")
        else:
            parts.append("`/withdraw` withdraws it, when it no longer holds.")
        parts += _came_from(reply, "It is about")
    elif kind == "procedure-started":
        parts.append(f"**This work is under the procedure `{reply.procedure}`.** Its checklist and the log of "
                     "what has happened are in the text above, which cat keeps. It holds status only: nothing "
                     "of a person's identity goes here.")
    elif kind == "procedure-updated":
        parts.append("**This record was changed.** The text above is how it now stands.")
    elif kind == "repository-made" and reply.made is not None:
        made = reply.made
        kept = ", ".join(f"`{one}`" for one in (made.files or [])[:12]) or "nothing but its README"
        parts.append(f"**A repository was made:** [{made.repository}](https://github.com/{made.repository}). "
                     f"It holds {kept}. The blackboard wrote it; no agent can.")
    elif kind == "synthesis-recorded":
        parts.append("**Recorded: what several records found, joined.** It is kept closed, and the ledger's search "
                     "finds it. It is cat's reading; what it rests on is in the records it joins.")
        parts += _came_from(reply, "It joins")
    elif kind == "commentary-recorded":
        said = reply.commentary
        counted = [f"{len(said.points or [])} point(s) of interest" if said is not None and said.points else "",
                   f"{len(said.relevance or [])} note(s) of what else bears on it"
                   if said is not None and said.relevance else ""]
        parts.append("**A reading of this record is in its account above.** It is cat's, and is marked as cat's "
                     "there; the rest of the account is rendered from this record's own acts."
                     + ("" if not any(counted) else " It carries " + ", ".join(one for one in counted if one) + "."))
    elif kind == "stretch-opened":
        parts.append("**The record of this stretch was opened.**")
    elif kind == "decision-recorded":
        parts.append(f"**Decision recorded** for cycle {reply.cycle}.")
    elif kind == "line-chosen":
        parts.append(f"**cat gave this line of work its attention in cycle {reply.cycle}** of a stretch of "
                     "autonomous mode. Its reason is in this record's account above, marked as cat's.")
    elif kind == "state-confirmed":
        parts.append("**Confirmed.** A person stands behind this record; it is no longer provisional.")
    elif kind == "state-withdrawn":
        parts.append("**Withdrawn.** This record no longer holds.")
    elif kind == "launch-recorded" and reply.pin is None:
        again = " The blackboard is starting it again by itself, once." if reply.automatic else ""
        parts.append(f"**Launch recorded** for run {run}. The runner is being started.{again}")
        if reply.resources_version:
            parts.append(f"cat started this run by itself, within RESOURCES as read at commit "
                         f"`{reply.resources_version[:7]}` of `lab-intent`.")
    elif kind == "launch-recorded":
        parts.append(f"**Run {run} was handed to its runtime.**")
        parts.append(_references(reply.pin))
    elif kind == "run-started":
        parts.append(f"**Run {run} has reported that it started.**")
    elif kind == "result-accepted" and reply.removed:
        parts.append(f"**Run {run} is done: its result was accepted.**")
        parts.append("What the result said was later removed from this record, on a person's confirmation.")
    elif kind == "result-accepted":
        parts.append(f"**Run {run} is done: its result was accepted.**")
        if summary:
            parts.append("The run's own summary:\n\n" + _quoted(summary))
        if acceptance is not None:
            names = ", ".join(f"`{c.name}`" for c in acceptance.checks if c.passed)
            parts.append(f"Checked and passed: {names}.")
        if reply.outside_job is not None:
            parts.append(_outside(reply.outside_job))
        if reply.pin is not None:
            parts.append(_references(reply.pin))
    elif kind == "result-sent-back":
        parts.append(f"**The result of run {run} was sent back.** The runner may answer once.")
        parts.append(_checks(reply.failed_checks))
    elif kind in ("result-rejected", "run-ended-without-result"):
        outcome = reply.outcome or "failed"
        parts.append(f"**Run {run} ended: `{outcome}`.**")
        if reply.cause:
            parts.append(f"Cause: `{reply.cause}`. {causes.SENTENCES[reply.cause]}")
        if reply.cause in causes.OF_ITS_TESTS and reply.run_id:
            parts.append(f"What the run tried, and what it says would be needed, is in `runs/{reply.run_id}/result.yaml` "
                         "of the request's repository, with the product as it stands and its tests.")
            if reply.pin is not None:
                parts.append(_references(reply.pin))
        if reply.outside_job is not None:
            parts.append(_outside(reply.outside_job))
        parts.append(_checks(reply.failed_checks))
        if reply.incident is not None:
            parts.append(f"The result is contained: it is not to be relayed, published, or quoted. "
                         f"Incident #{reply.incident.issue}: a person answers there, with `/remove` or `/dismiss`.")
    elif reply.mode is not None and reply.enacted:
        now = str(getattr(reply.mode, "value", reply.mode))
        why = str(getattr(reply.meeting_reason, "value", reply.meeting_reason) or "")
        head = {
            "mode-opened": "**This issue was opened to hold the mode.**",
            "mode-set": f"**The mode was set to `{now}`.**",
            "meeting-called": "**A meeting is called.**" + (f" cat called it: {_REASONS.get(why, why)}." if why else ""),
            "report-requested": "**A status report was asked for.** cat is told; nothing stops.",
            "report-recorded": "**cat's report is recorded.**",
            "meeting-cleared": "**The meeting's report is cleared.** cat may start work by itself again.",
            "mode-unchanged": "**Nothing was changed.** What was asked changes nothing as the mode stands.",
        }.get(kind, f"**{kind}.**")
        parts.append(head)
        parts.append(f"Mode: `{now}`. {_MODES.get(now, '')}")
        if reply.stretch is not None:
            parts.append(f"A stretch begins. cat's decisions in it are recorded at #{reply.stretch}.")
        if reply.resources_version:
            parts.append(f"What cat may start by itself is what RESOURCES grants; it was read at commit "
                         f"`{reply.resources_version[:7]}` of `lab-intent`, and is read again at each run cat starts.")
    elif kind == "run-cancelled":
        if reply.run_id and reply.outcome:
            parts.append(f"**Stopped.** Run {run} was cancelled.")
        else:
            parts.append("**Withdrawn.** Nothing had been launched.")
    elif kind == "no-change":
        parts.append("**Nothing was changed.** Nothing is in progress for this request.")
    else:
        parts.append(f"**{kind}.**")

    if reply.reading is not None and kind != "question-asked":
        parts.append(_read_as(reply.reading))
    if reply.state and reply.enacted:
        parts.append(f"State: `{reply.state}`.")
    return "\n\n".join(part for part in parts if part)


def compose(reply: model.Reply, **quoted: object) -> str:
    """A whole reply: the readable part, then the marker."""
    return text(reply, **quoted) + "\n\n" + markers.encode(markers.REPLY, reply)  # type: ignore[arg-type]
