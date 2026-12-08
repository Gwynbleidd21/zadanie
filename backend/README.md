# Backend

The weather API, built with FastAPI, SQLAlchemy 2.0 (async, SQLite by default) and httpx.

## Running it

First create your local configuration and fill in the values (the OpenWeather key and an admin token):

```bash
cp .env.example .env
```

With [uv](https://docs.astral.sh/uv/), which installs Python 3.12 for you:

```bash
uv sync
uv run uvicorn weather_api.main:app --reload
uv run pytest            # offline: upstream providers are faked, each test gets its own database
uv run ruff check . && uv run ruff format --check .
```

Or with Docker:

```bash
docker compose up --build
docker compose run --rm api pytest
```

The API runs on http://localhost:8000 and its interactive docs on http://localhost:8000/docs.

## Endpoints

The public API is versioned under `/api/v1`; the health probe stays at the root.

| Endpoint                                                   | What it does                                                                                                   |
| ---------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| `GET /api/v1/weather?city=Prague,CZ&units=metric`          | Current weather for a city (404 unknown city, 502 provider down)                                               |
| `GET /api/v1/forecast?city=Prague,CZ&days=10&units=metric` | Daily forecast, 1–16 days. Coordinates from OpenWeather geocoding, forecast from [Open-Meteo](https://open-meteo.com/) |
| `GET /api/v1/cities?search=pra&units=metric`               | Saved cities with search counts and current weather                                                            |
| `POST /api/v1/cities` `{"name": "Brno,CZ"}`                | Save a city (201, 409 if it already exists)                                                                    |
| `DELETE /api/v1/cities/{id}`                               | Remove a saved city (204). Needs `Authorization: Bearer <ADMIN_TOKEN>`                                         |
| `GET /health`                                              | Liveness probe (does not call providers)                                                                       |

## Layout

```
src/weather_api/
  main.py          create_app(): lifespan (DB, shared HTTP client, services), middleware, routers
  config.py        Settings from environment / .env
  dependencies.py  FastAPI dependencies (session, services, settings)
  security.py      require_admin
  errors.py        domain errors and their HTTP mapping
  db.py, models.py SQLAlchemy engine, session factory, tables, seeding
  schemas.py       request/response models (the API contract)
  cache.py         bounded in-process TTL cache
  clients/         OpenWeather and Open-Meteo clients: the only code that knows provider payloads
  services/        business logic: weather, forecast, cities
  routers/         thin HTTP layer: health, weather, forecast, cities
```
