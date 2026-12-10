"""Database connections.

cpr_synthetic.db: opened read-only via SQLite URI (mode=ro) + PRAGMA query_only.
users.db: read-write; the only database where tables are created.
"""
import os
import secrets
import sqlite3

from flask import current_app, g

from .models import USERS_DB_SCHEMA, StoredSecret


def _connect_cpr_ro(path):
    if not path.is_file():
        raise FileNotFoundError(
            f"cpr_synthetic.db not found at {path}. Place the provided file there "
            "(the app never creates it).")
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def _connect_users(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_cpr_db():
    if "cpr_db" not in g:
        g.cpr_db = _connect_cpr_ro(current_app.config["CPR_DB_PATH"])
    return g.cpr_db


def get_users_db():
    if "users_db" not in g:
        g.users_db = _connect_users(current_app.config["USERS_DB_PATH"])
    return g.users_db


def close_dbs(_exc=None):
    for key in ("cpr_db", "users_db"):
        conn = g.pop(key, None)
        if conn is not None:
            conn.close()


def init_users_db(path):
    """Create users.db and its tables. Never touches cpr_synthetic.db."""
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    conn = _connect_users(path)
    try:
        conn.executescript(USERS_DB_SCHEMA)
        conn.commit()
    finally:
        conn.close()
    if is_new:
        os.chmod(path, 0o600)  # holds password hashes and stored secrets


def check_cpr_db(path):
    """Fail fast at startup if the provided database is missing or wrong."""
    conn = _connect_cpr_ro(path)
    try:
        conn.execute("SELECT id FROM persons LIMIT 1").fetchall()
    finally:
        conn.close()


def get_or_create_secret(path, name):
    """Return a stored secret from users.db, generating it on first use."""
    conn = _connect_users(path)
    try:
        row = conn.execute("SELECT name, value, created_at FROM stored_secrets "
                           "WHERE name = ?", (name,)).fetchone()
        if row is None:
            conn.execute("INSERT INTO stored_secrets (name, value) VALUES (?, ?)",
                         (name, secrets.token_urlsafe(64)))
            conn.commit()
            row = conn.execute("SELECT name, value, created_at FROM stored_secrets "
                               "WHERE name = ?", (name,)).fetchone()
        return StoredSecret.from_row(row).value
    finally:
        conn.close()
