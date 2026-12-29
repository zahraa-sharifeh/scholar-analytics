"""Persist parsed profiles. Re-importing an author replaces the stored copy."""

import hashlib
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Author, Publication
from app.schemas.profile import ProfileData
from app.scraper.profile_parser import normalize_scholar_photo_url


def local_id(profile: ProfileData) -> str:
    """Stable stand-in id for saved pages that do not reveal the Scholar id."""
    key = f"{profile.name}|{profile.affiliation or ''}".casefold()
    return "local-" + hashlib.sha256(key.encode()).hexdigest()[:12]


MAX_PUBLICATIONS = 500


def save_profile(
    session: Session, profile: ProfileData, scholar_id: str, source: str, truncated: bool = False
) -> Author:
    author = session.scalar(select(Author).where(Author.scholar_id == scholar_id))
    if author is None:
        author = Author(scholar_id=scholar_id)
        session.add(author)
    for field, value in profile.model_dump(exclude={"publications", "scholar_id"}).items():
        setattr(author, field, value)
    author.photo_url = normalize_scholar_photo_url(profile.photo_url, scholar_id)
    publications = profile.publications[:MAX_PUBLICATIONS]
    author.source = source
    author.truncated = truncated or len(profile.publications) > MAX_PUBLICATIONS
    author.imported_at = datetime.now(timezone.utc)
    author.publications = [Publication(**p.model_dump()) for p in publications]
    session.commit()
    return author
