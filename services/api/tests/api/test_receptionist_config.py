from httpx import AsyncClient

from tests.helpers import ClientFactory, register


async def test_default_config_is_a_draft_and_can_be_edited(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    config = (await client.get("/api/v1/receptionist")).json()
    assert config["status"] == "draft" and config["published_at"] is None
    assert config["name"] == "Receptionist"

    updated = await client.put(
        "/api/v1/receptionist",
        json={
            "name": "Maya",
            "greeting": "Welcome to Alpha!",
            "tone": "professional",
            "language": "English",
        },
    )
    assert updated.status_code == 200
    assert (updated.json()["name"], updated.json()["tone"]) == ("Maya", "professional")
    assert (await client.get("/api/v1/receptionist")).json()["greeting"] == "Welcome to Alpha!"


async def test_publish_and_pause_change_status(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    published = (await client.post("/api/v1/receptionist/publish")).json()
    assert published["status"] == "published" and published["published_at"]
    assert (await client.post("/api/v1/receptionist/pause")).json()["status"] == "paused"


async def test_invalid_config_is_rejected(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    for body in [{"tone": "sarcastic"}, {"name": ""}, {"greeting": "x" * 501}]:
        assert (await client.put("/api/v1/receptionist", json=body)).status_code == 422, body


async def test_each_organization_has_its_own_config(client_factory: ClientFactory) -> None:
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    await a.put("/api/v1/receptionist", json={"name": "Maya"})
    await a.post("/api/v1/receptionist/publish")

    other = (await b.get("/api/v1/receptionist")).json()
    assert other["name"] == "Receptionist" and other["status"] == "draft"
    assert (await client_factory().get("/api/v1/receptionist")).status_code == 401
