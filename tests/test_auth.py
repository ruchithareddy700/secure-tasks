import pytest

from app.models import User
from helpers import register, login, count_users


# ---------- Registration ----------
def test_register_valid_user(app, client):
    response = register(client)
    assert b"Account created" in response.data
    assert count_users(app) == 1


def test_register_rejects_short_password(app, client):
    response = register(client, password="short")
    assert b"Account created" not in response.data
    assert count_users(app) == 0


def test_register_rejects_invalid_username_characters(app, client):
    response = register(client, username="bad user!")
    assert b"Only letters, numbers and underscores allowed." in response.data
    assert count_users(app) == 0


def test_register_rejects_duplicate_username(app, client):
    register(client)
    response = register(client, email="other@example.com")
    assert b"That username is taken." in response.data
    assert count_users(app) == 1


def test_password_is_stored_hashed(app, client):
    register(client, password="StrongPass123")
    with app.app_context():
        user = User.query.filter_by(username="alice").first()
        assert user.password_hash != "StrongPass123"
        assert user.password_hash.startswith("$2b$")  # bcrypt format


def test_new_users_get_the_user_role_not_admin(app, client):
    register(client)
    with app.app_context():
        assert User.query.filter_by(username="alice").first().role == "user"


# ---------- Login / logout ----------
def test_login_success(client):
    register(client)
    response = login(client)
    assert b"Logged in as alice" in response.data


def test_login_wrong_password(client):
    register(client)
    response = login(client, password="WrongPassword999")
    assert b"Invalid username or password." in response.data
    assert b"Logged in as" not in response.data


def test_login_unknown_user_gives_same_message(client):
    response = login(client, username="ghost", password="WhateverPass123")
    assert b"Invalid username or password." in response.data


def test_dashboard_requires_login(client):
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_logout_only_accepts_post(client):
    assert client.get("/logout").status_code == 405


def test_logout_ends_the_session(logged_in_client):
    logged_in_client.post("/logout")
    response = logged_in_client.get("/")
    assert response.status_code == 302  # sent back to login


# ---------- SQL injection ----------
@pytest.mark.parametrize("payload", [
    "' OR '1'='1' --",
    "admin'--",
    "' OR 1=1 --",
    "\" OR \"\"=\"",
])
def test_sql_injection_in_login_does_not_work(client, payload):
    register(client)
    response = login(client, username=payload, password="anything12345")
    assert b"Invalid username or password." in response.data
    assert b"Logged in as" not in response.data