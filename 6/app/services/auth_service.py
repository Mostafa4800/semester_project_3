"""Registration, authentication, session/JWT handling and first-admin bootstrap."""
import secrets
import sqlite3

from flask import current_app, session

from ..db import get_users_db
from ..models import User
from ..security import (check_password, decode_jwt, hash_password, issue_jwt,
                        password_problem, throttle)
from . import person_service

GENERIC_LOGIN_ERROR = "Invalid CPR or password."


def get_user(user_id: int) -> User | None:
    row = get_users_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return User.from_row(row)


def get_user_by_cpr(cpr: str) -> User | None:
    row = get_users_db().execute("SELECT * FROM users WHERE cpr = ?", (cpr,)).fetchone()
    return User.from_row(row)


def get_user_by_person(person_id: int) -> User | None:
    row = get_users_db().execute("SELECT * FROM users WHERE person_id = ?", (person_id,)).fetchone()
    return User.from_row(row)


def register(raw_cpr: str, password: str, confirm: str) -> str | None:
    """Create a 'user' linked to the persons record with that CPR. Returns error or None."""
    cpr = person_service.normalize_cpr(raw_cpr)
    if cpr is None:
        return "CPR must look like DDMMYY-XXXX."
    problem = password_problem(password, confirm)
    if problem:
        return problem
    person = person_service.get_by_cpr(cpr)
    # Same message for "not in registry" and "already registered" -> no CPR enumeration.
    generic = "Registration is not possible for this CPR. Contact support if you believe this is wrong."
    if person is None or get_user_by_person(person.id) or get_user_by_cpr(cpr):
        return generic
    db = get_users_db()
    try:
        db.execute(
            "INSERT INTO users (cpr, password_hash, role, person_id) VALUES (?, ?, 'user', ?)",
            (cpr, hash_password(password), person.id),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return generic
    return None


def authenticate(raw_cpr: str, password: str, ip: str) -> tuple[User | None, str | None]:
    cpr = person_service.normalize_cpr(raw_cpr) or (raw_cpr or "")[:20]
    if throttle.locked(cpr, ip):
        return None, "Too many failed attempts. Please wait a few minutes and try again."
    user = get_user_by_cpr(cpr)
    ok = check_password(user.password_hash if user else None, password)
    if not ok or not user.is_active:
        throttle.fail(cpr, ip)
        return None, GENERIC_LOGIN_ERROR
    throttle.reset(cpr)
    return user, None


def start_session(user: User) -> None:
    session.clear()                 # prevent session fixation
    session.permanent = True
    session["jwt"] = issue_jwt(user)


def current_user_from_session() -> User | None:
    token = session.get("jwt")
    if not token:
        return None
    claims = decode_jwt(token)
    if not claims:
        session.clear()
        return None
    user = get_user(int(claims["sub"]))
    # Reject if account disabled, role changed or logged out elsewhere.
    if (user is None or not user.is_active or user.role != claims.get("role")
            or user.token_version != claims.get("tv")):
        session.clear()
        return None
    return user


def revoke_tokens(user_id: int) -> None:
    db = get_users_db()
    db.execute("UPDATE users SET token_version = token_version + 1 WHERE id = ?", (user_id,))
    db.commit()


def end_session(user: User | None) -> None:
    if user is not None:
        revoke_tokens(user.id)
    session.clear()


def ensure_first_admin() -> None:
    """Create the first admin from ADMIN_CPR / ADMIN_PASSWORD if no admin exists yet."""
    db = get_users_db()
    if db.execute("SELECT 1 FROM users WHERE role = 'admin' LIMIT 1").fetchone():
        return
    cfg = current_app.config
    cpr = person_service.normalize_cpr(cfg.get("ADMIN_CPR", ""))
    if cpr is None:
        print("[setup] No admin exists and ADMIN_CPR is not set/valid -> skipping admin creation.")
        return
    person = person_service.get_by_cpr(cpr)
    if person is None:
        print(f"[setup] ADMIN_CPR {cpr} is not in cpr_synthetic.db -> skipping admin creation.")
        return
    password = cfg.get("ADMIN_PASSWORD") or ""
    generated = False
    if not password or password_problem(password):
        password = secrets.token_urlsafe(14) + "9!"
        generated = True
    existing = get_user_by_cpr(cpr)
    if existing:
        db.execute("UPDATE users SET role='admin', token_version=token_version+1 WHERE id=?",
                   (existing.id,))
        print(f"[setup] Existing account {cpr} promoted to admin (password unchanged).")
        generated = False
    else:
        db.execute("INSERT INTO users (cpr, password_hash, role, person_id) VALUES (?,?, 'admin', ?)",
                   (cpr, hash_password(password), person.id))
        print(f"[setup] First admin created for CPR {cpr}.")
    db.commit()
    if generated:
        print(f"[setup] Generated admin password (shown once, change via .env + new DB): {password}")


def ensure_secrets(app) -> None:
    """Fill SECRET_KEY / JWT_SECRET from stored_secrets when not given in the environment."""
    db = get_users_db()
    for name in ("SECRET_KEY", "JWT_SECRET"):
        if app.config.get(name) and app.config[name] != "change-me":
            continue
        row = db.execute("SELECT value FROM stored_secrets WHERE name = ?", (name,)).fetchone()
        if row is None:
            value = secrets.token_urlsafe(48)
            db.execute("INSERT INTO stored_secrets (name, value) VALUES (?, ?)", (name, value))
            db.commit()
            print(f"[setup] Generated {name} and stored it in users.db (stored_secrets).")
        else:
            value = row["value"]
        app.config[name] = value
    app.secret_key = app.config["SECRET_KEY"]
