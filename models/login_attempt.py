"""Failed-login counter per entered CPR, stored in users.db."""

LOGIN_ATTEMPT_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS login_attempt (
    cpr          TEXT    PRIMARY KEY,
    failures     INTEGER NOT NULL DEFAULT 0,
    locked_until TEXT
);
"""
