"""User account stored in users.db.

person_id points to persons.id in cpr_synthetic.db (cross-database link,
checked in code because SQLite cannot enforce it).
"""

ROLES = ("user", "doctor", "admin", "pharmacist")

USER_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS user (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    cpr           TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'user'
                  CHECK (role IN ('user', 'doctor', 'admin', 'pharmacist')),
    person_id     INTEGER NOT NULL UNIQUE,
    created_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

USER_COLUMNS = ("id", "cpr", "password_hash", "role", "person_id", "created_at")


class User(object):
    __slots__ = USER_COLUMNS

    def __init__(self, row):
        for col in USER_COLUMNS:
            setattr(self, col, row[col])

    @classmethod
    def from_row(cls, row):
        return cls(row) if row is not None else None
