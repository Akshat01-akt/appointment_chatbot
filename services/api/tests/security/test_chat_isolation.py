from tests.chat_helpers import (
    call,
    install,
    published_salon,
    say,
    slug_of,
    visitor_chat,
)
from tests.helpers import ClientFactory, iso, local_start, register


async def test_tokens_conversations_and_tools_are_confined_to_one_organization(
    client_factory: ClientFactory,
) -> None:
    a, b, visitor = client_factory(), client_factory(), client_factory()
    salon_a = await published_salon(a, lead_time_minutes=0)
    salon_b = await published_salon(b, email="b@example.com", org="Beta Clinic")
    slug_a, slug_b = await slug_of(a), await slug_of(b)
    await a.post(
        "/api/v1/knowledge/documents",
        json={
            "kind": "text",
            "title": "Alpha secret",
            "content": "Alpha's wholesale price is 100 rupees.",
        },
    )

    install([say("hi from alpha")])
    started = await visitor_chat(visitor, slug_a, "hello")
    token = started["conversation_token"]

    # A token only works on the receptionist that issued it.
    install([say("should not run")])
    wrong = await visitor.post(
        f"/api/v1/public/{slug_b}/chat", json={"message": "hi", "conversation_token": token}
    )
    assert wrong.status_code == 404
    history = await visitor.get(
        f"/api/v1/public/{slug_b}/chat/history", headers={"X-Conversation-Token": token}
    )
    assert history.status_code == 404

    # Org B staff cannot see or act on org A's conversation.
    conversation_id = (await a.get("/api/v1/conversations")).json()[0]["id"]
    assert (await b.get("/api/v1/conversations")).json() == []
    assert (await b.get(f"/api/v1/conversations/{conversation_id}")).status_code == 404
    assert (
        await b.post(f"/api/v1/conversations/{conversation_id}/messages", json={"content": "hi"})
    ).status_code == 404
    assert (await b.post(f"/api/v1/conversations/{conversation_id}/resolve")).status_code == 404

    # In org B's chat, a model that names org A's ids still cannot reach org A's data.
    install(
        [
            call(
                "check_availability", {"service_id": salon_a.service_id, "date": "2030-01-07"}, "t1"
            ),
            call(
                "prepare_booking",
                {
                    "service_id": salon_a.service_id,
                    "start_at": iso(local_start(3, 10)),
                    "customer_name": "X",
                    "customer_email": "x@example.com",
                    "consent_to_contact": True,
                },
                "t2",
            ),
            call("search_business_knowledge", {"query": "wholesale price rupees"}, "t3"),
            say("done"),
        ]
    )
    r = await b.post("/api/v1/receptionist/preview", json={"message": "hi"})
    trace = r.json()["tool_trace"]
    assert [e["result"].get("error") for e in trace[:2]] == ["unknown_service", "unknown_service"]
    assert trace[2]["result"]["results"] == []
    assert (await a.get("/api/v1/appointments")).json() == []
    assert salon_b.service_id != salon_a.service_id


async def test_preview_is_staff_only_and_hidden_from_the_customer_inbox(
    client_factory: ClientFactory,
) -> None:
    owner = client_factory()
    await published_salon(owner)
    install([say("preview reply")])
    r = await owner.post("/api/v1/receptionist/preview", json={"message": "hello"})
    assert r.status_code == 200 and r.json()["reply"] == "preview reply"
    conversation_id = r.json()["conversation_id"]

    install([say("second")])
    follow = await owner.post(
        "/api/v1/receptionist/preview",
        json={"message": "again", "conversation_id": conversation_id},
    )
    assert follow.json()["conversation_id"] == conversation_id

    assert (
        await owner.get("/api/v1/conversations")
    ).json() == []  # previews are not customer chats
    assert (
        await client_factory().post("/api/v1/receptionist/preview", json={"message": "x"})
    ).status_code == 401
    await register(client_factory(), "nobody@example.com")  # a user with no organization
    other = client_factory()
    await register(other, "nobody2@example.com")
    assert (
        await other.post("/api/v1/receptionist/preview", json={"message": "x"})
    ).status_code == 403
