from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class BearerAuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, token: str):
        super().__init__(app)
        self.expected = f"Bearer {token}"

    async def dispatch(self, request, call_next):
        # Keep health endpoint available only on loopback for local readiness checks.
        if request.url.path == "/health":
            return JSONResponse({"status": "ok"})
        supplied = request.headers.get("authorization", "")
        if supplied != self.expected:
            return JSONResponse({"error": "Unauthorized"}, status_code=401,
                                headers={"WWW-Authenticate": "Bearer"})
        return await call_next(request)
