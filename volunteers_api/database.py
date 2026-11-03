"""Engine assíncrona, fábrica de sessões e dependência de sessão por request."""

from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, MappedAsDataclass
from sqlalchemy.pool import StaticPool


class Base(MappedAsDataclass, DeclarativeBase):
    """Base declarativa com suporte a dataclasses do SQLAlchemy 2."""


def is_sqlite(database_url: str) -> bool:
    return database_url.startswith("sqlite+aiosqlite")


def is_in_memory_sqlite(database_url: str) -> bool:
    """SQLite em memória só persiste se todas as conexões compartilharem o mesmo pool."""
    return (
        database_url in {"sqlite+aiosqlite://", "sqlite+aiosqlite:///"}
        or ":memory:" in database_url
    )


def create_engine(database_url: str, *, echo: bool = False) -> AsyncEngine:
    """Cria a engine assíncrona adequada ao banco configurado."""
    options: dict[str, Any] = {"echo": echo, "pool_pre_ping": True}
    if is_sqlite(database_url):
        options["connect_args"] = {"check_same_thread": False}
        if is_in_memory_sqlite(database_url):
            options["poolclass"] = StaticPool
    return create_async_engine(database_url, **options)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
    )


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Entrega uma sessão por request e garante o fechamento ao final."""
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise RuntimeError("A sessão do banco não foi inicializada no ciclo de vida da aplicação.")
    async with session_factory() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]

__all__ = [
    "Base",
    "SessionDep",
    "create_engine",
    "create_session_factory",
    "get_session",
    "is_in_memory_sqlite",
    "is_sqlite",
]
