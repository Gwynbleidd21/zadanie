# Backend

The weather API, built with FastAPI and SQLite.

## Running it

First create your local configuration and fill in the values (the OpenWeather key and an admin token):

```bash
cp .env.example .env
```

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
| `GET /forecast?city=Prague,CZ&days=10&units=metric` | Daily forecast, 1–16 days (default 10). Coordinates from OpenWeather geocoding, forecast from [Open-Meteo](https://open-meteo.com/) |
| `POST /cities`                             | Save a city                             |
| `DELETE /cities/{id}`                      | Remove a saved city (needs `Authorization: Bearer <ADMIN_TOKEN>`) |
| `GET /health`                              | Health check                            |
