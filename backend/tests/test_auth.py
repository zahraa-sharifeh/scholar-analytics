import os

from fastapi.testclient import TestClient

from app.db.session import engine
from app.main import app
from app.models import Base


def test_public_reads_allowed_and_writes_require_owner_session(
    anon_client: TestClient, sample_html: str
) -> None:
    assert anon_client.get("/api/auth/status").json() == {"configured": True, "unlocked": False}
    assert anon_client.get("/api/authors").status_code == 200
    assert anon_client.get("/api/authors/stats").status_code == 200

    assert anon_client.post("/api/authors/import", json={"profile": "AbCd_123-xYz"}).status_code == 401
    assert anon_client.post("/api/authors/import-html", json={"html": sample_html}).status_code == 401
    assert anon_client.post("/api/authors/1/refresh").status_code == 401
    assert anon_client.delete("/api/authors/1").status_code == 401


def test_unlock_lock_and_csrf_protection(sample_html: str) -> None:
    Base.metadata.drop_all(engine)
    with TestClient(app) as owner, TestClient(app) as visitor:
        assert owner.post("/api/auth/unlock", json={"password": "wrong"}).status_code == 401

        cross_site = owner.post(
            "/api/auth/unlock",
            json={"password": os.environ["ADMIN_PASSWORD"]},
            headers={"Sec-Fetch-Site": "cross-site"},
        )
        assert cross_site.status_code == 403

        ok = owner.post(
            "/api/auth/unlock",
            json={"password": os.environ["ADMIN_PASSWORD"]},
            headers={"Sec-Fetch-Site": "same-origin"},
        )
        assert ok.status_code == 200
        assert ok.json() == {"configured": True, "unlocked": True}

        created = owner.post(
            "/api/authors/import-html",
            json={"html": sample_html},
            headers={"Sec-Fetch-Site": "same-origin"},
        )
        assert created.status_code == 200
        author_id = created.json()["id"]

        # Public visitors can still read dashboards and export CSV.
        assert visitor.get(f"/api/authors/{author_id}").status_code == 200
        assert visitor.get(f"/api/authors/{author_id}/export.csv").status_code == 200
        assert visitor.delete(f"/api/authors/{author_id}").status_code == 401

        # Cross-site state changes are refused even with a valid session cookie.
        assert (
            owner.delete(
                f"/api/authors/{author_id}",
                headers={"Sec-Fetch-Site": "cross-site"},
            ).status_code
            == 403
        )

        # Locking revokes the server-side session immediately.
        assert owner.post("/api/auth/lock", headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200
        assert owner.delete(f"/api/authors/{author_id}").status_code == 401
