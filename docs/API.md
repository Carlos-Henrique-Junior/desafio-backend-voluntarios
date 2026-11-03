# API de Voluntários

Referência funcional da API REST para cadastro e gerenciamento de voluntários.
A especificação interativa fica em `/docs` (Swagger UI) e `/redoc`.

## Acesso local

- Base URL: `http://localhost:8001`
- Swagger UI: `http://localhost:8001/docs`
- ReDoc: `http://localhost:8001/redoc`
- OpenAPI: `http://localhost:8001/openapi.json`

## Autenticação

Todas as rotas `/voluntarios` exigem o cabeçalho:

```http
Authorization: Bearer $VOLUNTEER_API_TOKEN
```

O token é único, administrativo e compartilhado; não há contas, papéis ou login.
Sem `VOLUNTEER_API_TOKEN` no ambiente a aplicação não inicia. Requisição sem o
cabeçalho ou com token inválido recebe `401` com `WWW-Authenticate: Bearer`.

```bash
curl http://localhost:8001/voluntarios \
  -H "Authorization: Bearer $VOLUNTEER_API_TOKEN"
```

O token dá acesso a todos os registros. Não o coloque em aplicações de navegador,
repositórios, logs ou mensagens. A decisão de não usar JWT está registrada em
[`ADR-001-autenticacao-token-estatico.md`](ADR-001-autenticacao-token-estatico.md).

Rotas públicas: `GET /` e `GET /health`. Nenhuma delas retorna dados pessoais.

## Modelo de dados

Corpo aceito no cadastro e na atualização (`PUT` substitui todos os campos):

```json
{
  "name": "Ana Souza",
  "email": "ana@example.com",
  "telefone": "21999999999",
  "cargo_pretendido": "Desenvolvedora",
  "disponibilidade": "manha"
}
```

Resposta de um voluntário:

```json
{
  "name": "Ana Souza",
  "email": "ana@example.com",
  "telefone": "21999999999",
  "cargo_pretendido": "Desenvolvedora",
  "disponibilidade": "manha",
  "id": 1,
  "active": true,
  "created_at": "2026-11-03T18:00:00Z"
}
```

Valores permitidos para `disponibilidade`: `manha`, `tarde` ou `noite`.

Regras de validação:

- `name` e `cargo_pretendido`: 1 a 100 caracteres.
- `telefone`: 10 ou 11 dígitos numéricos (sem máscara).
- `email`: formato válido e exclusivo entre voluntários ativos; a comparação ignora
  maiúsculas. A exclusão é lógica, portanto o e-mail de um registro removido pode ser
  reutilizado.

## Endpoints

### GET `/`

Mensagem pública de boas-vindas.

```json
{"message": "API funcionando!"}
```

### GET `/health`

Verificação de saúde usada pelo healthcheck do container.

```json
{"status": "ok"}
```

### POST `/voluntarios`

Cadastra um voluntário. Retorna `201 Created` com o registro criado.

```bash
curl -X POST http://localhost:8001/voluntarios \
  -H "Authorization: Bearer $VOLUNTEER_API_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Ana Souza",
    "email": "ana@example.com",
    "telefone": "21999999999",
    "cargo_pretendido": "Desenvolvedora",
    "disponibilidade": "manha"
  }'
```

E-mail já usado por outro ativo retorna `409 Conflict`:

```json
{"detail": "Email já registado."}
```

### GET `/voluntarios`

Lista voluntários ativos, ordenados por `id`. Resposta: array JSON.

Parâmetros opcionais:

| Parâmetro | Tipo | Padrão | Regra |
| --- | --- | --- | --- |
| `disponibilidade` | enum | — | `manha`, `tarde` ou `noite` |
| `cargo` | string | — | 1 a 100 caracteres; igualdade exata |
| `limit` | inteiro | 50 | 1 a 100 |
| `offset` | inteiro | 0 | maior ou igual a 0 |

```text
GET /voluntarios?disponibilidade=manha&cargo=Desenvolvedora&limit=20&offset=0
```

A resposta é uma lista simples (sem envelope de paginação) para preservar o contrato
existente. Use `limit`/`offset` para navegar; valores fora da faixa retornam `422`.

### GET `/voluntarios/{vol_id}`

Consulta um voluntário ativo. Retorna `404` quando o identificador não existe ou o
registro foi removido:

```json
{"detail": "Voluntário não encontrado"}
```

### PUT `/voluntarios/{vol_id}`

Atualiza todos os campos do voluntário; use o mesmo corpo do `POST`. Campos ausentes
geram `422`, não atualização parcial. O e-mail pode ser mantido, mas não pode
pertencer a outro ativo (`409`). `created_at` não muda. Retorna `200` com o registro.

### DELETE `/voluntarios/{vol_id}`

Exclusão lógica: marca `active = false` e retorna `204 No Content` sem corpo. O
registro deixa de aparecer em consultas e listagens, e o e-mail pode ser reutilizado.
Identificador inexistente ou já removido retorna `404`.

## Status HTTP

| Código | Significado |
| --- | --- |
| `200` | Consulta ou atualização concluída |
| `201` | Voluntário criado |
| `204` | Exclusão lógica concluída, sem corpo |
| `401` | Token Bearer ausente ou inválido |
| `404` | Voluntário não encontrado (ou inativo) |
| `409` | E-mail já registado por outro voluntário ativo |
| `422` | Corpo, e-mail, telefone, enum ou paginação inválidos |
| `500` | Erro interno; consultar os logs do serviço |

Erros de regra de negócio usam `{"detail": "..."}`. Erros de validação do FastAPI
usam a lista `detail` com `loc`, `msg` e `type`.

> Mudança em relação à versão anterior: e-mail duplicado passou de `400` para `409`,
> refletindo conflito de unicidade. Ajuste clientes que comparavam o código antigo.

## Execução e migrações

```bash
poetry install
poetry run alembic upgrade head
poetry run uvicorn volunteers_api.app:app --reload --port 8001
```

O schema não é criado pela aplicação em runtime; `alembic upgrade head` é obrigatório
antes do primeiro uso. Para testes e qualidade:

```bash
poetry run pytest
poetry run ruff check .
poetry run ruff format --check .
```

Os testes usam SQLite assíncrono e não precisam de PostgreSQL. A migração `0001` é
validada em SQLite temporário; em produção o alvo é PostgreSQL 16.

## Segurança e operação

- `DATABASE_URL`, `VOLUNTEER_API_TOKEN` e `SECRET_KEY` vêm do ambiente/`.env` e não
  são versionados. `SECRET_KEY` ainda não é consumida pela API; está reservada para
  autenticação por usuário.
- O token é comparado em tempo constante e não é gravado em log.
- O container roda como usuário não-root, aplica migrações no start e expõe `/health`
  para o healthcheck.
- Não há CORS, rate limiting, HTTPS ou backup implementados neste repositório.

A proteção por token não completa conformidade com a LGPD. Antes de usar dados reais
ou publicar o backend, defina base legal e consentimento versionado, retenção e
eliminação, atendimento a solicitações dos titulares, aviso de privacidade e contato
responsável. Configure também HTTPS, origens CORS explícitas, rate limiting, backups
criptografados e proteção de logs.
