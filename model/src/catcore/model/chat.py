"""A model of this system's, as the chat model an agent framework takes.

The frameworks this system runs agents on (LangChain's agent, and the
DeepAgents middleware built for it) take a `BaseChatModel`. This is any
`catcore.model.Model` behind that interface, so that one model object serves
a single call and an agent's loop alike: the installation's own client, with
its fixed causes of failure and its least room to think, and a scripted one
in the tests.

Nothing is decided here. A step of the agent's is one `step` of the model's:
what was said goes in as it was given, and what comes back is text or the
calls the model wants made.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.utils.function_calling import convert_to_openai_tool

from . import Call, Said, Tool


def text_of(content: Any) -> str:
    """The words of a message, whose content is text or blocks of it."""
    if isinstance(content, str):
        return content
    return "".join(str(block.get("text") or "") if isinstance(block, dict) else str(block) for block in content)


def said(message: BaseMessage) -> Said:
    """One message of the framework's, as this system's models are given it."""
    if isinstance(message, ToolMessage):
        return Said(role="tool", call_id=message.tool_call_id, text=text_of(message.content))
    if isinstance(message, AIMessage):
        return Said(role="model", text=text_of(message.content), calls=tuple(
            Call(id=str(call.get("id") or ""), name=call["name"], arguments=dict(call.get("args") or {}))
            for call in message.tool_calls))
    return Said(role="person", text=text_of(message.content))


def message(one: Said) -> BaseMessage:
    """One message of this system's, as the framework is given it."""
    if one.role == "tool":
        return ToolMessage(content=one.text, tool_call_id=one.call_id)
    if one.role == "model":
        return AIMessage(content=one.text, tool_calls=[
            {"name": call.name, "args": call.arguments, "id": call.id, "type": "tool_call"} for call in one.calls])
    return HumanMessage(one.text)


class Chat(BaseChatModel):
    """`model`, as a chat model. The tools it is bound with are offered at
    each step, by their names, descriptions, and parameters."""

    model: Any

    @property
    def _llm_type(self) -> str:
        return "catcore"

    def bind_tools(self, tools: Sequence[Any], *, tool_choice: Any = None,
                   **kwargs: Any) -> Runnable[Any, AIMessage]:
        return super().bind(tools=[convert_to_openai_tool(tool) for tool in tools], **kwargs)

    def _generate(self, messages: list[BaseMessage], stop: list[str] | None = None,
                  run_manager: CallbackManagerForLLMRun | None = None,
                  **kwargs: Any) -> ChatResult:
        system = "\n\n".join(text_of(one.content) for one in messages if isinstance(one, SystemMessage))
        offered = [Tool(name=one["function"]["name"], description=one["function"].get("description") or "",
                        parameters=one["function"].get("parameters") or {"type": "object"})
                   for one in kwargs.get("tools") or []]
        step = self.model.step(system, [said(one) for one in messages if not isinstance(one, SystemMessage)], offered)
        made = AIMessage(
            content=step.text,
            tool_calls=[{"name": call.name, "args": call.arguments, "id": call.id, "type": "tool_call"}
                        for call in step.calls],
            usage_metadata={"input_tokens": step.tokens_in, "output_tokens": step.tokens_out,
                            "total_tokens": step.tokens_in + step.tokens_out,
                            "input_token_details": {"cache_read": getattr(step, "tokens_cached", 0)}},
            response_metadata={"model_name": step.model})
        return ChatResult(generations=[ChatGeneration(message=made)])
