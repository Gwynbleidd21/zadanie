from typing import Annotated

from fastapi import APIRouter, Query

from weather_api.dependencies import ForecastServiceDep
from weather_api.routers.weather import CityQuery
from weather_api.schemas import ForecastOut, Units

router = APIRouter(tags=["forecast"])

DaysQuery = Annotated[int, Query(ge=1, le=16, description="Number of days, including today")]


@router.get(
    "/forecast",
    responses={404: {"description": "City not found"}, 502: {"description": "Forecast provider unavailable"}},
)
async def get_forecast(
    city: CityQuery,
    forecasts: ForecastServiceDep,
    days: DaysQuery = 10,
    units: Units = "metric",
) -> ForecastOut:
    return await forecasts.get_forecast(city, days, units)
