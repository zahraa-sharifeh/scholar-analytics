import pytest

from app.scraper.profile_id import extract_scholar_id
from app.scraper.profile_parser import ProfileParseError, normalize_scholar_photo_url, parse_profile_html


def test_parses_profile_fields(sample_html: str) -> None:
    profile = parse_profile_html(sample_html)

    assert profile.name == "Alex Example (fictional)"
    assert profile.email_domain == "example.edu"
    assert profile.interests[0] == "Internet of Things"
    assert (profile.citations, profile.h_index, profile.i10_index_recent) == (341, 7, 6)
    # 2021 has no bar in the chart and must not shift the later years.
    assert profile.citations_per_year["2021"] == 0
    assert profile.citations_per_year["2026"] == 64


def test_parses_publications(sample_html: str) -> None:
    publications = parse_profile_html(sample_html).publications

    assert len(publications) == 9
    assert publications[0].venue == "Sample Journal of Sensing 12 (3), 101-118"
    assert (publications[0].year, publications[0].citations) == (2020, 96)
    assert publications[0].url.startswith("https://scholar.google.com/citations?")
    assert publications[-1].citations == 0


def test_rejects_pages_that_are_not_profiles() -> None:
    with pytest.raises(ProfileParseError):
        parse_profile_html("<html><body>Please show you're not a robot</body></html>")


@pytest.mark.parametrize(
    "value",
    ["AbCd_123-xYz", "https://scholar.google.com/citations?user=AbCd_123-xYz&hl=en",
     "scholar.google.co.uk/citations?user=AbCd_123-xYz"],
)
def test_accepts_ids_and_urls(value: str) -> None:
    assert extract_scholar_id(value) == "AbCd_123-xYz"


@pytest.mark.parametrize("value", ["", "short", "https://evil.test/citations?user=AbCd_123-xYz"])
def test_rejects_other_input(value: str) -> None:
    with pytest.raises(ValueError):
        extract_scholar_id(value)


def test_normalizes_google_scholar_photo_urls() -> None:
    assert (
        normalize_scholar_photo_url(
            "https://scholar.google.com/citations?view_op=view_photo&user=JicYPdAAAAAJ&citpid=2",
            "JicYPdAAAAAJ",
        )
        == "https://scholar.googleusercontent.com/citations?view_op=medium_photo&user=JicYPdAAAAAJ&citpid=2"
    )
    assert (
        normalize_scholar_photo_url("./Hinton_files/citations.jpg", "JicYPdAAAAAJ")
        == "https://scholar.googleusercontent.com/citations?view_op=medium_photo&user=JicYPdAAAAAJ"
    )
    assert (
        normalize_scholar_photo_url(
            "https://scholar.google.com/citations/images/avatar_scholar_128.png",
            "JicYPdAAAAAJ",
        )
        is None
    )
    assert (
        normalize_scholar_photo_url(None, "JicYPdAAAAAJ")
        == "https://scholar.googleusercontent.com/citations?view_op=medium_photo&user=JicYPdAAAAAJ"
    )
    assert normalize_scholar_photo_url(None, "local-1234567890ab") is None
    already = "https://scholar.googleusercontent.com/citations?view_op=medium_photo&user=JicYPdAAAAAJ&citpid=2"
    assert normalize_scholar_photo_url(already, "JicYPdAAAAAJ") == already
