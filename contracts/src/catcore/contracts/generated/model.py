from __future__ import annotations

import re
import sys
from datetime import (
    date,
    datetime,
    time
)
from decimal import Decimal
from enum import Enum
from typing import (
    Any,
    ClassVar,
    Literal,
    Optional,
    Union
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer
)


metamodel_version = "1.12.0"
version = "None"


class ConfiguredBaseModel(BaseModel):
    model_config = ConfigDict(
        serialize_by_alias = True,
        validate_by_name = True,
        validate_assignment = True,
        validate_default = True,
        extra = "forbid",
        arbitrary_types_allowed = True,
        use_enum_values = True,
        strict = False,
    )





class LinkMLMeta(RootModel):
    root: dict[str, Any] = {}
    model_config = ConfigDict(frozen=True)

    def __getattr__(self, key:str):
        return getattr(self.root, key)

    def __getitem__(self, key:str):
        return self.root[key]

    def __setitem__(self, key:str, value):
        self.root[key] = value

    def __contains__(self, key:str) -> bool:
        return key in self.root


linkml_meta = LinkMLMeta({'default_prefix': 'cat',
     'default_range': 'string',
     'description': 'Every structure that crosses a surface of the CAT System. '
                    'People, cat, the\n'
                    'blackboard, and runners exchange these and nothing else.\n'
                    '\n'
                    "A structure that stands alone (a file in a request's "
                    'repository, or the\n'
                    'marker of a comment on the ledger) names its class in `kind` '
                    'and the\n'
                    'version of these contracts in `contract_version`.\n'
                    '\n'
                    'Generated from this file: the Pydantic classes and the JSON '
                    'Schema in\n'
                    '`src/catcore/contracts/generated/`. Run `make gen` after a '
                    'change.\n'
                    '\n'
                    'Every pattern ends `(?!\\n)$`: in Python `$` alone also '
                    'matches before a\n'
                    'trailing newline, and an id with one would pass.\n'
                    '\n'
                    'A slot annotated `written_by: runner` holds text a runner '
                    'wrote. Nothing\n'
                    'shows such text as its own words: it is quoted and marked.\n',
     'id': 'https://berkeleybop.github.io/cat-core/contracts',
     'imports': ['linkml:types'],
     'license': 'https://spdx.org/licenses/BSD-3-Clause',
     'name': 'cat_core',
     'prefixes': {'cat': {'prefix_prefix': 'cat',
                          'prefix_reference': 'https://berkeleybop.github.io/cat-core/contracts/'},
                  'dcterms': {'prefix_prefix': 'dcterms',
                              'prefix_reference': 'http://purl.org/dc/terms/'},
                  'linkml': {'prefix_prefix': 'linkml',
                             'prefix_reference': 'https://w3id.org/linkml/'},
                  'oa': {'prefix_prefix': 'oa',
                         'prefix_reference': 'http://www.w3.org/ns/oa#'}},
     'source_file': 'schema/cat_core.yaml',
     'title': 'CAT System contracts'} )

class ActorClass(str, Enum):
    """
    Who asked, as code reads it from the account.
    """
    person = "person"
    cat = "cat"
    runner = "runner"
    blackboard = "blackboard"
    other_agent = "other-agent"


class Outcome(str, Enum):
    """
    How a run ended. Set by the blackboard alone. `failed` carries a cause.
    """
    done = "done"
    """
    The run returned a Result that passed the basic checks.
    """
    failed = "failed"
    """
    The run ended without an accepted Result; see FailureCause.
    """
    cancelled = "cancelled"
    """
    A person, or cat, stopped it, or the request was withdrawn.
    """
    timed_out = "timed-out"
    """
    The run reached its time limit.
    """


class FailureCause(str, Enum):
    """
    Why a run is `failed`. One fixed list. The first twelve a runner can report about itself, each with a process exit code; the rest only the blackboard can find.
    """
    no_output = "no-output"
    """
    The agent ended without writing a result.
    """
    model_timeout = "model-timeout"
    """
    The model service did not answer a request in time.
    """
    rate_limit = "rate-limit"
    """
    The model service refused requests as over its rate limit.
    """
    service_error = "service-error"
    """
    The model service returned an error or could not be reached.
    """
    quota = "quota"
    """
    The model service refused requests because its quota is used up.
    """
    setup = "setup"
    """
    The agent could not be started (a missing package or setting).
    """
    step_limit = "step-limit"
    """
    The agent used all the steps it is allowed without finishing.
    """
    outside_job_failed = "outside-job-failed"
    """
    The outside service's job ended without a result.
    """
    outside_job_still_out = "outside-job-still-out"
    """
    The outside service had not finished the job when the run's time was up. Nothing failed: the job is still at the service, and a run that is started again asks after it and returns what it made.
    """
    tests_not_passed = "tests-not-passed"
    """
    The product a run built does not pass its tests. The run's failure report says which, and the blackboard ran them again and found the same.
    """
    tests_unsound = "tests-unsound"
    """
    A test of the product could not pass for any product that does what the Brief asks: the test itself is wrong. The builder said so, and a reading that is not the builder's agreed. A run that is started again has tests written afresh.
    """
    no_pages_read = "no-pages-read"
    """
    A class that reads only what it is given could read none of the pages its Brief named, and had nothing else to read. The Result says of each reference why it could not be read. Running it again reads the same addresses, so the blackboard does not: the Brief needs references the run can read.
    """
    unknown = "unknown"
    """
    The run recorded an error that is not on this list.
    """
    did_not_start = "did-not-start"
    """
    The launch was recorded and the runner never reported.
    """
    killed = "killed"
    """
    The runner was ended from outside before it finished.
    """
    result_rejected = "result-rejected"
    """
    The Result failed a basic check, and again after it was sent back.
    """
    contained = "contained"
    """
    The Result matched at the hazard checkpoint.
    """
    not_recorded = "not-recorded"
    """
    The run ended and nothing records why.
    """
    as_corrected = "as-corrected"
    """
    A person corrected the outcome to failed; the correction gives the reason.
    """


class Verdict(str, Enum):
    """
    What the blackboard decided about a pushed Result.
    """
    accepted = "accepted"
    sent_back = "sent-back"
    """
    Failed checks are named; the runner may answer once.
    """
    rejected = "rejected"


class MarkKind(str, Enum):
    """
    A mark on a record, or on the line of work that descends from it. Heat moves the weight a line carries when attention is divided; keep and avoid are decisions about it.
    """
    heat = "heat"
    """
    Raise or lower the line's heat by a number, with the reason.
    """
    keep = "keep"
    """
    It must not go without attention.
    """
    avoid = "avoid"
    """
    Give it nothing, on purpose, with the reason.
    """
    clear = "clear"
    """
    Take the marks off.
    """


class KnownKind(str, Enum):
    """
    What a group knows not to be so, across runs. Four states that are not to be confused.
    """
    refuted = "refuted"
    """
    A claim was tested and found false.
    """
    attempted = "attempted"
    """
    A line of work was tried.
    """
    avoid = "avoid"
    """
    Judged not worth pursuing now.
    """
    unknown = "unknown"
    """
    Looked for and not found.
    """


class Standing(str, Enum):
    """
    What a person says of a record of what is known not to be so.
    """
    confirmed = "confirmed"
    """
    A person stands behind it; it is no longer provisional.
    """
    withdrawn = "withdrawn"
    """
    It no longer holds - it was wrong, or what it depended on changed.
    """


class ModeState(str, Enum):
    """
    The mode of an installation: one state for the whole of it. Event-driven handling is always on; in autonomous mode cat also starts work by itself. A meeting suspends only what cat starts by itself.
    """
    event_driven = "event-driven"
    """
    cat acts for a person who asked, and never by itself.
    """
    autonomous = "autonomous"
    """
    cat also starts work by itself, within RESOURCES.
    """
    meeting = "meeting"
    """
    A meeting was called: cat starts nothing more by itself, and the runs that are out are waited for.
    """
    awaiting_clearance = "awaiting-clearance"
    """
    The meeting's report is recorded. cat starts nothing by itself until a person clears it.
    """


class TaskKind(str, Enum):
    """
    What a task waits for.
    """
    time = "time"
    """
    A time. When it has passed, cat says the message.
    """
    person_record = "person-record"
    """
    The next new record of the ledger naming a person. When one is filed, cat says the message.
    """


class Support(str, Enum):
    """
    What a small model made of a quotation against its claim.
    """
    supports = "supports"
    """
    The quotation bears out the claim.
    """
    does_not_support = "does-not-support"
    """
    The quotation is in its source and does not bear out the claim. The only one of the three that fails a check.
    """
    cannot_tell = "cannot-tell"
    """
    The model could not say. The receipt stands: an uncertain reading must not stop work.
    """


class ReportKind(str, Enum):
    """
    The kinds of report cat writes.
    """
    status = "status"
    """
    Where the work stands. It stops nothing and asks for nothing.
    """
    meeting_call = "meeting-call"
    """
    No longer written as a report. cat calling a meeting is cat's own state and is said in the group's channel, not filed.
    """
    meeting = "meeting"
    """
    The report that ends a stretch, after which cat starts nothing by itself until a person tells it to carry on.
    """


class MeetingReason(str, Enum):
    """
    Why cat called a meeting by itself.
    """
    a_period = "a-period"
    """
    The longest stretch RESOURCES allows has run.
    """
    all_lines_cold = "all-lines-cold"
    """
    No line of work is warm.
    """
    only_cats_own_lines_warm = "only-cats-own-lines-warm"
    """
    Every line a person started or marked is cold, and only cat's own are warm.
    """
    waiting_on_people = "waiting-on-people"
    """
    Every warm line a person started waits on that person's own go-ahead, which is not cat's to give. cat has nothing it may act on, and says so rather than waking to find the same thing.
    """
    overwhelmed = "overwhelmed"
    """
    More arrived than cat could take in.
    """
    nothing_to_take_up = "nothing-to-take-up"
    """
    Cycle after cycle decided there was nothing for cat to start or write. The lines may be warm and may be people's, so no other reason fires; what cat judged of them is that it has no move, and this is how that reaches a person instead of being said only in a cycle's own summary.
    """
    resources_nearly_spent = "resources-nearly-spent"
    """
    No longer given. An earlier release counted what cat had started per stretch, and reported when that was spent; the counts are now over a window that moves with the clock, where being out of room is a pause and not work that has wrapped. Records written before carry it.
    """
    a_failure_repeated = "a-failure-repeated"
    a_key_claim_refuted = "a-key-claim-refuted"
    intent_unclear = "intent-unclear"
    """
    The work reached a point the INTENT does not speak to.
    """


class RequestState(str, Enum):
    """
    The state of a request that can launch a run (the status label).
    """
    filed = "filed"
    briefed = "briefed"
    launching = "launching"
    running = "running"
    done = "done"
    failed = "failed"
    cancelled = "cancelled"
    timed_out = "timed-out"


class RunState(str, Enum):
    """
    A runner's own report of where it is.
    """
    running = "running"
    finished = "finished"
    failed = "failed"


class WebSearchProvider(str, Enum):
    tavily = "tavily"


class CloudProvider(str, Enum):
    azure = "azure"


class MachineUse(str, Enum):
    """
    What the workflow that handles run machines is asked to do.
    """
    create = "create"
    """
    Make the machine for one run, and start the run on it.
    """
    look = "look"
    """
    Look inside the machine of a run that went quiet.
    """
    delete = "delete"
    """
    Delete a run's machine, with its disk and its network interface.
    """
    list = "list"
    """
    List this installation's machines, for the sweep.
    """


class MachinePower(str, Enum):
    running = "running"
    stopped = "stopped"
    deallocated = "deallocated"
    unknown = "unknown"


class Runtime(str, Enum):
    actions_job = "actions-job"
    """
    A GitHub Actions job in the request's repository.
    """
    cloud_vm = "cloud-vm"
    external_service = "external-service"


class Latitude(str, Enum):
    """
    How much a Brief pins down.
    """
    open = "open"
    narrow = "narrow"
    fixed = "fixed"


class StatementLabel(str, Enum):
    finding = "finding"
    """
    A claim. It carries a receipt.
    """
    idea = "idea"
    """
    Unverified. It becomes a finding only with later support.
    """


class RepositoryKind(str, Enum):
    """
    What a repository asked for after a launch is for.
    """
    product = "product"
    """
    Something a run built, to be kept and read by people.
    """
    notes = "notes"
    """
    Working notes of a piece of work, which people may read.
    """


class SpendingState(str, Enum):
    """
    Whether what cat starts by itself may spend. A service of the host that cat and the blackboard cannot write says which.
    """
    ok = "ok"
    """
    Spending is within what the installation allows.
    """
    stopped = "stopped"
    """
    Spending has reached what the installation allows. cat starts nothing by itself; what a person asks for goes on.
    """


class ClaimVerdict(str, Enum):
    """
    How a claim came out of an Antagonist's attempt to break it. The Antagonist can be wrong: a person reads a sample.
    """
    supported = "supported"
    """
    Its source says what the claim says, and nothing found speaks against it.
    """
    refuted = "refuted"
    """
    Its source does not say it, or something found speaks against it.
    """
    set_aside = "set-aside"
    """
    It could not be tested - the source could not be read again, or the claim is not one that can be.
    """


class SourceStanding(str, Enum):
    """
    Who vouches for a source (the four levels of the knowledge framing).
    """
    knowledge_base = "knowledge-base"
    corpus = "corpus"
    preferred = "preferred"
    open_web = "open-web"
    given = "given"
    """
    A person gave it with the request. They vouch for working from it, not for what it says. It is on none of the four levels.
    """


class ArtifactKind(str, Enum):
    """
    What a file a run returns is. Without it, data a run extracted rides along as an unexamined artifact or is flattened into prose, and nothing tells a reader which files are worth naming as the input of a later request.
    """
    data = "data"
    """
    A dataset, or a table derived from one, kept so that a later request can name it in its `files` and work on from there. It is not a finding and is not read as one.
    """
    document = "document"
    """
    The document a reader reads, where the run returns one.
    """
    product = "product"
    """
    A file of something built, checked against its tests.
    """
    other = "other"


class FileRole(str, Enum):
    result = "result"
    manifest = "manifest"
    receipt = "receipt"
    source = "source"
    note = "note"
    log = "log"
    proof = "proof"
    deliverable = "deliverable"
    data = "data"
    brief = "brief"
    envelope = "envelope"
    kit = "kit"
    acceptance = "acceptance"
    other = "other"


class ConformanceReason(str, Enum):
    """
    The fixed reasons a conformance reading gives.
    """
    addresses_the_brief = "addresses-the-brief"
    empty = "empty"
    off_the_subject = "off-the-subject"
    contradicts_itself = "contradicts-itself"
    summary_disagrees_with_data = "summary-disagrees-with-data"
    tests_miss_what_was_asked = "tests-miss-what-was-asked"
    """
    For a product returned with its tests: the Brief asks for something that no test checks.
    """


class ResultsAudience(str, Enum):
    public = "public"
    org = "org"


class ResultsDelivery(str, Enum):
    pages = "pages"
    files = "files"


class ModelProvider(str, Enum):
    azure_openai = "azure-openai"


class ModelApi(str, Enum):
    """
    Which of a provider's request forms a model is asked by.
    """
    chat_completions = "chat-completions"
    """
    The chat-completions request. What is asked where the settings name none.
    """
    responses = "responses"
    """
    The Responses request. Some deployments take tools by no other: they refuse a function tool on chat-completions.
    """


class Service(str, Enum):
    """
    Who wrote a log entry.
    """
    cat = "cat"
    blackboard = "blackboard"
    runner = "runner"


class PinPurpose(str, Enum):
    launch = "launch"
    acceptance = "acceptance"
    correction = "correction"
    failure_report = "failure-report"
    """
    A run's own report that what it built does not pass its tests, with the product as it stands: vouched for as what the run returned and the blackboard checked, not as a result.
    """


