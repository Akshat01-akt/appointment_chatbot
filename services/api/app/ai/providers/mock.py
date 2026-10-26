import asyncio
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from app.ai.providers.base import LLMError, LLMMessage, LLMResponse, ToolSpec


@dataclass
class RecordedCall:
    system: str
    messages: list[LLMMessage]
    tools: list[ToolSpec]
    max_tokens: int


@dataclass
class ScriptedLLM:
    """Plays back a fixed script of responses and records every call. For tests."""

    script: list[LLMResponse | Callable[[RecordedCall], LLMResponse] | Exception]
    calls: list[RecordedCall] = field(default_factory=list)
    delay: float = 0.0  # seconds to "think", to exercise overlapping requests

    async def complete(
        self, *, system: str, messages: list[LLMMessage], tools: list[ToolSpec], max_tokens: int
    ) -> LLMResponse:
        call = RecordedCall(system, list(messages), list(tools), max_tokens)
        self.calls.append(call)
        if self.delay:
            await asyncio.sleep(self.delay)
        if not self.script:
            raise AssertionError("ScriptedLLM ran out of scripted responses")
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step(call) if callable(step) else step


class KnowledgeOnlyLLM:
    """Development default when no API key is set.

    It cannot book, reschedule or reason. It answers with the best matching knowledge excerpt that
    the orchestrator placed in the system prompt, or says it does not know.
    """

    async def complete(
        self, *, system: str, messages: list[LLMMessage], tools: list[ToolSpec], max_tokens: int
    ) -> LLMResponse:
        # Only the reference section counts; the rules above it merely mention the tag.
        _, _, reference = system.partition(
            "Reference material found for the latest customer message"
        )
        excerpts = re.findall(
            r'<excerpt source="[^"]*">\s*(.*?)\s*</excerpt>', reference, flags=re.S
        )
        if not messages or messages[-1].role != "user":
            raise LLMError("KnowledgeOnlyLLM expects a customer message")
        if excerpts:
            best = excerpts[0]
            answer = best.split("\nA: ", 1)[1] if "\nA: " in best else best  # FAQ: just the answer
            return LLMResponse(text=answer[:600])
        return LLMResponse(
            text=(
                "I don't have that information. "
                "Set ANTHROPIC_API_KEY to enable the full receptionist."
            )
        )
