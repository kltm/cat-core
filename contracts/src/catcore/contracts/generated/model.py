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
    Why a run is `failed`. One fixed list. The first seven a runner can report about itself, each with a process exit code; the rest only the blackboard can find.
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


class SourceStanding(str, Enum):
    """
    Who vouches for a source (the four levels of the knowledge framing).
    """
    knowledge_base = "knowledge-base"
    corpus = "corpus"
    preferred = "preferred"
    open_web = "open-web"


class FileRole(str, Enum):
    result = "result"
    manifest = "manifest"
    receipt = "receipt"
    source = "source"
    note = "note"
    log = "log"
    proof = "proof"
    deliverable = "deliverable"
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


class ResultsAudience(str, Enum):
    public = "public"
    org = "org"


class ResultsDelivery(str, Enum):
    pages = "pages"
    files = "files"


class ModelProvider(str, Enum):
    azure_openai = "azure-openai"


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



class Record(ConfiguredBaseModel):
    """
    A structure that stands alone.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True,
         'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    kind: Literal["Record"] = Field(default="Record", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Actor(ConfiguredBaseModel):
    """
    Who asked for something. Code fills this in from the account.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    actor_class: ActorClass = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Actor']} })
    account: Optional[str] = Field(default=None, description="""The GitHub account that wrote the input.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Actor']} })
    person: Optional[str] = Field(default=None, description="""The person named, when cat relays for them or when they have no GitHub account.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Actor']} })
    message: Optional[str] = Field(default=None, description="""A link to the person's own message, when cat relays it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Actor']} })


class IssueRef(ConfiguredBaseModel):
    """
    An issue on the ledger.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    repository: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef', 'KitRef', 'CoreRelease', 'Pin']} })
    number: int = Field(default=..., ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef']} })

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
                       'KitRef',
                       'KitLeftOff',
                       'RequiredReturn',
                       'CheckResult',
                       'RunnerClassDefinition']} })
    version: Optional[str] = Field(default=None, description="""The commit of `lab-intent` it was read at.""", json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef', 'RunnerClassDefinition']} })


class FileRef(ConfiguredBaseModel):
    """
    A file named exactly, by where it is and what it contains.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef', 'ManifestEntry', 'KitRef', 'SourceRead', 'Artifact']} })
    sha256: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef', 'ManifestEntry', 'SourceRead']} })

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


class ManifestEntry(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef', 'ManifestEntry', 'KitRef', 'SourceRead', 'Artifact']} })
    sha256: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef', 'ManifestEntry', 'SourceRead']} })
    bytes: int = Field(default=..., ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['ManifestEntry', 'Progress']} })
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
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'KitRef',
                       'KitLeftOff',
                       'RequiredReturn',
                       'CheckResult',
                       'RunnerClassDefinition']} })
    repository: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef', 'KitRef', 'CoreRelease', 'Pin']} })
    path: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef', 'ManifestEntry', 'KitRef', 'SourceRead', 'Artifact']} })
    commit: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['KitRef', 'Pin']} })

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
                       'KitRef',
                       'KitLeftOff',
                       'RequiredReturn',
                       'CheckResult',
                       'RunnerClassDefinition']} })
    reason: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['KitLeftOff', 'Ask']} })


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
                       'KitRef',
                       'KitLeftOff',
                       'RequiredReturn',
                       'CheckResult',
                       'RunnerClassDefinition']} })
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
    status: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths']} })
    result: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths', 'Acceptance']} })
    manifest: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths']} })
    verdict: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths', 'Acceptance']} })


class Statement(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'Brief', 'Event']} })
    label: StatementLabel = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Statement']} })
    text: str = Field(default=..., json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Statement']} })
    receipts: Optional[list[Receipt]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Statement']} })


class SourceRead(ConfiguredBaseModel):
    """
    One thing a run read. Written by the fetch tool, not the model.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    reference: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt']} })
    path: Optional[str] = Field(default=None, description="""Where the text as read is kept, under the run's sources.""", json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef', 'ManifestEntry', 'KitRef', 'SourceRead', 'Artifact']} })
    sha256: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef', 'ManifestEntry', 'SourceRead']} })
    read_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt']} })
    standing: Optional[SourceStanding] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt']} })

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

    seconds: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Spent']} })
    model_calls: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Spent']} })
    tokens_in: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Spent']} })
    tokens_out: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Spent']} })
    usd: Optional[float] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Spent']} })


class Artifact(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FileRef', 'ManifestEntry', 'KitRef', 'SourceRead', 'Artifact']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Artifact', 'RunnerClassDefinition']} })


