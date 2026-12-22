from __future__ import annotations

from pathlib import Path

import pytest
from catcore.contracts import parse
from catcore.model import Counted, ModelError, Scripted, Step, ask_json, make

SETTINGS = parse(
    (Path(__file__).resolve().parents[2] / "contracts/examples/valid/settings.yaml").read_text(), "Settings"
)


def test_the_settings_name_the_model_and_a_key_is_needed() -> None:
    with pytest.raises(ModelError) as caught:
        make(SETTINGS.model, "")
    assert caught.value.cause == "setup"
    assert make(SETTINGS.model, "not-a-real-key") is not None


def test_a_json_answer_is_asked_for_again_when_it_is_not_json() -> None:
    model = Scripted(answers=["not json", '{"passes": true}'])
    assert ask_json(model, "s", "u") == {"passes": True}
    assert len(model.asked) == 2
    with pytest.raises(ModelError) as caught:
        ask_json(Scripted(answers=["[1]", "nope"]), "s", "u")
    assert caught.value.cause == "no-output"


def test_a_failure_is_one_of_the_fixed_causes_and_carries_no_text() -> None:
    import httpx2 as httpx
    import openai
    from catcore.model.azure import _cause

    request = httpx.Request("POST", "https://example.invalid")
    response = httpx.Response(429, request=request)
    assert _cause(openai.APITimeoutError(request=request)) == "model-timeout"
    assert _cause(openai.APIConnectionError(request=request)) == "service-error"
    assert _cause(openai.RateLimitError("slow down", response=response, body=None)) == "rate-limit"
    assert _cause(openai.RateLimitError("insufficient_quota", response=response, body=None)) == "quota"
    assert _cause(ValueError("anything else")) == "unknown"
    assert str(ModelError("rate-limit")) == "rate-limit"


def test_a_step_with_tools_is_text_or_the_calls_the_model_wants() -> None:
    from catcore.model import Call, Said, Step, Tool

    tool = Tool(name="read_request", description="Read one request.", parameters={"type": "object"})
    wanted = Step(calls=(Call(id="c1", name="read_request", arguments={"number": 4}),))
    model = Scripted(steps=[wanted, lambda said, tools: f"{len(said)} said, {tools[0].name} offered", ModelError("quota")])
    said = [Said(role="person", text="How is request 4?")]
    assert model.step("s", said, [tool]) is wanted
    assert model.step("s", said, [tool]).text == "1 said, read_request offered"
    with pytest.raises(ModelError) as caught:
        model.step("s", said, [tool])
    assert caught.value.cause == "quota"
    assert model.stepped[0] == ("s", tuple(said), ("read_request",))


def test_a_conversation_is_given_to_the_provider_in_its_own_form() -> None:
    from catcore.model import Call, Said
    from catcore.model.azure import _arguments, _message

    call = Call(id="c1", name="read_request", arguments={"number": 4})
    assert _message(Said(role="person", text="How is it?")) == {"role": "user", "content": "How is it?"}
    assert _message(Said(role="model", calls=(call,))) == {
        "role": "assistant", "content": None,
        "tool_calls": [{"id": "c1", "type": "function",
                        "function": {"name": "read_request", "arguments": '{"number": 4}'}}]}
    assert _message(Said(role="tool", call_id="c1", text='{"state": "done"}')) == {
        "role": "tool", "tool_call_id": "c1", "content": '{"state": "done"}'}
    # Arguments that are not a JSON object are no arguments.
    assert (_arguments('{"number": 4}'), _arguments("[4]"), _arguments("nope"), _arguments(None)) == (
        {"number": 4}, {}, {}, {})


def test_a_counted_model_says_what_each_call_spent_and_is_otherwise_the_model_it_was_given() -> None:
    """The blackboard has no turn to count against, so the call is the unit."""
    spent: list[tuple[int, int]] = []
    model = Counted(Scripted(answers=['{"holds": false}', ModelError("rate-limit")],
                             steps=[Step(text="a step")]),
                    lambda tokens_in, tokens_out: spent.append((tokens_in, tokens_out)))
    assert ask_json(model, "s", "u") == {"holds": False}
    assert spent == [(10, 5)]
    assert model.step("s", [], []).text == "a step"
    assert len(spent) == 2
    # A call the model could not answer is its failure, and is not counted.
    with pytest.raises(ModelError):
        model.ask("s", "u")
    assert len(spent) == 2


class _Chat:
    """A stand-in for the client: it keeps what it was asked and gives back
    what it was handed, bound or not."""

    def __init__(self, replies: list) -> None:
        self.replies, self.asked, self.bound = replies, [], []

    def bind_tools(self, tools: list) -> _Chat:
        self.bound.append(("tools", tools))
        return self

    def bind(self, **given: object) -> _Chat:
        self.bound.append(("bind", given))
        return self

    def invoke(self, messages: list, **given: object):
        self.asked.append((messages, given))
        made = self.replies.pop(0)
        if isinstance(made, Exception):
            raise made
        return made


