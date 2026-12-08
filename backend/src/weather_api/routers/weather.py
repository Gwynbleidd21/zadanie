from typing import Annotated

from fastapi import APIRouter, Query

from weather_api.dependencies import CityServiceDep, WeatherServiceDep
from weather_api.schemas import CityName, Units, WeatherOut

router = APIRouter(tags=["weather"])

CityQuery = Annotated[CityName, Query(description="City name, optionally with a country code, e.g. `Prague,CZ`")]


@router.get(
    "/weather",
    responses={404: {"description": "City not found"}, 502: {"description": "Weather provider unavailable"}},
)
async def get_weather(
    city: CityQuery,
    weather: WeatherServiceDep,
    cities: CityServiceDep,
    units: Units = "metric",
) -> WeatherOut:
    await cities.record_search(city)
    return await weather.get_current(city, units)
