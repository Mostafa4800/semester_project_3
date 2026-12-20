"""Append-only audit trail of access to medical data (users.db audit_log)."""
from flask import g

from ..db import get_users_db
from ..security import client_ip


def log(action: str, target_person_id: int | None = None, detail: str | None = None) -> None:
    user = g.get("user")
    db = get_users_db()
    db.execute(
        "INSERT INTO audit_log (user_id, action, target_person_id, detail, ip) VALUES (?,?,?,?,?)",
        (user.id if user else None, action, target_person_id, detail, client_ip()),
    )
    db.commit()


def recent(limit: int = 50) -> list:
    return get_users_db().execute(
        "SELECT a.created_at, a.action, a.target_person_id, a.detail, a.ip, u.cpr AS actor_cpr, "
        "u.role AS actor_role FROM audit_log a LEFT JOIN users u ON u.id = a.user_id "
        "ORDER BY a.id DESC LIMIT ?", (limit,)
    ).fetchall()
