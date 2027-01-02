import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.db.session import engine
from app.models import Base

logging.basicConfig(level=settings.log_level.upper())
# Prevent httpx/httpcore from logging full outgoing request URLs (which may carry API query keys).
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Schema is applied by migrations/*.sql on publish; create_all keeps local SQLite zero-setup.
    Base.metadata.create_all(engine)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None if settings.is_published else "/docs",
    redoc_url=None if settings.is_published else "/redoc",
    openapi_url=None if settings.is_published else "/openapi.json",
)
def allowed_cors_origins(raw: str) -> list[str]:
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    if "*" in origins:
        return ["*"]
    return origins


_allowed_origins = allowed_cors_origins(settings.cors_origins)
if _allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_allowed_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )
app.include_router(api_router)
