# syntax=docker/dockerfile:1

FROM python:3.13-slim-bookworm@sha256:70bda1e795ded2a684ef9815955e05829b14ee5bb5c3eb2a940648e88f10fce9 AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copie apenas os metadados antes das dependências para preservar o cache de camadas.
COPY pyproject.toml README.md ./
RUN python - <<'PY'
import subprocess
import tomllib

with open("pyproject.toml", "rb") as file:
    dependencies = tomllib.load(file)["project"]["dependencies"]

subprocess.run(["pip", "install", *dependencies], check=True)
PY

COPY volunteers_api ./volunteers_api
RUN pip install --no-deps .

FROM python:3.13-slim-bookworm@sha256:70bda1e795ded2a684ef9815955e05829b14ee5bb5c3eb2a940648e88f10fce9 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN groupadd --system app && useradd --system --create-home --gid app app

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=app:app alembic.ini ./
COPY --chown=app:app migrations ./migrations
COPY --chown=app:app volunteers_api ./volunteers_api

USER app

EXPOSE 8000

# A imagem slim não tem curl; use urllib contra a rota de saúde.
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"]

# Migrações antes de subir a API e exec para o Uvicorn receber SIGTERM.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn volunteers_api.app:app --host 0.0.0.0 --port 8000 --proxy-headers"]
