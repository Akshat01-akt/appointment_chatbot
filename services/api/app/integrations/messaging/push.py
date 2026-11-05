"""Push messages through Firebase Cloud Messaging (FCM HTTP v1).

Best effort, like email and texts: a push problem must never undo a booking. The sender signs a
short-lived token with the Firebase service-account key (RS256, using `cryptography`) and posts one
message per device. A device the server no longer knows (uninstalled app, revoked browser) is
reported back so its token can be deleted.
"""

import base64
import json
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from app.core.config import Settings, get_settings

SCOPE = "https://www.googleapis.com/auth/firebase.messaging"


class PushError(RuntimeError):
    pass


@dataclass
class PushMessage:
    token: str
    title: str
    body: str
    link: str = ""  # an in-app path or full URL to open on tap
    kind: str = ""


class PushSender(Protocol):
    async def send(self, message: PushMessage) -> bool:
        """True when delivered to FCM; False when the token is dead and should be deleted."""
        ...


@dataclass
class InMemoryPushSender:
    """Records pushes instead of sending them. Used by automated tests."""

    outbox: list[PushMessage] = field(default_factory=list)
    dead_tokens: set[str] = field(default_factory=set)

    async def send(self, message: PushMessage) -> bool:
        if message.token in self.dead_tokens:
            return False
        self.outbox.append(message)
        return True


def _b64(data: bytes) -> bytes:
    return base64.urlsafe_b64encode(data).rstrip(b"=")


class FcmSender:
    def __init__(
        self, settings: Settings | None = None, client: httpx.AsyncClient | None = None
    ) -> None:
        settings = settings or get_settings()
        try:
            info = json.loads(Path(settings.firebase_credentials_file).read_text())
            self._email: str = info["client_email"]
            key = serialization.load_pem_private_key(info["private_key"].encode(), None)
            if not isinstance(key, rsa.RSAPrivateKey):
                raise ValueError("not an RSA key")
            self._key = key
            self._token_uri: str = info.get("token_uri", "https://oauth2.googleapis.com/token")
        except (OSError, KeyError, ValueError) as error:
            raise PushError(
                f"Firebase credentials could not be read: {type(error).__name__}"
            ) from error
        self._send_url = (
            f"https://fcm.googleapis.com/v1/projects/{settings.firebase_project_id}/messages:send"
        )
        self._client = client or httpx.AsyncClient(timeout=15)
        self._access: tuple[str, float] | None = None

    def _assertion(self) -> str:
        now = int(time.time())
        head = _b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
        claims = _b64(
            json.dumps(
                {
                    "iss": self._email,
                    "scope": SCOPE,
                    "aud": self._token_uri,
                    "iat": now,
                    "exp": now + 3600,
                }
            ).encode()
        )
        signed = head + b"." + claims
        signature = self._key.sign(signed, padding.PKCS1v15(), hashes.SHA256())
        return (signed + b"." + _b64(signature)).decode()

    async def _token(self) -> str:
        if self._access and self._access[1] > time.time() + 60:
            return self._access[0]
        try:
            response = await self._client.post(
                self._token_uri,
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                    "assertion": self._assertion(),
                },
            )
            response.raise_for_status()
            body = response.json()
            self._access = (body["access_token"], time.time() + int(body.get("expires_in", 3600)))
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise PushError(f"Firebase sign-in failed: {type(error).__name__}") from error
        return self._access[0]

    async def send(self, message: PushMessage) -> bool:
        payload = {
            "message": {
                "token": message.token,
                "notification": {"title": message.title, "body": message.body},
                "data": {"link": message.link, "kind": message.kind},
                "android": {"priority": "HIGH", "notification": {"channel_id": "default"}},
            }
        }
        try:
            response = await self._client.post(
                self._send_url,
                headers={"Authorization": f"Bearer {await self._token()}"},
                json=payload,
            )
        except httpx.HTTPError as error:
            raise PushError(f"FCM failed: {type(error).__name__}") from error
        if response.status_code in (404, 400) and _token_is_dead(response):
            return False
        if response.status_code >= 400:
            raise PushError(f"FCM answered {response.status_code}")
        return True


def _token_is_dead(response: httpx.Response) -> bool:
    """FCM says the registration token is unknown (app uninstalled, browser permission revoked) or
    not a token at all. Any other 400 is about our message, so the device is kept."""
    try:
        error = response.json().get("error", {})
    except ValueError:
        return False
    if error.get("status") == "NOT_FOUND":
        return True
    codes = [d.get("errorCode") for d in error.get("details", []) if isinstance(d, dict)]
    return "UNREGISTERED" in codes or (
        error.get("status") == "INVALID_ARGUMENT"
        and "registration token" in error.get("message", "")
    )


@lru_cache
def get_push_sender() -> PushSender | None:
    settings = get_settings()
    if settings.push_backend == "memory":
        return InMemoryPushSender()
    if settings.push_backend == "fcm":
        return FcmSender(settings)
    return None
