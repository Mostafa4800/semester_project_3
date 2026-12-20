"""Database access.

* cpr_synthetic.db -> opened READ-ONLY (SQLite URI mode=ro + PRAGMA query_only).
  We never create, alter, insert, update or delete anything in it.
* users.db         -> read-write, owned by this app. All app tables live here.
"""
import sqlite3
from pathlib import Path
from urllib.parse import quote

from flask import current_app, g

USERS_SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    cpr            TEXT    NOT NULL UNIQUE,
    password_hash  TEXT    NOT NULL,
    role           TEXT    NOT NULL DEFAULT 'user'
                   CHECK (role IN ('user', 'doctor', 'pharmacist', 'admin')),
    person_id      INTEGER UNIQUE,            -- persons.id in cpr_synthetic.db (no cross-db FK)
    is_active      INTEGER NOT NULL DEFAULT 1,
    token_version  INTEGER NOT NULL DEFAULT 0, -- bumped on logout/role change -> old JWTs die
    created_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS stored_secrets (
    name        TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS guardian_links (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    guardian_user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    ward_person_id    INTEGER NOT NULL,
    status            TEXT    NOT NULL CHECK (status IN ('pending', 'active')),
    created_at        TEXT    NOT NULL DEFAULT (datetime('now')),
    approved_at       TEXT,
    UNIQUE (guardian_user_id, ward_person_id)
);

CREATE TABLE IF NOT EXISTS journal_entries (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id       INTEGER NOT NULL,
    entry_type      TEXT    NOT NULL CHECK (entry_type IN ('note', 'prescription')),
    title_enc       TEXT    NOT NULL,
    body_enc        TEXT    NOT NULL,
    drug_enc        TEXT,
    dosage_enc      TEXT,
    author_user_id  INTEGER NOT NULL REFERENCES users(id),
    updated_by      INTEGER REFERENCES users(id),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_journal_person ON journal_entries(person_id);

CREATE TABLE IF NOT EXISTS doctor_notices (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id       INTEGER NOT NULL,
    author_user_id  INTEGER NOT NULL REFERENCES users(id),
    subject_enc     TEXT    NOT NULL,
    message_enc     TEXT    NOT NULL,
    status          TEXT    NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'handled')),
    handled_by      INTEGER REFERENCES users(id),
    handled_at      TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_notice_person ON doctor_notices(person_id);

CREATE TABLE IF NOT EXISTS audit_log (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id           INTEGER,
    action            TEXT NOT NULL,
    target_person_id  INTEGER,
    detail            TEXT,
    ip                TEXT,
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def _open_cpr_readonly(path: str) -> sqlite3.Connection:
    if not Path(path).is_file():
        raise FileNotFoundError(
            f"cpr_synthetic.db not found at {path}. Place the provided database there "
            "(or set CPR_DB_PATH). This app never creates it."
        )
    uri = f"file:{quote(path)}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")  # second guard against writes
    return conn


def _open_users(path: str) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_cpr_db() -> sqlite3.Connection:
    if "cpr_db" not in g:
        g.cpr_db = _open_cpr_readonly(current_app.config["CPR_DB_PATH"])
    return g.cpr_db


def get_users_db() -> sqlite3.Connection:
    if "users_db" not in g:
        g.users_db = _open_users(current_app.config["USERS_DB_PATH"])
    return g.users_db


def close_dbs(_exc=None) -> None:
    for key in ("cpr_db", "users_db"):
        conn = g.pop(key, None)
        if conn is not None:
            conn.close()


def init_users_db(path: str) -> None:
    """Create tables ONLY in users.db. Never touches cpr_synthetic.db."""
    conn = _open_users(path)
    try:
        conn.executescript(USERS_SCHEMA)
        conn.commit()
    finally:
        conn.close()


def check_cpr_db(path: str) -> int:
    """Open read-only and verify the persons table exists. Returns row count."""
    conn = _open_cpr_readonly(path)
    try:
        return conn.execute("SELECT COUNT(*) FROM persons").fetchone()[0]
    finally:
        conn.close()


def init_app(app) -> None:
    app.teardown_appcontext(close_dbs)
