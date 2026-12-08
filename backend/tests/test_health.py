from tests.conftest import API_KEY


def test_health_is_ok_and_unversioned(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_does_not_call_upstream_or_leak_the_key(client, upstream):
    response = client.get("/health")

    assert upstream.requests == []
    assert API_KEY not in response.text
