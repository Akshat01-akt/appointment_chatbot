import json
from typing import Any

import anthropic
import httpx2
import pytest

from app.ai.providers.anthropic_llm import AnthropicLLM
from app.ai.providers.base import LLMError, LLMMessage, ToolCall, ToolResult, ToolSpec
from app.ai.providers.embeddings import EMBEDDING_DIMENSIONS, HashingEmbeddings
from app.ai.providers.mock import KnowledgeOnlyLLM

TOOL = ToolSpec(
    name="list_services",
    description="List services",
    input_schema={"type": "object", "properties": {}, "additionalProperties": False},
)


def _client(handler: Any) -> anthropic.AsyncAnthropic:
    return anthropic.AsyncAnthropic(
        api_key="test-key",
        max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )


def _reply(content: list[dict[str, Any]], stop_reason: str) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-opus-5-5",
            "content": content,
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 11, "output_tokens": 7},
        },
    )


async def test_embeddings_are_normalised_deterministic_and_lexically_similar() -> None:
    emb = HashingEmbeddings()
    a, b, c = await emb.embed(
        ["haircut price list", "How much are haircuts?", "parking is behind the building"]
    )
    assert len(a) == EMBEDDING_DIMENSIONS
    assert sum(x * x for x in a) == pytest.approx(1.0)
    assert await emb.embed(["haircut price list"]) == [a]

    def cos(x: list[float], y: list[float]) -> float:
        return sum(i * j for i, j in zip(x, y, strict=True))

    assert cos(a, b) > 0.4 > cos(a, c)


async def test_knowledge_only_llm_answers_from_excerpts_or_admits_it_does_not_know() -> None:
    llm = KnowledgeOnlyLLM()
    asked = [LLMMessage(role="user", text="hours?")]
    prompt = (
        "rules mention <excerpt> tags here.\n"
        "Reference material found for the latest customer message (may be empty):\n"
        '<excerpt source="Hours">\nWe open at 9.\n</excerpt>'
    )
    found = await llm.complete(system=prompt, messages=asked, tools=[], max_tokens=100)
    assert found.text == "We open at 9."
    nothing = await llm.complete(system="no knowledge", messages=asked, tools=[], max_tokens=100)
    assert "don't have" in nothing.text


async def test_knowledge_only_llm_never_echoes_the_rules_of_the_system_prompt() -> None:
    from datetime import UTC, datetime
    from uuid import uuid4

    from app.ai.prompts.system import build_system_prompt
    from app.models.conversation import ReceptionistConfig
    from app.models.organization import Organization
    from app.repositories.knowledge import SearchHit

    org = Organization(name="Lotus", slug="lotus", timezone="Asia/Kolkata")
    config = ReceptionistConfig(
        name="Maya", tone="friendly", language="English", handoff_instructions=None
    )
    asked = [LLMMessage(role="user", text="parking?")]
    llm = KnowledgeOnlyLLM()

    empty = build_system_prompt(
        organization=org, config=config, hits=[], now_local=datetime.now(UTC)
    )
    nothing = await llm.complete(system=empty, messages=asked, tools=[], max_tokens=50)
    assert "don't have" in nothing.text and "excerpt" not in nothing.text

    hit = SearchHit(uuid4(), "Parking", "Q: Parking?\nA: Free, behind the salon.", 0.9)
    found = build_system_prompt(
        organization=org, config=config, hits=[hit], now_local=datetime.now(UTC)
    )
    answer = await llm.complete(system=found, messages=asked, tools=[], max_tokens=50)
    assert answer.text == "Free, behind the salon."


