"""Models.

Person : read-only mapping of the existing `persons` table in cpr_synthetic.db.
         Only SELECT statements exist for it.
User   : account in users.db (links to persons.id, no personal data copied).
All SQL is parameterised.
"""
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional

USERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    cpr            TEXT    NOT NULL UNIQUE
                   CHECK (cpr GLOB '[0-9][0-9][0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9]'),
    person_id      INTEGER UNIQUE,
    password_hash  TEXT    NOT NULL,
    role           TEXT    NOT NULL DEFAULT 'user'
                   CHECK (role IN ('user', 'doctor', 'pharmacist', 'admin')),
    token_version  INTEGER NOT NULL DEFAULT 0,
    failed_logins  INTEGER NOT NULL DEFAULT 0,
    locked_until   TEXT,
    created_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- status: active   = minor child at the guardian's address (valid while the child is under 18)
--         approved = the person approved the link themself
--         pending  = waiting for the person's approval
CREATE TABLE IF NOT EXISTS guardian_links (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    guardian_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    child_person_id  INTEGER NOT NULL,
    status           TEXT    NOT NULL CHECK (status IN ('active', 'approved', 'pending')),
    created_at       TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (guardian_user_id, child_person_id)
);

CREATE TABLE IF NOT EXISTS journal_entries (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id      INTEGER NOT NULL,
    doctor_user_id INTEGER NOT NULL REFERENCES users(id),
    title          TEXT    NOT NULL,
    body           TEXT    NOT NULL,
    created_at     TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS prescriptions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id      INTEGER NOT NULL,
    doctor_user_id INTEGER NOT NULL REFERENCES users(id),
    drug           TEXT    NOT NULL,
    dosage         TEXT    NOT NULL,
    instructions   TEXT    NOT NULL DEFAULT '',
    active         INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at     TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS doctor_notices (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id      INTEGER NOT NULL,
    sender_user_id INTEGER NOT NULL REFERENCES users(id),
    subject        TEXT    NOT NULL,
    message        TEXT    NOT NULL,
    status         TEXT    NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'read')),
    created_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS audit_log (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_user_id    INTEGER NOT NULL,
    action           TEXT    NOT NULL,
    target_person_id INTEGER,
    at               TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS ix_journal_person      ON journal_entries(person_id);
CREATE INDEX IF NOT EXISTS ix_prescription_person ON prescriptions(person_id);
CREATE INDEX IF NOT EXISTS ix_notice_person       ON doctor_notices(person_id);
CREATE INDEX IF NOT EXISTS ix_link_child          ON guardian_links(child_person_id);
"""


# ---------------------------------------------------------------- Person (read-only)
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

    _COLUMNS = "id, cpr, birth_date, gender, first_name, last_name, street, postal_code, city"

    @classmethod
    def _from_row(cls, row) -> Optional["Person"]:
        return cls(**dict(row)) if row else None

    @classmethod
    def get_by_id(cls, conn: sqlite3.Connection, person_id: int) -> Optional["Person"]:
        row = conn.execute(f"SELECT {cls._COLUMNS} FROM persons WHERE id = ?", (person_id,)).fetchone()
        return cls._from_row(row)

    @classmethod
    def get_by_cpr(cls, conn: sqlite3.Connection, cpr: str) -> Optional["Person"]:
        row = conn.execute(f"SELECT {cls._COLUMNS} FROM persons WHERE cpr = ?", (cpr,)).fetchone()
        return cls._from_row(row)

    @classmethod
    def get_many(cls, conn: sqlite3.Connection, ids: list[int]) -> dict[int, "Person"]:
        if not ids:
            return {}
        marks = ",".join("?" for _ in ids)
        rows = conn.execute(f"SELECT {cls._COLUMNS} FROM persons WHERE id IN ({marks})", list(ids))
        return {r["id"]: cls(**dict(r)) for r in rows}

    @classmethod
    def list_all(cls, conn: sqlite3.Connection) -> list["Person"]:
        rows = conn.execute(f"SELECT {cls._COLUMNS} FROM persons ORDER BY last_name, first_name")
        return [cls(**dict(r)) for r in rows]

    @classmethod
    def count(cls, conn: sqlite3.Connection) -> int:
        return conn.execute("SELECT COUNT(*) FROM persons").fetchone()[0]

    @classmethod
    def page(cls, conn: sqlite3.Connection, limit: int, offset: int) -> list["Person"]:
        rows = conn.execute(f"SELECT {cls._COLUMNS} FROM persons ORDER BY id LIMIT ? OFFSET ?", (limit, offset))
        return [cls(**dict(r)) for r in rows]

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    @property
    def age(self) -> int | None:
        """Age in whole years from birth_date (ISO or DD-MM-YYYY); None if it cannot be parsed."""
        born = None
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y%m%d"):
            try:
                born = datetime.strptime(self.birth_date.strip()[:10], fmt).date()
                break
            except ValueError:
                continue
        if born is None:
            return None
        today = date.today()
        return today.year - born.year - ((today.month, today.day) < (born.month, born.day))

    @property
    def is_minor(self) -> bool:
        return self.age is not None and self.age < 18


# ---------------------------------------------------------------- User (users.db)
@dataclass
class User:
    id: int
    cpr: str
    person_id: Optional[int]
    password_hash: str
    role: str
    token_version: int
    failed_logins: int
    locked_until: Optional[str]
    created_at: str

    @classmethod
    def _from_row(cls, row) -> Optional["User"]:
        return cls(**dict(row)) if row else None

    @classmethod
    def get_by_id(cls, conn: sqlite3.Connection, user_id: int) -> Optional["User"]:
        return cls._from_row(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())

    @classmethod
    def get_by_cpr(cls, conn: sqlite3.Connection, cpr: str) -> Optional["User"]:
        return cls._from_row(conn.execute("SELECT * FROM users WHERE cpr = ?", (cpr,)).fetchone())

    @classmethod
    def get_by_person_id(cls, conn: sqlite3.Connection, person_id: int) -> Optional["User"]:
        return cls._from_row(conn.execute("SELECT * FROM users WHERE person_id = ?", (person_id,)).fetchone())

    @classmethod
    def create(cls, conn: sqlite3.Connection, cpr: str, password_hash: str,
               role: str = "user", person_id: Optional[int] = None) -> int:
        cur = conn.execute(
            "INSERT INTO users (cpr, person_id, password_hash, role) VALUES (?, ?, ?, ?)",
            (cpr, person_id, password_hash, role),
        )
        conn.commit()
        return cur.lastrowid

    @classmethod
    def all(cls, conn: sqlite3.Connection) -> list["User"]:
        return [cls(**dict(r)) for r in conn.execute("SELECT * FROM users ORDER BY role, id")]

    @classmethod
    def by_role(cls, conn: sqlite3.Connection, role: str) -> list["User"]:
        return [cls(**dict(r)) for r in conn.execute("SELECT * FROM users WHERE role = ? ORDER BY id", (role,))]

    @staticmethod
    def set_role(conn: sqlite3.Connection, user_id: int, role: str) -> None:
        # bump token_version so a demoted user's session ends immediately
        conn.execute("UPDATE users SET role = ?, token_version = token_version + 1 WHERE id = ?", (role, user_id))
        conn.commit()

    @staticmethod
    def unlock(conn: sqlite3.Connection, user_id: int) -> None:
        conn.execute("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = ?", (user_id,))
        conn.commit()

    @staticmethod
    def set_password(conn: sqlite3.Connection, user_id: int, password_hash: str) -> None:
        conn.execute("UPDATE users SET password_hash = ?, token_version = token_version + 1, "
                     "failed_logins = 0, locked_until = NULL WHERE id = ?", (password_hash, user_id))
        conn.commit()


# ---------------------------------------------------------------- users.db records
def _rows(cls, cur):
    return [cls(**dict(r)) for r in cur]


@dataclass
class GuardianLink:
    id: int
    guardian_user_id: int
    child_person_id: int
    status: str
    created_at: str

    @classmethod
    def for_guardian(cls, conn, user_id: int) -> list["GuardianLink"]:
        return _rows(cls, conn.execute("SELECT * FROM guardian_links WHERE guardian_user_id = ? ORDER BY id", (user_id,)))

    @classmethod
    def for_child(cls, conn, person_id: int) -> list["GuardianLink"]:
        return _rows(cls, conn.execute("SELECT * FROM guardian_links WHERE child_person_id = ? ORDER BY id", (person_id,)))

    @classmethod
    def get(cls, conn, link_id: int) -> Optional["GuardianLink"]:
        row = conn.execute("SELECT * FROM guardian_links WHERE id = ?", (link_id,)).fetchone()
        return cls(**dict(row)) if row else None

    @staticmethod
    def create(conn, guardian_user_id: int, child_person_id: int, status: str) -> None:
        conn.execute("INSERT INTO guardian_links (guardian_user_id, child_person_id, status) VALUES (?, ?, ?)",
                     (guardian_user_id, child_person_id, status))
        conn.commit()

    @staticmethod
    def set_status(conn, link_id: int, status: str) -> None:
        conn.execute("UPDATE guardian_links SET status = ? WHERE id = ?", (status, link_id))
        conn.commit()

    @staticmethod
    def delete(conn, link_id: int) -> None:
        conn.execute("DELETE FROM guardian_links WHERE id = ?", (link_id,))
        conn.commit()


@dataclass
class JournalEntry:
    id: int
    person_id: int
    doctor_user_id: int
    title: str
    body: str
    created_at: str
    updated_at: str

    @classmethod
    def for_person(cls, conn, person_id: int) -> list["JournalEntry"]:
        return _rows(cls, conn.execute(
            "SELECT * FROM journal_entries WHERE person_id = ? ORDER BY created_at DESC, id DESC", (person_id,)))

    @staticmethod
    def create(conn, person_id: int, doctor_user_id: int, title: str, body: str) -> None:
        conn.execute("INSERT INTO journal_entries (person_id, doctor_user_id, title, body) VALUES (?, ?, ?, ?)",
                     (person_id, doctor_user_id, title, body))
        conn.commit()

    @staticmethod
    def update(conn, entry_id: int, person_id: int, title: str, body: str) -> bool:
        cur = conn.execute("UPDATE journal_entries SET title = ?, body = ?, updated_at = datetime('now') "
                           "WHERE id = ? AND person_id = ?", (title, body, entry_id, person_id))
        conn.commit()
        return cur.rowcount == 1


@dataclass
class Prescription:
    id: int
    person_id: int
    doctor_user_id: int
    drug: str
    dosage: str
    instructions: str
    active: int
    created_at: str
    updated_at: str

    @classmethod
    def for_person(cls, conn, person_id: int) -> list["Prescription"]:
        return _rows(cls, conn.execute(
            "SELECT * FROM prescriptions WHERE person_id = ? ORDER BY active DESC, created_at DESC, id DESC",
            (person_id,)))

    @classmethod
    def all(cls, conn, person_id: int | None = None) -> list["Prescription"]:
        if person_id is not None:
            return cls.for_person(conn, person_id)
        return _rows(cls, conn.execute("SELECT * FROM prescriptions ORDER BY active DESC, created_at DESC, id DESC"))

    @staticmethod
    def create(conn, person_id: int, doctor_user_id: int, drug: str, dosage: str, instructions: str) -> None:
        conn.execute("INSERT INTO prescriptions (person_id, doctor_user_id, drug, dosage, instructions) "
                     "VALUES (?, ?, ?, ?, ?)", (person_id, doctor_user_id, drug, dosage, instructions))
        conn.commit()

    @staticmethod
    def update(conn, rx_id: int, person_id: int, drug: str, dosage: str, instructions: str, active: int) -> bool:
        cur = conn.execute("UPDATE prescriptions SET drug = ?, dosage = ?, instructions = ?, active = ?, "
                           "updated_at = datetime('now') WHERE id = ? AND person_id = ?",
                           (drug, dosage, instructions, active, rx_id, person_id))
        conn.commit()
        return cur.rowcount == 1


@dataclass
class DoctorNotice:
    id: int
    person_id: int
    sender_user_id: int
    subject: str
    message: str
    status: str
    created_at: str

    @classmethod
    def for_person(cls, conn, person_id: int) -> list["DoctorNotice"]:
        return _rows(cls, conn.execute(
            "SELECT * FROM doctor_notices WHERE person_id = ? ORDER BY created_at DESC, id DESC", (person_id,)))

    @classmethod
    def inbox(cls, conn) -> list["DoctorNotice"]:
        return _rows(cls, conn.execute(
            "SELECT * FROM doctor_notices ORDER BY status = 'read', created_at DESC, id DESC LIMIT 200"))

    @staticmethod
    def create(conn, person_id: int, sender_user_id: int, subject: str, message: str) -> None:
        conn.execute("INSERT INTO doctor_notices (person_id, sender_user_id, subject, message) VALUES (?, ?, ?, ?)",
                     (person_id, sender_user_id, subject, message))
        conn.commit()

    @staticmethod
    def mark_read(conn, notice_id: int) -> None:
        conn.execute("UPDATE doctor_notices SET status = 'read' WHERE id = ?", (notice_id,))
        conn.commit()


@dataclass
class AuditLog:
    id: int
    actor_user_id: int
    action: str
    target_person_id: Optional[int]
    at: str

    @staticmethod
    def add(conn, actor_user_id: int, action: str, target_person_id: int | None = None) -> None:
        conn.execute("INSERT INTO audit_log (actor_user_id, action, target_person_id) VALUES (?, ?, ?)",
                     (actor_user_id, action, target_person_id))
        conn.commit()

    @classmethod
    def recent(cls, conn, limit: int = 100) -> list["AuditLog"]:
        return _rows(cls, conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)))