class CouldNot(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    what: str = Field(default=..., json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['CouldNot']} })
    why: str = Field(default=..., json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['CouldNot']} })


class CheckResult(ConfiguredBaseModel):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'KitRef',
                       'KitLeftOff',
                       'RequiredReturn',
                       'CheckResult',
                       'RunnerClassDefinition']} })
    passed: bool = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['CheckResult']} })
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

    files: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Progress', 'Manifest', 'Pin']} })
    bytes: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['ManifestEntry', 'Progress']} })
    last_file_write_at: Optional[datetime ] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Progress']} })


class CoreRelease(ConfiguredBaseModel):
    """
    The release of cat-core an installation runs.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    owner: str = Field(default=..., description="""The account that holds cat-core. It changes once.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CoreRelease']} })
    repository: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef', 'KitRef', 'CoreRelease', 'Pin']} })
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

    runs_at_once: int = Field(default=..., ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits']} })
    run_time_s: int = Field(default=..., ge=60, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits']} })
    result_max_bytes: int = Field(default=..., ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits']} })
    answer_within_s: Optional[int] = Field(default=None, description="""An input not answered within this is found by the timer.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits']} })
    silent_after_s: Optional[int] = Field(default=None, description="""A run that reports nothing for this long is looked into.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['PlainLimits']} })


class ModelSettings(ConfiguredBaseModel):
    """
    The model an installation's blackboard and runners call. No key is here: the blackboard reads its own from a file on its host, and a runner's job is given the organization secret named below.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    provider: ModelProvider = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings']} })
    endpoint: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings']} })
    deployment: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings']} })
    api_version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings']} })
    key_secret: str = Field(default=..., description="""The organization secret that holds the key for runners' jobs.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ModelSettings']} })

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

    address: str = Field(default=..., description="""The name webhooks are sent to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Host']} })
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
    issue: Optional[IssueRef] = Field(default=None, description="""Where it is on the ledger, once filed.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Request']} })
    kind: Literal["Request"] = Field(default="Request", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Brief(Record):
    """
    What one runner is asked to do. It is complete in itself: a runner reads nothing else.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'Brief', 'Event']} })
    request: IssueRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Ask', 'LogEntry', 'LaunchEnvelope']} })
    task: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief']} })
    context: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief']} })
    intent: Optional[IntentRef] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Request', 'Brief', 'Event']} })
    runner_class: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Result', 'LaunchEnvelope']} })
    latitude: Latitude = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief']} })
    kits: Optional[list[KitRef]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Result']} })
    kits_left_off: Optional[list[KitLeftOff]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief']} })
    descends_from: Optional[list[IssueRef]] = Field(default=None, description="""The records it descends from. Filled in by code.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Brief']} })
    limits: Optional[Limits] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'LaunchEnvelope', 'Settings']} })
    required_returns: Optional[list[RequiredReturn]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief']} })
    written_by: Actor = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief']} })
    kind: Literal["Brief"] = Field(default="Brief", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Receipt(ConfiguredBaseModel):
    """
    The evidence behind one claim: the source, the exact text quoted from it, and when it was read.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    claim: str = Field(default=..., json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Receipt']} })
    reference: str = Field(default=..., description="""The source, as an address or an identifier.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt'], 'slot_uri': 'dcterms:references'} })
    quote: str = Field(default=..., description="""The exact text, as it stands in the source as read.""", json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Receipt'],
         'slot_uri': 'oa:exact'} })
    read_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt']} })
    source: Optional[FileRef] = Field(default=None, description="""The text as read, kept in the run's sources.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Receipt']} })
    standing: SourceStanding = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRead', 'Receipt']} })
    searched: Optional[str] = Field(default=None, description="""For a negative finding, what was searched.""", json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Receipt']} })


class FailureReport(ConfiguredBaseModel):
    """
    A runner's own account of why it could not finish. The fixed fields are code's; the text fields are the runner's.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    cause: FailureCause = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport', 'Acceptance', 'Reply']} })
    exit_code: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport']} })
    error_class: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport']} })
    http_status: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport']} })
    failed_after_s: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport']} })
    attempted: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['FailureReport']} })
    stopped_at: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['FailureReport']} })
    evidence: Optional[str] = Field(default=None, description="""In a form that can be run again.""", json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['FailureReport']} })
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

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'LogEntry',
                       'LaunchEnvelope']} })
    brief: FileRef = Field(default=..., description="""The Brief it answers, as placed in its repository at launch.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Ask', 'LaunchEnvelope']} })
    runner_class: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Result', 'LaunchEnvelope']} })
    engine: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'LaunchEnvelope', 'RunnerClassDefinition']} })
    image_digest: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['CoreRelease', 'Result', 'LaunchEnvelope']} })
    kits: Optional[list[KitRef]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Result']} })
    summary: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'annotations': {'written_by': {'tag': 'written_by', 'value': 'runner'}},
         'domain_of': ['Result']} })
    statements: Optional[list[Statement]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    artifacts: Optional[list[Artifact]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    could_not: Optional[list[CouldNot]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    read: Optional[list[SourceRead]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    spent: Optional[Spent] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    validation_attempts: Optional[int] = Field(default=None, ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    failure: Optional[FailureReport] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result']} })
    kind: Literal["Result"] = Field(default="Result", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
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


class Manifest(Record):
    """
    Every file a run left, so that nothing it produced is unreachable.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'LogEntry',
                       'LaunchEnvelope']} })
    files: list[ManifestEntry] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Progress', 'Manifest', 'Pin']} })
    kind: Literal["Manifest"] = Field(default="Manifest", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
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
    model: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ConformanceReading', 'Settings']} })
    prompt_version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ConformanceReading']} })


class Acceptance(Record):
    """
    The blackboard's verdict on a pushed Result: each check and its result. The runner waits for this file.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'LogEntry',
                       'LaunchEnvelope']} })
    verdict: Verdict = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths', 'Acceptance']} })
    result: FileRef = Field(default=..., description="""The Result that was checked, at the commit of its push.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ReportPaths', 'Acceptance']} })
    result_commit: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance']} })
    checks: list[CheckResult] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance']} })
    conformance: Optional[ConformanceReading] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance']} })
    sent_back_before: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance']} })
    outcome: Optional[Outcome] = Field(default=None, description="""Set when the verdict ends the run.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance', 'Reply']} })
    cause: Optional[FailureCause] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport', 'Acceptance', 'Reply']} })
    decided_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance']} })
    kind: Literal["Acceptance"] = Field(default="Acceptance", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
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

    repository: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IssueRef', 'KitRef', 'CoreRelease', 'Pin']} })
    commit: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['KitRef', 'Pin']} })
    tag: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['CoreRelease', 'Pin']} })
    purpose: PinPurpose = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Pin']} })
    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'LogEntry',
                       'LaunchEnvelope']} })
    files: list[FileRef] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Progress', 'Manifest', 'Pin']} })
    kind: Literal["Pin"] = Field(default="Pin", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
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


class StatusRecord(Record):
    """
    A runner's report that it exists and where it is. Fixed fields only; no free text.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'LogEntry',
                       'LaunchEnvelope']} })
    runtime: Runtime = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord', 'LaunchEnvelope']} })
    state: RunState = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord', 'Reply']} })
    phase: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    started_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    phase_started_at: Optional[datetime ] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    updated_at: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    heartbeat_interval_s: int = Field(default=..., ge=1, le=1800, json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    seq: int = Field(default=..., ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord', 'Event']} })
    progress: Optional[Progress] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    error: Optional[str] = Field(default=None, description="""One of the sentences the harness itself writes, or absent.""", json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord']} })
    kind: Literal["StatusRecord"] = Field(default="StatusRecord", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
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


class Event(Record):
    """
    What the blackboard tells cat happened. A reply's marker carries it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Statement', 'Brief', 'Event']} })
    seq: int = Field(default=..., ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord', 'Event']} })
    event_kind: EventKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })
    record: IssueRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })
    asked_by: Actor = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })
    intent: Optional[IntentRef] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Request', 'Brief', 'Event']} })
    time: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Event']} })
    kind: Literal["Event"] = Field(default="Event", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Reply(Record):
    """
    The marker at the end of each of the blackboard's replies: the same facts as the readable part, as fixed fields for code.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    operation: Optional[Operation] = Field(default=None, description="""The operation asked for. Absent when the blackboard acted on its own.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply', 'Ask']} })
    enacted: bool = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    failed_checks: Optional[list[CheckResult]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    answers: str = Field(default=..., description="""The GitHub object that carried the input (a node id), or for a push the commit. An input that has a reply naming it is not handled again.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    brief_source: Optional[str] = Field(default=None, description="""The comment or issue (a node id) that holds the accepted Brief.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    automatic: Optional[bool] = Field(default=None, description="""The blackboard started this run again by itself.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    contained: Optional[bool] = Field(default=None, description="""The issue holds an item under containment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    state: Optional[RequestState] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord', 'Reply']} })
    run_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'LogEntry',
                       'LaunchEnvelope']} })
    outcome: Optional[Outcome] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acceptance', 'Reply']} })
    cause: Optional[FailureCause] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['FailureReport', 'Acceptance', 'Reply']} })
    pin: Optional[Pin] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    sent_back: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    event: Event = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Reply']} })
    kind: Literal["Reply"] = Field(default="Reply", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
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


class Ask(Record):
    """
    A typed input: what its writer asks of the blackboard. It is carried as a hidden marker at the end of an issue's body or of a comment.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    operation: Operation = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Reply', 'Ask']} })
    request: Optional[Request] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Ask', 'LogEntry', 'LaunchEnvelope']} })
    brief: Optional[Brief] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Ask', 'LaunchEnvelope']} })
    reason: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['KitLeftOff', 'Ask']} })
    kind: Literal["Ask"] = Field(default="Ask", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
    contract_version: str = Field(default=..., description="""The version of these contracts the structure was written to.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class LogEntry(Record):
    """
    One line of the log that cat, the blackboard, and runners share: what one of them did at one step. The names follow OpenTelemetry's model of a log record. The log is for maintainers; nothing reads it to decide anything.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    timestamp: datetime  = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry']} })
    service: Service = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry']} })
    trace_id: str = Field(default=..., description="""The same for every step of handling one input, or of one run.""", json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry']} })
    body: str = Field(default=..., description="""The step, by its name.""", json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry']} })
    request: Optional[IssueRef] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Ask', 'LogEntry', 'LaunchEnvelope']} })
    run_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Result',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'LogEntry',
                       'LaunchEnvelope']} })
    attributes: Optional[Any] = Field(default=None, description="""What the step has to say, as names and values.""", json_schema_extra = { "linkml_meta": {'domain_of': ['LogEntry']} })
    kind: Literal["LogEntry"] = Field(default="LogEntry", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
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

    run_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result',
                       'Manifest',
                       'Acceptance',
                       'Pin',
                       'StatusRecord',
                       'Reply',
                       'LogEntry',
                       'LaunchEnvelope']} })
    request: IssueRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Ask', 'LogEntry', 'LaunchEnvelope']} })
    brief: FileRef = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'Ask', 'LaunchEnvelope']} })
    runner_class: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'Result', 'LaunchEnvelope']} })
    class_version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LaunchEnvelope']} })
    engine: str = Field(default=..., description="""What does the work, as the class's definition names it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'LaunchEnvelope', 'RunnerClassDefinition']} })
    image_digest: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['CoreRelease', 'Result', 'LaunchEnvelope']} })
    runtime: Runtime = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['StatusRecord', 'LaunchEnvelope']} })
    results_policy: ResultsPolicy = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LaunchEnvelope', 'Settings']} })
    limits: Limits = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'LaunchEnvelope', 'Settings']} })
    paths: ReportPaths = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LaunchEnvelope']} })
    kind: Literal["LaunchEnvelope"] = Field(default="LaunchEnvelope", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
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


class RunnerClassDefinition(Record):
    """
    A class of runner as a contract: what comes back and how it is checked.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef',
                       'KitRef',
                       'KitLeftOff',
                       'RequiredReturn',
                       'CheckResult',
                       'RunnerClassDefinition']} })
    version: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IntentRef', 'RunnerClassDefinition']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Artifact', 'RunnerClassDefinition']} })
    engine: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Result', 'LaunchEnvelope', 'RunnerClassDefinition']} })
    runtimes: list[Runtime] = Field(default=..., description="""Every runtime the class supports; the first is its default.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    latitudes: list[Latitude] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    requires_receipts: bool = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    can_answer_sent_back: bool = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    default_limits: Optional[Limits] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    default_kits: Optional[list[KitRef]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    returns: Optional[list[RequiredReturn]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['RunnerClassDefinition']} })
    kind: Literal["RunnerClassDefinition"] = Field(default="RunnerClassDefinition", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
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


class Settings(Record):
    """
    An installation's settings, kept in its cat-operations.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://berkeleybop.github.io/cat-core/contracts'})

    organization: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    ledger: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    core: CoreRelease = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    host: Optional[Host] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    model: Optional[ModelSettings] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ConformanceReading', 'Settings']} })
    results_policy: ResultsPolicy = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LaunchEnvelope', 'Settings']} })
    limits: PlainLimits = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Brief', 'LaunchEnvelope', 'Settings']} })
    kit_repositories: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    code_repositories: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    look_back_s: Optional[int] = Field(default=None, description="""How far back the blackboard reads on start when it has no reply of its own to start from.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['Settings']} })
    kind: Literal["Settings"] = Field(default="Settings", description="""The class of this structure.""", json_schema_extra = { "linkml_meta": {'designates_type': True, 'domain_of': ['Record']} })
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


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
Record.model_rebuild()
Actor.model_rebuild()
IssueRef.model_rebuild()
IntentRef.model_rebuild()
FileRef.model_rebuild()
ManifestEntry.model_rebuild()
KitRef.model_rebuild()
KitLeftOff.model_rebuild()
Limits.model_rebuild()
RequiredReturn.model_rebuild()
ResultsPolicy.model_rebuild()
ReportPaths.model_rebuild()
Statement.model_rebuild()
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
Manifest.model_rebuild()
ConformanceReading.model_rebuild()
Acceptance.model_rebuild()
Pin.model_rebuild()
StatusRecord.model_rebuild()
Event.model_rebuild()
Reply.model_rebuild()
Ask.model_rebuild()
LogEntry.model_rebuild()
LaunchEnvelope.model_rebuild()
RunnerClassDefinition.model_rebuild()
Settings.model_rebuild()
