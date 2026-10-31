"""Create the demo multi-specialty clinic (dentist, dermatologist, pediatrician) in a running stack.

    cd services/api
    .venv/bin/python scripts/seed_multispecialty_clinic.py [--api URL] [--web URL] [--email ADDRESS]

There is deliberately no cardiologist, so asking Maya for one gets the "we do not treat that"
reply. Each doctor gets a specialty, qualifications and the specialty's starter services.
The owner can then sign in at http://localhost:3000/login with the shared test password
(tests.helpers.PASSWORD). Needs the API running and migrated (0013-0015).
"""

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Any

from httpx import AsyncClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.dental_clinic import _ok, _rules  # noqa: E402
from tests.helpers import PASSWORD  # noqa: E402

# name, title, specialty slug, qualification names, weekly hours {weekday: [(start, end), ...]}
DOCTORS: list[tuple[str, str, str, list[str], dict[int, list[tuple[str, str]]]]] = [
    (
        "Dr Anita Rao",
        "Dentist",
        "dentist",
        ["BDS", "MDS"],
        {d: [("09:00", "13:00"), ("14:00", "17:00")] for d in range(5)},
    ),
    (
        "Dr Meera Iyer",
        "Dermatologist",
        "dermatologist",
        ["MBBS", "MD"],
        {d: [("10:00", "16:00")] for d in (0, 2, 4)},
    ),
    (
        "Dr Sameer Khan",
        "Pediatrician",
        "pediatrician",
        ["MBBS", "DCH"],
        {d: [("09:00", "14:00")] for d in range(6)},
    ),
]


async def main(api: str, web: str, email: str) -> None:
    async with AsyncClient(base_url=api, headers={"Origin": web}) as client:
        await _ok(
            await client.post(
                "/api/v1/auth/register",
                json={
                    "email": email,
                    "password": PASSWORD,
                    "full_name": "Clinic Owner",
                    "organization_name": "City Health Clinic",
                    "timezone": "Asia/Kolkata",
                },
            ),
            201,
        )
        specialties = {
            s["slug"]: s["id"]
            for s in await _ok(await client.get("/api/v1/masters/specialties"), 200)
        }
        qualifications = {
            q["name"]: q["id"]
            for q in await _ok(await client.get("/api/v1/masters/qualifications"), 200)
        }
        for name, title, slug, quals, hours in DOCTORS:
            staff: dict[str, Any] = await _ok(
                await client.post(
                    "/api/v1/staff",
                    json={
                        "name": name,
                        "title": title,
                        "specialty_id": specialties[slug],
                        "qualification_ids": [qualifications[q] for q in quals],
                    },
                ),
                201,
            )
            await _ok(
                await client.put(
                    f"/api/v1/staff/{staff['id']}/availability", json={"rules": _rules(hours)}
                ),
                200,
            )
            await _ok(await client.post(f"/api/v1/staff/{staff['id']}/starter-services"), 201)
        await _ok(
            await client.put(
                "/api/v1/receptionist",
                json={
                    "name": "Maya",
                    "greeting": "Hi, I'm Maya from City Health Clinic. How can I help you today?",
                },
            ),
            200,
        )
        await _ok(await client.post("/api/v1/receptionist/publish"), 200)
        organization = await _ok(await client.get("/api/v1/organizations/me"), 200)
    slug = organization["slug"]
    print(f"Clinic ready: {slug}")
    print(f"  sign in at {web}/login as {email} / {PASSWORD}")
    print("  doctors: dentist, dermatologist, pediatrician (no cardiologist)")
    print(f"  patients: {web}/book/{slug}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--web", default="http://localhost:3000")
    parser.add_argument("--email", default="owner@city-health.example")
    args = parser.parse_args()
    asyncio.run(main(args.api, args.web, args.email))
