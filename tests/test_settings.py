"""Testes da configuração e da normalização de URLs de banco."""

import pytest
from pydantic import ValidationError

from volunteers_api.settings import Settings

TOKEN = "test-only-token"


@pytest.mark.parametrize(
    ("raw_url", "expected_url"),
    [
        (
            "postgres://user:pass@db:5432/voluntarios",
            "postgresql+psycopg://user:pass@db:5432/voluntarios",
        ),
        (
            "postgresql://user:pass@db:5432/voluntarios",
            "postgresql+psycopg://user:pass@db:5432/voluntarios",
        ),
        (
            "postgresql+psycopg://user:pass@db:5432/voluntarios",
            "postgresql+psycopg://user:pass@db:5432/voluntarios",
        ),
        ("sqlite:///tmp/voluntarios.db", "sqlite+aiosqlite:///tmp/voluntarios.db"),
        ("sqlite+aiosqlite://", "sqlite+aiosqlite://"),
    ],
)
def test_database_url_is_normalized(raw_url: str, expected_url: str) -> None:
    settings = Settings(database_url=raw_url, api_token=TOKEN)

    assert settings.database_url == expected_url


def test_empty_database_url_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(database_url="   ", api_token=TOKEN)


def test_empty_api_token_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(database_url="sqlite+aiosqlite://", api_token="   ")


def test_api_token_is_not_exposed_in_repr() -> None:
    settings = Settings(database_url="sqlite+aiosqlite://", api_token=TOKEN)

    assert TOKEN not in repr(settings)
