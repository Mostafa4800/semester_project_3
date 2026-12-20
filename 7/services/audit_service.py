"""Audit trail of sensitive actions (searches and edits of medical data, admin changes)."""
from models import AuditLog


def log(user_db, actor, action: str, target_person_id: int | None = None) -> None:
    AuditLog.add(user_db, actor.id, action, target_person_id)


def recent(user_db, limit: int = 100):
    return AuditLog.recent(user_db, limit)
