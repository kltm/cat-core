"""OpenAI models served from Azure, by key.

The request is the chat-completions one the existing pipeline makes, with
`max_completion_tokens` and no temperature, which is what the reasoning
models accept. Everything specific to Azure is in this file.
"""
from __future__ import annotations

import json as json_module
from collections.abc import Sequence

from catcore.contracts import model as contracts

from . import Answer, Call, ModelError, Said, Step, Tool


def _cause(err: Exception) -> str:
    """One of the fixed causes, from the client's own classes of error."""
    import openai

    if isinstance(err, openai.APITimeoutError):
        return "model-timeout"
    if isinstance(err, openai.RateLimitError):
        return "quota" if "insufficient_quota" in str(err) else "rate-limit"
    if isinstance(err, openai.APIConnectionError | openai.InternalServerError):
        return "service-error"
    if isinstance(err, openai.AuthenticationError | openai.PermissionDeniedError | openai.NotFoundError):
        return "setup"
    return "unknown"


#: The least any one call is given, whatever the caller asks for. A caller
#: sizes `max_tokens` by how long the answer should be, which is right for a
#: model that answers straight away and wrong for a reasoning deployment,
#: where the budget is spent on reasoning *first* and an answer appears only
#: if room is left. Too small does not shorten the answer: it returns an
#: empty string, which reads as the model having nothing to say.
#:
#: That is not hypothetical. `reading.holds` asked for one boolean with 200,
#: and on C-BRAIN's `gpt-5.5` every call came back empty with all 200 spent.
#: A hazard directive that cannot be read stops the work, so **no request
#: whose text reached that check could be enacted** -- 116 failures across
#: eight records, read as a fault in the records rather than in the call
#: (2026-12-16). Measured there, the same reading spends 120 to 444 tokens.
#:
#: A floor costs nothing: `max_completion_tokens` is a ceiling, and what is
#: paid for is what is produced. So it is set well above any reading this
#: system makes, and a caller that wants more still gets more.
ROOM_TO_THINK = 4000


class AzureOpenAIModel:
    def __init__(self, settings: contracts.ModelSettings, key: str, *, timeout_s: float, retries: int) -> None:
        if not key:
            raise ModelError("setup")
        from openai import AzureOpenAI

        self._deployment = settings.deployment
        #: The deployment that turns text into a vector, where the settings
        #: name one. A different deployment from the one that answers.
        self.embeddings = getattr(settings, "embeddings", None) or ""
        #: What a record of a call names as the model.
        self.name = settings.deployment
        self._client = AzureOpenAI(
            api_key=key,
            azure_endpoint=settings.endpoint.rstrip("/"),
            api_version=settings.api_version,
            timeout=timeout_s,
            max_retries=retries,
        )

    def vectors(self, texts: Sequence[str]) -> list[list[float]]:
        """One vector for each text, from the deployment the settings name
        for it. The caller paces this: a run of them is one request."""
        import openai

        if not self.embeddings:
            raise ModelError("setup")
        if not texts:
            return []
        try:
            answer = self._client.embeddings.create(model=self.embeddings, input=list(texts))
        except openai.OpenAIError as err:
            raise ModelError(_cause(err)) from None
        return [one.embedding for one in sorted(answer.data, key=lambda one: one.index)]

    def ask(self, system: str, user: str, *, json: bool = False, max_tokens: int = 4000,
            pictures: Sequence[bytes] = ()) -> Answer:
        import base64

        import openai

        said: str | list = user
        if pictures:
            said = [{"type": "text", "text": user},
                    *({"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(one).decode()}}
                      for one in pictures)]
        request: dict = {
            "model": self._deployment,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": said}],
            "max_completion_tokens": max(max_tokens, ROOM_TO_THINK),
        }
        if json:
            request["response_format"] = {"type": "json_object"}
        try:
            reply = self._client.chat.completions.create(**request)
        except openai.OpenAIError as err:
            raise ModelError(_cause(err)) from None
        usage = reply.usage
        return Answer(
            text=reply.choices[0].message.content or "",
            model=reply.model or self._deployment,
            tokens_in=getattr(usage, "prompt_tokens", 0) or 0,
            tokens_out=getattr(usage, "completion_tokens", 0) or 0,
        )

    def step(self, system: str, said: Sequence[Said], tools: Sequence[Tool], *, max_tokens: int = 4000) -> Step:
        import openai

        request: dict = {
            "model": self._deployment,
            "messages": [{"role": "system", "content": system}, *(_message(one) for one in said)],
            "max_completion_tokens": max(max_tokens, ROOM_TO_THINK),
        }
        if tools:
            request["tools"] = [
                {"type": "function",
                 "function": {"name": tool.name, "description": tool.description, "parameters": tool.parameters}}
                for tool in tools
            ]
        try:
            reply = self._client.chat.completions.create(**request)
        except openai.OpenAIError as err:
            raise ModelError(_cause(err)) from None
        message = reply.choices[0].message
        usage = reply.usage
        return Step(
            text=message.content or "",
            calls=tuple(Call(id=call.id, name=call.function.name, arguments=_arguments(call.function.arguments))
                        for call in (message.tool_calls or [])),
            model=reply.model or self._deployment,
            tokens_in=getattr(usage, "prompt_tokens", 0) or 0,
            tokens_out=getattr(usage, "completion_tokens", 0) or 0,
        )


def _arguments(text: str | None) -> dict:
    """A call's arguments as the model wrote them. What is not a JSON object
    is no arguments: the tool then says what it lacks."""
    try:
        made = json_module.loads(text or "{}")
    except ValueError:
        return {}
    return made if isinstance(made, dict) else {}


def _message(one: Said) -> dict:
    """One message in the form the chat-completions request takes."""
    if one.role == "tool":
        return {"role": "tool", "tool_call_id": one.call_id, "content": one.text}
    if one.role == "model":
        made: dict = {"role": "assistant", "content": one.text or None}
        if one.calls:
            made["tool_calls"] = [
                {"id": call.id, "type": "function",
                 "function": {"name": call.name, "arguments": json_module.dumps(call.arguments)}}
                for call in one.calls
            ]
        return made
    return {"role": "user", "content": one.text}
