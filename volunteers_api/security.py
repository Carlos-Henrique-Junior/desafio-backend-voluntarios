"""Autenticação por token Bearer administrativo.

O contrato do desafio não possui entidade de usuário nem emissão de tokens por
login, então não há JWT: a API valida um segredo compartilhado configurado em
``VOLUNTEER_API_TOKEN``. A comparação é feita em tempo constante.
"""

import hmac
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from volunteers_api.settings import Settings

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Token administrativo estático definido em VOLUNTEER_API_TOKEN.",
)


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciais de autenticação inválidas.",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def require_api_token(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> None:
    """Rejeita a requisição sem token válido, mantendo o desafio fechado por padrão."""
    settings: Settings | None = getattr(request.app.state, "settings", None)
    if settings is None:
        raise RuntimeError("A configuração da aplicação não foi inicializada.")
    if credentials is None:
        raise _unauthorized()

    expected = settings.api_token.get_secret_value().encode("utf-8")
    provided = credentials.credentials.encode("utf-8")
    if not hmac.compare_digest(provided, expected):
        raise _unauthorized()
