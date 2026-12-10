"""Registration, login checks, login throttling and first-admin creation."""
import re
import secrets
import sqlite3
import threading
import time

from ..db import get_users_db
from ..models import User
from ..security import check_password, hash_password, needs_rehash
from . import person_service

CPR_RE = re.compile(r"^\d{6}-\d{4}$")
MIN_PASSWORD, MAX_PASSWORD = 10, 128

GENERIC_REGISTER_ERROR = "Registration is not possible for this CPR."
GENERIC_LOGIN_ERROR = "Invalid CPR or password."


def valid_cpr(cpr):
    return bool(CPR_RE.match(cpr or ""))


def password_problem(password, confirm):
    if len(password) < MIN_PASSWORD:
        return f"Password must be at least {MIN_PASSWORD} characters."
    if len(password) > MAX_PASSWORD:
        return f"Password must be at most {MAX_PASSWORD} characters."
    if password != confirm:
        return "Passwords do not match."
    return None


# ---------------------------------------------------------------- register
def register_user(cpr, password, confirm):
    """Role 'user', linked to the person with that CPR if it has no account.
    Returns an error message or None. Errors do not reveal whether a CPR exists."""
    cpr = (cpr or "").strip()
    if not valid_cpr(cpr):
        return "CPR must look like DDMMYY-NNNN."
    problem = password_problem(password or "", confirm or "")
    if problem:
        return problem
    person = person_service.get_by_cpr(cpr)
    if person is None or person_service.is_linked(person.id):
        hash_password(password)  # same cost either way
        return GENERIC_REGISTER_ERROR
    db = get_users_db()
    try:
        db.execute("INSERT INTO users (cpr, password_hash, role, person_id) "
                   "VALUES (?, ?, 'user', ?)", (cpr, hash_password(password), person.id))
        db.commit()
    except sqlite3.IntegrityError:
        return GENERIC_REGISTER_ERROR
    return None


# ---------------------------------------------------------------- login
class LoginThrottle:
    """In-memory failed-attempt counter per key (CPR + IP). Single process only."""

    def __init__(self):
        self._fails = {}
        self._lock = threading.Lock()

    def _recent(self, key, window):
        now = time.monotonic()
        stamps = [t for t in self._fails.get(key, []) if now - t < window]
        self._fails[key] = stamps
        return stamps

    def blocked(self, key, max_attempts, window):
        with self._lock:
            return len(self._recent(key, window)) >= max_attempts

    def fail(self, key, window):
        with self._lock:
            self._recent(key, window).append(time.monotonic())

    def reset(self, key):
        with self._lock:
            self._fails.pop(key, None)


throttle = LoginThrottle()


def authenticate(cpr, password, ip, max_attempts, window):
    """Return (User, None) on success or (None, error message)."""
    cpr = (cpr or "").strip()
    key = (cpr, ip)
    if throttle.blocked(key, max_attempts, window):
        return None, "Too many failed attempts. Try again later."
    row = None
    if valid_cpr(cpr) and len(password or "") <= MAX_PASSWORD:
        row = get_users_db().execute("SELECT * FROM users WHERE cpr = ?",
                                     (cpr,)).fetchone()
    user = User.from_row(row)
    if not check_password(user.password_hash if user else None, password or ""):
        throttle.fail(key, window)
        return None, GENERIC_LOGIN_ERROR
    throttle.reset(key)
    if needs_rehash(user.password_hash):
        db = get_users_db()
        db.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                   (hash_password(password), user.id))
        db.commit()
    return user, None


# ---------------------------------------------------------------- first admin
def ensure_admin(admin_cpr, admin_password):
    """Create the first admin if none exists, linked to a random unlinked person.
    Returns a short status message for the console."""
    db = get_users_db()
    if db.execute("SELECT 1 FROM users WHERE role = 'admin'").fetchone():
        return "Admin exists."
    if not valid_cpr(admin_cpr):
        return "No admin created: ADMIN_CPR missing or not DDMMYY-NNNN."
    if admin_password in ("", "change-me-to-a-long-password") or \
            password_problem(admin_password, admin_password):
        return (f"No admin created: set ADMIN_PASSWORD (min {MIN_PASSWORD} chars, "
                "not the example value).")
    if db.execute("SELECT 1 FROM users WHERE cpr = ?", (admin_cpr,)).fetchone():
        return "No admin created: ADMIN_CPR is already used by another account."
    free = person_service.unlinked_person_ids()
    if not free:
        return "No admin created: no unlinked person record left."
    db.execute("INSERT INTO users (cpr, password_hash, role, person_id) "
               "VALUES (?, ?, 'admin', ?)",
               (admin_cpr, hash_password(admin_password), secrets.choice(free)))
    db.commit()
    return "Admin created."
