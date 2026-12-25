import json
from typing import Any

import httpx2
import openai
import pytest
from pydantic import SecretStr

from app.ai.providers import factory
from app.ai.providers.base import LLMError, LLMMessage, ToolCall, ToolResult, ToolSpec
from app.ai.providers.openai_llm import OpenAILLM
from app.core.config import Settings

TOOL = ToolSpec(
    name="list_services",
    description="List services",
    input_schema={"type": "object", "properties": {}, "additionalProperties": False},
)


def _client(handler: Any) -> openai.AsyncOpenAI:
    return openai.AsyncOpenAI(
        api_key="test-key",
        max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )


def _reply(message: dict[str, Any], finish_reason: str) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "chatcmpl-1",
            "object": "chat.completion",
            "created": 1,
            "model": "gpt-test",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", **message},
                    "finish_reason": finish_reason,
                }
            ],
            "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18},
        },
    )


async def test_openai_adapter_sends_tools_and_parses_text_and_tool_calls() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["path"] = request.url.path
        seen["body"] = json.loads(request.content)
        return _reply(
            {
                "content": "Let me check.",
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {"name": "list_services", "arguments": "{}"},
                    }
                ],
            },
            "tool_calls",
        )

    llm = OpenAILLM(_client(handler), model="gpt-test")
    result = await llm.complete(
        system="You are a receptionist.",
        messages=[LLMMessage(role="user", text="What do you offer?")],
        tools=[TOOL],
        max_tokens=500,
    )

    body = seen["body"]
    assert seen["path"] == "/v1/chat/completions"
    assert body["model"] == "gpt-test" and body["max_completion_tokens"] == 500
    assert body["messages"] == [
        {"role": "system", "content": "You are a receptionist."},
        {"role": "user", "content": "What do you offer?"},
    ]
    assert body["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "list_services",
                "description": "List services",
                "parameters": TOOL.input_schema,
            },
        }
    ]
    assert result.stop == "tool_use" and result.text == "Let me check."
    assert result.tool_calls == [ToolCall(id="call_1", name="list_services", arguments={})]
    assert (result.input_tokens, result.output_tokens) == (11, 7)


async def test_tool_calls_and_results_are_replayed_as_assistant_and_tool_messages() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["body"] = json.loads(request.content)
        return _reply({"content": "We offer haircuts."}, "stop")

    llm = OpenAILLM(_client(handler), model="gpt-test")
    history = [
        LLMMessage(role="user", text="What do you offer?"),
        LLMMessage(role="assistant", tool_calls=[ToolCall("call_1", "list_services", {"a": 1})]),
        LLMMessage(
            role="tool_results",
            tool_results=[
                ToolResult("call_1", '[{"name":"Haircut"}]'),
                ToolResult("call_2", "boom", True),
            ],
        ),
    ]
    result = await llm.complete(system="s", messages=history, tools=[TOOL], max_tokens=300)

    wire = seen["body"]["messages"]
    assert wire[2] == {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call_1",
                "type": "function",
                "function": {"name": "list_services", "arguments": '{"a": 1}'},
            }
        ],
    }
    assert wire[3] == {"role": "tool", "tool_call_id": "call_1", "content": '[{"name":"Haircut"}]'}
    assert wire[4] == {"role": "tool", "tool_call_id": "call_2", "content": "Error: boom"}
    assert result.stop == "end" and result.text == "We offer haircuts."


async def test_refusal_truncation_and_bad_arguments_are_reported_not_hidden() -> None:
    replies = iter(
        [
            _reply({"content": None, "refusal": "I can't help with that."}, "stop"),
            _reply({"content": "Partial"}, "length"),
            _reply({"content": "Filtered"}, "content_filter"),
            _reply(
                {
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {"name": "list_services", "arguments": "not json"},
                        }
                    ],
                },
                "tool_calls",
            ),
        ]
    )
    llm = OpenAILLM(_client(lambda _: next(replies)), model="m")

    async def ask() -> Any:
        return await llm.complete(
            system="s", messages=[LLMMessage("user", "x")], tools=[], max_tokens=9
        )

    assert (await ask()).stop == "refusal"
    cut = await ask()
    assert cut.stop == "max_tokens" and cut.text == "Partial"
    assert (await ask()).stop == "refusal"
    garbled = await ask()
    assert garbled.stop == "tool_use" and garbled.tool_calls[0].arguments == {}


async def test_provider_errors_become_llm_error() -> None:
    llm = OpenAILLM(
        _client(lambda _: httpx2.Response(401, json={"error": {"message": "bad key"}})),
        model="m",
    )
    with pytest.raises(LLMError, match="AuthenticationError"):
        await llm.complete(system="s", messages=[LLMMessage("user", "x")], tools=[], max_tokens=9)


def _settings(**overrides: Any) -> Settings:
    return Settings(
        _env_file=None,
        database_url="postgresql://u:p@localhost:5432/db",
        redis_url="redis://localhost:6379/0",
        **overrides,
    )


def test_factory_builds_openai_and_requires_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(factory, "_llm", None)
    monkeypatch.setattr(
        factory, "get_settings", lambda: _settings(llm_provider="openai", openai_api_key=None)
    )
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        factory.get_llm_provider()

    monkeypatch.setattr(
        factory,
        "get_settings",
        lambda: _settings(llm_provider="openai", openai_api_key=SecretStr("sk-proj-x")),
    )
    assert isinstance(factory.get_llm_provider(), OpenAILLM)
    monkeypatch.setattr(factory, "_llm", None)


@pytest.mark.parametrize(
    ("configured", "expected"),
    [("", "https://api.openai.com/v1/"), ("https://llm.example/v1", "https://llm.example/v1/")],
)
def test_factory_can_point_at_another_openai_compatible_service(
    monkeypatch: pytest.MonkeyPatch, configured: str, expected: str
) -> None:
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.setattr(factory, "_llm", None)
    monkeypatch.setattr(factory, "_llm_override", None)
    settings = _settings(
        llm_provider="openai", openai_api_key=SecretStr("k"), openai_base_url=configured
    )
    monkeypatch.setattr(factory, "get_settings", lambda: settings)
    llm = factory.get_llm_provider()
    assert isinstance(llm, OpenAILLM)
    assert str(llm._client.base_url) == expected
