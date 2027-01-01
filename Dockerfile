# Imagem pequena: só numpy e a API. Os vetores já vêm prontos, então não há modelo de 118 MB aqui.
FROM python:3.12-slim AS pacotes
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra pg --no-cache

FROM python:3.12-slim
WORKDIR /app
RUN useradd --uid 10001 --no-create-home arquivo
COPY --from=pacotes /app/.venv .venv
COPY arquivo arquivo
COPY dados dados
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER arquivo
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/saude', timeout=2)"
CMD ["uvicorn", "arquivo.api:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]
