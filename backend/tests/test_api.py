from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_countries_include_jordan():
    response = client.get("/v1/countries")
    assert response.status_code == 200
    codes = [item["code"] for item in response.json()["items"]]
    assert "JO" in codes
