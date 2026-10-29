"""Create the demo dental clinic (4 doctors, services, FAQs, receptionist) in a running stack.

    cd services/api
    .venv/bin/python scripts/seed_dental_clinic.py [--api URL] [--web URL] [--email ADDRESS]

The owner can then sign in at http://localhost:3000/login. Needs the API running and migrated.
"""

import argparse
import asyncio
import sys
from datetime import datetime, timedelta
from pathlib import Path

from httpx import AsyncClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.dental_clinic import KOLKATA, add_leave, build_dental_clinic  # noqa: E402
from tests.helpers import PASSWORD  # noqa: E402


async def main(api: str, web: str, email: str) -> None:
    # The API only accepts browser-style writes from the web app's origin.
    async with AsyncClient(base_url=api, headers={"Origin": web}) as client:
        clinic = await build_dental_clinic(client, email=email)
        today = datetime.now(KOLKATA).date()
        next_wednesday = today + timedelta(days=(2 - today.weekday()) % 7 or 7)
        await add_leave(clinic, "kapoor", next_wednesday.isoformat(), "Conference")
    print(f"Clinic ready: {clinic.slug}")
    print(f"  sign in at {web}/login as {email} / {PASSWORD}")
    print(f"  Dr Neha Kapoor is on leave on {next_wednesday} (to try the leave case)")
    print(f"  public chat: POST {api}/api/v1/public/{clinic.slug}/chat")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--web", default="http://localhost:3000")
    parser.add_argument("--email", default="owner@smile-dental.example")
    args = parser.parse_args()
    asyncio.run(main(args.api, args.web, args.email))
