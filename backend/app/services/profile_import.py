"""Persist parsed profiles. Re-importing an author replaces the stored copy."""

import hashlib
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Author, Publication
from app.schemas.profile import ProfileData
from app.scraper.profile_parser import normalize_scholar_photo_url

_SCHOLAR_ID_RE = re.compile(r"^[A-Za-z0-9_-]{12}$")


def local_id(profile: ProfileData) -> str:
    """Stable stand-in id for saved pages that do not reveal the Scholar id."""
    key = f"{profile.name}|{profile.affiliation or ''}".casefold()
    return "local-" + hashlib.sha256(key.encode()).hexdigest()[:12]


def _photo_user(photo_url: str | None) -> str | None:
    if not photo_url:
        return None
    user = (parse_qs(urlparse(photo_url).query).get("user") or [""])[0]
    return user if _SCHOLAR_ID_RE.fullmatch(user) else None


def _photo_url_for_save(profile: ProfileData, scholar_id: str) -> str | None:
    """Keep parser photo decisions, and retarget the photo when the saved Scholar id changes."""
    save_id = scholar_id if _SCHOLAR_ID_RE.fullmatch(scholar_id) else None
    if profile.photo_url:
        photo_user = _photo_user(profile.photo_url)
        if save_id and photo_user and photo_user != save_id:
            return normalize_scholar_photo_url(None, save_id)
        return normalize_scholar_photo_url(profile.photo_url, scholar_id)
    # Parsers already turn a missing photo into a fallback URL when they know the Scholar id.
    # None therefore means a default silhouette, or a saved page that did not reveal an id.
    if profile.scholar_id and profile.scholar_id == scholar_id:
        return None
    if profile.scholar_id and save_id and profile.scholar_id != save_id:
        return normalize_scholar_photo_url(None, save_id)
    if profile.scholar_id:
        return None
    return normalize_scholar_photo_url(None, scholar_id)


def save_profile(
    session: Session, profile: ProfileData, scholar_id: str, source: str, truncated: bool = False
) -> Author:
    author = session.scalar(select(Author).where(Author.scholar_id == scholar_id))
    if author is None:
        author = Author(scholar_id=scholar_id)
        session.add(author)
    for field, value in profile.model_dump(exclude={"publications", "scholar_id", "photo_url"}).items():
        setattr(author, field, value)
    author.photo_url = _photo_url_for_save(profile, scholar_id)
    publications = profile.publications
    author.source = source
    author.truncated = truncated
    author.imported_at = datetime.now(timezone.utc)
    author.publications = [Publication(**p.model_dump()) for p in publications]
    session.commit()
    return author
