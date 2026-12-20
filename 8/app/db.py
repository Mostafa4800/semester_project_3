"""Database access.

cpr_synthetic.db: opened read-only through an SQLite URI (mode=ro). Never written, never created.
users.db:         opened read-write. All application tables live here.
"""
import os
import sqlite3
from urllib.parse import quote

from flask import current_app, g

USERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id      INTEGER NOT NULL UNIQUE,
    password_hash  TEXT    NOT NULL,
    role           TEXT    NOT NULL DEFAULT 'user'
                   CHECK (role IN ('user', 'doctor', 'pharmacist', 'admin')),
    failed_logins  INTEGER NOT NULL DEFAULT 0,
    locked_until   TEXT,
    created_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS stored_secrets (
    name   TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);
-- person_id columns refer to persons.id in cpr_synthetic.db (other file, so no FK possible).
CREATE TABLE IF NOT EXISTS guardian_links (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    guardian_user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    child_person_id   INTEGER NOT NULL,
    status            TEXT    NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active')),
    created_at        TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (guardian_user_id, child_person_id)
);
CREATE TABLE IF NOT EXISTS journal_entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id   INTEGER NOT NULL,
    kind        TEXT    NOT NULL CHECK (kind IN ('note', 'prescription')),
    title       TEXT    NOT NULL,
    body        TEXT    NOT NULL,
    created_by  INTEGER NOT NULL REFERENCES users(id),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_by  INTEGER REFERENCES users(id),
    updated_at  TEXT
);
CREATE INDEX IF NOT EXISTS ix_journal_person ON journal_entries(person_id);
CREATE TABLE IF NOT EXISTS doctor_notices (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id       INTEGER NOT NULL,
    sender_user_id  INTEGER NOT NULL REFERENCES users(id),
    message         TEXT    NOT NULL,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    handled_by      INTEGER REFERENCES users(id),
    handled_at      TEXT
);
CREATE INDEX IF NOT EXISTS ix_notice_person ON doctor_notices(person_id);
"""


def connect_ro(path):
    """Open an existing database read-only. Fails if the file does not exist."""
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Read-only database not found: {path}")
    uri = f"file:{quote(os.path.abspath(path))}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def connect_rw(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_ro():
    if "cpr_db" not in g:
        g.cpr_db = connect_ro(current_app.config["CPR_DB_PATH"])
    return g.cpr_db


def get_rw():
    if "users_db" not in g:
        g.users_db = connect_rw(current_app.config["USERS_DB_PATH"])
    return g.users_db


def close_dbs(_exc=None):
    for key in ("cpr_db", "users_db"):
        conn = g.pop(key, None)
        if conn is not None:
            conn.close()


def init_users_db(path):
    """Create application tables in users.db only."""
    conn = connect_rw(path)
    try:
        conn.executescript(USERS_SCHEMA)
        conn.commit()
    finally:
        conn.close()
