"""OpenAI adapter (Chat Completions API, manual tool loop owned by the orchestrator).

Live behaviour is unverified until it is run with a real OPENAI_API_KEY; the unit tests drive it
through a mocked HTTP transport.
"""

import json
from typing import Any

import openai

from app.ai.providers.base import LLMError, LLMMessage, LLMResponse, StopReason, ToolCall, ToolSpec


def _to_wire(system: str, messages: list[LLMMessage]) -> list[dict[str, Any]]:
    wire: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for m in messages:
        if m.role == "user":
            wire.append({"role": "user", "content": m.text})
        elif m.role == "assistant":
            message: dict[str, Any] = {"role": "assistant", "content": m.text or None}
            if m.tool_calls:
                message["tool_calls"] = [
                    {
                        "id": c.id,
                        "type": "function",
                        "function": {"name": c.name, "arguments": json.dumps(c.arguments)},
                    }
                    for c in m.tool_calls
                ]
            wire.append(message)
        else:  # tool_results: one "tool" message per result
            wire += [
                {
                    "role": "tool",
                    "tool_call_id": r.tool_call_id,
                    "content": f"Error: {r.content}" if r.is_error else r.content,
                }
                for r in m.tool_results
            ]
    return wire


def _parse_arguments(raw: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw)
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


class OpenAILLM:
    def __init__(self, client: openai.AsyncOpenAI, *, model: str) -> None:
        self._client = client
        self._model = model

    async def complete(
        self, *, system: str, messages: list[LLMMessage], tools: list[ToolSpec], max_tokens: int
    ) -> LLMResponse:
        params: dict[str, Any] = {
            "model": self._model,
            "max_completion_tokens": max_tokens,
            "messages": _to_wire(system, messages),
        }
        if tools:
            params["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.input_schema,
                    },
                }
                for t in tools
            ]

        try:
            response = await self._client.chat.completions.create(**params)
        except openai.OpenAIError as error:
            raise LLMError(f"{type(error).__name__}: {error}") from error

        if not response.choices:
            raise LLMError("OpenAI returned no choices")
        choice = response.choices[0]
        message = choice.message

        calls = [
            ToolCall(
                id=c.id, name=c.function.name, arguments=_parse_arguments(c.function.arguments)
            )
            for c in message.tool_calls or []
            if c.type == "function"
        ]

        stop: StopReason
        if message.refusal or choice.finish_reason == "content_filter":
            stop = "refusal"
        elif choice.finish_reason == "tool_calls" and calls:
            stop = "tool_use"
        elif choice.finish_reason == "length":
            stop = "max_tokens"
        else:
            stop = "end"

        usage = response.usage
        return LLMResponse(
            text=(message.content or "").strip(),
            tool_calls=calls,
            stop=stop,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
        )
