"""An in-memory stand-in for OpenWeather and Open-Meteo, plugged in through `httpx.MockTransport`."""

from typing import Any

import httpx2 as httpx

WEATHER_URL = "https://openweather.test/data/2.5/weather"
GEOCODING_URL = "https://openweather.test/geo/1.0/direct"
OPEN_METEO_URL = "https://meteo.test/v1/forecast"


def weather_payload(name: str, country: str, *, city_id: int = 1, tz_offset: int = 3600, **overrides: Any) -> dict:
    payload = {
        "id": city_id,
        "name": name,
        "timezone": tz_offset,
        "weather": [{"description": "light snow", "icon": "13d"}],
        "main": {"temp": 1.5, "feels_like": -2.5, "temp_min": 0.2, "temp_max": 2.8, "pressure": 1027, "humidity": 86},
        "wind": {"speed": 3.6, "deg": 240},
        "visibility": 10000,
        "sys": {"country": country, "sunrise": 1796713260, "sunset": 1796742300},
    }
    return payload | overrides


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


class FakeUpstream:
    def __init__(self) -> None:
        self.weather: dict[str, dict] = {
            "prague,cz": weather_payload("Prague", "CZ", city_id=3067696),
            "barcelona,es": weather_payload("Barcelona", "ES", city_id=3128760),
            "banff,ca": weather_payload("Banff", "CA", city_id=5892532, tz_offset=-7 * 3600),
            "dubai,ae": weather_payload("Dubai", "AE", city_id=292223, tz_offset=4 * 3600),
            "brno,cz": weather_payload("Brno", "CZ", city_id=3078610),
        }
        self.geocoding: dict[str, list[dict]] = {
            "prague,cz": [{"name": "Prague", "country": "CZ", "lat": 50.08, "lon": 14.42}],
        }
        self.forecast: dict = METEO_PAYLOAD
        # Per-host failure injection: an HTTP status code, or an exception to raise.
        self.failures: dict[str, int | Exception] = {}
        self.requests: list[httpx.Request] = []

    def requests_to(self, url: str) -> list[httpx.Request]:
        return [r for r in self.requests if str(r.url.copy_with(query=None)) == url]

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        failure = self.failures.get(request.url.host)
        if isinstance(failure, Exception):
            raise failure
        if isinstance(failure, int):
            return httpx.Response(failure, json={"message": "injected failure"})

        url = str(request.url.copy_with(query=None))
        query = request.url.params.get("q", "").lower()
        if url == WEATHER_URL:
            payload = self.weather.get(query)
            if payload is None:
                return httpx.Response(404, json={"cod": "404", "message": "city not found"})
            return httpx.Response(200, json=payload)
        if url == GEOCODING_URL:
            return httpx.Response(200, json=self.geocoding.get(query, []))
        if url == OPEN_METEO_URL:
            return httpx.Response(200, json=self.forecast)
        return httpx.Response(500, json={"message": f"unexpected request to {url}"})
