from typing import Any

from httpx import AsyncClient

from app.services.email_render import DEFAULTS, TEMPLATE_TYPES
from tests.helpers import ClientFactory, Outbox
from tests.security.test_rbac_and_invitations import _join, _owner

BASE = "/api/v1/organizations/me/email-templates"
BRANDING = "/api/v1/organizations/me/email-branding"
RESET = "forgot_password"


def template(listing: dict[str, Any], kind: str) -> dict[str, Any]:
    found: dict[str, Any] = next(t for t in listing["templates"] if t["type"] == kind)
    return found


async def test_every_template_starts_as_the_platform_default(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    r = await owner.get(BASE)
    assert r.status_code == 200, r.text
    listing = r.json()
    assert [t["type"] for t in listing["templates"]] == list(TEMPLATE_TYPES)
    for t in listing["templates"]:
        assert t["is_custom"] is False
        assert (t["subject"], t["body"]) == DEFAULTS[t["type"]]
        assert t["variables"] and t["name"]
    assert template(listing, RESET)["required"] == ["otp_code"]
    assert (
        listing["branding"]["clinic_name"] == "Alpha Salon"
    )  # falls back to the organization name
    assert listing["branding"]["clinic_website"] is None


async def test_branding_accepts_nothing_at_all(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    r = await owner.put(BRANDING, json={})
    assert r.status_code == 200, r.text
    assert all(v is None for k, v in r.json().items() if k != "clinic_name")


async def test_branding_saves_each_optional_field_and_blank_means_unset(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    full = {
        "clinic_name": "Bright Smile",
        "logo_url": "https://cdn.example.com/logo.png",
        "sender_name": "Bright Smile Team",
        "support_email": "help@brightsmile.example.com",
        "clinic_phone": "+91 98765 43210",
        "clinic_address": "12 MG Road, Pune",
        "clinic_website": "https://brightsmile.test",
        "primary_color": "#1a73e8",
    }
    assert (await owner.put(BRANDING, json=full)).status_code == 200
    assert {k: v for k, v in (await owner.get(BASE)).json()["branding"].items()} == full
    blank = {k: "" for k in full}
    assert (await owner.put(BRANDING, json=blank)).status_code == 200
    again = (await owner.get(BASE)).json()["branding"]
    assert again["clinic_website"] is None and again["clinic_phone"] is None


async def test_a_website_without_a_scheme_gets_https(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    r = await owner.put(BRANDING, json={"clinic_website": "brightsmile.test"})
    assert r.json()["clinic_website"] == "https://brightsmile.test"


async def test_branding_rejects_unsafe_values(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    for bad in (
        {"logo_url": "javascript:alert(1)"},
        {"logo_url": "http://insecure.example/logo.png"},
        {"primary_color": "red"},
        {"primary_color": "#12345"},
        {"support_email": "not-an-email"},
        {"clinic_website": "javascript:alert(1)"},
        {"sender_name": "Eve\r\nBcc: x@example.com"},
    ):
        r = await owner.put(BRANDING, json=bad)
        assert r.status_code == 422, (bad, r.text)


async def test_a_clinic_can_customise_one_template(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    mine = {"subject": "Your code - {{clinic_name}}", "body": "Hi {{user_name}}, use {{otp_code}}."}
    r = await owner.put(f"{BASE}/{RESET}", json=mine)
    assert r.status_code == 200, r.text
    listing = (await owner.get(BASE)).json()
    changed = template(listing, RESET)
    assert changed["is_custom"] is True and (changed["subject"], changed["body"]) == tuple(
        mine.values()
    )
    assert template(listing, "email_verification")["is_custom"] is False
    # saving again updates, it does not add a second one
    mine["body"] = "Use {{otp_code}} now."
    assert (await owner.put(f"{BASE}/{RESET}", json=mine)).status_code == 200
    assert template((await owner.get(BASE)).json(), RESET)["body"] == "Use {{otp_code}} now."


async def test_unknown_and_missing_variables_are_refused_with_a_reason(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    unknown = await owner.put(
        f"{BASE}/{RESET}", json={"subject": "Hi", "body": "{{otp_code}} {{password_hash}}"}
    )
    assert unknown.status_code == 422
    assert "password_hash" in unknown.text
    missing = await owner.put(f"{BASE}/{RESET}", json={"subject": "Hi", "body": "No code here"})
    assert missing.status_code == 422
    assert "otp_code" in missing.text
    assert (
        template((await owner.get(BASE)).json(), RESET)["is_custom"] is False
    )  # nothing was saved


async def test_reset_to_default_removes_the_clinic_version(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    await owner.put(f"{BASE}/{RESET}", json={"subject": "Mine", "body": "Code {{otp_code}}"})
    assert (await owner.delete(f"{BASE}/{RESET}")).status_code == 204
    back = template((await owner.get(BASE)).json(), RESET)
    assert back["is_custom"] is False and (back["subject"], back["body"]) == DEFAULTS[RESET]


async def test_an_unknown_template_type_is_not_found(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    ok = {"subject": "s", "body": "b"}
    assert (await owner.put(f"{BASE}/nonsense", json=ok)).status_code == 404
    assert (await owner.delete(f"{BASE}/nonsense")).status_code == 404
    assert (await owner.post(f"{BASE}/nonsense/preview", json=ok)).status_code == 404
    assert (await owner.post(f"{BASE}/nonsense/test", json=ok)).status_code == 404


async def test_preview_shows_the_draft_with_sample_data_and_saves_nothing(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    await owner.put(BRANDING, json={"clinic_name": "Bright Smile", "primary_color": "#1a73e8"})
    draft = {"subject": "Code for {{clinic_name}}", "body": "**Hello** {{user_name}}: {{otp_code}}"}
    r = await owner.post(f"{BASE}/{RESET}/preview", json=draft)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["subject"] == "Code for Bright Smile"
    assert "Hello Priya Sharma: 482913" in out["text"]
    assert "<strong>Hello</strong>" in out["html"] and "#1a73e8" in out["html"]
    assert template((await owner.get(BASE)).json(), RESET)["is_custom"] is False


async def test_preview_refuses_an_invalid_draft(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    r = await owner.post(
        f"{BASE}/{RESET}/preview", json={"subject": "Hi", "body": "{{nope}} {{otp_code}}"}
    )
    assert r.status_code == 422 and "nope" in r.text


async def test_preview_does_not_run_html_typed_into_the_draft(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    draft = {"subject": "Hi", "body": "<script>alert(1)</script> {{otp_code}}"}
    html = (await owner.post(f"{BASE}/{RESET}/preview", json=draft)).json()["html"]
    assert "<script>" not in html


async def test_test_email_goes_only_to_the_signed_in_user(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    await owner.put(BRANDING, json={"sender_name": "Bright Smile Team"})
    before = len(outbox)
    r = await owner.post(
        f"{BASE}/{RESET}/test",
        json={
            "subject": "Hello {{clinic_name}}",
            "body": "Code {{otp_code}}",
            "to": "victim@example.com",
        },
    )
    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True, "sent_to": "owner@example.com", "error": None}
    sent = outbox[before:]
    assert len(sent) == 1
    assert sent[0].to == "owner@example.com"
    assert sent[0].subject == "[Test] Hello Alpha Salon"
    assert sent[0].html and "482913" in sent[0].body
    assert sent[0].from_name == "Bright Smile Team"


async def test_a_clinic_never_sees_or_changes_another_clinics_templates(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    alpha = await _owner(client_factory, outbox, "a@example.com", "Alpha Salon")
    beta = await _owner(client_factory, outbox, "b@example.com", "Beta Clinic")
    await alpha.put(BRANDING, json={"clinic_phone": "111"})
    await alpha.put(f"{BASE}/{RESET}", json={"subject": "Alpha only", "body": "{{otp_code}}"})
    seen = (await beta.get(BASE)).json()
    assert template(seen, RESET)["is_custom"] is False
    assert (
        seen["branding"]["clinic_phone"] is None
        and seen["branding"]["clinic_name"] == "Beta Clinic"
    )
    await beta.put(f"{BASE}/{RESET}", json={"subject": "Beta only", "body": "{{otp_code}}"})
    assert template((await alpha.get(BASE)).json(), RESET)["subject"] == "Alpha only"
    await beta.delete(f"{BASE}/{RESET}")
    assert template((await alpha.get(BASE)).json(), RESET)["subject"] == "Alpha only"


async def test_only_owners_and_admins_can_use_the_email_settings(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    desk = await _join(client_factory, outbox, owner, "desk@example.com", "receptionist")
    body = {"subject": "s {{otp_code}}", "body": "b"}
    assert (await desk.get(BASE)).status_code == 403
    assert (await desk.put(BRANDING, json={})).status_code == 403
    assert (await desk.put(f"{BASE}/{RESET}", json=body)).status_code == 403
    assert (await desk.delete(f"{BASE}/{RESET}")).status_code == 403
    assert (await desk.post(f"{BASE}/{RESET}/preview", json=body)).status_code == 403
    assert (await desk.post(f"{BASE}/{RESET}/test", json=body)).status_code == 403


async def test_signed_out_visitors_get_nothing(client_factory: ClientFactory) -> None:
    visitor: AsyncClient = client_factory()
    assert (await visitor.get(BASE)).status_code == 401
    assert (await visitor.put(BRANDING, json={})).status_code == 401
