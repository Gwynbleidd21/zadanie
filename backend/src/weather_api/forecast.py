"""Daily multi-day forecast.

A city name is resolved to coordinates with OpenWeather's geocoding API (same naming as the rest of the API,
e.g. "Prague,CZ"). The daily forecast comes from Open-Meteo, because the free OpenWeather plan stops at 5 days.
"""

import datetime as dt
import logging
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

import requests
from pydantic import BaseModel

from weather_api.config import Settings

logger = logging.getLogger(__name__)

Units = Literal["metric", "imperial"]

# WMO weather interpretation codes, as returned by Open-Meteo.
WMO_DESCRIPTIONS: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


class ForecastDay(BaseModel):
    date: dt.date
    weather_code: int | None
    description: str
    temp_max: float | None
    temp_min: float | None
    precipitation_probability: int | None


class Forecast(BaseModel):
    city: str
    country: str
    latitude: float
    longitude: float
    timezone: str
    units: Units
    days: list[ForecastDay]


class CityNotFoundError(Exception):
    pass


class UpstreamError(Exception):
    pass


@dataclass(frozen=True)
class Location:
    name: str
    country: str
    latitude: float
    longitude: float


HttpGet = Callable[..., requests.Response]


def describe_weather_code(code: int | None) -> str:
    return WMO_DESCRIPTIONS.get(code, "Unknown") if code is not None else "Unknown"


def parse_daily(daily: dict[str, list[Any]]) -> list[ForecastDay]:
    """Turn Open-Meteo's column-oriented `daily` block into one row per day. Missing values stay None."""
    return [
        ForecastDay(
            date=day,
            weather_code=code,
            description=describe_weather_code(code),
            temp_max=temp_max,
            temp_min=temp_min,
            precipitation_probability=precipitation,
        )
        for day, code, temp_max, temp_min, precipitation in zip(
            daily["time"],
            daily["weather_code"],
            daily["temperature_2m_max"],
            daily["temperature_2m_min"],
            daily["precipitation_probability_max"],
            strict=True,
        )
    ]


class ForecastService:
    def __init__(
        self,
        settings: Settings,
        http_get: HttpGet = requests.get,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings
        self._http_get = http_get
        self._clock = clock
        # Bounded LRU with TTL: keys come from user input, so the cache must not grow without limit.
        self._cache: OrderedDict[tuple[str, int, str], tuple[float, Forecast]] = OrderedDict()
        self._lock = threading.Lock()

    def get_forecast(self, city: str, days: int, units: Units) -> Forecast:
        key = (city.lower(), days, units)
        cached = self._cache_get(key)
        if cached is not None:
            return cached

        location = self._geocode(city)
        forecast = self._fetch_forecast(location, days, units)
        self._cache_set(key, forecast)  # only successful results are cached
        return forecast

    def _geocode(self, city: str) -> Location:
        results = self._get_json(
            self._settings.openweather_geocoding_url,
            {"q": city, "limit": 1, "appid": self._settings.openweather_api_key.get_secret_value()},
        )
        if not results:
            raise CityNotFoundError(city)
        match = results[0]
        return Location(name=match["name"], country=match["country"], latitude=match["lat"], longitude=match["lon"])

    def _fetch_forecast(self, location: Location, days: int, units: Units) -> Forecast:
        payload = self._get_json(
            self._settings.open_meteo_url,
            {
                "latitude": location.latitude,
                "longitude": location.longitude,
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "forecast_days": days,
                "timezone": "auto",  # dates are local to the city, not to the server
                "temperature_unit": "fahrenheit" if units == "imperial" else "celsius",
            },
        )
        try:
            return Forecast(
                city=location.name,
                country=location.country,
                latitude=location.latitude,
                longitude=location.longitude,
                timezone=payload["timezone"],
                units=units,
                days=parse_daily(payload["daily"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning("Unexpected forecast payload shape (%s)", type(exc).__name__)
            raise UpstreamError("Unexpected forecast payload") from exc

    def _get_json(self, url: str, params: dict[str, Any]) -> Any:
        try:
            response = self._http_get(url, params=params, timeout=self._settings.openweather_timeout_seconds)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            # Log only the exception type: requests messages include the full URL, which may carry the API key.
            logger.warning("Upstream request to %s failed (%s)", url, type(exc).__name__)
            raise UpstreamError(url) from exc

    def _cache_get(self, key: tuple[str, int, str]) -> Forecast | None:
        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return None
            expires_at, forecast = entry
            if expires_at <= self._clock():
                del self._cache[key]
                return None
            self._cache.move_to_end(key)
            return forecast

    def _cache_set(self, key: tuple[str, int, str], forecast: Forecast) -> None:
        with self._lock:
            self._cache[key] = (self._clock() + self._settings.forecast_cache_ttl_seconds, forecast)
            self._cache.move_to_end(key)
            while len(self._cache) > self._settings.forecast_cache_max_entries:
                self._cache.popitem(last=False)
