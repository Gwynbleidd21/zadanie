"""Open-Meteo: daily forecasts (free, no API key, up to 16 days)."""

import logging
from dataclasses import dataclass
from typing import Any

import httpx2 as httpx
from pydantic import ValidationError

from weather_api.clients.http import get_json
from weather_api.config import Settings
from weather_api.errors import UpstreamError
from weather_api.schemas import ForecastDay, Units

logger = logging.getLogger(__name__)

PROVIDER = "Open-Meteo"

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


@dataclass(frozen=True)
class DailyForecast:
    timezone: str
    days: list[ForecastDay]


class OpenMeteoClient:
    def __init__(self, http: httpx.AsyncClient, settings: Settings) -> None:
        self._http = http
        self._settings = settings

    async def daily_forecast(self, latitude: float, longitude: float, days: int, units: Units) -> DailyForecast:
        payload = await get_json(
            self._http,
            PROVIDER,
            self._settings.open_meteo_url,
            {
                "latitude": latitude,
                "longitude": longitude,
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "forecast_days": days,
                "timezone": "auto",  # dates are local to the city, not to the server
                "temperature_unit": "fahrenheit" if units == "imperial" else "celsius",
            },
        )
        try:
            return DailyForecast(timezone=payload["timezone"], days=parse_daily(payload["daily"]))
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            logger.warning("Unexpected %s payload (%s)", PROVIDER, type(exc).__name__)
            raise UpstreamError(PROVIDER) from exc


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
