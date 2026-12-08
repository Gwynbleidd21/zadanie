"""FastAPI dependencies. Long-lived objects are built once in the app lifespan and read from `app.state`."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from weather_api.config import Settings
from weather_api.services.cities import CityService
from weather_api.services.forecast import ForecastService
from weather_api.services.weather import WeatherService


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.session_factory() as session:
        yield session


def get_city_service(session: Annotated[AsyncSession, Depends(get_session)]) -> CityService:
    return CityService(session)


def get_weather_service(request: Request) -> WeatherService:
    service: WeatherService = request.app.state.weather_service
    return service


def get_forecast_service(request: Request) -> ForecastService:
    service: ForecastService = request.app.state.forecast_service
    return service


SettingsDep = Annotated[Settings, Depends(get_settings)]
CityServiceDep = Annotated[CityService, Depends(get_city_service)]
WeatherServiceDep = Annotated[WeatherService, Depends(get_weather_service)]
ForecastServiceDep = Annotated[ForecastService, Depends(get_forecast_service)]
