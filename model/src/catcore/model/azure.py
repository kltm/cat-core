"""OpenAI models served from Azure, by key.

The request is the chat-completions one the existing pipeline makes, with
`max_completion_tokens` and no temperature, which is what the reasoning
models accept. Everything specific to Azure is in this file.
"""
from __future__ import annotations

import json as json_module
import re
from collections.abc import Callable, Sequence
from typing import Any

from catcore.contracts import model as contracts

from . import Answer, Call, ModelError, Said, Step, Tool, said_of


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


#: Room every call is given to reason in, on top of the room its caller asks
#: for the answer. A caller sizes `max_tokens` by how long the answer should
#: be, which is right for a model that answers straight away and wrong for a
#: reasoning deployment, where the budget is spent on reasoning *first* and
#: an answer appears only if room is left. Too small does not shorten the
#: answer: it returns an empty string, which reads as the model having
#: nothing to say.
#:
#: This was first a floor of 4000 under every call, after `reading.holds`
#: asked for one boolean with 200 and every call came back empty with all
#: 200 spent: no request whose text reached that check could be enacted,
#: 116 failures across eight records (C-BRAIN, 2026-12-16). A floor fixes
#: only the callers beneath it. The call that composes a Researcher's answer
#: asks for 6000, and on a Brief that wanted a table of quotations the model
#: reasoned for 2000 to 4000 tokens and wrote 2800 to 3700 more: of four
#: calls with a ceiling of 6000 two came back empty with all of it spent on
#: reasoning, and with two tries a run, two runs of three ended `no-output`
#: with nothing to show for the pages they had read (requests 170 and 172,
#: 2026-12-25; replayed on the kept pages to measure it). So the caller's
#: figure is the room for the answer, and this is added to it.
#:
#: It costs nothing: `max_completion_tokens` is a ceiling, and what is paid
#: for is what is produced.
ROOM_TO_THINK = 16_000

#: How many times one call is made while the model is cut short for room,
#: each time with twice the room of the last. A cut-short answer asked for
#: again with the same room is the same throw of the dice.
ROOMS = 3

#: How a deployment says the most it writes in one call, when asked for more.
_AT_MOST = re.compile(r"at most (\d+) (?:completion|output) tokens")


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
        #: The most this deployment writes in one call, once it has said so.
        self._most: int | None = None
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
            raise ModelError(_cause(err), said_of(err)) from None
        return [one.embedding for one in sorted(answer.data, key=lambda one: one.index)]

    def _with_room(self, asks: Callable[[int], Any], max_tokens: int,
                   cut_short: Callable[[Any], bool]) -> tuple[Any, list[Any], bool]:
        """Make one call with room to reason as well as to answer, and make
        it again with twice the room when the model used all it had. A
        deployment is never asked for more than it has said it writes.

        Gives the last reply, the replies before it (each cut short, and
        paid for), and whether the last was cut short as well."""
        import openai

        room, earlier, learned = max_tokens + ROOM_TO_THINK, [], False
        while True:
            if self._most is not None:
                room = min(room, self._most)
            try:
                reply = asks(room)
            except openai.BadRequestError as err:
                most = _AT_MOST.search(str(getattr(err, "message", None) or err))
                if most is None or learned:
                    raise ModelError(_cause(err), said_of(err)) from None
                self._most, learned = int(most.group(1)), True
                continue
            except openai.OpenAIError as err:
                raise ModelError(_cause(err), said_of(err)) from None
            if not cut_short(reply):
                return reply, earlier, False
            if len(earlier) + 1 >= ROOMS or (self._most is not None and room >= self._most):
                return reply, earlier, True
            earlier.append(reply)
            room *= 2

    def _create(self, request: dict, max_tokens: int) -> tuple[Any, int, int, bool]:
        """One chat-completions call: the reply, what it and any cut-short
        calls before it took in and gave out, and whether it was cut short."""
        reply, earlier, cut_short = self._with_room(
            lambda room: self._client.chat.completions.create(**{**request, "max_completion_tokens": room}),
            max_tokens, lambda made: made.choices[0].finish_reason == "length")
        used = [one.usage for one in (*earlier, reply)]
        return (reply, sum(getattr(one, "prompt_tokens", 0) or 0 for one in used),
                sum(getattr(one, "completion_tokens", 0) or 0 for one in used), cut_short)

    def ask(self, system: str, user: str, *, json: bool = False, max_tokens: int = 4000,
            pictures: Sequence[bytes] = ()) -> Answer:
        import base64

        said: str | list = user
        if pictures:
            said = [{"type": "text", "text": user},
                    *({"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(one).decode()}}
                      for one in pictures)]
        request: dict = {
            "model": self._deployment,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": said}],
        }
        if json:
            request["response_format"] = {"type": "json_object"}
        reply, tokens_in, tokens_out, cut_short = self._create(request, max_tokens)
        return Answer(
            text=reply.choices[0].message.content or "",
            model=reply.model or self._deployment,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cut_short=cut_short,
        )

    def step(self, system: str, said: Sequence[Said], tools: Sequence[Tool], *, max_tokens: int = 4000) -> Step:
        request: dict = {
            "model": self._deployment,
            "messages": [{"role": "system", "content": system}, *(_message(one) for one in said)],
        }
        if tools:
            request["tools"] = [
                {"type": "function",
                 "function": {"name": tool.name, "description": tool.description, "parameters": tool.parameters}}
                for tool in tools
            ]
        reply, tokens_in, tokens_out, cut_short = self._create(request, max_tokens)
        message = reply.choices[0].message
        return Step(
            text=message.content or "",
            calls=tuple(Call(id=call.id, name=call.function.name, arguments=_arguments(call.function.arguments))
                        for call in (message.tool_calls or [])),
            model=reply.model or self._deployment,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cut_short=cut_short,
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
