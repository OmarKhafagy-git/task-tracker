import pytest

from app import app, get_conn


@pytest.fixture
def client():
    """A test client with an empty tasks table before every test."""
    app.config["TESTING"] = True
    with app.test_client() as client:
        client.get("/api/tasks")  # first /api/ request creates the table
        with get_conn() as conn:
            conn.execute("TRUNCATE tasks RESTART IDENTITY")
        yield client


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}


def test_ready_when_database_is_up(client):
    assert client.get("/ready").status_code == 200


def test_create_and_list_tasks(client):
    res = client.post("/api/tasks", json={"title": "Write tests"})
    assert res.status_code == 201
    assert res.get_json()["title"] == "Write tests"

    tasks = client.get("/api/tasks").get_json()
    assert [t["title"] for t in tasks] == ["Write tests"]


def test_empty_title_is_rejected(client):
    res = client.post("/api/tasks", json={"title": "   "})
    assert res.status_code == 400


def test_toggle_task(client):
    task_id = client.post("/api/tasks", json={"title": "Toggle me"}).get_json()["id"]
    res = client.patch(f"/api/tasks/{task_id}")
    assert res.status_code == 200
    assert res.get_json()["done"] is True


def test_toggle_missing_task_returns_404(client):
    assert client.patch("/api/tasks/9999").status_code == 404


def test_metrics_endpoint(client):
    client.get("/api/tasks")
    res = client.get("/metrics")
    assert res.status_code == 200
    assert b"flask_http_request_total" in res.data    