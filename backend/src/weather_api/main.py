from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2 as httpx
from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from weather_api.cache import TTLCache
from weather_api.clients.open_meteo import OpenMeteoClient
from weather_api.clients.openweather import OpenWeatherClient
from weather_api.config import Settings, get_settings
from weather_api.db import create_engine, create_session_factory, init_db, seed_default_cities
from weather_api.errors import register_exception_handlers
from weather_api.routers import cities, forecast, health, weather
from weather_api.services.forecast import ForecastService
from weather_api.services.weather import WeatherService

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """Build the application.

    `transport` replaces the network layer of the shared HTTP client (tests use `httpx.MockTransport`).
    """
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(settings.database_url)
        await init_db(engine)
        session_factory = create_session_factory(engine)
        if settings.seed_default_cities:
            async with session_factory() as session:
                await seed_default_cities(session)

        # One pooled HTTP client for the whole process, closed on shutdown.
        async with httpx.AsyncClient(timeout=settings.upstream_timeout_seconds, transport=transport) as http:
            openweather = OpenWeatherClient(http, settings)
            app.state.session_factory = session_factory
            app.state.weather_service = WeatherService(
                openweather, TTLCache(settings.weather_cache_ttl_seconds, settings.cache_max_entries)
            )
            app.state.forecast_service = ForecastService(
                openweather,
                OpenMeteoClient(http, settings),
                TTLCache(settings.forecast_cache_ttl_seconds, settings.cache_max_entries),
            )
            yield

        await engine.dispose()

    app = FastAPI(title="Weather API", version="1.0.0", debug=settings.debug, lifespan=lifespan)
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_exception_handlers(app)

    # Probes stay unversioned at the root; the public API is versioned.
    app.include_router(health.router)
    api = APIRouter(prefix=API_PREFIX)
    for module in (weather, cities, forecast):
        api.include_router(module.router)
    app.include_router(api)

    return app


app = create_app()
