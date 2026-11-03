"""Testes do contrato de autenticação por token Bearer."""

from typing import Any

import pytest
from asgi_lifespan import LifespanManager
from fastapi import status
from httpx import ASGITransport, AsyncClient

from tests.conftest import TEST_API_TOKEN, auth_headers
from volunteers_api.app import create_app
from volunteers_api.settings import get_settings


async def test_volunteer_crud_requires_bearer_token(
    anonymous_client: AsyncClient, make_payload: Any
) -> None:
    payload = make_payload()
    responses = [
        await anonymous_client.get("/voluntarios"),
        await anonymous_client.get("/voluntarios/1"),
        await anonymous_client.post("/voluntarios", json=payload),
        await anonymous_client.put("/voluntarios/1", json=payload),
        await anonymous_client.delete("/voluntarios/1"),
    ]

    assert all(response.status_code == status.HTTP_401_UNAUTHORIZED for response in responses)
    assert all(response.headers["www-authenticate"] == "Bearer" for response in responses)
    assert all(
        response.json()["detail"] == "Credenciais de autenticação inválidas."
        for response in responses
    )


async def test_valid_bearer_token_allows_volunteer_crud(
    client: AsyncClient, make_payload: Any
) -> None:
    created = await client.post("/voluntarios", json=make_payload())

    assert created.status_code == status.HTTP_201_CREATED
    assert (await client.get("/voluntarios")).status_code == status.HTTP_200_OK


async def test_invalid_bearer_token_is_rejected(app: Any) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://testserver",
        headers={"Authorization": "Bearer wrong-token"},
    ) as client:
        response = await client.get("/voluntarios")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.headers["www-authenticate"] == "Bearer"


async def test_non_bearer_scheme_is_rejected(app: Any) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://testserver",
        headers={"Authorization": "Basic dXNlcjpwYXNz"},
    ) as client:
        response = await client.get("/voluntarios")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


async def test_missing_api_token_fails_closed_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VOLUNTEER_API_TOKEN", raising=False)
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite://")
    get_settings.cache_clear()
    application = create_app()

    with pytest.raises(RuntimeError, match="VOLUNTEER_API_TOKEN"):
        async with LifespanManager(application):
            pass


async def test_valid_token_is_the_configured_one(app: Any) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://testserver",
        headers=auth_headers(TEST_API_TOKEN),
    ) as client:
        assert (await client.get("/voluntarios")).status_code == status.HTTP_200_OK
