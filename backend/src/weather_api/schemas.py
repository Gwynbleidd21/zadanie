"""Request and response models: the public contract of the API."""

import datetime as dt
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from weather_api.models import CITY_NAME_MAX_LENGTH

Units = Literal["metric", "imperial"]

CityName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=CITY_NAME_MAX_LENGTH)]


def _assume_utc(value: dt.datetime) -> dt.datetime:
    # SQLite does not store time zones; every timestamp we write is UTC.
    return value if value.tzinfo is not None else value.replace(tzinfo=dt.UTC)


UtcDatetime = Annotated[dt.datetime, AfterValidator(_assume_utc)]


class HealthOut(BaseModel):
    status: Literal["ok"] = "ok"


class WeatherOut(BaseModel):
    """Current weather. Temperatures are in °C (metric) or °F (imperial), wind in m/s or mph."""

    id: int
    name: str
    country: str
    description: str
    icon: str
    temp: float
    feels_like: float
    temp_min: float
    temp_max: float
    pressure: int
    humidity: int
    wind_speed: float
    wind_deg: int | None
    visibility: int | None
    # ISO 8601 with the city's own UTC offset, e.g. 2026-12-08T07:41:00+01:00
    sunrise: dt.datetime
    sunset: dt.datetime
    units: Units


class CityIn(BaseModel):
    name: CityName


class CityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: UtcDatetime


class CityWithWeatherOut(CityOut):
    searches: int
    # None when the provider could not answer for this city; the rest of the list is still returned.
    weather: WeatherOut | None


class ForecastDay(BaseModel):
    date: dt.date
    weather_code: int | None
    description: str
    temp_max: float | None
    temp_min: float | None
    precipitation_probability: int | None


class ForecastOut(BaseModel):
    city: str
    country: str
    latitude: float
    longitude: float
    timezone: str
    units: Units
    days: list[ForecastDay]
