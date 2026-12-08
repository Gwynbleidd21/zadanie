import pytest

from tests.conftest import ADMIN_HEADERS


def test_lists_seeded_cities_with_weather(client):
    response = client.get("/api/v1/cities")

    assert response.status_code == 200
    cities = response.json()
    assert [c["name"] for c in cities] == ["Prague,CZ", "Barcelona,ES", "Banff,CA", "Dubai,AE"]
    assert all(c["searches"] == 0 for c in cities)
    assert cities[0]["weather"]["name"] == "Prague"


def test_a_failing_city_does_not_fail_the_whole_list(client, upstream):
    del upstream.weather["banff,ca"]

    cities = {c["name"]: c for c in client.get("/api/v1/cities").json()}

    assert cities["Banff,CA"]["weather"] is None
    assert cities["Prague,CZ"]["weather"] is not None


@pytest.mark.parametrize(
    ("search", "expected"),
    [
        ("pra", ["Prague,CZ"]),
        (",ES", ["Barcelona,ES"]),
        ("%", []),  # LIKE wildcards are matched literally
        ("_", []),
        ("' OR 1=1 --", []),  # and SQL is never built from input
    ],
)
def test_search_filters_by_name(client, search, expected):
    response = client.get("/api/v1/cities", params={"search": search})

    assert [c["name"] for c in response.json()] == expected


def test_add_city(client):
    response = client.post("/api/v1/cities", json={"name": "  Brno,CZ "})

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Brno,CZ"
    listed = next(c for c in client.get("/api/v1/cities").json() if c["name"] == "Brno,CZ")
    # Timestamps are UTC both when created and when read back (SQLite itself drops the time zone).
    assert body["created_at"].endswith("Z")
    assert listed["created_at"].endswith("Z")


@pytest.mark.parametrize("name", ["Prague,CZ", "prague,cz"])
def test_add_duplicate_city_returns_409(client, name):
    response = client.post("/api/v1/cities", json={"name": name})

    assert response.status_code == 409
    assert response.json() == {"detail": "City already exists"}


@pytest.mark.parametrize("body", [{}, {"name": ""}, {"name": "   "}, {"name": "x" * 101}, {"name": 42}])
def test_add_city_validates_body(client, body):
    assert client.post("/api/v1/cities", json=body).status_code == 422


def test_delete_city(client):
    city_id = client.get("/api/v1/cities").json()[0]["id"]

    response = client.delete(f"/api/v1/cities/{city_id}", headers=ADMIN_HEADERS)

    assert response.status_code == 204
    assert city_id not in [c["id"] for c in client.get("/api/v1/cities").json()]
    assert client.delete(f"/api/v1/cities/{city_id}", headers=ADMIN_HEADERS).status_code == 404


@pytest.mark.parametrize(
    ("path", "headers"),
    [
        ("/api/v1/cities/1", {}),
        ("/api/v1/cities/1", {"Authorization": "Bearer wrong"}),
        ("/api/v1/cities/1?token=test-admin-token", {}),  # the old query-string token is not accepted
    ],
    ids=["no-token", "wrong-token", "token-in-query"],
)
def test_delete_requires_admin_token(client, path, headers):
    response = client.delete(path, headers=headers)

    assert response.status_code == 401
    assert len(client.get("/api/v1/cities").json()) == 4


@pytest.mark.parametrize("city_id", ["abc", "0", "1%20OR%201=1"])
def test_delete_validates_id(client, city_id):
    assert client.delete(f"/api/v1/cities/{city_id}", headers=ADMIN_HEADERS).status_code == 422
