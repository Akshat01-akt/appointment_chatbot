import json
from typing import Any

from httpx import AsyncClient
from sqlalchemy import text

from app.ai.providers.base import LLMResponse, ToolCall
from app.ai.providers.factory import set_llm_override
from app.ai.providers.mock import RecordedCall, ScriptedLLM
from app.db.session import get_engine
from tests.helpers import Salon, make_salon

ALL_DAY = [{"weekday": d, "start_time": "00:00:00", "end_time": "23:59:00"} for d in range(7)]


def say(text_: str) -> LLMResponse:
    return LLMResponse(text=text_, stop="end")


def call(name: str, arguments: dict[str, Any], call_id: str = "toolu_1") -> LLMResponse:
    return LLMResponse(
        text="",
        stop="tool_use",
        tool_calls=[ToolCall(call_id, name, arguments)],
        provider_data=None,
    )


def install(script: list[Any], delay: float = 0.0) -> ScriptedLLM:
    llm = ScriptedLLM(script, delay=delay)
    set_llm_override(llm)
    return llm


def last_tool_result(recorded: RecordedCall) -> dict[str, Any]:
    """The JSON the model was just given by its most recent tool call."""
    for message in reversed(recorded.messages):
        if message.role == "tool_results":
            parsed: dict[str, Any] = json.loads(message.tool_results[0].content)
            return parsed
    raise AssertionError("no tool result in history")


async def published_salon(client: AsyncClient, **service: Any) -> Salon:
    salon = await make_salon(client, **service)
    r = await client.post("/api/v1/receptionist/publish")
    assert r.status_code == 200
    return salon


async def open_all_day(salon: Salon) -> None:
    r = await salon.client.put(
        f"/api/v1/staff/{salon.staff_id}/availability", json={"rules": ALL_DAY}
    )
    assert r.status_code == 200


async def slug_of(client: AsyncClient) -> str:
    slug: str = (await client.get("/api/v1/organizations/me")).json()["slug"]
    return slug


async def visitor_chat(
    visitor: AsyncClient, slug: str, message: str, token: str | None = None
) -> dict[str, Any]:
    body: dict[str, Any] = {"message": message}
    if token:
        body["conversation_token"] = token
    r = await visitor.post(f"/api/v1/public/{slug}/chat", json=body)
    assert r.status_code == 200, r.text
    reply: dict[str, Any] = r.json()
    return reply


async def pending_id() -> str | None:
    async with get_engine().connect() as conn:
        value = (
            await conn.execute(
                text(
                    "SELECT state->'pending'->>'id' FROM conversations ORDER BY created_at DESC LIMIT 1"
                )
            )
        ).scalar_one_or_none()
    return None if value is None else str(value)


async def scalar(sql: str) -> Any:
    async with get_engine().connect() as conn:
        return (await conn.execute(text(sql))).scalar_one()
