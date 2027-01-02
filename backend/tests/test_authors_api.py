import pytest
from fastapi.testclient import TestClient

from app.api.routes import authors
from app.scraper.fetcher import ScholarBlockedError
from app.scraper.profile_parser import parse_profile_html


def test_import_read_export_delete(client: TestClient, sample_html: str) -> None:
    created = client.post("/api/authors/import-html", json={"html": sample_html})
    assert created.status_code == 200
    body = created.json()
    assert body["analytics"]["publication_count"] == 9
    assert body["analytics"]["computed_h_index"] == 7
    assert body["analytics"]["top_venues"][0]["count"] == 3
    assert body["analytics"]["top_coauthors"][0] == {"label": "B Sample", "count": 4}

    # Importing again updates the record instead of duplicating it.
    client.post("/api/authors/import-html", json={"html": sample_html})
    assert len(client.get("/api/authors").json()) == 1

    path = f"/api/authors/{body['id']}"
    assert "Edge scheduling" in client.get(f"{path}/export.csv").text
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404


def test_invalid_input_is_rejected(client: TestClient) -> None:
    assert client.post("/api/authors/import", json={"profile": "nope"}).status_code == 422
    assert client.post("/api/authors/import-html", json={"html": "<p>x</p>"}).status_code == 422


def test_refresh(client: TestClient, sample_html: str, monkeypatch: pytest.MonkeyPatch) -> None:
    saved = client.post("/api/authors/import-html", json={"html": sample_html, "profile": "AbCd_123-xYz"}).json()
    fresh = parse_profile_html(sample_html)
    fresh.citations = 500
    monkeypatch.setattr(authors, "fetch_profile", lambda scholar_id: (fresh, False))

    refreshed = client.post(f"/api/authors/{saved['id']}/refresh").json()

    assert (refreshed["id"], refreshed["citations"], refreshed["source"]) == (saved["id"], 500, "live")
    assert len(refreshed["publications"]) == 9


def test_failed_or_impossible_refresh_keeps_data(
    client: TestClient, sample_html: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    local = client.post("/api/authors/import-html", json={"html": sample_html}).json()
    assert client.post(f"/api/authors/{local['id']}/refresh").status_code == 422

    def blocked(scholar_id: str) -> None:
        raise ScholarBlockedError("blocked")

    monkeypatch.setattr(authors, "fetch_profile", blocked)
    saved = client.post("/api/authors/import-html", json={"html": sample_html, "profile": "AbCd_123-xYz"}).json()
    assert client.post(f"/api/authors/{saved['id']}/refresh").status_code == 503
    assert client.get(f"/api/authors/{saved['id']}").json()["citations"] == 341


def test_html_import_cannot_overwrite_live_author(
    client: TestClient, sample_html: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    fresh = parse_profile_html(sample_html)
    monkeypatch.setattr(authors, "fetch_profile", lambda scholar_id: (fresh, False))
    created = client.post("/api/authors/import", json={"profile": "AbCd_123-xYz"})
    assert created.status_code == 200
    overwrite = client.post("/api/authors/import-html", json={"html": sample_html, "profile": "AbCd_123-xYz"})
    assert overwrite.status_code == 409


def test_html_import_keeps_default_silhouette_photos(client: TestClient, sample_html: str) -> None:
    html = sample_html.replace(
        "</head>",
        '<link rel="canonical" href="https://scholar.google.com/citations?user=AbCd_123-xYz" /></head>',
    ).replace(
        '<div id="gsc_prf_i">',
        '<div id="gsc_prf_i"><img id="gsc_prf_pup-img" src="https://scholar.google.com/citations/images/avatar_scholar_128.png" />',
    )
    created = client.post("/api/authors/import-html", json={"html": html})
    assert created.status_code == 200
    assert created.json()["photo_url"] is None


def test_html_import_retargets_photo_when_scholar_id_changes(client: TestClient, sample_html: str) -> None:
    html = sample_html.replace(
        "</head>",
        '<link rel="canonical" href="https://scholar.google.com/citations?user=AbCd_123-xYz" /></head>',
    ).replace(
        '<div id="gsc_prf_i">',
        '<div id="gsc_prf_i"><img id="gsc_prf_pup-img" src="https://scholar.google.com/citations?view_op=view_photo&amp;user=AbCd_123-xYz&amp;citpid=2" />',
    )
    created = client.post("/api/authors/import-html", json={"html": html, "profile": "ZyXw_987-aBc"})
    assert created.status_code == 200
    assert created.json()["scholar_id"] == "ZyXw_987-aBc"
    assert (
        created.json()["photo_url"]
        == "https://scholar.googleusercontent.com/citations?view_op=medium_photo&user=ZyXw_987-aBc"
    )


def test_html_import_fills_photo_when_page_has_no_scholar_id(client: TestClient, sample_html: str) -> None:
    created = client.post("/api/authors/import-html", json={"html": sample_html, "profile": "AbCd_123-xYz"})
    assert created.status_code == 200
    assert (
        created.json()["photo_url"]
        == "https://scholar.googleusercontent.com/citations?view_op=medium_photo&user=AbCd_123-xYz"
    )


def test_html_import_rejects_payloads_over_two_megabytes(client: TestClient) -> None:
    html = "é" * 1_100_000
    assert len(html) < 2_000_000
    assert len(html.encode("utf-8")) > 2_000_000
    response = client.post("/api/authors/import-html", json={"html": html})
    assert response.status_code == 422
    assert "2 MB" in response.text
