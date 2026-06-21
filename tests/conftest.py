"""Shared pytest fixtures.

We point the app at a throwaway SQLite file and disable network annotation
*before* importing the app, so tests never touch a real database or the network.
"""
import os
import tempfile
from pathlib import Path

import pytest

_db_fd, _db_path = tempfile.mkstemp(suffix=".db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db_path}"
os.environ["ANNOTATION_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402  (must follow env setup)

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def fresh_db():
    """Recreate the schema before each test so cases are independent."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def sample_vcf_bytes():
    return (FIXTURES / "sample.vcf").read_bytes()


def pytest_unconfigure(config):
    os.close(_db_fd)
    os.unlink(_db_path)
