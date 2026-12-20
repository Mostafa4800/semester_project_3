"""Database connections.

cpr_synthetic.db : opened READ-ONLY via SQLite URI mode=ro + PRAGMA query_only.
                   Never created, never migrated, never written.
users.db         : read-write; the only place tables are created.
"""
import os
import sqlite3
from urllib.parse import quote

from flask import current_app, g

from models import USERS_SCHEMA


def _person_uri(path: str) -> str:
    return "file:" + quote(os.path.abspath(path)) + "?mode=ro"


def open_person_db(path: str) -> sqlite3.Connection:
    if not os.path.isfile(path):
        # mode=ro never creates a file, but fail with a clear message instead of a sqlite error
        raise RuntimeError(f"cpr_synthetic.db not found at {path}; place the provided database there")
    conn = sqlite3.connect(_person_uri(path), uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def open_user_db(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_person_db() -> sqlite3.Connection:
    if "person_db" not in g:
        g.person_db = open_person_db(current_app.config["CPR_DB_PATH"])
    return g.person_db


def get_user_db() -> sqlite3.Connection:
    if "user_db" not in g:
        g.user_db = open_user_db(current_app.config["USERS_DB_PATH"])
    return g.user_db


def close_dbs(_exc=None) -> None:
    for key in ("person_db", "user_db"):
        conn = g.pop(key, None)
        if conn is not None:
            conn.close()


def init_users_db(path: str) -> None:
    """Create tables in users.db only. cpr_synthetic.db is never passed here."""
    conn = open_user_db(path)
    try:
        conn.executescript(USERS_SCHEMA)
        conn.commit()
    finally:
        conn.close()


def check_person_db(path: str) -> int:
    """Verify the existing persons table is readable; returns row count."""
    conn = open_person_db(path)
    try:
        return conn.execute("SELECT COUNT(*) FROM persons").fetchone()[0]
    finally:
        conn.close()
