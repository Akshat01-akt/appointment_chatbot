"""Reject oversized bodies and NUL characters before any route code sees them.

The body is read once (bounded) and replayed to the application. NUL bytes crash PostgreSQL text
columns, so JSON bodies containing one are refused here for every endpoint at once.
"""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import get_settings

UPLOAD_SUFFIX = "/knowledge/documents/upload"


def _refuse(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


class BodyGuardMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            await self.app(scope, receive, send)
            return

        settings = get_settings()
        is_upload = scope["path"].endswith(UPLOAD_SUFFIX)
        limit = settings.max_upload_body_bytes if is_upload else settings.max_json_body_bytes
        headers = dict(scope["headers"])

        declared = headers.get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > limit:
            await _refuse(413, "payload_too_large", "That request is too large.")(
                scope, receive, send
            )
            return

        chunks: list[bytes] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > limit:  # chunked uploads have no declared length
                await _refuse(413, "payload_too_large", "That request is too large.")(
                    scope, receive, send
                )
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        body = b"".join(chunks)

        content_type = headers.get(b"content-type", b"")
        if not content_type.startswith(b"multipart/") and (
            b"\x00" in body or b"\\u0000" in body.lower()
        ):
            await _refuse(422, "invalid_characters", "Text cannot contain null characters.")(
                scope, receive, send
            )
            return

        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
