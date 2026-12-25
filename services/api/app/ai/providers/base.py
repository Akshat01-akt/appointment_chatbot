"""Provider-neutral interfaces for language models and embeddings.

The orchestrator talks only to these types. Provider SDK details stay inside each adapter.
"""

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


class LLMError(Exception):
    """The provider failed (network, auth, rate limit, bad reply). Never shown to customers."""


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ToolResult:
    tool_call_id: str
    content: str
    is_error: bool = False


@dataclass
class LLMMessage:
    """One turn. `provider_data` carries the provider's own assistant blocks (e.g. thinking
    blocks) so they can be replayed unchanged within a tool loop."""

    role: Literal["user", "assistant", "tool_results"]
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_results: list[ToolResult] = field(default_factory=list)
    provider_data: Any = None


StopReason = Literal["end", "tool_use", "max_tokens", "refusal"]


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    stop: StopReason = "end"
    provider_data: Any = None
    input_tokens: int = 0
    output_tokens: int = 0


class LLMProvider(Protocol):
    async def complete(
        self,
        *,
        system: str,
        messages: list[LLMMessage],
        tools: list[ToolSpec],
        max_tokens: int,
    ) -> LLMResponse: ...


class EmbeddingProvider(Protocol):
    dimensions: int
    min_score: float  # weakest similarity still worth showing; each method has its own scale

    async def embed(self, texts: list[str]) -> list[list[float]]: ...
