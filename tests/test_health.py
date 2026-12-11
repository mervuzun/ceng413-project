"""Platform probes and configuration."""

from app.config import LOCAL_SQLITE_URL, database_url


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.text == "ok"


def test_readyz_checks_the_database(client):
    response = client.get("/readyz")
    assert response.status_code == 200


def test_home_redirects_to_projects(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/projects"


def test_database_url_adds_the_postgres_driver(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pw@db:5432/app")
    assert database_url() == "postgresql+psycopg://user:pw@db:5432/app"
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pw@db:5432/app")
    assert database_url() == "postgresql+psycopg://user:pw@db:5432/app"


def test_database_url_falls_back_to_local_sqlite(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert database_url() == LOCAL_SQLITE_URL
