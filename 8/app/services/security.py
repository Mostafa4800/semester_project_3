"""Security helpers: password hashing, JWT, CSRF, and the access decorators."""
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import abort, current_app, flash, g, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import get_rw
from app.models import User

# Used to spend the same time on unknown CPRs as on real ones (no user enumeration by timing).
_DUMMY_HASH = generate_password_hash("dummy-password-for-timing", method="scrypt")


# ---------- passwords ----------
def hash_password(password: str) -> str:
    return generate_password_hash(password, method="scrypt")  # salted scrypt (hashlib)


def check_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def burn_password_check(password: str) -> None:
    check_password_hash(_DUMMY_HASH, password)


# ---------- JWT ----------
def issue_jwt(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(minutes=current_app.config["JWT_EXP_MINUTES"]),
    }
    return jwt.encode(payload, current_app.config["JWT_SECRET"],
                      algorithm=current_app.config["JWT_ALGORITHM"])


def decode_jwt(token: str):
    try:
        return jwt.decode(token, current_app.config["JWT_SECRET"],
                          algorithms=[current_app.config["JWT_ALGORITHM"]],
                          options={"require": ["sub", "exp", "iat"]})
    except jwt.PyJWTError:
        return None


# ---------- session ----------
def start_session(user: User) -> None:
    session.clear()  # drop anything from before login
    session.permanent = True
    session["user_id"] = user.id
    session["jwt"] = issue_jwt(user)
    session["csrf"] = secrets.token_urlsafe(32)


def end_session() -> None:
    session.clear()


def load_current_user():
    """Sets g.user from a valid session + JWT; otherwise None. Role always comes from users.db."""
    g.user = None
    user_id = session.get("user_id")
    token = session.get("jwt")
    if not user_id or not token:
        return
    claims = decode_jwt(token)
    if not claims or claims.get("sub") != str(user_id):
        session.clear()
        return
    g.user = User.by_id(get_rw(), user_id)
    if g.user is None:
        session.clear()


# ---------- CSRF ----------
def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def verify_csrf() -> None:
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, description="Invalid or missing CSRF token.")


# ---------- decorators ----------
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            flash("Please log in.", "error")
            return redirect(url_for("auth.login"))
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
