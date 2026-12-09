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
"""
from __future__ import annotations

import json as json_module
from collections.abc import Callable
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


class ModelError(Exception):
    """The model could not be asked. `cause` is one of: model-timeout,
    rate-limit, service-error, quota, setup, unknown."""

    def __init__(self, cause: str) -> None:
        super().__init__(cause)
        self.cause = cause


class Model(Protocol):
    def ask(self, system: str, user: str, *, json: bool = False, max_tokens: int = 4000) -> Answer:
        """One request, one answer. With `json`, the answer is a JSON object."""


def make(settings: contracts.ModelSettings, key: str, *, timeout_s: float = 420, retries: int = 2) -> Model:
    """The model an installation's settings name."""
    if settings.provider == "azure-openai":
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
    name: str = "scripted"

    def ask(self, system: str, user: str, *, json: bool = False, max_tokens: int = 4000) -> Answer:
        self.asked.append((system, user))
        if self.respond is not None:
            return Answer(text=self.respond(system, user), model="scripted", tokens_in=10, tokens_out=5)
        if not self.answers:
            raise ModelError("no-output")
        given = self.answers.pop(0)
        if isinstance(given, Exception):
            raise given
        return Answer(text=given, model="scripted", tokens_in=10, tokens_out=5)
