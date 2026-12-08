from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import StringConstraints

from weather_api.config import get_settings
from weather_api.forecast import CityNotFoundError, Forecast, ForecastService, Units, UpstreamError

router = APIRouter(tags=["forecast"])

CityQuery = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    Query(description="City name, optionally with a country code, e.g. `Prague,CZ`"),
]
DaysQuery = Annotated[int, Query(ge=1, le=16, description="Number of days, including today")]


@lru_cache
def get_forecast_service() -> ForecastService:
    return ForecastService(get_settings())


# A plain `def` on purpose: the service uses blocking HTTP calls, so FastAPI runs it in its threadpool
# instead of blocking the event loop.
@router.get(
    "/forecast",
    response_model=Forecast,
    responses={404: {"description": "City not found"}, 502: {"description": "Forecast provider unavailable"}},
)
def get_forecast(
    city: CityQuery,
    service: Annotated[ForecastService, Depends(get_forecast_service)],
    days: DaysQuery = 10,
    units: Units = "metric",
) -> Forecast:
    try:
        return service.get_forecast(city, days, units)
    except CityNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="City not found") from None
    except UpstreamError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail="Forecast provider unavailable"
        ) from None
