"""The startup step that adds users.email to a users table made before the column existed."""

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.db import ensure_user_email_column, make_engine

# The users table as OPT-1 created it, without email.
OLD_USERS_TABLE = """
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username VARCHAR(32) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at DATETIME NOT NULL
)
"""


def test_the_email_column_is_added_to_an_old_users_table(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as connection:
        connection.execute(text(OLD_USERS_TABLE))
        connection.execute(text("INSERT INTO users VALUES (1, 'demo.pm', 'Demo PM', 'scrypt$x', '2026-12-11')"))

    ensure_user_email_column(engine)
    ensure_user_email_column(engine)  # a second start changes nothing and does not fail

    found = inspect(engine)
    assert "email" in {column["name"] for column in found.get_columns("users")}
    index = {i["name"]: i for i in found.get_indexes("users")}["ix_users_email"]
    assert index["unique"] and index["column_names"] == ["email"]

    with engine.begin() as connection:
        assert connection.execute(text("SELECT username, email FROM users")).all() == [("demo.pm", None)]
        # Many accounts may have no email; two with the same email may not.
        connection.execute(text("INSERT INTO users VALUES (2, 'old2', 'Old Two', 'scrypt$x', '2026-12-11', NULL)"))
        connection.execute(text("INSERT INTO users VALUES (3, 'new', 'New', 'scrypt$x', '2026-12-14', 'a@b.co')"))
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text("INSERT INTO users VALUES (4, 'new2', 'New Two', 'scrypt$x', '2026-12-14', 'a@b.co')"))
    engine.dispose()
