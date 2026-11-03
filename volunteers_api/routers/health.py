"""Rotas públicas de saúde da aplicação."""

from fastapi import APIRouter

from volunteers_api.schemas import HealthResponse, RootResponse

router = APIRouter(tags=["health"])


@router.get("/", response_model=RootResponse, summary="Mensagem de boas-vindas")
async def read_root() -> RootResponse:
    return RootResponse(message="API funcionando!")


@router.get("/health", response_model=HealthResponse, summary="Verificação de saúde")
async def health_check() -> HealthResponse:
    return HealthResponse()