async def test_anthropic_adapter_sends_tools_and_parses_text_and_tool_calls() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["path"] = request.url.path
        seen["headers"] = dict(request.headers)
        seen["body"] = json.loads(request.content)
        return _reply(
            [
                {"type": "text", "text": "Let me check."},
                {"type": "tool_use", "id": "toolu_1", "name": "list_services", "input": {}},
            ],
            "tool_use",
        )

    llm = AnthropicLLM(
        _client(handler), model="claude-opus-5-5", effort="low", refusal_fallback=False
    )
    result = await llm.complete(
        system="You are a receptionist.",
        messages=[LLMMessage(role="user", text="What do you offer?")],
        tools=[TOOL],
        max_tokens=500,
    )

    body = seen["body"]
    assert seen["path"] == "/v1/messages"
    assert body["model"] == "claude-opus-5-5" and body["max_tokens"] == 500
    assert body["system"] == "You are a receptionist."
    assert body["output_config"] == {"effort": "low"}
    assert body["tools"][0]["name"] == "list_services"
    assert "tool_choice" not in body  # forced tool use is not allowed on this model
    assert "temperature" not in body
    assert body["messages"] == [{"role": "user", "content": "What do you offer?"}]

    assert result.stop == "tool_use"
    assert result.text == "Let me check."
    assert result.tool_calls == [ToolCall(id="toolu_1", name="list_services", arguments={})]
    assert (result.input_tokens, result.output_tokens) == (11, 7)


async def test_assistant_blocks_and_tool_results_are_replayed_in_one_user_message() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["body"] = json.loads(request.content)
        return _reply([{"type": "text", "text": "We offer haircuts."}], "end_turn")

    llm = AnthropicLLM(_client(handler), model="claude-opus-5-5", refusal_fallback=False)
    raw = [
        {"type": "thinking", "thinking": "", "signature": "sig"},
        {"type": "tool_use", "id": "toolu_1", "name": "list_services", "input": {}},
    ]
    history = [
        LLMMessage(role="user", text="What do you offer?"),
        LLMMessage(
            role="assistant",
            tool_calls=[ToolCall("toolu_1", "list_services", {})],
            provider_data=raw,
        ),
        LLMMessage(
            role="tool_results",
            tool_results=[
                ToolResult("toolu_1", '[{"name":"Haircut"}]'),
                ToolResult("toolu_2", "boom", True),
            ],
        ),
    ]
    result = await llm.complete(system="s", messages=history, tools=[TOOL], max_tokens=300)

    wire = seen["body"]["messages"]
    assert wire[1] == {"role": "assistant", "content": raw}  # replayed untouched
    assert wire[2]["role"] == "user" and len(wire[2]["content"]) == 2
    assert wire[2]["content"][0] == {
        "type": "tool_result",
        "tool_use_id": "toolu_1",
        "content": '[{"name":"Haircut"}]',
    }
    assert wire[2]["content"][1]["is_error"] is True
    assert result.stop == "end" and result.text == "We offer haircuts."


async def test_refusal_and_truncation_are_reported_not_hidden() -> None:
    replies = iter(
        [_reply([], "refusal"), _reply([{"type": "text", "text": "Partial"}], "max_tokens")]
    )
    llm = AnthropicLLM(_client(lambda _: next(replies)), model="m", refusal_fallback=False)
    assert (
        await llm.complete(system="s", messages=[LLMMessage("user", "x")], tools=[], max_tokens=9)
    ).stop == "refusal"
    cut = await llm.complete(system="s", messages=[LLMMessage("user", "x")], tools=[], max_tokens=9)
    assert cut.stop == "max_tokens" and cut.text == "Partial"


async def test_refusal_fallback_uses_the_documented_beta_request_shape() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["beta"] = request.headers.get("anthropic-beta")
        seen["body"] = json.loads(request.content)
        return _reply([{"type": "text", "text": "ok"}], "end_turn")

    llm = AnthropicLLM(_client(handler), model="claude-opus-5-5", refusal_fallback=True)
    await llm.complete(system="s", messages=[LLMMessage("user", "x")], tools=[], max_tokens=50)
    assert "server-side-fallback-2026-07-01" in seen["beta"]
    assert seen["body"]["fallbacks"] == "default"


async def test_provider_errors_become_llm_error() -> None:
    llm = AnthropicLLM(
        _client(
            lambda _: httpx2.Response(
                429,
                json={
                    "type": "error",
                    "error": {"type": "rate_limit_error", "message": "slow down"},
                },
            )
        ),
        model="m",
        refusal_fallback=False,
    )
    with pytest.raises(LLMError, match="RateLimitError"):
        await llm.complete(system="s", messages=[LLMMessage("user", "x")], tools=[], max_tokens=9)
