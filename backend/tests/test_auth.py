from fastapi.testclient import TestClient

from app.db.session import engine
from app.main import app
from app.models import Base


def test_writes_are_public_and_reads_stay_available(client: TestClient, sample_html: str) -> None:
    created = client.post("/api/authors/import-html", json={"html": sample_html})
    assert created.status_code == 200
    author_id = created.json()["id"]

    assert client.get("/api/authors").status_code == 200
    assert client.get("/api/authors/stats").status_code == 200
    assert client.get(f"/api/authors/{author_id}").status_code == 200
    assert client.get(f"/api/authors/{author_id}/export.csv").status_code == 200
    assert client.delete(f"/api/authors/{author_id}").status_code == 204


def test_cross_site_writes_are_rejected(sample_html: str) -> None:
    Base.metadata.drop_all(engine)
    with TestClient(app) as client:
        created = client.post(
            "/api/authors/import-html",
            json={"html": sample_html},
            headers={"Sec-Fetch-Site": "same-origin"},
        )
        assert created.status_code == 200
        author_id = created.json()["id"]

        assert (
            client.delete(
                f"/api/authors/{author_id}",
                headers={"Sec-Fetch-Site": "cross-site"},
            ).status_code
            == 403
        )
        assert client.get(f"/api/authors/{author_id}").status_code == 200


def test_writes_without_origin_are_rejected(sample_html: str) -> None:
    Base.metadata.drop_all(engine)
    with TestClient(app) as client:
        response = client.post("/api/authors/import-html", json={"html": sample_html})
        assert response.status_code == 403


def test_write_rate_limit_rejects_excess_requests(client: TestClient, sample_html: str) -> None:
    for _ in range(20):
        assert client.post("/api/authors/import-html", json={"html": sample_html}).status_code == 200
    blocked = client.post("/api/authors/import-html", json={"html": sample_html})
    assert blocked.status_code == 429
