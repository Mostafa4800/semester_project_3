"""Authentication: Argon2 password hashing, registration, login token (JWT
kept in the Flask session), first-admin creation and access decorators.

The role is always read from users.db, never from the client or the token.
"""
import datetime
import re
import secrets
import sqlite3
from functools import wraps

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHash, VerificationError
from flask import abort, current_app, g, redirect, session, url_for

from db import connect_cpr_readonly, connect_users, get_cpr_db, get_users_db
from models.user import User

_hasher = PasswordHasher()
# Used so an unknown CPR costs the same time as a wrong password.
_DUMMY_HASH = _hasher.hash(secrets.token_hex(16))

CPR_PATTERN = re.compile(r"^\d{6}-\d{4}$")
MIN_PASSWORD_LENGTH = 8
MAX_FAILED_LOGINS = 5
LOCK_MINUTES = 5


class AuthError(Exception):
    """Raised with a message that is safe to show to the user."""


# ---------- Argon2 ----------

def hash_password(password):
    return _hasher.hash(password)


def check_password(password_hash, password):
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHash):
        return False


# ---------- Users ----------

def get_user_by_id(user_id):
    row = get_users_db().execute(
        "SELECT * FROM user WHERE id = ?", (user_id,)).fetchone()
    return User.from_row(row)


def get_user_by_cpr(cpr):
    row = get_users_db().execute(
        "SELECT * FROM user WHERE cpr = ?", (cpr,)).fetchone()
    return User.from_row(row)


def _random_unlinked_person_id(users_db, cpr_db):
    linked = set(r[0] for r in users_db.execute("SELECT person_id FROM user"))
    free = [r[0] for r in cpr_db.execute("SELECT id FROM persons")
            if r[0] not in linked]
    if not free:
        raise AuthError("No free records left to link the account to.")
    return secrets.choice(free)


def _insert_user(users_db, cpr_db, cpr, password, role):
    person_id = _random_unlinked_person_id(users_db, cpr_db)
    users_db.execute(
        "INSERT INTO user (cpr, password_hash, role, person_id) "
        "VALUES (?, ?, ?, ?)",
        (cpr, hash_password(password), role, person_id))
    users_db.commit()


def register_user(cpr, password, confirm):
    """Create a normal user linked to a random unlinked person record."""
    cpr = (cpr or "").strip()
    if not CPR_PATTERN.match(cpr):
        raise AuthError("CPR must have the format DDMMYY-XXXX.")
    if len(password or "") < MIN_PASSWORD_LENGTH:
        raise AuthError("Password must be at least {} characters."
                        .format(MIN_PASSWORD_LENGTH))
    if password != confirm:
        raise AuthError("Passwords do not match.")
    if get_user_by_cpr(cpr) is not None:
        raise AuthError("An account with this CPR already exists.")
    try:
        _insert_user(get_users_db(), get_cpr_db(), cpr, password, "user")
    except sqlite3.IntegrityError:
        raise AuthError("Registration failed, please try again.")


def _utcnow():
    return datetime.datetime.now(datetime.timezone.utc)


def _is_locked(cpr):
    row = get_users_db().execute(
        "SELECT locked_until FROM login_attempt WHERE cpr = ?",
        (cpr,)).fetchone()
    if row is None or not row["locked_until"]:
        return False
    return datetime.datetime.fromisoformat(row["locked_until"]) > _utcnow()


def _record_failure(cpr):
    """Count a failed login; lock the CPR after MAX_FAILED_LOGINS."""
    db = get_users_db()
    db.execute(
        "INSERT INTO login_attempt (cpr, failures) VALUES (?, 1) "
        "ON CONFLICT(cpr) DO UPDATE SET failures = failures + 1", (cpr,))
    failures = db.execute("SELECT failures FROM login_attempt WHERE cpr = ?",
                          (cpr,)).fetchone()[0]
    if failures >= MAX_FAILED_LOGINS:
        until = _utcnow() + datetime.timedelta(minutes=LOCK_MINUTES)
        db.execute("UPDATE login_attempt SET failures = 0, locked_until = ? "
                   "WHERE cpr = ?", (until.isoformat(), cpr))
    db.commit()


def _clear_failures(cpr):
    db = get_users_db()
    db.execute("DELETE FROM login_attempt WHERE cpr = ?", (cpr,))
    db.commit()


def authenticate(cpr, password):
    """Return the User on correct CPR + password, else None.

    Raises AuthError while the entered CPR is locked after too many
    failed attempts (counted per entered CPR, existing or not).
    """
    cpr = (cpr or "").strip()
    if _is_locked(cpr):
        raise AuthError("Too many failed attempts. Try again in {} minutes."
                        .format(LOCK_MINUTES))
    user = get_user_by_cpr(cpr)
    if user is None:
        check_password(_DUMMY_HASH, password or "")
        _record_failure(cpr)
        return None
    if not check_password(user.password_hash, password or ""):
        _record_failure(cpr)
        return None
    _clear_failures(cpr)
    return user


def ensure_admin(users_db_path, cpr_db_path, admin_cpr, admin_password):
    """Create the first admin account if no admin exists yet."""
    users_db = connect_users(users_db_path)
    cpr_db = connect_cpr_readonly(cpr_db_path)
    try:
        exists = users_db.execute(
            "SELECT 1 FROM user WHERE role = 'admin'").fetchone()
        if exists:
            return False
        _insert_user(users_db, cpr_db, admin_cpr, admin_password, "admin")
        return True
    finally:
        users_db.close()
        cpr_db.close()


# ---------- Session (JWT inside the signed Flask session cookie) ----------

def start_session(user):
    now = datetime.datetime.now(datetime.timezone.utc)
    exp = now + datetime.timedelta(
        minutes=current_app.config["JWT_EXP_MINUTES"])
    token = jwt.encode({"sub": str(user.id), "iat": now, "exp": exp},
                       current_app.config["JWT_SECRET"], algorithm="HS256")
    session.clear()
    session["token"] = token


def end_session():
    session.clear()


def current_user():
    """Decode the session JWT and load the user from users.db."""
    token = session.get("token")
    if not token:
        return None
    try:
        payload = jwt.decode(token, current_app.config["JWT_SECRET"],
                             algorithms=["HS256"])
    except jwt.InvalidTokenError:
        session.clear()
        return None
    return get_user_by_id(int(payload["sub"]))


# ---------- Decorators ----------

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None:
            return redirect(url_for("auth.login"))
        g.user = user
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator
