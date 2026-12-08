"""OpenWeather: current weather and geocoding. Maps their payloads to our models (and nothing else does)."""

import datetime as dt
import logging
from dataclasses import dataclass
from typing import Any

import httpx2 as httpx
from pydantic import ValidationError

from weather_api.clients.http import get_json
from weather_api.config import Settings
from weather_api.errors import CityNotFoundError, UpstreamError
from weather_api.schemas import Units, WeatherOut

logger = logging.getLogger(__name__)

PROVIDER = "OpenWeather"


@dataclass(frozen=True)
class Location:
    name: str
    country: str
    latitude: float
    longitude: float


class OpenWeatherClient:
    def __init__(self, http: httpx.AsyncClient, settings: Settings) -> None:
        self._http = http
        self._settings = settings

    async def current_weather(self, city: str, units: Units) -> WeatherOut:
        try:
            data = await self._get(self._settings.openweather_weather_url, {"q": city, "units": units})
        except UpstreamError as exc:
            if exc.upstream_status == 404:
                raise CityNotFoundError(city) from exc
            raise
        try:
            return _to_weather(data, units)
        except (KeyError, IndexError, TypeError, ValueError, ValidationError) as exc:
            logger.warning("Unexpected %s weather payload (%s)", PROVIDER, type(exc).__name__)
            raise UpstreamError(PROVIDER) from exc

    async def geocode(self, city: str) -> Location:
        results = await self._get(self._settings.openweather_geocoding_url, {"q": city, "limit": 1})
        if not results:
            raise CityNotFoundError(city)
        try:
            match = results[0]
            return Location(name=match["name"], country=match["country"], latitude=match["lat"], longitude=match["lon"])
        except (KeyError, IndexError, TypeError) as exc:
            raise UpstreamError(PROVIDER) from exc

    async def _get(self, url: str, params: dict[str, Any]) -> Any:
        params = params | {"appid": self._settings.openweather_api_key.get_secret_value()}
        return await get_json(self._http, PROVIDER, url, params)


def _to_weather(data: dict[str, Any], units: Units) -> WeatherOut:
    # OpenWeather converts units itself when asked, so no Kelvin arithmetic here.
    city_tz = dt.timezone(dt.timedelta(seconds=data["timezone"]))
    main, wind, sys, weather = data["main"], data["wind"], data["sys"], data["weather"][0]
    return WeatherOut(
        id=data["id"],
        name=data["name"],
        country=sys["country"],
        description=weather["description"],
        icon=weather["icon"],
        temp=main["temp"],
        feels_like=main["feels_like"],
        temp_min=main["temp_min"],
        temp_max=main["temp_max"],
        pressure=main["pressure"],
        humidity=main["humidity"],
        wind_speed=wind["speed"],
        wind_deg=wind.get("deg"),
        visibility=data.get("visibility"),
        sunrise=dt.datetime.fromtimestamp(sys["sunrise"], tz=city_tz),
        sunset=dt.datetime.fromtimestamp(sys["sunset"], tz=city_tz),
        units=units,
    )
