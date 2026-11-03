"""Schemas Pydantic de entrada e saída da API."""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from volunteers_api.models import Disponibilidade


class VolunteerBase(BaseModel):
    name: str = Field(min_length=1, max_length=100, examples=["Ana Souza"])
    email: EmailStr = Field(examples=["ana@example.com"])
    telefone: str = Field(pattern=r"^\d{10,11}$", examples=["21999999999"])
    cargo_pretendido: str = Field(min_length=1, max_length=100, examples=["Desenvolvedora"])
    disponibilidade: Disponibilidade = Field(examples=["manha"])


class VolunteerCreate(VolunteerBase):
    """Corpo aceito no cadastro e na atualização completa de um voluntário."""


class VolunteerPublic(VolunteerBase):
    """Representação pública; não expõe detalhes internos de persistência."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    active: bool
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def normalize_created_at(cls, value: datetime) -> datetime:
        # SQLite devolve datetime sem tzinfo; o valor é gravado em UTC.
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class RootResponse(BaseModel):
    message: str


class HealthResponse(BaseModel):
    status: str = "ok"
