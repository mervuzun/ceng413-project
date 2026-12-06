"""Shared test setup: an in-memory SQLite database, emptied before every test."""

import os

# Must be set before the app is imported: app.db builds its engine at import time.
os.environ["DATABASE_URL"] = "sqlite://"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as test_client:  # runs the lifespan, which creates the tables
        yield test_client
