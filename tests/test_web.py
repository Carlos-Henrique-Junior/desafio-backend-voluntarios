"""Interface HTML: token administrativo, painel, formulário e fragmentos HTMX."""

import re
from typing import Any

from httpx import AsyncClient

from tests.conftest import TEST_API_TOKEN


async def _entrar(ac: AsyncClient) -> None:
    resposta = await ac.post("/login", data={"token": TEST_API_TOKEN})
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/painel"


async def test_pagina_de_login_responde(anonymous_client: AsyncClient) -> None:
    resposta = await anonymous_client.get("/login")

    assert resposta.status_code == 200
    assert "Entrar no painel" in resposta.text


async def test_token_invalido_devolve_400(anonymous_client: AsyncClient) -> None:
    resposta = await anonymous_client.post("/login", data={"token": "errado"})

    assert resposta.status_code == 400
    assert "Token inválido" in resposta.text


async def test_login_guarda_sessao_e_abre_painel(anonymous_client: AsyncClient) -> None:
    await _entrar(anonymous_client)

    painel = await anonymous_client.get("/painel")

    assert painel.status_code == 200
    assert "Voluntários" in painel.text
    assert "Novo voluntário" in painel.text


async def test_painel_sem_sessao_redireciona(anonymous_client: AsyncClient) -> None:
    resposta = await anonymous_client.get("/painel")

    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/login"


async def test_cookie_nao_carrega_o_token(anonymous_client: AsyncClient) -> None:
    await _entrar(anonymous_client)

    bruto = anonymous_client.cookies.get("voluntarios_painel")

    assert bruto
    assert TEST_API_TOKEN not in bruto


async def test_cadastrar_voluntario_pelo_formulario(
    anonymous_client: AsyncClient, make_payload: Any
) -> None:
    await _entrar(anonymous_client)
    payload = make_payload(name="Ana Souza", email="ana@exemplo.com")

    resposta = await anonymous_client.post("/painel/voluntarios", data=payload)

    assert resposta.status_code == 303
    assert "ok=" in resposta.headers["location"]

    painel = await anonymous_client.get("/painel")
    assert "Ana Souza" in painel.text
    assert "ana@exemplo.com" in painel.text


async def test_validacao_devolve_html_com_400(anonymous_client: AsyncClient) -> None:
    await _entrar(anonymous_client)

    resposta = await anonymous_client.post(
        "/painel/voluntarios",
        data={"name": "", "email": "sem-arroba", "telefone": "1"},
    )

    assert resposta.status_code == 400
    assert resposta.headers["content-type"].startswith("text/html")
    assert "Informe o nome do voluntário" in resposta.text


async def test_email_duplicado_devolve_400(
    anonymous_client: AsyncClient, make_payload: Any
) -> None:
    await _entrar(anonymous_client)
    payload = make_payload(email="repetido@exemplo.com")

    primeira = await anonymous_client.post("/painel/voluntarios", data=payload)
    assert primeira.status_code == 303

    segunda = await anonymous_client.post("/painel/voluntarios", data=payload)
    assert segunda.status_code == 400
    assert "Já existe um voluntário com esse e-mail" in segunda.text


async def test_filtro_por_periodo_no_fragmento(
    anonymous_client: AsyncClient, make_payload: Any
) -> None:
    await _entrar(anonymous_client)
    await anonymous_client.post(
        "/painel/voluntarios", data=make_payload(name="Manhã Silva", disponibilidade="manha")
    )
    await anonymous_client.post(
        "/painel/voluntarios",
        data=make_payload(name="Noite Souza", email="noite@exemplo.com", disponibilidade="noite"),
    )

    resposta = await anonymous_client.get("/painel/voluntarios", params={"periodo": "noite"})

    assert resposta.status_code == 200
    assert "Noite Souza" in resposta.text
    assert "Manhã Silva" not in resposta.text


async def test_fragmento_sem_sessao_responde_401(anonymous_client: AsyncClient) -> None:
    resposta = await anonymous_client.get("/painel/voluntarios")

    assert resposta.status_code == 401


async def test_excluir_e_logico_e_sai_da_lista(
    anonymous_client: AsyncClient, make_payload: Any
) -> None:
    await _entrar(anonymous_client)
    await anonymous_client.post(
        "/painel/voluntarios", data=make_payload(name="Temporário", email="temp@exemplo.com")
    )
    painel = await anonymous_client.get("/painel")
    assert "Temporário" in painel.text

    achado = re.search(r'hx-post="/painel/voluntarios/(\d+)/excluir', painel.text)
    assert achado, "a linha precisa expor o id no botão de excluir"
    resposta = await anonymous_client.post(f"/painel/voluntarios/{achado.group(1)}/excluir")

    assert resposta.status_code == 200
    assert "Temporário" not in resposta.text


async def test_api_segue_exigindo_bearer(anonymous_client: AsyncClient) -> None:
    resposta = await anonymous_client.get("/voluntarios")

    assert resposta.status_code == 401
