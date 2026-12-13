"""
database.py
Handles SQLite connections, migrations, and task queries.
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

DB_NAME = os.environ.get(
    "TASKTRACK_DATABASE_PATH",
    str(Path(__file__).resolve().parent / "todo.db"),
)
DEMO_USER_ID = "demo:tasktrack"


@contextmanager
def get_connection():
    """Open a database connection and always close it after use."""
    Path(DB_NAME).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def create_database_backup(conn):
    """Create a consistent SQLite backup before changing task ownership."""
    database_path = Path(DB_NAME)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup_path = database_path.with_name(
        f"{database_path.name}.pre-demo-migration-{timestamp}.bak"
    )
    backup_conn = sqlite3.connect(str(backup_path))
    try:
        conn.backup(backup_conn)
    finally:
        backup_conn.close()
    return backup_path


def init_db():
    """Create the tasks table and safely move old demo tasks to one workspace."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                due_date TEXT,
                is_done INTEGER NOT NULL DEFAULT 0,
                completed_date TEXT,
                created_at TEXT NOT NULL,
                user_id TEXT
            )
            """
        )
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(tasks)")}
        if "user_id" not in columns:
            conn.execute("ALTER TABLE tasks ADD COLUMN user_id TEXT")
        conn.commit()

        tasks_to_migrate = conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE user_id IS NULL OR user_id != ?",
            (DEMO_USER_ID,),
        ).fetchone()[0]
        if tasks_to_migrate:
            create_database_backup(conn)
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("UPDATE tasks SET user_id = ?", (DEMO_USER_ID,))
            conn.commit()


def add_task(title, due_date, user_id):
    """Insert a new pending task into the database."""
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_due_date = due_date if due_date else None

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO tasks (title, due_date, is_done, completed_date, created_at, user_id)
            VALUES (?, ?, 0, NULL, ?, ?)
            """,
            (title, clean_due_date, created_at, user_id),
        )
        conn.commit()


def get_all_tasks(user_id):
    """Return all tasks, pending first and ordered by due date."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM tasks
            WHERE user_id = ?
            ORDER BY
                is_done ASC,
                CASE WHEN due_date IS NULL THEN 1 ELSE 0 END ASC,
                due_date ASC,
                id DESC
            """,
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_pending_tasks(user_id):
    """Return pending tasks ordered by due date."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM tasks
            WHERE is_done = 0 AND user_id = ?
            ORDER BY
                CASE WHEN due_date IS NULL THEN 1 ELSE 0 END ASC,
                due_date ASC,
                id DESC
            """,
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_completed_tasks(user_id):
    """Return completed tasks ordered by completion date."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM tasks
            WHERE is_done = 1 AND user_id = ?
            ORDER BY completed_date DESC, id DESC
            """,
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_task_by_id(task_id, user_id):
    """Fetch a single task by ID and owner, or return None."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, user_id),
        ).fetchone()
    return dict(row) if row else None


def toggle_task(task_id, user_id):
    """Toggle task completion only when the task belongs to the user."""
    with get_connection() as conn:
        task = conn.execute(
            "SELECT is_done FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, user_id),
        ).fetchone()
        if task is None:
            return False

        if task["is_done"] == 0:
            today_str = date.today().isoformat()
            cursor = conn.execute(
                """
                UPDATE tasks SET is_done = 1, completed_date = ?
                WHERE id = ? AND user_id = ?
                """,
                (today_str, task_id, user_id),
            )
        else:
            cursor = conn.execute(
                """
                UPDATE tasks SET is_done = 0, completed_date = NULL
                WHERE id = ? AND user_id = ?
                """,
                (task_id, user_id),
            )
        conn.commit()
        return cursor.rowcount == 1


def update_task(task_id, title, due_date, user_id):
    """Update an owned task's title and due date."""
    clean_due_date = due_date if due_date else None
    with get_connection() as conn:
        conn.execute(
            "UPDATE tasks SET title = ?, due_date = ? WHERE id = ? AND user_id = ?",
            (title, clean_due_date, task_id, user_id),
        )
        conn.commit()


def delete_task(task_id, user_id):
    """Delete an owned task."""
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, user_id),
        )
        conn.commit()
