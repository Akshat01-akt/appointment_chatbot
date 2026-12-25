import json
from typing import Any

import httpx
import openai

from app.ai.providers.embeddings import OpenAIEmbeddings


async def test_openai_embeddings_ask_for_the_column_size_in_batches() -> None:
    sent: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append(body)
        data = [
            {"object": "embedding", "index": i, "embedding": [float(len(t))] * 256}
            for i, t in enumerate(body["input"])
        ]
        return httpx.Response(
            200,
            json={
                "object": "list",
                "data": data,
                "model": body["model"],
                "usage": {"prompt_tokens": 1, "total_tokens": 1},
            },
        )

    client = openai.AsyncOpenAI(
        api_key="test",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),  # type: ignore[arg-type]
    )
    texts = ["x" * (i % 7 + 1) for i in range(150)]
    vectors = await OpenAIEmbeddings(client).embed(texts)

    assert [v[0] for v in vectors] == [float(len(t)) for t in texts]
    assert [len(b["input"]) for b in sent] == [100, 50]
    assert sent[0]["model"] == "text-embedding-3-small" and sent[0]["dimensions"] == 256
