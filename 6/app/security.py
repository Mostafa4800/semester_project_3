"""Security building blocks, all without extra libraries beyond the brief's stack.

- password hashing (Werkzeug scrypt)
- JWT issue/verify (PyJWT, HS256) kept inside the signed Flask session cookie
- Fernet encryption of medical free text at rest (cryptography)
- CSRF tokens, login throttling, security headers
- login_required / role_required decorators
"""
import hmac
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from cryptography.fernet import Fernet, InvalidToken
from flask import abort, current_app, flash, g, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

# ---------------------------------------------------------------- passwords
PASSWORD_MIN, PASSWORD_MAX = 10, 128
_DUMMY_HASH = generate_password_hash("timing-equaliser", method="scrypt")


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="scrypt")


def check_password(stored_hash: str | None, password: str) -> bool:
    # Always run a hash check so unknown CPRs take as long as known ones.
    return check_password_hash(stored_hash or _DUMMY_HASH, password) and stored_hash is not None


def password_problem(password: str, confirm: str | None = None) -> str | None:
    if confirm is not None and not hmac.compare_digest(password, confirm):
        return "Passwords do not match."
    if not (PASSWORD_MIN <= len(password) <= PASSWORD_MAX):
        return f"Password must be {PASSWORD_MIN}-{PASSWORD_MAX} characters."
    if password.isdigit() or password.isalpha():
        return "Password must mix letters with digits or symbols."
    return None


# ---------------------------------------------------------------- JWT
def issue_jwt(user) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "tv": user.token_version,
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(minutes=current_app.config["JWT_EXPIRES_MINUTES"]),
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(payload, current_app.config["JWT_SECRET"],
                      algorithm=current_app.config["JWT_ALGORITHM"])


def decode_jwt(token: str) -> dict | None:
    try:
        return jwt.decode(
            token,
            current_app.config["JWT_SECRET"],
            algorithms=[current_app.config["JWT_ALGORITHM"]],  # pinned: no 'none'
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError:
        return None


# ---------------------------------------------------------------- encryption at rest
class Cipher:
    def __init__(self, key: str):
        try:
            self._f = Fernet(key.encode())
        except (ValueError, TypeError) as exc:
            raise RuntimeError(
                "DATA_ENCRYPTION_KEY is missing or invalid. Generate one with: "
                'python -c "from cryptography.fernet import Fernet; '
                'print(Fernet.generate_key().decode())"'
            ) from exc

    def enc(self, text: str | None) -> str | None:
        return None if text is None else self._f.encrypt(text.encode()).decode()

    def dec(self, token: str | None) -> str | None:
        if token is None:
            return None
        try:
            return self._f.decrypt(token.encode()).decode()
        except InvalidToken:
            return "[unreadable: wrong encryption key]"


def cipher() -> Cipher:
    return current_app.extensions["cipher"]


# ---------------------------------------------------------------- CSRF
def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def verify_csrf() -> None:
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, description="Your form expired. Please reload the page and try again.")


# ---------------------------------------------------------------- login throttling
class LoginThrottle:
    """In-memory failed-login counter per CPR and per IP (single process app)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._fails: dict[str, list[float]] = {}

    def _keys(self, cpr: str, ip: str):
        return (f"cpr:{cpr}", f"ip:{ip}")

    def locked(self, cpr: str, ip: str) -> bool:
        cfg = current_app.config
        window = cfg["LOGIN_LOCKOUT_MINUTES"] * 60
        limit = cfg["LOGIN_MAX_ATTEMPTS"]
        now = time.time()
        with self._lock:
            for key in self._keys(cpr, ip):
                hits = [t for t in self._fails.get(key, []) if now - t < window]
                self._fails[key] = hits
                # IP gets a larger budget so one office NAT is not locked out at once
                if len(hits) >= (limit if key.startswith("cpr:") else limit * 4):
                    return True
        return False

    def fail(self, cpr: str, ip: str) -> None:
        with self._lock:
            for key in self._keys(cpr, ip):
                self._fails.setdefault(key, []).append(time.time())

    def reset(self, cpr: str) -> None:
        with self._lock:
            self._fails.pop(f"cpr:{cpr}", None)


throttle = LoginThrottle()


# ---------------------------------------------------------------- headers
def apply_security_headers(resp):
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'none'; style-src 'self'; img-src 'self' data:; "
        "form-action 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    )
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    resp.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    if request.endpoint not in ("static", "main.robots"):
        # medical data must not be cached by browsers or proxies
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["Pragma"] = "no-cache"
    resp.headers.pop("Server", None)
    return resp


# ---------------------------------------------------------------- decorators
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            flash("Please log in to continue.", "info")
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


def client_ip() -> str:
    # No proxy in front (127.0.0.1); do not trust X-Forwarded-For.
    return request.remote_addr or "?"
