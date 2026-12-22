"""One way of calling a model, for the blackboard, the runners, and cat.

    from catcore.model import make
    model = make(settings.model, key)
    answer = model.ask(system, user, json=True)
    answer.text, answer.tokens_in, answer.tokens_out

A caller sees one interface and one kind of failure. Which provider answers
is a setting; what is specific to a provider stays in its own module here.

A failure is a `ModelError` whose `cause` is one of the fixed causes a run
can report about itself (`catcore.contracts.causes`): the provider's own
error text is never passed on.

A caller that gives the model tools takes one step of a conversation at a
time (`step`): what was said so far goes in, and what comes back is text, or
the tools the model wants called with their arguments. The caller calls them
and takes the next step.
"""
from __future__ import annotations

import json as json_module
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from catcore.contracts import model as contracts


@dataclass(frozen=True)
class Answer:
    text: str
    #: The model that answered, as the provider names it.
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    #: How much of `tokens_in` the service had kept from an earlier call.
    tokens_cached: int = 0


class ModelError(Exception):
    """The model could not be asked. `cause` is one of: model-timeout,
    rate-limit, service-error, quota, setup, unknown."""

    def __init__(self, cause: str) -> None:
        super().__init__(cause)
        self.cause = cause


@dataclass(frozen=True)
class Tool:
    """Something the model may ask its caller to do."""

    name: str
    description: str
    #: The JSON Schema of its arguments: an object.
    parameters: dict[str, Any]


@dataclass(frozen=True)
class Call:
    """One tool the model wants called."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class Said:
    """One message of a conversation with a model. `role` is `person` (what
    the model is given to answer), `model` (what it said, or the calls it
    asked for), or `tool` (the result of one call, by the call's id)."""

    role: str
    text: str = ""
    calls: tuple[Call, ...] = ()
    call_id: str = ""


@dataclass(frozen=True)
class Step:
    """What the model gave for one step: text, or calls to make."""

    text: str = ""
    calls: tuple[Call, ...] = ()
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    #: How much of `tokens_in` the service had kept from an earlier call.
    tokens_cached: int = 0


class Model(Protocol):
    def ask(self, system: str, user: str, *, json: bool = False, max_tokens: int = 4000,
            pictures: Sequence[bytes] = ()) -> Answer:
        """One request, one answer. With `json`, the answer is a JSON
        object. `pictures` are PNG files the model is shown with the request."""

    def step(self, system: str, said: Sequence[Said], tools: Sequence[Tool], *, max_tokens: int = 4000) -> Step:
        """One step of a conversation in which the model may call tools.
        With no tools given, the step is text."""

    #: The deployment that turns text into a vector, or empty where the
    #: installation names none. Read before `vectors` is called.
    embeddings: str

    def vectors(self, texts: Sequence[str]) -> list[list[float]]:
        """One vector for each text given, in the same order."""


@dataclass
class Counted:
    """A model that says what each call spent, and otherwise is the model it
    was given.

    For a caller with no turn of its own to count against: the blackboard
    asks what an input meant, whether a Result answers its Brief, and whether
    a hazard directive holds, from four places and never in one bounded
    stretch. It counted none of it, so an installation's own account of what
    it used left the blackboard out entirely (C-BRAIN, 2026-12-20: 31,798
    log entries, not one token among them). `spent` is called with what each
    answer cost; a call that raises is the model's failure and is not
    counted."""

    model: Model
    spent: Callable[[int, int], None]

    @property
    def embeddings(self) -> str:
        return self.model.embeddings

    def ask(self, system: str, user: str, *, json: bool = False, max_tokens: int = 4000,
            pictures: Sequence[bytes] = ()) -> Answer:
        answer = self.model.ask(system, user, json=json, max_tokens=max_tokens, pictures=pictures)
        self.spent(answer.tokens_in, answer.tokens_out)
        return answer

    def step(self, system: str, said: Sequence[Said], tools: Sequence[Tool], *, max_tokens: int = 4000) -> Step:
        made = self.model.step(system, said, tools, max_tokens=max_tokens)
        self.spent(made.tokens_in, made.tokens_out)
        return made

    def vectors(self, texts: Sequence[str]) -> list[list[float]]:
        return self.model.vectors(texts)


def make(settings: contracts.ModelSettings, key: str, *, timeout_s: float = 420, retries: int = 2) -> Model:
    """The model an installation's settings name."""
    if settings.provider == "azure-openai":
        api = getattr(settings, "api", None)
        if str(getattr(api, "value", api) or "") == "responses":
            from .responses import ResponsesModel

            return ResponsesModel(settings, key, timeout_s=timeout_s, retries=retries)
        from .azure import AzureOpenAIModel

        return AzureOpenAIModel(settings, key, timeout_s=timeout_s, retries=retries)
    raise ModelError("setup")


def ask_json(model: Model, system: str, user: str, *, max_tokens: int = 4000, attempts: int = 2) -> dict[str, Any]:
    """Ask for a JSON object, and ask again when what comes back is not one."""
    for _ in range(attempts):
        answer = model.ask(system, user, json=True, max_tokens=max_tokens)
        try:
            data = json_module.loads(answer.text)
        except ValueError:
            continue
        if isinstance(data, dict):
            return data
    raise ModelError("no-output")


@dataclass
class Scripted:
    """A model for tests: it gives the answers it was handed, in order, or
    what a function makes of the request."""

    answers: list[str | Exception] = field(default_factory=list)
    respond: Callable[[str, str], str] | None = None
    asked: list[tuple[str, str]] = field(default_factory=list)
    #: The pictures each request was given.
    shown: list[tuple[bytes, ...]] = field(default_factory=list)
    name: str = "scripted"
    #: For `step`: each is a `Step`, an error to raise, or a function of what
    #: was said and the tools offered.
    steps: list[Any] = field(default_factory=list)
    #: What each step was given: the system text, what was said, the tools' names.
    stepped: list[tuple[str, tuple[Said, ...], tuple[str, ...]]] = field(default_factory=list)
    #: The deployment that would make vectors. Empty: this model makes none,
    #: and cat keeps no index.
    embeddings: str = ""
    #: Each text a vector was asked for.
    embedded: list[str] = field(default_factory=list)

    def vectors(self, texts: Sequence[str]) -> list[list[float]]:
        """A vector per text: the letters counted, which is enough to make
        near things near. Scripted only, and never a model's own."""
        if not self.embeddings:
            raise ModelError("setup")
        self.embedded += list(texts)
        return [[float(one.lower().count(letter)) for letter in "abcdefghijklmnopqrstuvwxyz"] for one in texts]

    def step(self, system: str, said: Sequence[Said], tools: Sequence[Tool], *, max_tokens: int = 4000) -> Step:
        self.stepped.append((system, tuple(said), tuple(tool.name for tool in tools)))
        if not self.steps:
            raise ModelError("no-output")
        given = self.steps.pop(0)
        if callable(given):
            given = given(tuple(said), tuple(tools))
        if isinstance(given, Exception):
            raise given
        return given if isinstance(given, Step) else Step(text=str(given), model="scripted")

    def ask(self, system: str, user: str, *, json: bool = False, max_tokens: int = 4000,
            pictures: Sequence[bytes] = ()) -> Answer:
        self.asked.append((system, user))
        self.shown.append(tuple(pictures))
        if self.respond is not None:
            return Answer(text=self.respond(system, user), model="scripted", tokens_in=10, tokens_out=5)
        if not self.answers:
            raise ModelError("no-output")
        given = self.answers.pop(0)
        if isinstance(given, Exception):
            raise given
        return Answer(text=given, model="scripted", tokens_in=10, tokens_out=5)
