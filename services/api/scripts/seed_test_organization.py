"""Create a complete test organization in a running stack.

Owner (email verified), a receptionist and a doctor who can sign in, four doctors with different
hours and days off, services, FAQs, contact details and a published receptionist.

    cd services/api
    .venv/bin/python scripts/seed_test_organization.py [--name NAME] [--domain DOMAIN]

Needs the API, web app (for the Origin check) and Mailpit running. Prints every login and link.
"""

import argparse
import asyncio
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

from httpx import AsyncClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.dental_clinic import KOLKATA, add_leave, build_dental_clinic  # noqa: E402
from tests.helpers import PASSWORD  # noqa: E402


async def mail_token(mailpit: AsyncClient, to: str, subject_part: str) -> str:
    """The token= value from the newest email to `to` whose subject contains `subject_part`."""
    for _ in range(20):
        found = (await mailpit.get("/api/v1/search", params={"query": f"to:{to}"})).json()
        for message in found.get("messages", []):
            if subject_part.lower() in message["Subject"].lower():
                body = (await mailpit.get(f"/api/v1/message/{message['ID']}")).json()["Text"]
                match = re.search(r"token=([\w-]+)", body)
                if match:
                    return match.group(1)
        await asyncio.sleep(0.5)
    raise SystemExit(f"no '{subject_part}' email for {to} in Mailpit")


async def join(
    api: str, web: str, mailpit: AsyncClient, owner: AsyncClient, email: str, role: str
) -> AsyncClient:
    """Invite `email`, let them register, verify and accept. Returns their signed-in client."""
    invited = await owner.post(
        "/api/v1/organizations/me/invitations", json={"email": email, "role": role}
    )
    if invited.status_code != 201:
        raise SystemExit(f"invite {email}: {invited.status_code} {invited.text}")
    person = AsyncClient(base_url=api, headers={"Origin": web})
    registered = await person.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "full_name": email.split("@")[0].title()},
    )
    if registered.status_code != 201:
        raise SystemExit(f"register {email}: {registered.status_code} {registered.text}")
    verify = await mail_token(mailpit, email, "verify")
    await person.post("/api/v1/auth/verify-email", json={"token": verify})
    accept = await mail_token(mailpit, email, "invit")
    done = await person.post("/api/v1/invitations/accept", json={"token": accept})
    if done.status_code != 204:
        raise SystemExit(f"accept {email}: {done.status_code} {done.text}")
    return person


async def main(api: str, web: str, mail: str, name: str, domain: str) -> None:
    owner_email, recep_email, doctor_email = (
        f"{who}@{domain}" for who in ("owner", "reception", "dr.rao")
    )
    async with (
        AsyncClient(base_url=api, headers={"Origin": web}) as owner,
        AsyncClient(base_url=mail) as mailpit,
    ):
        clinic = await build_dental_clinic(owner, email=owner_email, organization_name=name)
        branch = (await owner.get("/api/v1/locations")).json()[0]
        await owner.patch(
            f"/api/v1/locations/{branch['id']}",
            json={
                "name": "Main clinic",
                "address": "12 MG Road, Bengaluru 560001",
                "phone": "+91 80 4000 1234",
                "email": f"hello@{domain}",
            },
        )
        await owner.post(
            "/api/v1/auth/verify-email",
            json={"token": await mail_token(mailpit, owner_email, "verify")},
        )
        today = datetime.now(KOLKATA).date()
        wednesday = today + timedelta(days=(2 - today.weekday()) % 7 or 7)
        await add_leave(clinic, "kapoor", wednesday.isoformat(), "Conference")

        members = None
        reception = await join(api, web, mailpit, owner, recep_email, "receptionist")
        doctor = await join(api, web, mailpit, owner, doctor_email, "doctor")
        members = {
            m["email"]: m for m in (await owner.get("/api/v1/organizations/me/members")).json()
        }
        grant = await owner.put(
            f"/api/v1/organizations/me/members/{members[recep_email]['user_id']}/access",
            json={
                "grant_staff_ids": list(clinic.doctors.values()),
                "location_ids": [branch["id"]],
            },
        )
        link = await owner.put(
            f"/api/v1/organizations/me/members/{members[doctor_email]['user_id']}/access",
            json={"staff_id": clinic.doctors["rao"]},
        )
        await reception.aclose()
        await doctor.aclose()
        for label, response in (("receptionist access", grant), ("doctor link", link)):
            if response.status_code != 200:
                raise SystemExit(f"{label}: {response.status_code} {response.text}")

    print(f"Test organization ready: {name}\n")
    print(f"  patients open   {web}/book/{clinic.slug}")
    print(f"  staff sign in   {web}/login        password for all: {PASSWORD}")
    print(f"    owner         {owner_email}")
    print(f"    receptionist  {recep_email}   (sees all four doctors)")
    print(f"    doctor        {doctor_email}   (linked to Dr Anita Rao)")
    print(
        f"  Dr Neha Kapoor is on leave on {wednesday}; Dr Anita Rao is off Sat/Sun; "
        "Dr Vikram Shah works Tue/Thu/Sat only"
    )
    print(f"  emails (codes, confirmations, alerts): {mail}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--web", default="http://localhost:3000")
    parser.add_argument("--mailpit", default="http://localhost:8025")
    parser.add_argument("--name", default="Bright Smile Dental")
    parser.add_argument("--domain", default="bright-smile.example")
    args = parser.parse_args()
    asyncio.run(main(args.api, args.web, args.mailpit, args.name, args.domain))
