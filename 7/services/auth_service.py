"""Registration, authentication, logout and first-admin bootstrap."""
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from models import Person, User
from security import check_password, hash_password

CPR_RE = re.compile(r"^\d{6}-\d{4}$")
MIN_PASSWORD = 10
MAX_PASSWORD = 128
MAX_FAILED = 5
LOCK_MINUTES = 15
GENERIC_LOGIN_ERROR = "Invalid CPR or password."
GENERIC_REGISTER_ERROR = "Registration is not possible for this CPR number."


class AuthError(Exception):
    pass


def valid_cpr(cpr: str) -> bool:
    return bool(CPR_RE.fullmatch(cpr or ""))


def password_problem(password: str, confirm: str | None = None) -> str | None:
    if confirm is not None and password != confirm:
        return "Passwords do not match."
    if not (MIN_PASSWORD <= len(password) <= MAX_PASSWORD):
        return f"Password must be {MIN_PASSWORD}-{MAX_PASSWORD} characters."
    if password.isdigit() or password.isalpha():
        return "Password must mix letters with digits or symbols."
    return None


def register(user_db: sqlite3.Connection, person_db: sqlite3.Connection,
             cpr: str, password: str, confirm: str) -> int:
    """Role 'user', linked to the persons record matching the CPR, only if that record is unlinked."""
    cpr = (cpr or "").strip()
    if not valid_cpr(cpr):
        raise AuthError("CPR must have the format DDMMYY-XXXX.")
    problem = password_problem(password, confirm)
    if problem:
        raise AuthError(problem)
    person = Person.get_by_cpr(person_db, cpr)
    # same message whether the CPR is unknown or already linked (limits enumeration)
    if person is None or User.get_by_person_id(user_db, person.id) or User.get_by_cpr(user_db, cpr):
        raise AuthError(GENERIC_REGISTER_ERROR)
    try:
        return User.create(user_db, cpr, hash_password(password), role="user", person_id=person.id)
    except sqlite3.IntegrityError:       # race: linked meanwhile
        raise AuthError(GENERIC_REGISTER_ERROR)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def authenticate(user_db: sqlite3.Connection, cpr: str, password: str) -> User:
    cpr = (cpr or "").strip()
    user = User.get_by_cpr(user_db, cpr) if valid_cpr(cpr) else None
    if user and user.locked_until and datetime.fromisoformat(user.locked_until) > _now():
        check_password(None, password)   # keep timing uniform
        raise AuthError(f"Too many failed attempts. Try again in up to {LOCK_MINUTES} minutes.")
    if not check_password(user.password_hash if user else None, password):
        if user:
            failed = user.failed_logins + 1
            locked = (_now() + timedelta(minutes=LOCK_MINUTES)).isoformat() if failed >= MAX_FAILED else None
            user_db.execute("UPDATE users SET failed_logins = ?, locked_until = ? WHERE id = ?",
                            (0 if locked else failed, locked, user.id))
            user_db.commit()
        raise AuthError(GENERIC_LOGIN_ERROR)
    user_db.execute("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = ?", (user.id,))
    user_db.commit()
    return user


def logout(user_db: sqlite3.Connection, user: User) -> None:
    """Revoke every JWT issued to this user."""
    user_db.execute("UPDATE users SET token_version = token_version + 1 WHERE id = ?", (user.id,))
    user_db.commit()


def ensure_admin(user_db: sqlite3.Connection, person_db: sqlite3.Connection,
                 admin_cpr: str, admin_password: str) -> str:
    """Create the first admin from env on first start. Never overwrites an existing account."""
    if user_db.execute("SELECT 1 FROM users WHERE role = 'admin' LIMIT 1").fetchone():
        return "admin exists"
    if not valid_cpr(admin_cpr) or password_problem(admin_password) or admin_password.startswith("change-me"):
        return "no admin created: set a valid ADMIN_CPR and ADMIN_PASSWORD in .env"
    if User.get_by_cpr(user_db, admin_cpr):
        return "no admin created: ADMIN_CPR is already used by another account"
    person = Person.get_by_cpr(person_db, admin_cpr)
    person_id = person.id if person and not User.get_by_person_id(user_db, person.id) else None
    User.create(user_db, admin_cpr, hash_password(admin_password), role="admin", person_id=person_id)
    return f"admin created for CPR {admin_cpr[:6]}-****"
