"""Database connections.

cpr_synthetic.db: opened READ-ONLY via SQLite URI mode=ro. Never written,
never has tables created in it.
users.db: read-write, the only place tables are created.
"""
import sqlite3
from urllib.request import pathname2url

from flask import current_app, g

from models.login_attempt import LOGIN_ATTEMPT_TABLE_SQL
from models.user import USER_TABLE_SQL


def connect_cpr_readonly(path):
    uri = "file:{}?mode=ro".format(pathname2url(path))
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def connect_users(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_cpr_db():
    if "cpr_db" not in g:
        g.cpr_db = connect_cpr_readonly(current_app.config["CPR_DB_PATH"])
    return g.cpr_db


def get_users_db():
    if "users_db" not in g:
        g.users_db = connect_users(current_app.config["USERS_DB_PATH"])
    return g.users_db


def close_dbs(exc=None):
    for name in ("cpr_db", "users_db"):
        conn = g.pop(name, None)
        if conn is not None:
            conn.close()


def init_users_db(path):
    """Create app tables in users.db only."""
    conn = connect_users(path)
    try:
        conn.executescript(USER_TABLE_SQL)
        conn.executescript(LOGIN_ATTEMPT_TABLE_SQL)
        conn.commit()
    finally:
        conn.close()


def check_cpr_db(path):
    """Open cpr_synthetic.db read-only and return the persons row count."""
    conn = connect_cpr_readonly(path)
    try:
        return conn.execute("SELECT COUNT(*) FROM persons").fetchone()[0]
    finally:
        conn.close()
