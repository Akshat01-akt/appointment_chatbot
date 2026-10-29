"""A realistic dental clinic used by the patient-scenario tests and by scripts/seed_dental_clinic.py.

Four doctors with different weekly hours and weekly offs (weekday 0 = Monday):

    Dr Anita Rao     general dentist     Mon-Fri 09-13 and 14-17 (lunch gap)   off Sat, Sun
    Dr Vikram Shah   endodontist         Tue, Thu, Sat 12-20                   off Mon, Wed, Fri, Sun
    Dr Neha Kapoor   cosmetic dentist    Mon-Sat 10-16                         off Sun
    Dr Arjun Mehta   orthodontist        Mon, Wed, Fri 16-21 and Sat 09-13     off Tue, Thu, Sun
"""

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from httpx import AsyncClient

from tests.helpers import PASSWORD

KOLKATA = ZoneInfo("Asia/Kolkata")

SERVICES: dict[str, dict[str, Any]] = {
    "consultation": {"name": "Dental Consultation", "duration_minutes": 30, "price": 500},
    "cleaning": {
        "name": "Teeth Cleaning",
        "duration_minutes": 45,
        "price": 1200,
        "buffer_after_minutes": 5,
    },
    "root_canal": {"name": "Root Canal Treatment", "duration_minutes": 90, "price": 6000},
    "whitening": {"name": "Teeth Whitening", "duration_minutes": 60, "price": 4500},
    "braces": {"name": "Braces Adjustment", "duration_minutes": 30, "price": 800},
}

# key -> (name, title, services, weekly hours as {weekday: [(start, end), ...]})
DOCTORS: dict[str, tuple[str, str, list[str], dict[int, list[tuple[str, str]]]]] = {
    "rao": (
        "Dr Anita Rao",
        "General Dentist",
        ["consultation", "cleaning"],
        {d: [("09:00", "13:00"), ("14:00", "17:00")] for d in range(5)},
    ),
    "shah": (
        "Dr Vikram Shah",
        "Endodontist",
        ["consultation", "root_canal"],
        {d: [("12:00", "20:00")] for d in (1, 3, 5)},
    ),
    "kapoor": (
        "Dr Neha Kapoor",
        "Cosmetic Dentist",
        ["consultation", "cleaning", "whitening"],
        {d: [("10:00", "16:00")] for d in range(6)},
    ),
    "mehta": (
        "Dr Arjun Mehta",
        "Orthodontist",
        ["consultation", "braces"],
        {**{d: [("16:00", "21:00")] for d in (0, 2, 4)}, 5: [("09:00", "13:00")]},
    ),
}

FAQS: list[tuple[str, str]] = [
    (
        "What are your opening hours?",
        "The clinic is open Monday to Saturday, roughly 9 am to 9 pm depending on the doctor, "
        "and closed on Sundays. Each doctor keeps their own hours, so ask for a doctor to see theirs.",
    ),
    (
        "Do you handle dental emergencies?",
        "For severe pain, a knocked-out tooth or swelling, call the clinic straight away and we "
        "will fit you in the same day when a doctor is on duty. After hours, go to the nearest "
        "hospital emergency room.",
    ),
    (
        "Do you accept dental insurance?",
        "Yes, we work with most major insurers for cashless claims. Bring your insurance card and "
        "photo ID to the first visit so reception can verify your cover.",
    ),
    (
        "What should I bring to my first visit?",
        "Bring photo ID, your insurance card if you have one, and any earlier X-rays or reports. "
        "Please arrive 10 minutes early to fill in the new patient form.",
    ),
    (
        "How can I pay?",
        "We accept cash, UPI, debit and credit cards. Treatments over Rs 5,000 can be paid in "
        "instalments.",
    ),
    (
        "What is your cancellation policy?",
        "Please cancel or reschedule at least 24 hours before your appointment so someone else can "
        "take the slot. Changes inside 24 hours may not be possible online; call the clinic.",
    ),
    (
        "Is there parking?",
        "Yes, free parking is available in the basement. Enter from the side road behind the building.",
    ),
    (
        "Do you treat children?",
        "Yes. Dr Anita Rao sees children from age 3 for check-ups and cleaning. Bring a parent or "
        "guardian, who must give consent.",
    ),
]


