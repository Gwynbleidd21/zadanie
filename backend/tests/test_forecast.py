import datetime as dt
from typing import Any

import pytest
import requests
from fastapi.testclient import TestClient

from weather_api.config import Settings
from weather_api.forecast import (
    CityNotFoundError,
    Forecast,
    ForecastDay,
    ForecastService,
    UpstreamError,
    describe_weather_code,
    parse_daily,
)
from weather_api.main import app
from weather_api.routers.forecast import get_forecast_service

GEO_URL = "https://geo.test/direct"
METEO_URL = "https://meteo.test/forecast"

PRAGUE_GEO = [{"name": "Prague", "country": "CZ", "lat": 50.08, "lon": 14.42}]
METEO_PAYLOAD = {
    "timezone": "Europe/Prague",
    "daily": {
        "time": ["2026-12-08", "2026-12-09"],
        "weather_code": [71, None],
        "temperature_2m_max": [1.5, 3.0],
        "temperature_2m_min": [-2.0, None],
        "precipitation_probability_max": [93, None],
    },
}


# --- Fakes ---------------------------------------------------------------------------------------------------


class FakeResponse:
    def __init__(self, payload: Any, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")

    def json(self) -> Any:
        return self._payload


class FakeHttp:
    """Records calls and answers by URL, like a tiny stand-in for the two upstream APIs."""

    def __init__(self, responses: dict[str, FakeResponse | Exception]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, url: str, *, params: dict[str, Any], timeout: float) -> FakeResponse:
        self.calls.append((url, params))
        response = self.responses[url]
        if isinstance(response, Exception):
            raise response
        return response


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "openweather_api_key": "secret-key",
        "admin_token": "token",
        "openweather_geocoding_url": GEO_URL,
        "open_meteo_url": METEO_URL,
        "forecast_cache_ttl_seconds": 60,
    }
    return Settings(**(values | overrides))


def make_service(http: FakeHttp, clock: FakeClock | None = None, **overrides: Any) -> ForecastService:
    return ForecastService(make_settings(**overrides), http_get=http, clock=clock or FakeClock())


def happy_http() -> FakeHttp:
    return FakeHttp({GEO_URL: FakeResponse(PRAGUE_GEO), METEO_URL: FakeResponse(METEO_PAYLOAD)})


# --- Parsing -------------------------------------------------------------------------------------------------


