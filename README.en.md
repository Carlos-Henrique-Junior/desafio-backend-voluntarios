# Volunteer Management API

REST API for registering and managing volunteers, built with **FastAPI**,
**asynchronous SQLAlchemy 2**, **PostgreSQL**, **Alembic** and **Poetry**.

## Stack

| Layer | Choice |
| --- | --- |
| Framework | FastAPI (`fastapi[standard]`) |
| Validation/config | Pydantic v2 + `pydantic-settings` |
| ORM | SQLAlchemy 2 async, `Mapped` + `MappedAsDataclass` models |
| Database | PostgreSQL 16 (`psycopg[binary]`); SQLite `aiosqlite` in tests |
| Migrations | Alembic (async) |
| Authentication | Static administrative Bearer token |
| Tests | pytest, pytest-asyncio, httpx ASGITransport, pytest-cov |
| Quality | Ruff (lint + formatting) |
| Packaging | Poetry 2 with `[dependency-groups]` |
| Delivery | Multi-stage Dockerfile + `compose.yaml` + GitHub Actions |

## Structure

```text
.
├── volunteers_api/
│   ├── app.py            # create_app() and lifespan
│   ├── settings.py       # Settings/DatabaseSettings (pydantic-settings)
│   ├── database.py       # async engine, session factory, get_session
│   ├── models.py         # Base, enum and volunteers table
│   ├── schemas.py        # separate input/output
│   ├── security.py       # constant-time Bearer token
│   └── routers/
│       ├── health.py     # / and /health
│       └── volunteers.py # CRUD /voluntarios
├── migrations/           # Alembic (async env.py + versions/)
├── tests/                # conftest, API, security, migration and persistence
├── docs/                 # API reference and authentication ADR
├── Dockerfile
├── compose.yaml
├── alembic.ini
└── pyproject.toml
```

## Requirements

- Python 3.13 or higher
- Poetry 2.5 or higher
- PostgreSQL 16 (local or via `compose.yaml`)

## Local setup

1. Create the environment and install the dependencies:

   ```bash
   poetry env use 3.13
   poetry install
   ```

2. Copy the example file and fill in the secrets:

   ```bash
   cp .env.example .env
   python -c "import secrets; print(secrets.token_urlsafe(32))"  # VOLUNTEER_API_TOKEN
   ```

   Edit `DATABASE_URL` with your local PostgreSQL credentials. `VOLUNTEER_API_TOKEN`
   is mandatory; without it the API refuses to start.

3. Apply the migrations:

   ```bash
   poetry run alembic upgrade head
   ```

4. Start the server:

   ```bash
   poetry run uvicorn volunteers_api.app:app --reload --port 8001
   ```

   Swagger UI: <http://127.0.0.1:8001/docs> · ReDoc: <http://127.0.0.1:8001/redoc>

The driver is always asynchronous. `postgres://`, `postgresql://` and `sqlite://` are
normalized to `postgresql+psycopg://` and `sqlite+aiosqlite://` when loading the
configuration; use the explicit form if you prefer.

## Database and migrations

The runtime does not create tables with `create_all`: the schema is Alembic's
responsibility.

```bash
poetry run alembic upgrade head          # applies up to the latest revision
poetry run alembic downgrade -1          # undoes one revision
poetry run alembic current               # applied revision
poetry run alembic revision --autogenerate -m "descricao"
```

The first revision (`0001`) creates `volunteers` and the partial functional index
`uq_volunteers_active_email_ci`, which guarantees a unique case-insensitive email
only among active records.

## Tests and quality

The suite uses in-memory asynchronous SQLite with `StaticPool` and does not require
PostgreSQL. The migration is also tested against a temporary SQLite file.

```bash
poetry run pytest                # 33 tests, branch coverage
poetry run ruff check .
poetry run ruff format --check .
```

The coverage configuration includes `concurrency = ["greenlet", "thread"]` so that
lines executed inside the asynchronous ORM are not marked as missing.

## Endpoints

All `/voluntarios` routes require `Authorization: Bearer <VOLUN...N>`.

| Method | Route | Description |
| --- | --- | --- |
| GET | `/` | Public welcome message |
| GET | `/health` | Health check (used by the container) |
| POST | `/voluntarios` | Registers a volunteer |
| GET | `/voluntarios` | Lists active records, with filters and pagination |
| GET | `/voluntarios/{vol_id}` | Fetches a volunteer |
| PUT | `/voluntarios/{vol_id}` | Updates all of the volunteer's data |
| DELETE | `/voluntarios/{vol_id}` | Logical deletion (does not erase the row) |

The listing accepts `disponibilidade`, `cargo`, `limit` (1–100, default 50) and `offset`
(default 0). The response remains a plain list to preserve the existing contract;
the paginated envelope was not introduced.

Full reference, examples and error codes: [`docs/API.md`](docs/API.md).

## Authentication

The challenge specifies a static Bearer token, with no users, login or roles. For this
reason the API **does not implement JWT**: it reads `VOLUNTEER_API_TOKEN` via
`pydantic-settings` and compares the value in constant time with
`hmac.compare_digest`. Requests without a token or with an invalid token receive
`401` and `WWW-Authenticate: Bearer`.

`SECRET_KEY` is part of the configuration contract and is required by `compose.yaml`,
but it is not yet consumed by the application: there is no per-user token issuance.
The rationale and consequences are in
[`docs/ADR-001-autenticacao-token-estatico.md`](docs/ADR-001-autenticacao-token-estatico.md).

The token is administrative and grants access to all records. Do not place it in
browser applications, repositories, logs or messages. Rotation is manual.

## Docker and Compose

The `Dockerfile` is multi-stage, runs as a non-root user, uses `python:3.13-slim` and
runs `alembic upgrade head` before starting Uvicorn. The healthcheck calls
`/health` via `urllib` (the slim image has no `curl`).

The `compose.yaml` brings up the API and PostgreSQL 16 with a persistent volume,
healthchecks, `restart: unless-stopped` and the database port published only on
`127.0.0.1`.

```bash
export POSTGRES_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
export VOLUNTEER_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
docker compose up --build
```

All three variables are mandatory via `${VAR:?}`; the compose fails if any is missing.
On EasyPanel or another provider, configure them in the secret manager and use the
`Dockerfile` as the build. **No public deployment has been validated in this
repository**; the delivery covers the image, compose and CI, not a production
instance.

## CI

`.github/workflows/ci.yml` runs `ruff check`, `ruff format --check` and `pytest` on
Python 3.13 and 3.14. The matrix does not include 3.12 because `requires-python` is
`>=3.13,<4.0`; 3.14 keeps coverage on two supported versions.

## LGPD and limits

Token authentication does not amount to LGPD compliance. Before using real data or
publishing the backend, it is still necessary to define and implement a legal basis,
versioned consent, retention and erasure, handling of data-subject requests
(access, correction, deletion and revocation), a privacy notice and a responsible
contact. HTTPS, explicit CORS, rate limiting, encrypted backups and log protection
are also missing.
