"""Authentication logic: Argon2 hashing, registration, login, admin bootstrap."""
import secrets
from typing import List, Optional

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.database import CprSession, UsersSession
from app.models import CprRecord, User
from app.schemas import LoginIn, RegisterIn

_hasher = PasswordHasher()

ROLE_ADMIN = "admin"
ROLE_USER = "user"
_LINK_ATTEMPTS = 3


class RegistrationError(Exception):
    """Raised when a registration cannot be completed."""


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def get_user(user_id: int) -> Optional[User]:
    return UsersSession.query(User).get(user_id)


def _pick_unlinked_cpr() -> Optional[str]:
    linked = {
        row[0]
        for row in UsersSession.query(User.linked_cpr)
        .filter(User.linked_cpr.isnot(None))
        .all()
    }
    # Among len(linked) + 1 distinct random records at least one is unlinked,
    # unless every record is already linked.
    candidates: List[str] = [
        row[0]
        for row in CprSession.query(CprRecord.cpr)
        .order_by(func.random())
        .limit(len(linked) + 1)
        .all()
    ]
    for cpr in candidates:
        if cpr not in linked:
            return cpr
    return None


def register_user(data: RegisterIn) -> User:
    if UsersSession.query(User).filter(User.username == data.username).first():
        raise RegistrationError("Username is already taken.")

    password_hash = hash_password(data.password)
    for _ in range(_LINK_ATTEMPTS):
        cpr = _pick_unlinked_cpr()
        if cpr is None:
            raise RegistrationError("Registration is not available right now.")
        # Role is always set here on the server, never taken from the client.
        user = User(
            username=data.username,
            password_hash=password_hash,
            role=ROLE_USER,
            linked_cpr=cpr,
        )
        UsersSession.add(user)
        try:
            UsersSession.commit()
            return user
        except IntegrityError:
            UsersSession.rollback()
            if UsersSession.query(User).filter(User.username == data.username).first():
                raise RegistrationError("Username is already taken.")
            # Record was linked by a concurrent registration: pick another.
    raise RegistrationError("Registration is not available right now.")


def authenticate(data: LoginIn) -> Optional[User]:
    user = UsersSession.query(User).filter(User.username == data.username).first()
    if user is None or not verify_password(user.password_hash, data.password):
        return None
    return user


def ensure_admin(username: str, password: Optional[str]) -> None:
    """Create the single admin account on first startup (no linked record)."""
    if UsersSession.query(User).filter(User.role == ROLE_ADMIN).first():
        return
    if UsersSession.query(User).filter(User.username == username).first():
        raise RuntimeError("Cannot create admin: username '{}' is taken.".format(username))

    generated = password is None
    if password is None:
        password = secrets.token_urlsafe(16)

    UsersSession.add(
        User(
            username=username,
            password_hash=hash_password(password),
            role=ROLE_ADMIN,
            linked_cpr=None,
        )
    )
    UsersSession.commit()

    if generated:
        print("Admin created -> username: {}  password: {}".format(username, password))
    else:
        print("Admin created -> username: {}  (password from ADMIN_PASSWORD)".format(username))
