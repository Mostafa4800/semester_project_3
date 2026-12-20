"""Models.

users.db (read-write): User, StoredSecret, GuardianLink, JournalEntry,
DoctorNotice. Tables are created only here.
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

CREATE TABLE IF NOT EXISTS guardian_links (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    guardian_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    child_person_id  INTEGER NOT NULL,  -- cpr_synthetic.persons.id
    created_at       TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (guardian_user_id, child_person_id)
);

CREATE TABLE IF NOT EXISTS journal_entries (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id      INTEGER NOT NULL,  -- patient, cpr_synthetic.persons.id
    doctor_user_id INTEGER NOT NULL REFERENCES users(id),
    kind           TEXT NOT NULL CHECK (kind IN ('note', 'prescription')),
    title          TEXT NOT NULL,
    body           TEXT NOT NULL DEFAULT '',
    drug           TEXT,
    dosage         TEXT,
    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at     TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_journal_person ON journal_entries(person_id);

CREATE TABLE IF NOT EXISTS doctor_notices (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id  INTEGER NOT NULL,  -- patient, cpr_synthetic.persons.id
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject    TEXT NOT NULL,
    message    TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_notice_person ON doctor_notices(person_id);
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


@dataclass(frozen=True)
class GuardianLink:
    id: int
    guardian_user_id: int
    child_person_id: int
    created_at: str

    @classmethod
    def from_row(cls, row) -> Optional["GuardianLink"]:
        if row is None:
            return None
        return cls(row["id"], row["guardian_user_id"], row["child_person_id"],
                   row["created_at"])


@dataclass(frozen=True)
class JournalEntry:
    id: int
    person_id: int
    doctor_user_id: int
    kind: str
    title: str
    body: str
    drug: Optional[str]
    dosage: Optional[str]
    created_at: str
    updated_at: str

    @classmethod
    def from_row(cls, row) -> Optional["JournalEntry"]:
        if row is None:
            return None
        return cls(row["id"], row["person_id"], row["doctor_user_id"], row["kind"],
                   row["title"], row["body"], row["drug"], row["dosage"],
                   row["created_at"], row["updated_at"])


@dataclass(frozen=True)
class DoctorNotice:
    id: int
    person_id: int
    user_id: int
    subject: str
    message: str
    created_at: str

    @classmethod
    def from_row(cls, row) -> Optional["DoctorNotice"]:
        if row is None:
            return None
        return cls(row["id"], row["person_id"], row["user_id"], row["subject"],
                   row["message"], row["created_at"])
