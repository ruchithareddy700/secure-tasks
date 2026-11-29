import os
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")

import pytest

from app import create_app, db
from helpers import TEST_CONFIG, register, login, make_admin


@pytest.fixture
def app():
    """A fresh app with a fresh empty database for every single test."""
    app = create_app(TEST_CONFIG)
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """A fake browser (not logged in)."""
    return app.test_client()


@pytest.fixture
def logged_in_client(app, client):
    """A fake browser already logged in as the normal user 'alice'."""
    register(client)
    login(client)
    return client


@pytest.fixture
def admin_client(app):
    """A separate fake browser logged in as the admin."""
    make_admin(app)
    admin_browser = app.test_client()
    login(admin_browser, "admin", "AdminPass1234")
    return admin_browser