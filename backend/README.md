# Backend

The weather API, built with FastAPI and SQLite.

## Running it

With [uv](https://docs.astral.sh/uv/), which installs Python 3.12 for you:

```bash
uv sync
uv run uvicorn weather_api.main:app --reload
uv run pytest
```

Or with Docker:

```bash
docker compose up --build
docker compose run --rm api pytest
```

The API runs on http://localhost:8000 and its interactive docs on http://localhost:8000/docs.

## Endpoints

| Endpoint                                   | What it does                            |
| ------------------------------------------ | --------------------------------------- |
| `GET /weather?city=Prague,CZ&units=metric` | Current weather for a city              |
| `GET /cities`                              | Saved cities with their current weather |
| `POST /cities`                             | Save a city                             |
| `DELETE /cities/{id}?token=...`            | Remove a saved city                     |
| `GET /health`                              | Health check                            |
