import os

# Must be set before the app is imported, so tests never touch a real database.
os.environ["DATABASE_URL"] = "sqlite:///./test.db"

from collections.abc import Iterator  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db.session import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402


@pytest.fixture
def sample_html() -> str:
    return (Path(__file__).parent / "fixtures" / "permitted_profile.html").read_text(encoding="utf-8")


@pytest.fixture
def client() -> Iterator[TestClient]:
    Base.metadata.drop_all(engine)
    with TestClient(app) as test_client:
        test_client.headers.update({"Sec-Fetch-Site": "same-origin"})
        yield test_client
