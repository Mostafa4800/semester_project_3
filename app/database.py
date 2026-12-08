"""Database engines and sessions.

cpr_synthetic.db is opened read-only via SQLite URI mode=ro.
users.db is read-write and is the only database where tables are created.
"""
import os
import sqlite3
from typing import Optional

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import scoped_session, sessionmaker

from app.models import UsersBase

CprSession = scoped_session(sessionmaker(autoflush=False))
UsersSession = scoped_session(sessionmaker(autoflush=False))

_cpr_engine: Optional[Engine] = None
_users_engine: Optional[Engine] = None


def _cpr_connect(path: str) -> sqlite3.Connection:
    uri = "file:{}?mode=ro".format(path)
    return sqlite3.connect(uri, uri=True, check_same_thread=False)


def init_databases(cpr_db_path: str, users_db_path: str) -> None:
    global _cpr_engine, _users_engine

    if not os.path.isfile(cpr_db_path):
        raise RuntimeError("Missing read-only database: {}".format(cpr_db_path))

    _cpr_engine = create_engine(
        "sqlite://", creator=lambda: _cpr_connect(cpr_db_path)
    )
    _users_engine = create_engine(
        "sqlite:///{}".format(users_db_path),
        connect_args={"check_same_thread": False},
    )

    CprSession.configure(bind=_cpr_engine)
    UsersSession.configure(bind=_users_engine)

    # Tables are created ONLY in users.db. Never call create_all on CprBase.
    UsersBase.metadata.create_all(bind=_users_engine)


def remove_sessions(exception: Optional[BaseException] = None) -> None:
    CprSession.remove()
    UsersSession.remove()
