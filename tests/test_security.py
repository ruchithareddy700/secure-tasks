import logging

from app import create_app, limiter
from app.models import User, Task
from helpers import (
    TEST_CONFIG, register, login, create_task, get_user_id, make_admin,
)


# ---------- Role-based access control ----------
def test_anonymous_user_gets_401_on_admin_panel(client):
    assert client.get("/admin").status_code == 401


def test_normal_user_gets_403_on_admin_panel(logged_in_client):
    assert logged_in_client.get("/admin").status_code == 403


def test_admin_can_open_admin_panel(admin_client):
    response = admin_client.get("/admin")
    assert response.status_code == 200
    assert b"Admin panel" in response.data


def test_admin_panel_never_shows_password_hashes(admin_client):
    assert b"$2b$" not in admin_client.get("/admin").data


def test_normal_user_cannot_use_admin_delete_routes(app, logged_in_client):
    make_admin(app)
    admin_id = get_user_id(app, "admin")
    assert logged_in_client.post(f"/admin/user/{admin_id}/delete").status_code == 403
    with app.app_context():
        assert User.query.filter_by(username="admin").first() is not None


def test_admin_cannot_delete_own_account(app, admin_client):
    admin_id = get_user_id(app, "admin")
    response = admin_client.post(f"/admin/user/{admin_id}/delete",
                                 follow_redirects=True)
    assert b"cannot delete your own account" in response.data
    with app.app_context():
        assert User.query.filter_by(username="admin").first() is not None


def test_admin_deleting_user_also_deletes_their_tasks(app, client, admin_client):
    register(client, "bob", "bob@example.com")
    login(client, "bob")
    create_task(client, "Bob task")
    bob_id = get_user_id(app, "bob")

    response = admin_client.post(f"/admin/user/{bob_id}/delete",
                                 follow_redirects=True)
    assert b"deleted" in response.data
    with app.app_context():
        assert User.query.filter_by(username="bob").first() is None
        assert Task.query.count() == 0


# ---------- CSRF ----------
def test_csrf_blocks_post_without_token():
    app = create_app({**TEST_CONFIG, "WTF_CSRF_ENABLED": True})
    client = app.test_client()
    response = client.post("/register", data={
        "username": "mallory", "email": "m@example.com",
        "password": "StrongPass123", "confirm": "StrongPass123",
    })
    assert response.status_code == 400
    with app.app_context():
        assert User.query.count() == 0


def test_forms_contain_a_csrf_token_field():
    app = create_app({**TEST_CONFIG, "WTF_CSRF_ENABLED": True})
    response = app.test_client().get("/register")
    assert b'name="csrf_token"' in response.data


# ---------- Rate limiting ----------
def test_login_is_rate_limited_after_5_attempts():
    app = create_app({**TEST_CONFIG, "RATELIMIT_ENABLED": True})
    limiter.reset()
    client = app.test_client()
    codes = [
        client.post("/login", data={"username": "x", "password": "wrongpassword1"}).status_code
        for _ in range(7)
    ]
    assert codes[:5] == [200] * 5
    assert 429 in codes


# ---------- Security headers and cookies ----------
def test_security_headers_are_present(client):
    response = client.get("/login")
    assert "default-src 'self'" in response.headers.get("Content-Security-Policy", "")
    assert response.headers.get("X-Frame-Options") in ("SAMEORIGIN", "DENY")
    assert response.headers.get("X-Content-Type-Options") == "nosniff"


def test_session_cookie_has_httponly_and_samesite(client):
    register(client)
    response = client.post("/login", data={
        "username": "alice", "password": "StrongPass123",
    })
    cookie_text = " ".join(response.headers.getlist("Set-Cookie"))
    assert "HttpOnly" in cookie_text
    assert "SameSite=Lax" in cookie_text


# ---------- Error handling ----------
def test_404_page_does_not_leak_technical_details(client):
    response = client.get("/this-page-does-not-exist")
    assert response.status_code == 404
    assert b"Traceback" not in response.data
    assert b"werkzeug" not in response.data.lower()


# ---------- Logging / auditing ----------
def test_failed_login_is_logged(client, caplog):
    with caplog.at_level(logging.WARNING):
        client.post("/login", data={"username": "ghost", "password": "wrongpassword1"})
    assert "Login FAILED" in caplog.text


def test_unauthorized_admin_access_is_logged(logged_in_client, caplog):
    with caplog.at_level(logging.WARNING):
        logged_in_client.get("/admin")
    assert "Unauthorized admin access attempt" in caplog.text


def test_idor_attempt_is_logged(app, logged_in_client, caplog):
    from helpers import get_task_id
    create_task(logged_in_client, "Alice secret")
    task_id = get_task_id(app, "Alice secret")
    bob = app.test_client()
    register(bob, "bob", "bob@example.com")
    login(bob, "bob")
    with caplog.at_level(logging.WARNING):
        bob.get(f"/task/{task_id}/edit")
    assert "IDOR attempt" in caplog.text