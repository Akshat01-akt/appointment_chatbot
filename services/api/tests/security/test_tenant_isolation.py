import uuid

from httpx import AsyncClient

from tests.helpers import ClientFactory, register

LOCATION = {"name": "Main street", "address": "1 Main St", "timezone": "Asia/Kolkata"}


async def _two_orgs(make: ClientFactory) -> tuple[AsyncClient, AsyncClient, str, str]:
    a, b = make(), make()
    await register(a, "a@example.com", "Alpha Salon")
    await register(b, "b@example.com", "Beta Clinic")
    loc_a = (await a.post("/api/v1/locations", json=LOCATION)).json()["id"]
    loc_b = (await b.post("/api/v1/locations", json=LOCATION)).json()["id"]
    return a, b, loc_a, loc_b


async def test_other_tenants_location_is_invisible_by_id(client_factory: ClientFactory) -> None:
    a, b, loc_a, _ = await _two_orgs(client_factory)

    assert (await b.get(f"/api/v1/locations/{loc_a}")).status_code == 404
    assert (
        await b.patch(f"/api/v1/locations/{loc_a}", json={"name": "hijacked"})
    ).status_code == 404
    assert (await b.delete(f"/api/v1/locations/{loc_a}")).status_code == 404

    still = (await a.get(f"/api/v1/locations/{loc_a}")).json()
    assert still["name"] == "Main street"  # untouched


async def test_cross_tenant_response_matches_a_missing_id(client_factory: ClientFactory) -> None:
    a, b, loc_a, _ = await _two_orgs(client_factory)
    other = await b.get(f"/api/v1/locations/{loc_a}")
    missing = await b.get(f"/api/v1/locations/{uuid.uuid4()}")
    assert other.status_code == missing.status_code == 404
    assert other.json() == missing.json()  # cannot probe for existence


async def test_lists_contain_only_own_tenant_data(client_factory: ClientFactory) -> None:
    a, b, loc_a, loc_b = await _two_orgs(client_factory)
    ids_a = {x["id"] for x in (await a.get("/api/v1/locations")).json()}
    ids_b = {x["id"] for x in (await b.get("/api/v1/locations")).json()}
    assert loc_a in ids_a and loc_b in ids_b
    assert len(ids_a) == len(ids_b) == 2  # each org's default "Main" plus its own branch
    assert ids_a.isdisjoint(ids_b)


async def test_organization_header_cannot_select_a_foreign_org(
    client_factory: ClientFactory,
) -> None:
    a, b, loc_a, _ = await _two_orgs(client_factory)
    org_a = (await a.get("/api/v1/organizations/me")).json()["id"]

    response = await b.get("/api/v1/locations", headers={"X-Organization-ID": org_a})
    assert response.status_code == 403
    assert (
        await b.get(f"/api/v1/locations/{loc_a}", headers={"X-Organization-ID": org_a})
    ).status_code == 403


async def test_org_endpoints_never_return_another_orgs_data(client_factory: ClientFactory) -> None:
    a, b, _, _ = await _two_orgs(client_factory)
    assert (await a.get("/api/v1/organizations/me")).json()["name"] == "Alpha Salon"
    assert (await b.get("/api/v1/organizations/me")).json()["name"] == "Beta Clinic"
    members_b = (await b.get("/api/v1/organizations/me/members")).json()
    assert [m["email"] for m in members_b] == ["b@example.com"]


async def test_body_cannot_smuggle_a_foreign_organization_id(client_factory: ClientFactory) -> None:
    a, b, _, _ = await _two_orgs(client_factory)
    org_a = (await a.get("/api/v1/organizations/me")).json()["id"]

    created = await b.post("/api/v1/locations", json={**LOCATION, "organization_id": org_a})
    assert created.status_code == 201
    assert created.json()["id"] not in {x["id"] for x in (await a.get("/api/v1/locations")).json()}


async def test_endpoints_require_authentication(client: AsyncClient) -> None:
    for method, path in [
        ("get", "/api/v1/locations"),
        ("post", "/api/v1/locations"),
        ("get", "/api/v1/organizations/me"),
        ("get", "/api/v1/organizations/me/members"),
    ]:
        response = await getattr(client, method)(path)
        assert response.status_code == 401, (method, path)


async def test_user_without_organization_gets_a_clear_403(client: AsyncClient) -> None:
    await register(client, "solo@example.com")
    response = await client.get("/api/v1/locations")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "no_organization"
