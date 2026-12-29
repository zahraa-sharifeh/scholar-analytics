import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import rate_limit_writes, require_owner, require_same_origin
from app.db.session import get_session
from app.models import Author, Publication
from app.schemas.profile import (
    AuthorDetail,
    AuthorSummary,
    HtmlImportRequest,
    ImportRequest,
    LibraryStats,
    PublicationData,
)
from app.scraper.fetcher import (
    ScholarBlockedError,
    ScholarFetchError,
    ScholarNotFoundError,
    fetch_profile,
)
from app.scraper.profile_id import extract_scholar_id
from app.scraper.profile_parser import ProfileParseError, parse_profile_html
from app.services.analytics import build_analytics
from app.services.profile_import import local_id, save_profile

router = APIRouter(prefix="/api/authors", tags=["authors"])

_WRITE_GUARDS = [Depends(require_same_origin), Depends(require_owner), Depends(rate_limit_writes)]


def _scholar_id(value: str) -> str:
    try:
        return extract_scholar_id(value)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


def _require(session: Session, author_id: int) -> Author:
    author = session.get(Author, author_id)
    if author is None:
        raise HTTPException(404, "Author not found.")
    return author


def _detail(author: Author) -> AuthorDetail:
    summary = AuthorSummary.model_validate(author).model_dump()
    extra = {
        name: getattr(author, name)
        for name in AuthorDetail.model_fields
        if name not in summary and name not in ("publications", "analytics")
    }
    return AuthorDetail(
        **summary,
        **extra,
        publications=[PublicationData.model_validate(p) for p in author.publications],
        analytics=build_analytics(author),
    )


@router.post("/import", response_model=AuthorDetail, dependencies=_WRITE_GUARDS)
def import_from_scholar(body: ImportRequest, session: Session = Depends(get_session)) -> AuthorDetail:
    return _import_live(session, _scholar_id(body.profile))


@router.post("/{author_id}/refresh", response_model=AuthorDetail, dependencies=_WRITE_GUARDS)
def refresh_author(author_id: int, session: Session = Depends(get_session)) -> AuthorDetail:
    """Download a stored author again. On failure the stored data is left as it was."""
    scholar_id = _require(session, author_id).scholar_id
    if scholar_id.startswith("local-"):
        raise HTTPException(422, "This author has no Scholar id, so they cannot be refreshed.")
    return _import_live(session, scholar_id)


def _import_live(session: Session, scholar_id: str) -> AuthorDetail:
    try:
        profile, truncated = fetch_profile(scholar_id)
    except ScholarNotFoundError as error:
        raise HTTPException(404, str(error)) from error
    except ScholarBlockedError as error:
        raise HTTPException(503, str(error)) from error
    except (ScholarFetchError, ProfileParseError) as error:
        raise HTTPException(502, str(error)) from error
    return _detail(save_profile(session, profile, scholar_id, "live", truncated))


@router.post("/import-html", response_model=AuthorDetail, dependencies=_WRITE_GUARDS)
def import_from_html(body: HtmlImportRequest, session: Session = Depends(get_session)) -> AuthorDetail:
    try:
        profile = parse_profile_html(body.html)
    except ProfileParseError as error:
        raise HTTPException(422, str(error)) from error
    given = _scholar_id(body.profile) if body.profile else None
    scholar_id = (given or profile.scholar_id or local_id(profile))[:32]
    existing = session.scalar(select(Author).where(Author.scholar_id == scholar_id))
    if existing is not None and existing.source == "live":
        raise HTTPException(
            409,
            "This author was imported live from Google Scholar and cannot be overwritten by a saved HTML upload.",
        )
    return _detail(save_profile(session, profile, scholar_id, "html"))


@router.get("", response_model=list[AuthorSummary])
def list_authors(session: Session = Depends(get_session)) -> list[Author]:
    return list(session.scalars(select(Author).order_by(Author.imported_at.desc())))


@router.get("/stats", response_model=LibraryStats)
def library_stats(session: Session = Depends(get_session)) -> LibraryStats:
    return LibraryStats(
        author_count=session.scalar(select(func.count()).select_from(Author)) or 0,
        publication_count=session.scalar(select(func.count()).select_from(Publication)) or 0,
    )


@router.get("/{author_id}", response_model=AuthorDetail)
def get_author(author_id: int, session: Session = Depends(get_session)) -> AuthorDetail:
    return _detail(_require(session, author_id))


@router.delete(
    "/{author_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=_WRITE_GUARDS,
)
def delete_author(author_id: int, session: Session = Depends(get_session)) -> None:
    session.delete(_require(session, author_id))
    session.commit()


def _safe_cell(value: object) -> object:
    """Stop spreadsheet apps from running scraped text as a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


@router.get("/{author_id}/export.csv")
def export_csv(author_id: int, session: Session = Depends(get_session)) -> Response:
    author = _require(session, author_id)
    fields = list(PublicationData.model_fields)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(fields)
    for publication in author.publications:
        writer.writerow([_safe_cell(getattr(publication, f)) for f in fields])
    return Response(
        # The byte-order mark makes Excel read UTF-8 names correctly.
        "\ufeff" + output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="author-{author.id}.csv"'},
    )
