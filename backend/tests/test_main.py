from fastapi.testclient import TestClient

from weather_api.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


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
    response = client.delete("/cities/1?token=admin123")
    assert response.json() == {"status": "ok"}


def test_cities():
    response = client.get("/cities")
    assert response.status_code == 200
    assert len(response.json()) == 4
