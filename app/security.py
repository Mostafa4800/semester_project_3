"""Argon2 hashing, JWT, CSRF, current-user loading, decorators, headers."""
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from flask import abort, current_app, g, redirect, request, session, url_for

from .db import get_users_db
from .models import User

_hasher = PasswordHasher()  # Argon2id with argon2-cffi's recommended defaults
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))  # for constant-time misses


# ---------------------------------------------------------------- passwords
def hash_password(password):
    return _hasher.hash(password)


def check_password(password_hash, password):
    """True if password matches. Pass password_hash=None to burn equal time."""
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and \
            password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash):
    return _hasher.check_needs_rehash(password_hash)


# ---------------------------------------------------------------- JWT
def issue_token(user_id):
    now = datetime.now(timezone.utc)
    minutes = current_app.config["JWT_EXPIRES_MINUTES"]
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=minutes),
               "jti": secrets.token_hex(8)}
    return jwt.encode(payload, current_app.config["JWT_SECRET"],
                      algorithm=current_app.config["JWT_ALGORITHM"])


def read_token(token):
    """Return the user id in a valid token, else None. Only HS256 is accepted."""
    try:
        payload = jwt.decode(token, current_app.config["JWT_SECRET"],
                             algorithms=[current_app.config["JWT_ALGORITHM"]],
                             options={"require": ["sub", "iat", "exp"]})
        return int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None


def start_session(user):
    """New session after login (prevents session fixation)."""
    session.clear()
    session.permanent = True
    session["token"] = issue_token(user.id)
    session["csrf"] = secrets.token_urlsafe(32)


def end_session():
    session.clear()


# ---------------------------------------------------------------- per request
def load_current_user():
    """before_request: g.user from the JWT; role always comes from users.db."""
    g.user = None
    token = session.get("token")
    if not token:
        return
    user_id = read_token(token)
    row = None
    if user_id is not None:
        row = get_users_db().execute("SELECT * FROM users WHERE id = ?",
                                     (user_id,)).fetchone()
    if row is None:
        session.clear()
        return
    g.user = User.from_row(row)


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def check_csrf():
    """before_request: every state-changing request must carry the token."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    sent = request.form.get("csrf_token", "")
    expected = session.get("csrf", "")
    if not expected or not hmac.compare_digest(sent, expected):
        abort(400, description="Invalid or missing CSRF token.")


def set_security_headers(response):
    h = response.headers
    h["Content-Security-Policy"] = ("default-src 'self'; frame-ancestors 'none'; "
                                    "form-action 'self'; base-uri 'none'")
    h["X-Frame-Options"] = "DENY"
    h["X-Content-Type-Options"] = "nosniff"
    h["Referrer-Policy"] = "no-referrer"
    h["Cache-Control"] = "no-store"
    return response


# ---------------------------------------------------------------- decorators
def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.get("user") is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapper


def role_required(*roles):
    """Allow only users whose role (from users.db) is in roles."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(*args, **kwargs):
            if g.user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return decorator
