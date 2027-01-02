from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PublicationData(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    authors: str = ""
    venue: str = ""
    year: int | None = None
    citations: int = 0
    url: str | None = None


class ProfileData(BaseModel):
    """What the parser extracts from a profile page."""

    name: str
    scholar_id: str | None = None
    affiliation: str | None = None
    email_domain: str | None = None
    photo_url: str | None = None
    interests: list[str] = Field(default_factory=list)
    citations: int | None = None
    citations_recent: int | None = None
    h_index: int | None = None
    h_index_recent: int | None = None
    i10_index: int | None = None
    i10_index_recent: int | None = None
    citations_per_year: dict[str, int] = Field(default_factory=dict)
    publications: list[PublicationData] = Field(default_factory=list)


class ImportRequest(BaseModel):
    profile: str = Field(min_length=1, max_length=500, description="Scholar profile URL or user id")


MAX_HTML_BYTES = 2_000_000


class HtmlImportRequest(BaseModel):
    html: str = Field(min_length=1, max_length=MAX_HTML_BYTES)
    profile: str | None = Field(default=None, max_length=500)

    @field_validator("html")
    @classmethod
    def _html_fits_byte_limit(cls, value: str) -> str:
        if len(value.encode("utf-8")) > MAX_HTML_BYTES:
            raise ValueError("Saved HTML is larger than 2 MB.")
        return value


class LibraryStats(BaseModel):
    author_count: int
    publication_count: int


class AuthorSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    scholar_id: str
    name: str
    affiliation: str | None
    photo_url: str | None = None
    citations: int | None
    h_index: int | None
    i10_index: int | None = None
    source: str
    imported_at: datetime

    @field_validator("imported_at")
    @classmethod
    def _as_utc(cls, value: datetime) -> datetime:
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class CountItem(BaseModel):
    label: str
    count: int


class Analytics(BaseModel):
    publication_count: int
    listed_citations: int
    mean_citations: float
    median_citations: float
    uncited_count: int
    computed_h_index: int
    computed_i10_index: int
    publications_per_year: list[CountItem]
    citations_per_year: list[CountItem]
    top_venues: list[CountItem]
    top_coauthors: list[CountItem]


class AuthorDetail(AuthorSummary):
    email_domain: str | None
    interests: list[str]
    citations_recent: int | None
    h_index_recent: int | None
    i10_index: int | None
    i10_index_recent: int | None
    truncated: bool
    publications: list[PublicationData]
    analytics: Analytics