class Operation(str, Enum):
    """
    The operations of the blackboard's API (the plan's section 4.2).
    """
    submit_request = "submit_request"
    file_brief = "file_brief"
    approve_launch = "approve_launch"
    submit_result = "submit_result"
    cancel_run = "cancel_run"
    retry = "retry"
    report_hazard = "report_hazard"
    """
    Name an item as hazardous; it is contained and an incident opened.
    """
    remove_content = "remove_content"
    """
    A person confirms the removal of a contained item.
    """
    dismiss_incident = "dismiss_incident"
    """
    A person says a contained item is not hazardous.
    """
    record_assessment = "record_assessment"
    """
    Whether a result is right and worth anything, with the reason.
    """
    correct_outcome = "correct_outcome"
    """
    The blackboard's record of how a run ended is wrong; what it should say, and why.
    """
    record_answer = "record_answer"
    """
    A question that was answered, kept as a closed record.
    """
    give_files = "give_files"
    """
    Files given with a request after it was filed. The blackboard copies them into the request's repository and vouches for the copies.
    """
    start_procedure = "start_procedure"
    """
    Open the record of one piece of the group's business carried out under a procedure: a checklist of its steps, and a log of what has happened. cat's, for a person who asked.
    """
    update_procedure = "update_procedure"
    """
    Change such a record: a step done or undone, a step added, a line of the log, or the record closed. cat's.
    """
    request_repository = "request_repository"
    """
    Ask the blackboard for a repository: for a product, or for notes. A runner asks by a file in its own repository; cat asks on the record the repository is to belong to. No credential is returned.
    """
    record_synthesis = "record_synthesis"
    """
    A record that joins what several records found. cat's, by itself or for a person.
    """
    record_commentary = "record_commentary"
    """
    cat's reading of a record, which is its part of that record's account: why the work matters, which of its acts are the points of interest, and what else bears on it. cat's, or a person's.
    """
    record_decision = "record_decision"
    """
    No longer asked for. What cat decided in one cycle was filed on an issue the blackboard opened per stretch; a stretch is cat's own concept and has no record, so the cycle's facts stay with cat and the reason it chose a line is asked for with `record_choice`. Inputs written before carry it.
    """
    record_choice = "record_choice"
    """
    Why a cycle of autonomous mode gave a line of work its attention, in cat's own words, on the first record of that line. The blackboard places it in that record's account under cat's name. cat's alone.
    """
    set_mark = "set_mark"
    """
    Mark a record, or the line of work that descends from it - heat with its reason, keep, or avoid. A person's, or cat's own, which never replaces a person's.
    """
    record_state = "record_state"
    """
    Record what is known not to be so - refuted, attempted, to be avoided, or looked for and not found - with its evidence; or, on such a record, confirm or withdraw it.
    """
    set_mode = "set_mode"
    """
    No longer asked for. Whether cat starts work by itself is cat's own state: a person turns it on and off by telling cat so, and the group bounds it by what RESOURCES grants. Inputs written before carry it.
    """
    interrupt = "interrupt"
    """
    No longer asked for. A person asks cat for a meeting by telling cat so. Inputs written before carry it.
    """
    request_report = "request_report"
    """
    No longer asked for. A person asks cat for a report by telling cat so. Inputs written before carry it.
    """
    record_report = "record_report"
    """
    No longer asked for. A report is an artifact cat creates: cat opens an issue for it, with a `Report` record in its body. Inputs written before carry it.
    """
    clear_report = "clear_report"
    """
    No longer asked for. A person tells cat to carry on, with a go-ahead or a change of direction in their own words. Inputs written before carry it.
    """


class EventKind(str, Enum):
    """
    What the blackboard tells cat happened.
    """
    request_filed = "request-filed"
    brief_accepted = "brief-accepted"
    brief_refused = "brief-refused"
    run_started = "run-started"
    result_accepted = "result-accepted"
    result_rejected = "result-rejected"
    run_ended_without_result = "run-ended-without-result"
    run_cancelled = "run-cancelled"
    comment_by_person = "comment-by-person"
    repair_made = "repair-made"
    launch_recorded = "launch-recorded"
    """
    The launch is written down; the runner is being started.
    """
    result_sent_back = "result-sent-back"
    """
    A Result failed a check and the runner may answer once.
    """
    request_refused = "request-refused"
    """
    An input was refused; the reply names the failed checks.
    """
    no_change = "no-change"
    """
    An input that asked for what already holds.
    """
    incident_opened = "incident-opened"
    """
    An item was contained, and an incident opened for a person to answer.
    """
    incident_dismissed = "incident-dismissed"
    """
    A person said the item is not hazardous; containment was lifted.
    """
    removal_started = "removal-started"
    """
    A confirmed removal is rewriting a repository; the reply records which commit replaces which, so that it can be finished after a stop.
    """
    content_removed = "content-removed"
    """
    A person confirmed a removal; a stub says that something was removed.
    """
    incident_closed = "incident-closed"
    """
    What a removal left for a person is done.
    """
    assessment_recorded = "assessment-recorded"
    """
    A person's, or cat's, assessment of a result, or its withdrawal.
    """
    outcome_corrected = "outcome-corrected"
    """
    An outcome corrected after the fact, with who corrected it and why.
    """
    answer_recorded = "answer-recorded"
    """
    An answer kept as a closed record.
    """
    answer_superseded = "answer-superseded"
    """
    A newer answer record replaces this one.
    """
    question_asked = "question-asked"
    """
    A plain input could not be read as asking for one thing; the blackboard asks, and enacts nothing.
    """
    request_edited = "request-edited"
    """
    A request's text was edited after its Brief was accepted.
    """
    files_kept = "files-kept"
    """
    Files given with a request were copied into its repository.
    """
    part_filed = "part-filed"
    """
    A request was filed as a part of this one.
    """
    part_ended = "part-ended"
    """
    A part of this request ended; the reply says where each part stands.
    """
    launch_held = "launch-held"
    """
    A go-ahead for a part that comes after others: recorded, and enacted by the blackboard when those are done.
    """
    procedure_started = "procedure-started"
    """
    The record of a piece of work under a procedure was opened.
    """
    procedure_updated = "procedure-updated"
    """
    Such a record was changed - a step, a line of its log, or its closing.
    """
    repository_made = "repository-made"
    """
    A repository was made for a record, as its caller asked.
    """
    synthesis_recorded = "synthesis-recorded"
    """
    A record that joins what several records found was recorded.
    """
    commentary_recorded = "commentary-recorded"
    """
    cat's reading of a record was recorded, and placed in its account.
    """
    stretch_opened = "stretch-opened"
    """
    The record of a stretch of autonomous mode was opened.
    """
    decision_recorded = "decision-recorded"
    """
    cat's decision record for one cycle was recorded.
    """
    line_chosen = "line-chosen"
    """
    A cycle of autonomous mode gave a line of work its attention, and said why. It is written on the first record of that line, so that the reason stands in the account of the work it is about.
    """
    mark_set = "mark-set"
    """
    A record, or its line, was marked, or its marks were taken off.
    """
    state_recorded = "state-recorded"
    """
    What is known not to be so was recorded.
    """
    state_confirmed = "state-confirmed"
    """
    A person confirmed a record of what is known not to be so.
    """
    state_withdrawn = "state-withdrawn"
    """
    A record of what is known not to be so was withdrawn.
    """
    mode_opened = "mode-opened"
    """
    No longer written. The issue that held the installation's mode was opened. Replies written before carry it.
    """
    mode_set = "mode-set"
    """
    No longer written. Autonomous mode was turned on or off.
    """
    meeting_called = "meeting-called"
    """
    No longer written. A meeting was called.
    """
    report_requested = "report-requested"
    """
    No longer written. A person asked for a status report.
    """
    report_recorded = "report-recorded"
    """
    No longer written. cat recorded a report.
    """
    meeting_cleared = "meeting-cleared"
    """
    No longer written. A person cleared the meeting's report.
    """
    mode_unchanged = "mode-unchanged"
    """
    No longer written. What was asked of the mode changed nothing.
    """


class CredentialKind(str, Enum):
    """
    Where a credential is kept.
    """
    host_file = "host-file"
    """
    A file on the installation's host, readable by one service's user.
    """
    organization_secret = "organization-secret"
    """
    A secret of the organization on GitHub, given to a run's job by name.
    """


class MissingPart(str, Enum):
    """
    What a reading could not tell, named for the question the blackboard asks.
    """
    what_is_asked = "what-is-asked"
    which_run = "which-run"
    accepted_or_disputed = "accepted-or-disputed"
    which_outcome = "which-outcome"
    which_item = "which-item"


class AssessmentValue(str, Enum):
    """
    Whether a result is right and worth anything. The reason carries the rest.
    """
    accepted = "accepted"
    disputed = "disputed"


class ItemKind(str, Enum):
    """
    The kinds of thing an incident can be about.
    """
    issue = "issue"
    """
    An issue's title and body.
    """
    comment = "comment"
    result = "result"
    """
    What a run pushed, at one commit.
    """
    output = "output"
    """
    One of the blackboard's own outputs, changed over and over.
    """


class IncidentReason(str, Enum):
    hazard_check = "hazard-check"
    """
    A check at the blackboard's hazard checkpoint matched.
    """
    reported = "reported"
    """
    A person, or cat, reported the item.
    """
    repeated_change = "repeated-change"
    """
    An output of the blackboard was changed by hand again and again.
    """


class IncidentStatus(str, Enum):
    open = "open"
    """
    Contained, and waiting for a person.
    """
    dismissed = "dismissed"
    """
    A person said it is not hazardous.
    """
    removed = "removed"
    """
    A person confirmed the removal; steps are left for a person.
    """
    closed = "closed"
    """
    Removed, and nothing is left for a person.
    """


class RepairedOutput(str, Enum):
    """
    The outputs of the blackboard that a repair can put back.
    """
    status_label = "status-label"
    containment_label = "containment-label"
    kind_label = "kind-label"
    reply_edited = "reply-edited"
    """
    A reply edited by someone else; its own text was put back.
    """
    reply_deleted = "reply-deleted"
    """
    A reply deleted from the issue.
    """
    launch_pin = "launch-pin"
    """
    A launched run's pin, written again from the repository.
    """
    run_outcome = "run-outcome"
    """
    How a run ended, written again from the repository.
    """
    tag = "tag"
    """
    A deleted tag, made again.
    """
    pin_lost = "pin-lost"
    """
    A pinned commit that is gone; its references are marked as lost.
    """
    comment_collapsed = "comment-collapsed"
    """
    A contained comment that was shown again; it was collapsed again.
    """
    incident_reopened = "incident-reopened"
    """
    An incident closed before a person answered it.
    """
    looks_like_an_assessment = "looks-like-an-assessment"
    """
    A label put on by hand that reads as an assessment or a correction. It is not one; the blackboard says so once.
    """


class RemovalCleared(str, Enum):
    """
    What code cleared in a removal.
    """
    comment_deleted = "comment-deleted"
    issue_text_replaced = "issue-text-replaced"
    repository_history_rewritten = "repository-history-rewritten"
    tags_made_again = "tags-made-again"
    replies_posted_again = "replies-posted-again"
    workflow_logs_deleted = "workflow-logs-deleted"
    log_lines_cleared = "log-lines-cleared"
    kept_copies_removed = "kept-copies-removed"
    """
    The copies of the files it gave were taken out of the request's repository, with what each run that was given them returned.
    """


class RemovalLeft(str, Enum):
    """
    What a removal leaves for a person, because code cannot reach it.
    """
    issue_edit_history = "issue-edit-history"
    """
    The issue's earlier title and text stay in its history. Deleting the issue removes them; an organization's admin can, where the organization allows it.
    """
    old_commits = "old-commits"
    """
    The rewritten commits stay reachable by their ids until GitHub Support removes them on request.
    """
    notification_emails = "notification-emails"
    """
    The e-mail GitHub already sent to people watching the issue.
    """
    model_provider = "model-provider"
    """
    What a model provider retains of what it was sent.
    """
    given_files_elsewhere = "given-files-elsewhere"
    """
    Each file where the one who gave it had put it, and any copy given on to another request, such as a part of this one.
    """



class Record(ConfiguredBaseModel):
    """
    A structure that stands alone.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True,
         'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    kind: Literal["Record"] = Field(default="Record", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Actor(ConfiguredBaseModel):
    """
    Who asked for something. Code fills this in from the account.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    actor_class: ActorClass = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Actor']} })
    account: Optional[str] = Field(default=None, description="""The GitHub account that wrote the input.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Actor', 'BlackboardSettings', 'CatSettings']} })
    person: Optional[str] = Field(default=None, description="""The person named, when cat relays for them or when they have no GitHub account.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Actor']} })
    message: Optional[str] = Field(default=None, description="""A link to the person's own message, when cat relays it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Actor']} })


class IssueRef(ConfiguredBaseModel):
    """
    An issue on the ledger.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    repository: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef',
                       'GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'CoreRelease',
                       'Pin',
                       'Made',
                       'Kept',
                       'Ask']} })
    number: int = Field(default=..., ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef', 'PartNote']} })

    @field_validator('repository')
    def pattern_repository(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid repository format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid repository format: {v}"
            raise ValueError(err_msg)
        return v


class IntentRef(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    version: Optional[str] = Field(default=None, description="""The commit of `lab-intent` it was read at.""", json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'Procedure',
                       'HazardDirective',
                       'RunnerClassDefinition']} })


class FileRef(ConfiguredBaseModel):
    """
    A file named exactly, by where it is and what it contains.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'KitRef',
                       'RenderedKit',
                       'KitEntry',
                       'SourceRead',
                       'Artifact']} })
    sha256: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'SourceRead']} })

    @field_validator('sha256')
    def pattern_sha256(cls, v):
        pattern=re.compile(r"^[0-9a-f]{64}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid sha256 format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid sha256 format: {v}"
            raise ValueError(err_msg)
        return v


class GivenFile(ConfiguredBaseModel):
    """
    A file given with a request, named exactly by where the one who asks put it: a repository of the organization, a commit, a path, and what the file contains. The blackboard copies it into the request's repository as `request/<name>`.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., description="""The name the copy is kept under.""", json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    repository: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef',
                       'GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'CoreRelease',
                       'Pin',
                       'Made',
                       'Kept',
                       'Ask']} })
    commit: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'ReplayReport',
                       'Pin',
                       'Made',
                       'Kept',
                       'ItemRef']} })
    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'KitRef',
                       'RenderedKit',
                       'KitEntry',
                       'SourceRead',
                       'Artifact']} })
    sha256: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'SourceRead']} })
    origin: Optional[str] = Field(default=None, description="""Where the person had it: an address, or what it was (a file attached to a message).""", json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile', 'KeptFile']} })
    origin_version: Optional[str] = Field(default=None, description="""The version read there, when the place keeps versions.""", json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile', 'KeptFile']} })
    text_of: Optional[str] = Field(default=None, description="""The name of the given file this one is the text of, when it is a rendering made for reading.""", json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile', 'KeptFile']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('repository')
    def pattern_repository(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid repository format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid repository format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('commit')
    def pattern_commit(cls, v):
        pattern=re.compile(r"^[0-9a-f]{40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid commit format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid commit format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('sha256')
    def pattern_sha256(cls, v):
        pattern=re.compile(r"^[0-9a-f]{64}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid sha256 format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid sha256 format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('text_of')
    def pattern_text_of(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid text_of format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid text_of format: {v}"
            raise ValueError(err_msg)
        return v


class PartNote(ConfiguredBaseModel):
    """
    Where one part of a request stands, as of the reply that carries it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    number: int = Field(default=..., description="""The part's own number on the ledger.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef', 'PartNote']} })
    state: RequestState = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote', 'Spending', 'StatusRecord', 'Reply']} })
    run_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v


class KeptFile(ConfiguredBaseModel):
    """
    A given file as the blackboard keeps it in the request's repository.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'KitRef',
                       'RenderedKit',
                       'KitEntry',
                       'SourceRead',
                       'Artifact']} })
    sha256: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'SourceRead']} })
    bytes: int = Field(default=..., ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['KeptFile', 'ManifestEntry', 'Progress']} })
    origin: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile', 'KeptFile']} })
    origin_version: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile', 'KeptFile']} })
    text_of: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile', 'KeptFile']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('sha256')
    def pattern_sha256(cls, v):
        pattern=re.compile(r"^[0-9a-f]{64}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid sha256 format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid sha256 format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('text_of')
    def pattern_text_of(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid text_of format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid text_of format: {v}"
            raise ValueError(err_msg)
        return v


class ManifestEntry(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'KitRef',
                       'RenderedKit',
                       'KitEntry',
                       'SourceRead',
                       'Artifact']} })
    sha256: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'SourceRead']} })
    bytes: int = Field(default=..., ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['KeptFile', 'ManifestEntry', 'Progress']} })
    role: FileRole = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ManifestEntry']} })

    @field_validator('sha256')
    def pattern_sha256(cls, v):
        pattern=re.compile(r"^[0-9a-f]{64}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid sha256 format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid sha256 format: {v}"
            raise ValueError(err_msg)
        return v


class KitRef(ConfiguredBaseModel):
    """
    A kit named for a run: a directory of expertise in the form of a skill, in a repository the installation lists.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    repository: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef',
                       'GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'CoreRelease',
                       'Pin',
                       'Made',
                       'Kept',
                       'Ask']} })
    path: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'KitRef',
                       'RenderedKit',
                       'KitEntry',
                       'SourceRead',
                       'Artifact']} })
    commit: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'ReplayReport',
                       'Pin',
                       'Made',
                       'Kept',
                       'ItemRef']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('repository')
    def pattern_repository(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid repository format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid repository format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('commit')
    def pattern_commit(cls, v):
        pattern=re.compile(r"^[0-9a-f]{40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid commit format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid commit format: {v}"
            raise ValueError(err_msg)
        return v


class KitLeftOff(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    reason: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['KitLeftOff',
                       'Spending',
                       'Assessment',
                       'Correction',
                       'IncidentNote',
                       'Incident',
                       'Ask']} })


