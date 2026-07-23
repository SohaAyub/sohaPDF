"""
Shared pytest fixtures.
"""
import os
import pytest
from app import create_app
from app.extensions import db as _db
from app.extensions import bcrypt as _bcrypt


@pytest.fixture(scope="session")
def app():
    """Create a test Flask application backed by an in-memory SQLite database."""
    os.environ["FLASK_ENV"] = "testing"
    application = create_app("testing")
    with application.app_context():
        _db.create_all()
        yield application
        _db.drop_all()


@pytest.fixture(scope="function", autouse=True)
def clean_db(app):
    """
    Wipe and recreate all tables before every test function.
    This guarantees test isolation without needing transaction rollbacks.
    """
    with app.app_context():
        _db.drop_all()
        _db.create_all()
        yield
        _db.session.remove()


@pytest.fixture(scope="function")
def db(app, clean_db):
    """Return the db instance (tables already clean via clean_db fixture)."""
    with app.app_context():
        yield _db


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def runner(app):
    return app.test_cli_runner()


# ── Helper factories ──────────────────────────────────────────────────── #

def make_user(db, email="test@example.com", password="password123",
              full_name="Test User", role="user", is_active=True):
    from app.models import User
    pw_hash = _bcrypt.generate_password_hash(password).decode("utf-8")
    user = User(
        email=email,
        password_hash=pw_hash,
        full_name=full_name,
        role=role,
        is_active=is_active,
    )
    db.session.add(user)
    db.session.commit()
    return user


def login(client, email, password):
    """Log in via the browser form path and return the response."""
    return client.post(
        "/auth/login",
        data={"email": email, "password": password},
        follow_redirects=True,
    )
