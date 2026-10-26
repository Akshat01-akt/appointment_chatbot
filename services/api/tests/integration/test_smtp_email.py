import httpx
import pytest

from app.integrations.messaging.email import EmailMessage, SmtpEmailSender

pytestmark = pytest.mark.integration

MAILPIT_API = "http://localhost:8025/api/v1"


async def test_smtp_adapter_delivers_to_mailpit() -> None:
    subject = "Adapter delivery check"
    async with httpx.AsyncClient() as http:
        await http.delete(f"{MAILPIT_API}/messages")

        sender = SmtpEmailSender("localhost", 1025, "no-reply@ai-receptionist.local")
        await sender.send(EmailMessage(to="person@example.com", subject=subject, body="hello"))

        messages = (await http.get(f"{MAILPIT_API}/messages")).json()["messages"]
    assert [m["Subject"] for m in messages] == [subject]
    assert messages[0]["To"][0]["Address"] == "person@example.com"
