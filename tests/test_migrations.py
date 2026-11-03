"""Valida a migração Alembic em SQLite assíncrono (sem PostgreSQL local)."""

import sqlite3
from contextlib import closing

from tests.conftest import downgrade_database, upgrade_database


def test_alembic_upgrade_head_creates_schema(tmp_path) -> None:
    database_path = tmp_path / "migrated.db"
    database_url = f"sqlite+aiosqlite:///{database_path}"

    upgrade_database(database_url)
    upgrade_database(database_url)  # segunda execução é no-op

    with closing(sqlite3.connect(database_path)) as connection:
        tables = {
            row[0]
            for row in connection.execute("select name from sqlite_master where type = 'table'")
        }
        indexes = {
            row[0]
            for row in connection.execute("select name from sqlite_master where type = 'index'")
        }
        columns = {row[1] for row in connection.execute("pragma table_info(volunteers)")}
        version = connection.execute("select version_num from alembic_version").fetchone()[0]

    assert {"volunteers", "alembic_version"} <= tables
    assert "uq_volunteers_active_email_ci" in indexes
    assert columns == {
        "id",
        "name",
        "email",
        "telefone",
        "cargo_pretendido",
        "disponibilidade",
        "active",
        "created_at",
    }
    assert version == "0001"


def test_alembic_downgrade_removes_volunteers_table(tmp_path) -> None:
    database_path = tmp_path / "downgraded.db"
    database_url = f"sqlite+aiosqlite:///{database_path}"

    upgrade_database(database_url)
    downgrade_database(database_url)

    with closing(sqlite3.connect(database_path)) as connection:
        tables = {
            row[0]
            for row in connection.execute("select name from sqlite_master where type = 'table'")
        }

    assert "volunteers" not in tables