def test_parse_daily_builds_one_row_per_day_and_keeps_missing_values():
    days = parse_daily(METEO_PAYLOAD["daily"])

    assert days == [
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


# --- Service -------------------------------------------------------------------------------------------------


def test_service_geocodes_then_fetches_daily_forecast():
    http = happy_http()

    forecast = make_service(http).get_forecast("Prague,CZ", days=10, units="metric")

    assert forecast.city == "Prague"
    assert forecast.country == "CZ"
    assert forecast.timezone == "Europe/Prague"
    assert len(forecast.days) == 2
    (geo_url, geo_params), (meteo_url, meteo_params) = http.calls
    assert geo_url == GEO_URL and geo_params["q"] == "Prague,CZ"
    assert meteo_url == METEO_URL
    assert meteo_params["latitude"] == 50.08 and meteo_params["longitude"] == 14.42
    assert meteo_params["forecast_days"] == 10
    assert meteo_params["timezone"] == "auto"
    assert meteo_params["temperature_unit"] == "celsius"
    assert "appid" not in meteo_params  # the OpenWeather key is never sent to a third party


def test_service_requests_fahrenheit_for_imperial_units():
    http = happy_http()

    forecast = make_service(http).get_forecast("Prague,CZ", days=10, units="imperial")

    assert forecast.units == "imperial"
    assert http.calls[1][1]["temperature_unit"] == "fahrenheit"


def test_service_caches_results_per_city_days_and_units():
    http = happy_http()
    service = make_service(http)

    service.get_forecast("Prague,CZ", days=10, units="metric")
    service.get_forecast("prague,cz", days=10, units="metric")  # same key, case-insensitive
    assert len(http.calls) == 2

    service.get_forecast("Prague,CZ", days=10, units="imperial")  # different units: new upstream calls
    assert len(http.calls) == 4


def test_service_cache_expires_after_ttl():
    http = happy_http()
    clock = FakeClock()
    service = make_service(http, clock)

    service.get_forecast("Prague,CZ", days=10, units="metric")
    clock.now += 61
    service.get_forecast("Prague,CZ", days=10, units="metric")

    assert len(http.calls) == 4


def test_service_cache_is_bounded():
    http = happy_http()
    service = make_service(http, forecast_cache_max_entries=2)

    for city in ["A", "B", "C"]:
        service.get_forecast(city, days=10, units="metric")
    service.get_forecast("A", days=10, units="metric")  # evicted as least recently used

    assert len(http.calls) == 8


def test_service_raises_city_not_found_for_empty_geocoding_result():
    http = FakeHttp({GEO_URL: FakeResponse([])})

    with pytest.raises(CityNotFoundError):
        make_service(http).get_forecast("Atlantis123", days=10, units="metric")


@pytest.mark.parametrize(
    "meteo_response",
    [
        FakeResponse({"error": True, "reason": "bad"}, status_code=400),
        requests.ConnectionError("https://meteo.test/forecast?appid=secret-key"),
        FakeResponse({"unexpected": "shape"}),
    ],
    ids=["http-error", "connection-error", "bad-payload"],
)
def test_service_raises_upstream_error_and_does_not_cache_failures(meteo_response):
    http = FakeHttp({GEO_URL: FakeResponse(PRAGUE_GEO), METEO_URL: meteo_response})
    service = make_service(http)

    with pytest.raises(UpstreamError):
        service.get_forecast("Prague,CZ", days=10, units="metric")

    http.responses[METEO_URL] = FakeResponse(METEO_PAYLOAD)
    assert service.get_forecast("Prague,CZ", days=10, units="metric").city == "Prague"


def test_service_does_not_log_api_key(caplog):
    http = FakeHttp({GEO_URL: requests.ConnectionError("https://geo.test/direct?appid=secret-key")})

    with pytest.raises(UpstreamError):
        make_service(http).get_forecast("Prague,CZ", days=10, units="metric")

    assert "secret-key" not in caplog.text


# --- Endpoint ------------------------------------------------------------------------------------------------


class StubService:
    def __init__(self, result: Forecast | Exception) -> None:
        self.result = result
        self.calls: list[tuple[str, int, str]] = []

    def get_forecast(self, city: str, days: int, units: str) -> Forecast:
        self.calls.append((city, days, units))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


SAMPLE_FORECAST = Forecast(
    city="Prague",
    country="CZ",
    latitude=50.08,
    longitude=14.42,
    timezone="Europe/Prague",
    units="metric",
    days=parse_daily(METEO_PAYLOAD["daily"]),
)


@pytest.fixture
def client_with(request):
    def _make(result: Forecast | Exception) -> tuple[TestClient, StubService]:
        stub = StubService(result)
        app.dependency_overrides[get_forecast_service] = lambda: stub
        return TestClient(app), stub

    yield _make
    app.dependency_overrides.pop(get_forecast_service, None)


def test_forecast_endpoint_defaults_to_ten_metric_days(client_with):
    client, stub = client_with(SAMPLE_FORECAST)

    response = client.get("/forecast", params={"city": "  Prague,CZ "})

    assert response.status_code == 200
    assert stub.calls == [("Prague,CZ", 10, "metric")]
    body = response.json()
    assert body["city"] == "Prague"
    assert body["days"][0] == {
        "date": "2026-12-08",
        "weather_code": 71,
        "description": "Slight snowfall",
        "temp_max": 1.5,
        "temp_min": -2.0,
        "precipitation_probability": 93,
    }


def test_forecast_endpoint_returns_404_for_unknown_city(client_with):
    client, _ = client_with(CityNotFoundError("Atlantis123"))

    response = client.get("/forecast", params={"city": "Atlantis123"})

    assert response.status_code == 404


def test_forecast_endpoint_returns_502_when_provider_fails(client_with):
    client, _ = client_with(UpstreamError("down"))

    response = client.get("/forecast", params={"city": "Prague,CZ"})

    assert response.status_code == 502


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"city": "   "},
        {"city": "x" * 101},
        {"city": "Prague,CZ", "days": 0},
        {"city": "Prague,CZ", "days": 17},
        {"city": "Prague,CZ", "units": "kelvin"},
    ],
    ids=["missing-city", "blank-city", "long-city", "zero-days", "too-many-days", "bad-units"],
)
def test_forecast_endpoint_validates_input(client_with, params):
    client, stub = client_with(SAMPLE_FORECAST)

    response = client.get("/forecast", params=params)

    assert response.status_code == 422
    assert stub.calls == []
