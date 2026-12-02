from __future__ import annotations

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from queen_mcp.auth import BearerTokenMiddleware


async def index(_request):
    return JSONResponse({"ok": True})


def test_bearer_auth_rejects_missing_or_wrong_token() -> None:
    app = Starlette(routes=[Route("/", index)])
    secured = BearerTokenMiddleware(app, "correct-token")
    with TestClient(secured) as client:
        assert client.get("/").status_code == 401
        assert client.get("/", headers={"Authorization": "Bearer incorrect"}).status_code == 401


def test_bearer_auth_allows_correct_token() -> None:
    app = Starlette(routes=[Route("/", index)])
    secured = BearerTokenMiddleware(app, "correct-token")
    with TestClient(secured) as client:
        response = client.get("/", headers={"Authorization": "Bearer correct-token"})
        assert response.status_code == 200
        assert response.json() == {"ok": True}
