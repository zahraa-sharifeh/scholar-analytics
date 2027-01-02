import httpx
import pytest

from app.core.config import settings
from app.scraper.fetcher import ScholarBlockedError, fetch_profile


def test_fetches_from_a_mocked_scholar(sample_html: str) -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=sample_html))

    profile, truncated = fetch_profile("AbCd_123-xYz", transport=transport)

    assert len(profile.publications) == 9
    assert truncated is False


def _profile_html(publication_count: int, start: int = 0) -> str:
    rows = []
    for index in range(start, start + publication_count):
        rows.append(
            "<tr class='gsc_a_tr'><td class='gsc_a_t'>"
            f"<a class='gsc_a_at' href='/citations?view_op=view_citation&citation_for_view=demo{index}'>"
            f"Paper {index}</a>"
            "<div class='gs_gray'>A Example</div>"
            "<div class='gs_gray'>Sample Journal, 2020</div></td>"
            "<td class='gsc_a_c'><a class='gsc_a_ac'>1</a></td>"
            "<td class='gsc_a_y'><span>2020</span></td></tr>"
        )
    return (
        "<html><body><div id='gsc_prf_in'>Alex Example</div>"
        f"<table><tbody>{''.join(rows)}</tbody></table></body></html>"
    )


def test_fetches_every_scholar_results_page(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "scholar_request_delay", 0)
    def handler(request: httpx.Request) -> httpx.Response:
        start = int(request.url.params.get("cstart", "0"))
        remaining = max(0, 620 - start)
        return httpx.Response(200, text=_profile_html(min(100, remaining), start))

    profile, truncated = fetch_profile("AbCd_123-xYz", transport=httpx.MockTransport(handler))

    assert len(profile.publications) == 620
    assert truncated is False
    assert profile.publications[0].title == "Paper 0"
    assert profile.publications[-1].title == "Paper 619"


@pytest.mark.parametrize(
    "response",
    [httpx.Response(429), httpx.Response(302, headers={"Location": "https://www.google.com/sorry"}),
     httpx.Response(200, text='<div id="gs_captcha_ccl"></div>')],
)
def test_reports_blocks(response: httpx.Response) -> None:
    with pytest.raises(ScholarBlockedError):
        fetch_profile("AbCd_123-xYz", transport=httpx.MockTransport(lambda request: response))
