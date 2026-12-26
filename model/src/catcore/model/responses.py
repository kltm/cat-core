"""OpenAI models served from Azure, asked by the Responses request, through
the client the runners call through.

Some deployments take a function tool by no other request: they refuse one
on chat-completions. On the first installation's account both of its newer
deployments do (2026-12-21), which is what kept cat on the one deployment
every run shares.

It is also the system's one model client reaching cat: `langchain-openai`,
which the runners already use, so that a retry, a timeout, or a fix is the
same everywhere. What a caller sees is what `azure.py` gives, and `chat` is
the client itself, for an agent framework that takes one.

A conversation is rebuilt from plain parts at each step, with none of the
service's own item ids, because the thread is kept by the caller and not by
the service. A reasoning model then reasons afresh at each step, as it did
on chat-completions.
"""
from __future__ import annotations

import base64
from collections.abc import Sequence
from typing import Any

from catcore.contracts import model as contracts

from . import Answer, Call, ModelError, Said, Step, Tool
from .azure import AzureOpenAIModel


class ResponsesModel(AzureOpenAIModel):
    """The same deployment settings, asked by the Responses request. The
    embeddings, which are another deployment and another request, are the
    parent's."""

    def __init__(self, settings: contracts.ModelSettings, key: str, *, timeout_s: float, retries: int) -> None:
        super().__init__(settings, key, timeout_s=timeout_s, retries=retries)
        try:
            from langchain_openai import AzureChatOpenAI
        except ImportError:
            raise ModelError("setup") from None
        # No temperature is named: the reasoning models take only their own.
        self.chat: Any = AzureChatOpenAI(
            api_key=key, azure_endpoint=settings.endpoint.rstrip("/"), azure_deployment=settings.deployment,
            api_version=settings.api_version, timeout=timeout_s, max_retries=retries, use_responses_api=True)

    def _asks(self, chat: Any, messages: list[Any], max_tokens: int) -> tuple[Any, int, int, int, bool]:
        """One call: the reply, what it and any cut-short calls before it
        took in, gave out, and had kept, and whether it was cut short."""
        reply, earlier, cut_short = self._with_room(
            lambda room: chat.invoke(messages, max_tokens=room), max_tokens, _cut_short)
        spent = [_spent(one) for one in (*earlier, reply)]
        return (reply, sum(one[0] for one in spent), sum(one[1] for one in spent),
                sum(one[2] for one in spent), cut_short)

    def ask(self, system: str, user: str, *, json: bool = False, max_tokens: int = 4000,
            pictures: Sequence[bytes] = ()) -> Answer:
        from langchain_core.messages import HumanMessage, SystemMessage

        said: Any = user
        if pictures:
            said = [{"type": "text", "text": user},
                    *({"type": "image_url",
                       "image_url": {"url": "data:image/png;base64," + base64.b64encode(one).decode()}}
                      for one in pictures)]
        chat = self.chat.bind(response_format={"type": "json_object"}) if json else self.chat
        reply, tokens_in, tokens_out, cached, cut_short = self._asks(
            chat, [SystemMessage(system), HumanMessage(said)], max_tokens)
        return Answer(text=_text(reply), model=_named(reply) or self._deployment,
                      tokens_in=tokens_in, tokens_out=tokens_out, tokens_cached=cached, cut_short=cut_short)

    def step(self, system: str, said: Sequence[Said], tools: Sequence[Tool], *, max_tokens: int = 4000) -> Step:
        from langchain_core.messages import SystemMessage

        messages = [SystemMessage(system), *(made for one in said if (made := _message(one)) is not None)]
        chat = self.chat.bind_tools([
            {"type": "function",
             "function": {"name": tool.name, "description": tool.description, "parameters": tool.parameters}}
            for tool in tools]) if tools else self.chat
        reply, tokens_in, tokens_out, cached, cut_short = self._asks(chat, messages, max_tokens)
        calls = [Call(id=str(call.get("id") or ""), name=str(call.get("name") or ""),
                      arguments=call["args"] if isinstance(call.get("args"), dict) else {})
                 for call in (getattr(reply, "tool_calls", None) or [])]
        # A call whose arguments were not a JSON object is still a call, with
        # no arguments: the tool then says what it lacks.
        calls += [Call(id=str(call.get("id") or ""), name=str(call.get("name") or ""), arguments={})
                  for call in (getattr(reply, "invalid_tool_calls", None) or [])]
        return Step(text=_text(reply), calls=tuple(one for one in calls if one.id and one.name),
                    model=_named(reply) or self._deployment,
                    tokens_in=tokens_in, tokens_out=tokens_out, tokens_cached=cached, cut_short=cut_short)


def _message(one: Said) -> Any:
    """One message in the client's own form, or None for a model's turn that
    said nothing and called nothing, which the request has no place for."""
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

    if one.role == "tool":
        return ToolMessage(content=one.text, tool_call_id=one.call_id)
    if one.role == "model":
        if not one.text and not one.calls:
            return None
        return AIMessage(content=one.text or "", tool_calls=[
            {"name": call.name, "args": call.arguments, "id": call.id, "type": "tool_call"} for call in one.calls])
    return HumanMessage(one.text)


def _text(reply: Any) -> str:
    """What the model wrote. The Responses request gives its answer in
    blocks, of which only the text ones are words for a reader."""
    content = getattr(reply, "content", "")
    if isinstance(content, str):
        return content
    return "".join(str(block.get("text") or "") for block in content
                   if isinstance(block, dict) and block.get("type") == "text")


def _spent(reply: Any) -> tuple[int, int, int]:
    """What the call took in, gave out, and how much of what it took in the
    service had kept from an earlier call."""
    usage = getattr(reply, "usage_metadata", None) or {}
    details = usage.get("input_token_details") or {}
    return (int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0),
            int(details.get("cache_read") or 0))


def _cut_short(reply: Any) -> bool:
    """Whether the model used all the room it had and was stopped there, as
    the client reports it for either request form."""
    meta = getattr(reply, "response_metadata", None) or {}
    details = meta.get("incomplete_details")
    reason = details.get("reason") if isinstance(details, dict) else None
    return meta.get("finish_reason") == "length" or reason == "max_output_tokens"


def _named(reply: Any) -> str:
    meta = getattr(reply, "response_metadata", None) or {}
    return str(meta.get("model_name") or meta.get("model") or "")
