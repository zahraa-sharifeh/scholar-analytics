from collections.abc import Iterator
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import settings

_is_sqlite = settings.database_url.startswith("sqlite")
_connect_args: dict[str, Any] = (
    {"check_same_thread": False}
    if _is_sqlite
    # Disable psycopg3 auto-prepared statements so transaction-mode poolers (PgBouncer/Neon) never fail.
    else {"prepare_threshold": None}
)
_engine_kwargs: dict[str, Any] = {
    "connect_args": _connect_args,
    "pool_pre_ping": True,
}
if settings.is_published and not _is_sqlite:
    _engine_kwargs["poolclass"] = NullPool

engine = create_engine(settings.database_url, **_engine_kwargs)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
