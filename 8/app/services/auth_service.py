"""Registration, login (with lockout) and first-admin creation."""
import sqlite3
from datetime import datetime, timedelta, timezone

from app.db import connect_ro, connect_rw, get_rw
from app.models import Person, User
from app.services import person_service
from app.services.security import burn_password_check, check_password, hash_password

MIN_PASSWORD = 8
MAX_PASSWORD = 128
MAX_FAILED = 5
LOCK_MINUTES = 15
LOGIN_FAILED_MSG = "Invalid CPR or password."


class AuthError(Exception):
    pass


def password_problem(password: str, confirm: str | None = None):
    if confirm is not None and password != confirm:
        return "Passwords do not match."
    if len(password) < MIN_PASSWORD:
        return f"Password must be at least {MIN_PASSWORD} characters."
    if len(password) > MAX_PASSWORD:
        return f"Password must be at most {MAX_PASSWORD} characters."
    if password.isdigit() or password.isalpha():
        return "Password must mix letters with digits or symbols."
    return None


def register(cpr: str, password: str, confirm: str) -> User:
    cpr = (cpr or "").strip()
    if not person_service.valid_cpr_format(cpr):
        raise AuthError("CPR must look like DDMMYY-XXXX.")
    problem = password_problem(password or "", confirm or "")
    if problem:
        raise AuthError(problem)
    person = person_service.find_by_cpr(cpr)
    conn = get_rw()
    # Same message whether the CPR is unknown or already taken: don't reveal which CPRs exist.
    if person is None or User.by_person_id(conn, person.id) is not None:
        raise AuthError("Registration is not possible for this CPR.")
    try:
        return User.create(conn, person.id, hash_password(password), role="user")
    except sqlite3.IntegrityError:
        raise AuthError("Registration is not possible for this CPR.")


def _now():
    return datetime.now(timezone.utc)


def login(cpr: str, password: str) -> User:
    cpr = (cpr or "").strip()
    password = password or ""
    person = person_service.find_by_cpr(cpr)
    conn = get_rw()
    user = User.by_person_id(conn, person.id) if person else None
    if user is None:
        burn_password_check(password)
        raise AuthError(LOGIN_FAILED_MSG)

    if user.locked_until and datetime.fromisoformat(user.locked_until) > _now():
        burn_password_check(password)
        raise AuthError("Too many failed attempts. Try again later.")

    if not check_password(user.password_hash, password):
        failed = user.failed_logins + 1
        locked = (_now() + timedelta(minutes=LOCK_MINUTES)).isoformat() if failed >= MAX_FAILED else None
        conn.execute("UPDATE users SET failed_logins = ?, locked_until = ? WHERE id = ?",
                     (0 if locked else failed, locked, user.id))
        conn.commit()
        raise AuthError(LOGIN_FAILED_MSG)

    conn.execute("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = ?", (user.id,))
    conn.commit()
    return user


def bootstrap_admin(config) -> None:
    """Create the first admin from .env if no admin exists yet. Runs at startup."""
    conn = connect_rw(config["USERS_DB_PATH"])
    try:
        if conn.execute("SELECT 1 FROM users WHERE role = 'admin' LIMIT 1").fetchone():
            return
        cpr, password = config.get("ADMIN_CPR", ""), config.get("ADMIN_PASSWORD", "")
        if not cpr or not password or password == "change-me":
            print("No admin exists. Set ADMIN_CPR and ADMIN_PASSWORD in .env to create one.")
            return
        problem = password_problem(password)
        if problem:
            print(f"Admin not created: {problem}")
            return
        ro = connect_ro(config["CPR_DB_PATH"])
        try:
            person = Person.by_cpr(ro, cpr) if person_service.valid_cpr_format(cpr) else None
        finally:
            ro.close()
        if person is None:
            print("Admin not created: ADMIN_CPR does not exist in cpr_synthetic.db.")
            return
        if User.by_person_id(conn, person.id) is not None:
            print("Admin not created: ADMIN_CPR already has an account.")
            return
        User.create(conn, person.id, hash_password(password), role="admin")
        print("First admin account created.")
    finally:
        conn.close()