class RenderedKit(ConfiguredBaseModel):
    """
    A kit as the blackboard placed it in a request's repository for one run: where it came from, and each file with its checksum. A runner reads a kit only as this names it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    repository: Optional[str] = Field(default=None, description="""Where the kit is kept. Absent for a kit the blackboard writes itself.""", json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef',
                       'GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'CoreRelease',
                       'Pin',
                       'Made',
                       'Kept',
                       'Ask']} })
    commit: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'ReplayReport',
                       'Pin',
                       'Made',
                       'Kept',
                       'ItemRef']} })
    path: Optional[str] = Field(default=None, description="""The kit's directory in its repository.""", json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'KitRef',
                       'RenderedKit',
                       'KitEntry',
                       'SourceRead',
                       'Artifact']} })
    files: list[FileRef] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['RenderedKit',
                       'Progress',
                       'Request',
                       'Tests',
                       'Manifest',
                       'Pin',
                       'RepositoryAsked',
                       'Made',
                       'Kept',
                       'Ask']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('repository')
    def pattern_repository(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid repository format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid repository format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('commit')
    def pattern_commit(cls, v):
        pattern=re.compile(r"^[0-9a-f]{40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid commit format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid commit format: {v}"
            raise ValueError(err_msg)
        return v


class KitEntry(ConfiguredBaseModel):
    """
    One kit in a repository's index, as cat and people choose it by.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    description: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['KitEntry', 'Artifact', 'Procedure', 'RunnerClassDefinition']} })
    classes: Optional[list[str]] = Field(default=None, description="""The runner classes the kit is for. None named means any.""", json_schema_extra = { "linkml_meta": {'domain_of': ['KitEntry', 'Resources']} })
    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'KitRef',
                       'RenderedKit',
                       'KitEntry',
                       'SourceRead',
                       'Artifact']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v


class Limits(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    time_s: Optional[int] = Field(default=None, ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Limits']} })
    spend_usd: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Limits']} })
    may_read: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Limits']} })
    may_create: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Limits']} })


class RequiredReturn(ConfiguredBaseModel):
    """
    One thing a Brief requires back, and the check applied to it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    check: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['RequiredReturn']} })


class ResultsPolicy(ConfiguredBaseModel):
    """
    Who may see a run's results, and in what form they arrive.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    audience: ResultsAudience = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ResultsPolicy']} })
    delivery: ResultsDelivery = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ResultsPolicy']} })


class ReportPaths(ConfiguredBaseModel):
    """
    The fixed places a runner reports at, in its own repository.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    status_branch: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths']} })
    status: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths', 'IncidentNote']} })
    result: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths', 'Acceptance']} })
    manifest: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths']} })
    verdict: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths', 'Statement', 'Acceptance']} })


class Statement(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'Brief', 'Test', 'TestRun', 'Event', 'OutsideJob']} })
    label: StatementLabel = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Statement']} })
    text: str = Field(default=..., json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Statement']} })
    receipts: Optional[list[Receipt]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Statement']} })
    would_support: Optional[str] = Field(default=None, description="""For a candidate an Explorer proposes: what, if found, would count for it. With `would_refute`, it puts the candidate in a form that can be tested.""", json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Statement']} })
    would_refute: Optional[str] = Field(default=None, description="""For a candidate - what, if found, would count against it.""", json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Statement']} })
    about: Optional[ClaimRef] = Field(default=None, description="""For an Antagonist's verdict - the claim it is a verdict on.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'Running', 'Known']} })
    verdict: Optional[ClaimVerdict] = Field(default=None, description="""For an Antagonist's verdict - how the claim came out of the attempt to break it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths', 'Statement', 'Acceptance']} })
    ran: Optional[str] = Field(default=None, description="""For a verdict - what was done to test the claim, in a line.""", json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Statement', 'ReplayReport']} })


class ClaimRef(ConfiguredBaseModel):
    """
    One claim of another run's result.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    request: int = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ClaimRef',
                       'Brief',
                       'EarlierRuns',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope']} })
    run_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    statement: str = Field(default=..., description="""The claim's id in that result.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ClaimRef', 'SupportOfOne']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v


class SourceRead(ConfiguredBaseModel):
    """
    One thing a run read. Written by the fetch tool, not the model.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    reference: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt', 'Evidence', 'AnswerSource']} })
    path: Optional[str] = Field(default=None, description="""Where the text as read is kept, under the run's sources.""", json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'KitRef',
                       'RenderedKit',
                       'KitEntry',
                       'SourceRead',
                       'Artifact']} })
    sha256: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'SourceRead']} })
    read_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt']} })
    standing: Optional[SourceStanding] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt', 'Reply', 'AnswerSource', 'Ask']} })

    @field_validator('sha256')
    def pattern_sha256(cls, v):
        pattern=re.compile(r"^[0-9a-f]{64}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid sha256 format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid sha256 format: {v}"
            raise ValueError(err_msg)
        return v


class Spent(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    seconds: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Spent', 'TestRun']} })
    model_calls: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Spent']} })
    tokens_in: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Spent']} })
    tokens_out: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Spent']} })
    usd: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Spent']} })


class Artifact(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef',
                       'GivenFile',
                       'KeptFile',
                       'ManifestEntry',
                       'KitRef',
                       'RenderedKit',
                       'KitEntry',
                       'SourceRead',
                       'Artifact']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['KitEntry', 'Artifact', 'Procedure', 'RunnerClassDefinition']} })
    kind: Optional[ArtifactKind] = Field(default=None, description="""What the file is. Absent, it is read as `other`, which is what every artifact of a release before this one is.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })


class CouldNot(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    what: str = Field(default=..., json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['CouldNot']} })
    why: str = Field(default=..., json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['CouldNot',
                       'SupportOfOne',
                       'Lead',
                       'Commentary',
                       'MachineReport']} })


class CheckResult(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    passed: bool = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['CheckResult', 'TestRun']} })
    where: Optional[str] = Field(default=None, description="""The field or file the check failed at.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CheckResult']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9.:_/-]*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v


class Progress(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    files: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['RenderedKit',
                       'Progress',
                       'Request',
                       'Tests',
                       'Manifest',
                       'Pin',
                       'RepositoryAsked',
                       'Made',
                       'Kept',
                       'Ask']} })
    bytes: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['KeptFile', 'ManifestEntry', 'Progress']} })
    last_file_write_at: Optional[datetime ] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Progress']} })


class CoreRelease(ConfiguredBaseModel):
    """
    The release of cat-core an installation runs.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    owner: str = Field(default=..., description="""The account that holds cat-core. It changes once.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CoreRelease']} })
    repository: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef',
                       'GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'CoreRelease',
                       'Pin',
                       'Made',
                       'Kept',
                       'Ask']} })
    tag: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['CoreRelease', 'Pin']} })
    image_digest: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['CoreRelease', 'Result', 'LaunchEnvelope']} })

    @field_validator('owner')
    def pattern_owner(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid owner format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid owner format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('repository')
    def pattern_repository(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]{1,100}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid repository format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid repository format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('tag')
    def pattern_tag(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid tag format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid tag format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('image_digest')
    def pattern_image_digest(cls, v):
        pattern=re.compile(r"^sha256:[0-9a-f]{64}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid image_digest format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid image_digest format: {v}"
            raise ValueError(err_msg)
        return v


class PlainLimits(ConfiguredBaseModel):
    """
    Limits kept as plain settings until RESOURCES replaces them.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    runs_at_once: int = Field(default=..., ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits', 'Resources']} })
    run_time_s: int = Field(default=..., ge=60, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits', 'Resources']} })
    result_max_bytes: int = Field(default=..., ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits']} })
    given_max_bytes: Optional[int] = Field(default=None, description="""The most the files given with one request may hold together. A larger gift is refused unread.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits']} })
    answer_within_s: Optional[int] = Field(default=None, description="""An input not answered within this is found by the timer.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits']} })
    silent_after_s: Optional[int] = Field(default=None, description="""A run that reports nothing for this long is looked into.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits']} })


class ModelSettings(ConfiguredBaseModel):
    """
    The model an installation's blackboard and runners call. No key is here: the blackboard reads its own from a file on its host, and a runner's job is given the organization secret named below.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    provider: ModelProvider = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings', 'Cloud', 'WebSearch']} })
    endpoint: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings']} })
    deployment: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings']} })
    small: Optional[str] = Field(default=None, description="""A cheaper deployment, for the checks that do not need the model that does the work: whether a receipt's quotation bears out its claim. Absent where the installation has none, and that check is then not made.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings']} })
    embeddings: Optional[str] = Field(default=None, description="""The deployment that turns text into a vector, for cat's index of the records. Absent where the installation has none, and cat then searches the ledger by its words alone.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings']} })
    api_version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings']} })
    api: Optional[ModelApi] = Field(default=None, description="""The request form this model is asked by. Left out, it is chat-completions. A deployment that takes tools only by the Responses request names `responses` here, with an `api_version` that serves it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings']} })
    key_secret: str = Field(default=..., description="""The organization secret that holds the key for runners' jobs.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings', 'WebSearch', 'OutsideService']} })

    @field_validator('endpoint')
    def pattern_endpoint(cls, v):
        pattern=re.compile(r"^https://[A-Za-z0-9.-]{1,253}/?(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid endpoint format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid endpoint format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('deployment')
    def pattern_deployment(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid deployment format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid deployment format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('small')
    def pattern_small(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid small format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid small format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('embeddings')
    def pattern_embeddings(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid embeddings format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid embeddings format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('api_version')
    def pattern_api_version(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,31}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid api_version format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid api_version format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('key_secret')
    def pattern_key_secret(cls, v):
        pattern=re.compile(r"^[A-Z][A-Z0-9_]{0,63}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid key_secret format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid key_secret format: {v}"
            raise ValueError(err_msg)
        return v


class Host(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    address: str = Field(default=..., description="""The name webhooks are sent to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Host', 'ServiceAt', 'OutsideService']} })
    webhook_path: str = Field(default=..., description="""Two steps, so that the service has a prefix of its own on a host it shares: /blackboard/webhook.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Host']} })

    @field_validator('address')
    def pattern_address(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]{0,252}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid address format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid address format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('webhook_path')
    def pattern_webhook_path(cls, v):
        pattern=re.compile(r"^/[a-z0-9-]{1,40}/[a-z0-9-]{1,40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid webhook_path format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid webhook_path format: {v}"
            raise ValueError(err_msg)
        return v


class Request(Record):
    """
    What a person, or another agent, asks for.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Request']} })
    ask: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Request']} })
    asker: Actor = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Request']} })
    intent: Optional[IntentRef] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Request', 'Brief', 'Event']} })
    files: Optional[list[GivenFile]] = Field(default=None, description="""What was given with the request: a document to carry out, and what belongs with it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RenderedKit',
                       'Progress',
                       'Request',
                       'Tests',
                       'Manifest',
                       'Pin',
                       'RepositoryAsked',
                       'Made',
                       'Kept',
                       'Ask']} })
    part_of: Optional[IssueRef] = Field(default=None, description="""The request this one is a part of: a piece of work that takes several runs is one request, and each run's work is a request of its own that names it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Request']} })
    after: Optional[list[int]] = Field(default=None, description="""For a part: the parts of the same request it comes after, by number. It is launched only when each is done, and is then given what each returned.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Request', 'Task']} })
    issue: Optional[IssueRef] = Field(default=None, description="""Where it is on the ledger, once filed.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Request', 'IncidentNote']} })
    kind: Literal["Request"] = Field(default="Request", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Brief(Record):
    """
    What one runner is asked to do. It is complete in itself: a runner reads nothing else.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'Brief', 'Test', 'TestRun', 'Event', 'OutsideJob']} })
    request: IssueRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ClaimRef',
                       'Brief',
                       'EarlierRuns',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope']} })
    task: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'ProcedureStep', 'RunningStep']} })
    context: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief']} })
    intent: Optional[IntentRef] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Request', 'Brief', 'Event']} })
    runner_class: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Result', 'LaunchEnvelope']} })
    latitude: Latitude = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief']} })
    kits: Optional[list[KitRef]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Result', 'KitIndex', 'LaunchEnvelope']} })
    kits_left_off: Optional[list[KitLeftOff]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief']} })
    claims: Optional[list[ClaimRef]] = Field(default=None, description="""For a class that takes up the claims of the results it is given (an Antagonist): which of them, when the Brief is for some and not all. Absent, the run takes the first of them its class allows, which is what a Brief asking for later ones silently got until 2026-12-14.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Brief']} })
    descends_from: Optional[list[IssueRef]] = Field(default=None, description="""The records it descends from. Filled in by code.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Reply']} })
    limits: Optional[Limits] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'LaunchEnvelope', 'Settings']} })
    required_returns: Optional[list[RequiredReturn]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief']} })
    written_by: Actor = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Commentary']} })
    kind: Literal["Brief"] = Field(default="Brief", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Receipt(ConfiguredBaseModel):
    """
    The evidence behind one claim: the source, the exact text quoted from it, and when it was read.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    claim: str = Field(default=..., json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Receipt', 'Known']} })
    reference: str = Field(default=..., description="""The source, as an address or an identifier.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt', 'Evidence', 'AnswerSource'],
         'slot_uri': 'dcterms:references'} })
    quote: str = Field(default=..., description="""The exact text, as it stands in the source as read.""", json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Receipt', 'Evidence'],
         'slot_uri': 'oa:exact'} })
    read_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt']} })
    source: Optional[FileRef] = Field(default=None, description="""The text as read, kept in the run's sources.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Receipt',
                       'Interpretation',
                       'Assessment',
                       'Commentary',
                       'Correction']} })
    standing: SourceStanding = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt', 'Reply', 'AnswerSource', 'Ask']} })
    searched: Optional[str] = Field(default=None, description="""For a negative finding, what was searched.""", json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Receipt']} })


class FailureReport(ConfiguredBaseModel):
    """
    A runner's own account of why it could not finish. The fixed fields are code's; the text fields are the runner's.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    cause: FailureCause = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport', 'Acceptance', 'Reply', 'EarlierRun']} })
    exit_code: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport']} })
    error_class: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport']} })
    http_status: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport']} })
    failed_after_s: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport']} })
    attempted: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['FailureReport']} })
    stopped_at: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['FailureReport']} })
    evidence: Optional[str] = Field(default=None, description="""In a form that can be run again.""", json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['FailureReport', 'Known']} })
    needed_to_finish: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['FailureReport']} })
    met_hazardous_material: Optional[bool] = Field(default=None, description="""The runner met material the hazard directive names.""", json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport']} })

    @field_validator('error_class')
    def pattern_error_class(cls, v):
        pattern=re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid error_class format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid error_class format: {v}"
            raise ValueError(err_msg)
        return v


class Result(Record):
    """
    What a runner returns. The outcome is not here; the blackboard sets it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    brief: FileRef = Field(default=..., description="""The Brief it answers, as placed in its repository at launch.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Tests', 'Ask', 'LaunchEnvelope']} })
    runner_class: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Result', 'LaunchEnvelope']} })
    engine: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'LaunchEnvelope', 'RunnerClassDefinition']} })
    image_digest: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['CoreRelease', 'Result', 'LaunchEnvelope']} })
    kits: Optional[list[KitRef]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Result', 'KitIndex', 'LaunchEnvelope']} })
    summary: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Result', 'Decision']} })
    statements: Optional[list[Statement]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    artifacts: Optional[list[Artifact]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    outside_job: Optional[OutsideJob] = Field(default=None, description="""The job at an outside service that the run's work was done as.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'StatusRecord', 'Reply', 'EarlierRun']} })
    deliverable: Optional[FileRef] = Field(default=None, description="""The document the run returns, when what it returns is a document: one file of text among the run's files. It is read at the hazard checkpoint and by the conformance reading, as statements are.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    could_not: Optional[list[CouldNot]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    read: Optional[list[SourceRead]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Decision']} })
    spent: Optional[Spent] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    validation_attempts: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    failure: Optional[FailureReport] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    tests: Optional[FileRef] = Field(default=None, description="""For a run that builds something: its acceptance tests, as the run pushed them before the building began. The product is the files under `product/` in the run's directory.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Tests', 'ReplayReport']} })
    tested: Optional[list[TestRun]] = Field(default=None, description="""How each test ended when the run last ran it. The blackboard has the tests run again and goes by that.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    picture: Optional[FileRef] = Field(default=None, description="""For a product that is a page: a picture of the page as a browser shows it when it is opened, taken by the harness, under `looks/` in the run's directory. For people to see; nothing is decided from it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    kind: Literal["Result"] = Field(default="Result", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('image_digest')
    def pattern_image_digest(cls, v):
        pattern=re.compile(r"^sha256:[0-9a-f]{64}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid image_digest format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid image_digest format: {v}"
            raise ValueError(err_msg)
        return v


class Test(ConfiguredBaseModel):
    """
    One acceptance test of a product: a command, run in the product's directory, and the exit it must end with.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'Brief', 'Test', 'TestRun', 'Event', 'OutsideJob']} })
    checks: str = Field(default=..., description="""What the Brief asks for that this test checks, in a sentence.""", json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Test', 'Acceptance', 'IncidentNote', 'Incident', 'Removal']} })
    covers: Optional[list[str]] = Field(default=None, description="""The Brief's required returns this test checks, by name.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Test']} })
    command: str = Field(default=..., description="""One line for a POSIX shell, run in the product's directory.""", json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Test']} })
    expect_exit: Optional[int] = Field(default=None, description="""The exit the command must end with; 0 when absent.""", ge=0, le=255, json_schema_extra = { "linkml_meta": {'domain_of': ['Test']} })
    timeout_s: Optional[int] = Field(default=None, ge=1, le=600, json_schema_extra = { "linkml_meta": {'domain_of': ['Test']} })

    @field_validator('id')
    def pattern_id(cls, v):
        pattern=re.compile(r"^t[0-9]{1,3}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid id format: {v}"
            raise ValueError(err_msg)
        return v


class Tests(Record):
    """
    The acceptance tests of a run that builds something. They are written from the Brief before any building, by a step that sees nothing of what is built, and are not changed afterwards. The builder runs them; the blackboard has them run again before it accepts the Result.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    brief: FileRef = Field(default=..., description="""The Brief they were written from.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Tests', 'Ask', 'LaunchEnvelope']} })
    tests: list[Test] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Tests', 'ReplayReport']} })
    files: Optional[list[FileRef]] = Field(default=None, description="""The files the tests' commands use, kept under `tests/files/` in the run's directory. They are placed in `acceptance/` in the product's directory before the tests are run.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RenderedKit',
                       'Progress',
                       'Request',
                       'Tests',
                       'Manifest',
                       'Pin',
                       'RepositoryAsked',
                       'Made',
                       'Kept',
                       'Ask']} })
    model: Optional[str] = Field(default=None, description="""The model that wrote them.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Tests',
                       'ConformanceReading',
                       'SupportReading',
                       'Interpretation',
                       'CatSettings',
                       'Settings']} })
    prompt_version: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Tests',
                       'ConformanceReading',
                       'SupportReading',
                       'Interpretation']} })
    kind: Literal["Tests"] = Field(default="Tests", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v


class TestRun(ConfiguredBaseModel):
    """
    How one test ended when it was run. Fixed fields only: nothing a test printed is carried.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'Brief', 'Test', 'TestRun', 'Event', 'OutsideJob']} })
    passed: bool = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['CheckResult', 'TestRun']} })
    exit: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['TestRun']} })
    timed_out: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['TestRun']} })
    seconds: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Spent', 'TestRun']} })

    @field_validator('id')
    def pattern_id(cls, v):
        pattern=re.compile(r"^t[0-9]{1,3}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid id format: {v}"
            raise ValueError(err_msg)
        return v


class ReplayReport(Record):
    """
    What running a product's tests again found, left as a file for the blackboard to read when the job that ran them has ended. Fixed fields only: nothing the product or a test printed is carried as text.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    commit: str = Field(default=..., description="""The commit of the run's repository whose product and tests were run.""", json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'ReplayReport',
                       'Pin',
                       'Made',
                       'Kept',
                       'ItemRef']} })
    tests: FileRef = Field(default=..., description="""The tests' file, as it was run.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Tests', 'ReplayReport']} })
    prepared: bool = Field(default=..., description="""The product and its tests could be laid out, and the packages the product names could be installed.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ReplayReport']} })
    ran: Optional[list[TestRun]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'ReplayReport']} })
    kind: Literal["ReplayReport"] = Field(default="ReplayReport", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('commit')
    def pattern_commit(cls, v):
        pattern=re.compile(r"^[0-9a-f]{40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid commit format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid commit format: {v}"
            raise ValueError(err_msg)
        return v


class Manifest(Record):
    """
    Every file a run left, so that nothing it produced is unreachable.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    files: list[ManifestEntry] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['RenderedKit',
                       'Progress',
                       'Request',
                       'Tests',
                       'Manifest',
                       'Pin',
                       'RepositoryAsked',
                       'Made',
                       'Kept',
                       'Ask']} })
    kind: Literal["Manifest"] = Field(default="Manifest", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v


class ConformanceReading(ConfiguredBaseModel):
    """
    A model's reading of whether a Result addresses its Brief. It names the model, the prompt, fixed reasons, and the passages relied on.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    passes: bool = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ConformanceReading']} })
    reasons: list[ConformanceReason] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ConformanceReading']} })
    passages: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['ConformanceReading']} })
    model: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Tests',
                       'ConformanceReading',
                       'SupportReading',
                       'Interpretation',
                       'CatSettings',
                       'Settings']} })
    prompt_version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Tests',
                       'ConformanceReading',
                       'SupportReading',
                       'Interpretation']} })


class SupportReading(ConfiguredBaseModel):
    """
    A small model's reading of whether each receipt's quotation actually supports the claim it was given for.
    The deterministic check asks only whether the quotation is in its source as fetched. It cannot catch a real quotation that does not support the claim, which is what this tier is for (the design's section on receipts). Only a quotation the model says plainly does not support its claim fails a check: a model that cannot tell leaves the receipt as it stands, because an uncertain reading must not stop work.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    judged: Optional[list[SupportOfOne]] = Field(default=None, description="""One reading per receipt judged.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SupportReading']} })
    model: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Tests',
                       'ConformanceReading',
                       'SupportReading',
                       'Interpretation',
                       'CatSettings',
                       'Settings']} })
    prompt_version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Tests',
                       'ConformanceReading',
                       'SupportReading',
                       'Interpretation']} })


