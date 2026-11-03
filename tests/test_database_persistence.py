"""Garante que os dados sobrevivem ao ciclo de vida da aplicação."""

import asyncio

from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient

from tests.conftest import TEST_API_TOKEN, TEST_SECRET_KEY, auth_headers, upgrade_database
from volunteers_api.app import create_app
from volunteers_api.settings import Settings

VOLUNTEER_PAYLOAD = {
    "name": "Persistência Voluntário",
    "email": "persistencia@example.com",
    "telefone": "21999999999",
    "cargo_pretendido": "Apoio",
    "disponibilidade": "manha",
}


async def test_volunteer_persists_across_app_restarts(tmp_path) -> None:
    database_url = f"sqlite+aiosqlite:///{tmp_path / 'volunteers.db'}"
    await asyncio.to_thread(upgrade_database, database_url)

    settings = Settings(
        database_url=database_url,
        api_token=TEST_API_TOKEN,
        secret_key=TEST_SECRET_KEY,
        environment="test",
    )

    first_app = create_app(settings)
    async with (
        LifespanManager(first_app),
        AsyncClient(
            transport=ASGITransport(app=first_app),
            base_url="http://testserver",
            headers=auth_headers(),
        ) as first_client,
    ):
        created_response = await first_client.post(
            "/voluntarios",
            json=VOLUNTEER_PAYLOAD,
        )
        assert created_response.status_code == 201
        volunteer_id = created_response.json()["id"]

    restarted_app = create_app(settings)
    async with (
        LifespanManager(restarted_app),
        AsyncClient(
            transport=ASGITransport(app=restarted_app),
            base_url="http://testserver",
            headers=auth_headers(),
        ) as restarted_client,
    ):
        response = await restarted_client.get(f"/voluntarios/{volunteer_id}")

    assert response.status_code == 200
    assert response.json()["email"] == VOLUNTEER_PAYLOAD["email"]
