import httpx
import pytest

from app.scraper.fetcher import ScholarBlockedError, ScholarFetchError, ScholarNotFoundError
from app.scraper.serpapi import fetch_profile_via_serpapi, get_serpapi_api_key

_SAMPLE_PAYLOAD = {
    "author": {
        "name": "Ada Lovelace",
        "affiliations": "Analytical Engine Lab",
        "email": "Verified email at engine.example",
        "thumbnail": "https://scholar.googleusercontent.com/citations?view_op=view_photo&user=AbCd_123-xYz",
        "interests": [{"title": "Algorithms"}, {"title": "Computing"}],
    },
    "cited_by": {
        "table": [
            {"citations": {"all": 1200, "since_2021": 450}},
            {"h_index": {"all": 18, "since_2021": 11}},
            {"i10_index": {"all": 24, "since_2021": 14}},
        ],
        "graph": [{"year": 2024, "citations": 90}, {"year": 2025, "citations": 140}],
    },
    "articles": [
        {
            "title": "Notes on the Analytical Engine",
            "link": "https://scholar.google.com/citations?view_op=view_citation&citation_for_view=AbCd_123-xYz:1",
            "authors": "A Lovelace, C Babbage",
            "publication": "Scientific Memoirs 3, 666-731, 1843",
            "cited_by": {"value": 900},
            "year": "1843",
        },
        {
            "title": "Unsafe link article",
            "link": "javascript:alert(1)",
            "authors": "A Lovelace",
            "publication": "Archive, 1844",
            "cited_by": {"value": None},
            "year": "1844",
        },
    ],
}


def test_fetches_and_maps_serpapi_author_profile() -> None:
    seen_params: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_params.append(dict(request.url.params))
        return httpx.Response(200, json=_SAMPLE_PAYLOAD)

    profile, truncated = fetch_profile_via_serpapi(
        "AbCd_123-xYz", "secret-key-value", transport=httpx.MockTransport(handler)
    )

    assert truncated is False
    assert seen_params[0]["engine"] == "google_scholar_author"
    assert seen_params[0]["author_id"] == "AbCd_123-xYz"
    assert profile.name == "Ada Lovelace"
    assert profile.email_domain == "engine.example"
    assert (
        profile.photo_url
        == "https://scholar.googleusercontent.com/citations?view_op=medium_photo&user=AbCd_123-xYz"
    )
    assert profile.interests == ["Algorithms", "Computing"]
    assert (profile.citations, profile.citations_recent) == (1200, 450)
    assert (profile.h_index, profile.h_index_recent) == (18, 11)
    assert (profile.i10_index, profile.i10_index_recent) == (24, 14)
    assert profile.citations_per_year == {"2024": 90, "2025": 140}
    assert len(profile.publications) == 2
    assert profile.publications[0].venue == "Scientific Memoirs 3, 666-731, 1843"
    assert profile.publications[1].url is None
    assert profile.publications[1].citations == 0


def test_serpapi_fetches_every_results_page() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        start = int(request.url.params.get("start", "0"))
        remaining = max(0, 620 - start)
        count = min(100, remaining)
        payload = {
            **_SAMPLE_PAYLOAD,
            "articles": [
                {
                    "title": f"Paper {start + index}",
                    "authors": "A Lovelace",
                    "publication": "Journal, 2020",
                    "cited_by": {"value": 1},
                    "year": "2020",
                }
                for index in range(count)
            ],
        }
        if start + count < 620:
            payload["serpapi_pagination"] = {"next": "https://serpapi.com/search.json?start=next"}
        return httpx.Response(200, json=payload)

    profile, truncated = fetch_profile_via_serpapi(
        "AbCd_123-xYz", "secret-key-value", transport=httpx.MockTransport(handler)
    )

    assert truncated is False
    assert len(profile.publications) == 620
    assert profile.publications[0].title == "Paper 0"
    assert profile.publications[-1].title == "Paper 619"


def test_serpapi_key_strips_wrapping_quotes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SERPAPI_API_KEY", '"quoted-key-value"')
    assert get_serpapi_api_key() == "quoted-key-value"


def test_serpapi_errors_never_leak_api_key() -> None:
    secret = "super-secret-serpapi-key-999"

    def network_fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"failed connecting to {request.url}")

    with pytest.raises(ScholarFetchError) as exc_info:
        fetch_profile_via_serpapi("AbCd_123-xYz", secret, transport=httpx.MockTransport(network_fail))
    assert secret not in str(exc_info.value)

    with pytest.raises(ScholarFetchError) as auth_exc:
        fetch_profile_via_serpapi(
            "AbCd_123-xYz", secret, transport=httpx.MockTransport(lambda _: httpx.Response(401))
        )
    assert secret not in str(auth_exc.value)

    with pytest.raises(ScholarBlockedError):
        fetch_profile_via_serpapi(
            "AbCd_123-xYz", secret, transport=httpx.MockTransport(lambda _: httpx.Response(429))
        )

    with pytest.raises(ScholarNotFoundError):
        fetch_profile_via_serpapi(
            "AbCd_123-xYz",
            secret,
            transport=httpx.MockTransport(
                lambda _: httpx.Response(200, json={"error": "Google Scholar author not found"})
            ),
        )
