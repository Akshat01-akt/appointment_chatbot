import anthropic
import openai

from app.ai.providers.anthropic_llm import AnthropicLLM
from app.ai.providers.base import EmbeddingProvider, LLMProvider
from app.ai.providers.embeddings import HashingEmbeddings, OpenAIEmbeddings
from app.ai.providers.mock import KnowledgeOnlyLLM
from app.ai.providers.openai_llm import OpenAILLM
from app.core.config import get_settings

# Tests install a scripted provider here instead of going through settings.
_llm_override: LLMProvider | None = None
_llm: LLMProvider | None = None
_embeddings: EmbeddingProvider | None = None


def set_llm_override(provider: LLMProvider | None) -> None:
    global _llm_override
    _llm_override = provider


def get_llm_provider() -> LLMProvider:
    global _llm
    if _llm_override is not None:
        return _llm_override
    if _llm is None:
        settings = get_settings()
        if settings.llm_provider == "anthropic":
            if (
                settings.anthropic_api_key is None
                or not settings.anthropic_api_key.get_secret_value()
            ):
                raise RuntimeError("LLM_PROVIDER=anthropic requires ANTHROPIC_API_KEY")
            _llm = AnthropicLLM(
                anthropic.AsyncAnthropic(
                    api_key=settings.anthropic_api_key.get_secret_value(),
                    timeout=settings.llm_timeout_seconds,
                ),
                model=settings.llm_model,
                effort=settings.llm_effort,
                refusal_fallback=settings.llm_refusal_fallback,
            )
        elif settings.llm_provider == "openai":
            if settings.openai_api_key is None or not settings.openai_api_key.get_secret_value():
                raise RuntimeError("LLM_PROVIDER=openai requires OPENAI_API_KEY")
            _llm = OpenAILLM(
                openai.AsyncOpenAI(
                    api_key=settings.openai_api_key.get_secret_value(),
                    timeout=settings.llm_timeout_seconds,
                    base_url=settings.openai_base_url or None,
                ),
                model=settings.openai_model,
            )
        else:
            _llm = KnowledgeOnlyLLM()
    return _llm


def get_embedding_provider() -> EmbeddingProvider:
    global _embeddings
    if _embeddings is None:
        settings = get_settings()
        if settings.embeddings_provider == "openai":
            if settings.openai_api_key is None or not settings.openai_api_key.get_secret_value():
                raise RuntimeError("EMBEDDINGS_PROVIDER=openai requires OPENAI_API_KEY")
            _embeddings = OpenAIEmbeddings(
                openai.AsyncOpenAI(
                    api_key=settings.openai_api_key.get_secret_value(),
                    timeout=settings.llm_timeout_seconds,
                )
            )
        else:
            _embeddings = HashingEmbeddings()
    return _embeddings
