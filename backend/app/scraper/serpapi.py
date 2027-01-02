"""Fetch Google Scholar author profiles through SerpApi's Google Scholar Author API."""

import os
import re
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

from app.core.config import settings
from app.schemas.profile import ProfileData, PublicationData
from app.scraper.profile_parser import BASE_URL, normalize_scholar_photo_url

SERPAPI_BASE_URL = "https://serpapi.com"
PAGE_SIZE = 100


def get_serpapi_api_key() -> str:
    raw = (os.environ.get("SERPAPI_API_KEY") or settings.serpapi_api_key or "").strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        raw = raw[1:-1].strip()
    return raw


def _safe_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    digits = re.sub(r"\D", "", str(value))
    return int(digits) if digits else None


def _web_url(href: Any) -> str | None:
    if not isinstance(href, str) or not href.strip():
        return None
    resolved = urljoin(BASE_URL, href.strip())
    return resolved if urlparse(resolved).scheme in ("http", "https") else None


def _extract_table_metric(table: list[Any], key: str) -> tuple[int | None, int | None]:
    for row in table:
        if not isinstance(row, dict) or key not in row:
            continue
        entry = row.get(key)
        if not isinstance(entry, dict):
            continue
        all_time = _safe_int(entry.get("all"))
        recent = None
        for sub_key, sub_val in entry.items():
            if sub_key.startswith("since_"):
                recent = _safe_int(sub_val)
                break
        return all_time, recent
    return None, None


def _clean_venue(publication: Any) -> str:
    if not isinstance(publication, str):
        return ""
    # SerpApi often appends ", YYYY" to the publication line; drop the trailing year to match HTML parsing.
    cleaned = re.sub(r",?\s*\b(?:19|20)\d{2}\s*$", "", publication.strip())
    return cleaned.strip(" ,")


def _parse_articles(raw_articles: Any) -> list[PublicationData]:
    if not isinstance(raw_articles, list):
        return []
    publications: list[PublicationData] = []
    for item in raw_articles:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        if not title:
            continue
        cited_by = item.get("cited_by")
        cites = _safe_int(cited_by.get("value") if isinstance(cited_by, dict) else cited_by) or 0
        publications.append(
            PublicationData(
                title=title,
                authors=str(item.get("authors") or "").strip(),
                venue=_clean_venue(item.get("publication")),
                year=_safe_int(item.get("year")),
                citations=cites,
                url=_web_url(item.get("link")),
            )
        )
    return publications


def _parse_profile_payload(payload: dict[str, Any], scholar_id: str) -> ProfileData:
    author = payload.get("author")
    if not isinstance(author, dict) or not str(author.get("name") or "").strip():
        raise ValueError("Missing author in SerpApi response.")

    email_raw = str(author.get("email") or "")
    email_match = re.search(r"Verified email at\s+([\w.-]+)", email_raw)
    interests = [
        str(item["title"]).strip()
        for item in (author.get("interests") or [])
        if isinstance(item, dict) and str(item.get("title") or "").strip()
    ]

    cited_by = payload.get("cited_by") if isinstance(payload.get("cited_by"), dict) else {}
    table = cited_by.get("table") if isinstance(cited_by.get("table"), list) else []
    citations, citations_recent = _extract_table_metric(table, "citations")
    h_index, h_index_recent = _extract_table_metric(table, "h_index")
    i10_index, i10_index_recent = _extract_table_metric(table, "i10_index")

    graph = cited_by.get("graph") if isinstance(cited_by.get("graph"), list) else []
    citations_per_year: dict[str, int] = {}
    for point in graph:
        if not isinstance(point, dict):
            continue
        year = _safe_int(point.get("year"))
        count = _safe_int(point.get("citations"))
        if year is not None:
            citations_per_year[str(year)] = count or 0

    return ProfileData(
        name=str(author["name"]).strip(),
        scholar_id=scholar_id,
        affiliation=str(author.get("affiliations") or "").strip() or None,
        email_domain=email_match.group(1) if email_match else None,
        photo_url=normalize_scholar_photo_url(author.get("thumbnail"), scholar_id),
        interests=interests,
        citations=citations,
        citations_recent=citations_recent,
        h_index=h_index,
        h_index_recent=h_index_recent,
        i10_index=i10_index,
        i10_index_recent=i10_index_recent,
        citations_per_year=citations_per_year,
        publications=_parse_articles(payload.get("articles")),
    )


def fetch_profile_via_serpapi(
    scholar_id: str,
    api_key: str,
    transport: httpx.BaseTransport | None = None,
) -> tuple[ProfileData, bool]:
    """Fetch a Google Scholar author profile through SerpApi.

    Never surfaces the request URL or API key in exceptions.
    """
    from app.scraper.fetcher import ScholarBlockedError, ScholarFetchError, ScholarNotFoundError

    profile: ProfileData | None = None
    with httpx.Client(
        base_url=SERPAPI_BASE_URL,
        timeout=20,
        follow_redirects=False,
        transport=transport,
    ) as client:
        for page in range(settings.scholar_max_pages):
            params = {
                "engine": "google_scholar_author",
                "author_id": scholar_id,
                "hl": "en",
                "start": page * PAGE_SIZE,
                "num": PAGE_SIZE,
                "api_key": api_key,
            }
            try:
                response = client.get("/search.json", params=params)
            except httpx.HTTPError:
                raise ScholarFetchError(
                    "Could not reach SerpApi to fetch Google Scholar data. Please try again shortly."
                ) from None

            if response.status_code in (401, 403):
                raise ScholarFetchError(
                    "SerpApi rejected the API key. Check SERPAPI_API_KEY in App Secrets."
                )
            if response.status_code == 429:
                raise ScholarBlockedError(
                    "SerpApi rate limit or monthly search quota reached. You can still import a saved Scholar HTML page below."
                )
            if response.status_code != 200:
                raise ScholarFetchError(f"SerpApi returned HTTP {response.status_code}.")

            try:
                payload = response.json()
            except ValueError:
                raise ScholarFetchError("SerpApi returned an unreadable response.") from None

            if not isinstance(payload, dict):
                raise ScholarFetchError("SerpApi returned an unexpected payload.")

            upstream_error = str(payload.get("error") or "").strip()
            if upstream_error:
                lowered = upstream_error.lower()
                if any(token in lowered for token in ("not found", "doesn't exist", "no results", "invalid author")):
                    raise ScholarNotFoundError("No Scholar profile exists with that id.")
                if any(token in lowered for token in ("quota", "limit", "run out of searches")):
                    raise ScholarBlockedError(
                        "SerpApi monthly search quota reached. You can still import a saved Scholar HTML page below."
                    )
                raise ScholarFetchError("SerpApi could not fetch this Google Scholar profile.")

            if profile is None:
                try:
                    profile = _parse_profile_payload(payload, scholar_id)
                except ValueError:
                    raise ScholarNotFoundError("No Scholar profile exists with that id.") from None
                page_count = len(profile.publications)
            else:
                page_pubs = _parse_articles(payload.get("articles"))
                profile.publications.extend(page_pubs)
                page_count = len(page_pubs)

            pagination = payload.get("serpapi_pagination")
            has_next = isinstance(pagination, dict) and bool(pagination.get("next"))
            if not has_next or page_count < PAGE_SIZE:
                return profile, False

    assert profile is not None, "scholar_max_pages must be at least 1"
    return profile, True
