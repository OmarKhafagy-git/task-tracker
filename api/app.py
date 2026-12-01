import os

import psycopg
from flask import Flask, jsonify, request
from psycopg.rows import dict_row
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)
metrics = PrometheusMetrics(
    app,
    group_by="url_rule",
    excluded_paths=["^/health$", "^/ready$"],
)

def get_conn():
    """Open a connection to PostgreSQL using settings from environment variables."""
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "tasks"),
        user=os.getenv("DB_USER", "tasks"),
        password=os.getenv("DB_PASSWORD", "tasks"),
        row_factory=dict_row,
        connect_timeout=3,
    )


_table_ready = False


@app.before_request
def ensure_table():
    """Create the tasks table the first time an /api/ request arrives."""
    global _table_ready
    if not _table_ready and request.path.startswith("/api/"):
        with get_conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id SERIAL PRIMARY KEY,
                    title TEXT NOT NULL,
                    done BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
        _table_ready = True


@app.get("/health")
def health():
    """Liveness: is the process running? Does NOT check the database."""
    return {"status": "ok"}


@app.get("/ready")
def ready():
    """Readiness: can we serve traffic? Checks the database."""
    try:
        with get_conn() as conn:
            conn.execute("SELECT 1")
        return {"status": "ready"}
    except psycopg.OperationalError:
        return {"status": "database unavailable"}, 503


@app.get("/api/tasks")
def list_tasks():
    with get_conn() as conn:
        rows = conn.execute("SELECT id, title, done FROM tasks ORDER BY id").fetchall()
    return jsonify(rows)


@app.post("/api/tasks")
def create_task():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return {"error": "title is required"}, 400
    with get_conn() as conn:
        row = conn.execute(
            "INSERT INTO tasks (title) VALUES (%s) RETURNING id, title, done",
            (title,),
        ).fetchone()
    return row, 201


@app.patch("/api/tasks/<int:task_id>")
def toggle_task(task_id):
    with get_conn() as conn:
        row = conn.execute(
            "UPDATE tasks SET done = NOT done WHERE id = %s RETURNING id, title, done",
            (task_id,),
        ).fetchone()
    if row is None:
        return {"error": "task not found"}, 404
    return row