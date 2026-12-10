"""Models.

users.db (read-write): User, StoredSecret. Tables are created only here.
cpr_synthetic.db (read-only): Person is a mapping of the existing `persons`
table. No CREATE statement for it exists anywhere in this project.
"""
from dataclasses import dataclass
from typing import Optional

ROLES = ("user", "doctor", "admin", "pharmacist")

USERS_DB_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    cpr           TEXT NOT NULL UNIQUE
                  CHECK (cpr GLOB '[0-9][0-9][0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9]'),
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'user'
                  CHECK (role IN ('user', 'doctor', 'admin', 'pharmacist')),
    person_id     INTEGER NOT NULL UNIQUE,  -- cpr_synthetic.persons.id
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS stored_secrets (
    name       TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


@dataclass(frozen=True)
class User:
    id: int
    cpr: str
    password_hash: str
    role: str
    person_id: int
    created_at: str

    @classmethod
    def from_row(cls, row) -> Optional["User"]:
        if row is None:
            return None
        return cls(row["id"], row["cpr"], row["password_hash"], row["role"],
                   row["person_id"], row["created_at"])


@dataclass(frozen=True)
class StoredSecret:
    name: str
    value: str
    created_at: str

    @classmethod
    def from_row(cls, row) -> Optional["StoredSecret"]:
        if row is None:
            return None
        return cls(row["name"], row["value"], row["created_at"])


# Read-only mapping of cpr_synthetic.db -> persons (schema given in the brief).
PERSON_COLUMNS = ("id", "cpr", "birth_date", "gender", "first_name", "last_name",
                  "street", "postal_code", "city")


@dataclass(frozen=True)
class Person:
    id: int
    cpr: str
    birth_date: str
    gender: str
    first_name: str
    last_name: str
    street: str
    postal_code: str
    city: str

    @classmethod
    def from_row(cls, row) -> Optional["Person"]:
        if row is None:
            return None
        return cls(*(row[c] for c in PERSON_COLUMNS))
