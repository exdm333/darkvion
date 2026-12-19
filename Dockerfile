# syntax=docker/dockerfile:1.7

ARG PYTHON_VERSION=3.12
ARG POETRY_VERSION=2.5.1

FROM python:${PYTHON_VERSION}-slim AS builder

ARG POETRY_VERSION
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    POETRY_NO_INTERACTION=1 \
    POETRY_NO_ANSI=1 \
    POETRY_VIRTUALENVS_CREATE=true \
    POETRY_VIRTUALENVS_IN_PROJECT=true

WORKDIR /app

RUN --mount=type=secret,id=build_ca,target=/etc/ssl/certs/ca-certificates.crt pip install "poetry==${POETRY_VERSION}"

COPY pyproject.toml poetry.lock ./

RUN --mount=type=secret,id=build_ca,target=/etc/ssl/certs/ca-certificates.crt --mount=type=cache,target=/root/.cache/pypoetry \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt poetry install --only main --no-root

FROM python:${PYTHON_VERSION}-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    TZ=Europe/Moscow \
    PATH="/app/.venv/bin:$PATH"

RUN apt-get update \
 && apt-get install -y --no-install-recommends tini tzdata \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1000 appuser && mkdir -p /app/logs && chown appuser /app/logs

WORKDIR /app

COPY --from=builder --chown=appuser:appuser /app/.venv /app/.venv
COPY --chown=appuser:appuser app/ ./app/
COPY --chown=appuser:appuser alembic.ini ./

USER appuser

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python", "-m", "app.main"]