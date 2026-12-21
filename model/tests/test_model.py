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