class SupportOfOne(ConfiguredBaseModel):
    """
    What the model made of one receipt.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    statement: str = Field(default=..., description="""The statement whose receipt this is, by its id in the Result.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ClaimRef', 'SupportOfOne']} })
    at: int = Field(default=..., description="""Which receipt of that statement, counted from nought.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SupportOfOne', 'Assessment', 'Commentary', 'Correction']} })
    support: Support = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SupportOfOne', 'Acceptance']} })
    why: Optional[str] = Field(default=None, description="""The model's reason, in a line. Shown to a person, never acted on.""", json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['CouldNot',
                       'SupportOfOne',
                       'Lead',
                       'Commentary',
                       'MachineReport']} })


class Acceptance(Record):
    """
    The blackboard's verdict on a pushed Result: each check and its result. The runner waits for this file.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    verdict: Verdict = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths', 'Statement', 'Acceptance']} })
    result: FileRef = Field(default=..., description="""The Result that was checked, at the commit of its push.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths', 'Acceptance']} })
    result_commit: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance']} })
    checks: list[CheckResult] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Test', 'Acceptance', 'IncidentNote', 'Incident', 'Removal']} })
    conformance: Optional[ConformanceReading] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance']} })
    support: Optional[SupportReading] = Field(default=None, description="""A small model's reading of whether each receipt's quotation bears out its claim, where the installation names such a deployment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SupportOfOne', 'Acceptance']} })
    sent_back_before: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance']} })
    outcome: Optional[Outcome] = Field(default=None, description="""Set when the verdict ends the run.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance',
                       'Reply',
                       'ReadOperation',
                       'Correction',
                       'EarlierRun',
                       'Ask']} })
    cause: Optional[FailureCause] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport', 'Acceptance', 'Reply', 'EarlierRun']} })
    decided_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance', 'Decision']} })
    kind: Literal["Acceptance"] = Field(default="Acceptance", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('result_commit')
    def pattern_result_commit(cls, v):
        pattern=re.compile(r"^[0-9a-f]{40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid result_commit format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid result_commit format: {v}"
            raise ValueError(err_msg)
        return v


class Pin(Record):
    """
    A commit and the files in it the blackboard vouches for. A file the pin does not list is not vouched for, whatever directory it is in.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    repository: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef',
                       'GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'CoreRelease',
                       'Pin',
                       'Made',
                       'Kept',
                       'Ask']} })
    commit: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'ReplayReport',
                       'Pin',
                       'Made',
                       'Kept',
                       'ItemRef']} })
    tag: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['CoreRelease', 'Pin']} })
    lost: Optional[bool] = Field(default=None, description="""The commit is no longer in the repository; the references do not resolve.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Pin']} })
    purpose: PinPurpose = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Pin', 'RepositoryAsked', 'Credential']} })
    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    files: list[FileRef] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['RenderedKit',
                       'Progress',
                       'Request',
                       'Tests',
                       'Manifest',
                       'Pin',
                       'RepositoryAsked',
                       'Made',
                       'Kept',
                       'Ask']} })
    kind: Literal["Pin"] = Field(default="Pin", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('repository')
    def pattern_repository(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid repository format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid repository format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('commit')
    def pattern_commit(cls, v):
        pattern=re.compile(r"^[0-9a-f]{40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid commit format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid commit format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v


class Mode(Record):
    """
    No longer opened. An installation's mode was once kept on an issue the blackboard opened, where each change was said and answered. The mode is cat's own state, which nothing but cat and the people talking to it needs to know, so no issue holds it and none is opened. One an earlier release opened carries this record and is left as it stands.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    ledger: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Mode', 'Report', 'Task', 'Stretch', 'Settings']} })
    opened_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Mode', 'Report', 'Task', 'Incident']} })
    kind: Literal["Mode"] = Field(default="Mode", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('ledger')
    def pattern_ledger(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid ledger format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid ledger format: {v}"
            raise ValueError(err_msg)
        return v


class Report(Record):
    """
    A report of cat's, as a marker in the body of an issue cat opens for it. A report is an artifact cat creates: it says where the work stands at the end of a stretch, or when a person asks for one on the ledger. The body is cat's own words and the blackboard does not write in it; the blackboard labels the issue and leaves it otherwise as cat wrote it. A person reads it, and says what is next to cat.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    ledger: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Mode', 'Report', 'Task', 'Stretch', 'Settings']} })
    opened_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Mode', 'Report', 'Task', 'Incident']} })
    report_kind: ReportKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Report', 'Reply', 'Ask']} })
    began_at: Optional[datetime ] = Field(default=None, description="""When the stretch this reports on began, where it reports on one.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Report', 'Stretch']} })
    cycles: Optional[int] = Field(default=None, description="""How many cycles of autonomous mode the stretch ran.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Report']} })
    meeting_reason: Optional[MeetingReason] = Field(default=None, description="""Why cat called the meeting this report ends, where cat called it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Report', 'Reply', 'Ask']} })
    kind: Literal["Report"] = Field(default="Report", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('ledger')
    def pattern_ledger(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid ledger format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid ledger format: {v}"
            raise ValueError(err_msg)
        return v


class Task(Record):
    """
    Something a person gave cat to come back to, as a marker in the body of an issue cat opens for it. Like a report it is an artifact cat creates: cat writes the body, and the blackboard labels the issue and leaves it otherwise alone. Closing the issue cancels the task, which is how a person calls it off without needing cat.
    A task watches only what is on the blackboard. Nothing of who spoke to cat, or when, is kept for it: the ledger is the menu.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    ledger: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Mode', 'Report', 'Task', 'Stretch', 'Settings']} })
    opened_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Mode', 'Report', 'Task', 'Incident']} })
    task_kind: TaskKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Task']} })
    channel: str = Field(default=..., description="""Where the message goes when it is due, as Slack names the channel.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Task', 'CatSettings']} })
    thread: Optional[str] = Field(default=None, description="""The thread in that channel, where the asking was in one.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Task']} })
    asked_by: Actor = Field(default=..., description="""The person who asked for it, as the ledger names them.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Task', 'Event']} })
    says: str = Field(default=..., description="""What cat is to say when it is due, in the person's own terms.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Task', 'Synthesis']} })
    due_at: Optional[datetime ] = Field(default=None, description="""For a task at a time: when it is due.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Task']} })
    about_person: Optional[str] = Field(default=None, description="""For a task watching the ledger: whose next new record cat is to say something about, as a person is named on an input.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Task']} })
    after: Optional[datetime ] = Field(default=None, description="""For a task watching the ledger: only a record filed after this is the next one. Set when the task is made, so that one already there does not deliver it at once.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Request', 'Task']} })
    delivered_at: Optional[datetime ] = Field(default=None, description="""When the message was said. A task says its message once; the issue is closed with it, and this is kept so that a reopened issue does not say it again.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Task']} })
    kind: Literal["Task"] = Field(default="Task", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('ledger')
    def pattern_ledger(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid ledger format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid ledger format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('channel')
    def pattern_channel(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_-]{1,64}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid channel format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid channel format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('thread')
    def pattern_thread(cls, v):
        pattern=re.compile(r"^[0-9.]{1,32}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid thread format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid thread format: {v}"
            raise ValueError(err_msg)
        return v


class ProcedureStep(ConfiguredBaseModel):
    """
    One step of a procedure: what to do, how, and what it rests on.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    key: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ProcedureStep', 'RunningStep']} })
    task: str = Field(default=..., description="""What is to be done, and how. Written for cat to tell a person.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'ProcedureStep', 'RunningStep']} })
    sources: Optional[list[str]] = Field(default=None, description="""The pages it rests on, as addresses.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ProcedureStep', 'Answer']} })
    who: Optional[str] = Field(default=None, description="""Who does it, when it is not the person cat is helping.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ProcedureStep']} })

    @field_validator('key')
    def pattern_key(cls, v):
        pattern=re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid key format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid key format: {v}"
            raise ValueError(err_msg)
        return v


class Procedure(Record):
    """
    The steps of one piece of a group's business, each with how to do it and what it rests on. It is for cat, which tells a person what to do and keeps the record; it is not a kit, which is for a runner. Built-in procedures ship with cat-core; a group keeps its own with its settings; cat drafts one in its notebook, and a person approves it by moving it there.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    description: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['KitEntry', 'Artifact', 'Procedure', 'RunnerClassDefinition']} })
    cannot: Optional[list[str]] = Field(default=None, description="""What cat cannot do in this procedure, and so must say plainly: a form it cannot submit, a system it cannot reach.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Procedure']} })
    steps: list[ProcedureStep] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Procedure', 'Running']} })
    version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'Procedure',
                       'HazardDirective',
                       'RunnerClassDefinition']} })
    kind: Literal["Procedure"] = Field(default="Procedure", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v


class Running(Record):
    """
    One piece of work carried out under a procedure, kept as an issue on the ledger: its checklist and the log of what has happened. It holds status only: never a passport number, a date of birth, or a home address. Those go to the person who needs them, directly.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    procedure: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Running', 'Reply']} })
    procedure_version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Running']} })
    about: str = Field(default=..., description="""What this piece of work is, in a line.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'Running', 'Known']} })
    steps: list[RunningStep] = Field(default=..., description="""The steps as they stand, in order.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Procedure', 'Running']} })
    started_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Running', 'StatusRecord']} })
    kind: Literal["Running"] = Field(default="Running", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('procedure')
    def pattern_procedure(cls, v):
        pattern=re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid procedure format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid procedure format: {v}"
            raise ValueError(err_msg)
        return v


class RunningStep(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    key: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ProcedureStep', 'RunningStep']} })
    task: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'ProcedureStep', 'RunningStep']} })
    done: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['RunningStep', 'Change']} })

    @field_validator('key')
    def pattern_key(cls, v):
        pattern=re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid key format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid key format: {v}"
            raise ValueError(err_msg)
        return v


class Change(Record):
    """
    One change to the record of work under a procedure.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    done: Optional[list[str]] = Field(default=None, description="""The steps now done, by their keys.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RunningStep', 'Change']} })
    undone: Optional[list[str]] = Field(default=None, description="""The steps no longer done, by their keys.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Change']} })
    added: Optional[list[RunningStep]] = Field(default=None, description="""Steps added to the checklist.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Change']} })
    note: Optional[str] = Field(default=None, description="""A line for the log.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Change']} })
    close: Optional[bool] = Field(default=None, description="""The work is over, and the record is closed.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Change']} })
    kind: Literal["Change"] = Field(default="Change", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class RepositoryAsked(ConfiguredBaseModel):
    """
    A repository asked for on a record: what it is for, and the files, by pointer, the blackboard is to copy into it. No credential is returned: the blackboard writes it on the caller's behalf.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    kind: RepositoryKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    purpose: str = Field(default=..., description="""What it is for, in a sentence, which goes in its README.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Pin', 'RepositoryAsked', 'Credential']} })
    files: Optional[list[GivenFile]] = Field(default=None, description="""The files to copy in, each where it now is. A file of the record's own repository, or of another the installation lists as its code.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RenderedKit',
                       'Progress',
                       'Request',
                       'Tests',
                       'Manifest',
                       'Pin',
                       'RepositoryAsked',
                       'Made',
                       'Kept',
                       'Ask']} })


class Made(ConfiguredBaseModel):
    """
    A repository the blackboard made, as its reply states it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    repository: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef',
                       'GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'CoreRelease',
                       'Pin',
                       'Made',
                       'Kept',
                       'Ask']} })
    kind: RepositoryKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    commit: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'ReplayReport',
                       'Pin',
                       'Made',
                       'Kept',
                       'ItemRef']} })
    files: Optional[list[str]] = Field(default=None, description="""The files copied into it, by their path there.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RenderedKit',
                       'Progress',
                       'Request',
                       'Tests',
                       'Manifest',
                       'Pin',
                       'RepositoryAsked',
                       'Made',
                       'Kept',
                       'Ask']} })

    @field_validator('repository')
    def pattern_repository(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid repository format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid repository format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('commit')
    def pattern_commit(cls, v):
        pattern=re.compile(r"^[0-9a-f]{40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid commit format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid commit format: {v}"
            raise ValueError(err_msg)
        return v


class Synthesis(Record):
    """
    What several records found, joined: a closed issue that names the records it was built from and says what they come to together, with what they disagree on. It is in the line of each record it joins. It is cat's reading, and each thing it says rests on the records it names, where the receipts are.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    joins: list[int] = Field(default=..., description="""The records it was built from, by number. At least two.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Synthesis']} })
    says: str = Field(default=..., description="""What the records come to together.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Task', 'Synthesis']} })
    disagreements: Optional[str] = Field(default=None, description="""Where the records it joins do not agree, when they do not.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Synthesis']} })
    recorded_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Synthesis', 'Known']} })
    kind: Literal["Synthesis"] = Field(default="Synthesis", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Stretch(Record):
    """
    The record of one stretch of autonomous mode, as a marker in the body of an issue the blackboard opens when the stretch begins: when autonomous mode is turned on, or a meeting's report is cleared. cat leaves its decision record for each cycle there, and a report links to it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    ledger: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Mode', 'Report', 'Task', 'Stretch', 'Settings']} })
    began_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Report', 'Stretch']} })
    resources_version: Optional[str] = Field(default=None, description="""The commit of `lab-intent` at which RESOURCES was read when the stretch began.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Stretch', 'Decision', 'Reply']} })
    kind: Literal["Stretch"] = Field(default="Stretch", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('ledger')
    def pattern_ledger(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid ledger format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid ledger format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('resources_version')
    def pattern_resources_version(cls, v):
        pattern=re.compile(r"^[0-9a-f]{7,40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid resources_version format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid resources_version format: {v}"
            raise ValueError(err_msg)
        return v


class Lead(ConfiguredBaseModel):
    """
    One line of work cat considered in a cycle.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    line: int = Field(default=..., description="""The line, by the number of its first record.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Lead']} })
    heat: Optional[int] = Field(default=None, description="""The heat the line was judged to have when this cycle ran: the mark standing on it. Absent where nobody had judged it. Written by code.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Lead', 'MarkNote', 'Ask']} })
    rules: Optional[list[str]] = Field(default=None, description="""What code noticed of it in the time looked at. Written by code.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Lead']} })
    chosen: bool = Field(default=..., description="""Whether cat gave it attention in this cycle.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Lead']} })
    why: str = Field(default=..., description="""One line of why it was chosen, or left.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CouldNot',
                       'SupportOfOne',
                       'Lead',
                       'Commentary',
                       'MachineReport']} })


class Written(ConfiguredBaseModel):
    """
    One thing cat wrote on the ledger in a cycle. Written by code.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    record: int = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Written', 'Event', 'Incident', 'Removal']} })
    operation: Operation = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Written', 'Reply', 'ReadOperation', 'Ask']} })


class Drawn(ConfiguredBaseModel):
    """
    What cat had started by itself when a cycle ended, against the grant. Written by code.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    started: int = Field(default=..., description="""Runs cat started by itself in this stretch.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Drawn']} })
    out: int = Field(default=..., description="""Runs cat started by itself that were out, or kept to be started.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Drawn']} })
    granted: Optional[int] = Field(default=None, description="""How many runs the grant gives a stretch.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Drawn']} })


class Decision(Record):
    """
    What cat decided in one cycle of autonomous mode, and what the decision rested on, in fields that can be checked. It is a structured explanation given afterwards. It is not a record of how the model reasoned, and is not presented as one. What was read, what was written, and what was spent are written by code.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    cycle: int = Field(default=..., ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Decision', 'Reply', 'Ask']} })
    woke_on: str = Field(default=..., description="""What started the cycle - an event, the clock, or the mode.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Decision']} })
    read: Optional[list[int]] = Field(default=None, description="""The records cat read in the cycle, by number. Written by code.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Decision']} })
    wrote: Optional[list[Written]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Decision']} })
    leads: Optional[list[Lead]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Decision']} })
    summary: str = Field(default=..., description="""What cat chose and what it left, in a few lines.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Decision']} })
    intent_version: Optional[str] = Field(default=None, description="""The commit of `lab-intent` at which cat had read INTENT. Written by code.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Decision']} })
    resources_version: Optional[str] = Field(default=None, description="""The commit of `lab-intent` at which cat had read RESOURCES. Written by code.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Stretch', 'Decision', 'Reply']} })
    drawn: Optional[Drawn] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Decision']} })
    decided_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance', 'Decision']} })
    kind: Literal["Decision"] = Field(default="Decision", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('intent_version')
    def pattern_intent_version(cls, v):
        pattern=re.compile(r"^[0-9a-f]{7,40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid intent_version format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid intent_version format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('resources_version')
    def pattern_resources_version(cls, v):
        pattern=re.compile(r"^[0-9a-f]{7,40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid resources_version format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid resources_version format: {v}"
            raise ValueError(err_msg)
        return v


class MarkNote(ConfiguredBaseModel):
    """
    A mark, as the blackboard's reply states it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    mark: MarkKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['MarkNote', 'Reply', 'Ask']} })
    heat: Optional[int] = Field(default=None, ge=-3, le=3, json_schema_extra = { "linkml_meta": {'domain_of': ['Lead', 'MarkNote', 'Ask']} })
    whole_line: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['MarkNote', 'Ask']} })


class Evidence(ConfiguredBaseModel):
    """
    What stands behind a record of what is known not to be so.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    reference: str = Field(default=..., description="""Where it is - an address, or a record of the ledger by its number as `#12`.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt', 'Evidence', 'AnswerSource']} })
    quote: Optional[str] = Field(default=None, description="""The exact text there that bears on it, when there is one.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Receipt', 'Evidence']} })


class Known(Record):
    """
    What a group knows not to be so, kept as a closed issue that the ledger's search finds: a claim that was refuted, a line of work that was attempted, something judged not worth pursuing now, or something looked for and not found. It describes what is known across runs, as an outcome describes one run. A negative needs evidence as a positive does: a wrong one stops good work, and nothing would reopen it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    known: KnownKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Known', 'Reply', 'Ask']} })
    claim: str = Field(default=..., description="""What is false; what was tried and what came of it; what is to be avoided; or what was looked for.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Receipt', 'Known']} })
    evidence: Optional[list[Evidence]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport', 'Known']} })
    condition: Optional[str] = Field(default=None, description="""What it depends on, and what would change it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Known']} })
    about: Optional[list[int]] = Field(default=None, description="""The records it is about, by number. They place it in a line of work.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'Running', 'Known']} })
    recorded_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Synthesis', 'Known']} })
    kind: Literal["Known"] = Field(default="Known", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Resources(Record):
    """
    What a group grants a consumer of the blackboard beyond the installation's own limits: the front matter of `RESOURCES.md` in the organization's `lab-intent` repository. cat is one consumer of the blackboard among people, runners and other agents, and these are the limits the blackboard holds its own work to. cat reads the same file to plan within them. The counts are over a window that ends now, so that they bound a span of time and not a state of cat's: nothing here knows what a stretch is, and a consumer granted nothing can start nothing, which is how a group turns cat's own work off.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    window_s: int = Field(default=..., description="""The window the counts below are reckoned over, in seconds, ending at the moment a run would start.""", ge=600, json_schema_extra = { "linkml_meta": {'domain_of': ['Resources']} })
    runs_at_once: int = Field(default=..., description="""How many runs cat started by itself may be out at the same time.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits', 'Resources']} })
    runs_per_window: int = Field(default=..., description="""How many runs cat may start by itself within one window.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Resources']} })
    run_time_s: Optional[int] = Field(default=None, description="""The longest one run cat starts by itself may be given, in seconds. Where it is left out, the installation's own limit holds.""", ge=60, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits', 'Resources']} })
    classes: list[str] = Field(default=..., description="""The runner classes cat may start by itself.""", min_length=1, json_schema_extra = { "linkml_meta": {'domain_of': ['KitEntry', 'Resources']} })
    repositories: Optional[int] = Field(default=None, description="""How many repositories may be asked for on one record, after its launch. Where it is left out, none may be.""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Resources']} })
    own_lines_share: Optional[float] = Field(default=None, description="""How much of a window's runs may go to lines of work cat started itself and no person has taken up, as a share of `runs_per_window` from 0 to 1. It is what keeps cat's own curiosity from crowding out the work people asked for. Where it is left out, cat's own lines may have whatever the lines people started leave.""", ge=0, le=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Resources']} })
    reports_unanswered: Optional[int] = Field(default=None, description="""How many of cat's own reports may stand with no person having answered before cat starts nothing more by itself. A report of cat's own holds nothing up, so this is what bounds work nobody is reading: at this many, the report cat writes holds it until a person tells it to carry on. Where it is left out there is no such bound, and the window's counts are what bound cat's own work.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Resources']} })
    kind: Literal["Resources"] = Field(default="Resources", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('classes')
    def pattern_classes(cls, v):
        pattern=re.compile(r"^[A-Za-z][A-Za-z0-9-]{0,63}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid classes format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid classes format: {v}"
            raise ValueError(err_msg)
        return v


class Spending(Record):
    """
    Whether what cat starts by itself may spend, as a service of the host writes it to a file that cat and the blackboard can read and neither can write. It carries no amount and no money: the blackboard reads only the state and how long it holds, and refuses a run cat would start by itself when spending is stopped or the file has gone stale. A file that is missing, unreadable, or past `good_until` stops cat, so that a keeper which dies stops the spending it was watching.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    state: SpendingState = Field(default=..., description="""Whether spending is within what the installation allows.""", json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote', 'Spending', 'StatusRecord', 'Reply']} })
    good_until: datetime  = Field(default=..., description="""How long this holds. Past it the state is not trusted and cat starts nothing by itself, whatever the state says.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Spending']} })
    reason: Optional[str] = Field(default=None, description="""Why spending is stopped, in the keeper's own words, for a person to read. No amount belongs here: cat is shown this.""", json_schema_extra = { "linkml_meta": {'domain_of': ['KitLeftOff',
                       'Spending',
                       'Assessment',
                       'Correction',
                       'IncidentNote',
                       'Incident',
                       'Ask']} })
    keeper: Optional[str] = Field(default=None, description="""What wrote the file, for a person tracing where a stop came from.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Spending']} })
    kind: Literal["Spending"] = Field(default="Spending", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Kept(Record):
    """
    The files given with a request, as the blackboard keeps them: a commit of the request's repository and each file in it. A file it does not list is not vouched for, whatever directory it is in.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    repository: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef',
                       'GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'CoreRelease',
                       'Pin',
                       'Made',
                       'Kept',
                       'Ask']} })
    commit: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'ReplayReport',
                       'Pin',
                       'Made',
                       'Kept',
                       'ItemRef']} })
    files: list[KeptFile] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['RenderedKit',
                       'Progress',
                       'Request',
                       'Tests',
                       'Manifest',
                       'Pin',
                       'RepositoryAsked',
                       'Made',
                       'Kept',
                       'Ask']} })
    kind: Literal["Kept"] = Field(default="Kept", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('repository')
    def pattern_repository(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid repository format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid repository format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('commit')
    def pattern_commit(cls, v):
        pattern=re.compile(r"^[0-9a-f]{40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid commit format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid commit format: {v}"
            raise ValueError(err_msg)
        return v


class KitIndex(Record):
    """
    The kits of one repository, as a file at its root: what cat reads in one call to choose among them.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    kits: list[KitEntry] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Result', 'KitIndex', 'LaunchEnvelope']} })
    kind: Literal["KitIndex"] = Field(default="KitIndex", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class StatusRecord(Record):
    """
    A runner's report that it exists and where it is. Fixed fields only; no free text.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    runtime: Runtime = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord', 'LaunchEnvelope']} })
    state: RunState = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote', 'Spending', 'StatusRecord', 'Reply']} })
    phase: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    started_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Running', 'StatusRecord']} })
    phase_started_at: Optional[datetime ] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    updated_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    heartbeat_interval_s: int = Field(default=..., ge=1, le=1800, json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    seq: int = Field(default=..., ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord', 'Event', 'Repair']} })
    progress: Optional[Progress] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    outside_job: Optional[OutsideJob] = Field(default=None, description="""The job this run's work is being done as at an outside service, once the service has taken it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'StatusRecord', 'Reply', 'EarlierRun']} })
    tests_commit: Optional[str] = Field(default=None, description="""For a run that builds something: the commit its acceptance tests were pushed in, reported before the building begins. The blackboard keeps it and holds the Result's tests to that commit, rather than asking the repository which commit was first: an agent that can reach the run's token could rewrite that history, and the agent is given the machine.""", json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    error: Optional[str] = Field(default=None, description="""One of the sentences the harness itself writes, or absent.""", json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    kind: Literal["StatusRecord"] = Field(default="StatusRecord", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('phase')
    def pattern_phase(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9-]{0,39}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid phase format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid phase format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('tests_commit')
    def pattern_tests_commit(cls, v):
        pattern=re.compile(r"^[0-9a-f]{7,40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid tests_commit format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid tests_commit format: {v}"
            raise ValueError(err_msg)
        return v


class Event(Record):
    """
    What the blackboard tells cat happened. A reply's marker carries it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'Brief', 'Test', 'TestRun', 'Event', 'OutsideJob']} })
    seq: int = Field(default=..., ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord', 'Event', 'Repair']} })
    event_kind: EventKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })
    record: IssueRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Written', 'Event', 'Incident', 'Removal']} })
    asked_by: Actor = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Task', 'Event']} })
    intent: Optional[IntentRef] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Request', 'Brief', 'Event']} })
    time: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })
    kind: Literal["Event"] = Field(default="Event", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Reply(Record):
    """
    The marker at the end of each of the blackboard's replies: the same facts as the readable part, as fixed fields for code.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    operation: Optional[Operation] = Field(default=None, description="""The operation asked for. Absent when the blackboard acted on its own.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Written', 'Reply', 'ReadOperation', 'Ask']} })
    enacted: bool = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    failed_checks: Optional[list[CheckResult]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    answers: str = Field(default=..., description="""The GitHub object that carried the input (a node id), or for a push the commit. An input that has a reply naming it is not handled again.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    brief_source: Optional[str] = Field(default=None, description="""The comment or issue (a node id) that holds the accepted Brief.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    automatic: Optional[bool] = Field(default=None, description="""The blackboard started this run again by itself.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    contained: Optional[bool] = Field(default=None, description="""The issue holds an item under containment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    state: Optional[RequestState] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote', 'Spending', 'StatusRecord', 'Reply']} })
    run_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    outcome: Optional[Outcome] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance',
                       'Reply',
                       'ReadOperation',
                       'Correction',
                       'EarlierRun',
                       'Ask']} })
    cause: Optional[FailureCause] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport', 'Acceptance', 'Reply', 'EarlierRun']} })
    pin: Optional[Pin] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    sent_back: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    incident: Optional[IncidentNote] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply', 'Removal']} })
    assessment: Optional[Assessment] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    commentary: Optional[Commentary] = Field(default=None, description="""cat's reading of this record, as the account now carries it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply', 'Ask']} })
    correction: Optional[Correction] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    reading: Optional[Interpretation] = Field(default=None, description="""The input was plain words; how the blackboard read it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    superseded_by: Optional[int] = Field(default=None, description="""The answer record that replaces this one, by its number.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    repair: Optional[Repair] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    removal: Optional[Removal] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    removed: Optional[bool] = Field(default=None, description="""What this reply quoted and referred to was taken out by a removal.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    kept: Optional[Kept] = Field(default=None, description="""The files given with the request, as they are now kept.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    part: Optional[int] = Field(default=None, description="""The part of this request the reply is about, by its number.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    parts: Optional[list[PartNote]] = Field(default=None, description="""Every part of this request, and where each stands as of this reply.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    waits_for: Optional[list[int]] = Field(default=None, description="""For a go-ahead that is held: the parts that are not yet done, by number.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    waits_for_room: Optional[bool] = Field(default=None, description="""For a go-ahead that is held because as many runs are in progress as the installation runs at once: it is enacted when one ends.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    outside_job: Optional[OutsideJob] = Field(default=None, description="""The job at an outside service that the run's work was done as.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'StatusRecord', 'Reply', 'EarlierRun']} })
    mode: Optional[ModeState] = Field(default=None, description="""On the issue that holds the installation's mode: the mode as of this reply. The newest such reply says what the mode is.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply', 'Ask']} })
    stretch: Optional[int] = Field(default=None, description="""On the issue that holds the mode: the issue that is the record of the stretch this reply begins. On that record: itself.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    cycle: Optional[int] = Field(default=None, description="""For a decision record, which cycle of its stretch it is of. For a line a cycle chose, the same.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Decision', 'Reply', 'Ask']} })
    lead: Optional[Lead] = Field(default=None, description="""For a line a cycle chose: the lead as cat wrote it in that cycle's decision record. Its `why` is cat's own sentence, and the account carries it under cat's name.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply', 'Ask']} })
    descends_from: Optional[list[int]] = Field(default=None, description="""The records this one came from, by number, as the blackboard checked them when it accepted a Brief or recorded what is known not to be so. The newest such reply says what the record descends from.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Reply']} })
    mark: Optional[MarkNote] = Field(default=None, description="""A mark as it now stands on this record, or its marks taken off.""", json_schema_extra = { "linkml_meta": {'domain_of': ['MarkNote', 'Reply', 'Ask']} })
    made: Optional[Made] = Field(default=None, description="""A repository the blackboard made for this record.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    procedure: Optional[str] = Field(default=None, description="""On the record of work under a procedure: which procedure it is under.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Running', 'Reply']} })
    running: Optional[Running] = Field(default=None, description="""On such a record: the work as it now stands, after this reply. The blackboard holds it and writes the issue's text from it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply', 'Ask']} })
    known: Optional[KnownKind] = Field(default=None, description="""On a record of what is known not to be so, which of the four it is.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Known', 'Reply', 'Ask']} })
    provisional: Optional[bool] = Field(default=None, description="""cat recorded it by itself, and no person has confirmed it yet.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    standing: Optional[Standing] = Field(default=None, description="""A person's word on a record of what is known not to be so.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt', 'Reply', 'AnswerSource', 'Ask']} })
    resources_version: Optional[str] = Field(default=None, description="""For a launch cat started by itself, and for autonomous mode turned on: the commit of `lab-intent` at which RESOURCES was read.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Stretch', 'Decision', 'Reply']} })
    report_kind: Optional[ReportKind] = Field(default=None, description="""For a report cat recorded, its kind.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Report', 'Reply', 'Ask']} })
    meeting_reason: Optional[MeetingReason] = Field(default=None, description="""For a meeting cat called by itself, why.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Report', 'Reply', 'Ask']} })
    event: Event = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    kind: Literal["Reply"] = Field(default="Reply", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('procedure')
    def pattern_procedure(cls, v):
        pattern=re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid procedure format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid procedure format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('resources_version')
    def pattern_resources_version(cls, v):
        pattern=re.compile(r"^[0-9a-f]{7,40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid resources_version format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid resources_version format: {v}"
            raise ValueError(err_msg)
        return v


class ReadOperation(ConfiguredBaseModel):
    """
    One thing a plain input was read as asking for.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    operation: Operation = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Written', 'Reply', 'ReadOperation', 'Ask']} })
    run_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    value: Optional[AssessmentValue] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ReadOperation', 'Assessment', 'Ask']} })
    outcome: Optional[Outcome] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance',
                       'Reply',
                       'ReadOperation',
                       'Correction',
                       'EarlierRun',
                       'Ask']} })
    item: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ReadOperation', 'IncidentNote', 'Incident', 'Removal', 'Ask']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('item')
    def pattern_item(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_=-]{1,120}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid item format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid item format: {v}"
            raise ValueError(err_msg)
        return v


class Interpretation(Record):
    """
    The blackboard's reading of an input written in plain words: the operations it asks for, in order. A model proposes it and code decides what is enacted.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    source: str = Field(default=..., description="""The comment that was read, by its id.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Receipt',
                       'Interpretation',
                       'Assessment',
                       'Commentary',
                       'Correction']} })
    read_as: Optional[list[ReadOperation]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Interpretation']} })
    sure: bool = Field(default=..., description="""The reading is of one clear request, or of none.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Interpretation']} })
    could_be_a_stop: Optional[bool] = Field(default=None, description="""One way of reading the input is a request to stop.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Interpretation']} })
    missing: Optional[list[MissingPart]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Interpretation']} })
    hazard: Optional[bool] = Field(default=None, description="""The text holds what the installation's hazard directive names.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Interpretation']} })
    model: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Tests',
                       'ConformanceReading',
                       'SupportReading',
                       'Interpretation',
                       'CatSettings',
                       'Settings']} })
    prompt_version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Tests',
                       'ConformanceReading',
                       'SupportReading',
                       'Interpretation']} })
    kind: Literal["Interpretation"] = Field(default="Interpretation", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('source')
    def pattern_source(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_=-]{1,120}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid source format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid source format: {v}"
            raise ValueError(err_msg)
        return v


class HazardDirective(Record):
    """
    What an installation treats as hazardous content, in one file with a wording for each of the three that must follow it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'Procedure',
                       'HazardDirective',
                       'RunnerClassDefinition']} })
    for_runner: str = Field(default=..., description="""What not to put in a result, and to say so when such material was met.""", json_schema_extra = { "linkml_meta": {'domain_of': ['HazardDirective']} })
    for_blackboard: str = Field(default=..., description="""What to look for in an input or a result.""", json_schema_extra = { "linkml_meta": {'domain_of': ['HazardDirective']} })
    for_cat: str = Field(default=..., description="""What not to post or record, and to report through the API.""", json_schema_extra = { "linkml_meta": {'domain_of': ['HazardDirective']} })
    kind: Literal["HazardDirective"] = Field(default="HazardDirective", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9-]{1,40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v


class Assessment(Record):
    """
    Whether a result is right and worth anything, as one person, or cat, sees it. Each assessor's stands beside the others'; a person's takes precedence over cat's, and cat's stays on the record.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    value: Optional[AssessmentValue] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ReadOperation', 'Assessment', 'Ask']} })
    reason: Optional[str] = Field(default=None, description="""The assessor's own words. Kept in the request's repository; the blackboard's reply on the issue carries the assessment without them.""", json_schema_extra = { "linkml_meta": {'domain_of': ['KitLeftOff',
                       'Spending',
                       'Assessment',
                       'Correction',
                       'IncidentNote',
                       'Incident',
                       'Ask']} })
    withdrawn: Optional[bool] = Field(default=None, description="""The assessor took their assessment back.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Assessment']} })
    assessed_by: Actor = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Assessment']} })
    source: Optional[str] = Field(default=None, description="""The comment that carried it, by its id.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Receipt',
                       'Interpretation',
                       'Assessment',
                       'Commentary',
                       'Correction']} })
    at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SupportOfOne', 'Assessment', 'Commentary', 'Correction']} })
    kind: Literal["Assessment"] = Field(default="Assessment", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('source')
    def pattern_source(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_=-]{1,120}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid source format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid source format: {v}"
            raise ValueError(err_msg)
        return v


class Commentary(Record):
    """
    cat's reading of a record, which is its part of that record's account. Each of its three is a choice of what to say among true things, so it carries intent and is not the blackboard's: the blackboard renders what the records fix, places this beside it under cat's name, and does not check it. An account reads correctly with none of this, which is required, since the blackboard goes on without cat. The newest of these on a record is the one its account carries.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    why: Optional[str] = Field(default=None, description="""Why the work matters, and what it amounts to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CouldNot',
                       'SupportOfOne',
                       'Lead',
                       'Commentary',
                       'MachineReport']} })
    points: Optional[list[str]] = Field(default=None, description="""Which of the record's acts are the points of interest, and why. One sentence each.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Commentary']} })
    relevance: Optional[list[str]] = Field(default=None, description="""What else bears on this record that no link on the ledger says. One sentence each.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Commentary']} })
    written_by: Optional[Actor] = Field(default=None, description="""Who wrote it. The blackboard fills this in from the input, so a caller leaves it out.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Commentary']} })
    source: Optional[str] = Field(default=None, description="""The comment that carried it, by its id.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Receipt',
                       'Interpretation',
                       'Assessment',
                       'Commentary',
                       'Correction']} })
    at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SupportOfOne', 'Assessment', 'Commentary', 'Correction']} })
    kind: Literal["Commentary"] = Field(default="Commentary", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('source')
    def pattern_source(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_=-]{1,120}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid source format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid source format: {v}"
            raise ValueError(err_msg)
        return v


class Correction(Record):
    """
    An outcome corrected after the fact. The original stays on the issue; this says what it should have been, who says so, and why.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    was: Outcome = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Correction']} })
    outcome: Outcome = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance',
                       'Reply',
                       'ReadOperation',
                       'Correction',
                       'EarlierRun',
                       'Ask']} })
    reason: Optional[str] = Field(default=None, description="""The corrector's own words. Kept in the request's repository; the blackboard's reply on the issue carries the correction without them.""", json_schema_extra = { "linkml_meta": {'domain_of': ['KitLeftOff',
                       'Spending',
                       'Assessment',
                       'Correction',
                       'IncidentNote',
                       'Incident',
                       'Ask']} })
    corrected_by: Actor = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Correction']} })
    source: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Receipt',
                       'Interpretation',
                       'Assessment',
                       'Commentary',
                       'Correction']} })
    at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SupportOfOne', 'Assessment', 'Commentary', 'Correction']} })
    kind: Literal["Correction"] = Field(default="Correction", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('source')
    def pattern_source(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_=-]{1,120}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid source format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid source format: {v}"
            raise ValueError(err_msg)
        return v


class AnswerSource(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    reference: str = Field(default=..., description="""Where the answer comes from, as an address or a name.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt', 'Evidence', 'AnswerSource']} })
    standing: Optional[SourceStanding] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt', 'Reply', 'AnswerSource', 'Ask']} })


class Answer(Record):
    """
    A question that was answered, kept as a closed issue for the group to find again. Dated, and never support for a knowledge base.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    question: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Answer']} })
    answer: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Answer', 'Ask']} })
    sources: Optional[list[AnswerSource]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ProcedureStep', 'Answer']} })
    gap: Optional[bool] = Field(default=None, description="""The answer had no source in the corpus; a person or the open web supplied it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Answer']} })
    suggested_sources: Optional[list[str]] = Field(default=None, description="""For a gap, the page or paragraph that would close it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Answer']} })
    askers: Optional[list[Actor]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Answer']} })
    supersedes: Optional[list[int]] = Field(default=None, description="""The earlier answer records this one replaces, by their numbers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Answer']} })
    answered_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Answer']} })
    kind: Literal["Answer"] = Field(default="Answer", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class EarlierRun(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    outcome: Optional[Outcome] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance',
                       'Reply',
                       'ReadOperation',
                       'Correction',
                       'EarlierRun',
                       'Ask']} })
    cause: Optional[FailureCause] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport', 'Acceptance', 'Reply', 'EarlierRun']} })
    assessments: Optional[list[Assessment]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['EarlierRun']} })
    outside_job: Optional[OutsideJob] = Field(default=None, description="""The job this run left at an outside service, when it was asked the same Brief as the run this is given to: that run asks after it before it asks for another.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'StatusRecord', 'Reply', 'EarlierRun']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v


class EarlierRuns(Record):
    """
    What came of a request's earlier runs and what people said of them, given to a later run beside its Brief.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    request: IssueRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ClaimRef',
                       'Brief',
                       'EarlierRuns',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope']} })
    runs: list[EarlierRun] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['EarlierRuns', 'Removal']} })
    kind: Literal["EarlierRuns"] = Field(default="EarlierRuns", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class ItemRef(ConfiguredBaseModel):
    """
    The thing an incident is about, named by where it is and never by what it says.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    item_kind: ItemKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ItemRef', 'IncidentNote']} })
    node_id: Optional[str] = Field(default=None, description="""The issue or the comment, by its id on GitHub.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ItemRef']} })
    run_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    commit: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'ReplayReport',
                       'Pin',
                       'Made',
                       'Kept',
                       'ItemRef']} })
    output: Optional[RepairedOutput] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ItemRef', 'Repair']} })

    @field_validator('node_id')
    def pattern_node_id(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_=-]{1,120}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid node_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid node_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('commit')
    def pattern_commit(cls, v):
        pattern=re.compile(r"^[0-9a-f]{40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid commit format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid commit format: {v}"
            raise ValueError(err_msg)
        return v


class IncidentNote(ConfiguredBaseModel):
    """
    On the issue that holds the item: which incident, about what, and how it stands.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    issue: int = Field(default=..., description="""The incident's own issue on the ledger.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Request', 'IncidentNote']} })
    item: str = Field(default=..., description="""The item's key.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ReadOperation', 'IncidentNote', 'Incident', 'Removal', 'Ask']} })
    item_kind: ItemKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ItemRef', 'IncidentNote']} })
    run_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    reason: IncidentReason = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['KitLeftOff',
                       'Spending',
                       'Assessment',
                       'Correction',
                       'IncidentNote',
                       'Incident',
                       'Ask']} })
    status: IncidentStatus = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths', 'IncidentNote']} })
    checks: Optional[list[str]] = Field(default=None, description="""The checks that matched. A dismissal exempts the item from these.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Test', 'Acceptance', 'IncidentNote', 'Incident', 'Removal']} })

    @field_validator('item')
    def pattern_item(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_=:-]{1,200}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid item format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid item format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('checks')
    def pattern_checks(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9.:_/-]*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid checks format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid checks format: {v}"
            raise ValueError(err_msg)
        return v


class Incident(Record):
    """
    An item under containment, for a person to answer. It names the check or the directive and where the item is, never the content.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    record: IssueRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Written', 'Event', 'Incident', 'Removal']} })
    item: ItemRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReadOperation', 'IncidentNote', 'Incident', 'Removal', 'Ask']} })
    reason: IncidentReason = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['KitLeftOff',
                       'Spending',
                       'Assessment',
                       'Correction',
                       'IncidentNote',
                       'Incident',
                       'Ask']} })
    checks: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Test', 'Acceptance', 'IncidentNote', 'Incident', 'Removal']} })
    directive: Optional[str] = Field(default=None, description="""The name of the hazard directive, where one applied.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Incident', 'Removal']} })
    reported_by: Actor = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Incident']} })
    reported_in: Optional[str] = Field(default=None, description="""The comment that reported it, by its id.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Incident']} })
    opened_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Mode', 'Report', 'Task', 'Incident']} })
    kind: Literal["Incident"] = Field(default="Incident", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('checks')
    def pattern_checks(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9.:_/-]*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid checks format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid checks format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('directive')
    def pattern_directive(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9.:_/-]*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid directive format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid directive format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('reported_in')
    def pattern_reported_in(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_=-]{1,120}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid reported_in format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid reported_in format: {v}"
            raise ValueError(err_msg)
        return v


class Removal(Record):
    """
    The stub a removal leaves: that something was removed, when, by whom, and under which check or directive. Never what.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    incident: IssueRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Reply', 'Removal']} })
    record: IssueRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Written', 'Event', 'Incident', 'Removal']} })
    item: ItemRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReadOperation', 'IncidentNote', 'Incident', 'Removal', 'Ask']} })
    confirmed_by: Actor = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Removal']} })
    removed_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Removal']} })
    checks: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Test', 'Acceptance', 'IncidentNote', 'Incident', 'Removal']} })
    directive: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Incident', 'Removal']} })
    runs: Optional[list[str]] = Field(default=None, description="""The runs whose files are taken out of the repository's history.""", json_schema_extra = { "linkml_meta": {'domain_of': ['EarlierRuns', 'Removal']} })
    paths: Optional[list[str]] = Field(default=None, description="""The kept files taken out of the repository's history, by path.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Removal', 'LaunchEnvelope']} })
    cleared: Optional[list[RemovalCleared]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Removal']} })
    left_for_a_person: Optional[list[RemovalLeft]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Removal']} })
    replaced: Optional[list[Replaced]] = Field(default=None, description="""The commits a rewrite replaced, each with the commit that stands in its place. The old ones are what GitHub Support is asked to remove.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Removal']} })
    kind: Literal["Removal"] = Field(default="Removal", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('checks')
    def pattern_checks(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9.:_/-]*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid checks format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid checks format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('directive')
    def pattern_directive(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9.:_/-]*(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid directive format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid directive format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('runs')
    def pattern_runs(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid runs format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid runs format: {v}"
            raise ValueError(err_msg)
        return v


class Replaced(ConfiguredBaseModel):
    """
    A commit a rewrite replaced, and the one that stands in its place.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    old: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Replaced']} })
    new: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Replaced']} })

    @field_validator('old')
    def pattern_old(cls, v):
        pattern=re.compile(r"^[0-9a-f]{40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid old format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid old format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('new')
    def pattern_new(cls, v):
        pattern=re.compile(r"^[0-9a-f]{40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid new format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid new format: {v}"
            raise ValueError(err_msg)
        return v


class Repair(Record):
    """
    What the blackboard put back, and the coherency rule that required it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    rule: int = Field(default=..., ge=1, le=7, json_schema_extra = { "linkml_meta": {'domain_of': ['Repair']} })
    output: RepairedOutput = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ItemRef', 'Repair']} })
    found: Optional[list[str]] = Field(default=None, description="""The labels found, for a label that was repaired.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Repair', 'MachineReport']} })
    restored: Optional[str] = Field(default=None, description="""The label, or the tag, that was put back.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Repair']} })
    comment: Optional[str] = Field(default=None, description="""The reply that was repaired, by its id.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Repair']} })
    seq: Optional[int] = Field(default=None, description="""The place of a reply that was deleted.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord', 'Event', 'Repair']} })
    not_enacted: Optional[str] = Field(default=None, description="""An input whose reply was deleted. It is not enacted a second time.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Repair']} })
    changed_by: Optional[str] = Field(default=None, description="""The account that made the change, where GitHub's history names it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Repair']} })
    kind: Literal["Repair"] = Field(default="Repair", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('found')
    def pattern_found(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9:-]{0,60}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid found format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid found format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('restored')
    def pattern_restored(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9:/-]{0,80}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid restored format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid restored format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('comment')
    def pattern_comment(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_=-]{1,120}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid comment format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid comment format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('not_enacted')
    def pattern_not_enacted(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_=-]{1,120}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid not_enacted format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid not_enacted format: {v}"
            raise ValueError(err_msg)
        return v


class Ask(Record):
    """
    A typed input: what its writer asks of the blackboard. It is carried as a hidden marker at the end of an issue's body or of a comment.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    operation: Operation = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Written', 'Reply', 'ReadOperation', 'Ask']} })
    request: Optional[Request] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ClaimRef',
                       'Brief',
                       'EarlierRuns',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope']} })
    brief: Optional[Brief] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Tests', 'Ask', 'LaunchEnvelope']} })
    files: Optional[list[GivenFile]] = Field(default=None, description="""For `give_files`, what is given.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RenderedKit',
                       'Progress',
                       'Request',
                       'Tests',
                       'Manifest',
                       'Pin',
                       'RepositoryAsked',
                       'Made',
                       'Kept',
                       'Ask']} })
    reason: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['KitLeftOff',
                       'Spending',
                       'Assessment',
                       'Correction',
                       'IncidentNote',
                       'Incident',
                       'Ask']} })
    value: Optional[AssessmentValue] = Field(default=None, description="""For an assessment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ReadOperation', 'Assessment', 'Ask']} })
    withdraw: Optional[bool] = Field(default=None, description="""For an assessment, its writer takes back their own.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Ask']} })
    outcome: Optional[Outcome] = Field(default=None, description="""For a correction, the outcome the run should have.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance',
                       'Reply',
                       'ReadOperation',
                       'Correction',
                       'EarlierRun',
                       'Ask']} })
    answer: Optional[Answer] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Answer', 'Ask']} })
    asked_for: Optional[Actor] = Field(default=None, description="""The person cat asks for, named, with a link to their message. Read only in an input that cat's own account wrote.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Ask']} })
    item: Optional[str] = Field(default=None, description="""For a hazard report, the comment on this issue that is reported, by its id. Absent, with no run named, for the issue itself.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ReadOperation', 'IncidentNote', 'Incident', 'Removal', 'Ask']} })
    run_id: Optional[str] = Field(default=None, description="""For a hazard report, the run whose result is reported.""", json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    decision: Optional[Decision] = Field(default=None, description="""For `record_decision`, the record. No longer asked for: a decision record was filed on an issue the blackboard opened per stretch, and there is no such issue and no such record. Inputs written before carry it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Ask']} })
    lead: Optional[Lead] = Field(default=None, description="""For `record_choice`, the lead as cat wrote it in that cycle: the line it gave attention to, and in one line why.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply', 'Ask']} })
    cycle: Optional[int] = Field(default=None, description="""For `record_choice`, which cycle of cat's stretch it was.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Decision', 'Reply', 'Ask']} })
    synthesis: Optional[Synthesis] = Field(default=None, description="""For `record_synthesis`, the record.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Ask']} })
    commentary: Optional[Commentary] = Field(default=None, description="""For `record_commentary`, cat's reading of this record.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply', 'Ask']} })
    repository: Optional[RepositoryAsked] = Field(default=None, description="""For `request_repository`, what is asked for.""", json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef',
                       'GivenFile',
                       'KitRef',
                       'RenderedKit',
                       'CoreRelease',
                       'Pin',
                       'Made',
                       'Kept',
                       'Ask']} })
    running: Optional[Running] = Field(default=None, description="""For `start_procedure`, the piece of work to be carried out.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply', 'Ask']} })
    change: Optional[Change] = Field(default=None, description="""For `update_procedure`, what is to change.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Ask']} })
    mark: Optional[MarkKind] = Field(default=None, description="""For `set_mark`, the mark.""", json_schema_extra = { "linkml_meta": {'domain_of': ['MarkNote', 'Reply', 'Ask']} })
    heat: Optional[int] = Field(default=None, description="""For a mark of heat, how far the line's heat is moved, up or down.""", ge=-3, le=3, json_schema_extra = { "linkml_meta": {'domain_of': ['Lead', 'MarkNote', 'Ask']} })
    rationale: Optional[str] = Field(default=None, description="""For a mark of heat or of avoid, the reason, in a sentence or two.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Ask']} })
    whole_line: Optional[bool] = Field(default=None, description="""For a mark: whether it is on the record and all that descends from it. Where it is left out, it is.""", json_schema_extra = { "linkml_meta": {'domain_of': ['MarkNote', 'Ask']} })
    known: Optional[Known] = Field(default=None, description="""For `record_state` on a new record, what is known not to be so.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Known', 'Reply', 'Ask']} })
    standing: Optional[Standing] = Field(default=None, description="""For `record_state` on a record that exists, a person's word on it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt', 'Reply', 'AnswerSource', 'Ask']} })
    mode: Optional[ModeState] = Field(default=None, description="""For `set_mode`, the mode asked for - event-driven or autonomous.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply', 'Ask']} })
    report_kind: Optional[ReportKind] = Field(default=None, description="""For `record_report`, what kind of report it is.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Report', 'Reply', 'Ask']} })
    meeting_reason: Optional[MeetingReason] = Field(default=None, description="""For the call of a meeting by cat, why.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Report', 'Reply', 'Ask']} })
    kind: Literal["Ask"] = Field(default="Ask", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('item')
    def pattern_item(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_=-]{1,120}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid item format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid item format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v


class LogEntry(Record):
    """
    One line of the log that cat, the blackboard, and runners share: what one of them did at one step. The names follow OpenTelemetry's model of a log record. The log is for maintainers; nothing reads it to decide anything.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    timestamp: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry']} })
    service: Service = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry',
                       'LaunchEnvelope',
                       'OutsideJob',
                       'RunnerClassDefinition']} })
    trace_id: str = Field(default=..., description="""The same for every step of handling one input, or of one run.""", json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry']} })
    body: str = Field(default=..., description="""The step, by its name.""", json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry']} })
    request: Optional[IssueRef] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ClaimRef',
                       'Brief',
                       'EarlierRuns',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope']} })
    run_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    attributes: Optional[Any] = Field(default=None, description="""What the step has to say, as names and values.""", json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry']} })
    kind: Literal["LogEntry"] = Field(default="LogEntry", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('body')
    def pattern_body(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9-]{0,63}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid body format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid body format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v


class LaunchEnvelope(Record):
    """
    What the blackboard gives a runner at launch, beside its Brief. It holds no secret.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    request: IssueRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ClaimRef',
                       'Brief',
                       'EarlierRuns',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope']} })
    brief: FileRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Tests', 'Ask', 'LaunchEnvelope']} })
    runner_class: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Result', 'LaunchEnvelope']} })
    class_version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LaunchEnvelope']} })
    engine: str = Field(default=..., description="""What does the work, as the class's definition names it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'LaunchEnvelope', 'RunnerClassDefinition']} })
    image_digest: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['CoreRelease', 'Result', 'LaunchEnvelope']} })
    runtime: Runtime = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord', 'LaunchEnvelope']} })
    results_policy: ResultsPolicy = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LaunchEnvelope', 'Settings']} })
    limits: Limits = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'LaunchEnvelope', 'Settings']} })
    paths: ReportPaths = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Removal', 'LaunchEnvelope']} })
    earlier: Optional[FileRef] = Field(default=None, description="""What came of earlier runs of this request, when there were any.""", json_schema_extra = { "linkml_meta": {'domain_of': ['LaunchEnvelope']} })
    given: Optional[list[KeptFile]] = Field(default=None, description="""The files given with the request, as kept in this repository. A runner reads one only when it is what this names.""", json_schema_extra = { "linkml_meta": {'domain_of': ['LaunchEnvelope']} })
    kits: Optional[list[RenderedKit]] = Field(default=None, description="""The kits of this run, as rendered into this repository.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Result', 'KitIndex', 'LaunchEnvelope']} })
    service: Optional[ServiceAt] = Field(default=None, description="""The outside service the run's work is sent to, when its runtime is one. Its key is not here: the job is given it by name.""", json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry',
                       'LaunchEnvelope',
                       'OutsideJob',
                       'RunnerClassDefinition']} })
    kind: Literal["LaunchEnvelope"] = Field(default="LaunchEnvelope", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('image_digest')
    def pattern_image_digest(cls, v):
        pattern=re.compile(r"^sha256:[0-9a-f]{64}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid image_digest format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid image_digest format: {v}"
            raise ValueError(err_msg)
        return v


class OutsideJob(ConfiguredBaseModel):
    """
    A job at an outside service, named so that it can be asked after there: by the service's name in the settings and the service's own id for the job. Fixed forms only.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    service: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry',
                       'LaunchEnvelope',
                       'OutsideJob',
                       'RunnerClassDefinition']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'Brief', 'Test', 'TestRun', 'Event', 'OutsideJob']} })

    @field_validator('service')
    def pattern_service(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9-]{0,31}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid service format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid service format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('id')
    def pattern_id(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid id format: {v}"
            raise ValueError(err_msg)
        return v


class ServiceAt(ConfiguredBaseModel):
    """
    An outside service as a runner reaches it. No key is here.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    address: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Host', 'ServiceAt', 'OutsideService']} })
    client_name: Optional[str] = Field(default=None, description="""How the runner names itself to the service, when the service admits callers by that name.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ServiceAt', 'OutsideService']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9-]{0,31}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('address')
    def pattern_address(cls, v):
        pattern=re.compile(r"^https://[A-Za-z0-9.-]{1,253}(/[A-Za-z0-9._~/-]{0,200})?(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid address format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid address format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('client_name')
    def pattern_client_name(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._+:/()-]{0,119}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid client_name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid client_name format: {v}"
            raise ValueError(err_msg)
        return v


class Cloud(ConfiguredBaseModel):
    """
    Where an installation's run machines are made. No credential is here: the workflow that makes them signs in through GitHub, with the sign-in's ids kept as organization variables, and the installation's host holds no cloud right. What names a machine and its network is not here either: the workflow makes both from the number GitHub gives the organization, so that no installation can name another's.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    provider: CloudProvider = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings', 'Cloud', 'WebSearch']} })
    resource_group: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Cloud']} })
    machine_size: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Cloud']} })

    @field_validator('resource_group')
    def pattern_resource_group(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_(]([A-Za-z0-9._()-]{0,88}[A-Za-z0-9_()-])?(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid resource_group format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid resource_group format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('machine_size')
    def pattern_machine_size(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_]{1,40}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid machine_size format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid machine_size format: {v}"
            raise ValueError(err_msg)
        return v


class MachineNote(ConfiguredBaseModel):
    """
    One machine of an installation, as the list of them names it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    run_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    created_at: Optional[datetime ] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['MachineNote']} })
    power: Optional[MachinePower] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['MachineNote', 'MachineReport']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^cat-o[0-9]{1,12}-r-[0-9]{4,9}-[0-9]{2}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v


class MachineReport(Record):
    """
    What one use of the machines' workflow found or did, left as a file for the blackboard to read when the workflow's run has ended. Fixed fields only: nothing a machine wrote is carried as text.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    use: MachineUse = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['MachineReport']} })
    run_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['PartNote',
                       'ClaimRef',
                       'Result',
                       'Tests',
                       'ReplayReport',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'ReadOperation',
                       'Assessment',
                       'Correction',
                       'EarlierRun',
                       'ItemRef',
                       'IncidentNote',
                       'Ask',
                       'LogEntry',
                       'LaunchEnvelope',
                       'MachineNote',
                       'MachineReport']} })
    machine: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['MachineReport']} })
    found: Optional[bool] = Field(default=None, description="""Whether the machine was there.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Repair', 'MachineReport']} })
    power: Optional[MachinePower] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['MachineNote', 'MachineReport']} })
    script_alive: Optional[bool] = Field(default=None, description="""For a look inside: whether the run's process is alive on the machine.""", json_schema_extra = { "linkml_meta": {'domain_of': ['MachineReport']} })
    start_state: Optional[str] = Field(default=None, description="""For a look inside: how the machine's own start ended, as one word.""", json_schema_extra = { "linkml_meta": {'domain_of': ['MachineReport']} })
    why: Optional[str] = Field(default=None, description="""For a look inside - why the machine could not start the run, as one of the start script's own names for it. A machine that wrote anything else has nothing carried here.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CouldNot',
                       'SupportOfOne',
                       'Lead',
                       'Commentary',
                       'MachineReport']} })
    machines: Optional[list[MachineNote]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['MachineReport']} })
    kind: Literal["MachineReport"] = Field(default="MachineReport", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('run_id')
    def pattern_run_id(cls, v):
        pattern=re.compile(r"^[a-z0-9][a-z0-9-]{2,62}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid run_id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid run_id format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('machine')
    def pattern_machine(cls, v):
        pattern=re.compile(r"^cat-o[0-9]{1,12}-r-[0-9]{4,9}-[0-9]{2}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid machine format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid machine format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('start_state')
    def pattern_start_state(cls, v):
        pattern=re.compile(r"^[a-z][a-z-]{0,29}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid start_state format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid start_state format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('why')
    def pattern_why(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9-]{0,39}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid why format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid why format: {v}"
            raise ValueError(err_msg)
        return v


class WebSearch(ConfiguredBaseModel):
    """
    A web search for runners' look-ups. No key is here: a run's job is given the organization secret named below.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    provider: WebSearchProvider = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings', 'Cloud', 'WebSearch']} })
    key_secret: str = Field(default=..., description="""The organization secret that holds the search's key for runners' jobs.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings', 'WebSearch', 'OutsideService']} })

    @field_validator('key_secret')
    def pattern_key_secret(cls, v):
        pattern=re.compile(r"^[A-Z][A-Z0-9_]{0,63}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid key_secret format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid key_secret format: {v}"
            raise ValueError(err_msg)
        return v


class OutsideService(ConfiguredBaseModel):
    """
    An outside service an installation's runners may send work to. No key is here: a runner's job is given the organization secret named below.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    address: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Host', 'ServiceAt', 'OutsideService']} })
    client_name: Optional[str] = Field(default=None, description="""How a runner names itself to the service, when the service admits callers by that name.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ServiceAt', 'OutsideService']} })
    key_secret: str = Field(default=..., description="""The organization secret that holds the service's key for runners' jobs.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings', 'WebSearch', 'OutsideService']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9-]{0,31}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('address')
    def pattern_address(cls, v):
        pattern=re.compile(r"^https://[A-Za-z0-9.-]{1,253}(/[A-Za-z0-9._~/-]{0,200})?(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid address format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid address format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('client_name')
    def pattern_client_name(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._+:/()-]{0,119}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid client_name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid client_name format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('key_secret')
    def pattern_key_secret(cls, v):
        pattern=re.compile(r"^[A-Z][A-Z0-9_]{0,63}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid key_secret format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid key_secret format: {v}"
            raise ValueError(err_msg)
        return v


class RunnerClassDefinition(Record):
    """
    A class of runner as a contract: what comes back and how it is checked.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'Procedure',
                       'HazardDirective',
                       'RunnerClassDefinition']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['KitEntry', 'Artifact', 'Procedure', 'RunnerClassDefinition']} })
    engine: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'LaunchEnvelope', 'RunnerClassDefinition']} })
    runtimes: list[Runtime] = Field(default=..., description="""Every runtime the class supports; the first is its default.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    latitudes: list[Latitude] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    requires_receipts: bool = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    can_answer_sent_back: bool = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    searches_the_web: Optional[bool] = Field(default=None, description="""Whether a run of the class may search the web with the installation's search, for a look-up: a few searches a run.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    needs_pages: Optional[bool] = Field(default=None, description="""A run of the class reads only what it is given: the pages a Brief names in `may_read`, and the files given with the request. It finds nothing by itself, so a Brief for it that names no page and whose request gave no file cannot be carried out, and the blackboard refuses such a Brief rather than spending a run to discover it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    service: Optional[str] = Field(default=None, description="""The outside service the class wraps, by its name in the installation's settings. Such a class runs at that service and nowhere else, and cannot answer a Result that is sent back.""", json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry',
                       'LaunchEnvelope',
                       'OutsideJob',
                       'RunnerClassDefinition']} })
    builds: Optional[bool] = Field(default=None, description="""A run of the class builds a product. It returns the product and the tests of it that were written before the building, or a failure report; the blackboard has the tests run again before it accepts either.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    proposes: Optional[bool] = Field(default=None, description="""A run of the class returns candidates and never findings: each an idea, with what would count for it and what against, so that it can be tested by another run. Its Result is checked for that form and for nothing else.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    attacks: Optional[bool] = Field(default=None, description="""A run of the class tries to break the claims of other results. It is given the accepted result of each request its Brief descends from, and returns a verdict on each claim it took up.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    default_limits: Optional[Limits] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    default_kits: Optional[list[KitRef]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    returns: Optional[list[RequiredReturn]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    kind: Literal["RunnerClassDefinition"] = Field(default="RunnerClassDefinition", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^[A-Z][A-Za-z]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('service')
    def pattern_service(cls, v):
        pattern=re.compile(r"^[a-z][a-z0-9-]{0,31}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid service format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid service format: {v}"
            raise ValueError(err_msg)
        return v


class BlackboardSettings(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    account: str = Field(default=..., description="""The GitHub account the blackboard writes as. A caller counts a reply as the blackboard's only when this account wrote it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Actor', 'BlackboardSettings', 'CatSettings']} })

    @field_validator('account')
    def pattern_account(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}(\[bot\])?(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid account format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid account format: {v}"
            raise ValueError(err_msg)
        return v


class Credential(ConfiguredBaseModel):
    """
    One credential of an installation, by name and never by value.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., description="""The file's name on the host, or the secret's name on GitHub.""", json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'GivenFile',
                       'KeptFile',
                       'KitRef',
                       'KitLeftOff',
                       'RenderedKit',
                       'KitEntry',
                       'RequiredReturn',
                       'CheckResult',
                       'Procedure',
                       'HazardDirective',
                       'ServiceAt',
                       'MachineNote',
                       'OutsideService',
                       'RunnerClassDefinition',
                       'Credential']} })
    kind: CredentialKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    used_by: Service = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Credential']} })
    purpose: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Pin', 'RepositoryAsked', 'Credential']} })
    scope: Optional[str] = Field(default=None, description="""What it lets its holder do.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Credential']} })
    expires: Optional[date] = Field(default=None, description="""The day it stops working, when it has one.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Credential']} })

    @field_validator('name')
    def pattern_name(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]{1,80}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid name format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid name format: {v}"
            raise ValueError(err_msg)
        return v


class CredentialInventory(Record):
    """
    Every credential an installation depends on: what it is for, who holds it, where it is kept, and when it expires. It holds no value.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    credentials: list[Credential] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['CredentialInventory']} })
    kind: Literal["CredentialInventory"] = Field(default="CredentialInventory", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class CatSettings(ConfiguredBaseModel):
    """
    The installation's cat, as the blackboard and cat's own service need to know it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    account: str = Field(default=..., description="""The GitHub account cat writes on the ledger as. An input from it is cat's, and may name the person cat asks for.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Actor', 'BlackboardSettings', 'CatSettings']} })
    group: Optional[str] = Field(default=None, description="""The group's name, as cat says it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CatSettings']} })
    model: Optional[ModelSettings] = Field(default=None, description="""The model cat asks, when it is not the installation's.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Tests',
                       'ConformanceReading',
                       'SupportReading',
                       'Interpretation',
                       'CatSettings',
                       'Settings']} })
    zone: Optional[str] = Field(default=None, description="""The time zone cat gives times in, by its IANA name.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CatSettings']} })
    tasks: Optional[bool] = Field(default=None, description="""Whether cat keeps things to come back to for people. Off where the settings leave it out: a task is a promise to a person, and a group chooses to be promised to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CatSettings']} })
    dashboard: Optional[bool] = Field(default=None, description="""Whether cat keeps a page of what it has been doing for the group's people to read: its state over time, its cycles, the runs by runner class, what was written on the ledger, and the lines of work. Off where the settings leave it out. The page is read-only and is written beside cat's store; serving it to the group behind their sign-in is a step of its own on the host.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CatSettings']} })
    channel: Optional[str] = Field(default=None, description="""The Slack channel cat reports to in autonomous mode, by its id: where it says that a meeting is called and where a report is. Without one, a report is on the ledger alone.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Task', 'CatSettings']} })
    drive_folder: Optional[str] = Field(default=None, description="""The one Google Drive folder cat may put a file in, by its id (a shared drive's own id names its top level). Left out, cat writes nothing to Drive, which is the off-switch: reading is unaffected. Writing there is how cat hands a group something in the place the group already works, and cat marks every file it writes so that it does not later read its own writing back as a source.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CatSettings']} })
    cycle_every_s: Optional[int] = Field(default=None, description="""How long cat leaves between two cycles of autonomous mode, in seconds. How often cat wakes is pacing, which is the group's. Where it is left out the code's own figure holds.""", ge=60, le=3600, json_schema_extra = { "linkml_meta": {'domain_of': ['CatSettings']} })
    report_every_s: Optional[int] = Field(default=None, description="""How long cat works before it writes a report of its own accord, in seconds. A stretch is cat's own concept and nothing outside cat keeps it: where this is left out a stretch has no length, and cat reports when the work has wrapped naturally or when a person asks.""", ge=600, json_schema_extra = { "linkml_meta": {'domain_of': ['CatSettings']} })

    @field_validator('account')
    def pattern_account(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}(\[bot\])?(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid account format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid account format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('zone')
    def pattern_zone(cls, v):
        pattern=re.compile(r"^[A-Za-z_]+(/[A-Za-z0-9_+-]+){0,2}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid zone format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid zone format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('channel')
    def pattern_channel(cls, v):
        pattern=re.compile(r"^[CG][A-Z0-9]{8,20}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid channel format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid channel format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('drive_folder')
    def pattern_drive_folder(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_-]{10,200}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid drive_folder format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid drive_folder format: {v}"
            raise ValueError(err_msg)
        return v


class Settings(Record):
    """
    An installation's settings, kept in its cat-operations.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    organization: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    ledger: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Mode', 'Report', 'Task', 'Stretch', 'Settings']} })
    core: CoreRelease = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    host: Optional[Host] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    model: Optional[ModelSettings] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Tests',
                       'ConformanceReading',
                       'SupportReading',
                       'Interpretation',
                       'CatSettings',
                       'Settings']} })
    cat: Optional[CatSettings] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    blackboard: Optional[BlackboardSettings] = Field(default=None, description="""What a caller needs to know of the installation's blackboard.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    hazard_directive: Optional[str] = Field(default=None, description="""The installation's hazard directive, as a file in its cat-operations. Absent when the installation has none.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    results_policy: ResultsPolicy = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LaunchEnvelope', 'Settings']} })
    limits: PlainLimits = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'LaunchEnvelope', 'Settings']} })
    kit_repositories: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    code_repositories: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    services: Optional[list[OutsideService]] = Field(default=None, description="""The outside services runners may send work to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    web_search: Optional[WebSearch] = Field(default=None, description="""The web search a run of a class that searches the web may use. Absent where runs have none.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    cloud: Optional[Cloud] = Field(default=None, description="""Where run machines are made, for a class that runs on one. Absent where the installation has none.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    look_back_s: Optional[int] = Field(default=None, description="""How far back the blackboard reads on start when it has no reply of its own to start from.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    kind: Literal["Settings"] = Field(default="Settings", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True,
         'domain_of': ['Record', 'Artifact', 'RepositoryAsked', 'Made', 'Credential']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('organization')
    def pattern_organization(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid organization format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid organization format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('ledger')
    def pattern_ledger(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid ledger format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid ledger format: {v}"
            raise ValueError(err_msg)
        return v

    @field_validator('hazard_directive')
    def pattern_hazard_directive(cls, v):
        pattern=re.compile(r"^[A-Za-z0-9_.-]+\.yaml(?!\n)$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid hazard_directive format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid hazard_directive format: {v}"
            raise ValueError(err_msg)
        return v


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
Record.model_rebuild()
Actor.model_rebuild()
IssueRef.model_rebuild()
IntentRef.model_rebuild()
FileRef.model_rebuild()
GivenFile.model_rebuild()
PartNote.model_rebuild()
KeptFile.model_rebuild()
ManifestEntry.model_rebuild()
KitRef.model_rebuild()
KitLeftOff.model_rebuild()
RenderedKit.model_rebuild()
KitEntry.model_rebuild()
Limits.model_rebuild()
RequiredReturn.model_rebuild()
ResultsPolicy.model_rebuild()
ReportPaths.model_rebuild()
Statement.model_rebuild()
ClaimRef.model_rebuild()
SourceRead.model_rebuild()
Spent.model_rebuild()
Artifact.model_rebuild()
CouldNot.model_rebuild()
CheckResult.model_rebuild()
Progress.model_rebuild()
CoreRelease.model_rebuild()
PlainLimits.model_rebuild()
ModelSettings.model_rebuild()
Host.model_rebuild()
Request.model_rebuild()
Brief.model_rebuild()
Receipt.model_rebuild()
FailureReport.model_rebuild()
Result.model_rebuild()
Test.model_rebuild()
Tests.model_rebuild()
TestRun.model_rebuild()
ReplayReport.model_rebuild()
Manifest.model_rebuild()
ConformanceReading.model_rebuild()
SupportReading.model_rebuild()
SupportOfOne.model_rebuild()
Acceptance.model_rebuild()
Pin.model_rebuild()
Mode.model_rebuild()
Report.model_rebuild()
Task.model_rebuild()
ProcedureStep.model_rebuild()
Procedure.model_rebuild()
Running.model_rebuild()
RunningStep.model_rebuild()
Change.model_rebuild()
RepositoryAsked.model_rebuild()
Made.model_rebuild()
Synthesis.model_rebuild()
Stretch.model_rebuild()
Lead.model_rebuild()
Written.model_rebuild()
Drawn.model_rebuild()
Decision.model_rebuild()
MarkNote.model_rebuild()
Evidence.model_rebuild()
Known.model_rebuild()
Resources.model_rebuild()
Spending.model_rebuild()
Kept.model_rebuild()
KitIndex.model_rebuild()
StatusRecord.model_rebuild()
Event.model_rebuild()
Reply.model_rebuild()
ReadOperation.model_rebuild()
Interpretation.model_rebuild()
HazardDirective.model_rebuild()
Assessment.model_rebuild()
Commentary.model_rebuild()
Correction.model_rebuild()
AnswerSource.model_rebuild()
Answer.model_rebuild()
EarlierRun.model_rebuild()
EarlierRuns.model_rebuild()
ItemRef.model_rebuild()
IncidentNote.model_rebuild()
Incident.model_rebuild()
Removal.model_rebuild()
Replaced.model_rebuild()
Repair.model_rebuild()
Ask.model_rebuild()
LogEntry.model_rebuild()
LaunchEnvelope.model_rebuild()
OutsideJob.model_rebuild()
ServiceAt.model_rebuild()
Cloud.model_rebuild()
MachineNote.model_rebuild()
MachineReport.model_rebuild()
WebSearch.model_rebuild()
OutsideService.model_rebuild()
RunnerClassDefinition.model_rebuild()
BlackboardSettings.model_rebuild()
Credential.model_rebuild()
CredentialInventory.model_rebuild()
CatSettings.model_rebuild()
Settings.model_rebuild()
