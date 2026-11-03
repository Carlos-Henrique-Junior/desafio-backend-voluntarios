"""Fixtures compartilhadas: app com lifespan, cliente ASGI e banco SQLite em memória."""

from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from asgi_lifespan import LifespanManager
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from volunteers_api.app import create_app
from volunteers_api.database import Base
from volunteers_api.settings import Settings, get_settings

PROJECT_ROOT = Path(__file__).resolve().parents[1]

TEST_API_TOKEN = "test-only-volunteer-api-token"
TEST_SECRET_KEY = "test-only-secret-key"


def auth_headers(token: str = TEST_API_TOKEN) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def migration_config(database_url: str) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    # ConfigParser interpola '%', comum em senhas de URL.
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


def upgrade_database(database_url: str) -> None:
    command.upgrade(migration_config(database_url), "head")


def downgrade_database(database_url: str, revision: str = "base") -> None:
    command.downgrade(migration_config(database_url), revision)


@pytest.fixture(autouse=True)
def clear_settings_cache() -> Iterator[None]:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url="sqlite+aiosqlite://",
        api_token=TEST_API_TOKEN,
        secret_key=TEST_SECRET_KEY,
        environment="test",
    )


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    application = create_app(settings)
    async with LifespanManager(application):
        engine: AsyncEngine = application.state.engine
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        yield application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://testserver",
        headers=auth_headers(),
    ) as async_client:
        yield async_client


@pytest.fixture
async def anonymous_client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client


@pytest.fixture
def make_payload() -> Callable[..., dict[str, Any]]:
    def factory(**overrides: Any) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "name": "Tester Silva",
            "email": "teste@exemplo.com",
            "telefone": "11999999999",
            "cargo_pretendido": "Analista de Dados",
            "disponibilidade": "manha",
        }
        payload.update(overrides)
        return payload

    return factory
