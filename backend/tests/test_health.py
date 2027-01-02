from fastapi.testclient import TestClient

from app.main import allowed_cors_origins, app


def test_health_check_returns_ok() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_cors_wildcard_allows_every_origin() -> None:
    assert allowed_cors_origins("*") == ["*"]
    assert allowed_cors_origins("https://a.example, *") == ["*"]
    assert allowed_cors_origins("http://localhost:3000") == ["http://localhost:3000"]