def _responses(replies: list):
    from catcore.model.responses import ResponsesModel

    settings = SETTINGS.model.model_copy(update={"api": "responses", "api_version": "2025-04-01-preview"})
    model = make(settings, "not-a-real-key", retries=4)
    assert isinstance(model, ResponsesModel), "the settings choose the request form"
    assert model.chat.use_responses_api and model.chat.max_retries == 4
    model.chat = _Chat(replies)
    return model


def test_a_model_is_asked_by_the_request_its_settings_name() -> None:
    """Some deployments refuse a function tool on chat-completions and take
    one by the Responses request, which is what kept cat on the deployment
    every run shares (2026-12-21). Left out, the request is the one it
    always was."""
    from catcore.model.azure import AzureOpenAIModel
    from catcore.model.responses import ResponsesModel

    assert type(make(SETTINGS.model, "not-a-real-key")) is AzureOpenAIModel
    assert not isinstance(make(SETTINGS.model.model_copy(update={"api": "chat-completions"}), "k"), ResponsesModel)
    with pytest.raises(ModelError):
        make(SETTINGS.model.model_copy(update={"api": "responses"}), "")


def test_the_responses_request_gives_a_caller_what_the_other_does() -> None:
    from catcore.model import Call, Said, Tool
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

    usage = {"input_tokens": 900, "output_tokens": 30, "total_tokens": 930, "input_token_details": {"cache_read": 700}}
    wants = AIMessage(content=[{"type": "function_call", "name": "read_request", "arguments": '{"number": 4}'}],
                      tool_calls=[{"name": "read_request", "args": {"number": 4}, "id": "call_1", "type": "tool_call"}],
                      invalid_tool_calls=[{"name": "go_ahead", "args": "nope", "id": "call_2", "error": "x",
                                           "type": "invalid_tool_call"}],
                      usage_metadata=usage, response_metadata={"model_name": "some-deployment"})
    says = AIMessage(content=[{"type": "reasoning", "summary": []}, {"type": "text", "text": "It is done."}],
                     usage_metadata=usage)
    model = _responses([wants, says])
    tool = Tool(name="read_request", description="Read one request.", parameters={"type": "object"})
    call = Call(id="call_1", name="read_request", arguments={"number": 4})

    first = model.step("Be brief.", [Said(role="person", text="How is request 4?")], [tool], max_tokens=200)
    # The calls come back as calls, and one whose arguments were not an
    # object is still a call, with none.
    assert first.calls == (call, Call(id="call_2", name="go_ahead", arguments={}))
    assert (first.text, first.model) == ("", "some-deployment")
    # What it took in, what it gave, and how much the service had kept.
    assert (first.tokens_in, first.tokens_out, first.tokens_cached) == (900, 30, 700)
    asked, given = model.chat.asked[0]
    assert [type(one) for one in asked] == [SystemMessage, HumanMessage]
    # The least a call is given holds here too: a small ceiling returns
    # nothing from a model that reasons first.
    assert given == {"max_tokens": 4000}
    assert model.chat.bound[0] == ("tools", [{"type": "function", "function": {
        "name": "read_request", "description": "Read one request.", "parameters": {"type": "object"}}}])

    # The conversation is rebuilt from plain parts, and a model's turn that
    # said and called nothing is left out, since the request has no place for it.
    said = [Said(role="person", text="How is request 4?"), Said(role="model", calls=(call,)),
            Said(role="tool", call_id="call_1", text='{"state": "done"}'), Said(role="model")]
    second = model.step("Be brief.", said, [])
    assert (second.text, second.calls) == ("It is done.", ())
    asked, _ = model.chat.asked[1]
    assert [type(one) for one in asked] == [SystemMessage, HumanMessage, AIMessage, ToolMessage]
    assert asked[2].tool_calls[0]["id"] == "call_1" and asked[3].tool_call_id == "call_1"


def test_the_responses_request_answers_one_question_and_fails_as_the_other_does() -> None:
    import httpx
    import openai
    from langchain_core.messages import AIMessage

    refused = openai.RateLimitError("slow down", response=httpx.Response(429, request=httpx.Request("POST", "https://x")),
                                    body=None)
    model = _responses([AIMessage(content='{"ok": true}', usage_metadata={
        "input_tokens": 12, "output_tokens": 4, "total_tokens": 16}), refused])
    answer = model.ask("Answer in JSON.", "Is it so?", json=True, pictures=[b"png-bytes"])
    assert (answer.text, answer.tokens_in, answer.tokens_out, answer.tokens_cached) == ('{"ok": true}', 12, 4, 0)
    assert model.chat.bound[0] == ("bind", {"response_format": {"type": "json_object"}})
    shown = model.chat.asked[0][0][1].content
    assert shown[0] == {"type": "text", "text": "Is it so?"} and shown[1]["image_url"]["url"].startswith("data:image/png;base64,")
    # A failure is one of the fixed causes, and carries none of the provider's text.
    with pytest.raises(ModelError) as caught:
        model.ask("s", "u")
    assert caught.value.cause == "rate-limit" and "slow down" not in str(caught.value)