@dataclass
class Clinic:
    client: AsyncClient
    org_id: str
    slug: str
    services: dict[str, str]  # key -> service id
    doctors: dict[str, str]  # key -> staff id
    working_days: dict[str, set[int]]  # doctor key -> weekdays they work

    def booking(self, service: str, start: datetime, **overrides: Any) -> dict[str, Any]:
        body: dict[str, Any] = {
            "service_id": self.services[service],
            "start_at": start.isoformat(),
            "customer": {"name": "Priya Nair", "email": "priya@example.com", "consent": True},
        }
        body.update(overrides)
        return body


def _rules(hours: dict[int, list[tuple[str, str]]]) -> list[dict[str, Any]]:
    return [
        {"weekday": day, "start_time": f"{start}:00", "end_time": f"{end}:00"}
        for day, spans in hours.items()
        for start, end in spans
    ]


async def _ok(response: Any, status: int) -> Any:
    assert response.status_code == status, f"{response.request.url}: {response.text}"
    return response.json() if response.content else None


async def build_dental_clinic(
    client: AsyncClient,
    *,
    email: str = "owner@smile-dental.example",
    password: str = PASSWORD,
    organization_name: str = "Smile Dental Clinic",
) -> Clinic:
    """Register the owner of a new clinic and set up services, doctors, hours, FAQs and the
    receptionist. The clinic is left published, ready for patients."""
    await _ok(
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": password,
                "full_name": "Clinic Owner",
                "organization_name": organization_name,
                "timezone": "Asia/Kolkata",
            },
        ),
        201,
    )

    services: dict[str, str] = {}
    for key, spec in SERVICES.items():
        created = await _ok(
            await client.post(
                "/api/v1/services",
                json={
                    "name": spec["name"],
                    "duration_minutes": spec["duration_minutes"],
                    "price_minor": spec["price"] * 100,
                    "buffer_after_minutes": spec.get("buffer_after_minutes", 0),
                    "lead_time_minutes": 60,
                },
            ),
            201,
        )
        services[key] = created["id"]

    doctors: dict[str, str] = {}
    working_days: dict[str, set[int]] = {}
    for key, (name, title, service_keys, hours) in DOCTORS.items():
        created = await _ok(
            await client.post(
                "/api/v1/staff",
                json={
                    "name": name,
                    "title": title,
                    "service_ids": [services[s] for s in service_keys],
                },
            ),
            201,
        )
        doctors[key] = created["id"]
        working_days[key] = set(hours)
        await _ok(
            await client.put(
                f"/api/v1/staff/{created['id']}/availability", json={"rules": _rules(hours)}
            ),
            200,
        )

    for question, answer in FAQS:
        await _ok(
            await client.post(
                "/api/v1/knowledge/documents",
                json={"kind": "faq", "question": question, "answer": answer},
            ),
            201,
        )

    await _ok(
        await client.put(
            "/api/v1/receptionist",
            json={
                "name": "Maya",
                "greeting": "Hi, I'm Maya from Smile Dental. How can I help you today?",
            },
        ),
        200,
    )
    await _ok(await client.post("/api/v1/receptionist/publish"), 200)
    organization = await _ok(await client.get("/api/v1/organizations/me"), 200)
    return Clinic(client, organization["id"], organization["slug"], services, doctors, working_days)


async def add_leave(clinic: Clinic, doctor: str, day: str, reason: str = "On leave") -> None:
    """Block a doctor for a whole local day (YYYY-MM-DD)."""
    start = datetime.fromisoformat(day).replace(tzinfo=KOLKATA)
    await _ok(
        await clinic.client.post(
            f"/api/v1/staff/{clinic.doctors[doctor]}/exceptions",
            json={
                "starts_at": start.astimezone(UTC).isoformat(),
                "ends_at": (start + timedelta(days=1)).astimezone(UTC).isoformat(),
                "reason": reason,
            },
        ),
        201,
    )


def local_time_of(moment: str) -> time:
    return datetime.fromisoformat(moment).astimezone(KOLKATA).time()
