import datetime as dt

import httpx2 as httpx
import pytest

from tests.fakes import GEOCODING_URL, METEO_PAYLOAD, OPEN_METEO_URL
from weather_api.clients.open_meteo import describe_weather_code, parse_daily
from weather_api.schemas import ForecastDay


def test_returns_daily_forecast(client, upstream):
    response = client.get("/api/v1/forecast", params={"city": "Prague,CZ"})

    assert response.status_code == 200
    body = response.json()
    assert (body["city"], body["country"], body["timezone"], body["units"]) == (
        "Prague",
        "CZ",
        "Europe/Prague",
        "metric",
    )
    assert body["days"][0] == {
        "date": "2026-12-08",
        "weather_code": 71,
        "description": "Slight snowfall",
        "temp_max": 1.5,
        "temp_min": -2.0,
        "precipitation_probability": 93,
    }
    (meteo,) = upstream.requests_to(OPEN_METEO_URL)
    assert meteo.url.params["latitude"] == "50.08"
    assert meteo.url.params["longitude"] == "14.42"
    assert meteo.url.params["forecast_days"] == "10"
    assert meteo.url.params["timezone"] == "auto"
    assert meteo.url.params["temperature_unit"] == "celsius"
    assert "appid" not in meteo.url.params  # the OpenWeather key is never sent to a third party


def test_imperial_units_request_fahrenheit(client, upstream):
    body = client.get("/api/v1/forecast", params={"city": "Prague,CZ", "units": "imperial", "days": 3}).json()

    assert body["units"] == "imperial"
    (meteo,) = upstream.requests_to(OPEN_METEO_URL)
    assert meteo.url.params["temperature_unit"] == "fahrenheit"
    assert meteo.url.params["forecast_days"] == "3"


def test_caches_per_city_days_and_units(client, upstream):
    client.get("/api/v1/forecast", params={"city": "Prague,CZ"})
    client.get("/api/v1/forecast", params={"city": "prague,cz"})
    assert len(upstream.requests_to(GEOCODING_URL)) == 1

    client.get("/api/v1/forecast", params={"city": "Prague,CZ", "days": 5})
    assert len(upstream.requests_to(GEOCODING_URL)) == 2


def test_unknown_city_returns_404(client, upstream):
    response = client.get("/api/v1/forecast", params={"city": "Atlantis123"})

    assert response.status_code == 404
    assert upstream.requests_to(OPEN_METEO_URL) == []


@pytest.mark.parametrize(
    ("host", "failure"),
    [("meteo.test", 400), ("meteo.test", httpx.ConnectError("down")), ("openweather.test", 503)],
    ids=["meteo-http-error", "meteo-connect-error", "geocoding-error"],
)
def test_provider_failure_returns_502_and_is_not_cached(client, upstream, host, failure):
    upstream.failures[host] = failure
    assert client.get("/api/v1/forecast", params={"city": "Prague,CZ"}).status_code == 502

    del upstream.failures[host]
    assert client.get("/api/v1/forecast", params={"city": "Prague,CZ"}).status_code == 200


def test_malformed_forecast_payload_returns_502(client, upstream):
    upstream.forecast = {"unexpected": "shape"}

    assert client.get("/api/v1/forecast", params={"city": "Prague,CZ"}).status_code == 502


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"city": "   "},
        {"city": "Prague,CZ", "days": 0},
        {"city": "Prague,CZ", "days": 17},
        {"city": "Prague,CZ", "units": "kelvin"},
    ],
    ids=["missing-city", "blank-city", "zero-days", "too-many-days", "bad-units"],
)
def test_validates_input(client, upstream, params):
    assert client.get("/api/v1/forecast", params=params).status_code == 422
    assert upstream.requests == []


def test_parse_daily_builds_one_row_per_day_and_keeps_missing_values():
    assert parse_daily(METEO_PAYLOAD["daily"]) == [
        ForecastDay(
            date=dt.date(2026, 12, 8),
            weather_code=71,
            description="Slight snowfall",
            temp_max=1.5,
            temp_min=-2.0,
            precipitation_probability=93,
        ),
        ForecastDay(
            date=dt.date(2026, 12, 9),
            weather_code=None,
            description="Unknown",
            temp_max=3.0,
            temp_min=None,
            precipitation_probability=None,
        ),
    ]


def test_describe_weather_code_handles_unknown_codes():
    assert describe_weather_code(0) == "Clear sky"
    assert describe_weather_code(1234) == "Unknown"
    assert describe_weather_code(None) == "Unknown"
