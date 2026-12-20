"""Admin operations on accounts in users.db (cpr_synthetic.db is never written)."""
import sqlite3

from flask import g

from ..db import get_users_db
from ..models import User
from ..security import hash_password, password_problem
from . import auth_service, person_service

ASSIGNABLE_ROLES = ("user", "doctor", "pharmacist", "admin")


def accounts_by_person(person_ids) -> dict[int, User]:
    ids = list(person_ids)
    if not ids:
        return {}
    rows = get_users_db().execute(
        f"SELECT * FROM users WHERE person_id IN ({','.join('?' * len(ids))})", ids).fetchall()
    return {r["person_id"]: User.from_row(r) for r in rows}


def stats() -> dict:
    db = get_users_db()
    by_role = {r["role"]: r["n"] for r in db.execute(
        "SELECT role, COUNT(*) AS n FROM users GROUP BY role")}
    return {"persons": person_service.count(), "accounts": sum(by_role.values()), "by_role": by_role}


def add_doctor(raw_cpr: str, password: str) -> tuple[str, str]:
    cpr = person_service.normalize_cpr(raw_cpr)
    if cpr is None:
        return "error", "CPR must look like DDMMYY-XXXX."
    person = person_service.get_by_cpr(cpr)
    if person is None:
        return "error", "No person with that CPR exists in the registry."
    db = get_users_db()
    existing = auth_service.get_user_by_cpr(cpr)
    if existing:
        if existing.role == "doctor":
            return "info", f"{person.full_name} is already a doctor."
        if existing.id == g.user.id:
            return "error", "You cannot change your own role."
        db.execute("UPDATE users SET role='doctor', token_version=token_version+1 WHERE id=?",
                   (existing.id,))
        db.commit()
        return "success", f"{person.full_name}'s existing account is now a doctor."
    problem = password_problem(password)
    if problem:
        return "error", "Initial password: " + problem
    try:
        db.execute("INSERT INTO users (cpr, password_hash, role, person_id) VALUES (?,?, 'doctor', ?)",
                   (cpr, hash_password(password), person.id))
        db.commit()
    except sqlite3.IntegrityError:
        return "error", "Could not create the account."
    return "success", f"Doctor account created for {person.full_name}."


def set_role(user_id: int, role: str) -> tuple[str, str]:
    if role not in ASSIGNABLE_ROLES:
        return "error", "Unknown role."
    if user_id == g.user.id:
        return "error", "You cannot change your own role."
    db = get_users_db()
    cur = db.execute("UPDATE users SET role=?, token_version=token_version+1 WHERE id=?",
                     (role, user_id))
    db.commit()
    return ("success", f"Role changed to {role}.") if cur.rowcount else ("error", "No such account.")


def set_active(user_id: int, active: bool) -> tuple[str, str]:
    if user_id == g.user.id:
        return "error", "You cannot disable your own account."
    db = get_users_db()
    cur = db.execute("UPDATE users SET is_active=?, token_version=token_version+1 WHERE id=?",
                     (1 if active else 0, user_id))
    db.commit()
    if not cur.rowcount:
        return "error", "No such account."
    return "success", "Account enabled." if active else "Account disabled."
