"""Configuração da aplicação, carregada de variáveis de ambiente e do ``.env``."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """Subconjunto necessário para migrações, sem exigir segredos da API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    database_url: str = Field(
        validation_alias="DATABASE_URL",
        description="URL assíncrona do banco (PostgreSQL em runtime, SQLite nos testes).",
    )
    sql_echo: bool = False

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Aceita URLs comuns e as converte para o driver assíncrono correto."""
        value = value.strip()
        if not value:
            raise ValueError("DATABASE_URL não pode ser vazia.")
        for prefix, replacement in (
            ("postgres://", "postgresql+psycopg://"),
            ("postgresql://", "postgresql+psycopg://"),
            ("sqlite://", "sqlite+aiosqlite://"),
        ):
            if value.startswith(prefix):
                return f"{replacement}{value.removeprefix(prefix)}"
        return value


class Settings(DatabaseSettings):
    """Configuração tipada da API.

    ``SECRET_KEY`` faz parte do contrato de configuração do padrão da stack, mas
    ainda não é consumida: a autenticação atual usa um token administrativo
    estático, sem contas de usuário nem JWT. Ela passa a ser obrigatória quando
    houver emissão de tokens por usuário.
    """

    app_name: str = "Sistema de Gerenciamento de Voluntários"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False

    api_token: SecretStr = Field(
        validation_alias="VOLUNTEER_API_TOKEN",
        description="Token Bearer administrativo exigido nas rotas de voluntários.",
    )
    secret_key: SecretStr | None = Field(
        default=None,
        validation_alias="SECRET_KEY",
        description="Reservado para assinatura de tokens quando houver autenticação por usuário.",
    )

    @field_validator("api_token")
    @classmethod
    def reject_empty_api_token(cls, value: SecretStr) -> SecretStr:
        """Token vazio tornaria a proteção inócua; falhe fechado na configuração."""
        if not value.get_secret_value().strip():
            raise ValueError("VOLUNTEER_API_TOKEN não pode ser vazio.")
        return value


@lru_cache
def get_settings() -> Settings:
    """Carrega e memoiza a configuração do processo."""
    return Settings()


def load_settings() -> Settings:
    """Carrega a configuração traduzindo erros de validação em falha de startup clara."""
    try:
        return get_settings()
    except ValidationError as error:
        invalid = sorted({str(item["loc"][0]) for item in error.errors()})
        env_names = {
            "api_token": "VOLUNTEER_API_TOKEN",
            "database_url": "DATABASE_URL",
        }
        names = ", ".join(env_names.get(field, field.upper()) for field in invalid)
        detail = names or "variáveis de ambiente obrigatórias"
        raise RuntimeError(
            f"Configuração obrigatória ausente ou inválida: {detail}. "
            "Defina as variáveis de ambiente antes de iniciar a API."
        ) from error
