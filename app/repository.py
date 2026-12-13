import sqlite3
from datetime import datetime, timezone
from typing import Any

COLUMNS = ("email", "name")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_user(
    conn: sqlite3.Connection, email: str, name: str, password_hash: str
) -> dict[str, Any]:
    now = _now()
    cur = conn.execute(
        "INSERT INTO users (email, name, password_hash, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?)",
        (email, name, password_hash, now, now),
    )
    conn.commit()
    return get_user(conn, cur.lastrowid)


def list_users(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, email, name, created_at, updated_at FROM users ORDER BY id"
    ).fetchall()
    return [dict(row) for row in rows]


def get_user(conn: sqlite3.Connection, user_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, email, name, created_at, updated_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


def get_credentials(conn: sqlite3.Connection, email: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, password_hash FROM users WHERE email = ?", (email,)
    ).fetchone()
    return dict(row) if row else None


def update_user(
    conn: sqlite3.Connection, user_id: int, changes: dict[str, Any]
) -> dict[str, Any] | None:
    fields = {key: value for key, value in changes.items() if key in COLUMNS}
    if not fields:
        return get_user(conn, user_id)

    fields["updated_at"] = _now()
    assignments = ", ".join(f"{key} = ?" for key in fields)
    cur = conn.execute(
        f"UPDATE users SET {assignments} WHERE id = ?",
        (*fields.values(), user_id),
    )
    conn.commit()
    if cur.rowcount == 0:
        return None
    return get_user(conn, user_id)


def delete_user(conn: sqlite3.Connection, user_id: int) -> bool:
    cur = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    return cur.rowcount > 0
