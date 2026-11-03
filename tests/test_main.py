"""Testes de comportamento dos endpoints de voluntários."""

from typing import Any

from fastapi import status
from httpx import AsyncClient


async def test_criar_voluntario_valido(client: AsyncClient, make_payload: Any) -> None:
    response = await client.post("/voluntarios", json=make_payload())

    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["email"] == "teste@exemplo.com"
    assert data["id"] >= 1
    assert data["active"] is True
    assert data["created_at"].endswith("Z")


async def test_nao_permitir_email_duplicado(client: AsyncClient, make_payload: Any) -> None:
    payload = make_payload(email="duplicado@exemplo.com", cargo_pretendido="QA")
    await client.post("/voluntarios", json=payload)

    response = await client.post("/voluntarios", json=payload)

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json()["detail"] == "Email já registado."


async def test_email_duplicado_ignora_maiusculas(client: AsyncClient, make_payload: Any) -> None:
    await client.post("/voluntarios", json=make_payload())

    response = await client.post("/voluntarios", json=make_payload(email="TESTE@exemplo.com"))

    assert response.status_code == status.HTTP_409_CONFLICT


async def test_campos_invalidos_retorna_422(client: AsyncClient, make_payload: Any) -> None:
    assert (
        await client.post("/voluntarios", json=make_payload(name=""))
    ).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert (
        await client.post("/voluntarios", json=make_payload(telefone="12345"))
    ).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert (
        await client.post("/voluntarios", json=make_payload(disponibilidade="integral"))
    ).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


async def test_get_voluntario_inexistente_retorna_404(client: AsyncClient) -> None:
    response = await client.get("/voluntarios/999")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json()["detail"] == "Voluntário não encontrado"


async def test_listar_com_filtros(client: AsyncClient, make_payload: Any) -> None:
    await client.post("/voluntarios", json=make_payload())
    await client.post(
        "/voluntarios",
        json=make_payload(
            email="outro@exemplo.com",
            cargo_pretendido="QA",
            disponibilidade="tarde",
        ),
    )

    response = await client.get("/voluntarios", params={"disponibilidade": "manha"})
    assert response.status_code == status.HTTP_200_OK
    assert [volunteer["email"] for volunteer in response.json()] == ["teste@exemplo.com"]

    response = await client.get("/voluntarios", params={"cargo": "QA"})
    assert [volunteer["email"] for volunteer in response.json()] == ["outro@exemplo.com"]

    response = await client.get(
        "/voluntarios",
        params={"disponibilidade": "tarde", "cargo": "QA"},
    )
    assert [volunteer["email"] for volunteer in response.json()] == ["outro@exemplo.com"]


async def test_listagem_pagina_com_limit_e_offset(client: AsyncClient, make_payload: Any) -> None:
    for index in range(3):
        response = await client.post(
            "/voluntarios",
            json=make_payload(email=f"pessoa{index}@exemplo.com"),
        )
        assert response.status_code == status.HTTP_201_CREATED

    first_page = await client.get("/voluntarios", params={"limit": 2, "offset": 0})
    second_page = await client.get("/voluntarios", params={"limit": 2, "offset": 2})

    assert len(first_page.json()) == 2
    assert len(second_page.json()) == 1
    assert {item["id"] for item in first_page.json()}.isdisjoint(
        {item["id"] for item in second_page.json()}
    )


async def test_paginacao_rejeita_limites_invalidos(client: AsyncClient) -> None:
    assert (
        await client.get("/voluntarios", params={"limit": 0})
    ).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert (
        await client.get("/voluntarios", params={"limit": 101})
    ).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert (
        await client.get("/voluntarios", params={"offset": -1})
    ).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


async def test_atualizar_voluntario(client: AsyncClient, make_payload: Any) -> None:
    created = (await client.post("/voluntarios", json=make_payload())).json()

    response = await client.put(
        f"/voluntarios/{created['id']}",
        json=make_payload(name="Tester Atualizado", cargo_pretendido="QA"),
    )

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["id"] == created["id"]
    assert data["name"] == "Tester Atualizado"
    assert data["cargo_pretendido"] == "QA"
    assert data["created_at"] == created["created_at"]


async def test_atualizar_proprio_email_permitido(client: AsyncClient, make_payload: Any) -> None:
    created = (await client.post("/voluntarios", json=make_payload())).json()

    response = await client.put(
        f"/voluntarios/{created['id']}",
        json=make_payload(name="Tester Silva Jr"),
    )

    assert response.status_code == status.HTTP_200_OK


async def test_atualizar_email_duplicado_retorna_409(
    client: AsyncClient, make_payload: Any
) -> None:
    await client.post("/voluntarios", json=make_payload())
    other = (await client.post("/voluntarios", json=make_payload(email="outro@exemplo.com"))).json()

    response = await client.put(
        f"/voluntarios/{other['id']}",
        json=make_payload(email="teste@exemplo.com"),
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json()["detail"] == "Email já registado."


async def test_atualizar_voluntario_inexistente_retorna_404(
    client: AsyncClient, make_payload: Any
) -> None:
    response = await client.put("/voluntarios/999", json=make_payload())

    assert response.status_code == status.HTTP_404_NOT_FOUND


async def test_remover_voluntario(client: AsyncClient, make_payload: Any) -> None:
    created = (await client.post("/voluntarios", json=make_payload())).json()

    response = await client.delete(f"/voluntarios/{created['id']}")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert response.content == b""
    assert (await client.get(f"/voluntarios/{created['id']}")).status_code == 404
    assert (await client.get("/voluntarios")).json() == []
    assert (
        await client.put(f"/voluntarios/{created['id']}", json=make_payload())
    ).status_code == 404
    assert (await client.delete(f"/voluntarios/{created['id']}")).status_code == 404


async def test_email_deletado_pode_ser_reutilizado(client: AsyncClient, make_payload: Any) -> None:
    created = (
        await client.post("/voluntarios", json=make_payload(email="reuso@exemplo.com"))
    ).json()
    await client.delete(f"/voluntarios/{created['id']}")

    response = await client.post("/voluntarios", json=make_payload(email="reuso@exemplo.com"))

    assert response.status_code == status.HTTP_201_CREATED


async def test_conflito_no_indice_unico_retorna_409(
    client: AsyncClient,
    make_payload: Any,
    monkeypatch: Any,
) -> None:
    """Mesmo sem a checagem prévia, o índice parcial protege contra corrida."""
    from volunteers_api.routers import volunteers as volunteers_router

    await client.post("/voluntarios", json=make_payload())

    async def no_conflict(*args: Any, **kwargs: Any) -> bool:
        return False

    monkeypatch.setattr(volunteers_router, "_email_in_use", no_conflict)

    response = await client.post("/voluntarios", json=make_payload(email="TESTE@exemplo.com"))

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json()["detail"] == "Email já registado."


async def test_health_e_raiz_sao_publicos(anonymous_client: AsyncClient) -> None:
    root = await anonymous_client.get("/")
    health = await anonymous_client.get("/health")
    openapi = await anonymous_client.get("/openapi.json")

    assert root.status_code == status.HTTP_200_OK
    assert root.json() == {"message": "API funcionando!"}
    assert health.status_code == status.HTTP_200_OK
    assert health.json() == {"status": "ok"}
    assert openapi.status_code == status.HTTP_200_OK
    assert "/voluntarios" in openapi.json()["paths"]
