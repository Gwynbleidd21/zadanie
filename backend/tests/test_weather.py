import httpx2 as httpx
import pytest

from tests.conftest import API_KEY
from tests.fakes import WEATHER_URL, weather_payload


def test_returns_current_weather(client, upstream):
    response = client.get("/api/v1/weather", params={"city": "Prague,CZ"})

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Prague"
    assert body["country"] == "CZ"
    assert body["temp"] == 1.5
    assert body["feels_like"] == -2.5
    assert body["wind_speed"] == 3.6
    assert body["units"] == "metric"
    # Sunrise and sunset carry the city's own UTC offset, not the server's.
    assert body["sunrise"].endswith("+01:00")
    (request,) = upstream.requests_to(WEATHER_URL)
    assert request.url.params["units"] == "metric"  # the provider converts; we never do Kelvin math
    assert request.url.params["appid"] == API_KEY


def test_passes_imperial_units_to_provider(client, upstream):
    response = client.get("/api/v1/weather", params={"city": "Prague,CZ", "units": "imperial"})

    assert response.json()["units"] == "imperial"
    assert upstream.requests_to(WEATHER_URL)[0].url.params["units"] == "imperial"


def test_caches_per_city_and_units(client, upstream):
    client.get("/api/v1/weather", params={"city": "Prague,CZ"})
    client.get("/api/v1/weather", params={"city": "prague,cz"})
    assert len(upstream.requests_to(WEATHER_URL)) == 1

    client.get("/api/v1/weather", params={"city": "Prague,CZ", "units": "imperial"})
    assert len(upstream.requests_to(WEATHER_URL)) == 2


def test_optional_provider_fields_may_be_missing(client, upstream):
    payload = weather_payload("Brno", "CZ", wind={"speed": 1.0})
    del payload["visibility"]
    upstream.weather["brno,cz"] = payload

    body = client.get("/api/v1/weather", params={"city": "Brno,CZ"}).json()

    assert body["wind_deg"] is None
    assert body["visibility"] is None


def test_unknown_city_returns_404(client):
    response = client.get("/api/v1/weather", params={"city": "Atlantis123"})

    assert response.status_code == 404
    assert response.json() == {"detail": "City not found"}


@pytest.mark.parametrize(
    "failure",
    [500, 401, httpx.ConnectError(f"connection failed for ?appid={API_KEY}"), httpx.ReadTimeout("timed out")],
    ids=["server-error", "bad-key", "connect-error", "timeout"],
)
def test_provider_failure_returns_502_and_is_not_cached(client, upstream, failure):
    upstream.failures["openweather.test"] = failure

    response = client.get("/api/v1/weather", params={"city": "Prague,CZ"})
    assert response.status_code == 502
    assert response.json() == {"detail": "Weather provider unavailable"}

    del upstream.failures["openweather.test"]
    assert client.get("/api/v1/weather", params={"city": "Prague,CZ"}).status_code == 200


def test_malformed_provider_payload_returns_502(client, upstream):
    upstream.weather["prague,cz"] = {"unexpected": "shape"}

    assert client.get("/api/v1/weather", params={"city": "Prague,CZ"}).status_code == 502


def test_provider_errors_do_not_log_the_api_key(client, upstream, caplog):
    upstream.failures["openweather.test"] = httpx.ConnectError(f"connection failed for ?appid={API_KEY}")

    client.get("/api/v1/weather", params={"city": "Prague,CZ"})

    assert API_KEY not in caplog.text


def test_records_each_search(client):
    client.get("/api/v1/weather", params={"city": "Prague,CZ"})
    client.get("/api/v1/weather", params={"city": "Prague,CZ"})

    prague = next(c for c in client.get("/api/v1/cities").json() if c["name"] == "Prague,CZ")
    assert prague["searches"] == 2


@pytest.mark.parametrize(
    "params",
    [{}, {"city": "   "}, {"city": "x" * 101}, {"city": "Prague,CZ", "units": "kelvin"}],
    ids=["missing-city", "blank-city", "long-city", "bad-units"],
)
def test_validates_input(client, upstream, params):
    response = client.get("/api/v1/weather", params=params)

    assert response.status_code == 422
    assert upstream.requests == []


def test_api_is_versioned(client):
    assert client.get("/weather", params={"city": "Prague,CZ"}).status_code == 404
