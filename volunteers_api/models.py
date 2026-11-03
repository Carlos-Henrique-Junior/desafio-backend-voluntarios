"""Modelo ORM e enum de domínio dos voluntários."""

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Enum, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from volunteers_api.database import Base


class Disponibilidade(StrEnum):
    MANHA = "manha"
    TARDE = "tarde"
    NOITE = "noite"


class Volunteer(Base):
    """Voluntário cadastrado; a exclusão é lógica via ``active``."""

    __tablename__ = "volunteers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, init=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    telefone: Mapped[str] = mapped_column(String(11), nullable=False)
    cargo_pretendido: Mapped[str] = mapped_column(String(100), nullable=False)
    disponibilidade: Mapped[Disponibilidade] = mapped_column(
        Enum(
            Disponibilidade,
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [member.value for member in enum],
            length=10,
            name="disponibilidade",
        ),
        nullable=False,
    )
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        insert_default=lambda: datetime.now(UTC),
        init=False,
    )


# Unicidade apenas entre ativos, sem diferenciar maiúsculas. O índice parcial é
# criado também na migração; a checagem prévia no CRUD devolve 409 com mensagem
# amigável e o índice protege contra corrida entre requisições.
Index(
    "uq_volunteers_active_email_ci",
    func.lower(Volunteer.__table__.c.email),
    unique=True,
    postgresql_where=text("active = true"),
    sqlite_where=text("active = 1"),
)
