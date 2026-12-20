"""Read-only access to cpr_synthetic.db -> persons, plus derived age."""
from datetime import date, datetime

from ..db import get_cpr_db, get_users_db
from ..models import Person

ADULT_AGE = 18


def get_by_cpr(cpr):
    row = get_cpr_db().execute("SELECT * FROM persons WHERE cpr = ?", (cpr,)).fetchone()
    return Person.from_row(row)


def get_by_id(person_id):
    row = get_cpr_db().execute("SELECT * FROM persons WHERE id = ?",
                               (person_id,)).fetchone()
    return Person.from_row(row)


def get_many(person_ids):
    """{id: Person} for the given ids (one query)."""
    ids = list({int(i) for i in person_ids})
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    rows = get_cpr_db().execute(f"SELECT * FROM persons WHERE id IN ({marks})", ids)
    return {r["id"]: Person.from_row(r) for r in rows}


def count():
    return get_cpr_db().execute("SELECT COUNT(*) FROM persons").fetchone()[0]


def list_page(page, size):
    rows = get_cpr_db().execute("SELECT * FROM persons ORDER BY id LIMIT ? OFFSET ?",
                                (size, (page - 1) * size))
    return [Person.from_row(r) for r in rows]


def is_linked(person_id):
    row = get_users_db().execute("SELECT 1 FROM users WHERE person_id = ?",
                                 (person_id,)).fetchone()
    return row is not None


def unlinked_person_ids():
    """Person ids without an account (two databases, so joined in Python)."""
    linked = {r[0] for r in get_users_db().execute("SELECT person_id FROM users")}
    return [r[0] for r in get_cpr_db().execute("SELECT id FROM persons ORDER BY id")
            if r[0] not in linked]


# ---------------------------------------------------------------- age
def _birth_from_cpr(cpr):
    """Danish CPR rule: DDMMYY + 7th digit gives the century."""
    try:
        dd, mm, yy, d7 = int(cpr[0:2]), int(cpr[2:4]), int(cpr[4:6]), int(cpr[7])
    except (ValueError, IndexError):
        return None
    if d7 <= 3:
        century = 1900
    elif d7 in (4, 9):
        century = 2000 if yy <= 36 else 1900
    else:
        century = 2000 if yy <= 57 else 1800
    try:
        return date(century + yy, mm, dd)
    except ValueError:
        return None


def birth_date_of(person):
    text = (person.birth_date or "").strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            pass
    return _birth_from_cpr(person.cpr)


def age_of(person, today=None):
    born = birth_date_of(person)
    if born is None:
        return None
    today = today or date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def is_minor(person):
    """Derived 'kid' role: under 18. Unknown birth date counts as not a minor."""
    age = age_of(person)
    return age is not None and age < ADULT_AGE
