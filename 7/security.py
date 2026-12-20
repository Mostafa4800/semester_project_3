"""Security primitives: password hashing, JWT, CSRF, current-user loading, access decorators."""
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import abort, current_app, flash, g, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_user_db
from models import User

HASH_METHOD = "pbkdf2:sha256:600000"
# Used when the CPR has no account, so a login takes the same time either way (no account enumeration).
_DUMMY_HASH = generate_password_hash("timing-equaliser", method=HASH_METHOD)


# ------------------------------------------------------------------ passwords
def hash_password(password: str) -> str:
    return generate_password_hash(password, method=HASH_METHOD)


def check_password(password_hash: str | None, password: str) -> bool:
    if not password_hash:
        check_password_hash(_DUMMY_HASH, password)
        return False
    return check_password_hash(password_hash, password)


# ------------------------------------------------------------------ JWT
def issue_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "ver": user.token_version,
        "iat": now,
        "exp": now + timedelta(minutes=current_app.config["JWT_EXP_MINUTES"]),
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(payload, current_app.config["JWT_SECRET"], algorithm=current_app.config["JWT_ALGORITHM"])


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(
            token,
            current_app.config["JWT_SECRET"],
            algorithms=[current_app.config["JWT_ALGORITHM"]],  # never trust the header's alg
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError:
        return None


def start_session(user: User) -> None:
    session.clear()                      # new session on login: prevents session fixation
    session.permanent = True
    session["jwt"] = issue_token(user)
    session["csrf"] = secrets.token_urlsafe(32)


def load_current_user() -> None:
    """before_request: g.user is set only if the JWT is valid AND matches the DB."""
    g.user = None
    token = session.get("jwt")
    if not token:
        return
    claims = decode_token(token)
    user = User.get_by_id(get_user_db(), int(claims["sub"])) if claims and claims["sub"].isdigit() else None
    if user is None or claims.get("ver") != user.token_version:
        session.clear()                  # expired, revoked or tampered token
        return
    g.user = user                        # role comes from the DB row, not from the token


# ------------------------------------------------------------------ CSRF (no extra library)
def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def verify_csrf() -> None:
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, description="Invalid or missing CSRF token. Reload the page and try again.")


# ------------------------------------------------------------------ decorators
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            flash("Please log in to continue.", "error")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles: str):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator
