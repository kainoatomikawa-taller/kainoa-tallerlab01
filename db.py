import os
import aiosqlite
from datetime import datetime, timezone

# Where the SQLite file lives. Defaults to the project folder but can be
# overridden by setting the DB_PATH env var — useful for Step 6 deployment.
DB_PATH = os.environ.get("DB_PATH", "tasks.db")


async def init_db() -> None:
    """Create the tasks table if it doesn't exist yet.

    Safe to call every time the server starts — IF NOT EXISTS means it won't
    wipe existing data on restart.
    """
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT NOT NULL,
                description TEXT DEFAULT '',
                priority    TEXT NOT NULL CHECK (priority IN ('low','medium','high','critical')),
                status      TEXT NOT NULL DEFAULT 'todo' CHECK (status IN ('todo','in_progress','done')),
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            )
        """)
        await conn.commit()


async def create_task(title: str, description: str, priority: str) -> dict:
    """Insert a new task and return it as a dict."""
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as conn:
        conn.row_factory = aiosqlite.Row
        cursor = await conn.execute(
            """
            INSERT INTO tasks (title, description, priority, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (title, description, priority, now, now),
        )
        await conn.commit()
        # Fetch the row we just inserted so we return exactly what's stored.
        row = await (await conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (cursor.lastrowid,)
        )).fetchone()
        return dict(row)


async def list_tasks(status: str | None = None, priority: str | None = None) -> list[dict]:
    """Return tasks, newest first. Both filters are optional."""
    query = "SELECT * FROM tasks"
    params = []

    # Build WHERE clause dynamically based on which filters were supplied.
    if status and priority:
        query += " WHERE status = ? AND priority = ?"
        params = [status, priority]
    elif status:
        query += " WHERE status = ?"
        params = [status]
    elif priority:
        query += " WHERE priority = ?"
        params = [priority]

    query += " ORDER BY id DESC"

    async with aiosqlite.connect(DB_PATH) as conn:
        conn.row_factory = aiosqlite.Row
        cursor = await conn.execute(query, params)
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def update_task(task_id: int, status: str) -> dict | None:
    """Update a task's status. Returns the updated task, or None if not found."""
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as conn:
        conn.row_factory = aiosqlite.Row
        cursor = await conn.execute(
            "UPDATE tasks SET status = ?, updated_at = ? WHERE id = ?",
            (status, now, task_id),
        )
        await conn.commit()
        # rowcount 0 means no row matched that id.
        if cursor.rowcount == 0:
            return None
        row = await (await conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        )).fetchone()
        return dict(row)
