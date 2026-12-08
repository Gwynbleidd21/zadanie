import os

# `weather_api.main` builds a module-level app from the environment on import. Tests never use that app
# (they build their own with `create_app`), but the import must not fail without a `.env`.
os.environ.setdefault("OPENWEATHER_API_KEY", "test-key")
os.environ.setdefault("ADMIN_TOKEN", "test-token")

from collections.abc import Iterator
from pathlib import Path

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient

from tests.fakes import GEOCODING_URL, OPEN_METEO_URL, WEATHER_URL, FakeUpstream
from weather_api.config import Settings
from weather_api.main import create_app

API_KEY = "test-api-key"
ADMIN_TOKEN = "test-admin-token"
ADMIN_HEADERS = {"Authorization": f"Bearer {ADMIN_TOKEN}"}


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        openweather_api_key=API_KEY,
        admin_token=ADMIN_TOKEN,
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        openweather_weather_url=WEATHER_URL,
        openweather_geocoding_url=GEOCODING_URL,
        open_meteo_url=OPEN_METEO_URL,
    )


@pytest.fixture
def upstream() -> FakeUpstream:
    return FakeUpstream()


@pytest.fixture
def client(settings: Settings, upstream: FakeUpstream) -> Iterator[TestClient]:
    app = create_app(settings, transport=httpx.MockTransport(upstream.handle))
    with TestClient(app) as test_client:  # the context manager runs the lifespan (DB init, seeding, HTTP client)
        yield test_client
