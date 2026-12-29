import csv
import hashlib
import io
import os
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.models import Author, Publication, WriteRateLimit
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

_RATE_WINDOW_SECONDS = 60
_RATE_MAX_WRITES_PER_CLIENT = 20
_RATE_MAX_WRITES_GLOBAL = 120


def _trusted_client_key(request: Request) -> str:
    # Read only platform-set edge headers; never trust a client-supplied X-Forwarded-For chain.
    edge_ip = (
        request.headers.get("x-vercel-forwarded-for", "").split(",")[0].strip()
        or request.headers.get("x-real-ip", "").strip()
        or (request.client.host if request.client else "")
        or "unknown"
    )
    digest = hashlib.sha256(edge_ip.encode("utf-8")).hexdigest()[:24]
    return f"ip:{digest}"


def _consume_bucket(session: Session, key: str, now: int, limit: int) -> None:
    row = session.get(WriteRateLimit, key)
    if row is None:
        session.add(WriteRateLimit(bucket_key=key, window_start=now, hit_count=1))
        return
    if now - row.window_start >= _RATE_WINDOW_SECONDS:
        row.window_start = now
        row.hit_count = 1
        return
    if row.hit_count >= limit:
        raise HTTPException(429, "Too many requests. Please wait a minute and try again.")
    row.hit_count += 1


def _rate_limit_writes(request: Request, session: Session = Depends(get_session)) -> None:
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    now = int(time.time())
    client_key = _trusted_client_key(request)
    for attempt in range(2):
        try:
            session.execute(
                delete(WriteRateLimit).where(WriteRateLimit.window_start < now - (_RATE_WINDOW_SECONDS * 2))
            )
            _consume_bucket(session, "global", now, _RATE_MAX_WRITES_GLOBAL)
            _consume_bucket(session, client_key, now, _RATE_MAX_WRITES_PER_CLIENT)
            session.commit()
            return
        except IntegrityError:
            session.rollback()
            if attempt == 1:
                raise HTTPException(429, "Too many requests. Please wait a minute and try again.") from None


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


@router.post("/import", response_model=AuthorDetail, dependencies=[Depends(_rate_limit_writes)])
def import_from_scholar(body: ImportRequest, session: Session = Depends(get_session)) -> AuthorDetail:
    return _import_live(session, _scholar_id(body.profile))


@router.post("/{author_id}/refresh", response_model=AuthorDetail, dependencies=[Depends(_rate_limit_writes)])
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


@router.post("/import-html", response_model=AuthorDetail, dependencies=[Depends(_rate_limit_writes)])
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
    dependencies=[Depends(_rate_limit_writes)],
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
