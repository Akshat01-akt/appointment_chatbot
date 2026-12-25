"""When a clinic does not offer what a patient asks for, Maya can name other clinics that do.

Only a clinic's public listing is shared (name, address, phone, booking link, what matched); never
another clinic's doctors, patients, prices or emails.
"""

import json
from typing import Any

from httpx import AsyncClient

from tests.chat_helpers import (
    call,
    install,
    last_tool_result,
    published_salon,
    say,
    slug_of,
    visitor_chat,
)
from tests.helpers import ClientFactory, make_salon
from tests.portal_helpers import execute


async def _ask_for(visitor: AsyncClient, slug: str, term: str) -> dict[str, Any]:
    """Chat with the clinic `slug`; the model looks `term` up in other clinics. Returns the result."""
    llm = install([call("find_other_clinics", {"service": term}), say("ok")])
    await visitor_chat(visitor, slug, f"Do you do {term}?")
    return last_tool_result(llm.calls[1])


async def _other_clinic(
    factory: ClientFactory,
    name: str,
    service: str,
    *,
    publish: bool = True,
    title: str | None = None,
    **extra: Any,
) -> tuple[AsyncClient, str]:
    owner = factory()
    salon = await make_salon(
        owner, email=f"{name.split()[0].lower()}@example.com", org=name, name=service, **extra
    )
    branch = (await owner.get("/api/v1/locations")).json()[0]
    await owner.patch(
        f"/api/v1/locations/{branch['id']}",
        json={"address": f"1 {name} Road", "phone": "+91 80 0000 1111"},
    )
    if title:
        made = await owner.post(
            "/api/v1/staff",
            json={"name": "Dr Secret Name", "title": title, "service_ids": [salon.service_id]},
        )
        assert made.status_code == 201, made.text
    if publish:
        assert (await owner.post("/api/v1/receptionist/publish")).status_code == 200
    return owner, await slug_of(owner)


async def _this_clinic(factory: ClientFactory) -> tuple[AsyncClient, str]:
    owner = factory()
    await published_salon(owner, name="Haircut")
    return owner, await slug_of(owner)


async def test_the_model_is_told_about_the_tool_and_the_rule(client_factory: ClientFactory) -> None:
    _, slug = await _this_clinic(client_factory)
    llm = install([say("hello")])
    await visitor_chat(client_factory(), slug, "hi")
    assert "find_other_clinics" in [tool.name for tool in llm.calls[0].tools]
    assert "find_other_clinics" in llm.calls[0].system


async def test_it_names_another_published_clinic_that_offers_the_service(
    client_factory: ClientFactory,
) -> None:
    _, slug = await _this_clinic(client_factory)
    _, beta_slug = await _other_clinic(client_factory, "Beta Dental", "Root Canal Treatment")

    result = await _ask_for(client_factory(), slug, "root canal")

    assert [c["name"] for c in result["clinics"]] == ["Beta Dental"]
    clinic = result["clinics"][0]
    assert clinic["address"] == "1 Beta Dental Road" and clinic["phone"] == "+91 80 0000 1111"
    assert clinic["booking_link"].endswith(f"/book/{beta_slug}")
    assert clinic["offers"] == ["Root Canal Treatment"]


async def test_it_never_lists_the_clinic_the_patient_is_already_talking_to(
    client_factory: ClientFactory,
) -> None:
    owner = client_factory()
    await published_salon(owner, name="Root Canal Treatment")
    slug = await slug_of(owner)
    result = await _ask_for(client_factory(), slug, "root canal")
    assert result["clinics"] == []


async def test_unpublished_and_suspended_clinics_are_not_listed(
    client_factory: ClientFactory,
) -> None:
    _, slug = await _this_clinic(client_factory)
    await _other_clinic(client_factory, "Draft Dental", "Root Canal Treatment", publish=False)
    await _other_clinic(client_factory, "Closed Dental", "Root Canal Treatment")
    await execute("UPDATE organizations SET status = 'suspended' WHERE name = 'Closed Dental'")

    result = await _ask_for(client_factory(), slug, "root canal")

    assert result["clinics"] == []


async def test_only_the_public_listing_is_shared(client_factory: ClientFactory) -> None:
    _, slug = await _this_clinic(client_factory)
    await _other_clinic(client_factory, "Beta Dental", "Root Canal Treatment", price_minor=987654)
    result = await _ask_for(client_factory(), slug, "root canal")

    assert set(result["clinics"][0]) == {"name", "address", "phone", "booking_link", "offers"}
    text = json.dumps(result)
    for private in ("Meera Shah", "beta@example.com", "9876", "owner@example.com"):
        assert private not in text


async def test_it_finds_a_clinic_by_its_doctors_title(client_factory: ClientFactory) -> None:
    _, slug = await _this_clinic(client_factory)
    await _other_clinic(client_factory, "Heart Care", "Consultation", title="Cardiologist")

    result = await _ask_for(client_factory(), slug, "cardiology")

    assert [c["name"] for c in result["clinics"]] == ["Heart Care"]
    assert "Dr Secret Name" not in json.dumps(result)  # the doctor's name stays private


async def test_no_match_says_so_and_a_vague_word_cannot_list_every_clinic(
    client_factory: ClientFactory,
) -> None:
    _, slug = await _this_clinic(client_factory)
    await _other_clinic(client_factory, "Beta Dental", "Root Canal Treatment")
    visitor = client_factory()

    nothing = await _ask_for(visitor, slug, "hair transplant")
    assert nothing["clinics"] == [] and "do not know" in nothing["note"].lower()

    everything = await _ask_for(visitor, slug, "clinic")  # only filler words
    assert everything["clinics"] == []


async def test_at_most_three_clinics_are_returned(client_factory: ClientFactory) -> None:
    _, slug = await _this_clinic(client_factory)
    for name in ("Aaa Dental", "Bbb Dental", "Ccc Dental", "Ddd Dental"):
        await _other_clinic(client_factory, name, "Root Canal Treatment")

    result = await _ask_for(client_factory(), slug, "root canal")

    assert [c["name"] for c in result["clinics"]] == ["Aaa Dental", "Bbb Dental", "Ccc Dental"]


async def test_the_clinic_matching_the_most_words_wins(client_factory: ClientFactory) -> None:
    _, slug = await _this_clinic(client_factory)
    await _other_clinic(client_factory, "Aaa Dental", "Root Canal Treatment")
    await _other_clinic(client_factory, "Zzz Dental", "Root Canal Whitening")  # matches all three

    result = await _ask_for(client_factory(), slug, "root canal whitening")

    assert [c["name"] for c in result["clinics"]] == ["Zzz Dental"]
