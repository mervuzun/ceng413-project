"""Shared test setup: an in-memory SQLite database, emptied before every test.

Every page needs a signed-in user (OPT-1), so `client` is a browser where Ayşe has
signed up and signed in. She creates the test projects, so she is their project manager.
`browser` opens more browsers, one per extra user, for the role tests.
"""

import os

# Must be set before the app is imported: app.db builds its engine at import time.
os.environ["DATABASE_URL"] = "sqlite://"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.auth.security as security  # noqa: E402
from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from helpers import register  # noqa: E402

# The real scrypt setting takes about 50 ms and 16 MiB per hash. The tests hash a
# password for every user they create, so they use a cheap setting instead.
security.SCRYPT_PARAMS.update(n=2**8, r=8, p=1)


@pytest.fixture
def anonymous():
    """A browser that has not signed in."""
    Base.metadata.drop_all(engine)
    with TestClient(app) as test_client:  # runs the lifespan, which creates the tables
        yield test_client


@pytest.fixture
def client(anonymous):
    """A browser where Ayşe Demir is signed in."""
    register(anonymous, "ayse", "Ayşe Demir")
    return anonymous


@pytest.fixture
def browser(client):
    """Open another browser and sign up a new user in it: browser("can", "Can Öz")."""

    def open_browser(username: str, display_name: str) -> TestClient:
        other = TestClient(app)
        register(other, username, display_name)
        return other

    return open_browser
