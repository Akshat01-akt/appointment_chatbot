"""Claude adapter (Anthropic Messages API, manual tool loop owned by the orchestrator).

Live behaviour is unverified until it is run with a real ANTHROPIC_API_KEY; the unit tests drive it
through a mocked HTTP transport.
"""

from typing import Any

import anthropic

from app.ai.providers.base import LLMError, LLMMessage, LLMResponse, StopReason, ToolCall, ToolSpec

FALLBACK_BETA = "server-side-fallback-2026-07-01"


def _to_wire(messages: list[LLMMessage]) -> list[dict[str, Any]]:
    wire: list[dict[str, Any]] = []
    for m in messages:
        if m.role == "user":
            wire.append({"role": "user", "content": m.text})
        elif m.role == "assistant":
            if m.provider_data is not None:
                # Replay exactly what the model produced (thinking blocks must not be edited).
                wire.append({"role": "assistant", "content": m.provider_data})
            else:
                blocks: list[dict[str, Any]] = []
                if m.text:
                    blocks.append({"type": "text", "text": m.text})
                blocks += [
                    {"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments}
                    for c in m.tool_calls
                ]
                wire.append({"role": "assistant", "content": blocks})
        else:  # tool_results: all results of one assistant turn go in a single user message
            wire.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": r.tool_call_id,
                            "content": r.content,
                            **({"is_error": True} if r.is_error else {}),
                        }
                        for r in m.tool_results
                    ],
                }
            )
    return wire


class AnthropicLLM:
    def __init__(
        self,
        client: anthropic.AsyncAnthropic,
        *,
        model: str,
        effort: str | None = None,
        refusal_fallback: bool = True,
    ) -> None:
        self._client = client
        self._model = model
        self._effort = effort
        self._refusal_fallback = refusal_fallback

    async def complete(
        self, *, system: str, messages: list[LLMMessage], tools: list[ToolSpec], max_tokens: int
    ) -> LLMResponse:
        params: dict[str, Any] = {
            "model": self._model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": _to_wire(messages),
        }
        if tools:
            params["tools"] = [
                {"name": t.name, "description": t.description, "input_schema": t.input_schema}
                for t in tools
            ]
        if self._effort:
            params["output_config"] = {"effort": self._effort}

        try:
            if self._refusal_fallback:
                response = await self._client.beta.messages.create(
                    betas=[FALLBACK_BETA], fallbacks="default", **params
                )
            else:
                response = await self._client.messages.create(**params)
        except anthropic.APIError as error:
            raise LLMError(f"{type(error).__name__}: {error}") from error

        text_parts: list[str] = []
        calls: list[ToolCall] = []
        for block in response.content:
            if block.type == "text":
                text_parts.append(block.text)
            elif block.type == "tool_use":
                arguments = block.input if isinstance(block.input, dict) else {}
                calls.append(ToolCall(id=block.id, name=block.name, arguments=arguments))

        stop: StopReason
        if response.stop_reason == "tool_use":
            stop = "tool_use"
        elif response.stop_reason == "max_tokens":
            stop = "max_tokens"
        elif response.stop_reason == "refusal":
            stop = "refusal"
        else:
            stop = "end"

        return LLMResponse(
            text="".join(text_parts).strip(),
            tool_calls=calls,
            stop=stop,
            provider_data=[b.model_dump(exclude_none=True) for b in response.content],
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )
