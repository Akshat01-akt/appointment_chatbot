from tests.chat_helpers import call, install, published_salon, say, slug_of, visitor_chat
from tests.helpers import ClientFactory


async def test_insights_count_chats_and_list_what_maya_could_not_answer(
    client_factory: ClientFactory,
) -> None:
    owner = client_factory()
    await published_salon(owner)
    slug = await slug_of(owner)

    install([say("We are open nine to five.")])
    await visitor_chat(client_factory(), slug, "when are you open?")
    install([call("request_human_handoff", {"reason": "Asked about insurance"}), say("Ok.")])
    await visitor_chat(client_factory(), slug, "do you take Star Health insurance?")

    r = await owner.get("/api/v1/conversations/insights")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["days"] == 30
    assert body["chats"] == 2
    assert body["handed_to_person"] == 1
    assert body["unanswered"] == [
        {
            "conversation_id": body["unanswered"][0]["conversation_id"],
            "question": "do you take Star Health insurance?",
            "reason": "Asked about insurance",
        }
    ]


async def test_insights_ignore_dashboard_previews_and_other_clinics(
    client_factory: ClientFactory,
) -> None:
    owner, other = client_factory(), client_factory()
    await published_salon(owner)
    await published_salon(other, email="y@example.com", org="Other Salon")
    other_slug = await slug_of(other)

    install([say("Hello!")])
    await visitor_chat(client_factory(), other_slug, "hi")
    await owner.post("/api/v1/receptionist/preview", json={"message": "test"})

    body = (await owner.get("/api/v1/conversations/insights")).json()
    assert body["chats"] == 0 and body["unanswered"] == []


async def test_a_provider_outage_is_not_listed_as_a_question_maya_could_not_answer(
    client_factory: ClientFactory,
) -> None:
    owner = client_factory()
    await published_salon(owner)
    slug = await slug_of(owner)
    install([TimeoutError()])
    await visitor_chat(client_factory(), slug, "what is the price of a root canal?")

    body = (await owner.get("/api/v1/conversations/insights")).json()
    assert body["chats"] == 1 and body["handed_to_person"] == 1
    assert body["unanswered"] == []
