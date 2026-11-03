"""Router das operações de voluntários."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from volunteers_api.database import SessionDep
from volunteers_api.models import Disponibilidade, Volunteer
from volunteers_api.schemas import VolunteerCreate, VolunteerPublic
from volunteers_api.security import require_api_token

router = APIRouter(
    prefix="/voluntarios",
    tags=["voluntarios"],
    dependencies=[Depends(require_api_token)],
)

EMAIL_CONFLICT_DETAIL = "Email já registado."
NOT_FOUND_DETAIL = "Voluntário não encontrado"
NOT_FOUND_OR_INACTIVE_DETAIL = "Voluntário não encontrado ou inativo"


async def _get_active_volunteer(session: AsyncSession, vol_id: int) -> Volunteer | None:
    return await session.scalar(
        select(Volunteer).where(
            Volunteer.id == vol_id,
            Volunteer.active.is_(True),
        )
    )


async def _email_in_use(session: AsyncSession, email: str, exclude_id: int | None = None) -> bool:
    statement = select(Volunteer.id).where(
        Volunteer.active.is_(True),
        func.lower(Volunteer.email) == email.lower(),
    )
    if exclude_id is not None:
        statement = statement.where(Volunteer.id != exclude_id)
    return await session.scalar(statement.limit(1)) is not None


async def _commit_or_conflict(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=EMAIL_CONFLICT_DETAIL,
        ) from error


@router.post(
    "",
    response_model=VolunteerPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastra um voluntário",
    responses={status.HTTP_409_CONFLICT: {"description": "E-mail já registado."}},
)
async def create_volunteer(payload: VolunteerCreate, session: SessionDep) -> Volunteer:
    if await _email_in_use(session, payload.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=EMAIL_CONFLICT_DETAIL,
        )

    volunteer = Volunteer(
        name=payload.name,
        email=payload.email,
        telefone=payload.telefone,
        cargo_pretendido=payload.cargo_pretendido,
        disponibilidade=payload.disponibilidade,
    )
    session.add(volunteer)
    await _commit_or_conflict(session)
    await session.refresh(volunteer)
    return volunteer


@router.get(
    "",
    response_model=list[VolunteerPublic],
    summary="Lista voluntários ativos",
)
async def list_volunteers(
    session: SessionDep,
    disponibilidade: Annotated[Disponibilidade | None, Query()] = None,
    cargo: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Volunteer]:
    statement = select(Volunteer).where(Volunteer.active.is_(True))
    if disponibilidade is not None:
        statement = statement.where(Volunteer.disponibilidade == disponibilidade)
    if cargo is not None:
        statement = statement.where(Volunteer.cargo_pretendido == cargo)

    statement = statement.order_by(Volunteer.id).limit(limit).offset(offset)
    result = await session.scalars(statement)
    return list(result.all())


@router.get(
    "/{vol_id}",
    response_model=VolunteerPublic,
    summary="Consulta um voluntário",
    responses={status.HTTP_404_NOT_FOUND: {"description": "Voluntário não encontrado."}},
)
async def get_volunteer(vol_id: int, session: SessionDep) -> Volunteer:
    volunteer = await _get_active_volunteer(session, vol_id)
    if volunteer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=NOT_FOUND_DETAIL,
        )
    return volunteer


@router.put(
    "/{vol_id}",
    response_model=VolunteerPublic,
    summary="Atualiza um voluntário",
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Voluntário não encontrado ou inativo."},
        status.HTTP_409_CONFLICT: {"description": "E-mail já registado."},
    },
)
async def update_volunteer(
    vol_id: int,
    payload: VolunteerCreate,
    session: SessionDep,
) -> Volunteer:
    volunteer = await _get_active_volunteer(session, vol_id)
    if volunteer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=NOT_FOUND_OR_INACTIVE_DETAIL,
        )

    if await _email_in_use(session, payload.email, exclude_id=vol_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=EMAIL_CONFLICT_DETAIL,
        )

    volunteer.name = payload.name
    volunteer.email = payload.email
    volunteer.telefone = payload.telefone
    volunteer.cargo_pretendido = payload.cargo_pretendido
    volunteer.disponibilidade = payload.disponibilidade
    await _commit_or_conflict(session)
    await session.refresh(volunteer)
    return volunteer


@router.delete(
    "/{vol_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove um voluntário (exclusão lógica)",
    responses={status.HTTP_404_NOT_FOUND: {"description": "Voluntário não encontrado."}},
)
async def delete_volunteer(vol_id: int, session: SessionDep) -> Response:
    volunteer = await _get_active_volunteer(session, vol_id)
    if volunteer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=NOT_FOUND_DETAIL,
        )

    volunteer.active = False
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
