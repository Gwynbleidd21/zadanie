from fastapi.testclient import TestClient

from weather_api.config import get_settings
from weather_api.main import app

client = TestClient(app)
ADMIN_HEADERS = {"Authorization": f"Bearer {get_settings().admin_token.get_secret_value()}"}


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_health_does_not_leak_api_key():
    response = client.get("/health")
    assert get_settings().openweather_api_key.get_secret_value() not in response.text


def test_weather():
    response = client.get("/weather?city=Prague,CZ")
    assert response.status_code == 200
    assert response.json()["name"] == "Prague"


def test_weather_imperial():
    response = client.get("/weather?city=Prague,CZ&units=imperial")
    assert response.status_code == 200
    assert response.json()["temp"] is not None


def test_weather_unknown_city():
    response = client.get("/weather?city=Atlantis123")
    assert response.status_code == 200
    assert "error" in response.json()


def test_add_city():
    response = client.post("/cities", json={"name": "Brno,CZ"})
    assert response.status_code == 200


def test_delete_city():
    response = client.delete("/cities/1", headers=ADMIN_HEADERS)
    assert response.json() == {"status": "ok"}


def test_delete_city_without_token_is_unauthorized():
    response = client.delete("/cities/2")
    assert response.status_code == 401


def test_delete_city_with_wrong_token_is_unauthorized():
    response = client.delete("/cities/2", headers={"Authorization": "Bearer wrong"})
    assert response.status_code == 401


def test_delete_city_token_in_query_is_ignored():
    response = client.delete("/cities/2?token=admin123")
    assert response.status_code == 401


def test_delete_city_rejects_non_integer_id():
    response = client.delete("/cities/1%20OR%201=1", headers=ADMIN_HEADERS)
    assert response.status_code == 422


def test_delete_missing_city_returns_404():
    response = client.delete("/cities/999999", headers=ADMIN_HEADERS)
    assert response.status_code == 404


def test_cities():
    response = client.get("/cities")
    assert response.status_code == 200
    assert len(response.json()) == 4


def test_cities_search_is_not_injectable():
    response = client.get("/cities", params={"search": "' OR 1=1 --"})
    assert response.status_code == 200
    assert response.json() == []
