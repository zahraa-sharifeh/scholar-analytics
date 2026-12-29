"""Polite, user-initiated retrieval of one Scholar profile.

Requests are sequential and delayed. A block or CAPTCHA stops the import: this
module deliberately does not try to evade it.
"""

import time

import httpx

from app.core.config import settings
from app.scraper.profile_parser import BASE_URL, parse_profile_html
from app.scraper.serpapi import fetch_profile_via_serpapi, get_serpapi_api_key
from app.schemas.profile import ProfileData

PAGE_SIZE = 100
USER_AGENT = "Mozilla/5.0 (compatible; ScholarAnalytics/0.1; academic project)"
_RETRY = "Please wait a while and try again."


class ScholarFetchError(RuntimeError):
    """Scholar could not be reached or returned an unexpected response."""


class ScholarNotFoundError(ScholarFetchError):
    pass


class ScholarBlockedError(ScholarFetchError):
    pass


def _get(client: httpx.Client, params: dict[str, str | int]) -> str:
    try:
        response = client.get("/citations", params=params)
    except httpx.HTTPError as error:
        raise ScholarFetchError(f"Could not reach Google Scholar. {_RETRY}") from error
    if response.status_code == 404:
        raise ScholarNotFoundError("No Scholar profile exists with that id.")
    blocked = response.status_code in (403, 429) or response.is_redirect
    if blocked or "gs_captcha" in response.text or "recaptcha" in response.text:
        raise ScholarBlockedError(f"Google Scholar blocked the automated request. {_RETRY}")
    if response.status_code != 200:
        raise ScholarFetchError(f"Google Scholar returned HTTP {response.status_code}.")
    return response.text


def fetch_profile(scholar_id: str, transport: httpx.BaseTransport | None = None) -> tuple[ProfileData, bool]:
    """Return the profile and whether the publication list was cut off at the page limit."""
    if transport is None:
        serpapi_key = get_serpapi_api_key()
        if serpapi_key:
            return fetch_profile_via_serpapi(scholar_id, serpapi_key)

    profile: ProfileData | None = None
    with httpx.Client(
        base_url=BASE_URL,
        headers={"User-Agent": USER_AGENT},
        timeout=20,
        follow_redirects=False,
        transport=transport,
    ) as client:
        for page in range(settings.scholar_max_pages):
            if page:
                time.sleep(settings.scholar_request_delay)
            params = {"user": scholar_id, "hl": "en", "cstart": page * PAGE_SIZE, "pagesize": PAGE_SIZE}
            current = parse_profile_html(_get(client, params))
            if profile is None:
                profile = current
            else:
                profile.publications.extend(current.publications)
            if len(current.publications) < PAGE_SIZE:
                return profile, False
    assert profile is not None, "scholar_max_pages must be at least 1"
    return profile, True
