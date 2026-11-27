"""Painel web server-rendered sobre a API de voluntários.

A API JSON em `/voluntarios` continua exigindo Bearer e permanece igual. Aqui o
acesso é por uma senha administrativa (o próprio `VOLUNTEER_API_TOKEN`), que
nunca é gravada no cookie: o cookie guarda apenas um HMAC com validade.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from pathlib import Path

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from volunteers_api.database import SessionDep
from volunteers_api.models import Disponibilidade, Volunteer

BASE = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE / "templates"))

router = APIRouter(include_in_schema=False)

COOKIE_NAME = "voluntarios_painel"
SESSAO_SEGUNDOS = 60 * 60 * 4

ROTULOS = {
    Disponibilidade.MANHA: "Manhã",
    Disponibilidade.TARDE: "Tarde",
    Disponibilidade.NOITE: "Noite",
}


def _token_esperado(request: Request) -> str:
    settings = request.app.state.settings
    return settings.api_token.get_secret_value()


def _assinar(token: str, expira: int) -> str:
    return hmac.new(token.encode("utf-8"), f"admin:{expira}".encode(), hashlib.sha256).hexdigest()


def _sessao_valida(request: Request) -> bool:
    bruto = request.cookies.get(COOKIE_NAME)
    if not bruto or "." not in bruto:
        return False
    expira_str, assinatura = bruto.split(".", 1)
    try:
        expira = int(expira_str)
    except ValueError:
        return False
    if expira < int(time.time()):
        return False
    esperado = _assinar(_token_esperado(request), expira)
    return hmac.compare_digest(assinatura, esperado)


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def _rotulo(valor: Disponibilidade) -> str:
    return ROTULOS.get(valor, str(valor))


templates.env.filters["rotulo_disponibilidade"] = _rotulo


async def _listar(session: AsyncSession, termo: str, periodo: str) -> list[Volunteer]:
    stmt = select(Volunteer).where(Volunteer.active.is_(True)).order_by(Volunteer.id.desc())
    if termo:
        alvo = f"%{termo}%"
        stmt = stmt.where((Volunteer.name.ilike(alvo)) | (Volunteer.email.ilike(alvo)))
    if periodo:
        stmt = stmt.where(Volunteer.disponibilidade == Disponibilidade(periodo))
    return list((await session.scalars(stmt.limit(200))).all())


async def _resumo(session: AsyncSession) -> dict[str, object]:
    total = (
        await session.scalar(select(func.count(Volunteer.id)).where(Volunteer.active.is_(True)))
        or 0
    )
    por_periodo = {}
    for periodo in Disponibilidade:
        por_periodo[periodo.value] = (
            await session.scalar(
                select(func.count(Volunteer.id)).where(
                    Volunteer.active.is_(True),
                    Volunteer.disponibilidade == periodo,
                )
            )
            or 0
        )
    return {"total": total, "por_periodo": por_periodo}


# --------------------------------------------------------------------------
# Acesso
# --------------------------------------------------------------------------


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "login.html", {"erro": None, "sessao": False})


@router.post("/login", response_class=HTMLResponse)
async def login_submit(request: Request, token: str = Form("")) -> Response:
    if not hmac.compare_digest(token.strip(), _token_esperado(request)):
        return templates.TemplateResponse(
            request,
            "login.html",
            {"erro": "Token inválido.", "sessao": False},
            status_code=400,
        )
    expira = int(time.time()) + SESSAO_SEGUNDOS
    resposta = _redirect("/painel")
    resposta.set_cookie(
        COOKIE_NAME,
        f"{expira}.{_assinar(_token_esperado(request), expira)}",
        httponly=True,
        samesite="lax",
        max_age=SESSAO_SEGUNDOS,
    )
    return resposta


@router.post("/sair")
async def logout() -> Response:
    resposta = _redirect("/login")
    resposta.delete_cookie(COOKIE_NAME)
    return resposta


# --------------------------------------------------------------------------
# Painel
# --------------------------------------------------------------------------


@router.get("/", include_in_schema=False)
async def raiz() -> Response:
    return _redirect("/painel")


@router.get("/painel", response_class=HTMLResponse)
async def painel(
    request: Request,
    session: SessionDep,
    q: str = "",
    periodo: str = "",
) -> Response:
    if not _sessao_valida(request):
        return _redirect("/login")
    context = {
        "voluntarios": await _listar(session, q, periodo),
        "resumo": await _resumo(session),
        "termo": q,
        "periodo": periodo,
        "periodos": [(p.value, _rotulo(p)) for p in Disponibilidade],
        "sessao": True,
        "flash_ok": request.query_params.get("ok"),
        "flash_erro": request.query_params.get("erro"),
    }
    return templates.TemplateResponse(request, "painel.html", context)


@router.get("/painel/voluntarios", response_class=HTMLResponse)
async def fragmento(
    request: Request, session: SessionDep, q: str = "", periodo: str = ""
) -> Response:
    if not _sessao_valida(request):
        return Response(status_code=401)
    return templates.TemplateResponse(
        request,
        "_tabela.html",
        {
            "voluntarios": await _listar(session, q, periodo),
            "termo": q,
            "periodo": periodo,
        },
    )


@router.get("/painel/voluntarios/novo", response_class=HTMLResponse)
async def novo(request: Request, session: SessionDep) -> Response:
    if not _sessao_valida(request):
        return _redirect("/login")
    return templates.TemplateResponse(
        request,
        "voluntario_form.html",
        {"voluntario": None, "erro": None, "periodos": _periodos(), "sessao": True},
    )


@router.get("/painel/voluntarios/{vol_id}/editar", response_class=HTMLResponse)
async def editar(vol_id: int, request: Request, session: SessionDep) -> Response:
    if not _sessao_valida(request):
        return _redirect("/login")
    voluntario = await session.get(Volunteer, vol_id)
    if voluntario is None or not voluntario.active:
        return _redirect("/painel?erro=Voluntario+nao+encontrado")
    return templates.TemplateResponse(
        request,
        "voluntario_form.html",
        {
            "voluntario": voluntario,
            "erro": None,
            "periodos": _periodos(),
            "sessao": True,
        },
    )


@router.post("/painel/voluntarios", response_class=HTMLResponse)
async def criar(
    request: Request,
    session: SessionDep,
    name: str = Form(""),
    email: str = Form(""),
    telefone: str = Form(""),
    cargo_pretendido: str = Form(""),
    disponibilidade: str = Form(""),
) -> Response:
    if not _sessao_valida(request):
        return _redirect("/login")

    valores = {
        "name": name,
        "email": email,
        "telefone": telefone,
        "cargo_pretendido": cargo_pretendido,
        "disponibilidade": disponibilidade,
    }
    erro = _validar(valores)
    if erro:
        return _form_erro(request, erro, None, valores)

    session.add(
        Volunteer(
            name=name.strip(),
            email=email.strip().lower(),
            telefone=_so_digitos(telefone),
            cargo_pretendido=cargo_pretendido.strip(),
            disponibilidade=Disponibilidade(disponibilidade),
        )
    )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return _form_erro(request, "Já existe um voluntário com esse e-mail.", None, valores)
    return _redirect("/painel?ok=Voluntario+cadastrado")


@router.post("/painel/voluntarios/{vol_id}", response_class=HTMLResponse)
async def atualizar(
    vol_id: int,
    request: Request,
    session: SessionDep,
    name: str = Form(""),
    email: str = Form(""),
    telefone: str = Form(""),
    cargo_pretendido: str = Form(""),
    disponibilidade: str = Form(""),
) -> Response:
    if not _sessao_valida(request):
        return _redirect("/login")
    voluntario = await session.get(Volunteer, vol_id)
    if voluntario is None or not voluntario.active:
        return _redirect("/painel?erro=Voluntario+nao+encontrado")

    valores = {
        "name": name,
        "email": email,
        "telefone": telefone,
        "cargo_pretendido": cargo_pretendido,
        "disponibilidade": disponibilidade,
    }
    erro = _validar(valores)
    if erro:
        return _form_erro(request, erro, voluntario, valores)

    voluntario.name = name.strip()
    voluntario.email = email.strip().lower()
    voluntario.telefone = _so_digitos(telefone)
    voluntario.cargo_pretendido = cargo_pretendido.strip()
    voluntario.disponibilidade = Disponibilidade(disponibilidade)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return _form_erro(request, "Já existe um voluntário com esse e-mail.", None, valores)
    return _redirect("/painel?ok=Voluntario+atualizado")


@router.post("/painel/voluntarios/{vol_id}/excluir", response_class=HTMLResponse)
async def excluir(
    vol_id: int,
    request: Request,
    session: SessionDep,
    q: str = "",
    periodo: str = "",
) -> Response:
    if not _sessao_valida(request):
        return Response(status_code=401)
    voluntario = await session.get(Volunteer, vol_id)
    if voluntario is not None:
        # Exclusão lógica, igual à API: o registro sai da listagem e permanece.
        voluntario.active = False
        await session.commit()
    return templates.TemplateResponse(
        request,
        "_tabela.html",
        {
            "voluntarios": await _listar(session, q, periodo),
            "termo": q,
            "periodo": periodo,
        },
    )


# --------------------------------------------------------------------------
# Auxiliares
# --------------------------------------------------------------------------


def _periodos() -> list[tuple[str, str]]:
    return [(p.value, _rotulo(p)) for p in Disponibilidade]


def _form_erro(
    request: Request,
    mensagem: str,
    voluntario: Volunteer | None,
    valores: dict[str, str],
) -> Response:
    return templates.TemplateResponse(
        request,
        "voluntario_form.html",
        {
            "voluntario": voluntario,
            "erro": mensagem,
            "periodos": _periodos(),
            "valores": valores,
            "sessao": True,
        },
        status_code=400,
    )


def _so_digitos(valor: str) -> str:
    return "".join(ch for ch in valor if ch.isdigit())


def _validar(valores: dict[str, str]) -> str | None:
    if not valores["name"].strip():
        return "Informe o nome do voluntário."
    email = valores["email"].strip()
    if "@" not in email or "." not in email.split("@")[-1]:
        return "Informe um e-mail válido."
    if not (10 <= len(_so_digitos(valores["telefone"])) <= 11):
        return "O telefone precisa ter 10 ou 11 dígitos, com DDD."
    if not valores["cargo_pretendido"].strip():
        return "Informe o cargo pretendido."
    if valores["disponibilidade"] not in {p.value for p in Disponibilidade}:
        return "Escolha a disponibilidade."
    return None
