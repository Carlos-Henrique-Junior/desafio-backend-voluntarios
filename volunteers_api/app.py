"""Fábrica da aplicação FastAPI."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from volunteers_api.database import create_engine, create_session_factory
from volunteers_api.routers import health, volunteers
from volunteers_api.settings import Settings, load_settings
from volunteers_api.web import routes as web

BASE_DIR = Path(__file__).resolve().parent


def create_app(settings: Settings | None = None) -> FastAPI:
    """Monta a aplicação; a configuração é resolvida no startup quando omitida."""

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        resolved_settings = application.state.settings or load_settings()
        engine = create_engine(
            resolved_settings.database_url,
            echo=resolved_settings.sql_echo,
        )
        application.state.settings = resolved_settings
        application.state.engine = engine
        application.state.session_factory = create_session_factory(engine)
        try:
            yield
        finally:
            await engine.dispose()

    application = FastAPI(
        title="Sistema de Gerenciamento de Voluntários",
        description=(
            "API REST para cadastro e gerenciamento de voluntários. "
            "As rotas de voluntários exigem token Bearer administrativo."
        ),
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.settings = settings
    application.include_router(health.router)
    application.include_router(volunteers.router)

    # Interface HTML: a API JSON em /voluntarios não muda. O painel vive em
    # /painel e o acesso em /login, sem sombrear nenhuma rota existente.
    application.mount(
        "/static",
        StaticFiles(directory=str(BASE_DIR / "web" / "static")),
        name="static",
    )
    application.include_router(web.router)
    return application


app = create_app()
