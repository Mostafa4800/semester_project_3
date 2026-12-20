"""Plain dataclass models (no ORM: the brief allows no extra libraries).

Person          -> READ-ONLY mapping of cpr_synthetic.db `persons` (schema from the brief)
User            -> users.db `users`
StoredSecret    -> users.db `stored_secrets` (generated JWT/session secret fallback)
GuardianLink    -> users.db `guardian_links`
JournalEntry    -> users.db `journal_entries`  (entry_type 'note' | 'prescription')
DoctorNotice    -> users.db `doctor_notices`
"""
from dataclasses import dataclass, fields
from datetime import date
from typing import Optional

ROLES = ("user", "doctor", "pharmacist", "admin")


def _from_row(cls, row):
    if row is None:
        return None
    names = {f.name for f in fields(cls)}
    return cls(**{k: row[k] for k in row.keys() if k in names})


@dataclass(frozen=True)
class Person:
    """Read-only. There is intentionally no save()/update() for this model."""
    id: int
    cpr: str
    birth_date: str
    gender: str
    first_name: str
    last_name: str
    street: str
    postal_code: str
    city: str

    from_row = classmethod(_from_row)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    @property
    def gender_label(self) -> str:
        return {"M": "Male", "F": "Female"}.get(self.gender, self.gender)

    def birth(self) -> Optional[date]:
        try:
            return date.fromisoformat(self.birth_date[:10])
        except (TypeError, ValueError):
            return _birth_from_cpr(self.cpr)

    def age(self, today: Optional[date] = None) -> Optional[int]:
        b = self.birth()
        if b is None:
            return None
        t = today or date.today()
        return t.year - b.year - ((t.month, t.day) < (b.month, b.day))


def _birth_from_cpr(cpr: str) -> Optional[date]:
    """Danish CPR century rule (fallback if birth_date is not ISO formatted)."""
    try:
        dd, mm, yy, d7 = int(cpr[0:2]), int(cpr[2:4]), int(cpr[4:6]), int(cpr[7])
    except (ValueError, IndexError):
        return None
    if d7 in (0, 1, 2, 3):
        century = 1900
    elif d7 in (4, 9):
        century = 2000 if yy <= 36 else 1900
    elif d7 in (5, 6, 7, 8):
        century = 2000 if yy <= 57 else 1800
    else:
        return None
    try:
        return date(century + yy, mm, dd)
    except ValueError:
        return None


@dataclass
class User:
    id: int
    cpr: str
    password_hash: str
    role: str
    person_id: Optional[int]
    is_active: int
    token_version: int
    created_at: str

    from_row = classmethod(_from_row)


@dataclass
class StoredSecret:
    name: str
    value: str
    created_at: str

    from_row = classmethod(_from_row)


@dataclass
class GuardianLink:
    id: int
    guardian_user_id: int
    ward_person_id: int
    status: str
    created_at: str
    approved_at: Optional[str]

    from_row = classmethod(_from_row)


@dataclass
class JournalEntry:
    """Decrypted view of a journal_entries row."""
    id: int
    person_id: int
    entry_type: str
    title: str
    body: str
    drug: Optional[str]
    dosage: Optional[str]
    author_user_id: int
    created_at: str
    updated_at: str


@dataclass
class DoctorNotice:
    """Decrypted view of a doctor_notices row."""
    id: int
    person_id: int
    author_user_id: int
    subject: str
    message: str
    status: str
    created_at: str
    handled_at: Optional[str]
