FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /bin/

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project

COPY . .
RUN uv sync --locked

RUN useradd --system --no-create-home app && chown -R app /app
USER app

EXPOSE 8000

CMD ["uvicorn", "weather_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
