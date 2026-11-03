# API de Gerenciamento de Voluntários

API REST para cadastro e controle de voluntários, construída com **FastAPI**,
**SQLAlchemy 2 assíncrono**, **PostgreSQL**, **Alembic** e **Poetry**.

## Stack

| Camada | Escolha |
| --- | --- |
| Framework | FastAPI (`fastapi[standard]`) |
| Validação/config | Pydantic v2 + `pydantic-settings` |
| ORM | SQLAlchemy 2 async, modelos `Mapped` + `MappedAsDataclass` |
| Banco | PostgreSQL 16 (`psycopg[binary]`); SQLite `aiosqlite` nos testes |
| Migrações | Alembic (async) |
| Autenticação | Token Bearer administrativo estático |
| Testes | pytest, pytest-asyncio, httpx ASGITransport, pytest-cov |
| Qualidade | Ruff (lint + formatação) |
| Empacotamento | Poetry 2 com `[dependency-groups]` |
| Entrega | Dockerfile multi-stage + `compose.yaml` + GitHub Actions |

## Estrutura

```text
.
├── volunteers_api/
│   ├── app.py            # create_app() e lifespan
│   ├── settings.py       # Settings/DatabaseSettings (pydantic-settings)
│   ├── database.py       # engine async, session factory, get_session
│   ├── models.py         # Base, enum e tabela de voluntários
│   ├── schemas.py        # entrada/saída separadas
│   ├── security.py       # token Bearer em tempo constante
│   └── routers/
│       ├── health.py     # / e /health
│       └── volunteers.py # CRUD /voluntarios
├── migrations/           # Alembic (env.py async + versions/)
├── tests/                # conftest, API, segurança, migração e persistência
├── docs/                 # referência da API e ADR de autenticação
├── Dockerfile
├── compose.yaml
├── alembic.ini
└── pyproject.toml
```

## Requisitos

- Python 3.13 ou superior
- Poetry 2.5 ou superior
- PostgreSQL 16 (local ou via `compose.yaml`)

## Configuração local

1. Crie o ambiente e instale as dependências:

   ```bash
   poetry env use 3.13
   poetry install
   ```

2. Copie o arquivo de exemplo e preencha os segredos:

   ```bash
   cp .env.example .env
   python -c "import secrets; print(secrets.token_urlsafe(32))"  # VOLUNTEER_API_TOKEN
   ```

   Edite `DATABASE_URL` com as credenciais do PostgreSQL local. `VOLUNTEER_API_TOKEN`
   é obrigatório; sem ele a API recusa iniciar.

3. Aplique as migrações:

   ```bash
   poetry run alembic upgrade head
   ```

4. Suba o servidor:

   ```bash
   poetry run uvicorn volunteers_api.app:app --reload --port 8001
   ```

   Swagger UI: <http://127.0.0.1:8001/docs> · ReDoc: <http://127.0.0.1:8001/redoc>

O driver é sempre assíncrono. `postgres://`, `postgresql://` e `sqlite://` são
normalizados para `postgresql+psycopg://` e `sqlite+aiosqlite://` ao carregar a
configuração; use a forma explícita se preferir.

## Banco e migrações

O runtime não cria tabelas com `create_all`: o schema é responsabilidade do Alembic.

```bash
poetry run alembic upgrade head          # aplica até a última revisão
poetry run alembic downgrade -1          # desfaz uma revisão
poetry run alembic current               # revisão aplicada
poetry run alembic revision --autogenerate -m "descricao"
```

A primeira revisão (`0001`) cria `volunteers` e o índice funcional parcial
`uq_volunteers_active_email_ci`, que garante e-mail único sem diferenciar
maiúsculas apenas entre registros ativos.

## Testes e qualidade

A suíte usa SQLite assíncrono em memória com `StaticPool` e não exige PostgreSQL.
A migração também é testada em um arquivo SQLite temporário.

```bash
poetry run pytest                # 33 testes, cobertura de branch
poetry run ruff check .
poetry run ruff format --check .
```

A configuração de cobertura inclui `concurrency = ["greenlet", "thread"]` para não
marcar como ausentes linhas executadas dentro do ORM assíncrono.

## Endpoints

Todas as rotas `/voluntarios` exigem `Authorization: Bearer <VOLUNTEER_API_TOKEN>`.

| Método | Rota | Descrição |
| --- | --- | --- |
| GET | `/` | Mensagem pública de boas-vindas |
| GET | `/health` | Verificação de saúde (usada pelo container) |
| POST | `/voluntarios` | Cadastra um voluntário |
| GET | `/voluntarios` | Lista ativos, com filtros e paginação |
| GET | `/voluntarios/{vol_id}` | Consulta um voluntário |
| PUT | `/voluntarios/{vol_id}` | Atualiza todos os dados do voluntário |
| DELETE | `/voluntarios/{vol_id}` | Exclusão lógica (não apaga a linha) |

A listagem aceita `disponibilidade`, `cargo`, `limit` (1–100, padrão 50) e `offset`
(padrão 0). A resposta continua sendo uma lista simples para preservar o contrato
existente; o envelope paginado não foi introduzido.

Referência completa, exemplos e códigos de erro: [`docs/API.md`](docs/API.md).

## Autenticação

O desafio define um token Bearer estático, sem usuários, login ou papéis. Por isso a
API **não implementa JWT**: ela lê `VOLUNTEER_API_TOKEN` via `pydantic-settings` e
compara o valor em tempo constante com `hmac.compare_digest`. Requisições sem token
ou com token inválido recebem `401` e `WWW-Authenticate: Bearer`.

`SECRET_KEY` faz parte do contrato de configuração e é exigida pelo `compose.yaml`,
mas ainda não é consumida pela aplicação: não há emissão de tokens por usuário. A
justificativa e as consequências estão em
[`docs/ADR-001-autenticacao-token-estatico.md`](docs/ADR-001-autenticacao-token-estatico.md).

O token é administrativo e dá acesso a todos os registros. Não o coloque em
aplicações de navegador, repositórios, logs ou mensagens. A rotação é manual.

## Docker e Compose

O `Dockerfile` é multi-stage, roda como usuário não-root, usa `python:3.13-slim` e
executa `alembic upgrade head` antes de iniciar o Uvicorn. O healthcheck chama
`/health` via `urllib` (a imagem slim não tem `curl`).

O `compose.yaml` sobe a API e PostgreSQL 16 com volume persistente, healthchecks,
`restart: unless-stopped` e porta do banco publicada apenas em `127.0.0.1`.

```bash
export POSTGRES_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
export VOLUNTEER_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
docker compose up --build
```

As três variáveis são obrigatórias via `${VAR:?}`; o compose falha se alguma faltar.
Em EasyPanel ou outro provedor, configure-as no gerenciador de segredos e use o
`Dockerfile` como build. **Nenhum deploy público foi validado neste repositório**;
a entrega cobre imagem, compose e CI, não uma instância em produção.

## CI

`.github/workflows/ci.yml` roda `ruff check`, `ruff format --check` e `pytest` em
Python 3.13 e 3.14. A matriz não inclui 3.12 porque `requires-python` é `>=3.13,<4.0`;
3.14 mantém a cobertura em duas versões suportadas.

## LGPD e limites

A autenticação por token não completa conformidade com a LGPD. Antes de usar dados
reais ou publicar o backend, ainda é necessário definir e implementar base legal,
consentimento versionado, retenção e eliminação, atendimento a solicitações dos
titulares (acesso, correção, exclusão e revogação), aviso de privacidade e contato
responsável. Também faltam HTTPS, CORS explícito, rate limiting, backups
criptografados e proteção de logs.
