"""Cria a tabela de voluntários.

Revision ID: 0001
Revises:
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "volunteers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("telefone", sa.String(length=11), nullable=False),
        sa.Column("cargo_pretendido", sa.String(length=100), nullable=False),
        sa.Column(
            "disponibilidade",
            sa.Enum(
                "manha",
                "tarde",
                "noite",
                name="disponibilidade",
                native_enum=False,
                create_constraint=True,
                length=10,
            ),
            nullable=False,
        ),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    # Índice funcional parcial: e-mail único (case-insensitive) apenas entre ativos.
    op.create_index(
        "uq_volunteers_active_email_ci",
        "volunteers",
        [sa.text("lower(email)")],
        unique=True,
        postgresql_where=sa.text("active = true"),
        sqlite_where=sa.text("active = 1"),
    )


def downgrade() -> None:
    op.drop_index("uq_volunteers_active_email_ci", table_name="volunteers")
    op.drop_table("volunteers")
