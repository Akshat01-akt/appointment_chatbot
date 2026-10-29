from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import get_settings

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# Public (widget) endpoints are called cross-origin by design and carry no cookie session.
EXEMPT_PREFIXES = ("/api/v1/public/", "/api/v1/webhooks/")


def _exempt(path: str) -> bool:
    # /patient/* acts on a cookie session, so it is checked like the staff routes.
    return path.startswith(EXEMPT_PREFIXES) and "/patient/" not in path


class OriginCheckMiddleware(BaseHTTPMiddleware):
    """CSRF defence for cookie auth: browsers always send Origin on cross-site unsafe requests."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        origin = request.headers.get("origin")
        if (
            request.method in UNSAFE_METHODS
            and origin is not None
            and not _exempt(request.url.path)
            and origin.rstrip("/") not in get_settings().allowed_origins
        ):
            return JSONResponse(
                {"error": {"code": "csrf_blocked", "message": "Request origin is not allowed."}},
                status_code=403,
            )
        return await call_next(request)
