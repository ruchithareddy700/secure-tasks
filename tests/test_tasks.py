from app import db
from app.models import Task
from helpers import (
    register, login, create_task, get_task_id, count_tasks,
)


# ---------- CREATE ----------
def test_create_task(app, logged_in_client):
    response = create_task(logged_in_client, "Study", "Read chapter 1")
    assert b"Task created." in response.data
    assert b"Study" in response.data
    assert count_tasks(app) == 1


def test_create_task_rejects_empty_title(app, logged_in_client):
    response = create_task(logged_in_client, title="")
    assert b"Title is required." in response.data
    assert count_tasks(app) == 0


def test_create_task_rejects_overlong_title(app, logged_in_client):
    create_task(logged_in_client, title="A" * 101)
    assert count_tasks(app) == 0


# ---------- READ ----------
def test_user_only_sees_their_own_tasks(app, logged_in_client):
    create_task(logged_in_client, "Alice private task")

    bob = app.test_client()
    register(bob, "bob", "bob@example.com")
    login(bob, "bob")
    response = bob.get("/")
    assert b"Alice private task" not in response.data


# ---------- UPDATE ----------
def test_edit_task(app, logged_in_client):
    create_task(logged_in_client, "Old title")
    task_id = get_task_id(app, "Old title")
    response = logged_in_client.post(
        f"/task/{task_id}/edit",
        data={"title": "New title", "description": "Changed"},
        follow_redirects=True,
    )
    assert b"Task updated." in response.data
    assert b"New title" in response.data


# ---------- DELETE ----------
def test_delete_task(app, logged_in_client):
    create_task(logged_in_client, "Temporary")
    task_id = get_task_id(app, "Temporary")
    response = logged_in_client.post(f"/task/{task_id}/delete",
                                     follow_redirects=True)
    assert b"Task deleted." in response.data
    assert count_tasks(app) == 0


def test_delete_does_not_work_with_get_request(app, logged_in_client):
    create_task(logged_in_client, "Keep me")
    task_id = get_task_id(app, "Keep me")
    response = logged_in_client.get(f"/task/{task_id}/delete")
    assert response.status_code == 405
    assert count_tasks(app) == 1


def test_delete_nonexistent_task_returns_404(logged_in_client):
    assert logged_in_client.post("/task/9999/delete").status_code == 404


# ---------- XSS ----------
def test_xss_payload_is_escaped_in_output(logged_in_client):
    create_task(logged_in_client, "<script>alert(1)</script>")
    response = logged_in_client.get("/")
    assert b"<script>alert(1)</script>" not in response.data  # raw tag absent
    assert b"&lt;script&gt;" in response.data                 # escaped version present


# ---------- IDOR ----------
def test_idor_other_user_cannot_view_edit_or_delete_task(app, logged_in_client):
    create_task(logged_in_client, "Alice secret")
    task_id = get_task_id(app, "Alice secret")

    bob = app.test_client()
    register(bob, "bob", "bob@example.com")
    login(bob, "bob")

    assert bob.get(f"/task/{task_id}/edit").status_code == 404
    assert bob.post(f"/task/{task_id}/edit",
                    data={"title": "hacked", "description": ""}).status_code == 404
    assert bob.post(f"/task/{task_id}/delete").status_code == 404

    with app.app_context():
        task = db.session.get(Task, task_id)
        assert task is not None
        assert task.title == "Alice secret"  # untouched